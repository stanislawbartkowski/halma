import pytest
from fastapi.testclient import TestClient

from api import app


@pytest.fixture(autouse=True)
def database(monkeypatch, tmp_path):
    """Every test has its own database, never the one with your games."""
    monkeypatch.setattr("storage.DATABASE_URL", f"sqlite:///{tmp_path / 'halma.db'}")


@pytest.fixture
def client():
    """The running server. Opening another TestClient afterwards is like restarting it."""
    with TestClient(app) as client:
        yield client
