"""Uploaded files. Each document is stored under the name of its slot, never under the name the startup gave it.
Applications keep their files in uploads/<problem>/<application>/; companies and products in uploads/catalogue/<id>/."""
import shutil
from pathlib import Path
import config
import data_loader as data
import db

MAGIC = {b"%PDF": "pdf", b"\x89PNG": "png", b"\xff\xd8\xff": "jpg"}
MEDIA = {".pdf": "application/pdf", ".png": "image/png", ".jpg": "image/jpeg"}
NAMES = {"pdf": "PDF", "jpg": "JPG", "png": "PNG"}


def folder(owner: dict) -> Path:
    if owner.get("problem_id"):
        return config.APP_DATA / "uploads" / owner["problem_id"] / owner["id"]
    return config.APP_DATA / "uploads" / "catalogue" / owner["id"]


def kind(content: bytes, limit: int, allowed: tuple = ("pdf", "jpg", "png")) -> str:
    """The real file type, read from the first bytes. Anything else raises ValueError."""
    found = next((ext for magic, ext in MAGIC.items() if content.startswith(magic)), None)
    if found not in allowed:
        names = [NAMES[a] for a in allowed]
        raise ValueError(f"Upload a {', '.join(names[:-1])} or {names[-1]} file" if len(names) > 1 else f"Upload a {names[0]} file")
    if len(content) > limit:
        raise ValueError(f"The file is larger than {limit // (1024 * 1024)} MB")
    return found


def put(owner: dict, filename: str, content: bytes):
    """Writes one file into the owner's folder (photos use this directly)."""
    place = folder(owner)
    place.mkdir(parents=True, exist_ok=True)
    (place / filename).write_bytes(content)


def store(owner: dict, key: str, filename: str, content: bytes):
    """The document for one slot. A new upload replaces the old one."""
    place = folder(owner)
    place.mkdir(parents=True, exist_ok=True)
    for old in place.glob(f"{key}.*"):
        old.unlink()
    put(owner, filename, content)
    db.put("documents", f"{owner['id']}:{key}", {"slot": key, "filename": filename}, owner["id"])


def files(owner: dict) -> dict:
    """{slot: (filename, text)}. Pictures and scans have empty text."""
    out = {}
    for doc in db.rows("documents", owner["id"]):
        path = folder(owner) / doc["filename"]
        out[doc["slot"]] = (doc["filename"], data.pdf_text(str(path)) if path.suffix == ".pdf" else "")
    return out


def path(owner: dict, filename: str) -> Path:
    """A stored file. A name that points outside the owner's folder is refused."""
    base = folder(owner).resolve()
    found = (base / filename).resolve()
    if found.parent != base or not found.is_file():
        raise KeyError(filename)
    return found


def remove(owner: dict):
    db.replace("documents", owner["id"], [])
    shutil.rmtree(folder(owner), ignore_errors=True)
