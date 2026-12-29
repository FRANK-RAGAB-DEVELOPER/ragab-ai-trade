from fastapi.testclient import TestClient

from app.main import app


def test_market_monitor_rejects_missing_bearer_token():
    client = TestClient(app)

    response = client.get(
        "/api/v1/automation/market-monitor/XAUUSD"
    )

    assert response.status_code == 401


def test_market_monitor_rejects_invalid_jwt():
    client = TestClient(app)

    response = client.get(
        "/api/v1/automation/market-monitor/XAUUSD",
        headers={"Authorization": "Bearer invalid-token"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid or expired access token"


def test_market_monitor_accepts_valid_jwt(monkeypatch):
    from types import SimpleNamespace
    from uuid import uuid4

    from app.api.v1.dependencies import get_db
    from app.core.security import create_access_token
    from app.models.user import User

    user_id = uuid4()
    user = User(
        id=user_id,
        email="auth-test@example.com",
        password_hash="test-only",
        is_active=True,
    )

    class FakeDatabase:
        async def execute(self, statement):
            return SimpleNamespace(
                scalar_one_or_none=lambda: user
            )

    async def override_get_db():
        yield FakeDatabase()

    monkeypatch.setitem(
        app.dependency_overrides,
        get_db,
        override_get_db,
    )

    token = create_access_token(str(user_id))

    client = TestClient(app)
    response = client.get(
        "/api/v1/automation/market-monitor/XAUUSD",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 503
    assert response.json()["detail"] == "Twelve Data market provider is not configured"


def test_market_monitor_rejects_inactive_user(monkeypatch):
    from types import SimpleNamespace
    from uuid import uuid4

    from app.api.v1.dependencies import get_db
    from app.core.security import create_access_token

    user_id = uuid4()

    class FakeDatabase:
        async def execute(self, statement):
            return SimpleNamespace(
                scalar_one_or_none=lambda: None
            )

    async def override_get_db():
        yield FakeDatabase()

    monkeypatch.setitem(
        app.dependency_overrides,
        get_db,
        override_get_db,
    )

    token = create_access_token(str(user_id))

    client = TestClient(app)
    response = client.get(
        "/api/v1/automation/market-monitor/XAUUSD",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "User not found or inactive"
