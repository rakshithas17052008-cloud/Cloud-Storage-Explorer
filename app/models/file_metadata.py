"""File metadata model for tracking uploaded objects per user."""
from datetime import datetime, timezone
from app.extensions import db


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class FileMetadata(db.Model):
    __tablename__ = "file_metadata"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    folder_id = db.Column(
        db.Integer,
        db.ForeignKey("folders.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    original_filename = db.Column(db.String(255), nullable=False, index=True)
    stored_filename = db.Column(db.String(255), nullable=False, unique=True)
    storage_key = db.Column(db.String(512), nullable=False, unique=True)
    storage_backend = db.Column(db.String(20), nullable=False, default="local")
    extension = db.Column(db.String(32), nullable=False, default="", index=True)
    mime_type = db.Column(db.String(128), nullable=False, default="application/octet-stream")
    category = db.Column(db.String(32), nullable=False, default="Other", index=True)
    size_bytes = db.Column(db.BigInteger, nullable=False, default=0)
    sha256_hash = db.Column(db.String(64), nullable=False, default="")
    download_count = db.Column(db.Integer, nullable=False, default=0)
    uploaded_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, index=True)
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )

    user = db.relationship("User", back_populates="files")
    folder = db.relationship("Folder", back_populates="files")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "folder_id": self.folder_id,
            "folder_name": self.folder.name if self.folder else "Root",
            "folder_path": self.folder.get_path() if self.folder else "/",
            "original_filename": self.original_filename,
            "storage_backend": self.storage_backend,
            "extension": self.extension,
            "mime_type": self.mime_type,
            "category": self.category,
            "size_bytes": int(self.size_bytes or 0),
            "sha256_hash": self.sha256_hash,
            "download_count": self.download_count,
            "uploaded_at": self.uploaded_at.isoformat() if self.uploaded_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
