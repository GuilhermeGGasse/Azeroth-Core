
from datetime import timedelta

import jwt
import pytest

from app.core.config import settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_access_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)

SESSION_ID = "550e8400-e29b-41d4-a716-446655440000"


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
        token = create_access_token(
            subject="123",
            session_id=SESSION_ID,
        )

        assert isinstance(token, str)

    def test_create_access_token_contains_subject(self):
        token = create_access_token(
            subject="123",
            session_id=SESSION_ID,
        )

        payload = decode_access_token(token)

        assert payload["sub"] == "123"

    def test_create_access_token_contains_session_id(self):
        token = create_access_token(
            subject="123",
            session_id=SESSION_ID,
        )

        payload = decode_access_token(token)

        assert payload["sid"] == SESSION_ID

    def test_create_access_token_contains_expiration(self):
        token = create_access_token(
            subject="123",
            session_id=SESSION_ID,
        )

        payload = decode_access_token(token)

        assert "exp" in payload
        assert "iat" in payload

    def test_create_access_token_uses_configured_algorithm(self):
        token = create_access_token(
            subject="123",
            session_id=SESSION_ID,
        )

        header = jwt.get_unverified_header(token)

        assert header["alg"] == settings.JWT_ALGORITHM

    def test_create_access_token_with_custom_expiration(self):
        token = create_access_token(
            subject="123",
            session_id=SESSION_ID,
            expires_delta=timedelta(minutes=10),
        )

        payload = decode_access_token(token)

        assert payload["sub"] == "123"
        assert payload["sid"] == SESSION_ID
        assert "exp" in payload

    def test_decode_access_token_rejects_expired_token(self):
        token = create_access_token(
            subject="123",
            session_id=SESSION_ID,
            expires_delta=timedelta(seconds=-1),
        )

        with pytest.raises(jwt.ExpiredSignatureError):
            decode_access_token(token)

    def test_decode_access_token_rejects_invalid_token(self):
        with pytest.raises(jwt.InvalidTokenError):
            decode_access_token("invalid.token.value")

    def test_decode_access_token_rejects_token_with_wrong_signature(self):
        wrong_secret_token = jwt.encode(
            {
                "sub": "123",
                "sid": SESSION_ID,
                "exp": 9999999999,
            },
            "wrong-secret-key-that-is-at-least-32-bytes",
            algorithm=settings.JWT_ALGORITHM,
        )

        with pytest.raises(jwt.InvalidTokenError):
            decode_access_token(wrong_secret_token)


class TestRefreshToken:
    def test_create_refresh_token_returns_string(self):
        token = create_refresh_token()

        assert isinstance(token, str)
        assert token

    def test_create_refresh_token_generates_unique_tokens(self):
        token_1 = create_refresh_token()
        token_2 = create_refresh_token()

        assert token_1 != token_2

    def test_create_refresh_token_is_url_safe(self):
        token = create_refresh_token()

        assert " " not in token
        assert "+" not in token
        assert "/" not in token

    def test_hash_refresh_token_returns_sha256_hash(self):
        token = create_refresh_token()

        hashed = hash_refresh_token(token)

        assert isinstance(hashed, str)
        assert len(hashed) == 64

    def test_hash_refresh_token_is_deterministic(self):
        token = create_refresh_token()

        hash_1 = hash_refresh_token(token)
        hash_2 = hash_refresh_token(token)

        assert hash_1 == hash_2

    def test_hash_refresh_token_generates_different_hashes(self):
        token_1 = create_refresh_token()
        token_2 = create_refresh_token()

        assert hash_refresh_token(token_1) != hash_refresh_token(token_2)
