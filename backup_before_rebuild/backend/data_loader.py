"""Reads the demo data. Startup files are DATA only; nothing in them is ever executed or obeyed."""
import json
import os
import re
from functools import lru_cache
import pandas as pd
from pypdf import PdfReader
import config

DOMAINS = ["agriculture", "education", "public_safety", "transport", "health_care"]


@lru_cache
def registry(name: str) -> list[dict]:
    """One CSV "government record" table as a list of rows. Empty cells become ""."""
    frame = pd.read_csv(config.DATA / "registries" / f"{name}.csv", dtype=str).fillna("")
    return frame.to_dict("records")


def find(name: str, column: str, value) -> dict | None:
    return next((row for row in registry(name) if value and row[column] == value), None)


def load_problem(key: str) -> dict:
    if key not in DOMAINS:
        raise KeyError(key)
    return json.loads((config.DATA / "problems" / f"{key}.json").read_text(encoding="utf-8"))


def pdf_text(path: str) -> str:
    """Text of a PDF, without the "SAMPLE - FICTIONAL" watermark lines."""
    info = os.stat(path)
    return _pdf_text(path, info.st_mtime_ns, info.st_size)


@lru_cache(maxsize=256)
def _pdf_text(path: str, _modified: int, _size: int) -> str:
    """Cached until the file changes: an upload folder can be reused by a different startup."""
    try:
        text = "\n".join(page.extract_text() or "" for page in PdfReader(path).pages)
    except Exception:
        return ""                # an unreadable file proves nothing
    return "\n".join(line for line in text.splitlines() if "HACKATHON DEMO" not in line)


@lru_cache
def load_startup(startup_id: str) -> dict:
    folder = config.DATA / "startups" / startup_id
    data = json.loads((folder / "submission.json").read_text(encoding="utf-8"))
    data["proposal"] = (folder / "proposal.txt").read_text(encoding="utf-8")
    data["documents"] = {p.name: pdf_text(str(p)) for p in sorted((folder / "documents").glob("*.pdf"))}
    return data


def startup_ids(problem_id: str) -> list[str]:
    return [f.name for f in sorted((config.DATA / "startups").iterdir())
            if load_startup(f.name)["problem_id"] == problem_id]


def words(text: str, ignore: set[str]) -> set[str]:
    """The meaningful words of a text, for rough keyword matching."""
    return {w for w in re.findall(r"[a-z]{3,}", text.lower()) if w not in ignore}


def field(text: str, label: str) -> str:
    """Value of a "Label: value" line in a document."""
    match = re.search(rf"^{re.escape(label)}\s*:\s*(.+)$", text, re.MULTILINE)
    return match.group(1).strip() if match else ""


def quote(text: str, needle: str) -> str:
    """The line of a document that contains the needle, used as quoted evidence."""
    return next((line.strip() for line in text.splitlines() if needle.lower() in line.lower()), "")
