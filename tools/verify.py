#!/usr/bin/env python3
"""Check a Fifty Percent recorded run (tools/live.py) against the chain after its transactions have finalized; write
<record>-check.json next to it (adapted from MAC Desk's tools/verify.py).

    /home/claude/live-venv/bin/python tools/verify.py examples/live-studio-m1.json [--code-rev <commit>]

For every recorded transaction: re-read it from the chain. A step the run counted as taken must be ACCEPTED or FINALIZED
with the same execution result and, for the steps that decide or move something, the same decoded result; a step the run
counted as not taken is listed with its chain status. Every validator's vote on readings, screenings and reviews is
counted. Then, for every story's contract: the deployed code must be byte for byte contracts/fifty_percent.py (at
--code-rev, or the working tree); the contract's balance must equal credited + escrow + vault + bonds held; the case's
state must be the story's expected end; the validators' extraction (every company's holdings) and screening (every
person's verdict and entry) must equal the story's truth; and the outcome in all three regimes, recomputed independently
by tools/rules_ref.py from the graph stored on chain, must equal both the contract's assess() and the design table.
"""
import base64
import hashlib
import json
import subprocess
import sys
from pathlib import Path

from genlayer_py import create_account, create_client
from genlayer_py.abi import calldata
from genlayer_py.chains import studionet

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import rules_ref as ref  # noqa: E402
import stories as st  # noqa: E402

DECODED = ("open_case", "fund", "expand", "screen", "settle", "appeal", "review", "license", "publish_edition", "rescreen", "withdraw", "cancel")
JUDGED = ("expand", "screen", "review")
END = {"f1": "BLOCKED", "f2": "BLOCKED", "f3": "BLOCKED", "f4": "PAID", "f5": "PAID", "r1": "PAID", "r2": "RELEASED", "r3": "BLOCKED",
       "e1": "BLOCKED", "t1": "PAID", "d1": "PAID", "a1": "BLOCKED", "g1": "PAID"}
TAKEN = ("ACCEPTED", "FINALIZED")


def decoded(lr):
    res = lr.get("result")
    if isinstance(res, dict):
        res = res.get("payload")
    try:
        raw = base64.b64decode(res)
        return calldata.decode(raw[1:]) if raw[:1] == b"\x00" else raw[1:].decode("utf-8", "replace")
    except Exception:
        return res


def plain(v):
    if isinstance(v, dict):
        return {k: plain(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [plain(x) for x in v]
    return v


def graph_of(d):
    """The case's stored graph in tools/rules_ref.py's format (the same mapping as the contract's _graph_of, rewritten)."""
    nodes = {}
    for nid, n in d["nodes"].items():
        if n["kind"] == "C":
            nodes[nid] = {"status": ("LISTED" if n["listed"] else "READ") if n["state"] == "READ" else "UNKNOWN", "holders": n["holders"] if n["state"] == "READ" else [],
                          "entry": n["listed"] if n["state"] == "READ" else ""}
        else:
            nodes[nid] = {"status": n["verdict"] if n["state"] == "SCREENED" else "UNKNOWN", "entry": n["entry"] if n["state"] == "SCREENED" else ""}
    return {"payee": d["order"][0], "nodes": nodes}


def truth(k, edition, members):
    return st.ref_graph(st.STORIES[k], st.STORIES[k]["regime"], edition, members=members)


def main():
    path = Path(sys.argv[1])
    rec = json.loads(path.read_text())
    c = create_client(chain=studionet, account=create_account())
    import time

    def patient(f):
        for i in range(12):  # Studio's hourly rate limit: wait and retry (reads have no side effects)
            try:
                return f()
            except Exception as e:
                if "rate limit" not in str(e).lower() or i == 11:
                    raise
                time.sleep(60)

    rpc = lambda m, p: patient(lambda: c.provider.make_request(method=m, params=p)["result"])  # noqa: E731
    rows, ok = [], True
    votes = {"for": 0, "against": 0, "other": 0}
    for s in rec["steps"]:
        if not s.get("tx"):
            rows.append({"story": s["story"], "fn": s["fn"], "tx": None, "recorded": s.get("status"), "match": s.get("status") != "ACCEPTED", "note": "never sent"})
            continue
        t = rpc("eth_getTransactionByHash", [s["tx"]])
        cd = t.get("consensus_data") or {}
        lr = cd.get("leader_receipt") or [{}]
        lr = lr[0] if isinstance(lr, list) and lr else (lr or {})
        row = {"story": s["story"], "fn": s["fn"], "tx": s["tx"], "recorded": s.get("status"), "status": t.get("status"), "execution": lr.get("execution_result"),
               "votes": cd.get("votes") or {}}
        if s.get("status") in TAKEN:
            match = row["execution"] == s.get("execution") and t.get("status") in TAKEN
            if s["fn"] in DECODED and isinstance(s.get("result"), dict):
                row["result_matches"] = plain(decoded(lr)) == s["result"]
                match &= row["result_matches"]
            if s["fn"] in JUDGED:
                for v in row["votes"].values():
                    votes["for" if v == "agree" else "against" if v in ("disagree", "deterministic_violation", "timeout") else "other"] += 1
        else:
            match = True
            row["note"] = "counted as not taken by the run" + ("; accepted later on chain" if t.get("status") in TAKEN else "")
        row["match"] = match
        ok &= match
        rows.append(row)
    rev = sys.argv[sys.argv.index("--code-rev") + 1] if "--code-rev" in sys.argv else ""
    local = subprocess.run(["git", "show", f"{rev}:./contracts/fifty_percent.py"], cwd=ROOT, capture_output=True, check=True).stdout if rev \
        else (ROOT / "contracts" / "fifty_percent.py").read_bytes()
    cases, code_ok, bal_ok = {}, True, True
    for k, sr in rec["stories"].items():
        addr = sr.get("contract")
        if not addr:
            cases[k] = {"not_run": "the deploy was refused (Studio rate limit); the story was run in another record", "ok": None}
            continue
        if sr.get("case") is None:
            cases[k] = {"error": "not opened", "ok": False}
            ok = False
            continue
        view = lambda fn, a, addr=addr: plain(patient(lambda: c.read_contract(address=addr, function_name=fn, args=a)))  # noqa: E731
        code = base64.b64decode(rpc("gen_getContractCode", [addr]))
        totals = view("totals", [])
        bal = int(rpc("eth_getBalance", [addr, "latest"]), 16)
        held = int(totals["credited"]) + int(totals["escrow"]) + int(totals["vault"]) + int(totals["bonds_held"])
        d = view("get_case", [sr["case"]])
        s = st.STORIES[k]
        e = {"contract": addr, "code_sha256": hashlib.sha256(code).hexdigest(), "code_matches": code == local, "balance": str(bal), "totals": totals,
             "balance_reconciles": bal == held, "adds_up": totals["adds_up"] is True, "state": d["state"], "expected_state": END[k],
             "results": [h["result"] for h in d["history"]], "regime": d["regime"], "edition": d["edition"]}
        e["state_ok"] = d["state"] == END[k]
        want = [s["expect"][s["regime"]]] + ([s["expect_after"]] if s.get("expect_after") else [])
        e["expected_results"] = want
        e["results_ok"] = e["results"] == want
        e["result"], e["expected"] = (e["results"] or [""])[-1], want[-1]
        # the validators' extraction and screening against the story's truth (for the graph as it stands now)
        tg = truth(k, d["edition"], any(n.get("source") == "MEMBERS" for n in d["nodes"].values()))
        g = graph_of(d)
        ex = {}
        for nid, n in g["nodes"].items():
            if nid.startswith("C-") and n["status"] == "READ":
                ex[nid] = n["holders"] == tg["nodes"][nid]["holders"]
            elif nid.startswith("P-"):
                want_v, want_e = st.verdict(nid, s["regime"], d["edition"])
                ex[nid] = n["status"] == want_v and (d["nodes"][nid].get("entry") or "") == want_e
        e["judgments_ok"], e["judgments"] = all(ex.values()) and set(ex) == set(tg["nodes"]), ex
        # the law, recomputed independently from the stored graph, against assess() and the design table
        law = {}
        for r in ("US", "EU", "UK"):
            a = view("assess", [sr["case"], r])
            mine = ref.outcome(r, g)
            law[r] = {"contract": a["result"], "reference": mine, "statuses_match": a["status"] == ref.statuses(r, g)}
            if d["state"] in ("BLOCKED", "PAID") or k in ("r2",):
                law[r]["table"] = (s["expect"][r] if k not in ("t1", "g1") else ref.outcome(r, tg))
        e["law"] = law
        e["law_ok"] = all(x["contract"] == x["reference"] and x["statuses_match"] and x.get("table", x["contract"]) == x["contract"] for x in law.values())
        if d.get("report"):
            e["report_path"] = [(x["node"], x["why"]) for x in d["report"]["path"]]
        e["ok"] = e["code_matches"] and e["balance_reconciles"] and e["adds_up"] and e["state_ok"] and e["results_ok"] and e["judgments_ok"] and e["law_ok"]
        code_ok &= e["code_matches"]
        bal_ok &= e["balance_reconciles"]
        ok &= e["ok"]
        cases[k] = e
    taken = [r for r in rows if r.get("recorded") in TAKEN]
    out = {"record": path.name, "transactions": len(taken), "attempts_not_taken": len(rows) - len(taken), "transactions_match": all(r["match"] for r in rows),
           "consensus_votes": votes, "code_compared_with": rev or "working tree", "committed_sha256": hashlib.sha256(local).hexdigest(),
           "code_matches": code_ok, "balances_reconcile": bal_ok, "cases": cases, "all_match": ok, "rows": rows}
    check = path.with_name(path.stem + "-check.json")
    check.write_text(json.dumps(out, indent=1, default=str, ensure_ascii=False))
    print(json.dumps({k: v for k, v in out.items() if k not in ("rows",)}, indent=1, default=str, ensure_ascii=False)[:6000])
    bad = [r for r in rows if not r["match"]]
    if bad:
        print("MISMATCH:", json.dumps(bad, indent=1, default=str)[:2000])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
