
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
from app.workers.research_worker import ResearchWorker


logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application background workers."""

    research_worker = ResearchWorker()
    research_task = asyncio.create_task(
        research_worker.run_forever(),
        name="research-worker",
    )

    logger.info("ResearchWorker background task started.")

    try:
        yield

    finally:
        research_task.cancel()

        try:
            await research_task
        except asyncio.CancelledError:
            logger.info("ResearchWorker background task stopped.")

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


# Health check
@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "ok"}
