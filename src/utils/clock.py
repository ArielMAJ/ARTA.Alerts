from datetime import UTC, datetime


def utc_now() -> datetime:
    """As the database keeps it, without the zone."""
    return datetime.now(UTC).replace(tzinfo=None)
