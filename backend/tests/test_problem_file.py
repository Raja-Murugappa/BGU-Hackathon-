import io
import zipfile
from fastapi.testclient import TestClient
import main
from helpers import as_officer

client = TestClient(main.app)


def send(name, content):
    as_officer(client)
    return client.post("/api/problem-text", files={"file": (name, content)})


def docx(text):
    buffer = io.BytesIO()
    ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("word/document.xml", f'<w:document xmlns:w="{ns}"><w:body><w:p><w:r><w:t>{text}</w:t></w:r></w:p></w:body></w:document>')
    return buffer.getvalue()


def test_problem_documents_are_read():
    wanted = "Street lights in 30 wards fail often and nobody reports it."
    assert send("problem.txt", wanted.encode()).json() == {"text": wanted, "cut": False}
    assert send("problem.docx", docx(wanted)).json()["text"] == wanted


def test_unreadable_files_are_refused():
    assert send("photo.png", b"x").status_code == 400
    assert send("broken.pdf", b"not a pdf").status_code == 400
