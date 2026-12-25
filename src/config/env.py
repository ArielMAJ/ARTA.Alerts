"""Everything that changes between one environment and another."""

import os

from sqlalchemy import URL, AsyncAdaptedQueuePool, NullPool

from src.config.keys import read_hashes

IS_ON_VERCEL = bool(os.getenv("VERCEL"))


def _text(name: str, default: str = "") -> str:
    return os.getenv(name, "").strip() or default


def _is_on(name: str, default: bool = False) -> bool:
    return _text(name, str(default)).lower() == "true"


class Database:
    """The names are the ones that Neon writes in the settings of Vercel."""

    URL = URL.create(
        "postgresql+asyncpg",
        username=_text("POSTGRES_USER", "postgres"),
        password=_text("POSTGRES_PASSWORD", "postgres"),
        # The other one of Neon shares connections, which the locks here can't use
        host=_text("PGHOST_UNPOOLED") or _text("POSTGRES_HOST", "localhost"),
        port=int(_text("POSTGRES_PORT", "5432")),
        database=_text("POSTGRES_DATABASE", "postgres"),
        query={"ssl": "require"} if IS_ON_VERCEL else {},
    )
    # On Vercel each instance does little and then stops
    ENGINE = {
        "poolclass": NullPool if IS_ON_VERCEL else AsyncAdaptedQueuePool,
        "pool_pre_ping": True,
    }


class Config:
    VERSION = "0.1.0"
    HOST = _text("APPLICATION_HOST", "127.0.0.1")
    PORT = int(_text("APPLICATION_PORT", "3000"))
    RELOAD = _is_on("RELOAD")
    LOG_LEVEL = _text("LOG_LEVEL", "INFO")
    ENABLE_DOCS = _is_on("ENABLE_DOCS")

    DATABASE = Database

    # Who is told. Without an address nobody is, and nothing is kept
    TO = _text("ALERTS_TO")
    LINK = _text("ALERTS_LINK")
    """Page of the backoffice where this is changed"""
    LANGUAGE = _text("ALERTS_LANGUAGE", "en")
    TIME_ZONE = _text("ALERTS_TIME_ZONE", "America/Bahia")

    # Hashes of the keys, so that none of them is here
    SIGNUP_KEYS = read_hashes("SIGNUP_KEYS_SHA256")
    """Of who tells about new accounts, such as ARTA.SSO"""
    ADMIN_KEYS = read_hashes("ADMIN_KEYS_SHA256")
    """Of who changes the rules, such as ARTA.Backoffice"""
    CRON_SECRET = _text("CRON_SECRET")
    """Vercel sends it to begin each check"""

    NOTIFICATIONS_URL = _text("NOTIFICATIONS_URL").rstrip("/")
    NOTIFICATIONS_KEY = _text("NOTIFICATIONS_API_KEY")
    NOTIFICATIONS_BYPASS = _text("NOTIFICATIONS_BYPASS_SECRET")

    # To read how much each project is used
    VERCEL_TOKEN = _text("VERCEL_METRICS_TOKEN")
    VERCEL_TEAM_ID = _text("VERCEL_METRICS_TEAM_ID")
