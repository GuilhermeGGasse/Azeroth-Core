
from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.domains.projects.project import Project
from app.domains.screenplays.screenplay import Screenplay
from app.domains.voice.voice import VoiceGeneration
from app.domains.caption.caption import CaptionGeneration

from sqlalchemy.orm import Session, selectinload


class CaptionRepository:
    def __init__(self, db: Session):
        self.db = db

    def create(
        self,
        *,
        voice_generation_id: int,
        user_id: int,
    ) -> CaptionGeneration | None:
        voice_generation = self.db.scalar(
            select(VoiceGeneration)
            .join(VoiceGeneration.screenplay)
            .join(Screenplay.project)
            .where(
                VoiceGeneration.id == voice_generation_id,
                Project.user_id == user_id,
                VoiceGeneration.status == "completed",
            )
        )

        if voice_generation is None:
            return None

        generation = CaptionGeneration(
            voice_generation_id=voice_generation_id,
        )

        self.db.add(generation)
        self.db.flush()
        self.db.refresh(generation)

        return generation

    def get_by_id(
        self,
        generation_id: int,
        user_id: int,
    ) -> CaptionGeneration | None:
        statement = (
            select(CaptionGeneration)
            .join(CaptionGeneration.voice_generation)
            .join(VoiceGeneration.screenplay)
            .join(Screenplay.project)
            .where(
                CaptionGeneration.id == generation_id,
                Project.user_id == user_id,
            )
        )

        return self.db.scalar(statement)

    def get_by_voice_generation_id(
        self,
        voice_generation_id: int,
        user_id: int,
    ) -> list[CaptionGeneration]:
        statement = (
            select(CaptionGeneration)
            .join(CaptionGeneration.voice_generation)
            .join(VoiceGeneration.screenplay)
            .join(Screenplay.project)
            .where(
                CaptionGeneration.voice_generation_id == voice_generation_id,
                Project.user_id == user_id,
            )
            .order_by(
                CaptionGeneration.created_at.desc(),
                CaptionGeneration.id.desc(),
            )
        )

        return list(self.db.scalars(statement).all())

    def get_completed_voices_by_screenplay_id(
        self,
        screenplay_id: int,
        user_id: int,
    ) -> list[VoiceGeneration]:
        """Get completed voice generations and their captions for a screenplay."""

        statement = (
            select(VoiceGeneration)
            .join(VoiceGeneration.screenplay)
            .join(Screenplay.project)
            .options(
                selectinload(VoiceGeneration.caption_generations)
            )
            .where(
                VoiceGeneration.screenplay_id == screenplay_id,
                VoiceGeneration.status == "completed",
                Project.user_id == user_id,
            )
            .order_by(
                VoiceGeneration.block_index.asc(),
                VoiceGeneration.created_at.desc(),
                VoiceGeneration.id.desc(),
            )
        )

        return list(self.db.scalars(statement).all())

    def update(
        self,
        generation: CaptionGeneration,
        *,
        segments: list | None = None,
        status: str | None = None,
        error_message: str | None = None,
        completed_at: datetime | None = None,
    ) -> CaptionGeneration:
        if segments is not None:
            generation.segments = segments

        if status is not None:
            generation.status = status

        if error_message is not None:
            generation.error_message = error_message

        if completed_at is not None:
            generation.completed_at = completed_at

        self.db.flush()
        self.db.refresh(generation)

        return generation

    def delete(self, generation: CaptionGeneration) -> None:
        self.db.delete(generation)
        self.db.flush()

    def claim_next_queued(self) -> CaptionGeneration | None:
        """Atomically claim the next available queued generation."""

        statement = (
            select(CaptionGeneration)
            .where(CaptionGeneration.status == "queued")
            .order_by(
                CaptionGeneration.created_at.asc(),
                CaptionGeneration.id.asc(),
            )
            .limit(1)
            .with_for_update(skip_locked=True)
        )

        generation = self.db.scalar(statement)

        if generation is None:
            return None

        generation.status = "processing"
        generation.started_at = datetime.now(timezone.utc)
        generation.attempts += 1
        generation.error_message = None

        self.db.flush()

        return generation

    def recover_stale_generations(
        self,
        *,
        timeout_seconds: int,
        max_attempts: int,
    ) -> int:
        """Recover processing generations that exceeded their timeout."""

        if timeout_seconds <= 0:
            raise ValueError("Timeout must be greater than zero.")

        if max_attempts <= 0:
            raise ValueError("Maximum attempts must be greater than zero.")

        now = datetime.now(timezone.utc)
        cutoff = now - timedelta(seconds=timeout_seconds)

        statement = (
            select(CaptionGeneration)
            .where(
                CaptionGeneration.status == "processing",
                or_(
                    CaptionGeneration.started_at <= cutoff,
                    and_(
                        CaptionGeneration.started_at.is_(None),
                        CaptionGeneration.created_at <= cutoff,
                    ),
                ),
            )
            .order_by(
                CaptionGeneration.created_at.asc(),
                CaptionGeneration.id.asc(),
            )
            .with_for_update(skip_locked=True)
        )

        generations = self.db.scalars(statement).all()

        for generation in generations:
            if generation.attempts >= max_attempts:
                generation.status = "failed"
                generation.error_message = (
                    "Maximum generation attempts exceeded."
                )
            else:
                generation.status = "queued"
                generation.started_at = None
                generation.error_message = None

        self.db.flush()

        return len(generations)
