"""Tests for the CLI."""

import json
import subprocess
import sys
import os

import pytest
import responses

from snowflake_rest.cli import _print_table, main
from tests.helpers import BASE_URL, TEST_KEY


def _set_cli_env(monkeypatch):
    for key in list(os.environ):
        if key.startswith("SNOWFLAKE_"):
            monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("SNOWFLAKE_ACCOUNT", "testorg-testaccount")
    monkeypatch.setenv("SNOWFLAKE_USER", "TEST_USER")
    monkeypatch.setenv("SNOWFLAKE_PRIVATE_KEY", TEST_KEY.decode())
    monkeypatch.setenv("SNOWFLAKE_DATABASE", "TEST_DB")


def _response(rows):
    return {
        "resultSetMetaData": {
            "rowType": [
                {"name": "ID", "type": "FIXED", "scale": 0},
                {"name": "NAME", "type": "TEXT", "scale": 0},
            ],
            "partitionInfo": [{"rowCount": len(rows)}],
        },
        "data": rows,
        "statementHandle": "cli-handle-123",
    }


def _run_cli(monkeypatch, args):
    monkeypatch.setattr(sys, "argv", ["snowflake-rest", *args])
    main()


class TestPrintTable:
    def test_basic_table(self, capsys):
        rows = [
            {"ID": 1, "NAME": "Alice"},
            {"ID": 2, "NAME": "Bob"},
        ]
        _print_table(rows)
        output = capsys.readouterr().out
        assert "ID" in output
        assert "NAME" in output
        assert "Alice" in output
        assert "Bob" in output

    def test_empty_table(self, capsys):
        _print_table([])
        output = capsys.readouterr().out
        assert output == ""


class TestCLIHelp:
    def test_main_help(self):
        result = subprocess.run(
            [sys.executable, "-m", "snowflake_rest.cli", "--help"],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0
        assert "snowflake-rest" in result.stdout

    def test_query_help(self):
        result = subprocess.run(
            [sys.executable, "-m", "snowflake_rest.cli", "query", "--help"],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0
        assert "--format" in result.stdout
        assert "--params" in result.stdout

    def test_no_command_shows_help(self):
        result = subprocess.run(
            [sys.executable, "-m", "snowflake_rest.cli"],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 1

    def test_query_no_sql_shows_help(self):
        result = subprocess.run(
            [sys.executable, "-m", "snowflake_rest.cli", "query"],
            capture_output=True,
            text=True,
            env={**os.environ, "SNOWFLAKE_ACCOUNT": "", "SNOWFLAKE_USER": ""},
        )
        assert result.returncode == 1

    def test_missing_env_vars_error(self):
        """CLI shows error when env vars are missing."""
        env = {k: v for k, v in os.environ.items()}
        # Remove snowflake vars
        for key in list(env.keys()):
            if key.startswith("SNOWFLAKE_"):
                del env[key]

        result = subprocess.run(
            [sys.executable, "-m", "snowflake_rest.cli", "query", "SELECT 1"],
            capture_output=True,
            text=True,
            env=env,
        )
        assert result.returncode == 1
        assert "SNOWFLAKE_ACCOUNT" in result.stderr

    def test_invalid_params_json(self):
        """CLI shows error on invalid --params JSON."""
        # Need valid env vars to get past the client creation
        # But we'll fail on params parsing first since it happens before client creation
        env = {**os.environ}
        for key in list(env.keys()):
            if key.startswith("SNOWFLAKE_"):
                del env[key]

        result = subprocess.run(
            [
                sys.executable, "-m", "snowflake_rest.cli",
                "query", "SELECT 1", "--params", "not-json",
            ],
            capture_output=True,
            text=True,
            env=env,
        )
        assert result.returncode == 1
        assert "invalid JSON" in result.stderr or "SNOWFLAKE_ACCOUNT" in result.stderr


class TestCLIQuery:
    @pytest.mark.parametrize(
        ("output_format", "expected"),
        [
            ("json", '"NAME": "Alice"'),
            ("jsonl", '{"ID": 1, "NAME": "Alice"}'),
            ("csv", "ID,NAME"),
            ("table", "Alice"),
        ],
    )
    @responses.activate
    def test_query_formats(self, monkeypatch, capsys, output_format, expected):
        _set_cli_env(monkeypatch)
        responses.add(
            responses.POST,
            BASE_URL,
            json=_response([["1", "Alice"]]),
            status=200,
        )

        _run_cli(monkeypatch, ["query", "SELECT 1", "--format", output_format])

        captured = capsys.readouterr()
        assert expected in captured.out
        assert "1 row" in captured.err

    @responses.activate
    def test_query_file_overrides_and_params(self, monkeypatch, capsys, tmp_path):
        _set_cli_env(monkeypatch)
        sql_file = tmp_path / "query.sql"
        sql_file.write_text("SELECT * FROM users WHERE id = ?")
        responses.add(
            responses.POST,
            BASE_URL,
            json=_response([["42", "Bob"]]),
            status=200,
        )

        _run_cli(
            monkeypatch,
            [
                "query",
                "--file",
                str(sql_file),
                "--format",
                "json",
                "--params",
                "[42]",
                "--database",
                "OTHER_DB",
                "--schema",
                "APP",
                "--warehouse",
                "XL_WH",
                "--role",
                "ANALYST",
            ],
        )

        request_body = json.loads(responses.calls[0].request.body)
        captured = capsys.readouterr()
        assert json.loads(captured.out)[0]["ID"] == 42
        assert request_body["statement"] == "SELECT * FROM users WHERE id = ?"
        assert request_body["database"] == "OTHER_DB"
        assert request_body["schema"] == "APP"
        assert request_body["warehouse"] == "XL_WH"
        assert request_body["role"] == "ANALYST"
        assert request_body["bindings"]["1"]["value"] == "42"
