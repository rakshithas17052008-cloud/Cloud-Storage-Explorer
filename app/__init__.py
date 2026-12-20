"""Flask application factory for Cloud Storage Explorer."""
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
from sqlalchemy import event
from sqlalchemy.engine import Engine
from flask import Flask, jsonify, render_template, request
from config.settings import get_config
from app.extensions import csrf, db, login_manager
from app.models.user import User
from app.services.storage_service import StorageService
from app.utils.file_helpers import format_bytes, get_bootstrap_icon


@event.listens_for(Engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, connection_record):
    """Ensure SQLite enforces foreign key constraints on every connection."""
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA foreign_keys=ON")
    except Exception:
        pass
    finally:
        cursor.close()


def _configure_logging(app: Flask) -> None:
    if app.testing:
        return
    log_dir = Path(app.config.get("LOG_DIR", Path("logs")))
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "app.log"
    handler = RotatingFileHandler(log_file, maxBytes=2 * 1024 * 1024, backupCount=3)
    handler.setLevel(logging.INFO)
    handler.setFormatter(
        logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    )
    if not app.logger.handlers:
        app.logger.addHandler(handler)
    app.logger.setLevel(logging.INFO)


def create_app(config_name: str | None = None, config_overrides: dict | None = None) -> Flask:
    app = Flask(
        __name__,
        template_folder="templates",
        static_folder="static",
    )

    cfg_class = get_config(config_name)
    app.config.from_object(cfg_class)
    if config_overrides:
        app.config.update(config_overrides)

    # Ensure runtime directories exist
    Path(app.config["DATABASE_DIR"]).mkdir(parents=True, exist_ok=True)
    Path(app.config["LOCAL_STORAGE_PATH"]).mkdir(parents=True, exist_ok=True)
    Path(app.config["LOG_DIR"]).mkdir(parents=True, exist_ok=True)

    _configure_logging(app)

    # Initialize extensions
    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    # Initialize modular storage service
    app.extensions["storage_service"] = StorageService(app.config)

    @login_manager.user_loader
    def load_user(user_id: str):
        return db.session.get(User, int(user_id))

    # Jinja filters & helpers
    app.jinja_env.filters["format_bytes"] = format_bytes
    app.jinja_env.globals["file_icon"] = get_bootstrap_icon

    # Register blueprints
    from app.routes import (
        analytics_bp,
        auth_bp,
        dashboard_bp,
        files_bp,
        folders_bp,
        settings_bp,
    )

    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(files_bp)
    app.register_blueprint(folders_bp)
    app.register_blueprint(analytics_bp)
    app.register_blueprint(settings_bp)

    # Security headers
    @app.after_request
    def apply_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    # Error handlers
    @app.errorhandler(404)
    def not_found(error):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Requested resource not found."}), 404
        return render_template("errors/404.html"), 404

    @app.errorhandler(413)
    def payload_too_large(error):
        max_mb = app.config.get("MAX_FILE_SIZE_MB", 25)
        msg = f"File exceeds the maximum allowed upload size of {max_mb} MB."
        if request.path.startswith("/api/"):
            return jsonify({"error": msg}), 413
        return render_template("errors/500.html", message=msg, code=413), 413

    @app.errorhandler(500)
    def internal_error(error):
        db.session.rollback()
        if request.path.startswith("/api/"):
            return jsonify({"error": "An internal server error occurred."}), 500
        return render_template("errors/500.html", message="Internal server error.", code=500), 500

    # Create database tables automatically
    with app.app_context():
        db.create_all()

    return app
