"""Local Chinese encoding, exact L2 ranking inside the shared SeekDB instance."""
import json
from pathlib import Path
from threading import Lock, Event, Thread
import logging

from ..repositories.catalog import CatalogRepository
from ..workers.sync_worker import SyncWorker


class Search:
    def __init__(self, database, *, background=True):
        from sentence_transformers import SentenceTransformer
        self.model = SentenceTransformer(str(Path.home() / "seekdb-labs/models/bge-small-zh-v1.5"),
                                         device="cpu", local_files_only=True)
        self.db = database
        self.repo = CatalogRepository(database)
        self.lock = Lock()
        with database.transaction() as conn, conn.cursor() as c:
            c.execute("CREATE TABLE IF NOT EXISTS book_vectors (book_id BIGINT PRIMARY KEY,"
                      "content_version BIGINT NOT NULL, embedding VECTOR(512) NOT NULL)")
            c.execute("UPDATE search_sync_jobs SET state='PENDING' WHERE state='RUNNING'")
            c.execute("SELECT b.id,b.content_version FROM books b LEFT JOIN book_vectors v "
                      "ON b.id=v.book_id AND b.content_version=v.content_version "
                      "WHERE b.status='ACTIVE' AND v.book_id IS NULL AND NOT EXISTS "
                      "(SELECT 1 FROM search_sync_jobs j WHERE j.book_id=b.id AND j.target_version=b.content_version)")
            for row in c.fetchall():
                self.repo._ensure_rebuild_job(c, row["id"], row["content_version"], "UPSERT")
        self.worker = SyncWorker(database, self.apply_change)
        self.stop = Event()
        self.thread = Thread(target=self.consume, daemon=True)
        if background:
            self.thread.start()

    def consume(self):
        while not self.stop.is_set():
            try:
                self.worker.process_once()
            except Exception:
                logging.exception("Catalog sync failed")
            self.stop.wait(2)

    def close(self):
        self.stop.set()
        if self.thread.is_alive():
            self.thread.join()

    def encode(self, text):
        with self.lock:
            return json.dumps(self.model.encode(text, normalize_embeddings=True).tolist())

    def apply_change(self, book_id, version, operation):
        if operation == "UPSERT":
            book = self.repo.get_book_view(book_id, active_only=False)
            vector = self.encode(book["title"] + " " + book["summary"])
        with self.db.transaction() as conn, conn.cursor() as c:
            c.execute("SELECT content_version,status FROM books WHERE id=%s FOR UPDATE", (book_id,))
            row = c.fetchone()
            if not row or row["content_version"] != version:
                return
            c.execute("DELETE FROM book_vectors WHERE book_id=%s", (book_id,))
            if row["status"] == "ACTIVE" and operation == "UPSERT":
                c.execute("INSERT INTO book_vectors VALUES(%s,%s,%s)", (book_id, version, vector))

    def query(self, actor, payload):
        vector = self.encode("为这个句子生成表示以用于检索相关文章：" + payload.query)
        sql = ("SELECT b.id,l2_distance(v.embedding,%s) AS distance FROM book_vectors v "
               "JOIN books b ON b.id=v.book_id AND b.content_version=v.content_version "
               "WHERE b.status='ACTIVE'")
        args = [vector]
        if payload.category_id:
            sql += " AND b.category_id=%s"
            args.append(payload.category_id)
        if payload.available_only:
            sql += " AND b.available_copies>0"
        with self.db.connection() as conn, conn.cursor() as c:
            c.execute(sql + " ORDER BY distance,b.id LIMIT %s", (*args, payload.top_k))
            items = []
            for row in c.fetchall():
                book = self.repo.fetch_view(conn, row["id"])
                if book and book["status"] == "ACTIVE" and (not payload.available_only or book["available_copies"]):
                    items.append({"book": book, "distance": float(row["distance"])})
        return {"query": payload.query, "items": items}


def build(database, settings):
    return Search(database)
