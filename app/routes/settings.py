"""User profile and storage settings API routes."""
from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required
from app.extensions import db
from app.models.storage_settings import StorageSettings
from app.services.activity_service import log_activity

settings_bp = Blueprint("settings", __name__)


def _ensure_settings() -> StorageSettings:
    if not current_user.storage_settings:
        s = StorageSettings(user_id=current_user.id)
        db.session.add(s)
        db.session.commit()
    return current_user.storage_settings


@settings_bp.route("/api/settings", methods=["GET"])
@login_required
def get_settings():
    s = _ensure_settings()
    return jsonify({"user": current_user.to_dict(), "settings": s.to_dict()})


@settings_bp.route("/api/settings", methods=["PUT"])
@login_required
def update_settings():
    s = _ensure_settings()
    payload = request.get_json(silent=True) or {}

    if "full_name" in payload:
        full_name = str(payload.get("full_name") or "").strip()
        if full_name:
            current_user.full_name = full_name[:120]

    if "quota_mb" in payload:
        try:
            quota_mb = int(payload["quota_mb"])
        except (TypeError, ValueError):
            return jsonify({"error": "Storage quota must be a valid integer (MB)."}), 400
        if quota_mb < 10 or quota_mb > 10240:
            return jsonify({"error": "Storage quota must be between 10 MB and 10240 MB."}), 400
        used_mb = current_user.get_used_bytes() / (1024 * 1024)
        if quota_mb < used_mb:
            return jsonify({"error": f"Quota cannot be lower than current usage ({used_mb:.2f} MB)."}), 400
        s.quota_mb = quota_mb

    if "max_file_size_mb" in payload:
        try:
            max_mb = int(payload["max_file_size_mb"])
        except (TypeError, ValueError):
            return jsonify({"error": "Max file size must be a valid integer (MB)."}), 400
        if max_mb < 1 or max_mb > 500:
            return jsonify({"error": "Max file size must be between 1 MB and 500 MB."}), 400
        s.max_file_size_mb = max_mb

    if "preferred_backend" in payload:
        backend = str(payload["preferred_backend"]).strip().lower()
        if backend not in {"local", "minio"}:
            return jsonify({"error": "Backend must be 'local' or 'minio'."}), 400
        s.preferred_backend = backend

    if "theme" in payload:
        theme = str(payload["theme"]).strip().lower()
        if theme in {"light", "dark"}:
            s.theme = theme

    log_activity(
        user_id=current_user.id,
        action="SETTINGS_UPDATE",
        resource_type="settings",
        resource_name=current_user.username,
        details=f"Updated settings (quota={s.quota_mb}MB, max_file={s.max_file_size_mb}MB, backend={s.preferred_backend})",
        commit=False,
    )
    db.session.commit()

    return jsonify(
        {
            "message": "Settings updated successfully.",
            "user": current_user.to_dict(),
            "settings": s.to_dict(),
        }
    )


@settings_bp.route("/api/settings/password", methods=["PUT"])
@login_required
def change_password():
    payload = request.get_json(silent=True) or {}
    current_pw = payload.get("current_password") or ""
    new_pw = payload.get("new_password") or ""
    confirm_pw = payload.get("confirm_password") or ""

    if not current_user.check_password(current_pw):
        return jsonify({"error": "Current password is incorrect."}), 400
    if len(new_pw) < 8:
        return jsonify({"error": "New password must be at least 8 characters long."}), 400
    if new_pw != confirm_pw:
        return jsonify({"error": "New passwords do not match."}), 400

    current_user.set_password(new_pw)
    log_activity(
        user_id=current_user.id,
        action="SETTINGS_UPDATE",
        resource_type="auth",
        resource_name=current_user.username,
        details="Changed account password",
        commit=False,
    )
    db.session.commit()
    return jsonify({"message": "Password changed successfully."})
