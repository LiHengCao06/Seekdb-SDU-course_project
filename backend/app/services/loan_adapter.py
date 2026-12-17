"""SQL loan writes share the reader -> book -> loan locking order."""
from datetime import timedelta
from pymysql import IntegrityError

from ..core.errors import ApiError
from ..repositories.catalog import CatalogRepository
from ..schemas import LoanView
from .loan_queries import LoanQueries
from sql.init_library import initialize


def require(condition, code, message, status=409):
    if not condition:
        raise ApiError(status, code, message)


class Loans(LoanQueries):
    def view(self, c, loan_id):
        c.execute("SELECT * FROM loans WHERE id=%s", (loan_id,))
        row = c.fetchone()
        row["book"] = CatalogRepository(self.database).fetch_view(c.connection, row["book_id"])
        for key in ("borrowed_at", "due_at", "closed_at"):
            if row[key]:
                from datetime import timezone
                row[key] = row[key].replace(tzinfo=timezone.utc)
        return LoanView.model_validate(row)

    def lock(self, c, reader_id, book_id):
        c.execute("SELECT r.*,u.enabled FROM readers r JOIN users u ON u.id=r.user_id "
                  "WHERE r.user_id=%s FOR UPDATE", (reader_id,))
        reader = c.fetchone()
        require(reader, "READER_NOT_FOUND", "读者不存在", 404)
        c.execute("SELECT * FROM books WHERE id=%s FOR UPDATE", (book_id,))
        book = c.fetchone()
        require(book, "BOOK_NOT_FOUND", "图书不存在", 404)
        return reader, book

    def eligible(self, c, reader):
        require(reader["eligible"] and reader["enabled"], "READER_INELIGIBLE", "无借阅资格")
        c.execute("SELECT book_id,due_at < UTC_TIMESTAMP(6) AS overdue FROM loans "
                  "WHERE reader_id=%s AND state='ACTIVE' FOR UPDATE", (reader["user_id"],))
        rows = c.fetchall()
        require(not any(r["overdue"] for r in rows), "OVERDUE_RESTRICTED", "请先归还逾期图书")
        return [r["book_id"] for r in rows]

    def borrow(self, actor, reader, book_id, request_id):
        rid = reader["id"]
        require(actor["role"] == "ADMIN" or actor["id"] == rid, "FORBIDDEN", "无权代借", 403)
        with self.database.transaction() as conn, conn.cursor() as c:
            profile, book = self.lock(c, rid, book_id)
            c.execute("SELECT id,reader_id,book_id FROM loans WHERE operator_id=%s AND request_id=%s",
                      (actor["id"], request_id))
            old = c.fetchone()
            if old:
                require((old["reader_id"], old["book_id"]) == (rid, book_id),
                        "REQUEST_CONFLICT", "请求编号已使用")
                return self.view(c, old["id"])
            active = self.eligible(c, profile)
            require(book_id not in active, "DUPLICATE_LOAN", "已借阅此书")
            require(len(active) < profile["max_loans"], "LOAN_LIMIT", "已达借阅上限")
            require(book["status"] == "ACTIVE", "BOOK_NOT_FOUND", "图书已下架", 404)
            c.execute("UPDATE books SET available_copies=available_copies-1 "
                      "WHERE id=%s AND available_copies>0", (book_id,))
            require(c.rowcount == 1, "OUT_OF_STOCK", "暂无可借库存")
            try:
                c.execute("INSERT INTO loans(reader_id,book_id,operator_id,request_id,borrowed_at,due_at) "
                          "VALUES(%s,%s,%s,%s,UTC_TIMESTAMP(6),DATE_ADD(UTC_TIMESTAMP(6),INTERVAL %s DAY))",
                          (rid, book_id, actor["id"], request_id, profile["loan_days"]))
            except IntegrityError as exc:
                if exc.args[0] == 1062:
                    raise ApiError(409, "REQUEST_CONFLICT", "借阅请求冲突") from exc
                raise
            return self.view(c, c.lastrowid)

    def return_book(self, actor, loan_id):
        return self.change(actor, loan_id, "RETURNED")

    def renew(self, actor, loan_id):
        return self.change(actor, loan_id, "RENEW")

    def resolve(self, actor, loan_id, state, note):
        require(actor["role"] == "ADMIN" and state in ("LOST", "DAMAGED"), "FORBIDDEN", "无权处理", 403)
        return self.change(actor, loan_id, state, note)

    def change(self, actor, loan_id, action, note=None):
        with self.database.transaction() as conn, conn.cursor() as c:
            c.execute("SELECT reader_id,book_id FROM loans WHERE id=%s", (loan_id,))
            ref = c.fetchone()
            require(ref and (actor["role"] == "ADMIN" or actor["id"] == ref["reader_id"]),
                    "LOAN_NOT_FOUND", "借阅记录不存在", 404)
            reader, book = self.lock(c, ref["reader_id"], ref["book_id"])
            c.execute("SELECT * FROM loans WHERE id=%s FOR UPDATE", (loan_id,))
            loan = c.fetchone()
            require(loan["state"] == "ACTIVE", "ALREADY_CLOSED", "借阅已结束")
            if action == "RENEW":
                self.eligible(c, reader)
                require(loan["renew_count"] == 0, "RENEW_LIMIT", "已续借一次")
                c.execute("UPDATE loans SET renew_count=1,due_at=%s WHERE id=%s",
                          (loan["due_at"] + timedelta(days=reader["loan_days"]), loan_id))
            else:
                update = ("available_copies=available_copies+1" if action == "RETURNED"
                          else "total_copies=total_copies-1")
                c.execute("UPDATE books SET " + update + " WHERE id=%s", (book["id"],))
                require(c.rowcount == 1, "STOCK_CONFLICT", "馆藏更新失败")
                c.execute("UPDATE loans SET state=%s,closed_at=UTC_TIMESTAMP(6),active_marker=NULL,"
                          "resolution_note=%s WHERE id=%s", (action, note, loan_id))
            require(c.rowcount == 1, "LOAN_CONFLICT", "借阅记录已变化")
            return self.view(c, loan_id)


def build(database, settings):
    initialize(database)
    return Loans(database)
