"""Background worker for caption generation tasks."""

import logging
from threading import Event
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from sqlalchemy.orm import Session

from app.database.connection import SessionLocal
from app.domains.caption.caption import CaptionGeneration
from app.domains.caption.repository import CaptionRepository
from app.orchestrate.caption.caption_generator import CaptionGenerator


logger = logging.getLogger(__name__)


class CaptionMaker:
    """Processes queued caption generation tasks."""

    def __init__(
        self,
        *,
        session_factory: Callable[[], Session] = SessionLocal,
        generator: CaptionGenerator | None = None,
        poll_interval: float = 5.0,
        processing_timeout_seconds: int = 1800,
        max_attempts: int = 3,
        language: str | None = None,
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
        self.generator = generator or CaptionGenerator()
        self.poll_interval = poll_interval
        self.processing_timeout_seconds = processing_timeout_seconds
        self.max_attempts = max_attempts
        self.language = language
        self._stop_event = Event()

    def _claim_next_generation(self) -> dict | None:
        """Recover stale tasks and atomically claim one queued generation."""
        db = self.session_factory()

        try:
            repository = CaptionRepository(db)

            recovered_count = repository.recover_stale_generations(
                timeout_seconds=self.processing_timeout_seconds,
                max_attempts=self.max_attempts,
            )

            if recovered_count:
                logger.info(
                    "Recovered %s stale caption generation(s).",
                    recovered_count,
                )

            generation = repository.claim_next_queued()
            task = None

            if generation is not None:
                # Read the related audio path while the session is still open.
                audio_path = generation.voice_generation.audio_path
                task = {
                    "id": generation.id,
                    "audio_path": audio_path,
                }

            # Persist both stale-task recovery and the claim.
            db.commit()
            return task

        except Exception:
            db.rollback()
            raise

        finally:
            db.close()

    def _mark_failed(self, generation_id: int, error: Exception) -> None:
        """Persist a failure and requeue it while attempts remain."""
        db = self.session_factory()

        try:
            generation = db.get(CaptionGeneration, generation_id)

            if generation is None:
                raise RuntimeError(
                    f"Caption generation {generation_id} was not found."
                )

            should_retry = generation.attempts < self.max_attempts
            repository = CaptionRepository(db)

            repository.update(
                generation,
                status="queued" if should_retry else "failed",
                error_message=str(error),
            )

            if should_retry:
                generation.started_at = None

            db.commit()

            if should_retry:
                logger.warning(
                    "Caption generation %s will be retried "
                    "(attempt %s of %s).",
                    generation_id,
                    generation.attempts,
                    self.max_attempts,
                )
            else:
                logger.error(
                    "Caption generation %s permanently failed.",
                    generation_id,
                )

        except Exception:
            db.rollback()
            raise

        finally:
            db.close()

    def _mark_completed(
        self,
        generation_id: int,
        segments: list[dict],
    ) -> None:
        """Persist the generated caption segments."""
        db = self.session_factory()

        try:
            generation = db.get(CaptionGeneration, generation_id)

            if generation is None:
                raise RuntimeError(
                    f"Caption generation {generation_id} was not found."
                )

            CaptionRepository(db).update(
                generation,
                segments=segments,
                status="completed",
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

        Returns True when a task was claimed, or False when the queue is empty.
        """
        task = self._claim_next_generation()

        if task is None:
            return False

        generation_id = task["id"]
        audio_path = task["audio_path"]

        try:
            if not audio_path:
                raise FileNotFoundError(
                    f"Audio path is missing for caption generation {generation_id}."
                )

            segments = self.generator.generate(
                audio_path=Path(audio_path),
                language=self.language,
            )

            self._mark_completed(generation_id, segments)

        except Exception as exc:
            logger.exception(
                "Caption generation %s failed.",
                generation_id,
            )

            try:
                self._mark_failed(generation_id, exc)
            except Exception:
                logger.exception(
                    "Failed to persist error for caption generation %s.",
                    generation_id,
                )
                raise

            return True

        logger.info(
            "Caption generation %s completed successfully (%s segments).",
            generation_id,
            len(segments),
        )
        return True

    def stop(self) -> None:
        """Request a graceful shutdown after the current task finishes."""
        self._stop_event.set()

    def run_forever(self) -> None:
        """Continuously process queued generations until stop is requested."""
        logger.info("CaptionMaker worker started.")

        try:
            while not self._stop_event.is_set():
                try:
                    processed = self.process_next()

                    if not processed:
                        self._stop_event.wait(self.poll_interval)

                except Exception:
                    logger.exception("Unexpected CaptionMaker worker error.")
                    self._stop_event.wait(self.poll_interval)

        finally:
            logger.info("CaptionMaker worker stopped.")
