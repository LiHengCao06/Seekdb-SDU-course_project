import secrets
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.main import create_app


@pytest.fixture(scope="session")
def runtime(tmp_path_factory):
    settings = Settings(data_dir=tmp_path_factory.mktemp("seekdb-core") / "database", integration_mode="demo")
    app = create_app(settings)
    with TestClient(app) as client:
        yield app


@pytest.fixture
def account(runtime):
    clients = []

    def create(role="READER", **kwargs):
        username = "test_" + uuid4().hex[:16]
        password = secrets.token_urlsafe(12)
        user = runtime.state.identities.create_user(username, password, "测试读者", role=role, **kwargs)
        client = TestClient(runtime)
        clients.append(client)
        response = client.post("/api/auth/login", json={"username": username, "password": password})
        assert response.status_code == 200, response.text
        return {"client": client, "user": user, "password": password, "csrf": response.json()["csrf_token"],
                "headers": {"X-CSRF-Token": response.json()["csrf_token"]}}
    yield create
    for client in clients:
        client.close()


@pytest.fixture
def anonymous(runtime):
    client = TestClient(runtime)
    yield client
    client.close()
