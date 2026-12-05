#!/usr/bin/env python3
"""Build contracts/probe_identity.py from contracts/fifty_percent.py: every helper of the contract, unchanged (the same
screening prompt, the same verdict rules, the same shape check and the same validator equality), and a small Probe contract
that screens one given (registry record, list page) pair without a case. Throwaway; for the identity evaluation only."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
src = (ROOT / "contracts" / "fifty_percent.py").read_text()
head = src[: src.index("class FiftyPercent(gl.Contract):")]
head = head.replace('"""\nFifty Percent: a payment escrow', '"""\nPROBE built by tools/make_probe.py from contracts/fifty_percent.py (helpers unchanged).\nFifty Percent: a payment escrow', 1)
probe = '''class Probe(gl.Contract):
    results: TreeMap[str, str]
    count: u256

    def __init__(self):
        self.count = u256(0)

    @gl.public.write
    def judge(self, pair: str, person: str, lst: str) -> dict:
        """Screen one synthetic pair with Fifty Percent's own prompt, verdict rules and consensus (texts given, no render)."""
        def one() -> dict:
            p, _ = _clean_page(person)
            l, _ = _clean_page(lst)
            try:
                raw = gl.nondet.exec_prompt(_screen_prompt("EU", "2026-12-01", "P-000001", p, l, ""))
            except Exception:
                return _none_screen("S_JUDGMENT")
            reason, v, e = _verdict(raw, "EU", _entries(_lines(l), "EU"))
            return _none_screen(reason) if reason else {"kind": "VERDICT", "reason": "", "verdict": v, "entry": e}

        def validator_fn(leader_result) -> bool:
            if not isinstance(leader_result, gl.vm.Return):
                return False
            try:
                leader = _check_screen(leader_result.calldata, "EU")
            except Exception:
                return False
            own = _check_screen(one(), "EU")
            return leader == own or (leader["kind"] == "NONE" and own["kind"] == "NONE")

        r = _check_screen(gl.vm.run_nondet_unsafe(one, validator_fn), "EU")
        i = int(self.count)
        self.results[str(i)] = _canonical({"pair": pair, "result": r})
        self.count = u256(i + 1)
        return dict(r, pair=pair)
'''
(ROOT / "contracts" / "probe_identity.py").write_text(head + probe)
print("contracts/probe_identity.py")
