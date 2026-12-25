from fastapi import APIRouter, HTTPException, Request
from fastapi_async_sqlalchemy import db
from loguru import logger
from sqlalchemy import text

from src.utils.rate_limits import REQUESTS, address_of

router = APIRouter(tags=["Monitoring"])


@router.get("/health")
def health() -> dict[str, bool]:
    """It is running."""
    return {"healthy": True}


@router.get("/ready")
async def ready(request: Request) -> dict[str, bool]:
    """What it depends on works too."""
    REQUESTS.consume(address_of(request))
    try:
        await db.session.execute(text("SELECT 1"))
    except Exception as error:
        logger.error(f"The database didn't answer: {type(error).__name__}")
        raise HTTPException(503, "The database didn't answer") from None
    return {"ready": True}
