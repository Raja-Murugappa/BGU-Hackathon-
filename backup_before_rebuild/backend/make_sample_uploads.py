"""Builds sample_uploads/<ID>/ folders (documents + application form) to try the upload screen.
demo_data is only read. Run: python make_sample_uploads.py"""
import shutil
import config
import data_loader as data
from agents.reader import application_form

out = config.ROOT / "sample_uploads"
for folder in sorted((config.DATA / "startups").iterdir()):
    startup = data.load_startup(folder.name)
    target = out / folder.name
    target.mkdir(parents=True, exist_ok=True)
    for pdf in (folder / "documents").glob("*.pdf"):
        shutil.copy(pdf, target / pdf.name)
    shutil.copy(folder / "proposal.txt", target / "proposal.txt")
    (target / "application_form.txt").write_text(application_form(startup), encoding="utf-8")
print(f"Wrote {out}")
