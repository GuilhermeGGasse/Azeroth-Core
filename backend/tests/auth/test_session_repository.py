
import uuid

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.auth.auth_session import AuthSession
from app.auth.auth_session_token import AuthSessionToken
from app.auth.session_repository import SessionRepository
from app.users.user import User


@pytest.fixture
def session_owner(db_session):
    user = User(
        email=f"session-owner-{uuid.uuid4()}@test.com",
        password_hash="test-password-hash",
        name="Session Owner",
    )

    db_session.add(user)
    db_session.flush()

    return user


@pytest.fixture
def another_user(db_session):
    user = User(
        email=f"another-user-{uuid.uuid4()}@test.com",
        password_hash="test-password-hash",
        name="Another User",
    )

    db_session.add(user)
    db_session.flush()

    return user


@pytest.fixture
def repository(db_session):
    return SessionRepository(db_session)


def make_session(
    db_session,
    user_id,
    expires_at=None,
    revoked_at=None,
    user_agent=None,
    ip_address=None,
):
    session = AuthSession(
        user_id=user_id,
        expires_at=(
            expires_at
            or datetime.now(timezone.utc) + timedelta(days=7)
        ),
        revoked_at=revoked_at,
        user_agent=user_agent,
        ip_address=ip_address,
    )

    db_session.add(session)
    db_session.flush()

    return session


class TestSessionRepositoryCreation:

    def test_create_session(
        self,
        repository,
        session_owner,
    ):
        expires_at = datetime.now(timezone.utc) + timedelta(days=7)

        session = repository.create(
            user_id=session_owner.id,
            token_hash="a" * 64,
            expires_at=expires_at,
            user_agent="Test Browser",
            ip_address="127.0.0.1",
        )

        assert session is not None
        assert session.id is not None
        assert session.user_id == session_owner.id
        assert session.expires_at == expires_at
        assert session.user_agent == "Test Browser"
        assert session.ip_address == "127.0.0.1"
        assert session.revoked_at is None

        token = repository.get_token_by_hash("a" * 64)

        assert token is not None
        assert token.session_id == session.id
        assert token.token_hash == "a" * 64
        assert token.expires_at == expires_at
        assert token.used_at is None
        assert token.revoked_at is None

    def test_create_session_without_optional_metadata(
        self,
        repository,
        session_owner,
    ):
        session = repository.create(
            user_id=session_owner.id,
            token_hash="b" * 64,
            expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        )

        assert session.user_agent is None
        assert session.ip_address is None

    def test_create_new_token_for_existing_session(
        self,
        repository,
        session_owner,
    ):
        expires_at = datetime.now(timezone.utc) + timedelta(days=7)

        session = repository.create(
            user_id=session_owner.id,
            token_hash="g" * 64,
            expires_at=expires_at,
        )

        token = repository.create_token(
            session_id=session.id,
            token_hash="h" * 64,
            expires_at=expires_at,
        )

        assert token.id is not None
        assert token.session_id == session.id
        assert token.token_hash == "h" * 64
        assert token.expires_at == expires_at
        assert token.used_at is None
        assert token.revoked_at is None

        original_token = repository.get_token_by_hash("g" * 64)

        assert original_token is not None
        assert original_token.session_id == session.id


class TestSessionRepositoryRetrieval:

    def test_get_by_id(
        self,
        repository,
        session_owner,
    ):
        created = repository.create(
            user_id=session_owner.id,
            token_hash="c" * 64,
            expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        )

        session = repository.get_by_id(created.id)

        assert session is not None
        assert session.id == created.id

    def test_get_by_id_with_nonexistent_id(self, repository):
        session = repository.get_by_id(uuid.uuid4())

        assert session is None

    def test_get_token_by_hash(
        self,
        repository,
        session_owner,
    ):
        created = repository.create(
            user_id=session_owner.id,
            token_hash="d" * 64,
            expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        )

        token = repository.get_token_by_hash("d" * 64)

        assert token is not None
        assert token.token_hash == "d" * 64
        assert token.session_id == created.id
        assert token.session.id == created.id

    def test_get_token_by_hash_with_nonexistent_hash(
        self,
        repository,
    ):
        token = repository.get_token_by_hash("e" * 64)

        assert token is None


class TestSessionRepositoryActiveSessions:

    def test_get_active_by_user_id(
        self,
        db_session,
        repository,
        session_owner,
    ):
        now = datetime.now(timezone.utc)

        active = make_session(
            db_session,
            session_owner.id,
            expires_at=now + timedelta(days=7),
        )

        make_session(
            db_session,
            session_owner.id,
            expires_at=now + timedelta(days=7),
            revoked_at=now,
        )

        make_session(
            db_session,
            session_owner.id,
            expires_at=now - timedelta(days=1),
        )

        sessions = repository.get_active_by_user_id(
            user_id=session_owner.id,
            now=now,
        )

        assert len(sessions) == 1
        assert sessions[0].id == active.id

    def test_get_active_by_user_id_does_not_return_another_users_sessions(
        self,
        db_session,
        repository,
        session_owner,
        another_user,
    ):
        make_session(db_session, session_owner.id)

        another_session = make_session(
            db_session,
            another_user.id,
        )

        sessions = repository.get_active_by_user_id(
            user_id=another_user.id,
            now=datetime.now(timezone.utc),
        )

        assert len(sessions) == 1
        assert sessions[0].id == another_session.id

    def test_get_active_by_user_id_without_sessions(
        self,
        repository,
        session_owner,
    ):
        sessions = repository.get_active_by_user_id(
            user_id=session_owner.id,
            now=datetime.now(timezone.utc),
        )

        assert sessions == []


class TestSessionRepositorySessionBehavior:

    def test_repository_does_not_commit(
        self,
        db_session,
        repository,
        session_owner,
    ):
        repository.create(
            user_id=session_owner.id,
            token_hash="f" * 64,
            expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        )

        assert db_session.in_transaction()

    def test_mark_token_used(
        self,
        repository,
        session_owner,
    ):
        repository.create(
            user_id=session_owner.id,
            token_hash="i" * 64,
            expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        )

        token = repository.get_token_by_hash("i" * 64)
        now = datetime.now(timezone.utc)

        repository.mark_token_used(token, now)

        assert token.used_at == now

    def test_revoke_session(
        self,
        db_session,
        repository,
        session_owner,
    ):
        session = repository.create(
            user_id=session_owner.id,
            token_hash="j" * 64,
            expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        )

        now = datetime.now(timezone.utc)

        repository.revoke_session(session, now)

        db_session.refresh(session)

        assert session.revoked_at == now

    def test_revoke_session_revokes_all_associated_tokens(
        self,
        db_session,
        repository,
        session_owner,
    ):
        expires_at = datetime.now(timezone.utc) + timedelta(days=7)

        session = repository.create(
            user_id=session_owner.id,
            token_hash="k" * 64,
            expires_at=expires_at,
        )

        repository.create_token(
            session_id=session.id,
            token_hash="l" * 64,
            expires_at=expires_at,
        )

        now = datetime.now(timezone.utc)

        repository.revoke_session(session, now)

        tokens = db_session.scalars(
            select(AuthSessionToken).where(
                AuthSessionToken.session_id == session.id
            )
        ).all()

        assert len(tokens) == 2
        assert all(token.revoked_at == now for token in tokens)
