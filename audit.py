from flask import has_request_context, request
from db import get_db, utc_now_iso


def log_audit(
    user_id: int | None,
    action: str,
    entity_type: str,
    entity_id: int | None = None,
    details: str = "",
    ip_address: str | None = None,
    commit: bool = True,
) -> None:
    """Append an immutable entry to the audit_logs table."""
    if ip_address is None:
        if has_request_context():
            ip_address = request.headers.get("X-Forwarded-For", request.remote_addr or "")
            ip_address = ip_address.split(",")[0].strip()
        else:
            ip_address = "system"

    db = get_db()
    db.execute(
        """
        INSERT INTO audit_logs (user_id, action, entity_type, entity_id, details, ip_address, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (user_id, action, entity_type, entity_id, details, ip_address, utc_now_iso()),
    )
    if commit:
        db.commit()
