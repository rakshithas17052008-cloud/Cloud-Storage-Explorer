"""File upload, download, management, search, and security validation tests."""
import io
from pathlib import Path
from app.extensions import db
from app.models.file_metadata import FileMetadata
from app.models.user import User
from app.utils.file_helpers import safe_join_storage


def test_single_and_multiple_file_uploads(auth_client):
    # Single upload
    res1 = auth_client.post(
        "/api/files/upload",
        data={"file": (io.BytesIO(b"hello cloud world"), "hello.txt")},
        content_type="multipart/form-data",
    )
    assert res1.status_code == 201
    data1 = res1.get_json()
    assert len(data1["uploaded"]) == 1
    assert data1["uploaded"][0]["original_filename"] == "hello.txt"

    # Multiple uploads with duplicate name
    res2 = auth_client.post(
        "/api/files/upload",
        data={
            "files": [
                (io.BytesIO(b"duplicate content"), "hello.txt"),
                (io.BytesIO(b'{"key": "value"}'), "config.json"),
            ]
        },
        content_type="multipart/form-data",
    )
    assert res2.status_code == 201
    uploaded_names = [f["original_filename"] for f in res2.get_json()["uploaded"]]
    assert "hello (1).txt" in uploaded_names
    assert "config.json" in uploaded_names


def test_file_download_rename_move_search_delete(auth_client, app):
    # Upload file
    up = auth_client.post(
        "/api/files/upload",
        data={"file": (io.BytesIO(b"cloud storage report data"), "report.txt")},
        content_type="multipart/form-data",
    )
    file_id = up.get_json()["uploaded"][0]["id"]

    # Download increments counter and returns exact bytes
    dl = auth_client.get(f"/files/{file_id}/download")
    assert dl.status_code == 200
    assert dl.data == b"cloud storage report data"

    meta = auth_client.get(f"/api/files/{file_id}").get_json()["file"]
    assert meta["download_count"] == 1

    # Rename file
    rn = auth_client.put(f"/api/files/{file_id}/rename", json={"name": "final_report"})
    assert rn.status_code == 200
    assert rn.get_json()["file"]["original_filename"] == "final_report.txt"

    # Create folder and move file
    fld = auth_client.post("/api/folders", json={"name": "Reports"}).get_json()["folder"]
    mv = auth_client.put(f"/api/files/{file_id}/move", json={"folder_id": fld["id"]})
    assert mv.status_code == 200
    assert mv.get_json()["file"]["folder_id"] == fld["id"]

    # Search
    sr = auth_client.get("/api/files?q=final_report").get_json()
    assert sr["count"] == 1

    # Delete removes DB row and stored blob
    with app.app_context():
        rec = db.session.get(FileMetadata, file_id)
        blob_path = Path(app.config["LOCAL_STORAGE_PATH"]) / rec.storage_key
        assert blob_path.exists()

    dlt = auth_client.delete(f"/api/files/{file_id}")
    assert dlt.status_code == 200

    with app.app_context():
        assert db.session.get(FileMetadata, file_id) is None
        assert not blob_path.exists()


def test_file_validation_and_quota_enforcement(auth_client, app):
    # Disallowed extension
    bad_ext = auth_client.post(
        "/api/files/upload",
        data={"file": (io.BytesIO(b"malware"), "script.exe")},
        content_type="multipart/form-data",
    )
    assert bad_ext.status_code == 400
    assert "not allowed" in bad_ext.get_json()["error"]

    # Empty file
    empty = auth_client.post(
        "/api/files/upload",
        data={"file": (io.BytesIO(b""), "empty.txt")},
        content_type="multipart/form-data",
    )
    assert empty.status_code == 400
    assert "empty" in empty.get_json()["error"].lower()

    # Set tiny quota directly in DB to verify enforcement
    with app.app_context():
        u = User.query.filter_by(username="alice").first()
        u.storage_settings.quota_mb = 1
        db.session.commit()

    big_payload = b"A" * (1024 * 1024 + 512)
    over = auth_client.post(
        "/api/files/upload",
        data={"file": (io.BytesIO(big_payload), "big.txt")},
        content_type="multipart/form-data",
    )
    assert over.status_code == 400
    assert "quota" in over.get_json()["error"].lower()


def test_path_traversal_blocked(tmp_path):
    base = tmp_path / "storage"
    base.mkdir()
    try:
        safe_join_storage(base, "../../etc/passwd")
        assert False, "Expected ValueError for path traversal"
    except ValueError as exc:
        assert "traversal" in str(exc).lower()
