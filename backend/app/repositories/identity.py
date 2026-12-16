"""SQL identities and persistent server-side sessions; no business fixtures here."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
import secrets

import pymysql

from ..core.errors import ApiError
from ..security.passwords import DUMMY_HASH, hash_password, verify_password


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def digest(value):
    return sha256(value.encode()).hexdigest()


class IdentityRepository:
    def __init__(self, database):
        self.database = database

    def initialize(self):
        sql = (Path(__file__).resolve().parents[1] / "sql/auth.sql").read_text(encoding="utf-8")
        with self.database.connection() as conn:
            with conn.cursor() as cursor:
                for statement in sql.split(";"):
                    if statement.strip():
                        cursor.execute(statement)
            conn.commit()

    def create_user(self, username, password, display_name, *, role="READER", eligible=True,
                    max_loans=5, loan_days=30):
        password_hash = hash_password(password)
        try:
            with self.database.transaction() as conn:
                with conn.cursor() as cursor:
                    cursor.execute("INSERT INTO users (username,password_hash,role,enabled) VALUES (%s,%s,%s,1)",
                                   (username.lower(), password_hash, role))
                    user_id = cursor.lastrowid
                    if role == "READER":
                        cursor.execute("INSERT INTO readers (user_id,display_name,eligible,max_loans,loan_days) VALUES (%s,%s,%s,%s,%s)",
                                       (user_id, display_name, eligible, max_loans, loan_days))
                    else:
                        # Admin display name uses username; no extra profile table.
                        display_name = username.lower()
            return self.user_by_id(user_id)
        except pymysql.IntegrityError as exc:
            if exc.args[0] == 1062:
                raise ApiError(409, "USERNAME_TAKEN", "该账号已存在") from None
            raise

    def user_by_id(self, user_id):
        with self.database.connection() as conn, conn.cursor() as cursor:
            cursor.execute("SELECT u.id,u.username,u.role,u.enabled,COALESCE(r.display_name,u.username) AS display_name,r.eligible,r.max_loans,r.loan_days FROM users u LEFT JOIN readers r ON r.user_id=u.id WHERE u.id=%s", (user_id,))
            return cursor.fetchone()

    def login(self, username, password, session_hours):
        with self.database.connection() as conn, conn.cursor() as cursor:
            cursor.execute("SELECT id,password_hash,enabled FROM users WHERE username=%s", (username.lower(),))
            row = cursor.fetchone()
        valid = verify_password(row["password_hash"] if row else DUMMY_HASH, password)
        if not row or not valid or not row["enabled"]:
            raise ApiError(401, "INVALID_CREDENTIALS", "账号或密码错误，或账号已停用")
        token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        with self.database.transaction() as conn, conn.cursor() as cursor:
            # Locking makes account-disable and session creation ordered.
            cursor.execute("SELECT enabled FROM users WHERE id=%s FOR UPDATE", (row["id"],))
            if not cursor.fetchone()["enabled"]:
                raise ApiError(401, "INVALID_CREDENTIALS", "账号或密码错误，或账号已停用")
            cursor.execute("DELETE FROM auth_sessions WHERE expires_at <= %s", (utcnow(),))
            cursor.execute("INSERT INTO auth_sessions (token_hash,user_id,csrf_token,expires_at) VALUES (%s,%s,%s,%s)",
                           (digest(token), row["id"], csrf, utcnow() + timedelta(hours=session_hours)))
        return token, {"user": self.user_by_id(row["id"]), "csrf_token": csrf}

    def session(self, token):
        if not token or len(token) > 128:
            return None
        with self.database.connection() as conn, conn.cursor() as cursor:
            cursor.execute("SELECT user_id,csrf_token,expires_at FROM auth_sessions WHERE token_hash=%s", (digest(token),))
            row = cursor.fetchone()
        if not row or row["expires_at"] <= utcnow():
            return None
        user = self.user_by_id(row["user_id"])
        if not user or not user["enabled"]:
            return None
        return {"user": user, "csrf_token": row["csrf_token"]}

    def logout(self, token):
        with self.database.transaction() as conn, conn.cursor() as cursor:
            cursor.execute("DELETE FROM auth_sessions WHERE token_hash=%s", (digest(token),))

    def readers(self, q, page, page_size):
        where, args = "u.role='READER'", []
        if q:
            where += " AND (u.username LIKE %s OR r.display_name LIKE %s)"
            args += [f"%{q}%", f"%{q}%"]
        with self.database.connection() as conn, conn.cursor() as cursor:
            cursor.execute(f"SELECT COUNT(*) AS total FROM users u JOIN readers r ON r.user_id=u.id WHERE {where}", args)
            total = cursor.fetchone()["total"]
            cursor.execute(f"SELECT u.id,u.username,u.role,u.enabled,r.display_name,r.eligible,r.max_loans,r.loan_days FROM users u JOIN readers r ON r.user_id=u.id WHERE {where} ORDER BY u.id LIMIT %s OFFSET %s", [*args, page_size, (page-1)*page_size])
            return {"items": cursor.fetchall(), "total": total, "page": page, "page_size": page_size}

    def patch_reader(self, user_id, values):
        if not values:
            raise ApiError(422, "INVALID_INPUT", "请至少提供一个修改字段")
        with self.database.transaction() as conn, conn.cursor() as cursor:
            cursor.execute("SELECT role FROM users WHERE id=%s FOR UPDATE", (user_id,))
            row = cursor.fetchone()
            if not row or row["role"] != "READER":
                raise ApiError(404, "READER_NOT_FOUND", "读者不存在")
            enabled = values.pop("enabled", None)
            if enabled is not None:
                cursor.execute("UPDATE users SET enabled=%s WHERE id=%s", (enabled, user_id))
                if not enabled:
                    cursor.execute("DELETE FROM auth_sessions WHERE user_id=%s", (user_id,))
            if values:
                allowed = {"display_name", "eligible", "max_loans", "loan_days"}
                if not set(values) <= allowed:
                    raise ValueError("Unexpected reader fields")
                cursor.execute("UPDATE readers SET " + ",".join(f"{key}=%s" for key in values) + " WHERE user_id=%s", [*values.values(), user_id])
        return self.user_by_id(user_id)
