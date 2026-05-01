"""Tests for SnowflakeClient with mocked HTTP responses."""

import json
import os
import sys
from unittest.mock import patch

import pytest
import requests
import responses

from snowflake_rest import SnowflakeClient, AuthError, QueryError
from tests.helpers import (
    BASE_URL,
    TEST_ACCOUNT,
    TEST_KEY,
    make_client,
    snowflake_response,
)


class TestClientInit:
    def test_basic_init(self):
        client = make_client()
        assert client.account == TEST_ACCOUNT
        assert client.database == "TEST_DB"

    def test_from_env(self):
        env = {
            "SNOWFLAKE_ACCOUNT": "myorg-myaccount",
            "SNOWFLAKE_USER": "myuser",
            "SNOWFLAKE_PRIVATE_KEY": TEST_KEY.decode(),
            "SNOWFLAKE_DATABASE": "MY_DB",
        }
        with patch.dict(os.environ, env, clear=False):
            client = SnowflakeClient.from_env()
            assert client.account == "myorg-myaccount"
            assert client.database == "MY_DB"

    def test_from_env_missing_account(self):
        with patch.dict(os.environ, {}, clear=True):
            with pytest.raises(AuthError, match="SNOWFLAKE_ACCOUNT"):
                SnowflakeClient.from_env()

    def test_from_env_partial_config_names_required_vars(self):
        env = {"SNOWFLAKE_ACCOUNT": "myorg-myaccount"}
        with patch.dict(os.environ, env, clear=True):
            with pytest.raises(AuthError) as exc_info:
                SnowflakeClient.from_env()

        message = str(exc_info.value)
        assert "SNOWFLAKE_ACCOUNT" in message
        assert "SNOWFLAKE_USER" in message

    def test_context_manager(self):
        with make_client() as client:
            assert client is not None

    @responses.activate
    def test_warmup_head_success(self):
        responses.add(
            responses.HEAD,
            "https://testorg-testaccount.snowflakecomputing.com",
            status=200,
        )

        make_client(warmup=True)

        assert len(responses.calls) == 1
        assert responses.calls[0].request.method == "HEAD"

    @responses.activate
    def test_warmup_head_failure_is_non_fatal(self):
        responses.add(
            responses.HEAD,
            "https://testorg-testaccount.snowflakecomputing.com",
            body=requests.ConnectionError("simulated TLS failure"),
        )

        client = make_client(warmup=True)
        assert client.account == TEST_ACCOUNT


class TestQuery:
    @responses.activate
    def test_simple_query(self):
        resp = snowflake_response(
            columns=[("ID", "FIXED", 0), ("NAME", "TEXT")],
            rows=[["42", "Alice"], ["43", "Bob"]],
        )
        responses.add(responses.POST, BASE_URL, json=resp, status=200)

        client = make_client()
        rows = client.query("SELECT * FROM users")

        assert len(rows) == 2
        assert rows[0]["ID"] == 42  # Type coercion: FIXED -> int
        assert rows[0]["NAME"] == "Alice"

    @responses.activate
    def test_query_with_params(self):
        resp = snowflake_response(
            columns=[("ID", "FIXED", 0)],
            rows=[["42"]],
        )
        responses.add(responses.POST, BASE_URL, json=resp, status=200)

        client = make_client()
        rows = client.query("SELECT * FROM users WHERE id = ?", [42])

        assert len(rows) == 1
        # Verify bindings were sent
        request_body = json.loads(responses.calls[0].request.body)
        assert "bindings" in request_body
        assert request_body["bindings"]["1"]["type"] == "FIXED"

    @responses.activate
    def test_query_one(self):
        resp = snowflake_response(
            columns=[("COUNT", "FIXED", 0)],
            rows=[["100"]],
        )
        responses.add(responses.POST, BASE_URL, json=resp, status=200)

        client = make_client()
        row = client.query_one("SELECT COUNT(*) AS COUNT FROM users")
        assert row == {"COUNT": 100}

    @responses.activate
    def test_query_one_empty(self):
        resp = snowflake_response(columns=[("ID", "FIXED", 0)], rows=[])
        responses.add(responses.POST, BASE_URL, json=resp, status=200)

        client = make_client()
        assert client.query_one("SELECT * FROM empty") is None

    @responses.activate
    def test_query_scalar(self):
        resp = snowflake_response(
            columns=[("COUNT", "FIXED", 0)],
            rows=[["42"]],
        )
        responses.add(responses.POST, BASE_URL, json=resp, status=200)

        client = make_client()
        result = client.query_scalar("SELECT COUNT(*) FROM users")
        assert result == 42

    @responses.activate
    def test_query_column(self):
        resp = snowflake_response(
            columns=[("ID", "FIXED", 0)],
            rows=[["1"], ["2"], ["3"]],
        )
        responses.add(responses.POST, BASE_URL, json=resp, status=200)

        client = make_client()
        ids = client.query_column("SELECT id FROM users")
        assert ids == [1, 2, 3]

    @responses.activate
    def test_query_as_tuples(self):
        resp = snowflake_response(
            columns=[("ID", "FIXED", 0), ("NAME", "TEXT")],
            rows=[["1", "Alice"]],
        )
        responses.add(responses.POST, BASE_URL, json=resp, status=200)

        client = make_client()
        rows = client.query("SELECT * FROM users", as_tuples=True)
        assert rows == [(1, "Alice")]

    @responses.activate
    def test_type_coercion_disabled(self):
        resp = snowflake_response(
            columns=[("ID", "FIXED", 0)],
            rows=[["42"]],
        )
        responses.add(responses.POST, BASE_URL, json=resp, status=200)

        client = make_client(type_coercion=False)
        rows = client.query("SELECT id FROM users")
        assert rows[0]["ID"] == "42"  # No coercion, stays string

    @responses.activate
    def test_query_df_success(self):
        pd = pytest.importorskip("pandas")
        resp = snowflake_response(
            columns=[("ID", "FIXED", 0), ("NAME", "TEXT")],
            rows=[["1", "Alice"]],
        )
        responses.add(responses.POST, BASE_URL, json=resp, status=200)

        client = make_client()
        df = client.query_df("SELECT * FROM users")

        assert isinstance(df, pd.DataFrame)
        assert df.iloc[0]["NAME"] == "Alice"

    def test_query_df_without_pandas_raises_import_error(self, monkeypatch):
        monkeypatch.setitem(sys.modules, "pandas", None)

        client = make_client()
        with pytest.raises(ImportError, match="pandas is required"):
            client.query_df("SELECT 1")


class TestQueryError:
    @responses.activate
    def test_query_error_response(self):
        responses.add(
            responses.POST,
            BASE_URL,
            json={"message": "Object does not exist", "code": "002003", "sqlState": "42S02"},
            status=422,
        )

        client = make_client()
        with pytest.raises(QueryError) as exc_info:
            client.query("SELECT * FROM nonexistent")

        assert exc_info.value.error_code == "002003"
        assert exc_info.value.sql_state == "42S02"


class TestExecute:
    @responses.activate
    def test_execute_dml(self):
        resp = {
            "resultSetMetaData": {
                "numRows": 5,
                "rowType": [],
            },
            "data": [],
            "statementHandle": "handle-123",
        }
        responses.add(responses.POST, BASE_URL, json=resp, status=200)

        client = make_client()
        affected = client.execute("UPDATE users SET status = ?", ["inactive"])
        assert affected == 5


class TestOnQueryHook:
    @responses.activate
    def test_hook_called(self):
        resp = snowflake_response(
            columns=[("ID", "FIXED", 0)],
            rows=[["1"]],
        )
        responses.add(responses.POST, BASE_URL, json=resp, status=200)

        hook_calls = []
        def my_hook(sql, duration_ms, rows, query_id):
            hook_calls.append((sql, rows, query_id))

        client = make_client(on_query=my_hook)
        client.query("SELECT 1")

        assert len(hook_calls) == 1
        assert hook_calls[0][0] == "SELECT 1"
        assert hook_calls[0][1] == 1
        assert hook_calls[0][2] == "test-handle-123"


class TestRowTypeMapping:
    @responses.activate
    def test_dataclass_mapping(self):
        from dataclasses import dataclass

        @dataclass
        class User:
            ID: int
            NAME: str

        resp = snowflake_response(
            columns=[("ID", "FIXED", 0), ("NAME", "TEXT")],
            rows=[["42", "Alice"]],
        )
        responses.add(responses.POST, BASE_URL, json=resp, status=200)

        client = make_client()
        users = client.query("SELECT * FROM users", row_type=User)
        assert isinstance(users[0], User)
        assert users[0].ID == 42
        assert users[0].NAME == "Alice"
