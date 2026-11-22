
"""Background worker for voice generation tasks."""

import logging
from threading import Event
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from sqlalchemy.orm import Session

from app.database.connection import SessionLocal
from app.domains.voice.repository import VoiceRepository
from app.domains.voice.voice import VoiceGeneration
from app.orchestrate.voice.providers.base import (
    TTSRequest,
    TTSTemporaryError,
)
from app.orchestrate.voice.voice_generator import VoiceGenerator


logger = logging.getLogger(__name__)


class VoiceMaker:
    """Processes queued voice generation tasks."""

    def __init__(
        self,
        *,
        session_factory: Callable[[], Session] = SessionLocal,
        generator: VoiceGenerator | None = None,
        output_dir: Path = Path("storage/voice"),
        poll_interval: float = 5.0,
        processing_timeout_seconds: int = 10800,
        max_attempts: int = 3,
    ) -> None:
        if poll_interval <= 0:
            raise ValueError("Poll interval must be greater than zero.")

        if processing_timeout_seconds <= 0:
            raise ValueError(
                "Processing timeout must be greater than zero."
            )

        if max_attempts <= 0:
            raise ValueError("Maximum attempts must be greater than zero.")

        self.session_factory = session_factory
        self.generator = generator or VoiceGenerator()
        self.output_dir = Path(output_dir)
        self.poll_interval = poll_interval
        self.processing_timeout_seconds = processing_timeout_seconds
        self.max_attempts = max_attempts
        self._stop_event = Event()

    def _claim_next_generation(self) -> dict | None:
        """Recover stale tasks and claim one queued generation."""

        db = self.session_factory()

        try:
            repository = VoiceRepository(db)

            recovered_count = repository.recover_stale_generations(
                timeout_seconds=self.processing_timeout_seconds,
                max_attempts=self.max_attempts,
            )

            if recovered_count:
                logger.info(
                    "Recovered %s stale voice generation(s).",
                    recovered_count,
                )

            generation = repository.claim_next_queued()

            task = None

            if generation is not None:
                task = {
                    "id": generation.id,
                    "provider": generation.provider,
                    "model": generation.model,
                    "voice_id": generation.voice_id,
                    "language": generation.language,
                    "source_text": generation.source_text,
                }

            # Commit recovery even when no queued task is available.
            db.commit()

            return task

        except Exception:
            db.rollback()
            raise

        finally:
            db.close()

    def _mark_failed(self, generation_id: int, error: Exception) -> None:
        """Persist an error and retry temporary failures when possible."""

        db = self.session_factory()

        try:
            generation = db.get(VoiceGeneration, generation_id)

            if generation is None:
                raise RuntimeError(
                    f"Voice generation {generation_id} was not found."
                )

            should_retry = (
                isinstance(error, TTSTemporaryError)
                and generation.attempts < self.max_attempts
            )

            repository = VoiceRepository(db)
            repository.update(
                generation,
                status="queued" if should_retry else "failed",
                error_message=str(error),
            )

            generation.started_at = None

            db.commit()

            if should_retry:
                logger.warning(
                    "Voice generation %s will be retried "
                    "(attempt %s of %s).",
                    generation_id,
                    generation.attempts,
                    self.max_attempts,
                )
            else:
                logger.error(
                    "Voice generation %s permanently failed.",
                    generation_id,
                )

        except Exception:
            db.rollback()
            raise

        finally:
            db.close()

    def _mark_completed(self, generation_id: int, result) -> None:
        """Persist the successful audio generation metadata."""

        db = self.session_factory()

        try:
            generation = db.get(VoiceGeneration, generation_id)

            if generation is None:
                raise RuntimeError(
                    f"Voice generation {generation_id} was not found."
                )

            VoiceRepository(db).update(
                generation,
                status="completed",
                audio_path=str(result.audio_path),
                audio_format=result.audio_format,
                sample_rate=result.sample_rate,
                duration=result.duration,
                completed_at=datetime.now(timezone.utc),
            )

            db.commit()

        except Exception:
            db.rollback()
            raise

        finally:
            db.close()

    def process_next(self) -> bool:
        """Process one queued generation.

        Returns True when a task was claimed, False when the queue is empty.
        """

        task = self._claim_next_generation()

        if task is None:
            return False

        generation_id = task["id"]
        output_path = self.output_dir / f"{generation_id}.wav"

        request = TTSRequest(
            text=task["source_text"],
            output_path=output_path,
            voice_id=task["voice_id"],
            language=task["language"],
            model=task["model"],
        )

        try:
            result = self.generator.generate(
                request,
                provider_name=task["provider"],
            )

        except Exception as exc:
            logger.exception(
                "Voice generation %s failed.",
                generation_id,
            )

            try:
                self._mark_failed(generation_id, exc)
            except Exception:
                logger.exception(
                    "Failed to persist error for voice generation %s.",
                    generation_id,
                )
                raise

            return True

        self._mark_completed(generation_id, result)

        logger.info(
            "Voice generation %s completed successfully.",
            generation_id,
        )

        return True

    def stop(self) -> None:
        """Request a graceful shutdown after the current task finishes."""
        self._stop_event.set()

    def run_forever(self) -> None:
        """Continuously process queued generations until stop is requested."""

        logger.info("VoiceMaker worker started.")

        try:
            while not self._stop_event.is_set():
                try:
                    processed = self.process_next()

                    if not processed:
                        self._stop_event.wait(self.poll_interval)

                except Exception:
                    logger.exception(
                        "Unexpected VoiceMaker worker error."
                    )
                    self._stop_event.wait(self.poll_interval)

        finally:
            logger.info("VoiceMaker worker stopped.")
