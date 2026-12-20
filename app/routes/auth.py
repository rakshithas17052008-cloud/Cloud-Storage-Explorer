"""Authentication routes: registration, login, and logout."""
import re
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from app.extensions import db
from app.models.storage_settings import StorageSettings
from app.models.user import User
from app.services.activity_service import log_activity
from flask import current_app

auth_bp = Blueprint("auth", __name__)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
USERNAME_RE = re.compile(r"^[a-zA-Z0-9_.-]{3,32}$")


@auth_bp.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.overview"))
    return redirect(url_for("auth.login"))


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.overview"))

    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        full_name = (request.form.get("full_name") or "").strip()
        password = request.form.get("password") or ""
        confirm_password = request.form.get("confirm_password") or ""

        if not USERNAME_RE.match(username):
            flash("Username must be 3-32 characters (letters, numbers, _, ., -).", "danger")
            return render_template("auth/register.html", form_data=request.form), 400

        if not EMAIL_RE.match(email):
            flash("Please provide a valid email address.", "danger")
            return render_template("auth/register.html", form_data=request.form), 400

        if len(password) < 8:
            flash("Password must be at least 8 characters long.", "danger")
            return render_template("auth/register.html", form_data=request.form), 400

        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("auth/register.html", form_data=request.form), 400

        if User.query.filter_by(username=username).first():
            flash("That username is already taken.", "danger")
            return render_template("auth/register.html", form_data=request.form), 409

        if User.query.filter_by(email=email).first():
            flash("An account with that email already exists.", "danger")
            return render_template("auth/register.html", form_data=request.form), 409

        user = User(
            username=username,
            email=email,
            full_name=full_name or username,
        )
        user.set_password(password)
        db.session.add(user)
        db.session.flush()

        settings = StorageSettings(
            user_id=user.id,
            quota_mb=current_app.config.get("DEFAULT_USER_QUOTA_MB", 100),
            max_file_size_mb=current_app.config.get("MAX_FILE_SIZE_MB", 25),
            preferred_backend=current_app.config.get("STORAGE_BACKEND", "local"),
            theme="light",
        )
        db.session.add(settings)
        log_activity(
            user_id=user.id,
            action="REGISTER",
            resource_type="auth",
            resource_name=user.username,
            details="Created new Cloud Storage Explorer account",
            commit=False,
        )
        db.session.commit()

        login_user(user)
        flash("Account created successfully. Welcome to Cloud Storage Explorer!", "success")
        return redirect(url_for("dashboard.overview"))

    return render_template("auth/register.html", form_data={})


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.overview"))

    if request.method == "POST":
        identifier = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        remember = bool(request.form.get("remember"))

        if not identifier or not password:
            flash("Please enter your username/email and password.", "danger")
            return render_template("auth/login.html", identifier=identifier), 400

        user = User.query.filter(
            (User.username == identifier) | (User.email == identifier.lower())
        ).first()

        if user is None or not user.check_password(password):
            flash("Invalid credentials. Please try again.", "danger")
            return render_template("auth/login.html", identifier=identifier), 401

        if not user.is_active:
            flash("This account has been deactivated.", "warning")
            return render_template("auth/login.html", identifier=identifier), 403

        login_user(user, remember=remember)
        log_activity(
            user_id=user.id,
            action="LOGIN",
            resource_type="auth",
            resource_name=user.username,
            details="User signed in",
        )

        next_page = request.args.get("next")
        if next_page and next_page.startswith("/") and not next_page.startswith("//"):
            return redirect(next_page)
        return redirect(url_for("dashboard.overview"))

    return render_template("auth/login.html", identifier="")


@auth_bp.route("/logout", methods=["GET", "POST"])
@login_required
def logout():
    log_activity(
        user_id=current_user.id,
        action="LOGOUT",
        resource_type="auth",
        resource_name=current_user.username,
        details="User signed out",
    )
    logout_user()
    flash("You have been signed out safely.", "info")
    return redirect(url_for("auth.login"))
