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
