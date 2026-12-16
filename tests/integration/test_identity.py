from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from dataclasses import replace
import secrets
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from backend.app.core.errors import ApiError
from backend.app.main import create_app
from backend.app.repositories.identity import digest, utcnow
from backend.app.security.passwords import verify_password


@pytest.mark.parametrize("path", ["/api/auth/me", "/api/books", "/api/books/1", "/api/loans/mine", "/api/readers"])
def test_protected_endpoints_reject_anonymous(anonymous, path):
    response = anonymous.get(path)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "AUTH_REQUIRED"
    assert response.json()["error"]["request_id"] == response.headers["X-Request-ID"]


def test_login_cookie_hash_and_no_password_leak(account, runtime):
    a = account()
    me = a["client"].get("/api/auth/me")
    assert me.json()["user"]["id"] == a["user"]["id"]
    assert me.headers["cache-control"] == "no-store"
    assert "password" not in me.text
    with runtime.state.database.connection() as conn, conn.cursor() as cursor:
        cursor.execute("SELECT password_hash FROM users WHERE id=%s", (a["user"]["id"],))
        password_hash = cursor.fetchone()["password_hash"]
    assert password_hash.startswith("$argon2id$")
    assert verify_password(password_hash, a["password"])
    response = a["client"].post("/api/auth/login", json={"username": a["user"]["username"], "password": a["password"]})
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie


def test_validation_does_not_echo_password_and_http_error_is_uniform(anonymous):
    password = "sensitive-test-marker-" * 10
    response = anonymous.post("/api/auth/login", json={"username": "test", "password": password})
    assert response.status_code == 422 and password not in response.text
    assert response.json()["error"]["code"] == "INVALID_INPUT"
    response = anonymous.get("/api/does-not-exist")
    assert response.status_code == 404 and response.json()["error"]["code"] == "HTTP_ERROR"


def test_wrong_password_and_throttle(account):
    a = account()
    payload = {"username": a["user"]["username"], "password": "wrong-test-password"}
    for _ in range(5):
        r = a["client"].post("/api/auth/login", json=payload)
        assert r.status_code == 401
        assert payload["password"] not in r.text
    assert a["client"].post("/api/auth/login", json=payload).status_code == 429


def test_logout_invalidates_replayed_cookie(account, runtime):
    a = account()
    token = a["client"].cookies.get("library_session")
    response = a["client"].post("/api/auth/logout", headers=a["headers"])
    assert response.status_code == 204
    replay = TestClient(runtime)
    try:
        assert replay.get("/api/auth/me", headers={"Cookie": f"library_session={token}"}).status_code == 401
        assert a["client"].get("/api/auth/me").status_code == 401
    finally:
        replay.close()


def test_csrf_and_origin_guards(account):
    a = account("ADMIN")
    payload = {"eligible": False}
    assert a["client"].patch("/api/readers/99999", json=payload).status_code == 403
    assert a["client"].patch("/api/readers/99999", json=payload, headers={"X-CSRF-Token": "wrong"}).status_code == 403
    r = a["client"].post("/api/auth/logout", headers={**a["headers"], "Origin": "https://unrelated.invalid"})
    assert r.status_code == 403 and r.json()["error"]["code"] == "ORIGIN_REJECTED"
    assert a["client"].get("/api/auth/me").status_code == 200


def test_reader_cannot_manage_accounts(account):
    a = account()
    assert a["client"].get("/api/readers").status_code == 403
    assert a["client"].post("/api/readers", json={}, headers=a["headers"]).status_code == 403


def test_create_list_patch_and_duplicate_reader(account):
    admin = account("ADMIN")
    username = "created_" + uuid4().hex[:12]
    body = {"username": username, "password": secrets.token_urlsafe(12), "display_name": "新读者", "max_loans": 3, "loan_days": 14}
    response = admin["client"].post("/api/readers", json=body, headers=admin["headers"])
    assert response.status_code == 201, response.text
    reader_id = response.json()["id"]
    assert "password" not in response.text
    results = admin["client"].get("/api/readers", params={"q": username}).json()
    assert results["total"] == 1 and results["items"][0]["max_loans"] == 3
    response = admin["client"].post("/api/readers", json={**body, "username": username.upper()}, headers=admin["headers"])
    assert response.status_code == 409 and response.json()["error"]["code"] == "USERNAME_TAKEN"
    response = admin["client"].patch(f"/api/readers/{reader_id}", json={"eligible": False, "max_loans": 7, "display_name": "已修改"}, headers=admin["headers"])
    assert response.status_code == 200 and response.json()["eligible"] is False
    assert response.json()["display_name"] == "已修改" and response.json()["max_loans"] == 7


@pytest.mark.parametrize("invalid", [{"max_loans": 0}, {"loan_days": -1}, {"eligible": None}, {"enabled": "false"}, {"role": "ADMIN"}, {}])
def test_invalid_patch_never_changes_state(account, invalid):
    admin, reader = account("ADMIN"), account()
    url = f"/api/readers/{reader['user']['id']}"
    assert admin["client"].patch(url, json=invalid, headers=admin["headers"]).status_code == 422
    me = reader["client"].get("/api/auth/me")
    assert me.status_code == 200 and me.json()["user"]["enabled"] is True


def test_disable_revokes_session_and_login(account):
    admin, reader = account("ADMIN"), account()
    result = admin["client"].patch(f"/api/readers/{reader['user']['id']}", json={"enabled": False}, headers=admin["headers"])
    assert result.status_code == 200
    assert reader["client"].get("/api/auth/me").status_code == 401
    assert reader["client"].post("/api/auth/login", json={"username": reader["user"]["username"], "password": reader["password"]}).status_code == 401


def test_expired_session_is_rejected(account, runtime):
    a = account()
    token = a["client"].cookies.get("library_session")
    with runtime.state.database.transaction() as conn, conn.cursor() as cursor:
        cursor.execute("UPDATE auth_sessions SET expires_at=%s WHERE token_hash=%s", (utcnow()-timedelta(seconds=1), digest(token)))
    assert a["client"].get("/api/auth/me").status_code == 401


def test_concurrent_duplicate_creation_is_atomic(runtime):
    username = "race_" + uuid4().hex[:12]
    def create(_):
        try:
            runtime.state.identities.create_user(username, secrets.token_urlsafe(12), "并发测试")
            return 201
        except ApiError as exc:
            return exc.status
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(create, range(2))) == [201, 409]
    with runtime.state.database.connection() as conn, conn.cursor() as cursor:
        cursor.execute("SELECT COUNT(*) AS count FROM users u JOIN readers r ON r.user_id=u.id WHERE u.username=%s", (username,))
        assert cursor.fetchone()["count"] == 1


def test_session_and_identity_persist_after_real_runtime_restart(runtime, tmp_path):
    settings = replace(runtime.state.settings, data_dir=tmp_path / "persistent")
    password = secrets.token_urlsafe(12)
    first = create_app(settings)
    with TestClient(first) as client:
        first.state.identities.create_user("persistent_reader", password, "持久化读者")
        r = client.post("/api/auth/login", json={"username": "persistent_reader", "password": password})
        assert r.status_code == 200
        token = client.cookies.get("library_session")
    with TestClient(create_app(settings)) as client:
        r = client.get("/api/auth/me", headers={"Cookie": f"library_session={token}"})
        assert r.status_code == 200 and r.json()["user"]["username"] == "persistent_reader"
