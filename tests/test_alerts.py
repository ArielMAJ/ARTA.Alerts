import asyncio
import json
from datetime import timedelta

import httpx
import pytest
from sqlalchemy import NullPool, insert, select, update
from sqlalchemy.ext.asyncio import create_async_engine

from src.config.env import Config
from src.database.models.alert_model import (
    CheckModel,
    SignupModel,
    SpikeModel,
    TrafficModel,
)
from src.services import spikes, vercel
from src.services.vercel import CantRead, Use
from src.utils.clock import utc_now

SSO = {"API-KEY": "sso-key"}
ADMIN = {"API-KEY": "admin-key"}
CRON = {"Authorization": "Bearer cron-secret"}
PERSON = {
    "app": "edgesimpy",
    "app_name": "EdgeSimPy.Web",
    "name": "Ana Souza",
    "email": "ana@example.com",
    "method": "password",
    "ip": "203.0.113.7",
    "location": "Salvador, BA, BR",
    "device": "Firefox",
    "language": "pt-BR",
}


@pytest.fixture(autouse=True)
def used(monkeypatch):
    """What Vercel says that was used."""
    now: list[Use] = []

    async def use_of_each(begin, end):
        if now and isinstance(now[0], Exception):
            raise now[0]
        return list(now)

    async def where_it_failed(begin, end):
        return {"api": [("/runs/<b>7</b> (500)", 30)]}

    monkeypatch.setattr(vercel, "use_of_each", use_of_each)
    monkeypatch.setattr(vercel, "where_it_failed", where_it_failed)
    return now


async def database(statement):
    engine = create_async_engine(Config.DATABASE.URL, poolclass=NullPool)
    async with engine.begin() as connection:
        result = await connection.execute(statement)
        rows = result.all() if result.returns_rows else []
    await engine.dispose()
    return rows


async def sign_up(client, account, **more):
    body = {**PERSON, "account": account, **more}
    answer = await client.post("/signups", json=body, headers=SSO)
    assert answer.status_code == 200, answer.text
    return answer.json()["status"]


async def check(client):
    answer = await client.get("/check", headers=CRON)
    assert answer.status_code == 200, answer.text
    return answer.json()


def emails(notifications) -> list[dict]:
    return [json.loads(request.content) for request in notifications.asked]


def text_of(email: dict) -> str:
    parts = (
        "\n".join(
            [part["title"], *(f"{name}: {value}" for name, value in part["rows"])]
        )
        for part in email["parts"]
    )
    return "\n".join([email["title"], email["text"], *parts, email["link"]])


async def test_tells_everything_about_a_new_account(client, notifications):
    linked = {"method": "arta", "linked": ["arta"], "other_apps": ["ARTA Gestão"]}
    assert await sign_up(client, "1", **linked) == "waiting"
    assert emails(notifications) == []  # Who signs up doesn't wait for it
    assert (await check(client))["signups"] == 1
    [message] = emails(notifications)
    assert message["to"] == "owner@example.com"
    assert message["subject"] == "New account in EdgeSimPy.Web (number 1)"
    text = text_of(message)
    for said in (
        "Ana Souza",
        "ana@example.com",
        "203.0.113.7",
        "Salvador, BA, BR",
        "Firefox",
        "Registered with: ARTA account",
        "Connected accounts: ARTA account",
        "Same email also in: ARTA Gestão",
        "Email confirmed: Not yet",
        "https://backoffice.example.com/alerts",
    ):
        assert said in text


async def test_forgets_the_person_after_telling(client, notifications):
    await sign_up(client, "1")
    await check(client)
    assert await database(select(SignupModel.number, SignupModel.details)) == [
        (1, None)
    ]
    await check(client)
    assert len(emails(notifications)) == 1


async def test_what_is_missing_is_not_known(client, notifications):
    await sign_up(client, "1", ip=None, location=None, device=None)
    await check(client)
    assert "IP address: Not known" in text_of(emails(notifications)[0])


async def test_connecting_before_the_email_changes_it(client, notifications):
    await sign_up(client, "1")
    assert await sign_up(client, "1", linked=["google"]) == "waiting"
    await check(client)
    assert "Connected accounts: Google" in text_of(emails(notifications)[0])
    assert await sign_up(client, "1", linked=["arta"]) == "ignored"


async def test_batches(client, notifications):
    chosen = {"each_until": 1, "batch": 3, "batch_until": 4, "stop_at": 6}
    body = {"signups": chosen, "changed_by": "arta:1"}
    assert (await client.put("/alerts", json=body, headers=ADMIN)).status_code == 200
    for number in range(1, 4):
        await sign_up(client, str(number), name=f"Person {number}")
    assert (await check(client))["signups"] == 1
    state = (await client.get("/alerts", headers=ADMIN)).json()
    assert (state["signups_so_far"], state["signups_waiting"]) == (3, 2)
    for number in range(4, 9):
        said = await sign_up(client, str(number), name=f"Person {number}")
        assert said == ("waiting" if number <= 6 else "ignored")
    assert (await check(client))["signups"] == 2
    second, last = emails(notifications)[1:]
    assert second["subject"] == "3 new accounts (2 to 4)"
    assert all(f"{n}. Person {n}" in text_of(second) for n in (2, 3, 4))
    assert "last email about new accounts" in text_of(last)
    assert "Person 7" not in text_of(last)


async def test_off_keeps_nothing(client, notifications):
    await sign_up(client, "1")
    body = {"signups": {"enabled": False}, "changed_by": "arta:1"}
    await client.put("/alerts", json=body, headers=ADMIN)
    assert await sign_up(client, "2") == "ignored"
    assert (await check(client))["signups"] == 0
    assert await database(select(SignupModel.details)) == [(None,)]


async def test_without_an_address_nothing_is_kept(client, monkeypatch):
    monkeypatch.setattr(Config, "TO", "")
    assert await sign_up(client, "1") == "ignored"


@pytest.mark.parametrize("key", ["", "sso-key", "wrong"])
async def test_only_the_backoffice_changes_it(client, key):
    headers = {"API-KEY": key}
    assert (await client.get("/alerts", headers=headers)).status_code == 401
    body = {"changed_by": "x"}
    assert (await client.put("/alerts", json=body, headers=headers)).status_code == 401


@pytest.mark.parametrize("secret", ["", "Bearer ", "Bearer wrong"])
async def test_only_vercel_begins_a_check(client, monkeypatch, secret):
    headers = {"Authorization": secret}
    assert (await client.get("/check", headers=headers)).status_code == 401
    monkeypatch.setattr(Config, "CRON_SECRET", "")
    assert (await client.get("/check", headers=headers)).status_code == 401


async def test_only_the_sso_adds_accounts(client):
    body = {**PERSON, "account": "1"}
    answer = await client.post("/signups", json=body, headers=ADMIN)
    assert answer.status_code == 401


async def test_refuses_rules_out_of_order(client):
    body = {"signups": {"each_until": 500}, "changed_by": "arta:1"}
    assert (await client.put("/alerts", json=body, headers=ADMIN)).status_code == 422


async def usual(requests: int, checks: int = spikes.ENOUGH) -> None:
    now = spikes.last_window(utc_now())
    moments = [now - spikes.WINDOW * (n + 1) for n in range(checks)]
    stamp = {"created_at": now}
    await database(
        insert(CheckModel).values([{"began_at": m, **stamp} for m in moments])
    )
    await database(
        insert(TrafficModel).values(
            [
                {
                    "project": "api",
                    "began_at": m,
                    "requests": requests,
                    "errors": 0,
                    **stamp,
                }
                for m in moments
            ]
        )
    )


async def test_tells_a_traffic_spike(client, notifications, used):
    await usual(100)
    used.append(Use("api", 900, 0))
    assert (await check(client))["spikes"] == 1
    [message] = emails(notifications)
    assert message["subject"] == "Traffic spike in api"
    assert "Requests: 900" in text_of(message) and "Usual: 100" in text_of(message)


async def test_the_usual_traffic_says_nothing(client, notifications, used):
    await usual(400)
    used.append(Use("api", 900, 0))
    assert (await check(client))["spikes"] == 0
    assert emails(notifications) == []


async def test_says_where_the_errors_are(client, notifications, used):
    used.append(Use("api", 100, 30))
    assert (await check(client))["spikes"] == 1
    [message] = emails(notifications)
    assert message["subject"] == "Errors in api"
    assert "Errors: 30 (30.0%)" in text_of(message)
    assert "/runs/<b>7</b> (500): 30" in text_of(message)


async def _again(client) -> dict:
    """As if the check before was of other minutes."""
    earlier = CheckModel.began_at - timedelta(minutes=15)
    await database(update(CheckModel).values(began_at=earlier))
    earlier = TrafficModel.began_at - timedelta(minutes=15)
    await database(update(TrafficModel).values(began_at=earlier))
    return await check(client)


async def test_one_problem_is_one_email_for_some_hours(client, notifications, used):
    used.append(Use("api", 100, 30))
    await check(client)
    assert (await check(client))["spikes"] == 0  # The same minutes
    assert (await _again(client))["spikes"] == 0
    assert len(emails(notifications)) == 1
    long_ago = SpikeModel.created_at - timedelta(hours=4)
    await database(update(SpikeModel).values(created_at=long_ago))
    assert (await _again(client))["spikes"] == 1


async def test_says_why_it_cant_read(client, used):
    used.append(CantRead("refused"))
    assert (await check(client))["spikes"] == 0
    assert (await client.get("/alerts", headers=ADMIN)).json()["problem"] == "refused"
    # The same minutes can still be read
    used[:] = [Use("api", 10, 0)]
    await check(client)
    state = (await client.get("/alerts", headers=ADMIN)).json()
    assert state["problem"] is None and state["checked_at"]


async def test_forgets_old_traffic(client, used):
    await usual(1, checks=3)
    await database(
        update(TrafficModel).values(began_at=TrafficModel.began_at - timedelta(days=8))
    )
    await check(client)
    assert await database(select(TrafficModel.id)) == []


async def test_what_notifications_gets(client, notifications, monkeypatch):
    monkeypatch.setattr(Config, "NOTIFICATIONS_BYPASS", "open")
    await sign_up(client, "1", name="Ana\r\nBcc: a@example.com " + "x" * 400)
    await check(client)
    [request] = notifications.asked
    assert str(request.url) == "http://notifications/reports"
    assert request.headers["api-key"] == "alerts-key"
    assert request.headers["x-vercel-protection-bypass"] == "open"
    [email] = emails(notifications)
    assert email["idempotency_key"] == "signups:1-1"
    # Cut to what fits there, and in one line
    [part] = email["parts"]
    assert len(part["title"]) == 300 and "\n" not in part["title"]


@pytest.mark.parametrize(
    ("answer", "problem"),
    [
        (httpx.Response(502), "mail_no_answer"),
        (httpx.Response(429), "mail_no_answer"),
        (httpx.ConnectError("no"), "mail_no_answer"),
        (httpx.Response(401), "mail_refused"),
        (httpx.Response(403), "mail_refused"),
    ],
)
async def test_an_email_that_fails_goes_later(client, notifications, answer, problem):
    await sign_up(client, "1")
    notifications.answers.append(answer)
    assert (await check(client))["signups"] == 0
    state = (await client.get("/alerts", headers=ADMIN)).json()
    assert (state["mail_problem"], state["signups_waiting"]) == (problem, 1)
    assert (await check(client))["signups"] == 1
    state = (await client.get("/alerts", headers=ADMIN)).json()
    assert (state["mail_problem"], state["signups_waiting"]) == (None, 0)


@pytest.mark.parametrize("status", [409, 504])
async def test_one_that_may_have_gone_doesnt_stop_the_next(
    client, notifications, status
):
    await sign_up(client, "1")
    notifications.answers.append(httpx.Response(status))
    await check(client)
    await sign_up(client, "2")
    await check(client)
    keys = [email["idempotency_key"] for email in emails(notifications)]
    assert keys == ["signups:1-1", "signups:2-2"]


async def test_says_when_it_has_no_way_to_send(client, monkeypatch):
    monkeypatch.setattr(Config, "NOTIFICATIONS_KEY", "")
    await sign_up(client, "1")
    assert (await check(client))["signups"] == 0
    state = (await client.get("/alerts", headers=ADMIN)).json()
    assert (state["mail_problem"], state["signups_waiting"]) == ("no_mail", 1)


async def test_accounts_at_the_same_time_have_their_own_numbers(client):
    await asyncio.gather(*(sign_up(client, str(n)) for n in range(12)))
    rows = await database(select(SignupModel.number).order_by(SignupModel.number))
    assert [number for (number,) in rows] == list(range(1, 13))


async def test_refuses_what_is_too_large_and_the_wrong_keys_in_a_row(client):
    async def pieces():
        for _ in range(40):
            yield b"x" * 1024

    answer = await client.post("/signups", content=pieces(), headers=SSO)
    assert answer.status_code == 413
    assert answer.headers["x-content-type-options"] == "nosniff"
    tries = [(await client.get("/alerts")).status_code for _ in range(21)]
    assert (tries[0], tries[-1]) == (401, 429)


async def test_says_if_it_works(client):
    assert (await client.get("/health")).json() == {"healthy": True}
    assert (await client.get("/ready")).json() == {"ready": True}
    assert (await client.get("/openapi.json")).status_code == 404
