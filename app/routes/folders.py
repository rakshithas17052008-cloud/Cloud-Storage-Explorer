"""Folder management REST API routes."""
from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required
from app.extensions import db
from app.models.file_metadata import FileMetadata
from app.models.folder import Folder
from app.services.activity_service import log_activity
from app.services.storage_service import get_storage_service
from app.utils.file_helpers import sanitize_folder_name

folders_bp = Blueprint("folders", __name__)


@folders_bp.route("/api/folders", methods=["GET"])
@login_required
def list_folders():
    folders = Folder.query.filter_by(user_id=current_user.id).order_by(Folder.name.asc()).all()
    return jsonify({"folders": [f.to_dict() for f in folders]})


@folders_bp.route("/api/folders", methods=["POST"])
@login_required
def create_folder():
    payload = request.get_json(silent=True) or {}
    raw_name = (payload.get("name") or "").strip()
    parent_id = payload.get("parent_id")

    name = sanitize_folder_name(raw_name)
    if not name:
        return jsonify({"error": "Please provide a valid folder name."}), 400

    parent = None
    if parent_id not in (None, "", 0, "0"):
        try:
            pid = int(parent_id)
        except (TypeError, ValueError):
            return jsonify({"error": "Invalid parent folder ID."}), 400
        parent = Folder.query.filter_by(id=pid, user_id=current_user.id).first()
        if not parent:
            return jsonify({"error": "Parent folder not found."}), 404

    duplicate = Folder.query.filter_by(
        user_id=current_user.id,
        parent_id=parent.id if parent else None,
        name=name,
    ).first()
    if duplicate:
        return jsonify({"error": f"Folder '{name}' already exists here."}), 409

    folder = Folder(
        user_id=current_user.id,
        parent_id=parent.id if parent else None,
        name=name,
    )
    db.session.add(folder)
    db.session.flush()

    log_activity(
        user_id=current_user.id,
        action="FOLDER_CREATE",
        resource_type="folder",
        resource_name=name,
        details=f"Created folder {folder.get_path()}",
        commit=False,
    )
    db.session.commit()

    return jsonify({"message": f"Folder '{name}' created.", "folder": folder.to_dict()}), 201


@folders_bp.route("/api/folders/<int:folder_id>/rename", methods=["PUT"])
@login_required
def rename_folder(folder_id: int):
    folder = Folder.query.filter_by(id=folder_id, user_id=current_user.id).first()
    if not folder:
        return jsonify({"error": "Folder not found."}), 404

    payload = request.get_json(silent=True) or {}
    name = sanitize_folder_name(payload.get("name") or "")
    if not name:
        return jsonify({"error": "Please provide a valid folder name."}), 400

    duplicate = Folder.query.filter(
        Folder.user_id == current_user.id,
        Folder.parent_id == folder.parent_id,
        Folder.name == name,
        Folder.id != folder.id,
    ).first()
    if duplicate:
        return jsonify({"error": f"Folder '{name}' already exists in this location."}), 409

    old_name = folder.name
    folder.name = name
    log_activity(
        user_id=current_user.id,
        action="RENAME",
        resource_type="folder",
        resource_name=name,
        details=f"Renamed folder '{old_name}' to '{name}'",
        commit=False,
    )
    db.session.commit()

    return jsonify({"message": "Folder renamed successfully.", "folder": folder.to_dict()})


@folders_bp.route("/api/folders/<int:folder_id>", methods=["DELETE"])
@login_required
def delete_folder(folder_id: int):
    folder = Folder.query.filter_by(id=folder_id, user_id=current_user.id).first()
    if not folder:
        return jsonify({"error": "Folder not found."}), 404

    mode = (request.args.get("mode") or "move_to_root").strip().lower()
    descendant_ids = folder.get_descendant_ids()
    contained_files = FileMetadata.query.filter(
        FileMetadata.user_id == current_user.id,
        FileMetadata.folder_id.in_(descendant_ids),
    ).all()

    if mode == "delete_contents":
        storage_service = get_storage_service()
        for f in contained_files:
            try:
                storage_service.delete(f.storage_key, f.storage_backend)
            except Exception:
                pass
            db.session.delete(f)
        details = f"Deleted folder '{folder.get_path()}' and {len(contained_files)} file(s)"
    else:
        # Safe deletion: move contained files back to Root so no user data is lost
        for f in contained_files:
            f.folder_id = None
        details = (
            f"Deleted folder '{folder.get_path()}' "
            f"(moved {len(contained_files)} file(s) safely to Root)"
        )

    folder_name = folder.name
    db.session.delete(folder)
    log_activity(
        user_id=current_user.id,
        action="FOLDER_DELETE",
        resource_type="folder",
        resource_name=folder_name,
        details=details,
        commit=False,
    )
    db.session.commit()

    return jsonify({"message": details, "affected_files": len(contained_files)})
