"""Per-user storage settings model."""
from datetime import datetime, timezone
from app.extensions import db


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class StorageSettings(db.Model):
    __tablename__ = "storage_settings"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    quota_mb = db.Column(db.Integer, nullable=False, default=100)
    max_file_size_mb = db.Column(db.Integer, nullable=False, default=25)
    preferred_backend = db.Column(db.String(20), nullable=False, default="local")
    theme = db.Column(db.String(20), nullable=False, default="light")
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )

    user = db.relationship("User", back_populates="storage_settings")

    def to_dict(self) -> dict:
        return {
            "user_id": self.user_id,
            "quota_mb": self.quota_mb,
            "max_file_size_mb": self.max_file_size_mb,
            "preferred_backend": self.preferred_backend,
            "theme": self.theme,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
