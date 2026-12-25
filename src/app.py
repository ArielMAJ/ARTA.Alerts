from fastapi import FastAPI
from fastapi_async_sqlalchemy import SQLAlchemyMiddleware
from loguru import logger

from src.config.env import Config
from src.config.loguru import logger_config
from src.entrypoints import alerts, monitoring
from src.middleware.logger_middleware import LoggerMiddleware
from src.middleware.protection import Protection

logger.configure(**logger_config())

NEEDED = (
    "TO",
    "SIGNUP_KEYS",
    "ADMIN_KEYS",
    "CRON_SECRET",
    "NOTIFICATIONS_URL",
    "NOTIFICATIONS_KEY",
    "VERCEL_TOKEN",
    "VERCEL_TEAM_ID",
)


def get_app() -> FastAPI:
    # Only other services call this one, never a browser, so it has no CORS headers
    app = FastAPI(
        title="ARTA.Alerts",
        version=Config.VERSION,
        openapi_url="/openapi.json" if Config.ENABLE_DOCS else None,
    )
    app.add_middleware(
        SQLAlchemyMiddleware,
        db_url=Config.DATABASE.URL,
        engine_args=Config.DATABASE.ENGINE,
        commit_on_exit=True,
    )
    app.add_middleware(LoggerMiddleware, logger=logger)
    app.add_middleware(Protection)
    app.include_router(monitoring.router)
    app.include_router(alerts.router)
    for name in NEEDED:
        if not getattr(Config, name):
            logger.warning(f"Without {name}, a part of this doesn't work")
    return app
