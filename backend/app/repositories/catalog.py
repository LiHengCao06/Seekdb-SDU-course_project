"""SQL catalog repository: books, authors, categories and search sync jobs.

Schema mirrors sql/001_schema.sql (member A). Every write runs in one
transaction, locks the affected book row first, and enqueues the matching
search_sync_jobs row in the same transaction.
"""
from datetime import timezone
from pathlib import Path

import pymysql

from ..core.errors import ApiError

INDEXED_FIELDS = ("title", "summary", "category_id", "author_ids")


def _like(text):
    pattern = text.replace("!", "!!").replace("%", "!%").replace("_", "!_")
    return f"%{pattern}%"


def _view(row):
    return {
        "id": row["id"],
        "isbn": row["isbn"],
        "title": row["title"],
        "summary": row["summary"],
        "category": row["category"],
        "authors": row["authors"],
        "total_copies": row["total_copies"],
        "available_copies": row["available_copies"],
        "status": row["status"],
    }


class CatalogRepository:
    def __init__(self, database):
        self.database = database

    def initialize(self):
        sql = (Path(__file__).resolve().parents[1] / "sql/catalog.sql").read_text(encoding="utf-8")
        with self.database.connection() as conn:
            with conn.cursor() as cursor:
                for statement in sql.split(";"):
                    if statement.strip():
                        cursor.execute(statement)
            conn.commit()

    # ---------------- reads ----------------

    def _query_books(self, conn, *, q, category_id, author_id, available_only, page, page_size, status):
        clauses, args = [], []
        if status:
            clauses.append("b.status = %s")
            args.append(status)
        if q:
            pattern = _like(q)
            clauses.append(
                "(b.isbn=%s OR b.title LIKE %s ESCAPE '!' OR b.summary LIKE %s ESCAPE '!' OR c.name LIKE %s ESCAPE '!' "
                "OR EXISTS (SELECT 1 FROM book_authors ba2 JOIN authors a2 ON a2.id = ba2.author_id "
                "WHERE ba2.book_id = b.id AND a2.name LIKE %s ESCAPE '!'))"
            )
            args += [q, pattern, pattern, pattern, pattern]
        if category_id:
            clauses.append("b.category_id = %s")
            args.append(category_id)
        if author_id:
            clauses.append(
                "EXISTS (SELECT 1 FROM book_authors ba3 WHERE ba3.book_id = b.id AND ba3.author_id = %s)"
            )
            args.append(author_id)
        if available_only:
            clauses.append("b.available_copies > 0")
        where = " AND ".join(clauses) if clauses else "1=1"
        base = "FROM books b JOIN categories c ON c.id = b.category_id"
        with conn.cursor() as cursor:
            cursor.execute(f"SELECT COUNT(*) AS total {base} WHERE {where}", args)
            total = cursor.fetchone()["total"]
            cursor.execute(
                f"SELECT b.id, b.isbn, b.title, b.summary, b.category_id, b.total_copies, "
                f"b.available_copies, b.status, c.name AS category_name "
                f"{base} WHERE {where} ORDER BY b.id LIMIT %s OFFSET %s",
                [*args, page_size, (page - 1) * page_size],
            )
            rows = cursor.fetchall()
            self._attach_authors(cursor, rows)
        return {"items": [_view(row) for row in rows], "total": total, "page": page, "page_size": page_size}

    @staticmethod
    def _attach_authors(cursor, rows):
        if not rows:
            return rows
        ids = [row["id"] for row in rows]
        placeholders = ",".join(["%s"] * len(ids))
        cursor.execute(
            "SELECT ba.book_id, a.id, a.name FROM book_authors ba JOIN authors a ON a.id = ba.author_id "
            f"WHERE ba.book_id IN ({placeholders}) ORDER BY ba.book_id, ba.author_order",
            ids,
        )
        grouped = {}
        for item in cursor.fetchall():
            grouped.setdefault(item["book_id"], []).append({"id": item["id"], "name": item["name"]})
        for row in rows:
            row["authors"] = grouped.get(row["id"], [])
            row["category"] = {"id": row["category_id"], "name": row["category_name"]}
        return rows

    def list_books(self, *, q="", category_id=None, author_id=None, available_only=False,
                   page=1, page_size=12):
        with self.database.connection() as conn:
            return self._query_books(conn, q=q, category_id=category_id, author_id=author_id,
                                     available_only=available_only, page=page, page_size=page_size,
                                     status="ACTIVE")

    def list_all_books(self, *, q="", category_id=None, author_id=None, page=1, page_size=20, status=None):
        if status not in (None, "ACTIVE", "INACTIVE"):
            raise ApiError(422, "INVALID_INPUT", "status 只能是 ACTIVE、INACTIVE 或留空")
        with self.database.connection() as conn:
            return self._query_books(conn, q=q, category_id=category_id, author_id=author_id,
                                     available_only=False, page=page, page_size=page_size, status=status)

    def fetch_view(self, conn, book_id):
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT b.id, b.isbn, b.title, b.summary, b.category_id, b.total_copies, "
                "b.available_copies, b.status, c.name AS category_name "
                "FROM books b JOIN categories c ON c.id = b.category_id WHERE b.id = %s",
                (book_id,),
            )
            rows = cursor.fetchall()
            self._attach_authors(cursor, rows)
        return _view(rows[0]) if rows else None

    def get_book_view(self, book_id, *, active_only=True):
        with self.database.connection() as conn:
            view = self.fetch_view(conn, book_id)
        if view is None or (active_only and view["status"] != "ACTIVE"):
            raise ApiError(404, "BOOK_NOT_FOUND", "图书不存在或已下架")
        return view

    def categories(self):
        with self.database.connection() as conn, conn.cursor() as cursor:
            cursor.execute("SELECT id, name FROM categories ORDER BY id")
            return [{"id": row["id"], "name": row["name"]} for row in cursor.fetchall()]

    def authors(self, q=""):
        with self.database.connection() as conn, conn.cursor() as cursor:
            if q:
                cursor.execute(
                    "SELECT id, name FROM authors WHERE name LIKE %s ESCAPE '!' ORDER BY id",
                    (_like(q),),
                )
            else:
                cursor.execute("SELECT id, name FROM authors ORDER BY id")
            return [{"id": row["id"], "name": row["name"]} for row in cursor.fetchall()]

    # ---------------- reference checks ----------------

    @staticmethod
    def _require_category(cursor, category_id):
        cursor.execute("SELECT id FROM categories WHERE id = %s", (category_id,))
        if not cursor.fetchone():
            raise ApiError(422, "INVALID_INPUT", "所选类别不存在")

    @staticmethod
    def _require_authors(cursor, author_ids):
        if not author_ids:
            raise ApiError(422, "INVALID_INPUT", "至少需要一位作者")
        if len(set(author_ids)) != len(author_ids):
            raise ApiError(422, "INVALID_INPUT", "作者列表不能重复")
        placeholders = ",".join(["%s"] * len(author_ids))
        cursor.execute(f"SELECT id FROM authors WHERE id IN ({placeholders})", author_ids)
        found = {row["id"] for row in cursor.fetchall()}
        missing = [str(item) for item in author_ids if item not in found]
        if missing:
            raise ApiError(422, "INVALID_INPUT", "作者不存在：" + ",".join(missing))

    @staticmethod
    def _enqueue_job(cursor, book_id, target_version, operation):
        cursor.execute(
            "INSERT INTO search_sync_jobs (book_id, target_version, operation, state) "
            "VALUES (%s, %s, %s, 'PENDING')",
            (book_id, target_version, operation),
        )

    @staticmethod
    def _ensure_rebuild_job(cursor, book_id, target_version, operation):
        cursor.execute(
            "SELECT id FROM search_sync_jobs WHERE book_id = %s AND target_version = %s FOR UPDATE",
            (book_id, target_version),
        )
        row = cursor.fetchone()
        if row:
            cursor.execute(
                "UPDATE search_sync_jobs SET operation = %s, state = 'PENDING', retry_count = 0, "
                "last_error = NULL WHERE id = %s",
                (operation, row["id"]),
            )
        else:
            cursor.execute(
                "INSERT INTO search_sync_jobs (book_id, target_version, operation, state) "
                "VALUES (%s, %s, %s, 'PENDING')",
                (book_id, target_version, operation),
            )

    # ---------------- book writes ----------------

    def create_book(self, values):
        author_ids = values["author_ids"]
        try:
            with self.database.transaction() as conn, conn.cursor() as cursor:
                self._require_category(cursor, values["category_id"])
                self._require_authors(cursor, author_ids)
                cursor.execute(
                    "INSERT INTO books (isbn, title, category_id, summary, total_copies, "
                    "available_copies, status, content_version) "
                    "VALUES (%s, %s, %s, %s, %s, %s, 'ACTIVE', 1)",
                    (values.get("isbn"), values["title"], values["category_id"], values["summary"],
                     values["total_copies"], values["total_copies"]),
                )
                book_id = cursor.lastrowid
                for order, author_id in enumerate(author_ids, 1):
                    cursor.execute(
                        "INSERT INTO book_authors (book_id, author_id, author_order) VALUES (%s, %s, %s)",
                        (book_id, author_id, order),
                    )
                self._enqueue_job(cursor, book_id, 1, "UPSERT")
                view = self.fetch_view(conn, book_id)
            return view
        except pymysql.IntegrityError as exc:
            if exc.args[0] == 1062:
                raise ApiError(409, "ISBN_TAKEN", "该 ISBN 已被其他图书使用") from None
            raise

    def update_book(self, book_id, changes):
        if not changes:
            raise ApiError(422, "INVALID_INPUT", "请至少提供一个修改字段")
        try:
            with self.database.transaction() as conn, conn.cursor() as cursor:
                cursor.execute(
                    "SELECT id, status, content_version, title, summary, category_id "
                    "FROM books WHERE id = %s FOR UPDATE",
                    (book_id,),
                )
                current = cursor.fetchone()
                if not current:
                    raise ApiError(404, "BOOK_NOT_FOUND", "图书不存在或已下架")
                if current["status"] != "ACTIVE":
                    raise ApiError(409, "BOOK_INACTIVE", "已下架图书不可修改")
                if "category_id" in changes:
                    self._require_category(cursor, changes["category_id"])
                author_ids = changes.get("author_ids")
                if author_ids is not None:
                    self._require_authors(cursor, author_ids)

                indexed = False
                if "title" in changes and changes["title"] != current["title"]:
                    indexed = True
                if "summary" in changes and changes["summary"] != current["summary"]:
                    indexed = True
                if "category_id" in changes and changes["category_id"] != current["category_id"]:
                    indexed = True
                if author_ids is not None:
                    cursor.execute(
                        "SELECT author_id FROM book_authors WHERE book_id = %s ORDER BY author_order",
                        (book_id,),
                    )
                    old_ids = [row["author_id"] for row in cursor.fetchall()]
                    if old_ids != author_ids:
                        indexed = True

                assignments, args = [], []
                for field in ("title", "summary", "category_id", "isbn"):
                    if field in changes:
                        assignments.append(f"{field} = %s")
                        args.append(changes[field])
                new_version = current["content_version"]
                if indexed:
                    new_version = current["content_version"] + 1
                    assignments.append("content_version = %s")
                    args.append(new_version)
                if assignments:
                    args.append(book_id)
                    cursor.execute(
                        "UPDATE books SET " + ", ".join(assignments) +
                        " WHERE id = %s AND status = 'ACTIVE'",
                        args,
                    )
                    if indexed and cursor.rowcount != 1:
                        raise ApiError(409, "BOOK_CONFLICT", "图书状态已变化，请刷新后重试")
                if author_ids is not None:
                    cursor.execute("DELETE FROM book_authors WHERE book_id = %s", (book_id,))
                    for order, author_id in enumerate(author_ids, 1):
                        cursor.execute(
                            "INSERT INTO book_authors (book_id, author_id, author_order) VALUES (%s, %s, %s)",
                            (book_id, author_id, order),
                        )
                if indexed:
                    self._enqueue_job(cursor, book_id, new_version, "UPSERT")
                return self.fetch_view(conn, book_id)
        except pymysql.IntegrityError as exc:
            if exc.args[0] == 1062:
                raise ApiError(409, "ISBN_TAKEN", "该 ISBN 已被其他图书使用") from None
            raise

    def deactivate_book(self, book_id):
        with self.database.transaction() as conn, conn.cursor() as cursor:
            cursor.execute(
                "SELECT id, status, content_version FROM books WHERE id = %s FOR UPDATE",
                (book_id,),
            )
            current = cursor.fetchone()
            if not current:
                raise ApiError(404, "BOOK_NOT_FOUND", "图书不存在或已下架")
            if current["status"] != "ACTIVE":
                raise ApiError(409, "BOOK_ALREADY_INACTIVE", "该图书已下架")
            new_version = current["content_version"] + 1
            cursor.execute(
                "UPDATE books SET status = 'INACTIVE', content_version = %s "
                "WHERE id = %s AND status = 'ACTIVE'",
                (new_version, book_id),
            )
            if cursor.rowcount != 1:
                raise ApiError(409, "BOOK_CONFLICT", "图书状态已变化，请刷新后重试")
            self._enqueue_job(cursor, book_id, new_version, "DELETE")
            return self.fetch_view(conn, book_id)

    def adjust_inventory(self, book_id, delta, reason):
        with self.database.transaction() as conn, conn.cursor() as cursor:
            cursor.execute(
                "SELECT id, status, total_copies FROM books WHERE id = %s FOR UPDATE",
                (book_id,),
            )
            current = cursor.fetchone()
            if not current:
                raise ApiError(404, "BOOK_NOT_FOUND", "图书不存在或已下架")
            if current["status"] != "ACTIVE":
                raise ApiError(409, "BOOK_INACTIVE", "已下架图书不可调整馆藏")
            cursor.execute(
                "SELECT COUNT(*) AS active FROM loans WHERE book_id = %s AND state = 'ACTIVE'",
                (book_id,),
            )
            active = cursor.fetchone()["active"]
            new_total = current["total_copies"] + delta
            if new_total < active or new_total < 0:
                raise ApiError(409, "INVENTORY_CONFLICT", "调整后馆藏总量不能小于当前未归还数量")
            new_available = new_total - active
            cursor.execute(
                "UPDATE books SET total_copies = %s, available_copies = %s "
                "WHERE id = %s AND status = 'ACTIVE'",
                (new_total, new_available, book_id),
            )
            if cursor.rowcount != 1:
                raise ApiError(409, "BOOK_CONFLICT", "图书状态已变化，请刷新后重试")
            return self.fetch_view(conn, book_id)

    # ---------------- categories ----------------

    def create_category(self, name):
        try:
            with self.database.transaction() as conn, conn.cursor() as cursor:
                cursor.execute("INSERT INTO categories (name) VALUES (%s)", (name,))
                return {"id": cursor.lastrowid, "name": name}
        except pymysql.IntegrityError as exc:
            if exc.args[0] == 1062:
                raise ApiError(409, "CATEGORY_EXISTS", "该类别已存在") from None
            raise

    def rename_category(self, category_id, name):
        with self.database.transaction() as conn, conn.cursor() as cursor:
            cursor.execute("SELECT id, name FROM categories WHERE id = %s FOR UPDATE", (category_id,))
            current = cursor.fetchone()
            if not current:
                raise ApiError(404, "CATEGORY_NOT_FOUND", "类别不存在")
            if current["name"] == name:
                return {"id": category_id, "name": name}
            try:
                cursor.execute("UPDATE categories SET name = %s WHERE id = %s", (name, category_id))
            except pymysql.IntegrityError as exc:
                if exc.args[0] == 1062:
                    raise ApiError(409, "CATEGORY_EXISTS", "该类别已存在") from None
                raise
            cursor.execute(
                "SELECT id, content_version FROM books WHERE category_id = %s AND status = 'ACTIVE' FOR UPDATE",
                (category_id,),
            )
            for row in cursor.fetchall():
                version = row["content_version"] + 1
                cursor.execute("UPDATE books SET content_version = %s WHERE id = %s", (version, row["id"]))
                self._enqueue_job(cursor, row["id"], version, "UPSERT")
            return {"id": category_id, "name": name}

    def delete_category(self, category_id):
        with self.database.transaction() as conn, conn.cursor() as cursor:
            cursor.execute("SELECT id FROM categories WHERE id = %s FOR UPDATE", (category_id,))
            if not cursor.fetchone():
                raise ApiError(404, "CATEGORY_NOT_FOUND", "类别不存在")
            try:
                cursor.execute("DELETE FROM categories WHERE id = %s", (category_id,))
            except pymysql.IntegrityError as exc:
                if exc.args[0] in (1451, 1452):
                    raise ApiError(409, "CATEGORY_IN_USE", "该类别下仍有图书，不能删除") from None
                raise
        return None

    # ---------------- authors ----------------

    def create_author(self, name):
        with self.database.transaction() as conn, conn.cursor() as cursor:
            cursor.execute("INSERT INTO authors (name) VALUES (%s)", (name,))
            return {"id": cursor.lastrowid, "name": name}

    def rename_author(self, author_id, name):
        with self.database.transaction() as conn, conn.cursor() as cursor:
            cursor.execute("SELECT id, name FROM authors WHERE id = %s FOR UPDATE", (author_id,))
            current = cursor.fetchone()
            if not current:
                raise ApiError(404, "AUTHOR_NOT_FOUND", "作者不存在")
            if current["name"] == name:
                return {"id": author_id, "name": name}
            cursor.execute("UPDATE authors SET name = %s WHERE id = %s", (name, author_id))
            cursor.execute(
                "SELECT b.id, b.content_version FROM books b JOIN book_authors ba ON ba.book_id = b.id "
                "WHERE ba.author_id = %s AND b.status = 'ACTIVE' FOR UPDATE",
                (author_id,),
            )
            for row in cursor.fetchall():
                version = row["content_version"] + 1
                cursor.execute("UPDATE books SET content_version = %s WHERE id = %s", (version, row["id"]))
                self._enqueue_job(cursor, row["id"], version, "UPSERT")
            return {"id": author_id, "name": name}

    def delete_author(self, author_id):
        with self.database.transaction() as conn, conn.cursor() as cursor:
            cursor.execute("SELECT id FROM authors WHERE id = %s FOR UPDATE", (author_id,))
            if not cursor.fetchone():
                raise ApiError(404, "AUTHOR_NOT_FOUND", "作者不存在")
            try:
                cursor.execute("DELETE FROM authors WHERE id = %s", (author_id,))
            except pymysql.IntegrityError as exc:
                if exc.args[0] in (1451, 1452):
                    raise ApiError(409, "AUTHOR_IN_USE", "该作者仍有图书关联，不能删除") from None
                raise
        return None

    # ---------------- sync management ----------------

    def list_sync_jobs(self, *, state=None, book_id=None, page=1, page_size=20):
        if state not in (None, "PENDING", "RUNNING", "DONE", "FAILED"):
            raise ApiError(422, "INVALID_INPUT", "state 取值不合法")
        clauses, args = [], []
        if state:
            clauses.append("j.state = %s")
            args.append(state)
        if book_id:
            clauses.append("j.book_id = %s")
            args.append(book_id)
        where = " AND ".join(clauses) if clauses else "1=1"
        with self.database.connection() as conn, conn.cursor() as cursor:
            cursor.execute(f"SELECT COUNT(*) AS total FROM search_sync_jobs j WHERE {where}", args)
            total = cursor.fetchone()["total"]
            cursor.execute(
                "SELECT j.id, j.book_id, b.title AS book_title, j.target_version, j.operation, "
                "j.state, j.retry_count, j.last_error, j.created_at "
                "FROM search_sync_jobs j LEFT JOIN books b ON b.id = j.book_id "
                f"WHERE {where} ORDER BY j.id DESC LIMIT %s OFFSET %s",
                [*args, page_size, (page - 1) * page_size],
            )
            rows = cursor.fetchall()
        for row in rows:
            created = row.get("created_at")
            if created is not None and getattr(created, "tzinfo", None) is None:
                row["created_at"] = created.replace(tzinfo=timezone.utc)
        return {"items": rows, "total": total, "page": page, "page_size": page_size}

    def sync_status(self):
        counts = {"PENDING": 0, "RUNNING": 0, "DONE": 0, "FAILED": 0}
        with self.database.connection() as conn, conn.cursor() as cursor:
            cursor.execute("SELECT state, COUNT(*) AS amount FROM search_sync_jobs GROUP BY state")
            for row in cursor.fetchall():
                if row["state"] in counts:
                    counts[row["state"]] = row["amount"]
        return {"counts": counts, "total": sum(counts.values())}

    def retry_sync_job(self, job_id):
        with self.database.transaction() as conn, conn.cursor() as cursor:
            cursor.execute(
                "SELECT id, state FROM search_sync_jobs WHERE id = %s FOR UPDATE", (job_id,)
            )
            current = cursor.fetchone()
            if not current:
                raise ApiError(404, "SYNC_JOB_NOT_FOUND", "同步任务不存在")
            if current["state"] != "FAILED":
                raise ApiError(409, "SYNC_JOB_NOT_FAILED", "只有失败的任务可以重试")
            cursor.execute(
                "UPDATE search_sync_jobs SET state = 'PENDING', retry_count = 0, last_error = NULL "
                "WHERE id = %s",
                (job_id,),
            )
            return {"id": job_id, "state": "PENDING", "retry_count": 0, "last_error": None}

    def rebuild_sync_jobs(self):
        with self.database.transaction() as conn, conn.cursor() as cursor:
            cursor.execute(
                "SELECT id, status, content_version FROM books ORDER BY id FOR UPDATE"
            )
            rows = cursor.fetchall()
            active = inactive = 0
            for row in rows:
                if row["status"] == "ACTIVE":
                    active += 1
                    self._ensure_rebuild_job(cursor, row["id"], row["content_version"], "UPSERT")
                else:
                    inactive += 1
                    self._ensure_rebuild_job(cursor, row["id"], row["content_version"], "DELETE")
        return {"enqueued": active + inactive, "active": active, "inactive": inactive}
