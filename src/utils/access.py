"""Who can ask for something. Only other services do, each with its own key."""

import secrets

from fastapi import Header, HTTPException, Request, status

from src.config.env import Config
from src.config.keys import is_known
from src.utils.rate_limits import REQUESTS, WRONG_KEYS, address_of


def _refuse(request: Request) -> HTTPException:
    WRONG_KEYS.consume(address_of(request))
    return HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong or missing key")


def signup_key(request: Request, api_key: str = Header("", alias="API-KEY")) -> None:
    if not is_known(Config.SIGNUP_KEYS, api_key):
        raise _refuse(request)
    REQUESTS.consume("signups")


def admin_key(request: Request, api_key: str = Header("", alias="API-KEY")) -> None:
    if not is_known(Config.ADMIN_KEYS, api_key):
        raise _refuse(request)
    REQUESTS.consume("admin")


def cron_key(request: Request, authorization: str = Header("")) -> None:
    right = f"Bearer {Config.CRON_SECRET}".encode()
    if not Config.CRON_SECRET or not secrets.compare_digest(
        authorization.encode(), right
    ):
        raise _refuse(request)
