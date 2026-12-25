"""Used by Alembic to change the database."""

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import NullPool, text
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import create_async_engine

import src.database  # noqa: F401  (registers every model)
from src.config.env import Config
from src.database.models.model_base import ModelBase

if context.config.config_file_name is not None:
    # The log of the app stays as it is
    fileConfig(context.config.config_file_name, disable_existing_loggers=False)


def migrate(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=ModelBase.metadata)
    with context.begin_transaction():
        # Many instances can start at the same time, and only one can do it
        connection.execute(text("SELECT pg_advisory_xact_lock(5150006)"))
        context.run_migrations()


async def main() -> None:
    engine = create_async_engine(Config.DATABASE.URL, poolclass=NullPool)
    async with engine.connect() as connection:
        await connection.run_sync(migrate)
    await engine.dispose()


asyncio.run(main())
