"""Loads demo_data (5 problems, 20 startups) into the database and the document slots. demo_data is only read.
Run again to reset the demo:  python import_demo.py"""
import json
import cards as card_tools
import config
import data_loader as data
import db
import portal
import problems
import slots
import verify

VERSION = 2      # raise when the import changes, so old databases are imported again


def current() -> bool:
    return (db.get("registry", "demo:version") or {}).get("version") == VERSION


def run():
    for name in data.DOMAINS:
        source = data.load_problem(name)
        pid = f"demo-{name}"
        if db.get("problems", pid):
            problems.delete(pid)
        cards = [card_tools.from_problem_card(c) for c in source["cards"]]
        problem = {"id": pid, "title": f"{name.replace('_', ' ').capitalize()}: sample problem", "domain": name,
                   "department": source["department"], "text": source["posted_text"], "scale": source.get("scale", ""),
                   "budget_inr_3yr": source["budget_inr_3yr"], "patent_rule": "preferred", "deadline": "",
                   "created_at": "2026-01-01T00:00:00", "next_id": 1, "records_complete": True, "questions": [],
                   "engine": "sample", "engine_note": "", "status": "draft", "choice": None}
        problems.set_cards(problem, cards)
        problems.publish(problem)
        by_id = {c["id"]: c for c in db.rows("cards", pid)}
        for folder in sorted((config.DATA / "startups").iterdir()):
            sent = json.loads((folder / "submission.json").read_text(encoding="utf-8"))
            if sent["problem_id"] != source["problem_id"]:
                continue
            # Typed values go on the main document of each card, as a startup would type them on the portal.
            texts = {p.stem: data.pdf_text(str(p)) for p in (folder / "documents").glob("*.pdf")}
            fields = {s["key"]: {f["key"] for f in s["fields"]} for s in db.rows("slots", pid)}
            values = {}
            for cid, answer in sent["answers"].items():
                for key, value in answer["claimed_values"].items():
                    keys = slots.slot_keys(by_id[cid])
                    if value is None or isinstance(value, bool) or not any(key in fields.get(k, ()) for k in keys):
                        continue                  # only what the portal asks the startup to type
                    # On the document that states it; else on the card's main document.
                    home = next((k for k in keys if verify.found_in(texts.get(k, ""), str(value))), keys[0])
                    values.setdefault(home, {})[key] = str(value)
            startup = {"id": sent["startup_id"], "problem_id": pid, "company_name": sent["company_name"],
                       "details": {k: sent.get(k, "") for k, _ in portal.COMPANY_FIELDS},
                       "proposal": (folder / "proposal.txt").read_text(encoding="utf-8"), "cost": sent["cost_sheet"],
                       "values": values, "submitted": True, "created_at": problem["created_at"],
                       # The demo startups say which file proves which card; the checks keep using that.
                       "known": list(by_id), "links": {c: a["evidence_files"] for c, a in sent["answers"].items()},
                       "claims": {c: a["claim"] for c, a in sent["answers"].items()},
                       "claimed": {c: a["claimed_values"] for c, a in sent["answers"].items()}}
            portal.save(startup)
            for pdf in sorted((folder / "documents").glob("*.pdf")):
                portal.store(startup, pdf.stem, pdf.name, pdf.read_bytes())
    db.put("registry", "demo:version", {"version": VERSION}, "_meta")


if __name__ == "__main__":
    run()
    print("Demo data imported.")
