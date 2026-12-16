"""One transaction/connection per operation; teammates share this factory."""
from contextlib import contextmanager

import pymysql
from pymysql.cursors import DictCursor

from .config import Settings


class Database:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.instance = None
        self.options = None

    def start(self):
        if self.settings.db_driver == "embedded":
            import pylibseekdb
            self.settings.data_dir.parent.mkdir(parents=True, exist_ok=True)
            self.instance = pylibseekdb.open(db_dir=str(self.settings.data_dir))
            self.options = self.instance.connection_options()
        else:
            self.options = {"host": self.settings.db_host, "port": self.settings.db_port,
                            "user": self.settings.db_user, "password": self.settings.db_password}
        with self.connection(database=False) as conn:
            with conn.cursor() as cursor:
                cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{self.settings.db_name}`")
            conn.commit()

    @contextmanager
    def connection(self, *, database=True):
        if self.options is None:
            raise RuntimeError("Database lifecycle has not started")
        conn = pymysql.connect(**self.options, database=self.settings.db_name if database else None,
                               charset="utf8mb4", cursorclass=DictCursor, autocommit=False,
                               connect_timeout=10, read_timeout=15, write_timeout=15,
                               init_command="SET time_zone = '+00:00'")
        try:
            yield conn
        except BaseException:
            conn.rollback()
            raise
        finally:
            conn.close()

    @contextmanager
    def transaction(self):
        with self.connection() as conn:
            conn.begin()
            yield conn
            conn.commit()

    def close(self):
        if self.instance is not None:
            self.instance.close()
            self.instance = None
        self.options = None
