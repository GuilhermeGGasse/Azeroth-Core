"""Tests for FastAPI application lifespan and background workers."""

import asyncio
from threading import Event
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app


class FakeResearchWorker:
    """Async stand-in for the research worker."""

    def __init__(self):
        self.started = False
        self.stopped = False

    async def run_forever(self):
        self.started = True
        try:
            await asyncio.Event().wait()
        finally:
            self.stopped = True


class FakePollingWorker:
    """Synchronous stand-in for thread-based workers."""

    def __init__(self):
        self.started = Event()
        self.stop_requested = Event()
        self.stopped = Event()

    def run_forever(self):
        self.started.set()
        try:
            self.stop_requested.wait()
        finally:
            self.stopped.set()

    def stop(self):
        self.stop_requested.set()


def test_lifespan_starts_and_stops_all_workers():
    research_worker = FakeResearchWorker()
    voice_worker = FakePollingWorker()
    caption_worker = FakePollingWorker()

    with (
        patch("app.main.ResearchWorker", return_value=research_worker),
        patch("app.main.VoiceMaker", return_value=voice_worker),
        patch("app.main.CaptionMaker", return_value=caption_worker),
    ):
        with TestClient(app) as client:
            assert research_worker.started is True
            assert voice_worker.started.wait(timeout=2)
            assert caption_worker.started.wait(timeout=2)

            response = client.get("/health")

            assert response.status_code == 200
            assert response.json() == {"status": "ok"}

        assert research_worker.stopped is True
        assert voice_worker.stopped.is_set()
        assert caption_worker.stopped.is_set()
