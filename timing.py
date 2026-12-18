from datetime import datetime, timedelta, timezone


def utc_now() -> datetime:
    """Return current UTC datetime with microsecond precision stripped."""
    return datetime.now(timezone.utc).replace(microsecond=0)


def parse_iso(ts: str) -> datetime:
    """Parse an ISO-8601 timestamp or HTML datetime-local string into UTC datetime."""
    cleaned = ts.strip()
    if cleaned.endswith("Z"):
        cleaned = cleaned[:-1] + "+00:00"
    dt = datetime.fromisoformat(cleaned)
    if dt.tzinfo is None:
        # Treat naive timestamps (e.g. from datetime-local inputs) as local time -> UTC
        local_tz = datetime.now().astimezone().tzinfo
        dt = dt.replace(tzinfo=local_tz).astimezone(timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    return dt


def to_utc_iso(dt: datetime) -> str:
    """Format a datetime as UTC ISO-8601."""
    return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat()


def to_local_input_value(ts: str) -> str:
    """Convert stored UTC ISO timestamp to HTML datetime-local value (YYYY-MM-DDTHH:MM)."""
    dt = parse_iso(ts).astimezone()
    return dt.strftime("%Y-%m-%dT%H:%M")


def to_local_display(ts: str | None) -> str:
    """Format stored UTC ISO timestamp for human-friendly display in local time."""
    if not ts:
        return "—"
    dt = parse_iso(ts).astimezone()
    return dt.strftime("%d %b %Y, %I:%M %p")


def compute_attempt_deadline(
    started_at: datetime,
    time_limit_min: int,
    closes_at: str,
) -> datetime:
    """Compute server-enforced deadline as min(started_at + time_limit, quiz closes_at)."""
    duration_end = started_at + timedelta(minutes=int(time_limit_min))
    quiz_close = parse_iso(closes_at)
    return min(duration_end, quiz_close)


def remaining_seconds(deadline_at: str, now: datetime | None = None) -> int:
    """Return remaining seconds until deadline_at, clamped at 0."""
    current = now or utc_now()
    delta = (parse_iso(deadline_at) - current).total_seconds()
    return max(0, int(delta))


def is_deadline_passed(deadline_at: str, now: datetime | None = None) -> bool:
    """Return True strictly when current server time has passed deadline_at."""
    current = now or utc_now()
    return current > parse_iso(deadline_at)


def is_quiz_open(
    opens_at: str,
    closes_at: str,
    status: str,
    now: datetime | None = None,
) -> tuple[bool, str]:
    """Check whether a quiz is currently open for starting an attempt."""
    if status != "published":
        return False, "Quiz is not currently published."
    current = now or utc_now()
    open_dt = parse_iso(opens_at)
    close_dt = parse_iso(closes_at)
    if current < open_dt:
        return False, "Quiz has not opened yet."
    if current > close_dt:
        return False, "Quiz deadline has already passed."
    return True, "Open"
