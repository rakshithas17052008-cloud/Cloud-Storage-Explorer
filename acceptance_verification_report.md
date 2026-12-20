# Acceptance Verification Report — Cloud Storage Explorer

**Project Title:** Design and Development of a Cloud Storage Explorer Using Python and Open-Source Technologies  
**Location:** `D:\Rakshitha\CloudStorageExplorer`  
**Operating System:** Windows 11  
**Date:** 2026-12-20  
**Runtime URL (Live Verification):** `http://127.0.0.1:5001` *(port 5000 left free for the existing Hybrid Cloud Simulation project)*

---

## 1. Environment Check

| Component | Status | Details |
|---|---|---|
| Python | Available | Python 3.11.9 |
| Virtual Environment | Created | `D:\Rakshitha\CloudStorageExplorer\.venv` |
| pip Packages | Installed | Flask 3.0.3, Flask-SQLAlchemy 3.1.1, Flask-Login 0.6.3, Flask-WTF 1.2.1, Werkzeug 3.0.3, python-dotenv 1.0.1, minio 7.2.9, pytest 8.3.3, pytest-cov 5.0.0 |
| Docker / MinIO | Not Installed | Application runs in default Local Storage mode; Docker Compose + MinIO profile included for optional use |
| Previous Project Isolation | Verified | `D:\Rakshitha\HybridCloudSimulation` was not modified or stopped |

---

## 2. Automated Pytest Results

Command executed:
```powershell
.\.venv\Scripts\python.exe -m pytest -v --tb=short
```

Result: **13 passed, 0 failed (39.76s)**

| Test Module | Test Case | Result |
|---|---|---|
| `test_analytics_activity_settings.py` | `test_analytics_and_activity_logging` | PASSED |
| `test_analytics_activity_settings.py` | `test_settings_update_and_password_change` | PASSED |
| `test_analytics_activity_settings.py` | `test_minio_fallback_to_local_when_unavailable` | PASSED |
| `test_auth.py` | `test_register_and_login_flow` | PASSED |
| `test_auth.py` | `test_duplicate_registration_rejected` | PASSED |
| `test_auth.py` | `test_invalid_login_rejected` | PASSED |
| `test_auth.py` | `test_protected_routes_require_auth` | PASSED |
| `test_files.py` | `test_single_and_multiple_file_uploads` | PASSED |
| `test_files.py` | `test_file_download_rename_move_search_delete` | PASSED |
| `test_files.py` | `test_file_validation_and_quota_enforcement` | PASSED |
| `test_files.py` | `test_path_traversal_blocked` | PASSED |
| `test_folders_and_isolation.py` | `test_folder_lifecycle_and_safe_deletion` | PASSED |
| `test_folders_and_isolation.py` | `test_strict_user_data_isolation` | PASSED |

### Bugs Found & Fixed During Testing
1. **Windows File Handle Lock on Download (`WinError 32`):** `download_file` previously handed an open filesystem stream directly to `send_file()`. Updated to read into `io.BytesIO` and close the underlying handle inside a `try/finally` block so immediate post-download deletion works cleanly on Windows.
2. **Test Fixture App-Context Scoping:** `conftest.py` kept a single `app.app_context()` open across multi-client isolation tests, causing Flask-Login's `g._login_user` to be shared across clients. Scoped `app.app_context()` strictly to `db.create_all()` and `db.drop_all()`.

---

## 3. Live Server Verification (`http://127.0.0.1:5001`)

All routes were verified against the live running Flask server using an authenticated cookie session with CSRF token validation:

| Route | HTTP Status | Response Size | Status |
|---|---|---|---|
| `GET /login` | 200 OK | — | Verified |
| `GET /register` | 200 OK | — | Verified |
| `POST /register` | 200 OK (redirected) | — | Verified |
| `GET /dashboard` | 200 OK | 16,936 bytes | Verified |
| `GET /files` | 200 OK | 20,867 bytes | Verified |
| `GET /upload` | 200 OK | 19,180 bytes | Verified |
| `GET /folders` | 200 OK | 15,017 bytes | Verified |
| `GET /analytics` | 200 OK | 13,409 bytes | Verified |
| `GET /activity` | 200 OK | 11,048 bytes | Verified |
| `GET /settings` | 200 OK | 17,645 bytes | Verified |
| `GET /api/analytics` | 200 OK | JSON | `backend=local, status=online` |
| `GET /api/storage/status` | 200 OK | JSON | `writable=true, minio_available=false` |

---

## 4. Acceptance Criteria Checklist

- [x] User registration, login, logout, PBKDF2-SHA256 hashing, CSRF & session protection
- [x] Single & multi-file upload with drag-and-drop and live XHR progress bar
- [x] Download, delete, rename, move, search, category filter, sort, and metadata modal
- [x] Nested folders with safe deletion (`move_to_root`) and permanent deletion (`delete_contents`)
- [x] Per-user isolated storage, quota calculation, remaining space, duplicate filename handling
- [x] File extension validation, size restrictions, empty file rejection, SHA-256 checksums, path traversal protection
- [x] Interactive Chart.js storage analytics & filterable activity audit log
- [x] Modular `StorageService` supporting Local Storage (default) and optional MinIO S3 backend with graceful fallback
- [x] SQLite database with `User`, `StorageSettings`, `Folder`, `FileMetadata`, and `ActivityLog` models + FK enforcement
- [x] Docker & Docker Compose configuration with optional MinIO profile
- [x] Complete `README.md` documentation and automated pytest suite (13/13 passing)
- [x] Zero paid services, zero AWS, zero credit card required
