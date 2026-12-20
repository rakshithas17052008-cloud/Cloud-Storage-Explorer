"""Hierarchical folder model isolated per user."""
from datetime import datetime, timezone
from app.extensions import db


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Folder(db.Model):
    __tablename__ = "folders"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    parent_id = db.Column(
        db.Integer,
        db.ForeignKey("folders.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    name = db.Column(db.String(120), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )

    user = db.relationship("User", back_populates="folders")
    parent = db.relationship(
        "Folder",
        remote_side=[id],
        backref=db.backref("subfolders", lazy="dynamic", cascade="all, delete-orphan"),
    )
    files = db.relationship(
        "FileMetadata",
        back_populates="folder",
        lazy="dynamic",
    )

    def get_path(self) -> str:
        """Return virtual path from root (e.g., '/Documents/Projects')."""
        parts = [self.name]
        current = self.parent
        visited = {self.id}
        while current is not None and current.id not in visited:
            visited.add(current.id)
            parts.append(current.name)
            current = current.parent
        return "/" + "/".join(reversed(parts))

    def get_breadcrumbs(self) -> list[dict]:
        chain = []
        current = self
        visited = set()
        while current is not None and current.id not in visited:
            visited.add(current.id)
            chain.append({"id": current.id, "name": current.name})
            current = current.parent
        return list(reversed(chain))

    def get_descendant_ids(self) -> list[int]:
        """Collect all nested subfolder IDs including self."""
        result = [self.id]
        stack = [self]
        seen = {self.id}
        while stack:
            node = stack.pop()
            for child in node.subfolders.all():
                if child.id not in seen:
                    seen.add(child.id)
                    result.append(child.id)
                    stack.append(child)
        return result

    def get_file_count(self) -> int:
        return self.files.count()

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "parent_id": self.parent_id,
            "name": self.name,
            "path": self.get_path(),
            "file_count": self.get_file_count(),
            "subfolder_count": self.subfolders.count(),
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
