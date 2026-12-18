import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

TEST_SECRET = "test-secret-key-that-is-long-enough-1234567890"


def make_settings(**overrides) -> Settings:
    values = {
        "database_url": "sqlite://",
        "secret_key": TEST_SECRET,
        "rate_limit_enabled": False,
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


def make_client(**overrides) -> TestClient:
    return TestClient(create_app(make_settings(**overrides)))


@pytest.fixture
def client():
    with make_client() as test_client:
        yield test_client


def register_and_login(test_client: TestClient, email: str, password: str = "password123"):
    """Create a user and return Authorization headers for it."""
    response = test_client.post(
        "/auth/register", json={"email": email, "password": password}
    )
    assert response.status_code == 201, response.text
    response = test_client.post(
        "/auth/login", data={"username": email, "password": password}
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def auth_headers(client):
    return register_and_login(client, "alice@example.com")


@pytest.fixture
def other_headers(client):
    return register_and_login(client, "bob@example.com")
