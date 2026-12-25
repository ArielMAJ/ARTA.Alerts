from datetime import datetime
from typing import Any, Self

from fastapi_async_sqlalchemy import db
from sqlalchemy import DateTime, select
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from src.utils.clock import utc_now


class ModelBase(DeclarativeBase):
    __abstract__ = True

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(), default=utc_now)

    @classmethod
    async def new(cls, **values: Any) -> Self:
        one = cls(**values)
        db.session.add(one)
        await db.session.flush()
        return one

    @classmethod
    async def get(cls, **values: Any) -> Self | None:
        return await db.session.scalar(select(cls).filter_by(**values))

    async def update(self, **values: Any) -> None:
        for name, value in values.items():
            setattr(self, name, value)
        await db.session.flush()
