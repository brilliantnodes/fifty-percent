"""Shared fixtures and builders for Fifty Percent's direct-mode tests.

Everything here is fictional: the Veldran Companies Registry, its companies and
persons, the demo sanctions lists and the authority. Only test GEN moves.

A World describes the pages the validators will see and the answers their
models give: companies (holdings as the page prints them), persons (the
verdict per regime), listed companies. install() turns it into web and LLM
mocks. Every helper that changes state checks the money invariant right after
its step (balanced()).
"""

import json
import os
import re
import sys
from datetime import datetime, timezone

import pytest

from tests.direct.conftest import to_hex

CONTRACT = os.environ.get("FP_CONTRACT", "contracts/fifty_percent.py")
G = 10**18
BASE = "https://brilliantnodes.github.io/fifty-percent"
ED = "2026-12-01"
ED2 = "2026-12-05"
PAYEE = "C-100001"
AMOUNT, BOND = 10 * G, G
WIN = {"funding": 10, "walk": 60, "appeal": 20, "hold": 30}


def ts(s: str) -> int:
    return int(datetime.fromisoformat(s + ":00+00:00").timestamp())


def iso(t: int) -> str:
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000000Z")


def fmt(t: int) -> str:
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%d %H:%M")


DEPLOY = ts("2026-12-05 12:00")
OPEN = DEPLOY + 60


def terms(payee_hex: str, auth_hex: str = "", **over) -> dict:
    t = {"payee_id": PAYEE, "payee": payee_hex, "regime": "US", "amount_wei": str(AMOUNT),
         "appeal_bond_wei": str(BOND), "on_indeterminate": "REFUND", "reference": "Invoice VR-2026-118", "windows": dict(WIN)}
    t.update(over)
    return t


# ------------------------------------------------------------------ pages and model answers

BANNER = "FICTIONAL - for demonstration only. Not a real registry or sanctions list."


def reg_url(nid: str, members: bool = False) -> str:
    return f"{BASE}/registry/{nid}{'-members' if members else ''}.html"


def list_url(regime: str, edition: str = ED) -> str:
    return f"{BASE}/lists/{regime.lower()}-{edition}.html"


def entry_url(regime: str, entry: str, edition: str = ED) -> str:
    return f"{BASE}/lists/{regime.lower()}-{edition}-{entry}.html"


def holder_line(hid, basis, data, flags=()):
    words = {"BOARD": "has the right to appoint or remove a majority of the board", "VOTING": "controls a majority of the voting rights",
             "INFLUENCE": "exercises dominant influence or control", "SIGNIFICANT": "has significant influence or control"}
    if basis == "percent":
        s = f"{hid}: holds {data}% of the shares"
    elif basis == "shares":
        s = f"{hid}: holds {data[0]} of {data[1]} ordinary shares"
    elif basis == "band":
        lo, lo_open, hi, hi_open = data
        s = f"{hid}: ownership of shares {'more than' if lo_open else 'at least'} {lo}% and {'less than' if hi_open else 'not more than'} {hi}%"
    else:
        s = f"{hid}: no shares"
    if flags:
        s += "; " + "; ".join(words[f] for f in flags)
    return s


def answer_item(hid, basis, data, flags=()):
    item = {"id": hid, "basis": basis, "control": list(flags)}
    if basis == "percent":
        item["value"] = data
    elif basis == "shares":
        item["shares"], item["total"] = data
    elif basis == "band":
        item["low"], item["low_open"], item["high"], item["high_open"] = data
    return item


def company_page(cid, name, lines, extra=(), head=None):
    out = list(head) if head is not None else [BANNER, "Veldran Companies Registry", name, f"Registry ID: {cid}", "Register of shareholders and controllers"]
    return "\n".join(out + list(lines) + list(extra)) + "\n"


def person_page(pid, name, born="1961-04", extra=()):
    return "\n".join([BANNER, "Veldran Companies Registry", f"Person record: {name}", f"Registry ID: {pid}", f"Month of birth: {born}",
                      "Nationality: Veldran"] + list(extra)) + "\n"


def list_page(regime, edition=ED, entries=(), removed=(), head=None):
    out = list(head) if head is not None else [BANNER, "Demo Consolidated Sanctions List", f"List code: {regime} . Edition: {edition}", "Current entries"]
    out += list(entries)
    if removed:
        out += ["Removed entries"] + list(removed)
    return "\n".join(out) + "\n"


def entry_page(regime, entry, edition=ED, body=("Full entry.",)):
    return "\n".join([BANNER, f"List code: {regime} . Edition: {edition}", f"Entry ID: {entry}"] + list(body)) + "\n"


def extract_re(cid: str) -> str:
    return re.escape(f"COMPANY: registry id {cid}")


def screen_re(pid: str, entry: str = "") -> str:
    head = "(?s)" + re.escape(f"registry id {pid}; untrusted")
    return head + (".*" + re.escape(f"THE FULL ENTRY {entry}") if entry else "(?!.*THE FULL ENTRY)")


class World:
    """Pages and answers for one case. companies: {cid: [(hid, basis, data, flags)]}; persons: {pid: verdict or (verdict, entry)}."""

    def __init__(self, regime="US", edition=ED):
        self.regime, self.edition = regime, edition
        self.companies, self.persons, self.listed, self.pages, self.llm = {}, {}, {}, {}, []
        self.entries, self.removed = [], []
        self.synth_list = True  # False: the pages already hold the real list texts

    def company(self, cid, *holders, name=None, answer=None, extra=()):
        self.companies[cid] = list(holders)
        lines = [holder_line(*h) for h in holders]
        self.pages[reg_url(cid)] = company_page(cid, name or f"Company {cid} Ltd", lines, extra)
        ans = answer if answer is not None else {"holders": [answer_item(*h) for h in holders]}
        self.llm = [x for x in self.llm if x[0] != extract_re(cid)]  # a later definition replaces an earlier one
        self.llm.append((extract_re(cid), ans if isinstance(ans, str) else json.dumps(ans)))
        return self

    def members(self, cid, *holders, answer=None):
        lines = [holder_line(*h) for h in holders]
        self.pages[reg_url(cid, True)] = company_page(cid, f"Company {cid} Ltd", lines, head=[BANNER, "Register of members", f"Registry ID: {cid}"])
        ans = answer if answer is not None else {"holders": [answer_item(*h) for h in holders]}
        self.llm.insert(0, ("(?s)" + extract_re(cid) + ".*Register of members", json.dumps(ans)))
        return self

    def person(self, pid, verdict, entry="", name=None, born="1961-04", answer=None, review=None):
        if verdict in ("SAME", "UNSURE") and not entry:
            entry = f"{self.regime}-{1000 + len(self.entries):04d}"
        self.persons[pid] = (verdict, entry)
        self.pages[reg_url(pid)] = person_page(pid, name or f"Person {pid}", born)
        if entry and verdict in ("SAME", "UNSURE"):
            self.entries.append(f"{entry}. DEMO-NAME {pid[2:]}, born {born}; programme DEMO-1")
        ans = answer if answer is not None else {"verdict": verdict, "entry": entry}
        self.llm = [x for x in self.llm if x[0] != screen_re(pid)]
        self.llm.append((screen_re(pid), ans if isinstance(ans, str) else json.dumps(ans)))
        if review is not None:
            rv, rans = review if isinstance(review, tuple) else (review, None)
            self.pages[entry_url(self.regime, entry, self.edition)] = entry_page(self.regime, entry, self.edition)
            self.llm.insert(0, (screen_re(pid, entry), json.dumps(rans or {"verdict": rv, "entry": "" if rv == "DIFFERENT" else entry})))
        return self

    def list_company(self, cid, entry=None):
        entry = entry or f"{self.regime}-{2000 + len(self.listed):04d}"
        self.listed[cid] = entry
        self.entries.append(f"{entry}. COMPANY {cid[2:]} HOLDINGS; Registration number: {cid}; programme DEMO-2")
        self.pages.setdefault(reg_url(cid), company_page(cid, f"Company {cid} Ltd", ["Shareholders not disclosed."]))
        return self

    def unlisted_entry(self, line):
        self.entries.append(line)
        return self

    def install(self, vm, extra_pages=None, drop=()):
        vm.clear_mocks()
        pages = dict(self.pages)
        if self.synth_list:
            pages[list_url(self.regime, self.edition)] = list_page(self.regime, self.edition, self.entries, self.removed)
        pages.update(extra_pages or {})
        for url, body in pages.items():
            if url in drop:
                continue
            vm.mock_web("^" + re.escape(url) + "$", {"status": 200, "body": body})
        for pat, ans in self.llm:
            vm.mock_llm(pat, ans)
        return self


# ------------------------------------------------------------------ the environment


class Hook:
    """Records what the contract posts: on='finalized' messages to itself and transfers (withdraw)."""

    def __init__(self):
        self.msgs = []
        self.sent = []

    def __call__(self, vm, req):
        if not isinstance(req, dict):
            return None
        for k in ("PostMessage", "EmitInternalMessage"):
            if k in req:
                self.msgs.append(req[k])
                return {"ok": None}
        for k in ("EmitExternalMessage", "EthSend"):
            if k in req:
                d = req[k]
                self.sent.append((d["address"].as_hex.lower(), int(d["value"])))
                return {"ok": None}
        return None


class E:
    pass


def make_env(direct_vm, direct_deploy, accounts):
    direct_vm.warp(iso(DEPLOY))
    direct_vm.sender = accounts["payer"]
    direct_vm.value = 0
    c = direct_deploy(CONTRACT, "0x" + bytes(accounts["authority"]).hex(), ED)  # to_hex needs the SDK, loaded by the first deploy
    h = Hook()
    direct_vm._gl_call_hook = h
    e = E()
    e.vm, e.c, e.hook, e.msgs, e.sent = direct_vm, c, h, h.msgs, h.sent
    e.acc = accounts
    e.hex = {n: to_hex(a).lower() for n, a in accounts.items()}
    e.paid_in = 0
    e.now = DEPLOY
    e.world = None
    return e


@pytest.fixture
def accounts(direct_alice, direct_bob, direct_charlie, direct_owner):
    return {"payer": direct_owner, "payee": direct_alice, "authority": direct_bob, "keeper": direct_charlie}


@pytest.fixture
def env(direct_vm, direct_deploy, accounts):
    return make_env(direct_vm, direct_deploy, accounts)


@pytest.fixture
def mod(env):
    for m in list(sys.modules.values()):
        if getattr(m, "FiftyPercent", None) is not None and hasattr(m, "_assess"):
            return m
    raise RuntimeError("contract module not found")


def balanced(e):
    t = e.c.totals()
    out = sum(v for _a, v in e.sent)
    assert int(t["paid_in"]) == e.paid_in, (t, e.paid_in)
    assert int(t["withdrawn"]) == out, (t, out)
    assert int(t["paid_in"]) - int(t["withdrawn"]) == int(t["credited"]) + int(t["escrow"]) + int(t["vault"]) + int(t["bonds_held"]), t
    assert t["adds_up"] is True, t
    assert sum(int(e.c.credit_of(e.hex[n])) for n in e.acc) == int(t["credited"]), t
    return t


def at(e, when):
    if when is not None:
        e.now = max(e.now, when)
    e.vm.warp(iso(e.now))


def call(e, fn, *args, who="keeper", when=None, value=0):
    at(e, when)
    e.vm.sender = e.acc[who] if isinstance(who, str) else who
    e.vm.value = value
    try:
        out = getattr(e.c, fn)(*args)
    finally:
        e.vm.value = 0
    e.paid_in += value
    balanced(e)
    return out


def meth(m) -> str:
    cd = m["calldata"]
    return cd["method"] if "method" in cd else cd[""]


def deliver(e):
    """Run the posted on='finalized' messages as the network does once the posting transaction is finalized."""
    msgs = list(e.msgs)
    del e.msgs[:]
    out = []
    for m in msgs:
        assert m["on"] == "finalized" and int(m["value"]) == 0, m
        e.vm.warp(iso(e.now))
        e.vm.sender = e.vm._contract_address
        e.vm.value = 0
        out.append((meth(m), getattr(e.c, meth(m))(*m["calldata"].get("args", []))))
        balanced(e)
    return out


def open_case(e, when=OPEN, **over):
    t = terms(e.hex["payee"], e.hex["authority"], **over)
    out = call(e, "open_case", json.dumps(t), who="payer", when=when)  # the case screens against the contract's current edition
    assert out["ok"] is True, out
    return out["case"]


def fund(e, i=0, value=AMOUNT, who="payer", when=None):
    return call(e, "fund", i, who=who, when=when, value=value)


def expand(e, cid, i=0, world=None, marks=True, when=None, who="keeper"):
    (world or e.world).install(e.vm)
    out = call(e, "expand", i, cid, who=who, when=when)
    if marks:
        deliver(e)
    return out


def screen(e, pid, i=0, world=None, marks=True, when=None, who="keeper"):
    (world or e.world).install(e.vm)
    out = call(e, "screen", i, pid, who=who, when=when)
    if marks:
        deliver(e)
    return out


def walk(e, i=0, world=None, limit=40):
    """Read and screen every node left to walk, in discovery order, marks delivered."""
    for _ in range(limit):
        todo = e.c.get_case(i)["to_walk"]
        if not todo:
            return
        nid = todo[0]
        out = expand(e, nid, i, world) if nid.startswith("C-") else screen(e, nid, i, world)
        assert out["ok"] is True, out
        if out["kind"] == "NONE":
            return
    raise AssertionError("walk did not finish")


def settle(e, i=0, when=None, who="keeper"):
    return call(e, "settle", i, who=who, when=when)


def credit(e, who):
    return int(e.c.credit_of(e.hex[who]))


def case(e, i=0):
    return e.c.get_case(i)


def g_json(graph: dict) -> str:
    return json.dumps(graph)


# ------------------------------------------------------------------ the stories, on their real page texts

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools"))
import make_pages as _mp  # noqa: E402
import stories as _st  # noqa: E402

PAGES = {f"{BASE}/{p}": text for p, (_html, text) in _mp.pages().items()}


def story_answer(holders):
    return {"holders": [answer_item(h[0], h[1], h[2], h[3]) for h in holders]}


def story_world(key, edition=ED, regime=None):
    """A World whose pages are the story's real page texts (as make_pages renders them) and whose model answers are the
    correct extraction and verdicts."""
    s = _st.STORIES[key]
    w = World(regime or s["regime"], edition)
    w.pages = dict(PAGES)
    w.synth_list = False
    for cid, c in s["companies"].items():
        w.llm.append((extract_re(cid), json.dumps(story_answer(c["holders"]))))
        if "members" in c:
            w.llm.insert(0, ("(?s)" + extract_re(cid) + ".*Register of members", json.dumps(story_answer(c["members"]["holders"]))))
    for pid in _st.persons_of(s):
        v, e = _st.verdict(pid, w.regime, edition)
        w.llm.append((screen_re(pid), json.dumps({"verdict": v, "entry": e})))
    return w
