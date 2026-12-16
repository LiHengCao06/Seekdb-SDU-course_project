"""Explicit memory fixtures for UI integration ONLY. Not SQL transaction evidence."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from threading import RLock

from ..core.errors import ApiError


class DemoLibrary:
    def __init__(self, identities):
        self.identities = identities
        self.lock = RLock()
        self.loans = {}
        self.requests = {}
        self.next_loan = 1
        self.books = {}
        samples = [
            (1, "数据库系统概念", "从关系模型到事务处理，理解数据库系统的设计与实现。", 1, "计算机", "Abraham Silberschatz", 4, 4),
            (2, "三体", "当人类文明与外星文明相遇，科学、社会与未来命运交织。", 2, "文学", "刘慈欣", 2, 2),
            (3, "Python 编程入门", "面向初学者的编程实践，从基本语法走向小型应用开发。", 1, "计算机", "示例作者甲", 3, 3),
            (4, "人类简史", "从认知革命到现代社会，观察人类历史与文明演化。", 3, "人文", "尤瓦尔·赫拉利", 1, 0),
            (5, "机器学习基础", "通过监督学习、模型评估与实例建立人工智能知识框架。", 1, "计算机", "示例作者乙", 1, 1),
            (6, "乡土中国", "理解乡土社会的结构、秩序与人与人之间的联系。", 3, "人文", "费孝通", 2, 2),
        ]
        for bid, title, summary, cid, category, author, total, available in samples:
            self.books[bid] = {"id": bid, "isbn": None, "title": title, "summary": summary,
                               "category": {"id": cid, "name": category},
                               "authors": [{"id": bid, "name": author}], "total_copies": total,
                               "available_copies": available, "status": "ACTIVE"}

    def categories(self):
        return [{"id": 1, "name": "计算机"}, {"id": 2, "name": "文学"}, {"id": 3, "name": "人文"}]

    def list_books(self, *, q, category_id, author_id, available_only, page, page_size):
        with self.lock:
            books = [b for b in self.books.values() if b["status"] == "ACTIVE"]
            if q:
                books = [b for b in books if q.lower() in (b["title"] + b["summary"] + " ".join(a["name"] for a in b["authors"])).lower()]
            if category_id:
                books = [b for b in books if b["category"]["id"] == category_id]
            if author_id:
                books = [b for b in books if any(a["id"] == author_id for a in b["authors"])]
            if available_only:
                books = [b for b in books if b["available_copies"] > 0]
            return {"items": deepcopy(books[(page-1)*page_size:page*page_size]), "total": len(books), "page": page, "page_size": page_size}

    def get_book(self, book_id):
        with self.lock:
            if book_id not in self.books or self.books[book_id]["status"] != "ACTIVE":
                raise ApiError(404, "BOOK_NOT_FOUND", "图书不存在或已下架")
            return deepcopy(self.books[book_id])

    def view_loan(self, loan):
        return {**deepcopy(loan), "book": self.get_book(loan["book_id"])}

    def list_mine(self, reader_id, *, page, page_size):
        with self.lock:
            rows = sorted((r for r in self.loans.values() if r["reader_id"] == reader_id), key=lambda r: r["id"], reverse=True)
            return {"items": [self.view_loan(r) for r in rows[(page-1)*page_size:page*page_size]], "total": len(rows), "page": page, "page_size": page_size}

    def borrow(self, actor, reader, book_id, request_id):
        with self.lock:
            key = (actor["id"], request_id)
            if key in self.requests:
                previous = self.loans[self.requests[key]]
                if previous["reader_id"] != reader["id"] or previous["book_id"] != book_id:
                    raise ApiError(409, "REQUEST_CONFLICT", "请求编号已用于其他借阅")
                return self.view_loan(previous)
            active = [r for r in self.loans.values() if r["reader_id"] == reader["id"] and r["state"] == "ACTIVE"]
            now = datetime.now(timezone.utc)
            if not reader["enabled"] or not reader["eligible"]:
                raise ApiError(409, "READER_INELIGIBLE", "读者当前没有借阅资格")
            if any(r["due_at"] < now for r in active):
                raise ApiError(409, "OVERDUE_RESTRICTED", "存在逾期图书，请先归还")
            if any(r["book_id"] == book_id for r in active):
                raise ApiError(409, "DUPLICATE_LOAN", "你已借阅这本书")
            if len(active) >= reader["max_loans"]:
                raise ApiError(409, "LOAN_LIMIT", "已达到借阅上限")
            book = self.get_book(book_id)
            if book["available_copies"] <= 0:
                raise ApiError(409, "OUT_OF_STOCK", "这本书暂无可借库存")
            loan = {"id": self.next_loan, "reader_id": reader["id"], "book_id": book_id,
                    "state": "ACTIVE", "borrowed_at": now, "due_at": now + timedelta(days=reader["loan_days"]),
                    "closed_at": None, "renew_count": 0}
            self.books[book_id]["available_copies"] -= 1
            self.loans[loan["id"]] = loan
            self.requests[key] = loan["id"]
            self.next_loan += 1
            return self.view_loan(loan)

    def owned_loan(self, actor, loan_id):
        loan = self.loans.get(loan_id)
        if not loan or (actor["role"] != "ADMIN" and loan["reader_id"] != actor["id"]):
            raise ApiError(404, "LOAN_NOT_FOUND", "借阅记录不存在")
        if loan["state"] != "ACTIVE":
            raise ApiError(409, "ALREADY_CLOSED", "该记录已处理，请勿重复操作")
        return loan

    def return_book(self, actor, loan_id):
        with self.lock:
            loan = self.owned_loan(actor, loan_id)
            loan["state"] = "RETURNED"
            loan["closed_at"] = datetime.now(timezone.utc)
            self.books[loan["book_id"]]["available_copies"] += 1
            return self.view_loan(loan)

    def renew(self, actor, loan_id):
        with self.lock:
            loan = self.owned_loan(actor, loan_id)
            reader = self.identities.user_by_id(loan["reader_id"])
            now = datetime.now(timezone.utc)
            if not reader["enabled"] or not reader["eligible"]:
                raise ApiError(409, "READER_INELIGIBLE", "读者当前没有续借资格")
            if any(r["state"] == "ACTIVE" and r["reader_id"] == reader["id"] and r["due_at"] < now for r in self.loans.values()):
                raise ApiError(409, "OVERDUE_RESTRICTED", "存在逾期图书，请先归还")
            if loan["renew_count"] >= 1:
                raise ApiError(409, "RENEW_LIMIT", "本次借阅已续借一次")
            loan["due_at"] += timedelta(days=reader["loan_days"])
            loan["renew_count"] += 1
            return self.view_loan(loan)
