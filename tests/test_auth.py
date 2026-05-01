"""Tests for auth module."""

import pytest

from snowflake_rest.auth import JWTGenerator, load_private_key
from snowflake_rest.exceptions import AuthError
from tests.helpers import TEST_KEY


class TestLoadPrivateKey:
    def test_load_from_bytes(self):
        key_obj, fingerprint = load_private_key(private_key=TEST_KEY)
        assert key_obj is not None
        assert fingerprint.startswith("SHA256:")

    def test_load_from_string(self):
        key_obj, fingerprint = load_private_key(private_key=TEST_KEY.decode("utf-8"))
        assert key_obj is not None
        assert fingerprint.startswith("SHA256:")

    def test_load_from_file(self, tmp_path):
        key_file = tmp_path / "test_key.p8"
        key_file.write_bytes(TEST_KEY)

        key_obj, fingerprint = load_private_key(private_key_path=str(key_file))
        assert key_obj is not None
        assert fingerprint.startswith("SHA256:")

    def test_no_key_provided(self):
        with pytest.raises(AuthError, match="Either private_key or private_key_path"):
            load_private_key()

    def test_invalid_key_data(self):
        with pytest.raises(AuthError, match="Failed to load"):
            load_private_key(private_key="not-a-real-key")


class TestJWTGenerator:
    def test_generate_token(self):
        key_obj, fingerprint = load_private_key(private_key=TEST_KEY)
        gen = JWTGenerator("myaccount", "myuser", key_obj, fingerprint)

        token = gen.get_token()
        assert isinstance(token, str)
        assert len(token) > 0

    def test_token_caching(self):
        key_obj, fingerprint = load_private_key(private_key=TEST_KEY)
        gen = JWTGenerator("myaccount", "myuser", key_obj, fingerprint)

        token1 = gen.get_token()
        token2 = gen.get_token()
        assert token1 == token2

    def test_account_user_uppercased(self):
        key_obj, fingerprint = load_private_key(private_key=TEST_KEY)
        gen = JWTGenerator("myaccount", "myuser", key_obj, fingerprint)

        assert gen._account == "MYACCOUNT"
        assert gen._user == "MYUSER"
