"""Tests for result partition fetching."""

import logging

import pytest
import requests
import responses

from snowflake_rest.pagination import (
    _fetch_partition_with_retry,
    fetch_all_partitions,
    stream_partitions,
)


BASE_URL = "https://testorg-testaccount.snowflakecomputing.com/api/v2/statements"
PARTITION_URL = f"{BASE_URL}/handle-123?partition=1"


def _headers():
    return {"Authorization": "Bearer token"}


@pytest.fixture(autouse=True)
def no_partition_retry_sleep(monkeypatch):
    monkeypatch.setattr("snowflake_rest.pagination.time.sleep", lambda _: None)


@responses.activate
def test_fetch_partition_retries_http_429_then_succeeds():
    responses.add(responses.GET, PARTITION_URL, body="rate limited", status=429)
    responses.add(responses.GET, PARTITION_URL, json={"data": [["ok"]]}, status=200)

    session = requests.Session()
    assert _fetch_partition_with_retry(session, PARTITION_URL, _headers, 1) == [["ok"]]
    assert len(responses.calls) == 2


@pytest.mark.parametrize("status_code", [502, 503, 504])
@responses.activate
def test_fetch_partition_retries_gateway_errors(status_code):
    responses.add(responses.GET, PARTITION_URL, body="temporary", status=status_code)
    responses.add(responses.GET, PARTITION_URL, json={"data": [["ok"]]}, status=200)

    session = requests.Session()
    assert _fetch_partition_with_retry(session, PARTITION_URL, _headers, 1) == [["ok"]]
    assert len(responses.calls) == 2


@pytest.mark.parametrize(
    "exc",
    [
        requests.ConnectionError("connection dropped"),
        requests.Timeout("too slow"),
    ],
)
@responses.activate
def test_fetch_partition_retries_transport_errors(exc):
    responses.add(responses.GET, PARTITION_URL, body=exc)
    responses.add(responses.GET, PARTITION_URL, json={"data": [["ok"]]}, status=200)

    session = requests.Session()
    assert _fetch_partition_with_retry(session, PARTITION_URL, _headers, 1) == [["ok"]]
    assert len(responses.calls) == 2


@responses.activate
def test_fetch_partition_returns_none_after_retry_limit():
    for _ in range(3):
        responses.add(responses.GET, PARTITION_URL, body="unavailable", status=503)

    session = requests.Session()
    assert _fetch_partition_with_retry(session, PARTITION_URL, _headers, 1) is None
    assert len(responses.calls) == 3


def test_fetch_partition_generic_exception_logged(caplog):
    class BrokenSession:
        def get(self, *args, **kwargs):
            raise RuntimeError("unexpected")

    with caplog.at_level(logging.WARNING):
        result = _fetch_partition_with_retry(BrokenSession(), PARTITION_URL, _headers, 1)

    assert result is None
    assert "unexpected" in caplog.text


def test_fetch_all_partitions_without_statement_handle_returns_initial_rows():
    result = {
        "resultSetMetaData": {
            "partitionInfo": [{"rowCount": 1}, {"rowCount": 1}],
        },
        "data": [["first"]],
    }

    rows = fetch_all_partitions(BASE_URL, result, _headers, requests.Session())
    assert rows == [["first"]]


def test_fetch_all_partitions_with_empty_partition_info_returns_initial_rows():
    result = {
        "resultSetMetaData": {"partitionInfo": []},
        "data": [["first"]],
        "statementHandle": "handle-123",
    }

    rows = fetch_all_partitions(BASE_URL, result, _headers, requests.Session())
    assert rows == [["first"]]


def test_stream_partitions_without_statement_handle_stops_after_initial_rows():
    result = {
        "resultSetMetaData": {
            "partitionInfo": [{"rowCount": 1}, {"rowCount": 1}],
        },
        "data": [["first"]],
    }

    assert list(stream_partitions(BASE_URL, result, _headers, requests.Session())) == [
        ["first"]
    ]
