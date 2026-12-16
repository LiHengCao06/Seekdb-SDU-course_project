"""Run the reviewed schema, with opt-in fixtures for an empty demo database."""
import argparse
from pathlib import Path

from backend.app.core.config import Settings
from backend.app.core.database import Database

DIRECTORY = Path(__file__).resolve().parent


def statements(name):
    content = (DIRECTORY / name).read_text(encoding="utf-8")
    # The versioned files contain plain SQL, with no routines or quoted semicolons.
    sql = "\n".join(line for line in content.splitlines() if not line.lstrip().startswith("--"))
    return [statement.strip() for statement in sql.split(";") if statement.strip()]


def initialize(database, *, seed=False):
    with database.connection() as connection, connection.cursor() as cursor:
        for statement in statements("001_schema.sql"):
            cursor.execute(statement)
        connection.commit()
    if seed:
        with database.transaction() as connection, connection.cursor() as cursor:
            for statement in statements("002_seed.sql"):
                if statement not in {"START TRANSACTION", "COMMIT"}:
                    cursor.execute(statement)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", action="store_true", help="Insert fixtures into a fresh demo database")
    args = parser.parse_args()
    database = Database(Settings.from_env())
    try:
        database.start()
        initialize(database, seed=args.seed)
    finally:
        database.close()


if __name__ == "__main__":
    main()
