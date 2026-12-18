from contextlib import contextmanager

from flask import g

from extensions import config


class DatabaseUnavailable(Exception):
    pass


class Database:

    def _connect(self):
        try:
            import pyodbc
        except ImportError as exc:
            raise DatabaseUnavailable("pyodbc or the ODBC driver manager is not installed") from exc
        if not config.DB_CONNECTION_STRING:
            raise DatabaseUnavailable("DB_CONNECTION_STRING is not set")
        try:
            conn = pyodbc.connect(config.DB_CONNECTION_STRING, autocommit=False, timeout=config.DB_TIMEOUT_SECONDS)
        except pyodbc.Error as exc:
            raise DatabaseUnavailable(str(exc)) from exc
        conn.cursor().execute("SET XACT_ABORT ON; SET ANSI_NULLS ON; SET QUOTED_IDENTIFIER ON; SET IMPLICIT_TRANSACTIONS ON;")
        return conn

    @staticmethod
    def _rollback(conn) -> None:
        try:
            conn.rollback()
        except Exception:
            pass

    @property
    def conn(self):
        if "db_conn" not in g:
            g.db_conn = self._connect()
        return g.db_conn

    def close(self, _exc=None):
        conn = g.pop("db_conn", None)
        if conn is not None:
            try:
                self._rollback(conn)
            finally:
                conn.close()

    @staticmethod
    def _rows(cur):
        while cur.description is None:
            if not cur.nextset():
                return []
        cols = [c[0] for c in cur.description]
        if len(set(cols)) != len(cols):
            raise RuntimeError(f"A query returned the same column name twice: {sorted(c for c in cols if cols.count(c) > 1)}")
        return [dict(zip(cols, r)) for r in cur.fetchall()]

    def all(self, sql: str, *params):
        cur = self.conn.cursor()
        cur.execute(sql, *params)
        return self._rows(cur)

    def one(self, sql: str, *params):
        rows = self.all(sql, *params)
        return rows[0] if rows else None

    def scalar(self, sql: str, *params):
        cur = self.conn.cursor()
        cur.execute(sql, *params)
        while cur.description is None:
            if not cur.nextset():
                return None
        row = cur.fetchone()
        return row[0] if row else None

    def execute(self, sql: str, *params) -> int:
        cur = self.conn.cursor()
        cur.execute(sql, *params)
        return cur.rowcount

    def commit(self):
        self.conn.commit()

    @contextmanager
    def transaction(self):
        conn = self.conn
        try:
            yield self
            conn.commit()
        except Exception:
            self._rollback(conn)
            raise


db = Database()
