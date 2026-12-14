from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient


@contextmanager
def api_client(url: str, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    """The API on a fresh, seeded database, with recorded AI replies."""
    monkeypatch.setenv("SHETU_ENVIRONMENT", "test")
    monkeypatch.setenv("SHETU_DATABASE_URL", url)
    monkeypatch.setenv("SHETU_AI_PROVIDER", "replay")
    monkeypatch.setenv("SHETU_AI_RECORD", "false")

    from shetu_api import config, db
    from shetu_api.ai import gateway

    for cached in (config.get_settings, db.get_engine, db.get_sessionmaker, gateway.get_gateway):
        cached.cache_clear()

    from shetu_api import quota
    from shetu_api.main import create_app

    quota.reset()

    with TestClient(create_app()) as c:
        yield c

    db.get_engine().dispose()
    for cached in (config.get_settings, db.get_engine, db.get_sessionmaker, gateway.get_gateway):
        cached.cache_clear()


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    with api_client(f"sqlite:///{tmp_path / 'test.db'}", monkeypatch) as c:
        yield c


Clock = Callable[[int], None]


@pytest.fixture
def later(monkeypatch: pytest.MonkeyPatch) -> Clock:
    """Let a number of days pass for the API."""
    from shetu_api import services

    def go(days: int) -> None:
        monkeypatch.setattr(services, "today", lambda: date.today() + timedelta(days=days))

    return go


def as_(persona: str) -> dict[str, str]:
    from shetu_api.auth import issue_token

    return {"Authorization": f"Bearer {issue_token(persona)}"}


def approve(client: TestClient, leave: str, who: dict[str, str]) -> Any:
    """Approve a leave's plan as it stands now. Someone who may not read it sends a made-up one."""
    seen = client.get(leave, headers=who).json()
    body = {"plan_version": seen.get("plan_version", "unknown")}
    return client.post(f"{leave}/cover/approve", headers=who, json=body)
