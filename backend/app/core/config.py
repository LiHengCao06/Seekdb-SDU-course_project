"""Local configuration; no credentials or machine paths are committed."""
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class Settings:
    db_driver: str = "embedded"
    data_dir: Path = field(default_factory=lambda: Path.home() / "seekdb-labs/library-core/database")
    db_name: str = "library"
    db_host: str = "127.0.0.1"
    db_port: int = 2881
    db_user: str = "root"
    db_password: str = field(default="", repr=False)
    public_origin: str = "http://127.0.0.1:8766"
    cookie_secure: bool = False
    session_hours: int = 8
    integration_mode: str = "unavailable"
    catalog_factory: str = ""
    loans_factory: str = ""
    search_factory: str = ""
    cookie_name: str = "library_session"

    def __post_init__(self):
        if not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]{0,47}", self.db_name):
            raise ValueError("LIBRARY_DB_NAME must be a simple SQL identifier")
        if self.db_driver not in {"embedded", "mysql"}:
            raise ValueError("Unsupported database driver")
        if self.db_driver == "embedded" and sys.platform != "linux":
            raise ValueError("Run embedded mode inside the D-drive Ubuntu WSL environment")
        if self.integration_mode not in {"demo", "unavailable", "plugins"}:
            raise ValueError("Invalid integration mode")
        if not 1 <= self.session_hours <= 168:
            raise ValueError("Session duration must be 1..168 hours")
        origin = urlparse(self.public_origin)
        if origin.scheme not in {"http", "https"} or not origin.hostname or origin.path or origin.query or origin.fragment or origin.username:
            raise ValueError("LIBRARY_PUBLIC_ORIGIN must be an http(s) origin without path or credentials")
        if self.public_origin.startswith("https://") and not self.cookie_secure:
            raise ValueError("HTTPS requires LIBRARY_COOKIE_SECURE=true")

    @classmethod
    def from_env(cls):
        load_dotenv(ROOT / ".env", override=False)
        values = {}
        for key in ("db_driver", "db_name", "db_host", "db_user", "db_password", "public_origin",
                    "integration_mode", "catalog_factory", "loans_factory", "search_factory"):
            value = os.getenv("LIBRARY_" + key.upper())
            if value is not None:
                values[key] = value
        for key in ("db_port", "session_hours"):
            if os.getenv("LIBRARY_" + key.upper()):
                values[key] = int(os.environ["LIBRARY_" + key.upper()])
        if os.getenv("LIBRARY_DATA_DIR"):
            values["data_dir"] = Path(os.environ["LIBRARY_DATA_DIR"]).expanduser().resolve()
        if "LIBRARY_COOKIE_SECURE" in os.environ:
            values["cookie_secure"] = os.environ["LIBRARY_COOKIE_SECURE"].lower() == "true"
        return cls(**values)
