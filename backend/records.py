"""The mock government records. Copied once from demo_data CSVs into the database, then editable on the Admin page."""
import time
import pandas as pd
import config
import db

NAMES = ["companies", "dpiit", "gst", "patents", "licences", "labs", "blacklist", "udyam", "reference_prices"]


def columns(name: str) -> list[str]:
    return list(pd.read_csv(config.DATA / "registries" / f"{name}.csv", nrows=0).columns)


_cache: dict = {}


def rows(name: str) -> list[dict]:
    key = (str(config.APP_DATA), name)
    if key not in _cache:
        _cache[key] = _load(name)
    return _cache[key]


def _load(name: str) -> list[dict]:
    if name not in NAMES:
        raise KeyError(name)
    if not db.get("registry", f"seeded:{name}"):
        frame = pd.read_csv(config.DATA / "registries" / f"{name}.csv", dtype=str).fillna("")
        db.put_many("registry", name, [(f"{name}:{i:04d}", {**row, "_id": f"{name}:{i:04d}"})
                                       for i, row in enumerate(frame.to_dict("records"))])
        db.put("registry", f"seeded:{name}", {"done": True}, "_seeded")
    return db.rows("registry", name)


def add_missing(name: str, column: str, values: list[str]):
    """Rows added to a demo CSV after the database was made. Rows already there are left as they are."""
    have = {row.get(column) for row in rows(name)}
    for row in pd.read_csv(config.DATA / "registries" / f"{name}.csv", dtype=str).fillna("").to_dict("records"):
        if row[column] in values and row[column] not in have:
            save(name, row)


def save(name: str, values: dict, row_id: str = "") -> dict:
    rows(name)
    row_id = row_id or f"{name}:{time.time_ns()}"
    existing = db.get("registry", row_id)
    if existing is None and not row_id.startswith(name + ":"):
        raise KeyError(row_id)
    row = {**{c: str(values.get(c, "")).strip() for c in columns(name)}, "_id": row_id}
    db.put("registry", row_id, row, name, 9999)
    _cache.clear()
    return row


def remove(name: str, row_id: str):
    if not row_id.startswith(name + ":"):
        raise KeyError(row_id)
    db.delete("registry", row_id)
    _cache.clear()
