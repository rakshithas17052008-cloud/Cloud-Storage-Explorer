"""User model with secure password hashing and user isolation relationships."""
from datetime import datetime, timezone
from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash
from app.extensions import db


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    full_name = db.Column(db.String(120), nullable=False, default="")
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="user")
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    # Relationships
    storage_settings = db.relationship(
        "StorageSettings",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    folders = db.relationship(
        "Folder",
        back_populates="user",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )
    files = db.relationship(
        "FileMetadata",
        back_populates="user",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )
    activity_logs = db.relationship(
        "ActivityLog",
        back_populates="user",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password, method="pbkdf2:sha256:600000")

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def get_used_bytes(self) -> int:
        total = (
            db.session.query(db.func.coalesce(db.func.sum(FileMetadata.size_bytes), 0))
            .filter(FileMetadata.user_id == self.id)
            .scalar()
        )
        return int(total or 0)

    def get_quota_bytes(self, default_mb: int = 100) -> int:
        quota_mb = self.storage_settings.quota_mb if self.storage_settings else default_mb
        return int(quota_mb) * 1024 * 1024

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "username": self.username,
            "email": self.email,
            "full_name": self.full_name,
            "role": self.role,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


# Late import avoids circular dependency for aggregate query
from app.models.file_metadata import FileMetadata  # noqa: E402, F401
