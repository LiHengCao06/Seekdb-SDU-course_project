"""Run the A read-side acceptance demo on a disposable, local SeekDB."""
import json
from pathlib import Path
import secrets
from tempfile import TemporaryDirectory

import uvicorn

from backend.app.api import loans, stats
from backend.app.core.config import ROOT, Settings
from backend.app.core.database import Database
from backend.app.main import create_app
from backend.app.repositories.identity import IdentityRepository
from sql.init_library import initialize


def main():
    local = ROOT / "runtime"
    local.mkdir(exist_ok=True)
    credentials = local / "loan-preview.json"
    with TemporaryDirectory(prefix="loan-preview-") as directory:
        settings = Settings(data_dir=Path(directory) / "database",
                            public_origin="http://127.0.0.1:8767")
        database = Database(settings)
        password = secrets.token_urlsafe(16)
        try:
            database.start()
            initialize(database, seed=True)
            IdentityRepository(database).create_user("preview", password, "管理员", role="ADMIN")
        finally:
            database.close()
        app = create_app(settings)
        app.include_router(loans.router)
        app.include_router(stats.router)
        with credentials.open("x", encoding="utf-8") as stream:
            json.dump({"username": "preview", "password": password}, stream)
        try:
            print("临时账号见 runtime/loan-preview.json，登录后访问 "
                  "http://127.0.0.1:8767/assets/admin/loans/index.html", flush=True)
            uvicorn.run(app, host="127.0.0.1", port=8767, proxy_headers=False)
        finally:
            credentials.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
