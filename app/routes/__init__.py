"""Routes package."""
from app.routes.auth import auth_bp
from app.routes.dashboard import dashboard_bp
from app.routes.files import files_bp
from app.routes.folders import folders_bp
from app.routes.analytics import analytics_bp
from app.routes.settings import settings_bp

__all__ = [
    "auth_bp",
    "dashboard_bp",
    "files_bp",
    "folders_bp",
    "analytics_bp",
    "settings_bp",
]
