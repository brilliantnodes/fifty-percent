#!/usr/bin/env python3
"""Write web/src/stories.json for the web app from tools/stories.py: each story's ownership graph (nodes with names and
levels, edges with the share as printed and control rights), the graph assess_graph() takes for each regime, the expected
outcomes, and the page URLs. Run: python3 tools/web_data.py"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stories as st  # noqa: E402
from make_pages import BASE, band_words, name_of  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def share_label(basis, data):
    if basis == "percent":
        return f"{data}%"
    if basis == "shares":
        a, b = int(data[0].replace(",", "")), int(data[1].replace(",", ""))
        pct = a * 100 / b
        return f"{pct:.2f}".rstrip("0").rstrip(".") + "%"
    if basis == "band":
        return band_words(*data)
    return "no shares"


def story(key):
    s = st.STORIES[key]
    levels, order, todo = {s["payee"]: 0}, [s["payee"]], [s["payee"]]
    while todo:
        k = todo.pop(0)
        c = s["companies"].get(k)
        if not c:
            continue
        for h in c["holders"]:
            if h[0] not in levels:
                levels[h[0]] = levels[k] + 1
                order.append(h[0])
                todo.append(h[0])
    nodes = []
    for k in order:
        n = {"id": k, "kind": "C" if k.startswith("C-") else "P", "level": levels[k], "name": name_of(k), "url": f"{BASE}/registry/{k}.html"}
        if k.startswith("P-"):
            p = st.PERSONS[k]
            n["latin"] = p["name"]
            n["lists"] = {r: st.listed_in(k, r, st.EDITION) for r in ("US", "EU", "UK")}
            n["role"] = p.get("role", "")
        nodes.append(n)
    edges = []
    for cid, c in s["companies"].items():
        for hid, basis, data, flags in c["holders"]:
            edges.append({"from": hid, "to": cid, "label": share_label(basis, data), "flags": list(flags), "range": basis == "band"})
    out = {"key": key, "title": s["title"], "summary": s["summary"], "regime": s["regime"], "payee": s["payee"], "payee_name": name_of(s["payee"]),
           "expect": s["expect"], "nodes": nodes, "edges": edges, "graphs": {r: st.ref_graph(s, r) for r in ("US", "EU", "UK")},
           "after": s.get("after", []), "expect_after": s.get("expect_after", "")}
    if key == "g1":
        out["graphs_after"] = {r: st.ref_graph(s, r, members=True) for r in ("US", "EU", "UK")}
        out["members_url"] = f"{BASE}/registry/{s['payee']}-members.html"
    if key == "t1":
        out["graphs_after"] = {r: st.ref_graph(s, r, st.EDITION2) for r in ("US", "EU", "UK")}
    from rules_ref import outcome  # noqa: E402
    # the outcome the recorded case should show at the end (after a review or a rescreen), per regime
    out["expect_final"] = {r: outcome(r, out["graphs_after"][r]) for r in ("US", "EU", "UK")} if "graphs_after" in out else dict(s["expect"])
    return out


def main():
    data = {"order": st.ORDER, "stories": {k: story(k) for k in st.ORDER}, "edition": st.EDITION, "edition2": st.EDITION2,
            "lists": {r: {e: f"{BASE}/lists/{r.lower()}-{e}.html" for e in (st.EDITION, st.EDITION2)} for r in ("US", "EU", "UK")}}
    (ROOT / "web" / "src" / "stories.json").write_text(json.dumps(data, indent=1, ensure_ascii=False))
    print("web/src/stories.json:", len(data["stories"]), "stories")


if __name__ == "__main__":
    main()
