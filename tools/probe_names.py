#!/usr/bin/env python3
"""Run the frozen identity-evaluation pairs on GenLayer Studio's validators with contracts/probe_identity.py.

    LIVE_KEY_DIR=/home/claude/ic-keys-fiftypercent /home/claude/live-venv/bin/python tools/probe_names.py <name> [--contracts 6]

Checks examples/eval-freeze.json first (the pairs, the prompt and the renderers must hash as frozen). Each pair is one
transaction; a pair without consensus (UNDETERMINED or a timeout) is sent once more and both attempts are recorded.
Writes examples/name-eval-studio-<name>.json."""
import hashlib
import inspect
import json
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import name_pairs as NP  # noqa: E402
import studio as S  # noqa: E402
from studio import log, utc  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
args = sys.argv[1:]
NAME = args[0]
NC = int(args[args.index("--contracts") + 1]) if "--contracts" in args else 6
OUT = ROOT / "examples" / f"name-eval-studio-{NAME}.json"
LOCK = threading.Lock()


def check_freeze():
    f = json.loads((ROOT / "examples" / "eval-freeze.json").read_text())
    raw = (ROOT / "examples" / "name-pairs.json").read_text()
    src = (ROOT / "contracts" / "fifty_percent.py").read_text()
    a, b = src.index("def _screen_prompt("), src.index("def _none_screen(")
    ok = (hashlib.sha256(raw.encode()).hexdigest() == f["name_pairs_sha256"]
          and hashlib.sha256(src[a:b].encode()).hexdigest() == f["screen_prompt_and_verdict_sha256"]
          and hashlib.sha256((inspect.getsource(NP.person_text) + inspect.getsource(NP.list_text)).encode()).hexdigest() == f["renderers_sha256"])
    if not ok:
        sys.exit("the pairs, the prompt or the renderers changed since examples/eval-freeze.json: refusing to probe")
    return f


def main():
    freeze = check_freeze()
    pairs = json.loads((ROOT / "examples" / "name-pairs.json").read_text())
    code = (ROOT / "contracts" / "probe_identity.py").read_text()
    rec = {"name": NAME, "started": utc(), "freeze": freeze, "probe_sha256": hashlib.sha256(code.encode()).hexdigest(), "contracts": [], "rows": []}
    accts = S.make_accounts(f"fp-names-{NAME}", [f"p{i}" for i in range(NC)], fund=10)
    for i in range(NC):
        tx, addr, r = S.deploy(f"p{i}", code, [])
        log(f"probe {i} at {addr} ({r.get('status')})")
        rec["contracts"].append({"address": addr, "tx": tx, "by": accts[f"p{i}"]})

    def save():
        with LOCK:
            OUT.write_text(json.dumps(rec, indent=1, ensure_ascii=False))

    def worker(i):
        for p in pairs[i::NC]:
            for attempt in range(2):
                try:
                    tx, r = S.send(f"p{i}", rec["contracts"][i]["address"], "judge", [p["id"], NP.person_text(p), NP.list_text(p)])
                except Exception as e:
                    tx, r = None, {"status": "SEND_FAILED", "error": str(e)[:200]}
                row = {"pair": p["id"], "category": p["category"], "label": p["label"], "attempt": attempt + 1, "tx": tx, "status": r.get("status"),
                       "execution": r.get("execution"), "result": r.get("result"), "votes": r.get("votes") or {}, "at": utc()}
                with LOCK:
                    rec["rows"].append(row)
                save()
                got = (r.get("result") or {}).get("verdict") if isinstance(r.get("result"), dict) else None
                log(f"[p{i}] {p['id']} {p['category']} label {p['label']} -> {r.get('status')} {got}")
                if r.get("status") in ("ACCEPTED", "FINALIZED"):
                    break
                time.sleep(15)

    threads = [threading.Thread(target=worker, args=(i,), daemon=True) for i in range(NC)]
    for t in threads:
        t.start()
        time.sleep(10)
    for t in threads:
        t.join()
    rec["finished"] = utc()
    save()
    log(f"done: {OUT}")


if __name__ == "__main__":
    main()
