
import pytest

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.auth.routes import router
from app.database.connection import get_db


@pytest.fixture
def app():
    application = FastAPI()
    application.include_router(router)

    return application


@pytest.fixture
def client(app, db_session):
    app.dependency_overrides[get_db] = lambda: db_session

    yield TestClient(app)

    app.dependency_overrides.clear()
