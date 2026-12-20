"""Analytics, activity log, and storage status API routes."""
from flask import Blueprint, current_app, jsonify, request
from flask_login import current_user, login_required
from app.models.activity_log import ActivityLog
from app.services.analytics_service import build_user_analytics
from app.services.storage_service import get_storage_service

analytics_bp = Blueprint("analytics", __name__)


@analytics_bp.route("/api/analytics", methods=["GET"])
@login_required
def get_analytics():
    data = build_user_analytics(
        current_user,
        default_quota_mb=current_app.config.get("DEFAULT_USER_QUOTA_MB", 100),
    )
    data["storage"] = get_storage_service().status()
    return jsonify(data)


@analytics_bp.route("/api/activity", methods=["GET"])
@login_required
def get_activity():
    action = (request.args.get("action") or "").strip().upper()
    resource_type = (request.args.get("resource_type") or "").strip().lower()
    limit = min(max(request.args.get("limit", 100, type=int), 1), 500)

    query = ActivityLog.query.filter_by(user_id=current_user.id)
    if action:
        query = query.filter_by(action=action)
    if resource_type:
        query = query.filter_by(resource_type=resource_type)

    logs = query.order_by(ActivityLog.created_at.desc()).limit(limit).all()
    return jsonify({"logs": [entry.to_dict() for entry in logs], "count": len(logs)})


@analytics_bp.route("/api/storage/status", methods=["GET"])
@login_required
def get_storage_status():
    return jsonify(get_storage_service().status())
