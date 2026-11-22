
from pathlib import Path

from sqlalchemy.orm import Session

from app.domains.screenplays.repository import ScreenplayRepository
from app.domains.screenplays.screenplay import Screenplay
from app.domains.voice.repository import VoiceRepository
from app.domains.voice.schema import VoiceGenerationCreate
from app.domains.voice.voice import VoiceGeneration

import json
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile


class VoiceScreenplayNotFoundError(Exception):
    """Raised when a screenplay does not exist or is not accessible."""


class VoiceBlockNotFoundError(Exception):
    """Raised when the selected screenplay block does not exist."""


class InvalidVoiceBlockError(Exception):
    """Raised when the selected block has invalid narration."""


class VoiceGenerationNotFoundError(Exception):
    """Raised when a voice generation does not exist or is not accessible."""


class VoiceGenerationCreationError(Exception):
    """Raised when a voice generation cannot be persisted."""


class VoiceAudioNotReadyError(Exception):
    """Raised when the generated audio is not ready for retrieval."""


class VoiceAudioFileNotFoundError(Exception):
    """Raised when the generated audio file is unavailable."""


class VoiceService:
    def __init__(self, db: Session):
        self.db = db

        self.screenplay_repository = ScreenplayRepository(db)
        self.voice_repository = VoiceRepository(db)

    def create(
        self,
        data: VoiceGenerationCreate,
        user_id: int,
    ) -> VoiceGeneration:
        try:
            # 1. Validate screenplay ownership.
            screenplay = self.screenplay_repository.get_by_id(
                screenplay_id=data.screenplay_id,
                user_id=user_id,
            )

            if screenplay is None:
                raise VoiceScreenplayNotFoundError(
                    "Screenplay not found."
                )

            # 2. Retrieve and validate screenplay blocks.
            content = screenplay.content

            if not isinstance(content, dict):
                raise InvalidVoiceBlockError(
                    "Screenplay content has an invalid structure."
                )

            blocks = content.get("blocks")

            if not isinstance(blocks, list):
                raise InvalidVoiceBlockError(
                    "Screenplay blocks have an invalid structure."
                )

            # 3. Retrieve the selected block.
            block = next(
                (
                    item
                    for item in blocks
                    if isinstance(item, dict)
                    and item.get("index") == data.block_index
                ),
                None,
            )

            if block is None:
                raise VoiceBlockNotFoundError(
                    "Selected screenplay block does not exist."
                )

            # 4. Validate narration.
            source_text = block.get("narration")

            if not isinstance(source_text, str) or not source_text.strip():
                raise InvalidVoiceBlockError(
                    "Selected screenplay block has invalid narration."
                )

            # 5. Persist the voice generation task.
            generation = self.voice_repository.create(
                screenplay_id=screenplay.id,
                user_id=user_id,
                block_index=data.block_index,
                provider=data.provider,
                model=data.model,
                voice_id=data.voice_id,
                language=data.language,
                source_text=source_text,
            )

            if generation is None:
                raise VoiceGenerationCreationError(
                    "Unable to persist the voice generation."
                )

            self.db.commit()
            self.db.refresh(generation)

            return generation

        except Exception:
            self.db.rollback()
            raise

    def get_by_id(
        self,
        generation_id: int,
        user_id: int,
    ) -> VoiceGeneration:
        generation = self.voice_repository.get_by_id(
            generation_id=generation_id,
            user_id=user_id,
        )

        if generation is None:
            raise VoiceGenerationNotFoundError(
                "Voice generation not found."
            )

        return generation


    def get_audio_path(
        self,
        generation_id: int,
        user_id: int,
    ) -> Path:
        """Return the audio file path after validating access and availability."""

        generation = self.get_by_id(
            generation_id=generation_id,
            user_id=user_id,
        )

        if generation.status != "completed":
            raise VoiceAudioNotReadyError(
                "Voice generation is not completed."
            )

        if not generation.audio_path:
            raise VoiceAudioFileNotFoundError(
                "Generated audio file is unavailable."
            )

        audio_path = Path(generation.audio_path)

        if not audio_path.is_file():
            raise VoiceAudioFileNotFoundError(
                "Generated audio file is unavailable."
            )

        return audio_path

    def get_by_screenplay_id(
        self,
        screenplay_id: int,
        user_id: int,
    ) -> list[VoiceGeneration]:
        screenplay = self.screenplay_repository.get_by_id(
            screenplay_id=screenplay_id,
            user_id=user_id,
        )

        if screenplay is None:
            raise VoiceScreenplayNotFoundError(
                "Screenplay not found."
            )

        return self.voice_repository.get_by_screenplay_id(
            screenplay_id=screenplay_id,
            user_id=user_id,
        )

    def export_by_screenplay_id(
        self,
        screenplay_id: int,
        user_id: int,
    ) -> BytesIO:
        """Export completed voice generations as a ZIP archive."""

        # 1. Validate screenplay ownership and retrieve generations.
        generations = self.get_by_screenplay_id(
            screenplay_id=screenplay_id,
            user_id=user_id,
        )

        # 2. Select completed generations.
        completed_generations = sorted(
            (
                generation
                for generation in generations
                if generation.status == "completed"
            ),
            key=lambda generation: generation.block_index,
        )

        if not completed_generations:
            raise VoiceAudioNotReadyError(
                "No completed voice generations available for export."
            )

        # 3. Create the ZIP archive in memory.
        archive_buffer = BytesIO()
        manifest = []

        with ZipFile(
            archive_buffer,
            mode="w",
            compression=ZIP_DEFLATED,
        ) as archive:

            for generation in completed_generations:

                if not generation.audio_path:
                    raise VoiceAudioFileNotFoundError(
                        f"Audio file unavailable for generation {generation.id}."
                    )

                audio_path = Path(generation.audio_path)

                if not audio_path.is_file():
                    raise VoiceAudioFileNotFoundError(
                        f"Audio file unavailable for generation {generation.id}."
                    )

                filename = f"block_{generation.block_index:03d}.wav"
                archive_path = f"audio/{filename}"

                # Add audio file to archive.
                archive.write(
                    audio_path,
                    arcname=archive_path,
                )

                # Collect generation metadata.
                manifest.append({
                    "generation_id": generation.id,
                    "block_index": generation.block_index,
                    "filename": filename,
                    "audio_format": generation.audio_format,
                    "sample_rate": generation.sample_rate,
                    "duration": generation.duration,
                    "source_text": generation.source_text,
                })

            # 4. Add manifest.
            manifest_data = {
                "screenplay_id": screenplay_id,
                "total_audio_files": len(manifest),
                "generations": manifest,
            }

            archive.writestr(
                "manifest.json",
                json.dumps(
                    manifest_data,
                    ensure_ascii=False,
                    indent=4,
                ),
            )

        archive_buffer.seek(0)

        return archive_buffer
