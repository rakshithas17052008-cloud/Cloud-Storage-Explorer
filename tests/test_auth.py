"""Authentication and session protection tests."""
from tests.conftest import login_user_client, register_user


def test_register_and_login_flow(client):
    # Registration logs the user in and lands on dashboard
    res = register_user(client, username="rakshitha", email="rakshitha@example.com")
    assert res.status_code == 200
    assert b"Overview Dashboard" in res.data

    # Logout redirects to login
    out = client.post("/logout", follow_redirects=True)
    assert out.status_code == 200
    assert b"Welcome back" in out.data

    # Login with username
    res_in = login_user_client(client, identifier="rakshitha", password="Password123!")
    assert res_in.status_code == 200
    assert b"Overview Dashboard" in res_in.data

    # Logout and login with email
    client.post("/logout", follow_redirects=True)
    res_email = login_user_client(client, identifier="rakshitha@example.com", password="Password123!")
    assert res_email.status_code == 200
    assert b"Overview Dashboard" in res_email.data


def test_duplicate_registration_rejected(client):
    register_user(client, username="bob", email="bob@example.com")
    client.post("/logout", follow_redirects=True)

    dup_user = register_user(client, username="bob", email="bob2@example.com")
    assert dup_user.status_code == 409

    dup_email = register_user(client, username="bob2", email="bob@example.com")
    assert dup_email.status_code == 409


def test_invalid_login_rejected(client):
    register_user(client, username="charlie", email="charlie@example.com")
    client.post("/logout", follow_redirects=True)

    res = client.post("/login", data={"username": "charlie", "password": "WrongPassword"})
    assert res.status_code == 401
    assert b"Invalid credentials" in res.data


def test_protected_routes_require_auth(client):
    for route in ["/dashboard", "/files", "/upload", "/folders", "/analytics", "/activity", "/settings"]:
        res = client.get(route, follow_redirects=False)
        assert res.status_code == 302
        assert "/login" in res.headers["Location"]
