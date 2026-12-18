"""SQLite storage (app_data/startupbridge.db). Every table has the same shape: id, parent, position and JSON data."""
import json
import sqlite3
import threading
import config

TABLES = ("problems", "cards", "slots", "startups", "documents", "results", "registry",
          "sellers", "products", "recognitions", "patent_checks", "accounts", "sessions")
_local = threading.local()


def _con() -> sqlite3.Connection:
    """One open connection per thread and per database file, reused for every call."""
    path = config.APP_DATA / "startupbridge.db"
    if getattr(_local, "path", None) != path:
        config.APP_DATA.mkdir(parents=True, exist_ok=True)
        _local.con = sqlite3.connect(path, timeout=20)
        _local.con.execute("PRAGMA journal_mode=WAL")
        for table in TABLES:
            _local.con.execute(f"CREATE TABLE IF NOT EXISTS {table} (id TEXT PRIMARY KEY, parent TEXT, position INTEGER, data TEXT)")
            _local.con.execute(f"CREATE INDEX IF NOT EXISTS {table}_parent ON {table}(parent)")
        _local.path = path
    return _local.con


def _run(sql: str, args: tuple = (), many: list | None = None) -> list:
    con = _con()
    rows = con.executemany(sql, many).fetchall() if many is not None else con.execute(sql, args).fetchall()
    con.commit()
    return rows


def get(table: str, key: str) -> dict | None:
    rows = _run(f"SELECT data FROM {table} WHERE id=?", (key,))
    return json.loads(rows[0][0]) if rows else None


def rows(table: str, parent: str | None = None) -> list[dict]:
    where, args = ("", ()) if parent is None else (" WHERE parent=?", (parent,))
    return [json.loads(r[0]) for r in _run(f"SELECT data FROM {table}{where} ORDER BY position, rowid", args)]


def put(table: str, key: str, data: dict, parent: str = "", position: int = 0):
    _run(f"INSERT INTO {table} VALUES (?,?,?,?) ON CONFLICT(id) DO UPDATE SET parent=excluded.parent, "
         "position=excluded.position, data=excluded.data", (key, parent, position, json.dumps(data)))


def put_many(table: str, parent: str, items: list[tuple[str, dict]]):
    _run(f"INSERT OR REPLACE INTO {table} VALUES (?,?,?,?)", many=[(k, parent, i, json.dumps(d)) for i, (k, d) in enumerate(items)])


def delete(table: str, key: str):
    _run(f"DELETE FROM {table} WHERE id=?", (key,))


def replace(table: str, parent: str, items: list[tuple[str, dict]]):
    """All rows of one parent are swapped for the new list, keeping its order."""
    _run(f"DELETE FROM {table} WHERE parent=?", (parent,))
    put_many(table, parent, items)
