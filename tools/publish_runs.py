#!/usr/bin/env python3
"""Publish recorded Studio runs for the web app: docs/runs/index.json, one file per story with its steps (transaction,
status, result, validator votes), and the run's check file.

    python3 tools/publish_runs.py examples/live-studio-m1.json [more records ...]

A story recorded in several runs is taken from the last record given."""
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "runs"


def votes(v):
    vals = list((v or {}).values())
    voted = [x for x in vals if x != "idle"]
    return {"agree": sum(1 for x in voted if x == "agree"), "total": len(voted)}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    index = {"runs": [], "stories": {}}
    for arg in sys.argv[1:]:
        p = ROOT / arg if not arg.startswith("/") else Path(arg)
        rec = json.loads(p.read_text())
        chk_p = p.with_name(p.stem + "-check.json")
        chk = json.loads(chk_p.read_text()) if chk_p.exists() else None
        if chk:
            shutil.copy(chk_p, OUT / chk_p.name)
        run = {"title": f"Run {rec['name']} on GenLayer Studio ({rec['started'][:16]} UTC)", "record": p.name, "check": chk_p.name if chk else "", "cases": {}}
        for k, sr in rec["stories"].items():
            if not sr.get("contract"):
                continue  # never deployed in this record (run in another one)
            steps = [{"fn": x["fn"], "args": x["args"] if x["fn"] != "open_case" else ["(terms)"], "tx": x.get("tx"), "status": x.get("status"),
                      "taken": x.get("status") in ("ACCEPTED", "FINALIZED"), "result": x.get("result") if isinstance(x.get("result"), dict) else {"error": str(x.get("result"))[:200]},
                      "votes": votes(x.get("votes")), "at": x.get("at")} for x in rec["steps"] if x["story"] == k]
            f = f"{rec['name']}-{k}.json"
            (OUT / f).write_text(json.dumps({"story": k, "run": rec["name"], "contract": sr.get("contract"), "case": sr.get("case"), "steps": steps}, indent=1, ensure_ascii=False))
            index["stories"][k] = f
            c = (chk or {}).get("cases", {}).get(k, {})
            run["cases"][k] = {"state": c.get("state", (sr.get("final_case") or {}).get("state", "")), "result": c.get("result", ""), "expected": c.get("expected", ""),
                               "ok": c.get("ok", False), "contract": sr.get("contract"), "case": sr.get("case")}
        index["runs"].append(run)
    (OUT / "index.json").write_text(json.dumps(index, indent=1))
    print(f"docs/runs: {len(index['stories'])} stories from {len(index['runs'])} runs")


if __name__ == "__main__":
    main()
