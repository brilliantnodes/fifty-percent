"""Evidence hygiene and the shape checks that guard consensus: page size before cleaning, invisible and direction
characters, look-alikes of '=', and the strict checks every validator applies to a leader's result before comparing."""
import json

import pytest

from tests.direct.common import (  # noqa: F401
    accounts, env, mod, World, open_case, fund, expand, screen, walk, settle, call, deliver, case, credit, company_page, reg_url, entry_url,
    entry_page, PAYEE, BOND,
)

ZW, RLO, BOXEQ = chr(0x200B), chr(0x202E), chr(0x2550)
P1 = "P-500001"


def test_raw_size_counts_before_cleaning(env, mod):
    page = company_page(PAYEE, "Payee", [f"{P1}: holds 50% of the shares"])
    assert mod._clean_page(page)[1] is False
    assert mod._clean_page(page + ZW * 20001) == ("", True)
    e = env
    open_case(e)
    fund(e)
    w = World().company(PAYEE, (P1, "percent", "50", ()))
    w.pages[reg_url(PAYEE)] = page + ZW * 20001
    assert expand(e, PAYEE, world=w)["reason"] == "R_TOO_LONG"


def test_invisible_direction_and_equals_lookalikes(mod):
    assert mod._clean_page("a" + ZW + "b" + RLO + "c") == ("abc", False)
    assert mod._clean_page("x" + BOXEQ * 3 + "y") == ("x=y", False)
    assert mod._clean_page("x=====y") == ("x=y", False)


def holding(i, lo="1/4", hi="1/4"):
    return {"id": i, "lo": lo, "lo_open": False, "hi": hi, "hi_open": False, "flags": []}


def test_expand_shape_check(mod):
    ok = {"kind": "HOLDERS", "reason": "", "listed": "", "holders": [holding("C-100002"), holding("P-500001")]}
    assert mod._check_expand(ok, "US") == ok
    for bad in (dict(ok, holders=[holding("P-500001"), holding("C-100002")]),                    # not sorted
                dict(ok, holders=[holding("P-500001"), holding("P-500001")]),                    # repeated
                dict(ok, holders=[holding("C-100002", "3/4", "3/4"), holding("P-500001", "1/2", "1/2")]),  # over 100%
                dict(ok, listed="EU-0001", holders=[]),                                           # another regime's entry
                dict(ok, reason="X_ID")):
        with pytest.raises(Exception):
            mod._check_expand(bad, "US")


def test_screen_shape_check(mod):
    assert mod._check_screen({"kind": "VERDICT", "reason": "", "verdict": "SAME", "entry": "US-0101"}, "US")["entry"] == "US-0101"
    for bad in ({"kind": "VERDICT", "reason": "", "verdict": "DIFFERENT", "entry": "US-0101"},
                {"kind": "VERDICT", "reason": "", "verdict": "SAME", "entry": ""},
                {"kind": "VERDICT", "reason": "", "verdict": "UNSURE", "entry": "UK-0101"},
                {"kind": "NONE", "reason": "S_ENTRY", "verdict": "", "entry": "US-0101"}):
        with pytest.raises(Exception):
            mod._check_screen(bad, "US")


def test_a_review_accepts_only_the_stored_entry_even_if_the_page_names_another(env):
    e = env
    open_case(e)
    fund(e)
    w = World().company(PAYEE, (P1, "percent", "60", ())).person(P1, "UNSURE", entry="US-1000", review=("SAME", {"verdict": "SAME", "entry": "US-1001"}))
    w.pages[entry_url("US", "US-1000")] = entry_page("US", "US-1000", body=("US-1001. A related entry for the same family name.",))
    e.world = w
    walk(e)
    settle(e)
    call(e, "appeal", 0, P1, who="payee", value=BOND)
    w.install(e.vm)
    r = call(e, "review", 0)
    assert r["kind"] == "NONE" and r["reason"] == "S_ENTRY", r
