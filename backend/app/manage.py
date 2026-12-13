"""python -m backend.app.manage init-demo | serve [--demo] | export-openapi"""
import argparse
import json
import os
from pathlib import Path
import secrets

from .core.config import ROOT, Settings
from .core.database import Database
from .main import create_app
from .repositories.identity import IdentityRepository


def init_demo(settings):
    database = Database(settings)
    try:
        database.start()
        identities = IdentityRepository(database)
        identities.initialize()
        credentials = []
        for username, role, display in [("admin", "ADMIN", "管理员"), ("reader1", "READER", "演示读者一"), ("reader2", "READER", "演示读者二")]:
            with database.connection() as conn, conn.cursor() as cursor:
                cursor.execute("SELECT id FROM users WHERE username=%s", (username,))
                if cursor.fetchone():
                    print(f"Kept existing account: {username} (password unchanged)")
                    continue
            password = secrets.token_urlsafe(12)
            identities.create_user(username, password, display, role=role)
            credentials.append({"username": username, "password": password, "role": role})
        if credentials:
            destination = ROOT / "runtime/local-demo-accounts.json"
            destination.parent.mkdir(parents=True, exist_ok=True)
            # Merge only newly created accounts; never lose previously generated credentials.
            previous = json.loads(destination.read_text(encoding="utf-8")) if destination.exists() else []
            combined = {item["username"]: item for item in [*previous, *credentials]}
            destination.write_text(json.dumps(list(combined.values()), ensure_ascii=False, indent=2), encoding="utf-8")
            destination.chmod(0o600)
            print("Created accounts. Passwords saved locally to runtime/local-demo-accounts.json; do not upload.")
    finally:
        database.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["init-demo", "serve", "export-openapi"])
    parser.add_argument("--demo", action="store_true")
    args = parser.parse_args()
    if args.demo:
        os.environ["LIBRARY_INTEGRATION_MODE"] = "demo"
    settings = Settings.from_env()
    if args.command == "init-demo":
        init_demo(settings)
    elif args.command == "export-openapi":
        target = ROOT / "docs/openapi.json"
        target.write_text(json.dumps(create_app(settings).openapi(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("Exported docs/openapi.json")
    else:
        import uvicorn
        # One worker owns one embedded runtime. No --reload or competing app instances.
        uvicorn.run(create_app(settings), host="127.0.0.1", port=8766, proxy_headers=False)


if __name__ == "__main__":
    main()
