
from datetime import datetime

from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class VoiceGeneration(Base):
    __tablename__ = "voice_generations"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        index=True,
    )

    screenplay_id: Mapped[int] = mapped_column(
        ForeignKey("screenplays.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    block_index: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    provider: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    model: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    voice_id: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    language: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="Portuguese",
        server_default="Portuguese",
    )

    source_text: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="queued",
        server_default="queued",
        index=True,
    )

    attempts: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )

    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    audio_path: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
    )

    audio_format: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        default="wav",
        server_default="wav",
    )

    sample_rate: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    duration: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    error_message: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    screenplay: Mapped["Screenplay"] = relationship(
        back_populates="voice_generations",
    )
    caption_generations: Mapped[list["CaptionGeneration"]] = relationship(
        back_populates="voice_generation",
        cascade="all, delete-orphan",
    )