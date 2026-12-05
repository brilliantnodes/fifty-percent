#!/usr/bin/env python3
"""Score the identity evaluation: GenLayer Studio's validators (tools/probe_names.py) against a deterministic fuzzy baseline,
on the frozen synthetic pairs (examples/name-pairs.json).

    python3 tools/eval_names.py [examples/name-eval-studio-<name>.json]

Baseline: Jaro-Winkler similarity (prefix scale 0.1, up to 4 characters) between normalised names (accents removed, lower
case, punctuation out, tokens sorted), best over the record's name and the entry's name and aliases; with and without a
standard transliteration table (Cyrillic BGN/PCGN-style, a simple Arabic table). Two thresholds make an abstain band:
score >= high and dates agreeing to the month -> SAME; score >= high otherwise, or low <= score < high -> UNSURE; below low
-> DIFFERENT; a date conflict -> DIFFERENT. The headline baseline is Jaro-Winkler WITH transliteration at (0.80, 0.92).

Reported per method and per category: exact three-way accuracy, and for SAME (the verdict that blocks money) precision,
recall and the false-positive rate (pairs labelled DIFFERENT or UNSURE called SAME), with Wilson 95% intervals; the UNSURE
rate; and for Studio the no-consensus rate. This measures rule-following on synthetic, fictional records (the labels follow
the prompt's own rules), not real-world screening accuracy.
Writes examples/name-eval.json."""
import json
import math
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CYR = dict(zip("абвгдезийклмнопрстуфхцчшщъыьэюяёіїєґ",
               ["a", "b", "v", "g", "d", "e", "z", "i", "y", "k", "l", "m", "n", "o", "p", "r", "s", "t", "u", "f", "kh", "ts", "ch", "sh", "shch", "",
                "y", "", "e", "yu", "ya", "yo", "i", "yi", "ye", "g"]))
CYR["ж"] = "zh"
ARA = {"ا": "a", "أ": "a", "إ": "i", "آ": "a", "ب": "b", "ت": "t", "ث": "th", "ج": "j", "ح": "h", "خ": "kh", "د": "d", "ذ": "dh", "ر": "r", "ز": "z",
       "س": "s", "ش": "sh", "ص": "s", "ض": "d", "ط": "t", "ظ": "z", "ع": "", "غ": "gh", "ف": "f", "ق": "q", "ك": "k", "ل": "l", "م": "m", "ن": "n",
       "ه": "h", "و": "w", "ي": "y", "ى": "a", "ة": "a", "ء": "", "ؤ": "", "ئ": "y"}


def translit(s: str) -> str:
    out = []
    for w in s.split():
        if w.startswith("ال") and len(w) > 2:
            w = "al " + w[2:]
        out.append("".join(CYR.get(c, ARA.get(c, c)) for c in w.lower()))
    return " ".join(out)


def norm(s: str, tr: bool) -> str:
    if tr:
        s = translit(s)
    s = "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))
    s = s.replace("æ", "ae").replace("ø", "o").replace("ł", "l").replace("Æ", "ae").replace("Ø", "o").replace("Ł", "l")
    s = "".join(c.lower() if c.isalnum() else " " for c in s)
    return " ".join(sorted(s.split()))


def jaro(a: str, b: str) -> float:
    if a == b:
        return 1.0
    la, lb = len(a), len(b)
    if not la or not lb:
        return 0.0
    rng = max(la, lb) // 2 - 1
    ma, mb = [False] * la, [False] * lb
    m = 0
    for i, c in enumerate(a):
        for j in range(max(0, i - rng), min(lb, i + rng + 1)):
            if not mb[j] and b[j] == c:
                ma[i] = mb[j] = True
                m += 1
                break
    if not m:
        return 0.0
    t, k = 0, 0
    for i in range(la):
        if ma[i]:
            while not mb[k]:
                k += 1
            if a[i] != b[k]:
                t += 1
            k += 1
    return (m / la + m / lb + (m - t / 2) / m) / 3


def jw(a: str, b: str) -> float:
    j = jaro(a, b)
    p = 0
    for x, y in zip(a[:4], b[:4]):
        if x != y:
            break
        p += 1
    return j + p * 0.1 * (1 - j)


def dates(born: str, dob: str):
    """(conflict, agree_to_month)"""
    if not born or not dob:
        return False, False
    if born[:4] != dob[:4]:
        return True, False
    if len(dob) >= 7 and born[5:7] != dob[5:7]:
        return True, False
    return False, len(dob) >= 7


def baseline(p: dict, tr: bool, low: float, high: float) -> str:
    names = [p["entry"]["name"]] + p["entry"]["aliases"]
    score = max(jw(norm(p["subject"]["name"], tr), norm(n, tr)) for n in names)
    conflict, agree = dates(p["subject"]["born"], p["entry"]["dob"])
    if conflict:
        return "DIFFERENT"
    if score >= high:
        return "SAME" if agree else "UNSURE"
    return "UNSURE" if score >= low else "DIFFERENT"


def wilson(k: int, n: int) -> list:
    if n == 0:
        return [None, None]
    z = 1.96
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(c - h, 3), round(c + h, 3)]


def score(rows: list) -> dict:
    """rows: [(label, predicted or None for no consensus)]"""
    n = len(rows)
    decided = [(l, v) for l, v in rows if v is not None]
    acc = sum(1 for l, v in decided if l == v)
    tp = sum(1 for l, v in decided if l == "SAME" and v == "SAME")
    fp = sum(1 for l, v in decided if l != "SAME" and v == "SAME")
    pos = sum(1 for l, _v in decided if l == "SAME")
    neg = sum(1 for l, _v in decided if l != "SAME")
    called = tp + fp
    return {"n": n, "no_consensus": n - len(decided), "accuracy": [acc, len(decided), wilson(acc, len(decided))],
            "same_precision": [tp, called, wilson(tp, called)], "same_recall": [tp, pos, wilson(tp, pos)],
            "false_positive_rate": [fp, neg, wilson(fp, neg)], "unsure_rate": [sum(1 for _l, v in decided if v == "UNSURE"), len(decided)]}


def by_category(pairs, pred):
    out = {}
    for c in sorted({p["category"] for p in pairs}):
        out[c] = score([(p["label"], pred[p["id"]]) for p in pairs if p["category"] == c])
    return out


def main():
    pairs = json.loads((ROOT / "examples" / "name-pairs.json").read_text())
    methods = {}
    for tr in (True, False):
        for low, high in ((0.80, 0.92), (0.85, 0.95), (0.88, 0.88)):
            key = f"jaro_winkler{'_translit' if tr else ''}_{low:.2f}_{high:.2f}"
            pred = {p["id"]: baseline(p, tr, low, high) for p in pairs}
            methods[key] = {"overall": score([(p["label"], pred[p["id"]]) for p in pairs]), "by_category": by_category(pairs, pred), "predictions": pred}
    if len(sys.argv) > 1:
        rec = json.loads(Path(sys.argv[1]).read_text())
        final = {}
        for r in rec["rows"]:  # the last attempt per pair counts; an attempt without consensus counts as none
            v = r["result"].get("verdict") if r.get("status") in ("ACCEPTED", "FINALIZED") and isinstance(r.get("result"), dict) else None
            if v == "" and isinstance(r.get("result"), dict) and r["result"].get("kind") == "NONE":
                v = None
            final[r["pair"]] = v
        pred = {p["id"]: final.get(p["id"]) for p in pairs}
        attempts = len(rec["rows"])
        first_no = sum(1 for r in rec["rows"] if r["attempt"] == 1 and r.get("status") not in ("ACCEPTED", "FINALIZED"))
        methods["genlayer_studio"] = {"overall": score([(p["label"], pred[p["id"]]) for p in pairs]), "by_category": by_category(pairs, pred), "predictions": pred,
                                      "attempts": attempts, "first_attempt_no_consensus": first_no, "record": Path(sys.argv[1]).name}
    out = {"pairs": len(pairs), "headline_baseline": "jaro_winkler_translit_0.80_0.92", "note": "rule-following on synthetic, fictional records; not real-world accuracy",
           "methods": methods}
    (ROOT / "examples" / "name-eval.json").write_text(json.dumps(out, indent=1))
    for k, m in methods.items():
        o = m["overall"]
        print(f"{k:42s} acc {o['accuracy'][0]}/{o['accuracy'][1]} {o['accuracy'][2]}  SAME prec {o['same_precision'][0]}/{o['same_precision'][1]}  "
              f"recall {o['same_recall'][0]}/{o['same_recall'][1]}  FPR {o['false_positive_rate'][0]}/{o['false_positive_rate'][1]}  no-consensus {o['no_consensus']}")


if __name__ == "__main__":
    main()
