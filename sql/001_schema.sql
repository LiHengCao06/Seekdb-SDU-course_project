-- 在已选定的空数据库执行。身份表与 backend/app/sql/auth.sql 保持一致。
CREATE TABLE IF NOT EXISTS users (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  username VARCHAR(64) COLLATE utf8mb4_bin NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  role VARCHAR(16) NOT NULL,
  enabled BOOLEAN NOT NULL DEFAULT TRUE,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT ck_users_role CHECK (role IN ('ADMIN','READER'))
);
CREATE TABLE IF NOT EXISTS readers (
  user_id BIGINT PRIMARY KEY,
  display_name VARCHAR(80) NOT NULL,
  eligible BOOLEAN NOT NULL DEFAULT TRUE,
  max_loans INT NOT NULL DEFAULT 5,
  loan_days INT NOT NULL DEFAULT 30,
  CONSTRAINT fk_readers_user FOREIGN KEY (user_id) REFERENCES users(id),
  CONSTRAINT ck_reader_limit CHECK (max_loans BETWEEN 1 AND 50),
  CONSTRAINT ck_reader_days CHECK (loan_days BETWEEN 1 AND 180)
);
CREATE TABLE IF NOT EXISTS auth_sessions (
  token_hash CHAR(64) PRIMARY KEY,
  user_id BIGINT NOT NULL,
  csrf_token VARCHAR(64) NOT NULL,
  expires_at DATETIME(6) NOT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_sessions_user FOREIGN KEY (user_id) REFERENCES users(id),
  INDEX idx_sessions_user (user_id),
  INDEX idx_sessions_expiry (expires_at)
);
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
