"""Lightweight search-sync worker (member B).

Consumes search_sync_jobs rows:
  claim PENDING -> RUNNING, verify target_version == books.content_version,
  call the lead-provided backend.app.search.indexer.apply_change(book_id,
  content_version, operation), then mark DONE. On exception the job goes back
  to PENDING (retry_count + 1) until max_retries, then FAILED.

A job whose target_version no longer equals the book's content_version is
marked DONE without calling the indexer, so a stale UPSERT can never overwrite
a newer version and a stale job can never resurrect an inactive book.
"""
from __future__ import annotations

import argparse
import json
import logging
import time

logger = logging.getLogger("library.sync")


class SyncWorker:
    def __init__(self, database, apply_change=None, *, max_retries=3, batch_size=50):
        self.database = database
        self._apply_change = apply_change
        self.max_retries = max(1, int(max_retries))
        self.batch_size = max(1, int(batch_size))

    def indexer(self):
        if self._apply_change is not None:
            return self._apply_change
        raise RuntimeError("No vector indexer configured")

    def pending_job_ids(self, limit=None):
        with self.database.connection() as conn, conn.cursor() as cursor:
            cursor.execute(
                "SELECT id FROM search_sync_jobs WHERE state = 'PENDING' ORDER BY id LIMIT %s",
                (limit or self.batch_size,),
            )
            return [row["id"] for row in cursor.fetchall()]

    def _claim(self, job_id):
        with self.database.transaction() as conn, conn.cursor() as cursor:
            cursor.execute(
                "SELECT id, book_id, target_version, operation, state, retry_count "
                "FROM search_sync_jobs WHERE id = %s FOR UPDATE",
                (job_id,),
            )
            row = cursor.fetchone()
            if not row or row["state"] != "PENDING":
                return None
            cursor.execute(
                "UPDATE search_sync_jobs SET state = 'RUNNING' WHERE id = %s AND state = 'PENDING'",
                (job_id,),
            )
            if cursor.rowcount != 1:
                return None
        return row

    def _book_version(self, book_id):
        with self.database.connection() as conn, conn.cursor() as cursor:
            cursor.execute("SELECT id, status, content_version FROM books WHERE id = %s", (book_id,))
            return cursor.fetchone()

    def _mark(self, job_id, state, *, retry_count=None, last_error=None):
        with self.database.transaction() as conn, conn.cursor() as cursor:
            if retry_count is None:
                cursor.execute(
                    "UPDATE search_sync_jobs SET state = %s, last_error = NULL "
                    "WHERE id = %s AND state = 'RUNNING'",
                    (state, job_id),
                )
            else:
                cursor.execute(
                    "UPDATE search_sync_jobs SET state = %s, retry_count = %s, last_error = %s "
                    "WHERE id = %s AND state = 'RUNNING'",
                    (state, retry_count, last_error, job_id),
                )

    def _process_claim(self, job):
        book = self._book_version(job["book_id"])
        if book is None:
            self._mark(job["id"], "FAILED", retry_count=job["retry_count"], last_error="图书不存在")
            return "failed_final"
        if job["target_version"] != book["content_version"]:
            self._mark(job["id"], "DONE")
            return "stale_skipped"
        try:
            self.indexer()(job["book_id"], job["target_version"], job["operation"])
        except Exception as exc:  # noqa: BLE001 - error is persisted for retry/FAILED
            retries = job["retry_count"] + 1
            message = f"{type(exc).__name__}: {exc}"[:500]
            logger.warning("sync job %s failed (attempt %s): %s", job["id"], retries, message)
            if retries < self.max_retries:
                self._mark(job["id"], "PENDING", retry_count=retries, last_error=message)
                return "failed_retry"
            self._mark(job["id"], "FAILED", retry_count=retries, last_error=message)
            return "failed_final"
        self._mark(job["id"], "DONE")
        return "done"

    def process_once(self, *, limit=None):
        stats = {"processed": 0, "done": 0, "stale_skipped": 0, "failed_retry": 0, "failed_final": 0}
        for job_id in self.pending_job_ids(limit):
            job = self._claim(job_id)
            if job is None:
                continue
            stats["processed"] += 1
            outcome = self._process_claim(job)
            stats[outcome] = stats.get(outcome, 0) + 1
        return stats


def main(argv=None):
    parser = argparse.ArgumentParser(description="SeekDB 搜索同步 worker（消费 search_sync_jobs）")
    parser.add_argument("--once", action="store_true", help="处理一批 PENDING 任务后退出（默认行为）")
    parser.add_argument("--watch", action="store_true", help="循环处理，直到没有待处理任务")
    parser.add_argument("--rebuild", action="store_true", help="先把全部书目登记为待重建任务")
    parser.add_argument("--limit", type=int, default=50, help="单批最多处理的任务数")
    parser.add_argument("--max-retries", type=int, default=3, help="失败重试上限")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    from ..core.config import Settings
    from ..core.database import Database
    from ..repositories.catalog import CatalogRepository

    settings = Settings.from_env()
    database = Database(settings)
    database.start()
    try:
        repository = CatalogRepository(database)
        repository.initialize()
        result = {}
        if args.rebuild:
            result["rebuild"] = repository.rebuild_sync_jobs()
        from ..library import configure
        from ..search.adapter import Search
        configure()
        search = Search(database, background=False)
        worker = SyncWorker(database, search.apply_change, max_retries=args.max_retries, batch_size=args.limit)
        if args.watch:
            total = {}
            while True:
                stats = worker.process_once(limit=args.limit)
                if stats["processed"] == 0:
                    break
                for key, value in stats.items():
                    total[key] = total.get(key, 0) + value
                if stats["failed_retry"]:
                    time.sleep(1)
            result["worker"] = total
        else:
            result["worker"] = worker.process_once(limit=args.limit)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    finally:
        database.close()


if __name__ == "__main__":
    raise SystemExit(main())
