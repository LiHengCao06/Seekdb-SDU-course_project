import secrets
from collections import defaultdict, deque
from threading import Lock
from time import monotonic

from fastapi import Depends, Header, Request, Security
from fastapi.security import APIKeyCookie

from ..core.errors import ApiError


def check_origin(request: Request):
    origin = request.headers.get("origin")
    expected = request.app.state.settings.public_origin.rstrip("/")
    if (origin is not None and origin != expected) or request.headers.get("sec-fetch-site") == "cross-site":
        raise ApiError(403, "ORIGIN_REJECTED", "请求来源不被允许")


session_cookie = APIKeyCookie(name="library_session", auto_error=False)


def current_session(request: Request, token: str | None = Security(session_cookie)):
    session = request.app.state.identities.session(token)
    if session is None:
        raise ApiError(401, "AUTH_REQUIRED", "请先登录，或重新登录已过期的会话")
    return session


def current_user(session=Depends(current_session)):
    """A/B can use Depends(current_user); returned id always comes from SQL session."""
    return session["user"]


def require_admin(user=Depends(current_user)):
    if user["role"] != "ADMIN":
        raise ApiError(403, "FORBIDDEN", "此操作需要管理员权限")
    return user


def require_reader(user=Depends(current_user)):
    if user["role"] != "READER":
        raise ApiError(403, "READER_REQUIRED", "请使用读者账号进行此操作")
    return user


def require_csrf(request: Request, session=Depends(current_session),
                 csrf_header: str | None = Header(default=None, alias="X-CSRF-Token")):
    check_origin(request)
    actual = csrf_header or ""
    if not secrets.compare_digest(actual, session["csrf_token"]):
        raise ApiError(403, "CSRF_REJECTED", "操作凭据无效，请刷新页面后重试")


class LoginLimiter:
    """Bounded, process-local throttle for local teaching deployment (not distributed)."""
    def __init__(self):
        self.failures = defaultdict(deque)
        self.lock = Lock()

    def check(self, key):
        with self.lock:
            now = monotonic()
            for candidate in list(self.failures):
                times = self.failures[candidate]
                while times and now - times[0] > 300:
                    times.popleft()
                if not times:
                    self.failures.pop(candidate, None)
            if len(self.failures.get(key, ())) >= 5:
                raise ApiError(429, "LOGIN_RATE_LIMIT", "登录失败次数过多，请五分钟后重试")

    def failed(self, key):
        with self.lock:
            if len(self.failures) >= 2048 and key not in self.failures:
                self.failures.pop(next(iter(self.failures)))
            self.failures[key].append(monotonic())

    def clear(self, key):
        with self.lock:
            self.failures.pop(key, None)
