from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app


def test_mt5_registration_returns_token_once(monkeypatch):
    from app.api.v1.dependencies import get_current_user
    from app.db.session import get_db

    user_id = uuid4()
    account_id = uuid4()

    user = SimpleNamespace(id=user_id, is_active=True)
    account = SimpleNamespace(
        id=account_id,
        user_id=user_id,
        is_active=True,
        mode="paper",
    )

    class FakeDatabase:
        terminal = None

        async def execute(self, statement):
            return SimpleNamespace(
                scalar_one_or_none=lambda: account
            )

        def add(self, terminal):
            self.terminal = terminal

        async def commit(self):
            pass

        async def refresh(self, terminal):
            terminal.id = uuid4()
            terminal.created_at = datetime.now(timezone.utc)

    db = FakeDatabase()

    async def override_get_db():
        yield db

    monkeypatch.setitem(app.dependency_overrides, get_db, override_get_db)
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: user)

    try:
        response = TestClient(app).post(
            "/api/v1/mt5/register",
            json={
                "trading_account_id": str(account_id),
                "terminal_name": "Test MT5",
            },
        )

        assert response.status_code == 201
        data = response.json()
        assert data["access_token"]
        assert data["token_type"] == "bearer"
        assert "token_hash" not in data
        assert db.terminal.token_hash != data["access_token"]
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(get_current_user, None)


def test_mt5_registration_rejects_account_not_owned(monkeypatch):
    from app.api.v1.dependencies import get_current_user
    from app.db.session import get_db

    user = SimpleNamespace(id=uuid4(), is_active=True)
    account_id = uuid4()

    class FakeDatabase:
        async def execute(self, statement):
            return SimpleNamespace(
                scalar_one_or_none=lambda: None
            )

    async def override_get_db():
        yield FakeDatabase()

    monkeypatch.setitem(app.dependency_overrides, get_db, override_get_db)
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: user)

    try:
        response = TestClient(app).post(
            "/api/v1/mt5/register",
            json={
                "trading_account_id": str(account_id),
                "terminal_name": "Unauthorized terminal",
            },
        )

        assert response.status_code == 404
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(get_current_user, None)


def test_mt5_heartbeat_rejects_missing_token():
    response = TestClient(app).post("/api/v1/mt5/heartbeat")
    assert response.status_code == 401


def test_mt5_heartbeat_accepts_valid_terminal_token(monkeypatch):
    from app.api.v1.mt5_dependencies import get_authenticated_mt5_terminal
    from app.core.security import (
        generate_mt5_terminal_token,
        hash_mt5_terminal_token,
    )
    from app.db.session import get_db

    token = generate_mt5_terminal_token()
    terminal = SimpleNamespace(
        id=uuid4(),
        terminal_name="Test MT5",
        token_hash=hash_mt5_terminal_token(token),
        is_active=True,
        is_revoked=False,
        last_seen_at=None,
    )

    class FakeDatabase:
        async def execute(self, statement):
            return SimpleNamespace(
                scalar_one_or_none=lambda: terminal
            )

        async def commit(self):
            pass

    db = FakeDatabase()

    async def override_get_db():
        yield db

    monkeypatch.setitem(app.dependency_overrides, get_db, override_get_db)

    try:
        response = TestClient(app).post(
            "/api/v1/mt5/heartbeat",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["authenticated"] is True
        assert data["execution_enabled"] is False
        assert data["terminal_name"] == "Test MT5"
        assert terminal.last_seen_at is not None
    finally:
        app.dependency_overrides.pop(get_db, None)


def test_mt5_heartbeat_rejects_invalid_token(monkeypatch):
    from app.db.session import get_db

    class FakeDatabase:
        async def execute(self, statement):
            return SimpleNamespace(
                scalar_one_or_none=lambda: None
            )

    async def override_get_db():
        yield FakeDatabase()

    monkeypatch.setitem(app.dependency_overrides, get_db, override_get_db)

    try:
        response = TestClient(app).post(
            "/api/v1/mt5/heartbeat",
            headers={"Authorization": "Bearer invalid-terminal-token"},
        )
        assert response.status_code == 401
    finally:
        app.dependency_overrides.pop(get_db, None)


def test_mt5_terminal_can_be_revoked_by_owner(monkeypatch):
    from app.api.v1.dependencies import get_current_user
    from app.db.session import get_db

    user_id = uuid4()
    terminal = SimpleNamespace(
        id=uuid4(),
        user_id=user_id,
        is_active=True,
        is_revoked=False,
    )
    user = SimpleNamespace(id=user_id, is_active=True)

    class FakeDatabase:
        async def execute(self, statement):
            return SimpleNamespace(
                scalar_one_or_none=lambda: terminal
            )

        async def commit(self):
            pass

    async def override_get_db():
        yield FakeDatabase()

    monkeypatch.setitem(app.dependency_overrides, get_db, override_get_db)
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: user)

    try:
        response = TestClient(app).post(
            f"/api/v1/mt5/terminals/{terminal.id}/revoke"
        )
        assert response.status_code == 200
        assert terminal.is_active is False
        assert terminal.is_revoked is True
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(get_current_user, None)


def test_mt5_status_report_accepts_demo_account(monkeypatch):
    from app.api.v1.mt5_dependencies import get_authenticated_mt5_terminal
    from app.db.session import get_db

    terminal = SimpleNamespace(id=uuid4())

    class FakeDatabase:
        async def commit(self):
            pass

        async def refresh(self, obj):
            pass

    async def override_get_db():
        yield FakeDatabase()

    monkeypatch.setitem(
        app.dependency_overrides,
        get_authenticated_mt5_terminal,
        lambda: terminal,
    )
    monkeypatch.setitem(app.dependency_overrides, get_db, override_get_db)

    payload = {
        "connection_status": "connected",
        "account_trade_mode": "demo",
        "broker_server": "Demo-Server",
        "account_currency": "USD",
        "account_balance": 100.00,
        "account_equity": 105.00,
        "account_margin": 10.00,
        "account_free_margin": 95.00,
        "terminal_version": "5.0",
    }

    try:
        response = TestClient(app).post(
            "/api/v1/mt5/status",
            json=payload,
        )

        assert response.status_code == 200
        data = response.json()
        assert data["authenticated"] is True
        assert data["execution_enabled"] is False
        assert data["account_trade_mode"] == "demo"
        assert data["account_currency"] == "USD"
        assert data["account_balance"] == 100
        assert terminal.status_reported_at is not None
    finally:
        app.dependency_overrides.pop(
            get_authenticated_mt5_terminal, None
        )
        app.dependency_overrides.pop(get_db, None)


def test_mt5_status_report_rejects_real_account_mode(monkeypatch):
    from app.api.v1.mt5_dependencies import get_authenticated_mt5_terminal
    from app.db.session import get_db

    terminal = SimpleNamespace(id=uuid4())

    class FakeDatabase:
        async def commit(self):
            raise AssertionError("Invalid report must not be saved")

    async def override_get_db():
        yield FakeDatabase()

    monkeypatch.setitem(
        app.dependency_overrides,
        get_authenticated_mt5_terminal,
        lambda: terminal,
    )
    monkeypatch.setitem(app.dependency_overrides, get_db, override_get_db)

    payload = {
        "connection_status": "connected",
        "account_trade_mode": "real",
        "broker_server": "Broker-Server",
        "account_currency": "USD",
        "account_balance": 100,
        "account_equity": 100,
        "account_margin": 0,
        "account_free_margin": 100,
        "terminal_version": "5.0",
    }

    try:
        response = TestClient(app).post(
            "/api/v1/mt5/status",
            json=payload,
        )

        assert response.status_code == 422
    finally:
        app.dependency_overrides.pop(
            get_authenticated_mt5_terminal, None
        )
        app.dependency_overrides.pop(get_db, None)


def test_mt5_terminal_monitoring_statuses_and_user_isolation(monkeypatch):
    from app.api.v1.dependencies import get_current_user
    from app.db.session import get_db

    user_id = uuid4()
    other_user_id = uuid4()
    now = datetime.now(timezone.utc)

    user = SimpleNamespace(id=user_id, is_active=True)

    def make_terminal(
        owner_id,
        name,
        last_seen_at=None,
        is_active=True,
        is_revoked=False,
    ):
        return SimpleNamespace(
            id=uuid4(),
            user_id=owner_id,
            trading_account_id=uuid4(),
            terminal_name=name,
            broker_name="Demo Broker",
            broker_account_id="123456",
            is_active=is_active,
            is_revoked=is_revoked,
            last_seen_at=last_seen_at,
            connection_status="connected",
            status_reported_at=now,
            account_trade_mode="demo",
            broker_server="Demo-Server",
            account_currency="USD",
            account_balance=100.0,
            account_equity=100.0,
            account_margin=0.0,
            account_free_margin=100.0,
            terminal_version="500",
        )

    terminals = [
        make_terminal(user_id, "Connected MT5", now),
        make_terminal(
            user_id,
            "Disconnected MT5",
            now - timedelta(minutes=5),
        ),
        make_terminal(user_id, "Never Connected MT5"),
        make_terminal(
            user_id,
            "Revoked MT5",
            now,
            is_active=False,
            is_revoked=True,
        ),
        make_terminal(other_user_id, "Other User MT5", now),
    ]

    class FakeResult:
        def __init__(self, items):
            self.items = items

        def scalars(self):
            return self

        def all(self):
            return self.items

    class FakeDatabase:
        async def execute(self, statement):
            compiled = statement.compile()
            assert user_id in compiled.params.values()

            return FakeResult(
                [terminal for terminal in terminals
                 if terminal.user_id == user_id]
            )

    async def override_get_db():
        yield FakeDatabase()

    monkeypatch.setitem(app.dependency_overrides, get_db, override_get_db)
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: user)

    try:
        response = TestClient(app).get("/api/v1/mt5/terminals/status")

        assert response.status_code == 200

        data = response.json()
        statuses = {item["terminal_name"]: item for item in data}

        assert len(data) == 4
        assert "Other User MT5" not in statuses

        assert statuses["Connected MT5"]["monitoring_status"] == "connected"
        assert statuses["Disconnected MT5"]["monitoring_status"] == "disconnected"
        assert statuses["Never Connected MT5"]["monitoring_status"] == "never_connected"
        assert statuses["Revoked MT5"]["monitoring_status"] == "revoked"

        assert all(item["execution_enabled"] is False for item in data)

    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(get_current_user, None)
