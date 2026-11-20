
import asyncio
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app


class FakeResearchWorker:
    def __init__(self):
        self.started = False
        self.stopped = False

    async def run_forever(self):
        self.started = True

        try:
            await asyncio.Event().wait()
        finally:
            self.stopped = True


def test_lifespan_starts_and_stops_research_worker():
    worker = FakeResearchWorker()

    with patch(
        "app.main.ResearchWorker",
        return_value=worker,
    ):
        with TestClient(app) as client:
            assert worker.started is True

            response = client.get("/health")

            assert response.status_code == 200
            assert response.json() == {"status": "ok"}

        assert worker.stopped is True
