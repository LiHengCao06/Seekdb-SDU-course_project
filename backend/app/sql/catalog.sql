-- Catalog & sync tables. Mirrors sql/001_schema.sql (member A) for these tables so the
-- catalog module can run and be tested before A's schema branch is merged.
-- Identity tables (users, readers, auth_sessions) live in backend/app/sql/auth.sql.
CREATE TABLE IF NOT EXISTS categories (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  name VARCHAR(100) NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS authors (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  name VARCHAR(120) NOT NULL
);
CREATE TABLE IF NOT EXISTS books (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  isbn VARCHAR(20) NULL UNIQUE,
  title VARCHAR(255) NOT NULL,
  category_id BIGINT NOT NULL,
  summary TEXT NOT NULL,
  total_copies INT NOT NULL,
  available_copies INT NOT NULL,
  status VARCHAR(16) NOT NULL DEFAULT 'ACTIVE',
  content_version BIGINT NOT NULL DEFAULT 1,
  CONSTRAINT fk_books_category FOREIGN KEY (category_id) REFERENCES categories(id),
  CONSTRAINT ck_books_stock CHECK (available_copies >= 0 AND total_copies >= available_copies),
  CONSTRAINT ck_books_status CHECK (status IN ('ACTIVE','INACTIVE')),
  CONSTRAINT ck_books_version CHECK (content_version >= 1),
  INDEX idx_books_category_status (category_id,status)
);
CREATE TABLE IF NOT EXISTS book_authors (
  book_id BIGINT NOT NULL,
  author_id BIGINT NOT NULL,
  author_order INT NOT NULL,
  PRIMARY KEY (book_id,author_id),
  UNIQUE (book_id,author_order),
  CONSTRAINT fk_ba_book FOREIGN KEY (book_id) REFERENCES books(id),
  CONSTRAINT fk_ba_author FOREIGN KEY (author_id) REFERENCES authors(id),
  CONSTRAINT ck_ba_order CHECK (author_order > 0),
  INDEX idx_ba_author (author_id,book_id)
);
CREATE TABLE IF NOT EXISTS search_sync_jobs (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  book_id BIGINT NOT NULL,
  target_version BIGINT NOT NULL,
  operation VARCHAR(12) NOT NULL,
  state VARCHAR(12) NOT NULL DEFAULT 'PENDING',
  retry_count INT NOT NULL DEFAULT 0,
  last_error TEXT,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  UNIQUE (book_id,target_version),
  CONSTRAINT fk_sync_book FOREIGN KEY (book_id) REFERENCES books(id),
  CONSTRAINT ck_sync_operation CHECK (operation IN ('UPSERT','DELETE')),
  CONSTRAINT ck_sync_state CHECK (state IN ('PENDING','RUNNING','DONE','FAILED')),
  CONSTRAINT ck_sync_retry CHECK (retry_count >= 0 AND target_version >= 1),
  INDEX idx_sync_pending (state,created_at,id)
);
