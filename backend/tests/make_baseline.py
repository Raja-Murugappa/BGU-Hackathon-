"""Saves what the checks return today for the 5 sample problems, so the LangGraph version can be compared with it.
Run once from backend/:  .venv\\Scripts\\python tests\\make_baseline.py"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config

config.LLM_DISABLED = True
config.APP_DATA = Path(tempfile.mkdtemp(prefix="startupbridge-baseline-"))

import answer_key        # noqa: E402  (config must be set first)
import data_loader as data  # noqa: E402
import import_demo       # noqa: E402
from verify import check_problem  # noqa: E402

OUT = Path(__file__).parent / "baseline"


def main():
    import_demo.run()
    OUT.mkdir(exist_ok=True)
    for domain in data.DOMAINS:
        result = check_problem(f"demo-{domain}", False, answer_key.IDS[domain])
        (OUT / f"{domain}.json").write_text(json.dumps(result, indent=1, sort_keys=True, default=str), encoding="utf-8")
        print(domain, [r["startup_id"] for r in result["results"]])


if __name__ == "__main__":
    main()
