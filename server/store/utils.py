"""Shared helpers used by both MockStore and SheetsStore."""

from datetime import datetime, timezone, timedelta

from .. import config


def now_iso() -> str:
    """Current UTC time as an ISO-8601 string (stored in all timestamp fields)."""
    return datetime.now(timezone.utc).isoformat()


def local_today() -> str:
    """Today's date string in the farm's local timezone (TZ_OFFSET_HOURS).

    Used for the 'done today?' check so recurring tasks reset at local
    midnight rather than UTC midnight (which is 7 AM in Thailand).
    """
    local_tz = timezone(timedelta(hours=config.TZ_OFFSET_HOURS))
    return datetime.now(local_tz).date().isoformat()


def ts_to_local_date(iso_ts: str) -> str:
    """Convert a stored UTC ISO timestamp to a local date string."""
    local_tz = timezone(timedelta(hours=config.TZ_OFFSET_HOURS))
    dt = datetime.fromisoformat(iso_ts)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(local_tz).date().isoformat()
