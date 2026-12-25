from fastapi import APIRouter, Depends
from loguru import logger

from src.config.env import Config
from src.schemas import AlertRulesIn, AlertsOut, SignupIn, SignupOut
from src.services import rules, signups, spikes
from src.utils.access import admin_key, cron_key, signup_key

router = APIRouter(tags=["Alerts"])


@router.post("/signups", dependencies=[Depends(signup_key)])
async def add_signup(new: SignupIn) -> SignupOut:
    """Someone created an account. The next check tells it, or puts it in a batch."""
    is_waiting = bool(Config.TO) and await signups.add(new)
    return SignupOut(status="waiting" if is_waiting else "ignored")


@router.get("/alerts", dependencies=[Depends(admin_key)])
async def get_alerts() -> AlertsOut:
    return await rules.show()


@router.put("/alerts", dependencies=[Depends(admin_key)])
async def change_alerts(new: AlertRulesIn) -> AlertsOut:
    """Applies to the next check."""
    await rules.change(new)
    return await rules.show()


@router.get("/check", dependencies=[Depends(cron_key)])
async def check() -> dict[str, int]:
    """Vercel asks for it every 15 minutes. It only knows how to do it with a GET."""
    if not Config.TO:
        logger.warning("ALERTS_TO is missing, so nobody is told anything")
        return {"signups": 0, "spikes": 0}
    # First, as reading the traffic depends on someone else
    told = await signups.tell()
    return {"signups": told, "spikes": len(await spikes.check())}
