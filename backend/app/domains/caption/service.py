
from pathlib import Path

from sqlalchemy.orm import Session

from app.domains.voice.repository import VoiceRepository
from app.domains.voice.voice import VoiceGeneration
from app.domains.caption.repository import CaptionRepository
from app.domains.caption.caption import CaptionGeneration
from app.domains.caption.schema import CaptionGenerationCreate


class CaptionVoiceGenerationNotFoundError(Exception):
    """Raised when a voice generation does not exist or is not accessible."""


class CaptionVoiceNotCompletedError(Exception):
    """Raised when the voice generation is not completed."""


class CaptionAudioFileNotFoundError(Exception):
    """Raised when the generated audio file is unavailable."""


class CaptionGenerationNotFoundError(Exception):
    """Raised when a caption generation does not exist or is not accessible."""


class CaptionGenerationCreationError(Exception):
    """Raised when a caption generation cannot be persisted."""


class CaptionService:
    def __init__(self, db: Session):
        self.db = db
        self.voice_repository = VoiceRepository(db)
        self.caption_repository = CaptionRepository(db)

    def create(
        self, data: CaptionGenerationCreate, user_id: int
    ) -> CaptionGeneration:
        try:
            voice_generation = self.voice_repository.get_by_id(
                generation_id=data.voice_generation_id,
                user_id=user_id,
            )

            if voice_generation is None:
                raise CaptionVoiceGenerationNotFoundError(
                    "Voice generation not found."
                )

            if voice_generation.status != "completed":
                raise CaptionVoiceNotCompletedError(
                    "Voice generation is not completed."
                )

            if not voice_generation.audio_path:
                raise CaptionAudioFileNotFoundError(
                    "Generated audio file is unavailable."
                )

            audio_path = Path(voice_generation.audio_path)

            if not audio_path.is_file():
                raise CaptionAudioFileNotFoundError(
                    "Generated audio file is unavailable."
                )

            generation = self.caption_repository.create(
                voice_generation_id=voice_generation.id,
                user_id=user_id,
            )

            if generation is None:
                raise CaptionGenerationCreationError(
                    "Unable to persist the caption generation."
                )

            self.db.commit()
            self.db.refresh(generation)

            return generation

        except Exception:
            self.db.rollback()
            raise

    def get_by_id(
        self, generation_id: int, user_id: int
    ) -> CaptionGeneration:
        generation = self.caption_repository.get_by_id(
            generation_id=generation_id,
            user_id=user_id,
        )

        if generation is None:
            raise CaptionGenerationNotFoundError(
                "Caption generation not found."
            )

        return generation

    def get_by_voice_generation_id(
        self, voice_generation_id: int, user_id: int
    ) -> list[CaptionGeneration]:
        voice_generation = self.voice_repository.get_by_id(
            generation_id=voice_generation_id,
            user_id=user_id,
        )

        if voice_generation is None:
            raise CaptionVoiceGenerationNotFoundError(
                "Voice generation not found."
            )

        return self.caption_repository.get_by_voice_generation_id(
            voice_generation_id=voice_generation_id,
            user_id=user_id,
        )
