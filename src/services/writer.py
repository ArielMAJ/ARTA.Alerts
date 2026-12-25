"""What the emails say. ARTA.Notifications gives them the look of the others."""

from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo

from src.config.env import Config
from src.languages import LANGUAGES, closest
from src.schemas import SignupRules
from src.services.mail import Report
from src.services.spike import Spike


def _words() -> dict[str, Any]:
    return LANGUAGES[closest(Config.LANGUAGE)]


def _time(moment: datetime) -> str:
    here = moment.replace(tzinfo=UTC).astimezone(ZoneInfo(Config.TIME_ZONE))
    return f"{here:%Y-%m-%d %H:%M}"


def _write(subject: str, title: str, text: str, parts: list[dict]) -> Report:
    words = _words()
    return Report(
        subject=subject,
        title=title,
        text=text,
        button=words["button"],
        ending=words["ending"],
        language=closest(Config.LANGUAGE),
        parts=parts,
    )


def about_signups(
    accounts: list[tuple[int, dict[str, Any]]], chosen: SignupRules
) -> Report:
    words = _words()
    first, last = accounts[0][0], accounts[-1][0]
    names = {
        "count": len(accounts),
        "first": first,
        "last": last,
        "app": _app(accounts[0][1]),
    }
    kind = words["one"] if len(accounts) == 1 else words["many"]
    text = kind["text"].format(**names)
    if last >= chosen.stop_at:
        text = f"{text} {words['last']}"
    return _write(
        kind["subject"].format(**names),
        kind["title"].format(**names),
        text,
        [_account(number, details, words) for number, details in accounts],
    )


def _app(details: dict[str, Any]) -> str:
    return details.get("app_name") or details["app"]


def _account(number: int, details: dict[str, Any], words: dict[str, Any]) -> dict:
    methods, unknown = words["methods"], words["unknown"]
    linked = ", ".join(methods[one] for one in details["linked"])
    said = {
        "email": details["email"],
        "app": _app(details),
        "method": methods[details["method"]],
        "linked": linked or words["none"],
        "other_apps": ", ".join(filter(None, details["other_apps"])) or words["none"],
        "confirmed": words["yes"] if details["is_email_confirmed"] else words["no"],
        "location": details["location"],
        "ip": details["ip"],
        "device": details["device"],
        "language": details["language"],
        "at": _time(datetime.fromisoformat(details["at"])),
    }
    return {
        "title": f"{number}. {details['name'] or unknown}",
        "rows": [(words["fields"][key], said[key] or unknown) for key in said],
    }


def about_spikes(found: list[Spike], began: datetime) -> Report:
    words = _words()
    kinds = {one.kind for one in found}
    projects = list(dict.fromkeys(one.project for one in found))
    said = words["spikes" if len(kinds) > 1 else kinds.pop()]
    names = {"projects": ", ".join(projects), "time": _time(began)}
    # A subject has room for some names
    short = f"{projects[0]} +{len(projects) - 1}" if projects[1:] else projects[0]
    return _write(
        said["subject"].format(projects=short),
        said["title"],
        words["when"].format(**names),
        [_spike(one, words) for one in found],
    )


def _spike(one: Spike, words: dict[str, Any]) -> dict:
    fields = words["fields"]
    usual = words["unknown"] if one.usual is None else f"{one.usual:.0f}"
    share = 100 * one.errors / one.requests if one.requests else 0
    rows = [
        (fields["requests"], str(one.requests)),
        (fields["usual"], usual),
        (fields["errors"], f"{one.errors} ({share:.1f}%)"),
    ]
    rows += [(place, str(count)) for place, count in one.places]
    return {"title": f"{one.project}: {words[one.kind]['short']}", "rows": rows}
