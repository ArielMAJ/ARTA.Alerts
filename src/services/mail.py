"""Asks ARTA.Notifications to send the emails. It is the only one that can."""

from dataclasses import dataclass
from datetime import timedelta
from typing import Any

import httpx
from fastapi_async_sqlalchemy import db
from loguru import logger
from sqlalchemy import delete

from src.config.env import Config
from src.database.models.alert_model import DeliveryModel
from src.utils.clock import utc_now

KEPT = timedelta(days=30)


@dataclass(frozen=True)
class Report:
    subject: str
    title: str
    text: str
    button: str
    ending: str
    language: str
    parts: list[dict[str, Any]]


def _body(report: Report, key: str) -> dict[str, Any]:
    """Cut to what fits there, as an email that is refused would never go."""
    return {
        "to": Config.TO,
        "subject": report.subject[:200],
        "title": report.title[:200],
        "text": report.text[:1000],
        "parts": [
            {
                "title": part["title"][:300],
                "rows": [(name[:200], value[:1000]) for name, value in part["rows"]],
            }
            for part in report.parts[:100]
        ],
        "link": Config.LINK or None,
        "button": report.button[:60],
        "ending": report.ending[:300],
        "language": report.language,
        "idempotency_key": key,
    }


async def _ask(body: dict[str, Any]) -> str | None:
    """Why it didn't go."""
    if not (Config.NOTIFICATIONS_URL and Config.NOTIFICATIONS_KEY):
        return "no_mail"
    headers = {"API-KEY": Config.NOTIFICATIONS_KEY}
    if Config.NOTIFICATIONS_BYPASS:
        headers["x-vercel-protection-bypass"] = Config.NOTIFICATIONS_BYPASS
    try:
        # It waits for the mail server
        async with httpx.AsyncClient(timeout=45) as client:
            response = await client.post(
                f"{Config.NOTIFICATIONS_URL}/reports", json=body, headers=headers
            )
    except httpx.HTTPError as error:
        logger.error(f"ARTA.Notifications didn't answer: {type(error).__name__}")
        return "mail_no_answer"
    if response.is_success:
        return None
    logger.error(f"ARTA.Notifications answered {response.status_code}")
    if response.status_code in (409, 504):
        # It may have gone. Asking again gives the same answer, and the next ones would
        # wait behind it forever
        return None
    return "mail_no_answer" if response.status_code in (429, 502) else "mail_refused"


async def send(report: Report, key: str) -> bool:
    """If it went. The same key never goes twice, so it can be asked for again."""
    problem = await _ask(_body(report, key))
    now = utc_now()
    await db.session.execute(
        delete(DeliveryModel).where(DeliveryModel.created_at < now - KEPT)
    )
    await DeliveryModel.new(kind=key.partition(":")[0], problem=problem)
    await db.session.commit()
    return problem is None
