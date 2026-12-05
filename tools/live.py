#!/usr/bin/env python3
"""Run Fifty Percent's stories live on GenLayer Studio: every transaction and every validator's vote recorded, one
contract and one thread per story (adapted from MAC Desk's tools/live.py).

    LIVE_KEY_DIR=/home/claude/ic-keys-fiftypercent /home/claude/live-venv/bin/python tools/live.py <name> [--stories f1,f2,...]

Each story has its own contract (Studio runs one contract's transactions one at a time, and a stalled queue stops one
story only) and its own payer, payee, authority and keeper accounts, so no account has two transactions in flight.
Each step follows what the validators actually decided; the expected outcome is recorded next to it.

Writes examples/live-studio-<name>.json. Fictional companies and persons; test GEN only.
"""
import json
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import studio as S  # noqa: E402
import stories as st  # noqa: E402
from make_pages import BASE  # noqa: E402
from studio import G, log, utc  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
args = sys.argv[1:]
NAME = args[0]


def opt(name, default=""):
    return args[args.index(name) + 1] if name in args else default


ORDER = opt("--stories", ",".join(st.ORDER)).split(",")
STAGGER = int(opt("--stagger", "25"))
WIN = {"funding": 15, "walk": 120, "appeal": 30, "hold": 40}
AMOUNT, BOND = G, G // 10
CODE_PATH = ROOT / "contracts" / "fifty_percent.py"
REC_PATH = ROOT / "examples" / f"live-studio-{NAME}.json"
REC = {"net": "studio", "name": NAME, "base": BASE, "windows": WIN, "amount_wei": str(AMOUNT), "bond_wei": str(BOND), "accounts": {}, "stories": {},
       "steps": [], "started": utc()}
LOCK = threading.Lock()
TAKEN = ("ACCEPTED", "FINALIZED")
NOT_TAKEN = ("UNDETERMINED", "LEADER_TIMEOUT", "VALIDATORS_TIMEOUT", "CANCELED")


def save():
    with LOCK:
        REC_PATH.parent.mkdir(parents=True, exist_ok=True)
        REC_PATH.write_text(json.dumps(REC, indent=1, default=str, ensure_ascii=False))


class Story:
    def __init__(self, key):
        self.k, self.s, self.i, self.addr = key, st.STORIES[key], None, None
        self.roles = {r: f"{key}-{r}" for r in ("payer", "payee", "authority", "keeper")}
        self.rec = {"story": key, "title": self.s["title"], "regime": self.s["regime"], "payee_id": self.s["payee"], "expect": self.s["expect"],
                    "expect_after": self.s.get("expect_after", ""), "after": self.s.get("after", []), "events": []}

    def note(self, what):
        log(f"[{self.k}] {what}")
        with LOCK:
            self.rec["events"].append({"at": utc(), "note": what})
        save()

    def step(self, role, fn, fargs, value=0, tries=4):
        """Send, and send again while the network has not taken it (no majority, a timeout, cancelled, or a send the gateway
        refused). Safe: the contract refuses a step that is no longer allowed (a second reading or screening of the same node, a
        second settlement), and a refused payment is credited back. open_case is never resent. Every attempt is recorded."""
        if fn == "open_case":
            tries = 1
        for attempt in range(tries):
            out, r = self._step(role, fn, fargs, value)
            if r.get("status") not in NOT_TAKEN + ("SEND_FAILED",) or attempt == tries - 1:
                return out, r
            log(f"[{self.k}]   not taken ({r.get('status')}); sending again in 20 s")
            time.sleep(20)

    def _step(self, role, fn, fargs, value=0):
        acct = self.roles[role]
        log(f"[{self.k}] {fn}{tuple(fargs) if fn != 'open_case' else '(terms)'} from {role}" + (f" value {value}" if value else ""))
        try:
            tx, r = S.send(acct, self.addr, fn, fargs, value)
        except Exception as e:
            tx, r = None, {"status": "SEND_FAILED", "error": str(e)[:300]}
        entry = {"story": self.k, "case": self.i, "contract": self.addr, "at": utc(), "from": REC["accounts"][acct], "role": role, "fn": fn,
                 "args": fargs, "value": str(value), "tx": tx, **{k: v for k, v in r.items() if k != "votes"}}
        if r.get("votes"):
            entry["votes"] = r["votes"]
        with LOCK:
            REC["steps"].append(entry)
        save()
        out = r.get("result") if isinstance(r.get("result"), dict) and r.get("status") in TAKEN else {}
        log(f"[{self.k}]   -> {r.get('status')} / {r.get('execution')} / {json.dumps(r.get('result'), default=str, ensure_ascii=False)[:240]}")
        return out, r

    def get(self):
        return S.view(self.addr, "get_case", [self.i])

    def wait_for(self, cond, what, seconds=1800, every=15):
        t0 = time.time()
        while time.time() - t0 < seconds:
            try:
                d = self.get()
                if cond(d):
                    return d
            except Exception as e:
                log(f"[{self.k}] view failed: {str(e)[:120]}")
            time.sleep(every)
        self.note(f"gave up waiting for {what}")
        return None

    def all_marked(self, d):
        return all(n["marked"] for n in d["nodes"].values() if n["state"] in ("READ", "SCREENED"))

    def wait_marks(self):
        t0 = time.time()
        d = self.wait_for(self.all_marked, "finality marks", seconds=900, every=30)
        if d is None:
            self.step("keeper", "remark", [self.i])
            d = self.wait_for(self.all_marked, "finality marks after remark", seconds=1200, every=30)
        if d is not None:
            self.note(f"finality marks in after {round(time.time() - t0)} s")
        return d

    def walk(self):
        fails = {}
        for _ in range(40):
            d = self.get()
            if d["state"] != "WALKING" or not d["to_walk"]:
                return d
            nid = d["to_walk"][0]
            fn = "expand" if nid.startswith("C-") else "screen"
            out, _r = self.step("keeper", fn, [self.i, nid])
            if out.get("kind") == "NONE" or not out:
                fails[nid] = fails.get(nid, 0) + 1
                if fails[nid] >= 3:
                    self.note(f"{nid}: no result after 3 attempts; stopping the walk")
                    return self.get()
                time.sleep(15)
        return self.get()

    def settle(self):
        for _ in range(30):
            out, r = self.step("keeper", "settle", [self.i])
            if out.get("ok"):
                return out
            err = json.dumps(r.get("result"), default=str)
            if "nothing to settle" in err:
                return None
            time.sleep(30 if "finalized" in err else 20)
        self.note("settle never succeeded")
        return None

    def withdraw_all(self):
        for role in ("payee", "payer"):
            have = int(S.view(self.addr, "credit_of", [REC["accounts"][self.roles[role]]]))
            if have > 0:
                self.step(role, "withdraw", [0])

    def run(self):
        try:
            self._run()
        except Exception as e:
            self.note(f"stopped: {e}")
        finally:
            try:
                if self.i is not None:
                    self.rec["final_case"] = self.get()
                    self.rec["assess"] = {r: S.view(self.addr, "assess", [self.i, r]) for r in ("US", "EU", "UK")}
                    self.rec["totals"] = S.view(self.addr, "totals", [])
                    self.rec["balance"] = str(S.balance(self.addr))
            except Exception as e:
                self.note(f"final views failed: {e}")
            save()

    def _run(self):
        code = CODE_PATH.read_text()
        tx, addr, r = S.deploy(self.roles["payer"], code, [REC["accounts"][self.roles["authority"]], st.EDITION])  # authority and current edition
        self.addr = addr
        self.rec.update({"contract": addr, "deploy_tx": tx, "deploy": {k: v for k, v in r.items() if k != "votes"}})
        with LOCK:
            REC["stories"][self.k] = self.rec
        save()
        log(f"[{self.k}] contract at {addr} ({r.get('status')} / {r.get('execution')})")
        if r.get("execution") != "SUCCESS":
            raise RuntimeError("deploy failed")
        terms = {"payee_id": self.s["payee"], "payee": REC["accounts"][self.roles["payee"]],
                 "regime": self.s["regime"], "amount_wei": str(AMOUNT), "appeal_bond_wei": str(BOND),
                 "on_indeterminate": "REFUND", "reference": f"Fifty Percent story {self.k}", "windows": dict(WIN)}
        out, r = self.step("payer", "open_case", [json.dumps(terms)])
        if not out.get("ok"):
            raise RuntimeError(f"open_case failed: {r}")
        self.i = out["case"]
        self.rec.update({"case": self.i, "terms": terms})
        out, r = self.step("payer", "fund", [self.i], value=AMOUNT)
        if out.get("state") != "WALKING":
            raise RuntimeError(f"funding not accepted: {r}")
        self.walk()
        self.wait_marks()
        s1 = self.settle() or {}
        self.rec["first_result"] = s1.get("result")
        expect = self.s["expect"][self.s["regime"]]
        self.note(f"settled {s1.get('result')} (expected {expect})")
        for a in self.s.get("after", []):
            if a["step"] == "license" and s1.get("result") == "BLOCKED":
                self.step("authority", "license", [self.i, a["ref"], a["release_to"]])
            elif a["step"] == "delist" and s1.get("result") == "BLOCKED":
                self.step("authority", "publish_edition", [a["edition"]])
                self.step("keeper", "rescreen", [self.i])
                self.walk()
                self.wait_marks()
                s2 = self.settle() or {}
                self.rec["second_result"] = s2.get("result")
                self.note(f"after the delisting: {s2.get('result')} (expected {self.s.get('expect_after')})")
            elif a["step"] == "appeal" and s1.get("result") == "INDETERMINATE":
                out, _r = self.step(a["by"], "appeal", [self.i, a["node"]], value=BOND)
                if not out.get("ok"):
                    self.note(f"appeal refused: {out}")
                    continue
                for _ in range(3):
                    out, _r = self.step("keeper", "review", [self.i])
                    if out.get("kind") == "REVIEWED":
                        break
                    time.sleep(20)
                self.walk()
                self.wait_marks()
                s2 = self.settle() or {}
                self.rec["second_result"] = s2.get("result")
                self.note(f"after the review: {s2.get('result')} (expected {self.s.get('expect_after')})")
        self.withdraw_all()


def main():
    roles = [f"{k}-{r}" for k in ORDER for r in ("payer", "payee", "authority", "keeper")]
    REC["accounts"] = S.make_accounts(f"fp-{NAME}", roles, fund=10)
    save()
    threads = []
    for k in ORDER:
        th = threading.Thread(target=Story(k).run, daemon=True)
        th.start()
        threads.append(th)
        time.sleep(STAGGER)
    for th in threads:
        th.join()
    REC["finished"] = utc()
    save()
    log(f"done: {REC_PATH}")


if __name__ == "__main__":
    main()
