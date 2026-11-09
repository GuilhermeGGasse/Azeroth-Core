import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base

if TYPE_CHECKING:
    from app.database.models.document_chunk import DocumentChunk
    from app.database.models.source import Source


class SourceRevision(Base):
    __tablename__ = "source_revisions"

    __table_args__ = (
        UniqueConstraint(
            "source_id",
            "wiki_revision_id",
            name="uq_source_revisions_source_wiki_revision",
        ),
        CheckConstraint(
            "content_size >= 0",
            name="source_revisions_content_size_check",
        ),
        Index(
            "idx_source_revisions_source_timestamp",
            "source_id",
            "revision_timestamp",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )

    source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sources.id", ondelete="CASCADE"),
        nullable=False,
    )

    wiki_revision_id: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    parent_revision_id: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
    )

    revision_timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    revision_user: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    comment: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    content_size: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    wiki_sha1: Mapped[str | None] = mapped_column(
        String(40),
        nullable=True,
    )

    content_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    content_model: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    content_format: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    content: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    collected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
    )

    metadata_: Mapped[dict] = mapped_column(
        "metadata",
        JSONB,
        nullable=False,
        server_default=text("'{}'::jsonb"),
    )

    source: Mapped["Source"] = relationship(
        back_populates="revisions",
    )

    chunks: Mapped[list["DocumentChunk"]] = relationship(
        back_populates="revision",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
