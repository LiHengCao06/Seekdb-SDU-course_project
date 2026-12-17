"""Search-sync worker tests: version gate, retry/FAILED, manual retry, rebuild."""
import pytest
from fastapi.testclient import TestClient

from backend.app.workers.sync_worker import SyncWorker
from tests.integration.catalog_fixture import Env, build_app, install_loans_table


class FakeIndexer:
    def __init__(self):
        self.calls = []
        self.fail_next = 0

    def __call__(self, book_id, content_version, operation):
        if self.fail_next > 0:
            self.fail_next -= 1
            raise RuntimeError("index temporarily unavailable")
        self.calls.append((book_id, content_version, operation))


@pytest.fixture
def env(tmp_path):
    app = build_app(tmp_path)
    with TestClient(app) as client:
        install_loans_table(app)
        yield Env(app, client)


def test_worker_applies_upsert_and_delete(env):
    admin = env.create_account("ADMIN")
    env.login(admin)
    cat = env.make_category("计算机")
    author = env.make_author("顾青")
    book = env.make_book(title="数据库入门", category_id=cat["id"], author_ids=[author["id"]])

    fake = FakeIndexer()
    worker = SyncWorker(env.app.state.database, fake, max_retries=2)
    stats = worker.process_once()
    assert stats == {"processed": 1, "done": 1, "stale_skipped": 0, "failed_retry": 0, "failed_final": 0}
    assert fake.calls == [(book["id"], 1, "UPSERT")]
    jobs = env.jobs_for(book["id"])
    assert jobs[0]["state"] == "DONE" and jobs[0]["retry_count"] == 0 and jobs[0]["last_error"] is None

    env.client.delete(f"/api/books/{book['id']}", headers=env.headers)
    stats = worker.process_once()
    assert stats == {"processed": 1, "done": 1, "stale_skipped": 0, "failed_retry": 0, "failed_final": 0}
    assert fake.calls == [(book["id"], 1, "UPSERT"), (book["id"], 2, "DELETE")]
    assert all(job["state"] == "DONE" for job in env.jobs_for(book["id"]))


def test_worker_skips_stale_versions(env):
    admin = env.create_account("ADMIN")
    env.login(admin)
    cat = env.make_category("计算机")
    author = env.make_author("顾青")
    book = env.make_book(title="数据库入门", category_id=cat["id"], author_ids=[author["id"]])
    env.client.patch(f"/api/books/{book['id']}", json={"title": "数据库系统入门"}, headers=env.headers)

    jobs = env.jobs_for(book["id"])
    assert len(jobs) == 2
    fake = FakeIndexer()
    worker = SyncWorker(env.app.state.database, fake, max_retries=2)
    stats = worker.process_once()
    assert stats == {"processed": 2, "done": 1, "stale_skipped": 1, "failed_retry": 0, "failed_final": 0}
    assert fake.calls == [(book["id"], 2, "UPSERT")]
    assert all(job["state"] == "DONE" for job in env.jobs_for(book["id"]))


def test_worker_retries_then_fails_and_manual_retry(env):
    admin = env.create_account("ADMIN")
    env.login(admin)
    cat = env.make_category("计算机")
    author = env.make_author("顾青")
    book = env.make_book(title="数据库入门", category_id=cat["id"], author_ids=[author["id"]])

    fake = FakeIndexer()
    fake.fail_next = 2
    worker = SyncWorker(env.app.state.database, fake, max_retries=2)

    first = worker.process_once()
    assert first["failed_retry"] == 1
    job = env.jobs_for(book["id"])[0]
    assert job["state"] == "PENDING" and job["retry_count"] == 1
    assert "RuntimeError" in job["last_error"]

    second = worker.process_once()
    assert second["failed_final"] == 1
    job = env.jobs_for(book["id"])[0]
    assert job["state"] == "FAILED" and job["retry_count"] == 2
    assert "RuntimeError" in job["last_error"]

    assert worker.process_once()["processed"] == 0

    retried = env.client.post(f"/api/admin/sync-jobs/{job['id']}/retry", headers=env.headers)
    assert retried.status_code == 200
    assert retried.json() == {"id": job["id"], "state": "PENDING", "retry_count": 0, "last_error": None}
    again = env.client.post(f"/api/admin/sync-jobs/{job['id']}/retry", headers=env.headers)
    assert again.status_code == 409 and again.json()["error"]["code"] == "SYNC_JOB_NOT_FAILED"
    missing = env.client.post("/api/admin/sync-jobs/999999/retry", headers=env.headers)
    assert missing.status_code == 404 and missing.json()["error"]["code"] == "SYNC_JOB_NOT_FOUND"

    third = worker.process_once()
    assert third["done"] == 1
    assert fake.calls == [(book["id"], 1, "UPSERT")]
    assert env.jobs_for(book["id"])[0]["state"] == "DONE"


def test_worker_without_indexer_records_failure(env):
    admin = env.create_account("ADMIN")
    env.login(admin)
    cat = env.make_category("计算机")
    author = env.make_author("顾青")
    book = env.make_book(title="数据库入门", category_id=cat["id"], author_ids=[author["id"]])

    worker = SyncWorker(env.app.state.database, None, max_retries=1)
    stats = worker.process_once()
    assert stats["failed_final"] == 1
    job = env.jobs_for(book["id"])[0]
    assert job["state"] == "FAILED"
    assert "No vector indexer configured" in job["last_error"]


def test_inactive_book_hidden_even_if_delete_index_fails(env):
    admin = env.create_account("ADMIN")
    env.login(admin)
    cat = env.make_category("计算机")
    author = env.make_author("顾青")
    book = env.make_book(title="数据库入门", category_id=cat["id"], author_ids=[author["id"]])
    env.client.delete(f"/api/books/{book['id']}", headers=env.headers)

    fake = FakeIndexer()
    fake.fail_next = 5
    worker = SyncWorker(env.app.state.database, fake, max_retries=1)
    stats = worker.process_once()
    assert stats["stale_skipped"] == 1 and stats["failed_final"] == 1
    failed = env.jobs_for(book["id"], state="FAILED")
    assert len(failed) == 1 and failed[0]["operation"] == "DELETE"

    reader = env.create_account("READER")
    env.login(reader)
    assert env.client.get(f"/api/books/{book['id']}").status_code == 404
    assert env.client.get("/api/books").json()["total"] == 0


def test_rebuild_and_sync_admin_api(env):
    admin = env.create_account("ADMIN")
    env.login(admin)
    cat = env.make_category("计算机")
    author = env.make_author("顾青")
    b1 = env.make_book(title="数据库入门", category_id=cat["id"], author_ids=[author["id"]])
    b2 = env.make_book(title="山间来信", category_id=cat["id"], author_ids=[author["id"]])
    env.client.delete(f"/api/books/{b2['id']}", headers=env.headers)

    fake = FakeIndexer()
    worker = SyncWorker(env.app.state.database, fake, max_retries=2)
    stats = worker.process_once()
    assert stats == {"processed": 3, "done": 2, "stale_skipped": 1, "failed_retry": 0, "failed_final": 0}
    assert fake.calls == [(b1["id"], 1, "UPSERT"), (b2["id"], 2, "DELETE")]

    status = env.client.get("/api/admin/sync/status")
    assert status.status_code == 200
    assert status.json() == {"counts": {"PENDING": 0, "RUNNING": 0, "DONE": 3, "FAILED": 0}, "total": 3}

    rebuilt = env.client.post("/api/admin/sync/rebuild", headers=env.headers)
    assert rebuilt.status_code == 200
    assert rebuilt.json() == {"enqueued": 2, "active": 1, "inactive": 1}
    status = env.client.get("/api/admin/sync/status").json()
    assert status["counts"]["PENDING"] == 2 and status["counts"]["DONE"] == 1

    stats = worker.process_once()
    assert stats["done"] == 2
    assert fake.calls[2:] == [(b1["id"], 1, "UPSERT"), (b2["id"], 2, "DELETE")]

    pending = env.client.get("/api/admin/sync-jobs", params={"state": "DONE", "book_id": b1["id"]})
    assert pending.status_code == 200 and pending.json()["total"] == 1
    assert pending.json()["items"][0]["book_title"] == "数据库入门"
    assert pending.json()["items"][0]["created_at"].endswith(("Z", "+00:00"))
    assert env.client.get("/api/admin/sync-jobs", params={"state": "BOGUS"}).status_code == 422
    assert env.client.get("/api/admin/sync-jobs", params={"page_size": 1000}).status_code == 422

    reader = env.create_account("READER")
    env.login(reader)
    assert env.client.get("/api/admin/sync-jobs").status_code == 403
    assert env.client.get("/api/admin/sync/status").status_code == 403
