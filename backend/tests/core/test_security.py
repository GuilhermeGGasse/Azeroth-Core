
from datetime import timedelta

import jwt
import pytest

from app.core.config import settings
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


class TestPasswordHashing:
    def test_hash_password_returns_string(self):
        hashed = hash_password("StrongPassword123!")

        assert isinstance(hashed, str)
        assert hashed != "StrongPassword123!"

    def test_hash_password_generates_different_hashes(self):
        password = "StrongPassword123!"

        hash_1 = hash_password(password)
        hash_2 = hash_password(password)

        assert hash_1 != hash_2

    def test_verify_password_with_correct_password(self):
        password = "StrongPassword123!"
        hashed = hash_password(password)

        assert verify_password(password, hashed) is True

    def test_verify_password_with_incorrect_password(self):
        hashed = hash_password("StrongPassword123!")

        assert verify_password("WrongPassword123!", hashed) is False


class TestAccessToken:
    def test_create_access_token_returns_string(self):
        token = create_access_token(subject="123")

        assert isinstance(token, str)

    def test_create_access_token_contains_subject(self):
        token = create_access_token(subject="123")

        payload = decode_access_token(token)

        assert payload["sub"] == "123"

    def test_create_access_token_contains_expiration(self):
        token = create_access_token(subject="123")

        payload = decode_access_token(token)

        assert "exp" in payload
        assert "iat" in payload

    def test_create_access_token_uses_configured_algorithm(self):
        token = create_access_token(subject="123")

        header = jwt.get_unverified_header(token)

        assert header["alg"] == settings.JWT_ALGORITHM

    def test_create_access_token_with_custom_expiration(self):
        token = create_access_token(
            subject="123",
            expires_delta=timedelta(minutes=10),
        )

        payload = decode_access_token(token)

        assert payload["sub"] == "123"
        assert "exp" in payload

    def test_decode_access_token_rejects_expired_token(self):
        token = create_access_token(
            subject="123",
            expires_delta=timedelta(seconds=-1),
        )

        with pytest.raises(jwt.ExpiredSignatureError):
            decode_access_token(token)

    def test_decode_access_token_rejects_invalid_token(self):
        with pytest.raises(jwt.InvalidTokenError):
            decode_access_token("invalid.token.value")

    def test_decode_access_token_rejects_token_with_wrong_signature(self):
        token = create_access_token(subject="123")

        wrong_secret_token = jwt.encode(
            {
                "sub": "123",
                "exp": 9999999999,
            },
            "wrong-secret-key-that-is-at-least-32-bytes",
            algorithm=settings.JWT_ALGORITHM,
        )

        with pytest.raises(jwt.InvalidTokenError):
            decode_access_token(wrong_secret_token)
