"""Shared pytest fixtures for Cloud Storage Explorer tests."""
import pytest
from app import create_app
from app.extensions import db


@pytest.fixture()
def app(tmp_path):
    storage_dir = tmp_path / "storage"
    db_path = tmp_path / "test_cloud.db"
    app = create_app(
        "testing",
        config_overrides={
            "LOCAL_STORAGE_PATH": storage_dir,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_path.as_posix()}",
            "DATABASE_DIR": tmp_path,
            "LOG_DIR": tmp_path / "logs",
            "DEFAULT_USER_QUOTA_MB": 10,
            "MAX_FILE_SIZE_MB": 5,
            "MAX_CONTENT_LENGTH": 5 * 1024 * 1024,
        },
    )
    with app.app_context():
        db.create_all()
    yield app
    with app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def register_user(client, username="alice", email="alice@example.com", password="Password123!", full_name="Alice Tester"):
    return client.post(
        "/register",
        data={
            "username": username,
            "email": email,
            "full_name": full_name,
            "password": password,
            "confirm_password": password,
        },
        follow_redirects=True,
    )


def login_user_client(client, identifier="alice", password="Password123!"):
    return client.post(
        "/login",
        data={"username": identifier, "password": password},
        follow_redirects=True,
    )


@pytest.fixture()
def auth_client(client):
    res = register_user(client)
    assert res.status_code == 200
    return client
