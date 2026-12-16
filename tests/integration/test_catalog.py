import uuid

import pytest
from fastapi.testclient import TestClient

from backend.app.services.catalog_demo import seed_demo_catalog
from tests.integration.catalog_fixture import Env, build_app, install_loans_table


@pytest.fixture
def env(tmp_path):
    app = build_app(tmp_path)
    with TestClient(app) as client:
        install_loans_table(app)
        yield Env(app, client)


def test_catalog_read_port_and_filters(env):
    admin = env.create_account("ADMIN")
    env.login(admin)
    cs = env.make_category("计算机")
    lit = env.make_category("文学")
    gu = env.make_author("顾青")
    xu = env.make_author("许文")
    b1 = env.make_book(title="数据库入门", category_id=cs["id"], author_ids=[gu["id"], xu["id"]],
                       summary="关系模型与事务", isbn="9787300000008", total_copies=2)
    b2 = env.make_book(title="山间来信", category_id=lit["id"], author_ids=[xu["id"]],
                       summary="短篇书信集", total_copies=1)

    reader = env.create_account("READER")
    env.login(reader)
    assert env.client.get("/api/system").json()["components"]["catalog"] == "connected"

    body = env.client.get("/api/books").json()
    assert body["total"] == 2
    assert [item["id"] for item in body["items"]] == [b1["id"], b2["id"]]
    first = body["items"][0]
    assert first["category"] == {"id": cs["id"], "name": "计算机"}
    assert first["authors"] == [{"id": gu["id"], "name": "顾青"}, {"id": xu["id"], "name": "许文"}]
    assert first["total_copies"] == 2 and first["available_copies"] == 2
    assert first["status"] == "ACTIVE"

    assert env.client.get("/api/books", params={"q": "数据库"}).json()["total"] == 1
    assert env.client.get("/api/books", params={"q": "书信"}).json()["items"][0]["id"] == b2["id"]
    assert env.client.get("/api/books", params={"q": "顾青"}).json()["total"] == 1
    assert env.client.get("/api/books", params={"q": "文学"}).json()["total"] == 1
    assert env.client.get("/api/books", params={"q": "%"}).json()["total"] == 0
    assert env.client.get("/api/books", params={"category_id": lit["id"]}).json()["total"] == 1
    assert env.client.get("/api/books", params={"author_id": gu["id"]}).json()["total"] == 1
    assert env.client.get("/api/books", params={"author_id": xu["id"]}).json()["total"] == 2
    assert env.client.get("/api/books", params={"available_only": "true"}).json()["total"] == 2

    detail = env.client.get(f"/api/books/{b1['id']}")
    assert detail.status_code == 200 and detail.json()["title"] == "数据库入门"
    missing = env.client.get("/api/books/999999")
    assert missing.status_code == 404 and missing.json()["error"]["code"] == "BOOK_NOT_FOUND"
    assert len(env.client.get("/api/categories").json()) == 2
    assert len(env.client.get("/api/authors").json()) == 2


def test_catalog_write_permissions_and_csrf(env):
    admin = env.create_account("ADMIN")
    env.login(admin)
    cat = env.make_category("计算机")
    author = env.make_author("顾青")
    book = env.make_book(title="数据库入门", category_id=cat["id"], author_ids=[author["id"]])
    payload = {"title": "新书", "category_id": cat["id"], "author_ids": [author["id"]],
               "summary": "简介", "total_copies": 1}

    reader = env.create_account("READER")
    env.login(reader)
    assert env.client.post("/api/books", json=payload, headers=env.headers).status_code == 403
    assert env.client.patch(f"/api/books/{book['id']}", json={"title": "x"},
                            headers=env.headers).status_code == 403
    assert env.client.delete(f"/api/books/{book['id']}", headers=env.headers).status_code == 403
    assert env.client.get("/api/admin/books").status_code == 403
    assert env.client.delete(f"/api/categories/{cat['id']}", headers=env.headers).status_code == 403
    assert env.client.post("/api/authors", json={"name": "x"}, headers=env.headers).status_code == 403
    assert env.client.post("/api/admin/sync/rebuild", headers=env.headers).status_code == 403
    assert env.client.get("/api/admin/sync-jobs").status_code == 403
    assert env.client.post("/api/books", json=payload).status_code == 403
    assert env.client.get("/api/authors").status_code == 200

    env.login(admin)
    no_csrf = env.client.post("/api/books", json=payload)
    assert no_csrf.status_code == 403 and no_csrf.json()["error"]["code"] == "CSRF_REJECTED"

    env.logout()
    assert env.client.get("/api/books").status_code == 401
    assert env.client.get("/api/authors").status_code == 401


def test_admin_book_crud_and_sync_jobs(env):
    admin = env.create_account("ADMIN")
    env.login(admin)
    cat = env.make_category("计算机")
    a1 = env.make_author("顾青")
    a2 = env.make_author("许文")
    book = env.make_book(title="数据库入门", category_id=cat["id"], author_ids=[a1["id"], a2["id"]],
                         isbn="978-7-300-00000-8", total_copies=2)
    assert book["isbn"] == "9787300000008"
    assert book["authors"] == [{"id": a1["id"], "name": "顾青"}, {"id": a2["id"], "name": "许文"}]
    assert book["total_copies"] == book["available_copies"] == 2

    jobs = env.jobs_for(book["id"])
    assert len(jobs) == 1
    assert jobs[0]["target_version"] == 1 and jobs[0]["operation"] == "UPSERT"
    assert jobs[0]["state"] == "PENDING" and jobs[0]["retry_count"] == 0

    response = env.client.patch(f"/api/books/{book['id']}", json={"title": "数据库系统入门"},
                                headers=env.headers)
    assert response.status_code == 200 and response.json()["title"] == "数据库系统入门"
    jobs = env.jobs_for(book["id"])
    assert len(jobs) == 2 and jobs[0]["target_version"] == 2 and jobs[0]["operation"] == "UPSERT"

    env.client.patch(f"/api/books/{book['id']}", json={"summary": "关系模型与事务"},
                     headers=env.headers)
    assert env.jobs_for(book["id"])[0]["target_version"] == 3

    unchanged = env.client.patch(f"/api/books/{book['id']}", json={"isbn": "9787536692930"},
                                 headers=env.headers)
    assert unchanged.status_code == 200 and unchanged.json()["isbn"] == "9787536692930"
    assert len(env.jobs_for(book["id"])) == 3

    reordered = env.client.patch(f"/api/books/{book['id']}", json={"author_ids": [a2["id"], a1["id"]]},
                                 headers=env.headers)
    assert reordered.status_code == 200
    assert [a["id"] for a in reordered.json()["authors"]] == [a2["id"], a1["id"]]
    latest = env.jobs_for(book["id"])[0]
    assert latest["target_version"] == 4 and latest["operation"] == "UPSERT"

    hidden = env.client.patch(f"/api/books/{book['id']}", json={"available_copies": 99},
                              headers=env.headers)
    assert hidden.status_code == 422

    deleted = env.client.delete(f"/api/books/{book['id']}", headers=env.headers)
    assert deleted.status_code == 200 and deleted.json()["status"] == "INACTIVE"
    latest = env.jobs_for(book["id"])[0]
    assert latest["target_version"] == 5 and latest["operation"] == "DELETE"

    assert env.client.delete(f"/api/books/{book['id']}", headers=env.headers).status_code == 409
    assert env.client.patch(f"/api/books/{book['id']}", json={"title": "x"},
                            headers=env.headers).status_code == 409
    assert env.client.patch("/api/books/999999", json={"title": "x"},
                            headers=env.headers).status_code == 404
    assert env.client.delete("/api/books/999999", headers=env.headers).status_code == 404

    reader = env.create_account("READER")
    env.login(reader)
    assert env.client.get(f"/api/books/{book['id']}").status_code == 404
    assert env.client.get("/api/books").json()["total"] == 0

    env.login(admin)
    assert env.client.get("/api/admin/books", params={"status": "INACTIVE"}).json()["total"] == 1
    assert env.client.get("/api/admin/books", params={"status": "ACTIVE"}).json()["total"] == 0
    assert env.client.get("/api/admin/books").json()["total"] == 1


def test_book_validation_and_isbn_rules(env):
    admin = env.create_account("ADMIN")
    env.login(admin)
    cat = env.make_category("计算机")
    author = env.make_author("顾青")
    base = {"title": "测试图书", "category_id": cat["id"], "author_ids": [author["id"]],
            "summary": "简介", "total_copies": 1}

    invalid_payloads = [
        {**base, "isbn": "123"},
        {**base, "isbn": "9787300000009"},
        {**base, "total_copies": 0},
        {**base, "total_copies": True},
        {**base, "summary": ""},
        {**base, "title": ""},
        {**base, "author_ids": []},
        {**base, "category_id": 999999},
        {**base, "author_ids": [999999]},
        {**base, "extra": "x"},
    ]
    for payload in invalid_payloads:
        response = env.client.post("/api/books", json=payload, headers=env.headers)
        assert response.status_code == 422, (payload, response.status_code, response.text)
    assert env.client.get("/api/admin/books").json()["total"] == 0

    duplicate_authors = env.client.post(
        "/api/books", json={**base, "author_ids": [author["id"], author["id"]]}, headers=env.headers)
    assert duplicate_authors.status_code == 422
    assert duplicate_authors.json()["error"]["code"] == "INVALID_INPUT"

    isbn10 = env.client.post("/api/books", json={**base, "isbn": "0-306-40615-2"}, headers=env.headers)
    assert isbn10.status_code == 201 and isbn10.json()["isbn"] == "0306406152"
    taken = env.client.post("/api/books", json={**base, "isbn": "0306406152"}, headers=env.headers)
    assert taken.status_code == 409 and taken.json()["error"]["code"] == "ISBN_TAKEN"

    book = isbn10.json()
    bad_patch = env.client.patch(f"/api/books/{book['id']}", json={"title": ""}, headers=env.headers)
    assert bad_patch.status_code == 422
    assert env.client.get(f"/api/books/{book['id']}").json()["title"] == "测试图书"
    empty_patch = env.client.patch(f"/api/books/{book['id']}", json={}, headers=env.headers)
    assert empty_patch.status_code == 422
    null_title = env.client.patch(f"/api/books/{book['id']}", json={"title": None}, headers=env.headers)
    assert null_title.status_code == 422
    clear_isbn = env.client.patch(f"/api/books/{book['id']}", json={"isbn": None}, headers=env.headers)
    assert clear_isbn.status_code == 200 and clear_isbn.json()["isbn"] is None


def test_inventory_adjustments(env):
    admin = env.create_account("ADMIN")
    env.login(admin)
    cat = env.make_category("计算机")
    author = env.make_author("顾青")
    book = env.make_book(title="数据库入门", category_id=cat["id"], author_ids=[author["id"]],
                         total_copies=2)

    plus = env.client.post(f"/api/books/{book['id']}/inventory-adjustments",
                           json={"delta": 3, "reason": "新购入"}, headers=env.headers)
    assert plus.status_code == 200
    assert (plus.json()["total_copies"], plus.json()["available_copies"]) == (5, 5)
    minus = env.client.post(f"/api/books/{book['id']}/inventory-adjustments",
                            json={"delta": -2, "reason": "破损下架"}, headers=env.headers)
    assert (minus.json()["total_copies"], minus.json()["available_copies"]) == (3, 3)

    reader = env.create_account("READER")
    reader_id = env.login(reader)["user"]["id"]
    with env.app.state.database.transaction() as conn, conn.cursor() as cursor:
        cursor.execute(
            "INSERT INTO loans (reader_id, book_id, operator_id, borrowed_at, due_at, request_id, "
            "state, active_marker) VALUES (%s, %s, %s, '2026-01-01 09:00:00', '2026-01-31 09:00:00', %s, "
            "'ACTIVE', 1)",
            (reader_id, book["id"], reader_id, "req-" + uuid.uuid4().hex),
        )
        cursor.execute("UPDATE books SET available_copies = available_copies - 1 WHERE id = %s",
                       (book["id"],))
    env.login(admin)
    view = env.client.get(f"/api/books/{book['id']}").json()
    assert (view["total_copies"], view["available_copies"]) == (3, 2)

    too_much = env.client.post(f"/api/books/{book['id']}/inventory-adjustments",
                               json={"delta": -3, "reason": "清库"}, headers=env.headers)
    assert too_much.status_code == 409 and too_much.json()["error"]["code"] == "INVENTORY_CONFLICT"
    down = env.client.post(f"/api/books/{book['id']}/inventory-adjustments",
                           json={"delta": -2, "reason": "清库"}, headers=env.headers)
    assert down.status_code == 200
    assert (down.json()["total_copies"], down.json()["available_copies"]) == (1, 0)
    up = env.client.post(f"/api/books/{book['id']}/inventory-adjustments",
                         json={"delta": 1, "reason": "补货"}, headers=env.headers)
    assert (up.json()["total_copies"], up.json()["available_copies"]) == (2, 1)

    zero = env.client.post(f"/api/books/{book['id']}/inventory-adjustments",
                           json={"delta": 0, "reason": "x"}, headers=env.headers)
    assert zero.status_code == 422
    no_reason = env.client.post(f"/api/books/{book['id']}/inventory-adjustments",
                                json={"delta": 1}, headers=env.headers)
    assert no_reason.status_code == 422
    missing = env.client.post("/api/books/999999/inventory-adjustments",
                              json={"delta": 1, "reason": "x"}, headers=env.headers)
    assert missing.status_code == 404

    second = env.make_book(title="山间来信", category_id=cat["id"], author_ids=[author["id"]])
    env.client.delete(f"/api/books/{second['id']}", headers=env.headers)
    inactive = env.client.post(f"/api/books/{second['id']}/inventory-adjustments",
                               json={"delta": 1, "reason": "x"}, headers=env.headers)
    assert inactive.status_code == 409 and inactive.json()["error"]["code"] == "BOOK_INACTIVE"


def test_author_category_maintenance(env):
    admin = env.create_account("ADMIN")
    env.login(admin)
    cat = env.make_category("计算机")
    duplicate = env.client.post("/api/categories", json={"name": "计算机"}, headers=env.headers)
    assert duplicate.status_code == 409 and duplicate.json()["error"]["code"] == "CATEGORY_EXISTS"
    renamed = env.client.patch(f"/api/categories/{cat['id']}", json={"name": "信息技术"},
                               headers=env.headers)
    assert renamed.status_code == 200 and renamed.json()["name"] == "信息技术"
    assert env.client.patch("/api/categories/999999", json={"name": "x"},
                            headers=env.headers).status_code == 404

    a1 = env.make_author("顾青")
    a2 = env.make_author("顾青")
    assert a1["id"] != a2["id"]
    assert env.client.patch(f"/api/authors/{a1['id']}", json={"name": "顾青教授"},
                            headers=env.headers).json()["name"] == "顾青教授"
    assert env.client.patch("/api/authors/999999", json={"name": "x"},
                            headers=env.headers).status_code == 404

    book = env.make_book(title="数据库入门", category_id=cat["id"], author_ids=[a1["id"], a2["id"]])
    assert len(env.jobs_for(book["id"])) == 1

    env.client.patch(f"/api/categories/{cat['id']}", json={"name": "计算机科学"}, headers=env.headers)
    jobs = env.jobs_for(book["id"])
    assert len(jobs) == 2 and jobs[0]["target_version"] == 2 and jobs[0]["operation"] == "UPSERT"

    env.client.patch(f"/api/authors/{a1['id']}", json={"name": "顾青先生"}, headers=env.headers)
    jobs = env.jobs_for(book["id"])
    assert len(jobs) == 3 and jobs[0]["target_version"] == 3

    in_use_category = env.client.delete(f"/api/categories/{cat['id']}", headers=env.headers)
    assert in_use_category.status_code == 409
    assert in_use_category.json()["error"]["code"] == "CATEGORY_IN_USE"
    in_use_author = env.client.delete(f"/api/authors/{a1['id']}", headers=env.headers)
    assert in_use_author.status_code == 409 and in_use_author.json()["error"]["code"] == "AUTHOR_IN_USE"

    a3 = env.make_author("许文")
    assert env.client.delete(f"/api/authors/{a3['id']}", headers=env.headers).status_code == 204
    assert env.client.delete(f"/api/authors/{a3['id']}", headers=env.headers).status_code == 404
    empty_cat = env.make_category("艺术")
    assert env.client.delete(f"/api/categories/{empty_cat['id']}", headers=env.headers).status_code == 204
    assert env.client.delete(f"/api/categories/{empty_cat['id']}", headers=env.headers).status_code == 404


def test_demo_seed_is_idempotent(tmp_path):
    app = build_app(tmp_path)
    with TestClient(app) as client:
        env = Env(app, client)
        service = app.state.integrations.catalog
        first = seed_demo_catalog(service)
        assert first == {"categories": 3, "authors": 4, "books": 6}
        second = seed_demo_catalog(service)
        assert second == {"categories": 0, "authors": 0, "books": 0}
        admin = env.create_account("ADMIN")
        env.login(admin)
        assert env.client.get("/api/admin/books", params={"page_size": 100}).json()["total"] == 6
        assert env.client.get("/api/books", params={"page_size": 100}).json()["total"] == 6
        status = env.client.get("/api/admin/sync/status").json()
        assert status["counts"]["PENDING"] == 6 and status["total"] == 6
