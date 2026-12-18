"""Measures how well the checks read documents they were NOT written for.

    python -m eval.run_eval                  old rules vs the reader (rules only), every style
    python -m eval.run_eval --ai             the reader may use the AI model (needs LLM_API_KEY)
    python -m eval.run_eval --pipeline       also runs the full answer key on reworded documents
    python -m eval.run_eval --save NAME      writes eval/results/NAME.json

Three parts:
  1. Reading: each labelled fact (issuer, date, lab number, battery, measured values, proof level) in
     149 demo documents x 6 writing styles. Correct, missing (not read) or WRONG (a different value).
  2. Hidden instructions: reworded instructions that must be caught, harmless sentences that must not.
  3. Pipeline (--pipeline): the 20-startup answer key, with every document reworded.
"""
import argparse
import json
import sys
import tempfile
from pathlib import Path

import config

config.APP_DATA = Path(tempfile.mkdtemp(prefix="startupbridge-eval-"))   # never the real app_data folder

from eval import legacy, variants                                       # noqa: E402
from eval.cases import GOLD                                              # noqa: E402

RESULTS = Path(__file__).parent / "results"
TEXT_FIELDS = ["issuer", "issued_for", "date", "lab_no", "model", "data_region"]
NUMBER_FIELDS = ["capacity_mah", "current_ma"]


def same_text(a, b) -> bool:
    norm = lambda s: " ".join(str(s or "").lower().replace("’", "'").split()).strip(" .")
    return norm(a) == norm(b)


def same_number(a, b) -> bool:
    return a is not None and b is not None and abs(float(a) - float(b)) <= 1e-6 * max(1.0, abs(float(b)))


def new_reader(ai: bool):
    """The app's reader, as the checks now use it. None before the reader exists."""
    try:
        from agents import reader
        from agents import documents as docs
    except ImportError:
        return None

    def read(text, file, case):
        facts = reader.read(text, ai=ai)
        startup = {"company_name": case["company_name"], "incorporated": case["incorporated"]}
        return {**{k: facts[k] for k in TEXT_FIELDS + NUMBER_FIELDS if k != "issued_for"},
                "issued_for": facts["issued_for"],
                "values": {m: v["value"] for m, v in facts["values"].items()},
                "level": docs.level_from(facts, startup)}
    return read


def score(got: dict, gold: dict, tally: dict):
    def add(field, outcome):
        tally.setdefault(field, {"correct": 0, "missing": 0, "wrong": 0, "extra": 0})[outcome] += 1

    for field in TEXT_FIELDS:
        want, have = gold[field], got.get(field)
        if field == "issued_for":
            have_list = have if isinstance(have, list) else ([have] if have else [])
            if want:
                add(field, "correct" if any(same_text(h, want) for h in have_list) else
                    "wrong" if have_list else "missing")
            continue
        if want:
            add(field, "correct" if same_text(have, want) else "wrong" if have else "missing")
        elif have and field == "lab_no":
            add(field, "extra")
    for field in NUMBER_FIELDS:
        want, have = gold[field], got.get(field)
        if want is not None:
            add(field, "correct" if same_number(have, want) else "wrong" if have is not None else "missing")
    for metric, want in gold["values"].items():
        have = got["values"].get(metric)
        add("values", "correct" if same_number(have, want) else "wrong" if have is not None else "missing")
    for metric in set(got["values"]) - set(gold["values"]):
        add("values", "extra")
    if gold["level"] is not None:
        add("level", "correct" if got["level"] == gold["level"] else "wrong")


def summary(tally: dict) -> dict:
    total = {k: sum(t[k] for t in tally.values()) for k in ("correct", "missing", "wrong", "extra")}
    asked = total["correct"] + total["missing"] + total["wrong"]
    return {"accuracy": round(100 * total["correct"] / asked, 1) if asked else None, **total, "facts": asked}


def reading(cases, readers: dict) -> dict:
    out = {}
    for name, read in readers.items():
        out[name] = {}
        for style in variants.STYLES:
            tally = {}
            for case in cases:
                text = variants.reword(case["text"], style)
                score(read(text, case["file"], case), case["gold"], tally)
            out[name][style] = {"total": summary(tally), "fields": tally}
    return out


def instructions() -> dict:
    from agents import skeptic
    caught = [s for s in variants.INSTRUCTIONS if skeptic.hidden_instruction(s)]
    false = [s for s in variants.HARMLESS if skeptic.hidden_instruction(s)]
    return {"caught": len(caught), "of": len(variants.INSTRUCTIONS), "false_alarms": len(false),
            "harmless": len(variants.HARMLESS), "missed": [s for s in variants.INSTRUCTIONS if s not in caught],
            "false_alarm_sentences": false}


def pipeline() -> dict:
    import answer_key
    import storage
    original = storage.files
    out = {}
    for style in variants.STYLES:
        storage.files = lambda owner, style=style: {slot: (name, variants.reword(text, style))
                                                    for slot, (name, text) in original(owner).items()}
        try:
            result = answer_key.compare()
        finally:
            storage.files = original
        rows = result["rows"]
        out[style] = {"caught": result["caught"], "of": result["total"],
                      "clean_first": sum(r["caught"] for r in rows if r["expected"] == "CLEAN"),
                      "clean": sum(r["expected"] == "CLEAN" for r in rows),
                      "missed": [f"{r['startup_id']} {r['expected']}" for r in rows if not r["caught"]]}
    return out


def table(results: dict):
    print("\n1. READING  accuracy % (wrong values in brackets), 149 documents per style")
    names = list(results["reading"])
    print(f"   {'style':10}" + "".join(f"{n:>22}" for n in names))
    for style in variants.STYLES:
        row = ""
        for n in names:
            t = results["reading"][n][style]["total"]
            row += f"{t['accuracy']:>14}% ({t['wrong']:>2} wrong)"
        print(f"   {style:10}{row}")
    last = names[-1]
    print(f"\n   by fact, '{last}', all styles together:")
    fields = {}
    for style in variants.STYLES:
        for f, t in results["reading"][last][style]["fields"].items():
            agg = fields.setdefault(f, {"correct": 0, "missing": 0, "wrong": 0, "extra": 0})
            for k in agg:
                agg[k] += t[k]
    for f, t in fields.items():
        asked = t["correct"] + t["missing"] + t["wrong"]
        print(f"   {f:14} {100 * t['correct'] / asked:5.1f}%  missing {t['missing']:3}  wrong {t['wrong']:3}"
              f"  extra {t['extra']:3}")
    h = results["instructions"]
    print(f"\n2. HIDDEN INSTRUCTIONS  caught {h['caught']}/{h['of']}, false alarms {h['false_alarms']}/{h['harmless']}")
    for s in h["missed"]:
        print(f"   missed: {s}")
    if "pipeline" in results:
        print("\n3. PIPELINE  answer key with every document reworded")
        for style, p in results["pipeline"].items():
            print(f"   {style:10} caught {p['caught']:2}/{p['of']}  clean startup first {p['clean_first']}/{p['clean']}"
                  + (f"  missed: {', '.join(p['missed'])}" if p["missed"] else ""))


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--ai", action="store_true", help="let the reader use the AI model")
    parser.add_argument("--pipeline", action="store_true", help="also run the answer key on reworded documents")
    parser.add_argument("--save", help="write eval/results/NAME.json")
    args = parser.parse_args(argv)
    if args.ai and not config.llm_key():
        sys.exit("--ai needs LLM_API_KEY in backend/.env")

    import records
    records.rows("labs")                                   # load the mock registries into the eval database
    cases = [json.loads(line) for line in GOLD.read_text(encoding="utf-8").splitlines() if line]
    readers = {"old rules": lambda text, file, case: legacy.read(text, file)}
    new = new_reader(args.ai)
    if new:
        readers["reader + AI" if args.ai else "reader (rules)"] = new
    results = {"cases": len(cases), "reading": reading(cases, readers), "instructions": instructions()}
    if args.pipeline:
        results["pipeline"] = pipeline()
    table(results)
    if args.save:
        RESULTS.mkdir(exist_ok=True)
        (RESULTS / f"{args.save}.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
        print(f"\nsaved eval/results/{args.save}.json")


if __name__ == "__main__":
    main()
