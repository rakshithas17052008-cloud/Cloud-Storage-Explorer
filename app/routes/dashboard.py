"""Dashboard web page routes."""
from flask import Blueprint, current_app, render_template, request
from flask_login import current_user, login_required
from app.models.activity_log import ActivityLog
from app.models.file_metadata import FileMetadata
from app.models.folder import Folder
from app.services.analytics_service import build_user_analytics
from app.services.storage_service import get_storage_service
from app.utils.file_helpers import CATEGORY_MAP

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/dashboard")
@login_required
def overview():
    analytics = build_user_analytics(
        current_user,
        default_quota_mb=current_app.config.get("DEFAULT_USER_QUOTA_MB", 100),
    )
    storage_status = get_storage_service().status()
    return render_template(
        "dashboard/overview.html",
        analytics=analytics,
        storage_status=storage_status,
        active_page="overview",
    )


@dashboard_bp.route("/files")
@login_required
def my_files():
    folder_id = request.args.get("folder_id", type=int)
    search_q = (request.args.get("q") or "").strip()
    category_filter = (request.args.get("category") or "").strip()
    sort_by = (request.args.get("sort") or "date_desc").strip()

    current_folder = None
    breadcrumbs = []
    if folder_id:
        current_folder = Folder.query.filter_by(id=folder_id, user_id=current_user.id).first()
        if current_folder:
            breadcrumbs = current_folder.get_breadcrumbs()

    # Subfolders in current view
    subfolders_query = Folder.query.filter_by(user_id=current_user.id)
    if not search_q:
        subfolders_query = subfolders_query.filter_by(parent_id=current_folder.id if current_folder else None)
    subfolders = subfolders_query.order_by(Folder.name.asc()).all() if not search_q else []

    # Files query
    files_query = FileMetadata.query.filter_by(user_id=current_user.id)
    if search_q:
        files_query = files_query.filter(FileMetadata.original_filename.ilike(f"%{search_q}%"))
    elif current_folder:
        files_query = files_query.filter_by(folder_id=current_folder.id)
    elif category_filter:
        # When filtering by category from root without searching, show all matching files
        pass
    else:
        files_query = files_query.filter_by(folder_id=None)

    if category_filter:
        files_query = files_query.filter_by(category=category_filter)

    sort_map = {
        "name_asc": FileMetadata.original_filename.asc(),
        "name_desc": FileMetadata.original_filename.desc(),
        "date_asc": FileMetadata.uploaded_at.asc(),
        "date_desc": FileMetadata.uploaded_at.desc(),
        "size_asc": FileMetadata.size_bytes.asc(),
        "size_desc": FileMetadata.size_bytes.desc(),
    }
    files = files_query.order_by(sort_map.get(sort_by, FileMetadata.uploaded_at.desc())).all()
    all_folders = Folder.query.filter_by(user_id=current_user.id).order_by(Folder.name.asc()).all()
    categories = sorted(CATEGORY_MAP.keys()) + ["Other"]

    return render_template(
        "dashboard/files.html",
        files=files,
        subfolders=subfolders,
        all_folders=all_folders,
        current_folder=current_folder,
        breadcrumbs=breadcrumbs,
        search_q=search_q,
        category_filter=category_filter,
        sort_by=sort_by,
        categories=categories,
        active_page="files",
    )


@dashboard_bp.route("/upload")
@login_required
def upload_page():
    folders = Folder.query.filter_by(user_id=current_user.id).order_by(Folder.name.asc()).all()
    analytics = build_user_analytics(
        current_user,
        default_quota_mb=current_app.config.get("DEFAULT_USER_QUOTA_MB", 100),
    )
    allowed_exts = sorted(current_app.config.get("ALLOWED_EXTENSIONS", set()))
    max_file_mb = (
        current_user.storage_settings.max_file_size_mb
        if current_user.storage_settings
        else current_app.config.get("MAX_FILE_SIZE_MB", 25)
    )
    selected_folder_id = request.args.get("folder_id", type=int)
    return render_template(
        "dashboard/upload.html",
        folders=folders,
        analytics=analytics,
        allowed_exts=allowed_exts,
        max_file_mb=max_file_mb,
        selected_folder_id=selected_folder_id,
        active_page="upload",
    )


@dashboard_bp.route("/folders")
@login_required
def folders_page():
    folders = Folder.query.filter_by(user_id=current_user.id).order_by(Folder.created_at.desc()).all()
    return render_template(
        "dashboard/folders.html",
        folders=folders,
        active_page="folders",
    )


@dashboard_bp.route("/analytics")
@login_required
def analytics_page():
    analytics = build_user_analytics(
        current_user,
        default_quota_mb=current_app.config.get("DEFAULT_USER_QUOTA_MB", 100),
    )
    storage_status = get_storage_service().status()
    return render_template(
        "dashboard/analytics.html",
        analytics=analytics,
        storage_status=storage_status,
        active_page="analytics",
    )


@dashboard_bp.route("/activity")
@login_required
def activity_page():
    action_filter = (request.args.get("action") or "").strip().upper()
    resource_filter = (request.args.get("resource_type") or "").strip().lower()

    query = ActivityLog.query.filter_by(user_id=current_user.id)
    if action_filter:
        query = query.filter_by(action=action_filter)
    if resource_filter:
        query = query.filter_by(resource_type=resource_filter)

    logs = query.order_by(ActivityLog.created_at.desc()).limit(200).all()
    available_actions = [
        "UPLOAD", "DOWNLOAD", "DELETE", "RENAME", "MOVE",
        "FOLDER_CREATE", "FOLDER_DELETE", "LOGIN", "LOGOUT",
        "REGISTER", "SETTINGS_UPDATE",
    ]
    return render_template(
        "dashboard/activity.html",
        logs=logs,
        action_filter=action_filter,
        resource_filter=resource_filter,
        available_actions=available_actions,
        active_page="activity",
    )


@dashboard_bp.route("/settings")
@login_required
def settings_page():
    storage_status = get_storage_service().status()
    analytics = build_user_analytics(
        current_user,
        default_quota_mb=current_app.config.get("DEFAULT_USER_QUOTA_MB", 100),
    )
    return render_template(
        "dashboard/settings.html",
        storage_status=storage_status,
        analytics=analytics,
        allowed_exts=sorted(current_app.config.get("ALLOWED_EXTENSIONS", set())),
        active_page="settings",
    )
