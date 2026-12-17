from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest

from backend.app.core.errors import ApiError
from backend.app.services.loan_adapter import build
from backend.app.services.catalog_adapter import build as catalog


@pytest.fixture
def runtime(tmp_path):
    from backend.app.core.config import Settings
    from backend.app.main import create_app
    from fastapi.testclient import TestClient

    app = create_app(Settings(data_dir=tmp_path / "library", integration_mode="plugins",
                              catalog_factory="backend.app.services.catalog_adapter:build",
                              loans_factory="backend.app.services.loan_adapter:build"))
    with TestClient(app):
        yield app


def test_real_transactions(runtime, account, monkeypatch):
    db = runtime.state.database
    loans = build(db, runtime.state.settings)
    books = catalog(db, runtime.state.settings)
    cat = books.create_category(uuid4().hex)
    author = books.create_author(uuid4().hex)

    def new_book():
        return books.create_book(dict(title=uuid4().hex, summary="并发借阅", isbn=None,
                                      category_id=cat["id"], author_ids=[author["id"]], total_copies=1))["id"]

    people = [account(max_loans=1) for _ in range(2)]
    admin = account("ADMIN")
    first, second = new_book(), new_book()

    def compete(pairs):
        barrier = Barrier(2)
        def run(pair):
            person, book_id = pair
            key = uuid4().hex
            barrier.wait(timeout=10)
            try:
                return loans.borrow(person, person, book_id, key), key
            except ApiError as error:
                return error.code
        with ThreadPoolExecutor(2) as pool:
            return list(pool.map(run, pairs))

    users = [p["user"] for p in people]
    result = compete([(u, first) for u in users])
    assert result.count("OUT_OF_STOCK") == 1
    winner = next(i for i, item in enumerate(result) if isinstance(item, tuple))
    loan, key = result[winner]
    user = users[winner]
    public = admin["client"].get("/api/discover").json()
    assert public["popular"] == [{"id": first, "title": loan.book.title, "n": 1}]
    assert public["counts"][str(cat["id"])] == 2
    assert books.get_book(first)["available_copies"] == 0
    assert loans.borrow(user, user, first, key).id == loan.id
    assert loans.list_mine(user["id"], page=1, page_size=5).total == 1
    with pytest.raises(ApiError) as denied:
        loans.return_book(users[1-winner], loan.id)
    assert denied.value.status == 404
    assert loans.renew(user, loan.id).renew_count == 1
    assert loans.return_book(user, loan.id).book.available_copies == 1
    with pytest.raises(ApiError):
        loans.return_book(user, loan.id)
    with monkeypatch.context() as patch:
        def fail(*args):
            raise RuntimeError("injected after insert")
        patch.setattr(loans, "view", fail)
        with pytest.raises(RuntimeError):
            loans.borrow(user, user, first, uuid4().hex)
    assert books.get_book(first)["available_copies"] == 1
    assert loans.list_mine(user["id"], page=1, page_size=5).total == 1
    result = compete([(user, first), (user, second)])
    assert result.count("LOAN_LIMIT") == 1
    active, _ = next(item for item in result if isinstance(item, tuple))
    monkeypatch.setattr(runtime.state.integrations, "loans", loans)
    url = f"/api/admin/loans/{active.id}/resolve"
    data = {"state": "LOST", "resolution_note": "核实遗失"}
    assert people[winner]["client"].post(url, headers=people[winner]["headers"], json=data).status_code == 403
    response = admin["client"].post(url, headers=admin["headers"], json=data)
    assert response.status_code == 200, response.text
    assert response.json()["book"]["total_copies"] == 0


    damaged = new_book()
    record = loans.borrow(user, user, damaged, uuid4().hex)
    with pytest.raises(ApiError) as duplicate:
        loans.borrow(user, user, damaged, uuid4().hex)
    assert duplicate.value.code == "DUPLICATE_LOAN"
    with db.transaction() as conn, conn.cursor() as c:
        c.execute("UPDATE loans SET borrowed_at=UTC_TIMESTAMP()-INTERVAL 32 DAY, "
                  "due_at=UTC_TIMESTAMP()-INTERVAL 2 DAY WHERE id=%s", (record.id,))
    with pytest.raises(ApiError) as overdue:
        loans.renew(user, record.id)
    assert overdue.value.code == "OVERDUE_RESTRICTED"
    response = admin["client"].post(f"/api/admin/loans/{record.id}/resolve",
                                    headers=admin["headers"],
                                    json={"state": "DAMAGED", "resolution_note": "破损报废"})
    assert response.status_code == 200, response.text
    assert books.get_book(damaged)["total_copies"] == 0


def test_vector_lifecycle(runtime):
    from backend.app.library import configure
    from backend.app.search.adapter import Search
    from backend.app.schemas import SearchInput
    from pathlib import Path

    if not (Path.home() / "seekdb-labs/models/bge-small-zh-v1.5/model.safetensors").is_file():
        pytest.skip("Requires local lab3 BGE model")
    configure()
    db = runtime.state.database
    books = runtime.state.integrations.catalog
    category = books.create_category("文学")
    author = books.create_author("演示作者")
    book = books.create_book(dict(title="星际", category_id=category["id"], isbn=None,
                                  summary="人类文明的未来", author_ids=[author["id"]], total_copies=1))
    search = Search(db, background=False)
    query = SearchInput(query="星际文明", available_only=True)
    assert search.worker.process_once()["done"] == 1
    assert search.query({}, query)["items"][0]["book"]["id"] == book["id"]
    books.update_book(book["id"], {"summary": "银河探索"})
    assert not search.query({}, query)["items"]
    assert search.worker.process_once()["done"] == 1
    assert search.query({}, query)["items"][0]["book"]["summary"] == "银河探索"
    books.deactivate_book(book["id"])
    assert not search.query({}, query)["items"]
    assert search.worker.process_once()["done"] == 1
    with db.connection() as conn, conn.cursor() as cursor:
        cursor.execute("SELECT COUNT(*) AS n FROM book_vectors")
        assert cursor.fetchone()["n"] == 0

@pytest.fixture
def shelf(runtime):
    """Two fictional titles and one copy each in a fresh embedded database."""
    catalog_service = runtime.state.integrations.catalog
    author = catalog_service.create_author("林小舟")
    result = []
    for category, title, isbn in [
        ("科幻", "月球图书馆", "9780000000019"),
        ("旅行", "山间旅行日志", "9780000000026"),
    ]:
        section = catalog_service.create_category(category)
        result.append(catalog_service.create_book(dict(
            title=title, summary="仿真馆藏", isbn=isbn, category_id=section["id"],
            author_ids=[author["id"]], total_copies=1)))
    return result


def test_scenario_reader_handoff(shelf, account):
    """甲按 ISBN 找书并续借，乙等待归还，随后借到同一册。"""
    a, b = account(), account()
    first, second = shelf
    client = a["client"]
    home = client.get("/api/discover").json()
    assert home["popular"] == []
    assert [row["id"] for row in home["newest"]] == [second["id"], first["id"]]
    query = {"q": first["isbn"], "available_only": True}
    matches = client.get("/api/books", params=query).json()
    assert matches["total"] == 1
    book_id = matches["items"][0]["id"]
    assert book_id == first["id"]

    def borrow(person):
        return person["client"].post("/api/loans", headers=person["headers"],
                                     json={"book_id": book_id, "request_id": uuid4().hex})

    loan = borrow(a)
    assert loan.status_code == 201, loan.text
    url = f"/api/loans/{loan.json()['id']}"
    assert client.post(url + "/renew", headers=a["headers"]).json()["renew_count"] == 1
    assert b["client"].get("/api/books", params=query).json()["total"] == 0
    denied = borrow(b)
    assert denied.status_code == 409 and "OUT_OF_STOCK" in denied.text
    assert b["client"].get("/api/loans/mine").json()["total"] == 0
    assert client.post(url + "/return", headers=a["headers"]).json()["book"]["available_copies"] == 1
    assert borrow(b).status_code == 201
    assert client.get("/api/loans/mine").json()["items"][0]["state"] == "RETURNED"
    assert b["client"].get("/api/loans/mine").json()["items"][0]["state"] == "ACTIVE"
    assert client.get("/api/discover").json()["popular"] == [
        {"id": book_id, "title": first["title"], "n": 2}]


def test_scenario_shelf_rotation(runtime, shelf, account):
    """管理员下架书目后，读者的分类计数、书架与查询同步变化。"""
    client = account()["client"]
    first, second = shelf
    category = client.get(f"/api/books/{first['id']}").json()["category"]["id"]
    params = {"category_id": category, "q": "林小舟"}
    assert client.get("/api/books", params=params).json()["total"] == 1
    runtime.state.integrations.catalog.deactivate_book(first["id"])
    home = client.get("/api/discover").json()
    assert str(category) not in home["counts"]
    assert [row["id"] for row in home["newest"]] == [second["id"]]
    assert client.get("/api/books", params=params).json()["total"] == 0

def test_scenario_semantic_stock(runtime, shelf, account, monkeypatch):
    """借还只改变库存，同一份向量应即时反映可借性。"""
    from pathlib import Path
    from backend.app.library import configure
    from backend.app.search.adapter import Search

    if not (Path.home() / "seekdb-labs/models/bge-small-zh-v1.5/model.safetensors").is_file():
        pytest.skip("Requires local lab3 BGE model")
    configure()
    search = Search(runtime.state.database, background=False)
    monkeypatch.setattr(runtime.state.integrations, "search", search)
    for _ in shelf:
        search.worker.process_once()
    person = account()
    client, headers = person["client"], person["headers"]
    target = shelf[0]["id"]
    category = client.get(f"/api/books/{target}").json()["category"]["id"]

    def find(available):
        response = client.post("/api/search/semantic", headers=headers, json={
            "query": "太空中的藏书馆", "category_id": category, "available_only": available})
        assert response.status_code == 200, response.text
        return [(row["book"]["id"], row["book"]["available_copies"])
                for row in response.json()["items"]]

    assert find(True) == [(target, 1)]
    loan = client.post("/api/loans", headers=headers,
                       json={"book_id": target, "request_id": uuid4().hex})
    assert loan.status_code == 201
    assert find(True) == []
    assert find(False) == [(target, 0)]
    assert client.post(f"/api/loans/{loan.json()['id']}/return", headers=headers).status_code == 200
    assert find(True) == [(target, 1)]
