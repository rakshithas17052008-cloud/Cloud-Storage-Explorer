# Design and Development of a Cloud Storage Explorer Using Python and Open-Source Technologies

## 1. Project Introduction

**Cloud Storage Explorer** is a full-stack, zero-cost, open-source cloud storage management web application built with Python, Flask, SQLite, Bootstrap 5, Chart.js, and a modular object storage layer. It provides authenticated users with isolated personal storage, hierarchical folders, drag-and-drop multi-file uploads, storage analytics, activity auditing, and optional S3-compatible **MinIO** integration.

## 2. Abstract

Modern cloud storage systems offer seamless file persistence, organization, access control, and utilization monitoring. However, commercial cloud platforms require paid subscriptions, API billing, and credit card onboarding. This project designs and develops a complete, locally hostable Cloud Storage Explorer using purely free and open-source technologies. It supports multi-user isolation, secure password hashing, path-traversal protection, SHA-256 integrity hashing, quota enforcement, real-time analytics dashboards, and a pluggable backend abstraction that defaults to local filesystem storage while optionally integrating with MinIO S3-compatible object storage.

## 3. Problem Statement

Students, developers, and small teams need a transparent, secure, and self-hosted cloud storage simulator for learning cloud architecture, object storage concepts, and file-security engineering without incurring recurring cloud provider costs.

## 4. Objectives

- Implement secure user registration, authentication, and session management.
- Provide complete CRUD operations for files and nested folders.
- Isolate each user's files, folders, metadata, and activity history.
- Enforce file extension validation, size limits, quota limits, and path-traversal prevention.
- Visualize storage usage, file type distribution, and upload/download trends using interactive charts.
- Abstract storage operations so the backend switches cleanly between Local Storage and MinIO via environment configuration.
- Deliver automated pytest coverage verifying every functional and security requirement.

## 5. Scope

The application runs completely locally on Windows 11, Linux, or macOS without requiring AWS, paid APIs, Docker, or a credit card. Docker and MinIO support are included as optional deployment enhancements.

## 6. Technology Stack

| Layer | Technologies |
|---|---|
| Backend | Python 3.11+, Flask 3.0, Flask-SQLAlchemy, Flask-Login, Flask-WTF, Werkzeug |
| Database | SQLite (with foreign key enforcement via `PRAGMA foreign_keys=ON`) |
| Storage | Local Filesystem (default), Optional MinIO S3-Compatible Object Storage |
| Frontend | HTML5, CSS3, JavaScript (ES6+), Bootstrap 5.3, Bootstrap Icons, Chart.js 4.4 |
| Security | PBKDF2-SHA256 password hashing, CSRF protection, SHA-256 file checksums, path traversal checks |
| Testing | pytest, pytest-cov |
| Containerization (Optional) | Docker, Docker Compose |

## 7. Architecture

```text
Browser (Bootstrap 5 + JS + Chart.js)
        │
        ▼
Flask Application Factory (app/__init__.py)
   ├── Auth Blueprint        (/login, /register, /logout)
   ├── Dashboard Blueprint   (/dashboard, /files, /upload, /folders, /analytics, /activity, /settings)
   ├── Files API Blueprint   (/api/files/*, /files/<id>/download)
   ├── Folders API Blueprint (/api/folders/*)
   ├── Analytics Blueprint   (/api/analytics, /api/activity, /api/storage/status)
   └── Settings Blueprint    (/api/settings, /api/settings/password)
        │
        ├── SQLAlchemy ORM ──► SQLite (database/cloud_storage.db)
        └── StorageService Abstraction
               ├── LocalStorageBackend (storage/user_<id>/<uuid>.<ext>)
               └── MinIOStorageBackend (Optional S3-compatible bucket)
```

## 8. Folder Structure

```text
CloudStorageExplorer/
├── app/
│   ├── __init__.py
│   ├── extensions.py
│   ├── models/
│   │   ├── user.py
│   │   ├── storage_settings.py
│   │   ├── folder.py
│   │   ├── file_metadata.py
│   │   └── activity_log.py
│   ├── routes/
│   │   ├── auth.py
│   │   ├── dashboard.py
│   │   ├── files.py
│   │   ├── folders.py
│   │   ├── analytics.py
│   │   └── settings.py
│   ├── services/
│   │   ├── storage_service.py
│   │   ├── activity_service.py
│   │   └── analytics_service.py
│   ├── utils/
│   │   └── file_helpers.py
│   ├── templates/
│   │   ├── base.html
│   │   ├── auth_base.html
│   │   ├── auth/
│   │   ├── dashboard/
│   │   └── errors/
│   └── static/
│       ├── css/style.css
│       ├── js/app.js
│       └── images/
├── config/
│   └── settings.py
├── database/
├── logs/
├── storage/
├── tests/
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .env.example
├── .gitignore
├── run.py
└── README.md
```

## 9. Database Design

- **users**: `id` (PK), `username` (unique), `email` (unique), `full_name`, `password_hash`, `role`, `is_active`, `created_at`
- **storage_settings**: `id` (PK), `user_id` (FK -> users.id, unique), `quota_mb`, `max_file_size_mb`, `preferred_backend`, `theme`, `updated_at`
- **folders**: `id` (PK), `user_id` (FK -> users.id), `parent_id` (nullable FK -> folders.id), `name`, `created_at`, `updated_at`
- **file_metadata**: `id` (PK), `user_id` (FK -> users.id), `folder_id` (nullable FK -> folders.id), `original_filename`, `stored_filename` (unique), `storage_key` (unique), `storage_backend`, `extension`, `mime_type`, `category`, `size_bytes`, `sha256_hash`, `download_count`, `uploaded_at`, `updated_at`
- **activity_logs**: `id` (PK), `user_id` (FK -> users.id), `action`, `resource_type`, `resource_name`, `details`, `ip_address`, `created_at`

## 10. Installation Instructions (Windows 11)

```powershell
cd D:\Rakshitha\CloudStorageExplorer
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Update `SECRET_KEY` in `.env` for production use.

## 11. Execution Instructions

### Local Mode (Default — No Docker Required)

```powershell
cd D:\Rakshitha\CloudStorageExplorer
.\.venv\Scripts\python.exe run.py
```

Open `http://127.0.0.1:5000` in your browser.

### Optional Docker Compose Mode

```powershell
# Local storage in Docker
docker compose up --build

# With optional MinIO S3-compatible object storage
docker compose --profile minio up --build
```

## 12. Dashboard Features

1. **Login & Registration** — Clean split-screen auth with PBKDF2-SHA256 hashing and CSRF protection.
2. **Overview Dashboard** — Storage KPI cards, 14-day trend chart, category doughnut chart, recent uploads, and recent activity.
3. **My Files** — Breadcrumb folder navigation, live search, category filter, sorting (name/date/size), metadata inspector modal, rename, move, download, and delete confirmation dialog.
4. **File Upload** — Drag-and-drop multi-file uploader, queue management, live XHR progress bar, quota indicator, and security rules reference.
5. **Folder Management** — Nested folder creation, rename, virtual path display, and safe deletion (move files to Root or permanently delete contents).
6. **Storage Analytics** — Interactive Chart.js bar, line, and comparison charts, category breakdown, and most-downloaded leaderboard.
7. **Activity History** — Filterable audit log across actions and resource types with UTC timestamps and IP addresses.
8. **Settings** — Profile update, configurable storage quota and max file size, backend preference, light/dark theme toggle, password change, and live backend health status.

## 13. API Documentation

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/files` | List/search/filter/sort authenticated user's files |
| `POST` | `/api/files/upload` | Upload one or multiple files (`multipart/form-data`) |
| `GET` | `/api/files/<id>` | Get detailed metadata & SHA-256 hash |
| `GET` | `/files/<id>/download` | Download file securely & increment counter |
| `PUT` | `/api/files/<id>/rename` | Rename file with extension & duplicate handling |
| `PUT` | `/api/files/<id>/move` | Move file to another folder or Root |
| `DELETE` | `/api/files/<id>` | Delete file from DB and active storage backend |
| `GET` | `/api/folders` | List all folders for current user |
| `POST` | `/api/folders` | Create a new folder |
| `PUT` | `/api/folders/<id>/rename` | Rename folder |
| `DELETE` | `/api/folders/<id>?mode=move_to_root\|delete_contents` | Safely delete folder |
| `GET` | `/api/analytics` | Storage metrics, category breakdown, and 14-day trends |
| `GET` | `/api/activity` | Filterable user activity log JSON |
| `GET` | `/api/storage/status` | Active storage backend health check |
| `GET/PUT` | `/api/settings` | Read or update user storage preferences |
| `PUT` | `/api/settings/password` | Change account password securely |

## 14. Testing Instructions

```powershell
cd D:\Rakshitha\CloudStorageExplorer
.\.venv\Scripts\pytest.exe -v
```

## 15. Results

All core features—authentication, multi-file upload/download, folder management, quota enforcement, user isolation, security validation, analytics, activity logging, and settings—are implemented and verified by the automated pytest suite and live HTTP checks.

## 16. Limitations

- Built on SQLite and Flask's development server for local zero-cost deployment.
- Live MinIO testing requires a running MinIO server; when unavailable, the application safely falls back to local storage.
- No email verification or file sharing links in the current version.

## 17. Future Enhancements

- Expiring pre-signed share links and team workspaces.
- File versioning and soft-delete recycle bin.
- Production WSGI deployment (Gunicorn/Waitress) with PostgreSQL and MinIO.
- Inline previews for PDF, images, and text/code files.
