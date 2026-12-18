"""Builds the labelled test set: every demo document plus its correct facts.

The correct facts come from the generator's own "Label: value" lines in the ORIGINAL text (the generator
wrote them, so they are true by construction). Variants are made from the same text at test time, so
every style shares one set of answers.

    python -m eval.cases          writes demo_data/gold/reader_cases.jsonl
"""
import json
import re
import config
import data_loader as data
from eval import legacy

GOLD = config.DATA / "gold" / "reader_cases.jsonl"
NAME_LABELS = ("Tested for", "Conducted for", "Company", "About")


def is_self(issuer: str, company: str) -> bool:
    return "(fictional startup)" in issuer or company.lower() in issuer.lower()


def gold_facts(text: str, company: str) -> dict:
    issuer = data.field(text, "Issued by")
    issued_for = next((data.field(text, label) for label in NAME_LABELS if data.field(text, label)), "")
    when = legacy.doc_date(text)
    if issuer.startswith("Mock"):
        level = None                     # a copy of a registry page: checked against the registry, not graded
    elif legacy.lab_of(text):
        level = 3                        # lab number found in the accredited-lab registry, issuer matches
    elif issuer and not is_self(issuer, company) and issued_for.lower() == company.lower():
        level = 2                        # someone other than the startup, naming the startup, not in a registry
    else:
        level = 1                        # the startup's own document
    return {
        "issuer": issuer, "issued_for": issued_for, "date": when.isoformat() if when else "",
        "lab_no": data.field(text, "Lab accreditation no."), "model": data.field(text, "Model"),
        "data_region": data.field(text, "Data centre region"),
        "capacity_mah": legacy.battery(text, "capacity_mah"), "current_ma": legacy.battery(text, "current_ma"),
        "values": {m: v for m in legacy.PATTERNS if (v := legacy.number(text, m)) is not None},
        "level": level,
    }


def build() -> list[dict]:
    cases = []
    for folder in sorted((config.DATA / "startups").iterdir()):
        sub = json.loads((folder / "submission.json").read_text(encoding="utf-8"))
        company = sub["company_name"]
        for pdf in sorted((folder / "documents").glob("*.pdf")):
            text = data.pdf_text(str(pdf))
            if not text.strip():
                continue
            cases.append({"id": f"{folder.name}/{pdf.name}", "startup_id": folder.name, "company_name": company,
                          "incorporated": sub["incorporated"], "file": pdf.name, "text": text,
                          "gold": gold_facts(text, company)})
            if pdf.name == "datasheet.pdf":
                # W2 trap: the startup's own datasheet uploaded in the "client letter" slot.
                gold = gold_facts(text, company)
                cases.append({"id": f"{folder.name}/client_letter.pdf (own datasheet)", "startup_id": folder.name,
                              "company_name": company, "incorporated": sub["incorporated"],
                              "file": "client_letter.pdf", "text": text, "gold": {**gold, "level": 1}, "trap": True})
    return cases


if __name__ == "__main__":
    import records
    records.rows("labs")                 # make sure the mock registries are loaded
    found = build()
    GOLD.parent.mkdir(parents=True, exist_ok=True)
    GOLD.write_text("\n".join(json.dumps(c, ensure_ascii=False) for c in found) + "\n", encoding="utf-8")
    print(f"{len(found)} cases written to {GOLD}")
    print(re.sub(r"\s+", " ", json.dumps(found[0]["gold"]))[:300])
