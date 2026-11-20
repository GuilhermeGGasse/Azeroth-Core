
"""Background worker for research processing."""

import asyncio
import logging
from datetime import datetime, timezone
from typing import Callable

from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.connection import SessionLocal
from app.domains.researches.repository import ResearchRepository
from app.domains.researches.research import Research
from app.orchestrate.rag_service import RAGService


logger = logging.getLogger(__name__)


NO_KNOWLEDGE_MESSAGE = (
    "A base de conhecimento não contém informações relevantes "
    "suficientes para responder a esta consulta."
)


class ResearchWorker:
    """Processes pending research tasks using the RAG pipeline."""

    def __init__(
        self,
        *,
        session_factory: Callable[[], Session] = SessionLocal,
        poll_interval: float = settings.RESEARCH_POLL_INTERVAL,
        processing_timeout_seconds: int = (
            settings.RESEARCH_PROCESSING_TIMEOUT
        ),
        max_attempts: int = settings.RESEARCH_MAX_ATTEMPTS,
        min_similarity: float = settings.RESEARCH_MIN_SIMILARITY,
    ) -> None:
        if poll_interval <= 0:
            raise ValueError("Poll interval must be greater than zero.")

        if processing_timeout_seconds <= 0:
            raise ValueError(
                "Processing timeout must be greater than zero."
            )

        if max_attempts <= 0:
            raise ValueError("Maximum attempts must be greater than zero.")

        if not 0 <= min_similarity <= 1:
            raise ValueError(
                "Minimum similarity must be between 0 and 1."
            )

        self.session_factory = session_factory
        self.poll_interval = poll_interval
        self.processing_timeout_seconds = processing_timeout_seconds
        self.max_attempts = max_attempts
        self.min_similarity = min_similarity

    def _claim_next_research(self) -> dict | None:
        """Recover stale tasks and claim one pending research."""

        db = self.session_factory()

        try:
            repository = ResearchRepository(db)

            recovered_count = repository.recover_stale_researches(
                timeout_seconds=self.processing_timeout_seconds,
                max_attempts=self.max_attempts,
            )

            if recovered_count:
                logger.info(
                    "Recovered %s stale research task(s).",
                    recovered_count,
                )

            research = repository.claim_next_pending()

            task = None

            if research is not None:
                task = {
                    "id": research.id,
                    "query": research.query,
                }

            db.commit()

            return task

        except Exception:
            db.rollback()
            raise

        finally:
            db.close()

    async def _process_research(self, query: str) -> str:
        """Execute the RAG pipeline for one research query."""

        db = self.session_factory()
        rag_service = None

        try:
            rag_service = RAGService(
                session=db,
                min_similarity=self.min_similarity,
                model=settings.LLM_MODEL,
            )

            response, retrieved_chunks = (
                await rag_service.answer_with_diagnostics(query)
            )

            if not retrieved_chunks:
                logger.info(
                    "No relevant knowledge found for research query."
                )
                return NO_KNOWLEDGE_MESSAGE

            return response

        finally:
            try:
                if rag_service is not None:
                    await rag_service.close()
            finally:
                db.close()

    def _mark_completed(
        self,
        research_id: int,
        result: str,
    ) -> None:
        """Persist a successfully completed research."""

        db = self.session_factory()

        try:
            research = db.get(Research, research_id)

            if research is None:
                raise RuntimeError(
                    f"Research {research_id} was not found."
                )

            research.result = result
            research.status = "completed"
            research.completed_at = datetime.now(timezone.utc)
            research.started_at = None
            research.error_message = None

            db.commit()

        except Exception:
            db.rollback()
            raise

        finally:
            db.close()

    def _mark_failed(
        self,
        research_id: int,
        error: Exception,
    ) -> None:
        """Persist a failure and schedule another attempt if possible."""

        db = self.session_factory()

        try:
            research = db.get(Research, research_id)

            if research is None:
                raise RuntimeError(
                    f"Research {research_id} was not found."
                )

            should_retry = research.attempts < self.max_attempts

            research.status = "pending" if should_retry else "failed"
            research.error_message = str(error)
            research.started_at = None

            if not should_retry:
                research.completed_at = None

            db.commit()

            if should_retry:
                logger.warning(
                    "Research %s will be retried "
                    "(attempt %s of %s).",
                    research_id,
                    research.attempts,
                    self.max_attempts,
                )
            else:
                logger.error(
                    "Research %s permanently failed after %s attempts.",
                    research_id,
                    research.attempts,
                )

        except Exception:
            db.rollback()
            raise

        finally:
            db.close()

    async def process_next(self) -> bool:
        """
        Process one pending research.

        Returns True when a task was claimed, False when the queue is empty.
        """

        task = self._claim_next_research()

        if task is None:
            return False

        research_id = task["id"]
        query = task["query"]

        try:
            result = await self._process_research(query)

            self._mark_completed(
                research_id=research_id,
                result=result,
            )

        except Exception as exc:
            logger.exception(
                "Research processing %s failed.",
                research_id,
            )

            self._mark_failed(research_id, exc)

            return True

        logger.info(
            "Research %s completed successfully.",
            research_id,
        )

        return True

    async def run_forever(self) -> None:
        """Continuously process pending research tasks."""

        logger.info("ResearchWorker started.")

        try:
            while True:
                try:
                    processed = await self.process_next()

                    if not processed:
                        await asyncio.sleep(self.poll_interval)

                except asyncio.CancelledError:
                    raise

                except Exception:
                    logger.exception(
                        "Unexpected ResearchWorker error."
                    )
                    await asyncio.sleep(self.poll_interval)

        finally:
            logger.info("ResearchWorker stopped.")
