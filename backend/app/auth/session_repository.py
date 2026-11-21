
from datetime import datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.orm import Session, joinedload

from app.auth.auth_session import AuthSession
from app.auth.auth_session_token import AuthSessionToken


class SessionRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(
        self,
        session_id: UUID,
        *,
        for_update: bool = False,
    ) -> AuthSession | None:
        statement = select(AuthSession).where(
            AuthSession.id == session_id
        )

        if for_update:
            statement = statement.with_for_update()
        if for_update:
            statement = statement.execution_options(
                populate_existing=True
            )
        return self.db.scalar(statement)

    def get_token_by_hash(
        self,
        token_hash: str,
        *,
        for_update: bool = False,
    ) -> AuthSessionToken | None:
        statement = (
            select(AuthSessionToken)
            .options(joinedload(AuthSessionToken.session))
            .where(AuthSessionToken.token_hash == token_hash)
        )

        if for_update:
            statement = statement.with_for_update(
                of=AuthSessionToken
            )
        if for_update:
            statement = statement.execution_options(
                populate_existing=True
            )
        return self.db.scalar(statement)

    def get_active_by_user_id(
        self,
        user_id: int,
        now: datetime,
    ) -> list[AuthSession]:
        statement = select(AuthSession).where(
            AuthSession.user_id == user_id,
            AuthSession.revoked_at.is_(None),
            AuthSession.expires_at > now,
        )

        return list(self.db.scalars(statement).all())

    def create(
        self,
        *,
        user_id: int,
        token_hash: str,
        expires_at: datetime,
        user_agent: str | None = None,
        ip_address: str | None = None,
    ) -> AuthSession:
        session = AuthSession(
            user_id=user_id,
            expires_at=expires_at,
            user_agent=user_agent,
            ip_address=ip_address,
        )

        self.db.add(session)
        self.db.flush()

        self.create_token(
            session_id=session.id,
            token_hash=token_hash,
            expires_at=expires_at,
        )

        self.db.refresh(session)

        return session

    def create_token(
        self,
        *,
        session_id: UUID,
        token_hash: str,
        expires_at: datetime,
    ) -> AuthSessionToken:
        token = AuthSessionToken(
            session_id=session_id,
            token_hash=token_hash,
            expires_at=expires_at,
        )

        self.db.add(token)
        self.db.flush()

        return token

    def mark_token_used(
        self,
        token: AuthSessionToken,
        now: datetime,
    ) -> None:
        token.used_at = now
        self.db.flush()

    def revoke_session(
        self,
        session: AuthSession,
        now: datetime,
    ) -> None:
        session.revoked_at = now

        statement = (
            update(AuthSessionToken)
            .where(
                AuthSessionToken.session_id == session.id,
                AuthSessionToken.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )

        self.db.execute(statement)
        self.db.flush()
