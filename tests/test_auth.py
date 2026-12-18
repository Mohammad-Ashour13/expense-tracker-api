import uuid
from datetime import timedelta

from app.security import create_access_token

from .conftest import TEST_SECRET, make_client, register_and_login


def test_health_returns_ok(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_register_returns_user_without_password(client):
    response = client.post(
        "/auth/register",
        json={"email": "alice@example.com", "password": "password123"},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "alice@example.com"
    assert uuid.UUID(body["id"])
    assert "password" not in body
    assert "password_hash" not in body


def test_register_normalizes_email_and_rejects_duplicates(client):
    first = client.post(
        "/auth/register", json={"email": "Alice@Example.com", "password": "password123"}
    )
    assert first.status_code == 201
    assert first.json()["email"] == "alice@example.com"

    duplicate = client.post(
        "/auth/register", json={"email": "ALICE@example.com", "password": "password123"}
    )
    assert duplicate.status_code == 409


def test_register_rejects_invalid_email(client):
    response = client.post(
        "/auth/register", json={"email": "not-an-email", "password": "password123"}
    )
    assert response.status_code == 422


def test_register_rejects_short_password(client):
    response = client.post(
        "/auth/register", json={"email": "a@example.com", "password": "short"}
    )
    assert response.status_code == 422


def test_login_returns_bearer_token_that_works(client):
    headers = register_and_login(client, "alice@example.com")
    response = client.get("/auth/me", headers=headers)
    assert response.status_code == 200
    assert response.json()["email"] == "alice@example.com"


def test_login_is_case_insensitive_on_email(client):
    client.post(
        "/auth/register", json={"email": "alice@example.com", "password": "password123"}
    )
    response = client.post(
        "/auth/login", data={"username": "ALICE@example.com", "password": "password123"}
    )
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"


def test_login_failures_share_one_generic_message(client):
    client.post(
        "/auth/register", json={"email": "alice@example.com", "password": "password123"}
    )
    wrong_password = client.post(
        "/auth/login", data={"username": "alice@example.com", "password": "wrong-password"}
    )
    unknown_user = client.post(
        "/auth/login", data={"username": "nobody@example.com", "password": "password123"}
    )
    assert wrong_password.status_code == 401
    assert unknown_user.status_code == 401
    assert wrong_password.json() == unknown_user.json()
    assert wrong_password.json()["detail"] == "Incorrect email or password"


def test_login_requires_form_data_not_json(client):
    response = client.post(
        "/auth/login", json={"username": "a@example.com", "password": "password123"}
    )
    assert response.status_code == 422


def test_me_requires_token(client):
    assert client.get("/auth/me").status_code == 401


def test_me_rejects_garbage_token(client):
    response = client.get("/auth/me", headers={"Authorization": "Bearer nonsense"})
    assert response.status_code == 401


def test_me_rejects_expired_token(client):
    register_and_login(client, "alice@example.com")
    user_id = client.post(
        "/auth/login", data={"username": "alice@example.com", "password": "password123"}
    )
    assert user_id.status_code == 200
    me = client.get(
        "/auth/me", headers={"Authorization": f"Bearer {user_id.json()['access_token']}"}
    ).json()["id"]
    token = create_access_token(me, TEST_SECRET, timedelta(seconds=-5))
    response = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


def test_me_rejects_token_signed_with_other_secret(client):
    me = register_and_login(client, "alice@example.com")
    user_id = client.get("/auth/me", headers=me).json()["id"]
    token = create_access_token(user_id, "another-secret-" + "x" * 40, timedelta(hours=1))
    response = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


def test_me_rejects_token_for_unknown_user(client):
    token = create_access_token(str(uuid.uuid4()), TEST_SECRET, timedelta(hours=1))
    response = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


def test_me_rejects_token_with_non_uuid_subject(client):
    token = create_access_token("not-a-uuid", TEST_SECRET, timedelta(hours=1))
    response = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


def test_register_requires_invite_code_when_configured():
    with make_client(invite_code="class-2026") as client:
        body = {"email": "a@example.com", "password": "password123"}
        assert client.post("/auth/register", json=body).status_code == 403
        wrong = client.post("/auth/register", json={**body, "invite_code": "nope"})
        assert wrong.status_code == 403
        ok = client.post("/auth/register", json={**body, "invite_code": "class-2026"})
        assert ok.status_code == 201


def test_auth_endpoints_are_rate_limited():
    with make_client(rate_limit_enabled=True, rate_limit_auth="2/minute") as client:
        attempt = {"username": "a@example.com", "password": "password123"}
        assert client.post("/auth/login", data=attempt).status_code == 401
        assert client.post("/auth/login", data=attempt).status_code == 401
        limited = client.post("/auth/login", data=attempt)
        assert limited.status_code == 429


def test_default_rate_limit_applies_to_other_endpoints():
    with make_client(rate_limit_enabled=True, rate_limit_default="2/minute") as client:
        assert client.get("/health").status_code == 200
        assert client.get("/health").status_code == 200
        assert client.get("/health").status_code == 429


def test_cloudflare_header_is_used_as_client_key_only_when_trusted():
    options = {
        "rate_limit_enabled": True,
        "rate_limit_default": "1/minute",
    }
    with make_client(trust_cloudflare_headers=True, **options) as client:
        first = client.get("/health", headers={"CF-Connecting-IP": "1.1.1.1"})
        other = client.get("/health", headers={"CF-Connecting-IP": "2.2.2.2"})
        again = client.get("/health", headers={"CF-Connecting-IP": "1.1.1.1"})
        assert (first.status_code, other.status_code, again.status_code) == (200, 200, 429)

    with make_client(trust_cloudflare_headers=False, **options) as client:
        first = client.get("/health", headers={"CF-Connecting-IP": "1.1.1.1"})
        spoofed = client.get("/health", headers={"CF-Connecting-IP": "2.2.2.2"})
        assert (first.status_code, spoofed.status_code) == (200, 429)


def test_cors_allows_configured_origin_only():
    with make_client(cors_origins="http://localhost:5000") as client:
        allowed = client.get("/health", headers={"Origin": "http://localhost:5000"})
        denied = client.get("/health", headers={"Origin": "http://evil.example"})
        assert allowed.headers.get("access-control-allow-origin") == "http://localhost:5000"
        assert "access-control-allow-origin" not in denied.headers
