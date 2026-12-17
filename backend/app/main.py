from contextlib import asynccontextmanager
import logging
from uuid import uuid4
from urllib.parse import urlparse

import pymysql
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.exceptions import HTTPException

from .api import auth, portal, readers, books, loans, stats
from .core.config import ROOT, Settings
from .core.database import Database
from .core.errors import ApiError, api_error_handler, error_response, validation_error_handler
from .integrations.registry import Integrations
from .repositories.identity import IdentityRepository
from .security.dependencies import LoginLimiter
from .schemas import ErrorEnvelope, HealthView, SystemView


def create_app(settings: Settings | None = None):
    settings = settings or Settings.from_env()

    @asynccontextmanager
    async def lifespan(app):
        db = Database(settings)
        app.state.settings = settings
        app.state.database = db
        try:
            db.start()
            identities = IdentityRepository(db)
            identities.initialize()
            app.state.identities = identities
            app.state.login_limiter = LoginLimiter()
            integrations = Integrations(db, settings, identities)
            app.state.integrations = integrations
            try:
                yield
            finally:
                integrations.close()
        finally:
            db.close()

    app = FastAPI(title="学院图书室 · 核心接口", version="1.0.0", lifespan=lifespan,
                  responses={code: {"model": ErrorEnvelope} for code in (400, 401, 403, 404, 409, 422, 429, 500, 503)})
    hosts = {"127.0.0.1", "localhost", "testserver", urlparse(settings.public_origin).hostname}
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=sorted(h for h in hosts if h))

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        request.state.request_id = uuid4().hex
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "same-origin"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        if request.url.path == "/":
            response.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self'; script-src 'self'; img-src 'self' data:; base-uri 'self'; frame-ancestors 'none'"
        return response

    app.add_exception_handler(ApiError, api_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)

    @app.exception_handler(HTTPException)
    async def http_error(request, exc):
        return error_response(request, exc.status_code, "HTTP_ERROR",
                              "接口不存在" if exc.status_code == 404 else "请求不被支持")

    @app.exception_handler(pymysql.Error)
    async def database_error(request, exc):
        logging.getLogger("library").error("SQL operation failed request=%s", request.state.request_id)
        return error_response(request, 503, "DATABASE_UNAVAILABLE", "数据服务暂不可用，请稍后重试")

    @app.exception_handler(Exception)
    async def internal_error(request, exc):
        logging.getLogger("library").exception("Request failed id=%s", request.state.request_id)
        return error_response(request, 500, "INTERNAL_ERROR", "操作失败，请稍后重试")

    @app.get("/api/health", response_model=HealthView, tags=["system"])
    def health():
        return {"status": "ok", "version": "1.0.0"}

    @app.get("/api/system", response_model=SystemView, tags=["system"])
    def system(request: Request):
        labels = request.app.state.integrations.labels
        return {"identity_storage": "seekdb-sql", "components": labels,
                "demo": "demo" in labels.values(), "contract_version": "1.0"}

    app.include_router(auth.router)
    app.include_router(readers.router)
    app.include_router(portal.router)
    for router in (books.router, loans.router, stats.router):
        app.include_router(router)
    app.mount("/assets", StaticFiles(directory=ROOT / "frontend"), name="assets")

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(ROOT / "frontend/reader/index.html")

    return app
