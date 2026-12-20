"""Application configuration loaded from environment variables."""
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _parse_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _parse_extensions(value: str | None) -> set[str]:
    default_exts = (
        "txt,pdf,png,jpg,jpeg,gif,webp,svg,doc,docx,xls,xlsx,ppt,pptx,"
        "csv,json,xml,md,zip,tar,gz,py,js,html,css,mp3,wav,mp4"
    )
    raw = value if value is not None else default_exts
    return {ext.strip().lower().lstrip(".") for ext in raw.split(",") if ext.strip()}


def _resolve_sqlite_uri(raw_url: str | None, default_db_path: Path) -> str:
    if not raw_url:
        return f"sqlite:///{default_db_path.as_posix()}"
    if raw_url.startswith("sqlite:///") and not raw_url.startswith("sqlite:////"):
        rel = raw_url[len("sqlite:///"):]
        if not os.path.isabs(rel) and not (len(rel) > 1 and rel[1] == ":"):
            abs_path = (BASE_DIR / rel).resolve()
            abs_path.parent.mkdir(parents=True, exist_ok=True)
            return f"sqlite:///{abs_path.as_posix()}"
    return raw_url


class Config:
    """Base configuration shared across environments."""

    BASE_DIR = BASE_DIR
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-insecure-change-me-in-production-9f4c2a")
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    DATABASE_DIR = BASE_DIR / "database"
    LOG_DIR = BASE_DIR / "logs"

    SQLALCHEMY_DATABASE_URI = _resolve_sqlite_uri(
        os.getenv("DATABASE_URL"),
        DATABASE_DIR / "cloud_storage.db",
    )

    # Storage backend settings
    STORAGE_BACKEND = os.getenv("STORAGE_BACKEND", "local").strip().lower()
    _local_storage = os.getenv("LOCAL_STORAGE_PATH", "storage")
    LOCAL_STORAGE_PATH = (
        Path(_local_storage)
        if os.path.isabs(_local_storage)
        else (BASE_DIR / _local_storage).resolve()
    )

    DEFAULT_USER_QUOTA_MB = int(os.getenv("DEFAULT_USER_QUOTA_MB", "100"))
    MAX_FILE_SIZE_MB = int(os.getenv("MAX_FILE_SIZE_MB", "25"))
    MAX_CONTENT_LENGTH = MAX_FILE_SIZE_MB * 1024 * 1024

    ALLOWED_EXTENSIONS = _parse_extensions(os.getenv("ALLOWED_EXTENSIONS"))

    # Optional MinIO configuration
    MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT", "localhost:9000")
    MINIO_ACCESS_KEY = os.getenv("MINIO_ACCESS_KEY", "minioadmin")
    MINIO_SECRET_KEY = os.getenv("MINIO_SECRET_KEY", "minioadmin")
    MINIO_BUCKET = os.getenv("MINIO_BUCKET", "cloud-storage-explorer")
    MINIO_SECURE = _parse_bool(os.getenv("MINIO_SECURE"), default=False)

    # Session security
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _parse_bool(os.getenv("SESSION_COOKIE_SECURE"), default=False)
    WTF_CSRF_ENABLED = True
    WTF_CSRF_TIME_LIMIT = 3600


class DevelopmentConfig(Config):
    """Development configuration."""

    DEBUG = True
    TESTING = False


class ProductionConfig(Config):
    """Production configuration."""

    DEBUG = False
    TESTING = False
    SESSION_COOKIE_SECURE = _parse_bool(os.getenv("SESSION_COOKIE_SECURE"), default=False)


class TestingConfig(Config):
    """Testing configuration using isolated temporary resources."""

    DEBUG = False
    TESTING = True
    WTF_CSRF_ENABLED = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    DEFAULT_USER_QUOTA_MB = 10
    MAX_FILE_SIZE_MB = 5
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024


def get_config(config_name: str | None = None):
    env = (config_name or os.getenv("FLASK_ENV", "development")).strip().lower()
    mapping = {
        "development": DevelopmentConfig,
        "dev": DevelopmentConfig,
        "production": ProductionConfig,
        "prod": ProductionConfig,
        "testing": TestingConfig,
        "test": TestingConfig,
    }
    return mapping.get(env, DevelopmentConfig)
