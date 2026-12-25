"""Tests need Postgres, and use its database `alerts_test`: `make up test-database check`.
ARTA.Notifications and Vercel are played by the fakes here."""

import os
from hashlib import sha256

os.environ |= {
    "POSTGRES_DATABASE": os.getenv("POSTGRES_TEST_DATABASE", "alerts_test"),
    "PGHOST_UNPOOLED": "",
}

import httpx
import pytest
from sqlalchemy import NullPool, delete
from sqlalchemy.ext.asyncio import create_async_engine

from src.app import get_app
from src.config.env import Config
from src.database.models.model_base import ModelBase
from src.services import mail, vercel
from src.utils import rate_limits


def hashed(key: str) -> str:
    return sha256(key.encode()).hexdigest()


@pytest.fixture(autouse=True)
def settings(monkeypatch):
    for name, value in {
        "TO": "owner@example.com",
        "LINK": "https://backoffice.example.com/alerts",
        "LANGUAGE": "en",
        "SIGNUP_KEYS": (hashed("sso-key"),),
        "ADMIN_KEYS": (hashed("admin-key"),),
        "CRON_SECRET": "cron-secret",
        "NOTIFICATIONS_URL": "http://notifications",
        "NOTIFICATIONS_KEY": "alerts-key",
        "NOTIFICATIONS_BYPASS": "",
        "VERCEL_TOKEN": "token",
        "VERCEL_TEAM_ID": "team_1",
    }.items():
        monkeypatch.setattr(Config, name, value)
    for limit in (rate_limits.REQUESTS, rate_limits.WRONG_KEYS):
        monkeypatch.setattr(limit, "_windows", {})


class Service:
    """Another one, with what was asked of it and what it answers next."""

    def __init__(self) -> None:
        self.asked: list[httpx.Request] = []
        self.answers: list[httpx.Response | Exception] = []
        self.usual = httpx.Response(200, json={})

    def answer(self, request: httpx.Request) -> httpx.Response:
        self.asked.append(request)
        one = self.answers.pop(0) if self.answers else self.usual
        if isinstance(one, Exception):
            raise one
        return one


def _play(monkeypatch, module) -> Service:
    service, real = Service(), httpx.AsyncClient

    class Module:
        """Only of that module, as the tests use the real client"""

        HTTPError = httpx.HTTPError

        @staticmethod
        def AsyncClient(**more):  # noqa: N802
            return real(transport=httpx.MockTransport(service.answer), **more)

    monkeypatch.setattr(module, "httpx", Module)
    return service


@pytest.fixture
def notifications(monkeypatch) -> Service:
    return _play(monkeypatch, mail)


@pytest.fixture
def metrics(monkeypatch) -> Service:
    return _play(monkeypatch, vercel)


@pytest.fixture(scope="session")
def app():
    return get_app()


@pytest.fixture
async def client(app, notifications):
    engine = create_async_engine(Config.DATABASE.URL, poolclass=NullPool)
    async with engine.begin() as connection:
        for table in ModelBase.metadata.sorted_tables:
            await connection.execute(delete(table))
    await engine.dispose()
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test", timeout=60
    ) as client:
        yield client
