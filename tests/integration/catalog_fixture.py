"""Shared fixtures for member B catalog/sync integration tests (real embedded SeekDB)."""
from uuid import uuid4

import secrets
from fastapi.testclient import TestClient

from backend.app.api import books
from backend.app.core.config import Settings
from backend.app.main import create_app

# Mirrors member A's sql/001_schema.sql loans table; needed by inventory adjustments.
LOANS_DDL = """
CREATE TABLE IF NOT EXISTS loans (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  reader_id BIGINT NOT NULL,
  book_id BIGINT NOT NULL,
  operator_id BIGINT NOT NULL,
  borrowed_at DATETIME(6) NOT NULL,
  due_at DATETIME(6) NOT NULL,
  closed_at DATETIME(6),
  state VARCHAR(16) NOT NULL DEFAULT 'ACTIVE',
  renew_count INT NOT NULL DEFAULT 0,
  request_id VARCHAR(64) COLLATE utf8mb4_bin NOT NULL,
  active_marker TINYINT DEFAULT 1,
  resolution_note VARCHAR(500),
  UNIQUE (operator_id,request_id),
  UNIQUE (reader_id,book_id,active_marker),
  CONSTRAINT fk_loans_reader FOREIGN KEY (reader_id) REFERENCES readers(user_id),
  CONSTRAINT fk_loans_book FOREIGN KEY (book_id) REFERENCES books(id),
  CONSTRAINT fk_loans_operator FOREIGN KEY (operator_id) REFERENCES users(id),
  CONSTRAINT ck_loans_due CHECK (due_at > borrowed_at),
  CONSTRAINT ck_loans_renew CHECK (renew_count >= 0),
  CONSTRAINT ck_loans_state CHECK (
    (state = 'ACTIVE' AND closed_at IS NULL AND active_marker IS NOT NULL AND active_marker = 1)
    OR (state IN ('RETURNED','LOST','DAMAGED') AND closed_at IS NOT NULL
        AND closed_at >= borrowed_at AND active_marker IS NULL)
  ),
  INDEX idx_loans_reader_state_due (reader_id,state,due_at),
  INDEX idx_loans_book_borrowed (book_id,borrowed_at),
  INDEX idx_loans_state_due (state,due_at),
  INDEX idx_loans_borrowed (borrowed_at,id)
)
"""


def install_loans_table(app):
    with app.state.database.connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(LOANS_DDL)
        conn.commit()


class Env:
    def __init__(self, app, client):
        self.app = app
        self.client = client
        self.csrf = ""

    @property
    def headers(self):
        return {"X-CSRF-Token": self.csrf}

    def create_account(self, role="ADMIN", **kwargs):
        username = "t_" + uuid4().hex[:12]
        password = secrets.token_urlsafe(16)
        self.app.state.identities.create_user(
            username, password, "测试用户", role=role, **kwargs
        )
        return {"username": username, "password": password}

    def login(self, account):
        response = self.client.post(
            "/api/auth/login",
            json={"username": account["username"], "password": account["password"]},
        )
        assert response.status_code == 200, response.text
        self.csrf = response.json()["csrf_token"]
        return response.json()

    def logout(self):
        response = self.client.post("/api/auth/logout", headers=self.headers)
        assert response.status_code == 204, response.text
        self.csrf = ""

    def make_category(self, name):
        response = self.client.post("/api/categories", json={"name": name}, headers=self.headers)
        assert response.status_code == 201, response.text
        return response.json()

    def make_author(self, name):
        response = self.client.post("/api/authors", json={"name": name}, headers=self.headers)
        assert response.status_code == 201, response.text
        return response.json()

    def make_book(self, *, title, category_id, author_ids, summary="测试简介", isbn=None,
                  total_copies=2):
        response = self.client.post(
            "/api/books",
            json={"title": title, "isbn": isbn, "category_id": category_id,
                  "author_ids": author_ids, "summary": summary, "total_copies": total_copies},
            headers=self.headers,
        )
        assert response.status_code == 201, response.text
        return response.json()

    def jobs_for(self, book_id, state=None):
        params = {"book_id": book_id, "page_size": 100}
        if state:
            params["state"] = state
        response = self.client.get("/api/admin/sync-jobs", params=params)
        assert response.status_code == 200, response.text
        return response.json()["items"]


def make_settings(tmp_path):
    return Settings(
        data_dir=tmp_path / "db",
        integration_mode="plugins",
        catalog_factory="backend.app.services.catalog_adapter:build",
    )


def build_app(tmp_path):
    settings = make_settings(tmp_path)
    app = create_app(settings)
    app.include_router(books.router)
    return app
