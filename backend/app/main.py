"""FastAPI application entry point."""

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.auth.routes import router as auth_router
from app.core.config import settings
from app.domains.projects.router import router as projects_router
from app.domains.researches.router import router as researches_router
from app.domains.ideas.router import router as ideas_router
from app.domains.screenplays.router import router as screenplays_router
from app.domains.voice.router import router as voices_router
from app.workers.caption_maker import CaptionMaker
from app.workers.research_worker import ResearchWorker
from app.workers.voice_maker import VoiceMaker
from app.domains.caption.router import router as captions_router


logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Start and gracefully stop application background workers."""

    research_worker = ResearchWorker()
    voice_worker = VoiceMaker()
    caption_worker = CaptionMaker()

    research_task = asyncio.create_task(
        research_worker.run_forever(),
        name="research-worker",
    )
    voice_task = asyncio.create_task(
        asyncio.to_thread(voice_worker.run_forever),
        name="voice-worker",
    )
    caption_task = asyncio.create_task(
        asyncio.to_thread(caption_worker.run_forever),
        name="caption-worker",
    )

    logger.info("ResearchWorker background task started.")
    logger.info("VoiceMaker background thread started.")
    logger.info("CaptionMaker background thread started.")

    try:
        yield

    finally:
        # Signal synchronous workers to finish their current task and exit.
        voice_worker.stop()
        caption_worker.stop()

        # The asynchronous research worker can be cancelled directly.
        research_task.cancel()
        research_result = await asyncio.gather(
            research_task,
            return_exceptions=True,
        )
        if research_result and isinstance(
            research_result[0], asyncio.CancelledError
        ):
            logger.info("ResearchWorker background task stopped.")
        elif research_result and isinstance(research_result[0], Exception):
            logger.error(
                "ResearchWorker stopped with an error.",
                exc_info=(
                    type(research_result[0]),
                    research_result[0],
                    research_result[0].__traceback__,
                ),
            )

        # Await thread completion so no worker is left running after shutdown.
        await asyncio.gather(voice_task, caption_task)

        logger.info("Application shutdown completed.")


app = FastAPI(
    title="AzerothCore API",
    description="Backend API for the AzerothCore project.",
    version="0.1.0",
    lifespan=lifespan,
)

origins = [
    origin.strip().rstrip("/")
    for origin in settings.FRONTEND_ORIGINS.split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Routers
app.include_router(auth_router)
app.include_router(projects_router)
app.include_router(researches_router)
app.include_router(ideas_router)
app.include_router(screenplays_router)
app.include_router(voices_router)
app.include_router(captions_router)


# Health check
@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "ok"}
