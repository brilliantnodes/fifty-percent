#!/usr/bin/env python3
"""An independent reference implementation of Fifty Percent's three ownership rules.

Written separately from contracts/fifty_percent.py to check it: Python's
fractions.Fraction instead of the contract's integer pairs; a bound is a
lexicographic pair (value, epsilon) instead of a value with an open flag; and a
push-based worklist (when a node becomes targeted, its holdings are added to
the running totals of the companies it holds) instead of the contract's
repeated passes. The direct tests compare the two on the FAQ 401 examples, the
boundary cases and seeded random graphs; tools/verify.py uses it to check the
recorded runs.

Graph format (the same as the contract's assess_graph):
    {"payee": "C-100001",
     "nodes": {"C-100001": {"status": "READ", "holders": [{"id", "lo", "lo_open", "hi", "hi_open", "flags"}]},
               "P-500001": {"status": "SAME"}, ...}}
Company statuses: READ, LISTED, UNKNOWN. Person statuses: SAME, DIFFERENT, UNSURE, UNKNOWN.
A holder that is not a node is UNKNOWN.
"""
from fractions import Fraction

HALF = (Fraction(1, 2), 0)


def _frac(s):
    n, d = s.split("/")
    return Fraction(int(n), int(d))


def _low(h):
    return (_frac(h["lo"]), 1 if h["lo_open"] else 0)  # open low bound: the share is just above the value


def _high(h):
    return (_frac(h["hi"]), -1 if h["hi_open"] else 0)  # open high bound: just below


def _add(a, b, low):
    e = (1 if (a[1] or b[1]) else 0) if low else (-1 if (a[1] or b[1]) else 0)
    return (a[0] + b[0], e)


def _passes(regime, bound):
    """bound compared lexicographically with (1/2, 0)."""
    if regime == "UK":
        return bound > HALF
    return bound >= HALF


def _norm(graph):
    nodes = {k: {"status": v["status"], "entry": v.get("entry", ""), "holders": list(v.get("holders", []))} for k, v in graph["nodes"].items()}
    nodes.setdefault(graph["payee"], {"status": "UNKNOWN", "holders": []})
    for v in list(nodes.values()):
        for h in v["holders"]:
            nodes.setdefault(h["id"], {"status": "UNKNOWN", "holders": []})
    return nodes


def _edges(nodes):
    """holder -> [(company, holding)] for read companies (self-holdings dropped)."""
    out = {}
    for cid, v in nodes.items():
        if v["status"] != "READ" or not cid.startswith("C-"):
            continue
        for h in v["holders"]:
            if h["id"] != cid:
                out.setdefault(h["id"], []).append((cid, h))
    return out


def _spread(regime, nodes, edges, seeds, low, owners=frozenset(), control=True):
    """Worklist: from the seeds (and the owners' own holdings), push holdings up to the companies held. Control flags count for
    the definite set only if they are BOARD, VOTING or INFLUENCE; SIGNIFICANT counts for the possible set."""
    zero = (Fraction(0), 0)
    counting = {"BOARD", "VOTING", "INFLUENCE"} | (set() if low else {"SIGNIFICANT"})
    totals, ctrl, done = {}, set(), set(seeds)
    work = list(seeds) + list(owners)
    seen_push = set()
    while work:
        x = work.pop()
        if x in seen_push:
            continue
        seen_push.add(x)
        for cid, h in edges.get(x, []):
            if cid in done or cid in owners:
                continue
            totals[cid] = _add(totals.get(cid, zero), _low(h) if low else _high(h), low)
            if control and set(h["flags"]) & counting:
                ctrl.add(cid)
            if _passes(regime, totals[cid]) or cid in ctrl:
                done.add(cid)
                work.append(cid)
    return done


def targeted(regime, graph, definite):
    nodes = _norm(graph)
    edges = _edges(nodes)
    if definite:
        seeds = {k for k, v in nodes.items() if v["status"] in ("SAME", "LISTED")}
    else:
        seeds = {k for k, v in nodes.items() if v["status"] in ("SAME", "UNSURE", "LISTED", "UNKNOWN")}
    if regime in ("US", "EU"):
        return _spread(regime, nodes, edges, seeds, definite, control=(regime == "EU"))
    # UK: a designated person is a list entry; registry records matching one entry are one person. Unknown nodes and UNSURE records
    # may be anyone's, and together may be one more person.
    unknown = {k for k in seeds if nodes[k]["status"] in ("UNKNOWN", "UNSURE")}  # an UNSURE record may match any entry
    persons = {}
    for k in seeds - unknown:
        persons.setdefault(nodes[k].get("entry") or k, set()).add(k)
    owner_sets = [frozenset(v | unknown) for v in persons.values()] + ([frozenset(unknown)] if unknown else [])
    out = set(seeds)
    for owners in owner_sets:
        out |= _spread("UK", nodes, edges, set(), definite, owners=owners, control=True)
    return out


def outcome(regime, graph):
    d = targeted(regime, graph, True)
    p = targeted(regime, graph, False)
    payee = graph["payee"]
    return "BLOCKED" if payee in d else ("CLEAR" if payee not in p else "INDETERMINATE")


def statuses(regime, graph):
    nodes = _norm(graph)
    d = targeted(regime, graph, True)
    p = targeted(regime, graph, False)
    return {k: ("TARGETED" if k in d else ("POSSIBLE" if k in p else "CLEAR")) for k in sorted(nodes)}


# ------------------------------------------------------------------ builders for tests and stories


def exact(hid, pct=None, num=None, den=None, flags=()):
    """A holding of an exact share: pct as a decimal string ('49.99') or num/den."""
    if pct is not None:
        f = Fraction(pct) / 100
    else:
        f = Fraction(num, den)
    s = f"{f.numerator}/{f.denominator}"
    return {"id": hid, "lo": s, "lo_open": False, "hi": s, "hi_open": False, "flags": sorted(flags)}


def band(hid, low, low_open, high, high_open, flags=()):
    lo, hi = Fraction(low) / 100, Fraction(high) / 100
    return {"id": hid, "lo": f"{lo.numerator}/{lo.denominator}", "lo_open": low_open, "hi": f"{hi.numerator}/{hi.denominator}",
            "hi_open": high_open, "flags": sorted(flags)}


def graph(payee, companies, persons, listed=(), unknown=()):
    """companies: {id: [holdings]}; persons: {id: status or (status, entry)}; listed: company ids on the list (or {id: entry});
    unknown: company ids not read."""
    nodes = {}
    for cid, hs in companies.items():
        nodes[cid] = {"status": "READ", "holders": hs}
    for cid in listed:
        nodes[cid] = {"status": "LISTED", "holders": [], **({"entry": listed[cid]} if isinstance(listed, dict) else {})}
    for cid in unknown:
        nodes[cid] = {"status": "UNKNOWN", "holders": []}
    for pid, st in persons.items():
        nodes[pid] = {"status": st[0], "entry": st[1]} if isinstance(st, tuple) else {"status": st}
    return {"payee": payee, "nodes": nodes}


# The five worked examples of OFAC FAQ 401 (X = P-900001 blocked; A, B, C companies; the payee is the last one named).
X, A, B, C = "P-900001", "C-900001", "C-900002", "C-900003"
FAQ401 = {
    1: graph(B, {A: [exact(X, "50")], B: [exact(A, "50")]}, {X: "SAME"}),
    2: graph(C, {A: [exact(X, "50")], B: [exact(X, "50")], C: [exact(A, "25"), exact(B, "25")]}, {X: "SAME"}),
    3: graph(B, {A: [exact(X, "50")], B: [exact(X, "10"), exact(A, "40")]}, {X: "SAME"}),
    4: graph(C, {A: [exact(X, "50")], B: [exact(X, "25")], C: [exact(A, "25"), exact(B, "25")]}, {X: "SAME"}),
    5: graph(C, {A: [exact(X, "25")], B: [exact(X, "25")], C: [exact(A, "50"), exact(B, "50")]}, {X: "SAME"}),
}
FAQ401_US = {1: "BLOCKED", 2: "BLOCKED", 3: "BLOCKED", 4: "CLEAR", 5: "CLEAR"}


if __name__ == "__main__":
    for k, g in FAQ401.items():
        print(k, {r: outcome(r, g) for r in ("US", "EU", "UK")}, "FAQ says", FAQ401_US[k])
