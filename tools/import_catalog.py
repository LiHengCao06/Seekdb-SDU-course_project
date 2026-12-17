"""Load catalog.csv and matching local BGE cache into the stopped embedded app."""
import csv
import json
from hashlib import sha256
from pathlib import Path

from backend.app.core.config import Settings
from backend.app.core.database import Database
from backend.app.library import configure
from sql.init_library import initialize


def lookup(c, table, names):
    if table not in ("authors", "categories"):
        raise ValueError(table)
    def mapping():
        c.execute(f"SELECT name,id FROM {table} ORDER BY id DESC")
        return {r["name"]:r["id"] for r in c.fetchall()}
    current = mapping()
    missing = sorted(set(names)-current.keys())
    if missing:
        c.executemany(f"INSERT INTO {table}(name) VALUES (%s)", [(v,) for v in missing])
        current = mapping()
    return current


def load(db, rows, vectors):
    initialize(db)
    with db.connection() as conn, conn.cursor() as c:
        c.execute("CREATE TABLE IF NOT EXISTS book_vectors (book_id BIGINT PRIMARY KEY,"
                  "content_version BIGINT NOT NULL, embedding VECTOR(512) NOT NULL)")
        c.execute("SELECT isbn FROM books")
        existing = {r["isbn"] for r in c.fetchall()}
    pending = [(r,v) for r,v in zip(rows,vectors,strict=True) if r["isbn"] not in existing]
    print("new",len(pending),"skipped",len(rows)-len(pending),flush=True)
    for start in range(0,len(pending),250):
        batch = pending[start:start+250]
        with db.transaction() as conn, conn.cursor() as c:
            cats = lookup(c,"categories",[r["category"] for r,v in batch])
            authors = lookup(c,"authors",[r["author"] for r,v in batch])
            c.executemany("INSERT INTO books(isbn,title,category_id,summary,total_copies,available_copies) "
                          "VALUES (%s,%s,%s,%s,%s,%s)",
                          [(r["isbn"],r["title"],cats[r["category"]],r["summary"],int(r["copies"]),int(r["copies"])) for r,v in batch])
            keys = [r["isbn"] for r,v in batch]
            c.execute("SELECT id,isbn FROM books WHERE isbn IN ("+",".join(["%s"]*len(keys))+")",keys)
            ids = {r["isbn"]:r["id"] for r in c.fetchall()}
            c.executemany("INSERT INTO book_authors(book_id,author_id,author_order) VALUES (%s,%s,1)",
                          [(ids[r["isbn"]],authors[r["author"]]) for r,v in batch])
            c.executemany("INSERT INTO book_vectors(book_id,content_version,embedding) VALUES (%s,1,%s)",
                          [(ids[r["isbn"]],json.dumps(v.tolist(),separators=(",",":"))) for r,v in batch])
            c.executemany("INSERT INTO search_sync_jobs(book_id,target_version,operation,state) VALUES (%s,1,'UPSERT','DONE')",
                          [(ids[k],) for k in keys])
        print("committed",start+len(batch),flush=True)
    with db.connection() as conn, conn.cursor() as c:
        c.execute("SELECT COUNT(*) AS books, SUM(b.total_copies) AS copies, SUM(b.available_copies) AS available,"
                  "COUNT(v.book_id) AS embedded FROM books b LEFT JOIN book_vectors v "
                  "ON b.id=v.book_id AND b.content_version=v.content_version")
        print(c.fetchone())
        c.execute("SELECT COUNT(*) AS broken FROM books b LEFT JOIN "
                  "(SELECT book_id,COUNT(*) AS n FROM loans WHERE state='ACTIVE' GROUP BY book_id) l "
                  "ON b.id=l.book_id WHERE b.total_copies-b.available_copies<>COALESCE(l.n,0)")
        print(c.fetchone())


if __name__ == "__main__":
    configure()
    import numpy as np
    src = Path("data/local/catalog.csv")
    with src.open(encoding="utf-8-sig",newline="") as f:
        rows = list(csv.DictReader(f))
    with np.load(src.with_suffix(".npz"),allow_pickle=False) as cache:
        vectors = cache["vectors"]
        if str(cache["digest"]) != sha256(src.read_bytes()).hexdigest() or vectors.shape != (len(rows),512) or not np.isfinite(vectors).all():
            raise ValueError("Regenerate the embedding cache for this CSV")
    db = Database(Settings.from_env())
    try:
        db.start()
        load(db,rows,vectors)
    finally:
        db.close()
