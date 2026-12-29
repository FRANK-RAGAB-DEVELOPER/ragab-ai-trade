from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.api.v1.dependencies import get_db
from app.core.security import create_access_token
from app.main import app
from app.models.user import User


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("disable_job", "/api/v1/automation/jobs/{key}/stop"),
        ("enable_job", "/api/v1/automation/jobs/{key}/enable"),
        ("remove_job", "/api/v1/automation/jobs/{key}"),
    ],
)
def test_user_cannot_control_another_users_job(monkeypatch, method, path):
    user_id = uuid4()
    account_id = uuid4()
    job_key = f"{account_id}:XAUUSD:5min"

    user = User(
        id=user_id,
        email="owner-test@example.com",
        password_hash="test-only",
        is_active=True,
    )

    class FakeDatabase:
        def __init__(self):
            self.calls = 0

        async def execute(self, statement):
            self.calls += 1
            value = user if self.calls == 1 else None
            return SimpleNamespace(
                scalar_one_or_none=lambda: value
            )

    async def override_get_db():
        yield FakeDatabase()

    engine_calls = []
    engine = SimpleNamespace(
        jobs={
            job_key: SimpleNamespace(
                trading_account_id=account_id
            )
        },
        disable_job=lambda key: engine_calls.append(("disable", key)),
        enable_job=lambda key: engine_calls.append(("enable", key)),
        remove_job=lambda key: engine_calls.append(("remove", key)),
    )

    monkeypatch.setitem(
        app.dependency_overrides,
        get_db,
        override_get_db,
    )
    monkeypatch.setattr(
        app.state,
        "automation_engine",
        engine,
        raising=False,
    )

    token = create_access_token(str(user_id))
    client = TestClient(app)

    response = client.request(
        "DELETE" if method == "remove_job" else "POST",
        path.format(key=job_key),
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Job not found"
    assert engine_calls == []
    assert job_key in engine.jobs
