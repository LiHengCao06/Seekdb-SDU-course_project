from datetime import datetime, timezone

from fastapi.testclient import TestClient
import pymysql
import pytest

from backend.app.api import loans, stats
from backend.app.services.loan_queries import build
from backend.app.services.stats import summary
from sql.init_library import initialize, statements

AS_OF = datetime(2026, 1, 1, tzinfo=timezone.utc)


@pytest.fixture(scope="module")
def app_for_queries(runtime):
    # The lead owns router registration and will compose the read and write
    # implementations. Register the routers against the real shared test app.
    runtime.include_router(loans.router)
    runtime.include_router(stats.router)
    database = runtime.state.database
    initialize(database, seed=True)
    original = runtime.state.integrations.loans
    runtime.state.integrations.loans = build(database, runtime.state.settings)
    yield runtime
    runtime.state.integrations.loans = original


def test_schema_constraints_and_seed(app_for_queries):
    db = app_for_queries.state.database
    initialize(db)
    with pytest.raises(pymysql.IntegrityError):
        initialize(db, seed=True)
    # SeekDB reports CHECK as 3819 (PyMySQL OperationalError). Test exact
    # server codes so syntax or connection failures cannot pass the test.
    bad_statements = [
        ("UPDATE books SET available_copies=3 WHERE id=301", 3819),
        ("UPDATE books SET available_copies=-1 WHERE id=301", 3819),
        ("UPDATE books SET category_id=999 WHERE id=301", 1452),
        ("UPDATE books SET isbn='9787300000008' WHERE id=302", 1062),
        ("UPDATE loans SET active_marker=NULL WHERE id=401", 3819),
        ("UPDATE loans SET state='ACTIVE', active_marker=1, closed_at=NULL WHERE id=403", 1062),
        ("UPDATE loans SET request_id='fixture-401' WHERE id=403", 1062),
        ("DELETE FROM books WHERE id=301", 1451),
        ("DELETE FROM readers WHERE user_id=1001", 1451),
        ("INSERT INTO book_authors VALUES (301,201,3)", 1062),
        ("INSERT INTO search_sync_jobs(book_id,target_version,operation) VALUES (301,0,'UPSERT')", 3819),
    ]
    for sql, code in bad_statements:
        with pytest.raises(pymysql.Error) as error, db.transaction() as connection:
            with connection.cursor() as cursor:
                cursor.execute(sql)
        assert error.value.args[0] == code, (sql, error.value)
    with db.connection() as connection, connection.cursor() as cursor:
        cursor.execute("SELECT VERSION() AS version")
        print("database version:", cursor.fetchone()["version"])
        cursor.execute("SHOW INDEX FROM loans")
        indexes = {row["Key_name"] for row in cursor.fetchall()}
        assert {"idx_loans_state_due", "idx_loans_reader_state_due",
                "idx_loans_book_borrowed", "idx_loans_borrowed"} <= indexes
        cursor.execute("""
            INSERT INTO loans (reader_id, book_id, operator_id, borrowed_at, due_at,
                               closed_at, state, request_id, active_marker)
            SELECT reader_id, book_id, operator_id, borrowed_at, due_at,
                   closed_at, state, 'repeat-history', NULL FROM loans WHERE id=403
        """)
        assert cursor.rowcount == 1
        connection.rollback()
        cursor.execute("SELECT id,available_copies FROM books ORDER BY id")
        assert [(r["id"], r["available_copies"]) for r in cursor.fetchall()] == [(301, 1), (302, 0), (303, 1)]
        queries = statements("003_queries.sql")
        assert len(queries) == 13
        for index, sql in enumerate(queries[:6]):
            cursor.execute(sql)
            rows = cursor.fetchall()
            if index == 0:
                assert [r["id"] for r in rows] == [301, 301, 302, 303]
            elif index == 1:
                assert [r["id"] for r in rows] == [401, 402, 403]
            elif index in (2, 3):
                assert [r["loan_count"] for r in rows] == ([2, 1] if index == 2 else [2, 1, 0])
            elif index == 4:
                assert [(r["user_id"], r["overdue_count"]) for r in rows] == [(1001, 1)]
            else:
                assert rows
                print("overdue query plan:", rows)
        for statement in queries[6:]:
            cursor.execute(statement)
            if statement.startswith(("INSERT", "UPDATE", "DELETE")):
                assert cursor.rowcount == 1
            if statement.startswith("SELECT"):
                assert cursor.fetchone()["name"] == "演示作者（已修改）"
        cursor.execute("SELECT COUNT(*) AS total FROM authors")
        assert cursor.fetchone()["total"] == 2


def test_query_pagination_and_overdue_boundary(app_for_queries):
    db = app_for_queries.state.database
    queries = build(db, app_for_queries.state.settings)
    first = queries.list_mine(1001, page=1, page_size=1)
    second = queries.list_mine(1001, page=2, page_size=1)
    assert first.total == second.total == 2
    assert first.items[0].id == 401
    assert second.items[0].id == 403
    assert len(first.items[0].book.authors) == 2
    assert first.items[0].borrowed_at.tzinfo == timezone.utc
    assert queries.list_mine(1002, page=9, page_size=1).items == []
    result = summary(db, limit=1, as_of=AS_OF)
    assert [(r["id"], r["loan_count"]) for r in result["popular"]] == [(301, 2)]
    assert [r["loan_count"] for r in result["categories"]] == [2, 1, 0]
    assert [(r["user_id"], r["overdue_count"]) for r in result["overdue"]] == [(1001, 1)]


def test_http_permissions_and_admin_filters(app_for_queries, account):
    app = app_for_queries
    anonymous = TestClient(app)
    assert anonymous.get("/api/admin/loans").status_code == 401
    anonymous.close()
    admin = account("ADMIN")["client"]
    reader_account = account()
    reader = reader_account["client"]
    for path in ("/api/admin/loans", "/api/admin/stats/loans"):
        assert reader.get(path).status_code == 403
        assert admin.get(path).status_code == 200
    assert reader.get("/api/loans/mine?reader_id=1001").status_code == 403
    assert reader.get("/api/loans/mine").json()["items"] == []
    response = admin.get("/api/admin/loans", params={"reader_id": 1001, "state": "RETURNED"})
    assert response.status_code == 200
    assert [item["id"] for item in response.json()["items"]] == [403]
    assert admin.get("/api/admin/loans?state=invalid").status_code == 422
    assert admin.get("/api/admin/loans?page_size=101").status_code == 422
    overdue = admin.get("/api/admin/loans?overdue_only=true&state=RETURNED")
    assert overdue.json()["total"] == 0
    assert admin.get("/api/admin/loans?page_size=1&page=2").json()["items"][0]["id"] == 401

    # Insert one history row for the authenticated account, while all other
    # loans belong to different readers. Check the public response shape too.
    user_id = reader_account["user"]["id"]
    with app.state.database.transaction() as connection, connection.cursor() as cursor:
        cursor.execute("""
            INSERT INTO loans (reader_id, book_id, operator_id, borrowed_at, due_at,
                               closed_at, state, request_id, active_marker)
            VALUES (%s, 303, %s, '2025-06-01', '2025-06-15', '2025-06-08',
                    'RETURNED', 'own-history', NULL)
        """, (user_id, user_id))
    try:
        mine = reader.get("/api/loans/mine").json()
        assert mine["total"] == 1
        item = mine["items"][0]
        assert item["reader_id"] == user_id
        assert item["book"]["authors"] == []
        assert "operator_id" not in item and "resolution_note" not in item
    finally:
        with app.state.database.transaction() as connection, connection.cursor() as cursor:
            cursor.execute("DELETE FROM loans WHERE operator_id=%s AND request_id='own-history'", (user_id,))
