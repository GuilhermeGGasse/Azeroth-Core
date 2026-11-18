
from fastapi import FastAPI

from app.auth.routes import router as auth_router
from app.domains.projects.router import router as projects_router
from app.domains.researches.router import router as researches_router
from app.domains.ideas.router import router as ideas_router
from app.domains.screenplays.router import router as screenplays_router
from app.domains.voice.router import router as voices_router


app = FastAPI(
    title="AzerothCore API",
    description="Backend API for the AzerothCore project.",
    version="0.1.0",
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
