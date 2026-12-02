"""Queries against the TEST database. Always pass values as params, never build SQL with strings."""

import os

import pymysql
import pymysql.cursors


class DbClient:
    """MySQL client. For Oracle, swap pymysql for the oracledb package and keep these method names."""

    def _connect(self):
        return pymysql.connect(
            host=os.getenv("DB_HOST"),
            port=int(os.getenv("DB_PORT", "3306")),
            user=os.getenv("DB_USER"),
            password=os.getenv("DB_PASSWORD"),
            database=os.getenv("DB_NAME"),
            cursorclass=pymysql.cursors.DictCursor,
        )

    def query(self, sql: str, params: tuple | list = ()) -> list[dict]:
        """Run a SELECT and return rows as dicts. The connection is always closed."""
        conn = self._connect()
        try:
            with conn.cursor() as cur:
                cur.execute(sql, params)
                return list(cur.fetchall())
        finally:
            conn.close()

    def query_one(self, sql: str, params: tuple | list = ()) -> dict | None:
        rows = self.query(sql, params)
        return rows[0] if rows else None
