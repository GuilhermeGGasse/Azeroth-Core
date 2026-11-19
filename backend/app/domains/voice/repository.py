
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.domains.projects.project import Project
from app.domains.screenplays.screenplay import Screenplay
from app.domains.voice.voice import VoiceGeneration

from datetime import datetime, timedelta, timezone


class VoiceRepository:
    def __init__(self, db: Session):
        self.db = db

    def create(
        self,
        *,
        screenplay_id: int,
        user_id: int,
        block_index: int,
        provider: str,
        model: str,
        voice_id: str,
        language: str,
        source_text: str,
    ) -> VoiceGeneration | None:
        screenplay = self.db.scalar(
            select(Screenplay)
            .join(Screenplay.project)
            .where(
                Screenplay.id == screenplay_id,
                Project.user_id == user_id,
            )
        )

        if screenplay is None:
            return None

        generation = VoiceGeneration(
            screenplay_id=screenplay_id,
            block_index=block_index,
            provider=provider,
            model=model,
            voice_id=voice_id,
            language=language,
            source_text=source_text,
        )

        self.db.add(generation)
        self.db.flush()
        self.db.refresh(generation)

        return generation

    def get_by_id(
        self,
        generation_id: int,
        user_id: int,
    ) -> VoiceGeneration | None:
        statement = (
            select(VoiceGeneration)
            .join(VoiceGeneration.screenplay)
            .join(Screenplay.project)
            .where(
                VoiceGeneration.id == generation_id,
                Project.user_id == user_id,
            )
        )

        return self.db.scalar(statement)

    def get_by_screenplay_id(
        self,
        screenplay_id: int,
        user_id: int,
    ) -> list[VoiceGeneration]:
        statement = (
            select(VoiceGeneration)
            .join(VoiceGeneration.screenplay)
            .join(Screenplay.project)
            .where(
                VoiceGeneration.screenplay_id == screenplay_id,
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
        generation: VoiceGeneration,
        *,
        status: str | None = None,
        audio_path: str | None = None,
        audio_format: str | None = None,
        sample_rate: int | None = None,
        duration: float | None = None,
        error_message: str | None = None,
        completed_at=None,
    ) -> VoiceGeneration:
        if status is not None:
            generation.status = status

        if audio_path is not None:
            generation.audio_path = audio_path

        if audio_format is not None:
            generation.audio_format = audio_format

        if sample_rate is not None:
            generation.sample_rate = sample_rate

        if duration is not None:
            generation.duration = duration

        if error_message is not None:
            generation.error_message = error_message

        if completed_at is not None:
            generation.completed_at = completed_at

        self.db.flush()
        self.db.refresh(generation)

        return generation

    def delete(self, generation: VoiceGeneration) -> None:
        self.db.delete(generation)
        self.db.flush()
    

    def claim_next_queued(self) -> VoiceGeneration | None:
        """Atomically claim the next available queued generation."""

        statement = (
            select(VoiceGeneration)
            .where(VoiceGeneration.status == "queued")
            .order_by(
                VoiceGeneration.created_at.asc(),
                VoiceGeneration.id.asc(),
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
            select(VoiceGeneration)
            .where(
                VoiceGeneration.status == "processing",
                or_(
                    VoiceGeneration.started_at <= cutoff,
                    and_(
                        VoiceGeneration.started_at.is_(None),
                        VoiceGeneration.created_at <= cutoff,
                    ),
                ),
            )
            .order_by(
                VoiceGeneration.created_at.asc(),
                VoiceGeneration.id.asc(),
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

