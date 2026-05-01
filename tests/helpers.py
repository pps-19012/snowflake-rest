"""Reusable test helpers."""

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from snowflake_rest import SnowflakeClient


TEST_ACCOUNT = "testorg-testaccount"
TEST_USER = "TEST_USER"
BASE_URL = f"https://{TEST_ACCOUNT}.snowflakecomputing.com/api/v2/statements"


def _generate_test_key_pem() -> bytes:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )


TEST_KEY = _generate_test_key_pem()


def make_client(**kwargs) -> SnowflakeClient:
    defaults = dict(
        account=TEST_ACCOUNT,
        user=TEST_USER,
        private_key=TEST_KEY,
        database="TEST_DB",
        schema="PUBLIC",
        warehouse="TEST_WH",
    )
    defaults.update(kwargs)
    return SnowflakeClient(**defaults)


def snowflake_response(columns, rows, handle="test-handle-123"):
    """Build a mock Snowflake SQL API response."""
    return {
        "resultSetMetaData": {
            "rowType": [
                {"name": col[0], "type": col[1], "scale": col[2] if len(col) > 2 else 0}
                for col in columns
            ],
            "partitionInfo": [{"rowCount": len(rows)}],
        },
        "data": rows,
        "statementHandle": handle,
    }
