"""Modular storage backend abstraction supporting Local FS and optional MinIO S3."""
from abc import ABC, abstractmethod
import io
import logging
from pathlib import Path
from typing import BinaryIO
from flask import current_app
from app.utils.file_helpers import safe_join_storage

logger = logging.getLogger(__name__)


class BaseStorageBackend(ABC):
    """Abstract interface for cloud object storage backends."""

    backend_name: str = "base"

    @abstractmethod
    def save(self, storage_key: str, stream: BinaryIO, content_type: str, size_bytes: int) -> str:
        """Persist file data under storage_key and return the key."""

    @abstractmethod
    def open(self, storage_key: str) -> BinaryIO:
        """Return a readable binary stream for the stored object."""

    @abstractmethod
    def delete(self, storage_key: str) -> bool:
        """Remove object from storage. Returns True if deleted or absent."""

    @abstractmethod
    def exists(self, storage_key: str) -> bool:
        """Check whether the object exists in storage."""

    @abstractmethod
    def health_check(self) -> dict:
        """Return health metadata for this backend."""


class LocalStorageBackend(BaseStorageBackend):
    """Zero-cost local filesystem object storage isolated per user prefix."""

    backend_name = "local"

    def __init__(self, base_path: Path):
        self.base_path = Path(base_path).resolve()
        self.base_path.mkdir(parents=True, exist_ok=True)

    def save(self, storage_key: str, stream: BinaryIO, content_type: str, size_bytes: int) -> str:
        target = safe_join_storage(self.base_path, storage_key)
        target.parent.mkdir(parents=True, exist_ok=True)
        stream.seek(0)
        with open(target, "wb") as out_file:
            while True:
                chunk = stream.read(65536)
                if not chunk:
                    break
                out_file.write(chunk)
        return storage_key

    def open(self, storage_key: str) -> BinaryIO:
        target = safe_join_storage(self.base_path, storage_key)
        if not target.is_file():
            raise FileNotFoundError(f"Stored object not found: {storage_key}")
        return open(target, "rb")

    def delete(self, storage_key: str) -> bool:
        target = safe_join_storage(self.base_path, storage_key)
        if target.is_file():
            target.unlink()
            return True
        return False

    def exists(self, storage_key: str) -> bool:
        try:
            target = safe_join_storage(self.base_path, storage_key)
            return target.is_file()
        except ValueError:
            return False

    def health_check(self) -> dict:
        return {
            "backend": "local",
            "status": "online",
            "location": str(self.base_path),
            "writable": self.base_path.exists(),
        }


class MinIOStorageBackend(BaseStorageBackend):
    """Optional S3-compatible MinIO object storage backend."""

    backend_name = "minio"

    def __init__(
        self,
        endpoint: str,
        access_key: str,
        secret_key: str,
        bucket: str,
        secure: bool = False,
    ):
        self.endpoint = endpoint
        self.bucket = bucket
        self.secure = secure
        try:
            from minio import Minio
        except ImportError as exc:
            raise RuntimeError(
                "The 'minio' package is required for MinIO storage backend."
            ) from exc

        self.client = Minio(
            endpoint=endpoint,
            access_key=access_key,
            secret_key=secret_key,
            secure=secure,
        )
        self._ensure_bucket()

    def _ensure_bucket(self) -> None:
        if not self.client.bucket_exists(self.bucket):
            self.client.make_bucket(self.bucket)

    def save(self, storage_key: str, stream: BinaryIO, content_type: str, size_bytes: int) -> str:
        stream.seek(0)
        self.client.put_object(
            bucket_name=self.bucket,
            object_name=storage_key,
            data=stream,
            length=size_bytes,
            content_type=content_type or "application/octet-stream",
        )
        return storage_key

    def open(self, storage_key: str) -> BinaryIO:
        response = self.client.get_object(self.bucket, storage_key)
        try:
            data = response.read()
        finally:
            response.close()
            response.release_conn()
        return io.BytesIO(data)

    def delete(self, storage_key: str) -> bool:
        self.client.remove_object(self.bucket, storage_key)
        return True

    def exists(self, storage_key: str) -> bool:
        try:
            self.client.stat_object(self.bucket, storage_key)
            return True
        except Exception:
            return False

    def health_check(self) -> dict:
        try:
            ok = self.client.bucket_exists(self.bucket)
            return {
                "backend": "minio",
                "status": "online" if ok else "degraded",
                "endpoint": self.endpoint,
                "bucket": self.bucket,
            }
        except Exception as exc:
            return {
                "backend": "minio",
                "status": "offline",
                "endpoint": self.endpoint,
                "error": str(exc),
            }


class StorageService:
    """Factory and facade for managing configured storage backends."""

    def __init__(self, config: dict):
        self.config = config
        self.configured_backend = str(config.get("STORAGE_BACKEND", "local")).lower()
        self.local_backend = LocalStorageBackend(Path(config["LOCAL_STORAGE_PATH"]))
        self._minio_backend: MinIOStorageBackend | None = None
        self._active_backend: BaseStorageBackend = self.local_backend
        self.fallback_reason: str | None = None

        if self.configured_backend == "minio":
            try:
                self._minio_backend = MinIOStorageBackend(
                    endpoint=config.get("MINIO_ENDPOINT", "localhost:9000"),
                    access_key=config.get("MINIO_ACCESS_KEY", "minioadmin"),
                    secret_key=config.get("MINIO_SECRET_KEY", "minioadmin"),
                    bucket=config.get("MINIO_BUCKET", "cloud-storage-explorer"),
                    secure=bool(config.get("MINIO_SECURE", False)),
                )
                self._active_backend = self._minio_backend
            except Exception as exc:
                self.fallback_reason = str(exc)
                logger.warning(
                    "MinIO backend unavailable (%s). Falling back to local storage.", exc
                )
                self._active_backend = self.local_backend

    @property
    def active_backend_name(self) -> str:
        return self._active_backend.backend_name

    def get_backend(self, backend_name: str | None = None) -> BaseStorageBackend:
        target = (backend_name or self._active_backend.backend_name).lower()
        if target == "minio" and self._minio_backend is not None:
            return self._minio_backend
        return self.local_backend

    def save(self, storage_key: str, stream: BinaryIO, content_type: str, size_bytes: int) -> tuple[str, str]:
        backend = self._active_backend
        backend.save(storage_key, stream, content_type, size_bytes)
        return storage_key, backend.backend_name

    def open(self, storage_key: str, backend_name: str | None = None) -> BinaryIO:
        return self.get_backend(backend_name).open(storage_key)

    def delete(self, storage_key: str, backend_name: str | None = None) -> bool:
        return self.get_backend(backend_name).delete(storage_key)

    def exists(self, storage_key: str, backend_name: str | None = None) -> bool:
        return self.get_backend(backend_name).exists(storage_key)

    def status(self) -> dict:
        info = self._active_backend.health_check()
        info["configured_backend"] = self.configured_backend
        info["active_backend"] = self.active_backend_name
        info["minio_available"] = self._minio_backend is not None
        if self.fallback_reason:
            info["fallback_reason"] = self.fallback_reason
        return info


def get_storage_service() -> StorageService:
    return current_app.extensions["storage_service"]
