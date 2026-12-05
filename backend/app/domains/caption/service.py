
from pathlib import Path

from sqlalchemy.orm import Session

from app.domains.voice.repository import VoiceRepository
from app.domains.voice.voice import VoiceGeneration
from app.domains.caption.repository import CaptionRepository
from app.domains.caption.caption import CaptionGeneration
from app.domains.caption.schema import CaptionGenerationCreate

import json
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

from app.domains.screenplays.repository import ScreenplayRepository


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

class CaptionScreenplayNotFoundError(Exception):
    """Raised when a screenplay does not exist or is not accessible."""


class CaptionExportNotReadyError(Exception):
    """Raised when no completed caption generations are available for export."""


class CaptionService:
    def __init__(self, db: Session):
        self.db = db
        self.voice_repository = VoiceRepository(db)
        self.caption_repository = CaptionRepository(db)
        self.screenplay_repository = ScreenplayRepository(db)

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

    @staticmethod
    def _format_srt_timestamp(seconds: float) -> str:
        """Convert seconds into the SRT timestamp format."""

        total_milliseconds = round(seconds * 1000)

        hours, remainder = divmod(total_milliseconds, 3_600_000)
        minutes, remainder = divmod(remainder, 60_000)
        whole_seconds, milliseconds = divmod(remainder, 1000)

        return (
            f"{hours:02d}:"
            f"{minutes:02d}:"
            f"{whole_seconds:02d},"
            f"{milliseconds:03d}"
        )

    @classmethod
    def _segments_to_srt(cls, segments: list) -> str:
        """Convert caption segments into SRT content."""

        entries = []

        for segment in segments:
            if not isinstance(segment, dict):
                continue

            text = segment.get("text")
            start = segment.get("start")
            end = segment.get("end")

            if not isinstance(text, str) or not text.strip():
                continue

            if (
                isinstance(start, bool)
                or isinstance(end, bool)
                or not isinstance(start, (int, float))
                or not isinstance(end, (int, float))
            ):
                continue

            if start < 0 or end <= start:
                continue

            entries.append(
                f"{len(entries) + 1}\n"
                f"{cls._format_srt_timestamp(start)} --> "
                f"{cls._format_srt_timestamp(end)}\n"
                f"{text.strip()}"
            )

        return "\n\n".join(entries) + ("\n" if entries else "")

    def export_by_screenplay_id(
        self,
        screenplay_id: int,
        user_id: int,
    ) -> BytesIO:
        """Export completed caption generations as a ZIP archive."""

        # 1. Validate screenplay ownership.
        screenplay = self.screenplay_repository.get_by_id(
            screenplay_id=screenplay_id,
            user_id=user_id,
        )

        if screenplay is None:
            raise CaptionScreenplayNotFoundError(
                "Screenplay not found."
            )

        # 2. Retrieve completed voice generations.
        voice_generations = (
            self.caption_repository.get_completed_voices_by_screenplay_id(
                screenplay_id=screenplay_id,
                user_id=user_id,
            )
        )

        # 3. Select the latest completed voice generation per block.
        latest_voices = {}

        for voice in voice_generations:
            if voice.block_index not in latest_voices:
                latest_voices[voice.block_index] = voice

        # 4. Select the latest completed caption for each voice.
        export_items = []

        for block_index, voice in sorted(latest_voices.items()):
            completed_captions = sorted(
                (
                    caption
                    for caption in voice.caption_generations
                    if caption.status == "completed"
                ),
                key=lambda caption: (
                    caption.created_at,
                    caption.id,
                ),
                reverse=True,
            )

            if not completed_captions:
                continue

            caption = completed_captions[0]

            if not isinstance(caption.segments, list):
                continue

            srt_content = self._segments_to_srt(caption.segments)

            if not srt_content:
                continue

            filename = f"block_{block_index:03d}.srt"

            export_items.append({
                "caption_generation_id": caption.id,
                "voice_generation_id": voice.id,
                "block_index": block_index,
                "filename": filename,
                "segments": len(srt_content.strip().split("\n\n")),
                "content": srt_content,
            })

        if not export_items:
            raise CaptionExportNotReadyError(
                "No completed caption generations available for export."
            )

        # 5. Create the ZIP archive in memory.
        archive_buffer = BytesIO()
        manifest = []

        with ZipFile(
            archive_buffer,
            mode="w",
            compression=ZIP_DEFLATED,
        ) as archive:

            for item in export_items:
                archive.writestr(
                    f"captions/{item['filename']}",
                    item["content"],
                )

                manifest.append({
                    "caption_generation_id": item["caption_generation_id"],
                    "voice_generation_id": item["voice_generation_id"],
                    "block_index": item["block_index"],
                    "filename": item["filename"],
                    "total_segments": item["segments"],
                })

            manifest_data = {
                "screenplay_id": screenplay_id,
                "total_caption_files": len(manifest),
                "captions": manifest,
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
