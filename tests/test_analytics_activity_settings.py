"""Tests for analytics, activity logging, settings, and storage service fallback."""
import io
from app.services.storage_service import StorageService


def test_analytics_and_activity_logging(auth_client):
    auth_client.post(
        "/api/files/upload",
        data={"file": (io.BytesIO(b"sample pdf bytes"), "doc.pdf")},
        content_type="multipart/form-data",
    )
    auth_client.post(
        "/api/files/upload",
        data={"file": (io.BytesIO(b"col1,col2\n1,2"), "data.csv")},
        content_type="multipart/form-data",
    )

    analytics = auth_client.get("/api/analytics").get_json()
    assert analytics["summary"]["total_files"] == 2
    assert analytics["summary"]["used_bytes"] > 0
    categories = {d["category"] for d in analytics["distribution"]}
    assert "Documents" in categories
    assert "Spreadsheets" in categories

    # Activity log records uploads and supports filtering
    logs = auth_client.get("/api/activity?action=UPLOAD").get_json()
    assert logs["count"] == 2
    assert all(entry["action"] == "UPLOAD" for entry in logs["logs"])


def test_settings_update_and_password_change(auth_client):
    res = auth_client.put(
        "/api/settings",
        json={
            "full_name": "Alice Updated",
            "quota_mb": 250,
            "max_file_size_mb": 50,
            "theme": "dark",
        },
    )
    assert res.status_code == 200
    assert res.get_json()["user"]["full_name"] == "Alice Updated"
    assert res.get_json()["settings"]["quota_mb"] == 250
    assert res.get_json()["settings"]["theme"] == "dark"

    pw_bad = auth_client.put(
        "/api/settings/password",
        json={"current_password": "Wrong", "new_password": "NewPassword1!", "confirm_password": "NewPassword1!"},
    )
    assert pw_bad.status_code == 400

    pw_ok = auth_client.put(
        "/api/settings/password",
        json={"current_password": "Password123!", "new_password": "NewPassword1!", "confirm_password": "NewPassword1!"},
    )
    assert pw_ok.status_code == 200


def test_minio_fallback_to_local_when_unavailable(tmp_path):
    svc = StorageService(
        {
            "STORAGE_BACKEND": "minio",
            "LOCAL_STORAGE_PATH": tmp_path / "storage",
            "MINIO_ENDPOINT": "127.0.0.1:19999",
            "MINIO_ACCESS_KEY": "minioadmin",
            "MINIO_SECRET_KEY": "minioadmin",
            "MINIO_BUCKET": "test-bucket",
            "MINIO_SECURE": False,
        }
    )
    assert svc.active_backend_name == "local"
    assert svc.fallback_reason is not None
    status = svc.status()
    assert status["status"] == "online"
    assert status["active_backend"] == "local"
