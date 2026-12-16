"""Gets the text out of a problem document (PDF, Word, TXT or MD), so the officer need not retype it."""
import io
import re
import zipfile
from xml.etree import ElementTree
from pypdf import PdfReader

WORD = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _docx(content: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        if archive.getinfo("word/document.xml").file_size > 20_000_000:
            raise ValueError("too large")
        root = ElementTree.fromstring(archive.read("word/document.xml"))
    return "\n".join("".join(t.text or "" for t in p.iter(WORD + "t")) for p in root.iter(WORD + "p"))


def text_of(filename: str, content: bytes) -> str:
    """The document's text. ValueError with a plain message when it cannot be read."""
    suffix = filename.lower().rsplit(".", 1)[-1]
    if suffix not in ("pdf", "docx", "txt", "md"):
        raise ValueError("Use a PDF, Word (.docx), TXT or MD file")
    try:
        if suffix == "pdf":
            text = "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(content)).pages)
        elif suffix == "docx":
            text = _docx(content)
        else:
            text = content.decode("utf-8-sig", errors="replace")
    except Exception:
        raise ValueError("This file could not be read. It may be damaged or password protected.")
    text = re.sub(r"\n\s*\n+", "\n", re.sub(r"[ \t]+", " ", text)).strip()
    if len(text) < 15:
        raise ValueError("No text found in this file. A scanned picture cannot be read.")
    return text
