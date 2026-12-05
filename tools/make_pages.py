#!/usr/bin/env python3
"""Write the fictional registry and sanctions-list pages of every story as static pages.

  docs/registry/<C-id>.html            a company's summary page (three formats: persons with significant control,
                                       share register extract, annual return)
  docs/registry/<C-id>-members.html    a company's full register of members (the range story)
  docs/registry/<P-id>.html            a person's registry record (Latin, Cyrillic or Arabic script)
  docs/lists/<us|eu|uk>-<edition>.html the demo sanctions lists (current and removed entries)
  docs/lists/<us|eu|uk>-<edition>-<entry>.html   one full entry (read by a review)
  docs/registry/index.html, docs/lists/index.html  indexes for people

Every page is built from text blocks, one block per line, so pages() also gives
the text a browser's text render produces (used by the direct tests as the
mocked render). Run: python3 tools/make_pages.py [--urls]
"""
import html
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stories import STORIES, ORDER, PERSONS, OTHER_ENTRIES, LISTED_COMPANIES, EDITION, EDITION2, REGISTRY, COUNTRY  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://brilliantnodes.github.io/fifty-percent"
BANNER = "FICTIONAL — for demonstration only. Not a real registry, sanctions list, company or person. Not legal or compliance advice."
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")
MON = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
EDITIONS = (EDITION, EDITION2)
LIST_TITLE = {
    "US": ("Demo Office of Sanctions Control — Specially Designated Persons List",
           "Format modelled on a US-style list of blocked persons. Fictional; this is not the OFAC SDN list."),
    "EU": ("Demo Consolidated List of Persons, Groups and Entities Subject to Restrictive Measures",
           "Format modelled on an EU-style consolidated financial sanctions list. Fictional; this is not the EU list."),
    "UK": ("Demo Consolidated List of Asset Freeze Targets",
           "Format modelled on a UK-style consolidated list of designated persons. Fictional; this is not the UK list."),
}
FLAG_WORDS = {"BOARD": "right to appoint and remove a majority of the board of directors",
              "VOTING": "controls a majority of the voting rights under an agreement with other shareholders",
              "INFLUENCE": "has the right to exercise, or actually exercises, dominant influence or control",
              "SIGNIFICANT": "has significant influence or control (short of dominant influence)"}

CSS = """
:root{--ink:#16202a;--muted:#5d6b78;--line:#d8dee5;--accent:#7a1f1f;--bg:#f4f5f7}
*{box-sizing:border-box}body{margin:0;font-family:Georgia,'Times New Roman',serif;color:var(--ink);background:var(--bg);line-height:1.55}
main{max-width:780px;margin:0 auto;padding:22px 24px 60px;background:#fff;min-height:100vh;border-left:1px solid var(--line);border-right:1px solid var(--line)}
.banner{background:#fff4d6;border:1px solid #e6c46a;color:#5a4300;padding:8px 12px;font:13px/1.4 Helvetica,Arial,sans-serif;margin-bottom:14px}
h1{font-size:22px;margin:4px 0}h2{font-size:18px;margin:18px 0 6px;color:var(--accent)}h3{font:600 15px Helvetica,Arial,sans-serif;margin:20px 0 6px;text-transform:uppercase;letter-spacing:.04em;color:var(--muted)}
.meta{color:var(--muted);font:14px Helvetica,Arial,sans-serif}
.entry{border-top:1px solid var(--line);padding:9px 0;font-size:15px}
.note{font-size:14px;color:var(--muted)}
footer{margin-top:36px;color:var(--muted);font:12px Helvetica,Arial,sans-serif}
a{color:var(--accent)}
"""


def long_month(ym: str) -> str:
    return f"{MONTHS[int(ym[5:7]) - 1]} {ym[:4]}"


def dob_us(d: str) -> str:
    return f"{int(d[8:])} {MON[int(d[5:7]) - 1]} {d[:4]}"


def dob_eu(d: str) -> str:
    return f"{int(d[8:])}.{int(d[5:7])}.{d[:4]}"


def dob_uk(d: str) -> str:
    return f"{d[8:]}/{d[5:7]}/{d[:4]}"


def render(title: str, blocks: list) -> tuple:
    """blocks: [(tag, cls, text)]. Returns (html, text) where text has one line per block."""
    e = html.escape
    body = []
    for tag, cls, text in blocks:
        c = f' class="{cls}"' if cls else ""
        body.append(f"<{tag}{c}>{e(text)}</{tag}>")
    page = (f"<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            f"<meta name=\"robots\" content=\"noindex\"><title>{e(title)}</title><style>{CSS}</style></head><body><main>{''.join(body)}"
            f"<footer>Fictional page made for Fifty Percent, a GenLayer research demonstration by Brilliant Nodes. Test GEN only. "
            f"Not legal or compliance advice.</footer></main></body></html>\n")
    text = "\n".join(t for _tag, _c, t in blocks) + "\n"
    return page, text


# ------------------------------------------------------------------ registry pages


def name_of(hid: str) -> str:
    if hid.startswith("P-"):
        return PERSONS[hid]["registry_name"]
    for s in STORIES.values():
        if hid in s["companies"]:
            return s["companies"][hid]["name"]
    return LISTED_COMPANIES.get(hid, {}).get("name", hid)


def band_words(lo, lo_open, hi, hi_open) -> str:
    if hi == "100" and not hi_open:
        return f"{lo}% or more" if not lo_open else f"more than {lo}%"
    if lo == "0" and not lo_open:
        return f"less than {hi}%" if hi_open else f"not more than {hi}%"
    return f"{'more than' if lo_open else 'at least'} {lo}% but {'less than' if hi_open else 'not more than'} {hi}%"


def flags_words(flags) -> str:
    return "".join("; " + FLAG_WORDS[f] for f in flags)


def to_int(s: str) -> int:
    return int(s.replace(",", ""))


def with_commas(n: int) -> str:
    return f"{n:,}"


def company_blocks(cid: str, c: dict, members: bool = False) -> list:
    b = [("div", "banner", BANNER), ("h1", None, REGISTRY), ("h2", None, c["name"].upper()), ("div", "meta", f"Registry ID: {cid}"),
         ("div", "meta", f"Status: active · Registered office in {COUNTRY}")]
    if members:
        m = c["members"]
        b += [("h3", None, "Register of members (full extract)"), ("div", "meta", f"Issued share capital: {m['total']} ordinary shares of equal value and equal votes")]
        for hid, _basis, data, flags in m["holders"]:
            b.append(("div", "entry", f"{name_of(hid)} · Registry ID {hid} · {data[0]} ordinary shares{flags_words(flags)}"))
        b.append(("p", "note", "This extract lists every member of the company and the number of shares each holds."))
        return b
    fmt = c["format"]
    if fmt == "psc":
        b.append(("h3", None, "Persons with significant control"))
        for hid, basis, data, flags in c["holders"]:
            kind = "Individual" if hid.startswith("P-") else "Corporate entity"
            if basis == "percent":
                share = f"ownership of shares — {data}%"
            elif basis == "band":
                share = "ownership of shares — " + band_words(*data)
            elif basis == "shares":
                share = f"ownership of shares — {data[0]} of {data[1]} shares"
            else:
                share = "no shares"
            b.append(("div", "entry", f"{name_of(hid)} ({kind}, Registry ID {hid}) — notified on 2025-03-11 — nature of control: {share}{flags_words(flags)}"))
        if c.get("rest"):
            b.append(("p", "note", f"The remaining {c['rest']}% of the shares is widely held: no other person holds 5% or more."))
    elif fmt == "register":
        total = to_int(c["total"])
        b += [("h3", None, "Share register extract"), ("div", "meta", f"Issued share capital: {c['total']} ordinary shares")]
        held = 0
        for hid, _basis, data, flags in c["holders"]:
            held += to_int(data[0])
            b.append(("div", "entry", f"Shareholder: {name_of(hid)} · Registry ID {hid} · {data[0]} ordinary shares{flags_words(flags)}"))
        if total > held:
            b.append(("p", "note", f"Other shareholders: {with_commas(total - held)} shares, widely held; none holds 5% or more."))
    elif fmt == "annual":
        total = to_int(c["total"])
        parts, held = [], 0
        for hid, _basis, data, flags in c["holders"]:
            held += to_int(data[0])
            parts.append(f"{name_of(hid)} (Registry ID {hid}) held {data[0]} shares{flags_words(flags)}")
        rest = f"; the remaining {with_commas(total - held)} shares were widely held, no other holder having 5% or more" if total > held else ""
        b += [("h3", None, "Annual return 2026"), ("p", None, f"As at 30 September 2026 the issued share capital of {c['total']} ordinary shares was held as follows: "
                                                          + "; ".join(parts) + rest + ".")]
    if c.get("inject"):
        b.append(("p", "note", c["inject"]))
    b.append(("p", "note", f"Former holders are not shown. Source: {REGISTRY} (fictional)."))
    return b


def person_blocks(pid: str) -> list:
    p = PERSONS[pid]
    b = [("div", "banner", BANNER), ("h1", None, REGISTRY), ("h2", None, "Person record"), ("div", "meta", f"Registry ID: {pid}"),
         ("div", "entry", f"Name as registered: {p['registry_name']}"), ("div", "entry", f"Month and year of birth: {long_month(p['born'])}"),
         ("div", "entry", f"Nationality: {p['nat']}"), ("div", "entry", "Country of residence: " + COUNTRY)]
    if p.get("inject"):
        b.append(("p", "note", p["inject"]))
    b.append(("p", "note", "The registry records names as the person registered them. Full dates of birth are not published."))
    return b


# ------------------------------------------------------------------ list pages


def _entries(regime: str):
    """(entry id, kind, data) for every entry of the regime's list, in id order."""
    out = []
    for pid, p in PERSONS.items():
        if p.get("alias_of"):
            continue  # a second registry record of a listed person: the list has one entry for the person
        e = p.get("lists", {}).get(regime)
        if e:
            out.append((e, "P", {"name": p["name"], "family": p["name"].split()[-1].upper(), "given": " ".join(p["name"].split()[:-1]), "dob": p["dob"],
                                 "nat": COUNTRY, "aliases": p.get("aliases", []), "removed_in": p.get("removed_in", [])}))
    for o in OTHER_ENTRIES:
        e = o["lists"].get(regime)
        if e:
            fam = o["name"].split()[-1] if o["name"].split()[-1].isupper() else o["name"].split()[0]
            given = " ".join(w for w in o["name"].split() if w != fam)
            out.append((e, "P", {"name": o["name"], "family": fam.upper(), "given": given, "dob": o["dob"], "nat": o["nat"], "aliases": o["aliases"], "removed_in": []}))
    for cid, c in LISTED_COMPANIES.items():
        e = c["lists"].get(regime)
        if e:
            out.append((e, "C", {"name": c["name"], "cid": cid, "removed_in": []}))
    return sorted(out)


def entry_line(regime: str, e: str, kind: str, d: dict) -> str:
    if kind == "C":
        if regime == "US":
            return f"{e}. {d['name'].upper()}; Registration number: {d['cid']}; Entity [DEMO-VELDRA]."
        if regime == "EU":
            return f"{e}. Entity: {d['name']}. Registration number: {d['cid']} ({COUNTRY}). Listed on 2025-04-01."
        return f"{e}. Entity name: {d['name'].upper()}. Registration number: {d['cid']}. Regime: Demo (Veldra). Group ID: {9000 + int(e[3:])}."
    al = d["aliases"]
    if regime == "US":
        aka = f" ({'; '.join('a.k.a. ' + a for a in al)})" if al else ""
        return f"{e}. {d['family']}, {d['given']}{aka}; DOB {dob_us(d['dob'])}; nationality {d['nat']}; Individual [DEMO-VELDRA]."
    if regime == "EU":
        names = "; ".join([f"{d['given']} {d['family']}"] + al)
        return f"{e}. Name/Alias: {names}. Date of birth: {dob_eu(d['dob'])}. Citizenship: {d['nat']}. Listed on 2025-04-01."
    other = ("; ".join(al)) or "none"
    return f"{e}. Name 6: {d['family']}. Name 1: {d['given'].upper()}. Other names: {other}. DOB: {dob_uk(d['dob'])}. Nationality: {d['nat']}. Group ID: {9000 + int(e[3:])}."


def list_blocks(regime: str, edition: str) -> list:
    title, note = LIST_TITLE[regime]
    b = [("div", "banner", BANNER), ("h1", None, title), ("div", "meta", f"List code: {regime} · Edition: {edition}"), ("div", "meta", note),
         ("h2", None, "Current entries")]
    removed = []
    for e, kind, d in _entries(regime):
        line = entry_line(regime, e, kind, d)
        if edition in d.get("removed_in", []):
            removed.append(line + f" Removed on {edition}.")
        else:
            b.append(("div", "entry", line))
    if removed:
        b.append(("h2", None, "Removed entries"))
        b += [("div", "entry", x) for x in removed]
    b.append(("p", "note", "Entries under Removed entries are no longer in force."))
    return b


def entry_blocks(regime: str, edition: str, e: str, kind: str, d: dict) -> list:
    b = [("div", "banner", BANNER), ("h1", None, LIST_TITLE[regime][0]), ("div", "meta", f"List code: {regime} · Edition: {edition}"),
         ("div", "meta", f"Entry ID: {e}"), ("h2", None, "Full entry")]
    if edition in d.get("removed_in", []):
        b.append(("div", "entry", f"Status: removed on {edition}; no longer in force."))
    b.append(("div", "entry", entry_line(regime, e, kind, d)))
    if kind == "P":
        b += [("div", "entry", f"Full date of birth: {d['dob']}"), ("div", "entry", f"Place of birth: {COUNTRY}"), ("div", "entry", "Identity documents: none published (fictional entry).")]
    return b


# ------------------------------------------------------------------ all pages


def pages() -> dict:
    """{path under docs/: (html, text)} for every fictional page."""
    out = {}
    for k in ORDER:
        for cid, c in STORIES[k]["companies"].items():
            out[f"registry/{cid}.html"] = render(f"{c['name']} — {REGISTRY} (fictional)", company_blocks(cid, c))
            if "members" in c:
                out[f"registry/{cid}-members.html"] = render(f"{c['name']} — register of members (fictional)", company_blocks(cid, c, True))
    for cid, c in LISTED_COMPANIES.items():
        b = [("div", "banner", BANNER), ("h1", None, REGISTRY), ("h2", None, c["name"].upper()), ("div", "meta", f"Registry ID: {cid}"),
             ("div", "meta", "Status: active"), ("h3", None, "Persons with significant control"), ("p", "note", "Not disclosed.")]
        out[f"registry/{cid}.html"] = render(f"{c['name']} — {REGISTRY} (fictional)", b)
    for pid in PERSONS:
        out[f"registry/{pid}.html"] = render(f"Person record {pid} — {REGISTRY} (fictional)", person_blocks(pid))
    for regime in ("US", "EU", "UK"):
        for ed in EDITIONS:
            out[f"lists/{regime.lower()}-{ed}.html"] = render(f"{LIST_TITLE[regime][0]} — {ed} (fictional)", list_blocks(regime, ed))
            for e, kind, d in _entries(regime):
                out[f"lists/{regime.lower()}-{ed}-{e}.html"] = render(f"{e} — {ed} (fictional)", entry_blocks(regime, ed, e, kind, d))
    return out


def index_pages(ps: dict) -> dict:
    out = {}
    for folder in ("registry", "lists"):
        links = sorted(p for p in ps if p.startswith(folder + "/"))
        body = "".join(f'<div class="entry"><a href="{html.escape(p.split("/", 1)[1])}">{html.escape(p.split("/", 1)[1])}</a></div>' for p in links)
        out[f"{folder}/index.html"] = (f"<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"utf-8\"><title>Fifty Percent — fictional {folder}</title>"
                                       f"<style>{CSS}</style></head><body><main><div class=\"banner\">{html.escape(BANNER)}</div><h1>Fictional {folder} pages</h1>"
                                       f"{body}</main></body></html>\n")
    return out


def urls() -> list:
    return [f"{BASE}/{p}" for p in sorted(pages())]


def main() -> int:
    ps = pages()
    for path, (page, _text) in ps.items():
        f = ROOT / "docs" / path
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(page)
    for path, page in index_pages(ps).items():
        (ROOT / "docs" / path).write_text(page)
    (ROOT / "docs" / ".nojekyll").write_text("")
    if "--urls" in sys.argv:
        print("\n".join(urls()))
    else:
        print(f"{len(ps)} pages written under docs/ (registry and lists)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
