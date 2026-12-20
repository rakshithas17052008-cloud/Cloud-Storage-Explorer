"""Activity logging helper service."""
from flask import request, has_request_context
from app.extensions import db
from app.models.activity_log import ActivityLog


def log_activity(
    user_id: int,
    action: str,
    resource_type: str = "file",
    resource_name: str = "",
    details: str = "",
    commit: bool = True,
) -> ActivityLog:
    """Persist an auditable activity entry for a user."""
    ip_addr = ""
    if has_request_context():
        ip_addr = request.headers.get("X-Forwarded-For", request.remote_addr or "")
        if "," in ip_addr:
            ip_addr = ip_addr.split(",")[0].strip()

    entry = ActivityLog(
        user_id=user_id,
        action=action.upper()[:40],
        resource_type=resource_type.lower()[:32],
        resource_name=(resource_name or "")[:255],
        details=(details or "")[:512],
        ip_address=ip_addr[:64],
    )
    db.session.add(entry)
    if commit:
        db.session.commit()
    return entry
