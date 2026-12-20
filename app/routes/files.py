"""File management REST API and secure download routes."""
import io
import mimetypes
from flask import Blueprint, current_app, jsonify, request, send_file
from flask_login import current_user, login_required
from app.extensions import db
from app.models.file_metadata import FileMetadata
from app.models.folder import Folder
from app.services.activity_service import log_activity
from app.services.storage_service import get_storage_service
from app.utils.file_helpers import (
    categorize_extension,
    compute_sha256,
    format_bytes,
    generate_storage_key,
    get_extension,
    is_allowed_extension,
    resolve_duplicate_filename,
    sanitize_display_filename,
)

files_bp = Blueprint("files", __name__)


def _get_user_file_or_404(file_id: int) -> FileMetadata | None:
    return FileMetadata.query.filter_by(id=file_id, user_id=current_user.id).first()


@files_bp.route("/api/files", methods=["GET"])
@login_required
def list_files():
    folder_id = request.args.get("folder_id", type=int)
    search_q = (request.args.get("q") or "").strip()
    category = (request.args.get("category") or "").strip()
    sort_by = (request.args.get("sort") or "date_desc").strip()

    query = FileMetadata.query.filter_by(user_id=current_user.id)
    if folder_id is not None:
        query = query.filter_by(folder_id=folder_id if folder_id > 0 else None)
    if search_q:
        query = query.filter(FileMetadata.original_filename.ilike(f"%{search_q}%"))
    if category:
        query = query.filter_by(category=category)

    sort_map = {
        "name_asc": FileMetadata.original_filename.asc(),
        "name_desc": FileMetadata.original_filename.desc(),
        "date_asc": FileMetadata.uploaded_at.asc(),
        "date_desc": FileMetadata.uploaded_at.desc(),
        "size_asc": FileMetadata.size_bytes.asc(),
        "size_desc": FileMetadata.size_bytes.desc(),
    }
    items = query.order_by(sort_map.get(sort_by, FileMetadata.uploaded_at.desc())).all()
    return jsonify({"files": [f.to_dict() for f in items], "count": len(items)})


@files_bp.route("/api/files/upload", methods=["POST"])
@login_required
def upload_files():
    uploaded_list = request.files.getlist("files")
    if not uploaded_list or all(not f.filename for f in uploaded_list):
        single = request.files.get("file")
        uploaded_list = [single] if single and single.filename else []

    if not uploaded_list:
        return jsonify({"error": "No files selected for upload."}), 400

    folder_id_raw = request.form.get("folder_id", "").strip()
    target_folder = None
    if folder_id_raw and folder_id_raw != "0":
        try:
            fid = int(folder_id_raw)
        except ValueError:
            return jsonify({"error": "Invalid target folder ID."}), 400
        target_folder = Folder.query.filter_by(id=fid, user_id=current_user.id).first()
        if not target_folder:
            return jsonify({"error": "Target folder not found."}), 404

    allowed_exts = current_app.config.get("ALLOWED_EXTENSIONS", set())
    max_file_mb = (
        current_user.storage_settings.max_file_size_mb
        if current_user.storage_settings
        else current_app.config.get("MAX_FILE_SIZE_MB", 25)
    )
    max_file_bytes = int(max_file_mb) * 1024 * 1024
    quota_bytes = current_user.get_quota_bytes(
        current_app.config.get("DEFAULT_USER_QUOTA_MB", 100)
    )
    used_bytes = current_user.get_used_bytes()

    storage_service = get_storage_service()
    saved_records = []
    errors = []

    existing_names = {
        row[0]
        for row in db.session.query(FileMetadata.original_filename)
        .filter_by(user_id=current_user.id, folder_id=target_folder.id if target_folder else None)
        .all()
    }

    for file_storage in uploaded_list:
        raw_name = file_storage.filename or ""
        if not raw_name.strip():
            continue

        safe_name = sanitize_display_filename(raw_name)
        if not is_allowed_extension(safe_name, allowed_exts):
            ext = get_extension(safe_name) or "(none)"
            errors.append(f"'{raw_name}': file extension '{ext}' is not allowed.")
            continue

        stream = file_storage.stream
        stream.seek(0, 2)
        size_bytes = stream.tell()
        stream.seek(0)

        if size_bytes == 0:
            errors.append(f"'{raw_name}': empty files cannot be uploaded.")
            continue

        if size_bytes > max_file_bytes:
            errors.append(
                f"'{raw_name}': exceeds maximum file size of {max_file_mb} MB."
            )
            continue

        if used_bytes + size_bytes > quota_bytes:
            errors.append(
                f"'{raw_name}': insufficient storage quota "
                f"({format_bytes(max(quota_bytes - used_bytes, 0))} remaining)."
            )
            continue

        ext = get_extension(safe_name)
        final_name = resolve_duplicate_filename(safe_name, existing_names)
        existing_names.add(final_name)

        stored_name, storage_key = generate_storage_key(current_user.id, ext)
        sha256_hash = compute_sha256(stream)
        mime_type = (
            file_storage.mimetype
            or mimetypes.guess_type(final_name)[0]
            or "application/octet-stream"
        )
        category = categorize_extension(ext)

        try:
            _, active_backend = storage_service.save(
                storage_key=storage_key,
                stream=stream,
                content_type=mime_type,
                size_bytes=size_bytes,
            )
        except Exception as exc:
            current_app.logger.error("Storage save failed for %s: %s", safe_name, exc)
            errors.append(f"'{raw_name}': storage error while saving file.")
            continue

        record = FileMetadata(
            user_id=current_user.id,
            folder_id=target_folder.id if target_folder else None,
            original_filename=final_name,
            stored_filename=stored_name,
            storage_key=storage_key,
            storage_backend=active_backend,
            extension=ext,
            mime_type=mime_type,
            category=category,
            size_bytes=size_bytes,
            sha256_hash=sha256_hash,
        )
        db.session.add(record)
        used_bytes += size_bytes

        log_activity(
            user_id=current_user.id,
            action="UPLOAD",
            resource_type="file",
            resource_name=final_name,
            details=f"Uploaded {format_bytes(size_bytes)} to {target_folder.get_path() if target_folder else '/'}",
            commit=False,
        )
        saved_records.append(record)

    if saved_records:
        db.session.commit()

    if not saved_records and errors:
        return jsonify({"error": errors[0], "errors": errors, "uploaded": []}), 400

    status_code = 201 if saved_records else 400
    return jsonify(
        {
            "message": f"Uploaded {len(saved_records)} file(s) successfully.",
            "uploaded": [r.to_dict() for r in saved_records],
            "errors": errors,
        }
    ), status_code


@files_bp.route("/api/files/<int:file_id>", methods=["GET"])
@login_required
def get_file_metadata(file_id: int):
    record = _get_user_file_or_404(file_id)
    if not record:
        return jsonify({"error": "File not found."}), 404
    data = record.to_dict()
    data["size_formatted"] = format_bytes(record.size_bytes)
    return jsonify({"file": data})


@files_bp.route("/files/<int:file_id>/download", methods=["GET"])
@login_required
def download_file(file_id: int):
    record = _get_user_file_or_404(file_id)
    if not record:
        return jsonify({"error": "File not found or unauthorized access."}), 404

    storage_service = get_storage_service()
    try:
        raw_stream = storage_service.open(record.storage_key, record.storage_backend)
        try:
            file_bytes = raw_stream.read()
        finally:
            raw_stream.close()
    except FileNotFoundError:
        return jsonify({"error": "Stored file data could not be found."}), 404
    except Exception as exc:
        current_app.logger.error("Download error for file %s: %s", record.id, exc)
        return jsonify({"error": "Failed to retrieve file from storage."}), 500

    record.download_count = (record.download_count or 0) + 1
    log_activity(
        user_id=current_user.id,
        action="DOWNLOAD",
        resource_type="file",
        resource_name=record.original_filename,
        details=f"Downloaded ({format_bytes(record.size_bytes)})",
        commit=False,
    )
    db.session.commit()

    return send_file(
        io.BytesIO(file_bytes),
        as_attachment=True,
        download_name=record.original_filename,
        mimetype=record.mime_type or "application/octet-stream",
    )


@files_bp.route("/api/files/<int:file_id>/rename", methods=["PUT"])
@login_required
def rename_file(file_id: int):
    record = _get_user_file_or_404(file_id)
    if not record:
        return jsonify({"error": "File not found."}), 404

    payload = request.get_json(silent=True) or {}
    new_name_raw = (payload.get("name") or "").strip()
    if not new_name_raw:
        return jsonify({"error": "New filename cannot be empty."}), 400

    # Preserve original extension if user omitted it
    if "." not in new_name_raw and record.extension:
        new_name_raw = f"{new_name_raw}.{record.extension}"

    safe_name = sanitize_display_filename(new_name_raw)
    if not is_allowed_extension(safe_name, current_app.config.get("ALLOWED_EXTENSIONS", set())):
        return jsonify({"error": "Invalid or disallowed file extension."}), 400

    existing_names = {
        row[0]
        for row in db.session.query(FileMetadata.original_filename)
        .filter(
            FileMetadata.user_id == current_user.id,
            FileMetadata.folder_id == record.folder_id,
            FileMetadata.id != record.id,
        )
        .all()
    }
    final_name = resolve_duplicate_filename(safe_name, existing_names)
    old_name = record.original_filename
    record.original_filename = final_name
    record.extension = get_extension(final_name)
    record.category = categorize_extension(record.extension)

    log_activity(
        user_id=current_user.id,
        action="RENAME",
        resource_type="file",
        resource_name=final_name,
        details=f"Renamed '{old_name}' to '{final_name}'",
        commit=False,
    )
    db.session.commit()

    return jsonify({"message": "File renamed successfully.", "file": record.to_dict()})


@files_bp.route("/api/files/<int:file_id>/move", methods=["PUT"])
@login_required
def move_file(file_id: int):
    record = _get_user_file_or_404(file_id)
    if not record:
        return jsonify({"error": "File not found."}), 404

    payload = request.get_json(silent=True) or {}
    folder_id = payload.get("folder_id")

    target_folder = None
    if folder_id not in (None, "", 0, "0"):
        try:
            fid = int(folder_id)
        except (TypeError, ValueError):
            return jsonify({"error": "Invalid folder ID."}), 400
        target_folder = Folder.query.filter_by(id=fid, user_id=current_user.id).first()
        if not target_folder:
            return jsonify({"error": "Target folder not found."}), 404

    old_path = record.folder.get_path() if record.folder else "/"
    new_path = target_folder.get_path() if target_folder else "/"

    existing_names = {
        row[0]
        for row in db.session.query(FileMetadata.original_filename)
        .filter(
            FileMetadata.user_id == current_user.id,
            FileMetadata.folder_id == (target_folder.id if target_folder else None),
            FileMetadata.id != record.id,
        )
        .all()
    }
    record.original_filename = resolve_duplicate_filename(record.original_filename, existing_names)
    record.folder_id = target_folder.id if target_folder else None

    log_activity(
        user_id=current_user.id,
        action="MOVE",
        resource_type="file",
        resource_name=record.original_filename,
        details=f"Moved from {old_path} to {new_path}",
        commit=False,
    )
    db.session.commit()

    return jsonify({"message": f"Moved to {new_path}.", "file": record.to_dict()})


@files_bp.route("/api/files/<int:file_id>", methods=["DELETE"])
@login_required
def delete_file(file_id: int):
    record = _get_user_file_or_404(file_id)
    if not record:
        return jsonify({"error": "File not found."}), 404

    storage_service = get_storage_service()
    try:
        storage_service.delete(record.storage_key, record.storage_backend)
    except Exception as exc:
        current_app.logger.warning("Failed deleting blob %s: %s", record.storage_key, exc)

    filename = record.original_filename
    size_str = format_bytes(record.size_bytes)
    db.session.delete(record)

    log_activity(
        user_id=current_user.id,
        action="DELETE",
        resource_type="file",
        resource_name=filename,
        details=f"Deleted file ({size_str})",
        commit=False,
    )
    db.session.commit()

    return jsonify({"message": f"'{filename}' deleted successfully."})
