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
