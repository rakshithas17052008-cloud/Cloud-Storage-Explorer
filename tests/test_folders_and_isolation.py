"""Folder management and strict multi-user isolation tests."""
import io
from tests.conftest import register_user


def test_folder_lifecycle_and_safe_deletion(auth_client):
    parent = auth_client.post("/api/folders", json={"name": "Docs"}).get_json()["folder"]
    child = auth_client.post("/api/folders", json={"name": "2026", "parent_id": parent["id"]}).get_json()["folder"]
    assert child["path"] == "/Docs/2026"

    # Duplicate folder rejected
    dup = auth_client.post("/api/folders", json={"name": "Docs"})
    assert dup.status_code == 409

    # Upload file into nested folder
    up = auth_client.post(
        "/api/files/upload",
        data={"folder_id": str(child["id"]), "file": (io.BytesIO(b"important notes"), "notes.txt")},
        content_type="multipart/form-data",
    )
    file_id = up.get_json()["uploaded"][0]["id"]

    # Rename folder
    rn = auth_client.put(f"/api/folders/{parent['id']}/rename", json={"name": "Documents"})
    assert rn.status_code == 200
    assert rn.get_json()["folder"]["name"] == "Documents"

    # Safe delete moves file to Root instead of losing it
    dl = auth_client.delete(f"/api/folders/{parent['id']}?mode=move_to_root")
    assert dl.status_code == 200
    assert dl.get_json()["affected_files"] == 1

    meta = auth_client.get(f"/api/files/{file_id}").get_json()["file"]
    assert meta["folder_id"] is None

    # Create another folder, upload file, and permanently delete contents
    temp_f = auth_client.post("/api/folders", json={"name": "Temp"}).get_json()["folder"]
    up2 = auth_client.post(
        "/api/files/upload",
        data={"folder_id": str(temp_f["id"]), "file": (io.BytesIO(b"disposable"), "temp.txt")},
        content_type="multipart/form-data",
    )
    f2_id = up2.get_json()["uploaded"][0]["id"]

    dl2 = auth_client.delete(f"/api/folders/{temp_f['id']}?mode=delete_contents")
    assert dl2.status_code == 200
    assert auth_client.get(f"/api/files/{f2_id}").status_code == 404


def test_strict_user_data_isolation(app):
    client_a = app.test_client()
    client_b = app.test_client()

    register_user(client_a, username="usera", email="a@example.com")
    register_user(client_b, username="userb", email="b@example.com")

    # User A creates folder and uploads private file
    folder_a = client_a.post("/api/folders", json={"name": "SecretFolder"}).get_json()["folder"]
    up_a = client_a.post(
        "/api/files/upload",
        data={"folder_id": str(folder_a["id"]), "file": (io.BytesIO(b"top secret"), "secret.txt")},
        content_type="multipart/form-data",
    )
    file_a_id = up_a.get_json()["uploaded"][0]["id"]

    # User B cannot see, download, rename, move, or delete User A's file or folder
    assert client_b.get("/api/files").get_json()["count"] == 0
    assert client_b.get(f"/api/files/{file_a_id}").status_code == 404
    assert client_b.get(f"/files/{file_a_id}/download").status_code == 404
    assert client_b.put(f"/api/files/{file_a_id}/rename", json={"name": "hacked.txt"}).status_code == 404
    assert client_b.put(f"/api/files/{file_a_id}/move", json={"folder_id": 0}).status_code == 404
    assert client_b.delete(f"/api/files/{file_a_id}").status_code == 404
    assert client_b.delete(f"/api/folders/{folder_a['id']}").status_code == 404
