"""Money paths (DESIGN sections 7 and 9): funding, settlement (early and complete), finality marks, the blocked vault and
its report, held payments, appeals and reviews with every bond outcome, lapses, cancellation, voiding, the authority's
licence and delisting, and withdrawals. The money invariant is checked after every step."""
import json

import pytest

from tests.direct.common import (  # noqa: F401
    accounts, env, mod, World, story_world, open_case, fund, expand, screen, walk, settle, call, deliver, case, credit,
    AMOUNT, BOND, WIN, OPEN, PAYEE, ED, ED2, reg_url,
)

P1, P2, A = "P-500001", "P-500002", "C-100002"


def held_by_unsure(e, pct="60", by_payee_bond=True, **over):
    """A payee owned pct by a person screened UNSURE: INDETERMINATE, HELD."""
    open_case(e, **over)
    fund(e)
    w = World(over.get("regime", "US")).company(PAYEE, (P1, "percent", pct, ())).person(P1, "UNSURE")
    e.world = w
    walk(e)
    out = settle(e)
    assert out["result"] == "INDETERMINATE" and out["unknown"] == [PAYEE, P1], out
    return w


def held_by_range(e):
    open_case(e)
    fund(e)
    w = World().company(PAYEE, (P1, "band", ("25", True, "50", False), ())).person(P1, "SAME")
    e.world = w
    walk(e)
    assert settle(e)["result"] == "INDETERMINATE"
    return w


# ------------------------------------------------------------------ funding and voiding


def test_fund_refusals_are_credited_back(env):
    e = env
    open_case(e)
    r = fund(e, value=AMOUNT - 1)
    assert r["ok"] is False and "exactly the amount" in r["error"] and credit(e, "payer") == AMOUNT - 1
    r = fund(e, who="payee")
    assert r["ok"] is False and "only the payer" in r["error"] and credit(e, "payee") == AMOUNT
    r = call(e, "fund", 9, who="payer", value=5)
    assert r["ok"] is False and "no such case" in r["error"]
    r = call(e, "fund", "0", who="payer", value=5)
    assert r["ok"] is False
    r = fund(e, when=OPEN + WIN["funding"] * 60)
    assert r["ok"] is False and "funding window has closed" in r["error"]
    assert case(e)["state"] == "FUNDING"


def test_fund_then_no_second_funding(env):
    e = env
    open_case(e)
    r = fund(e)
    assert r["ok"] is True and r["state"] == "WALKING" and case(e)["walk_until"] == OPEN + WIN["walk"] * 60
    r = fund(e)
    assert r["ok"] is False and "not waiting for funding" in r["error"]
    assert int(e.c.totals()["escrow"]) == AMOUNT


def test_void(env):
    e = env
    open_case(e)
    with e.vm.expect_revert("may fund until"):
        call(e, "void", 0)
    out = call(e, "void", 0, when=OPEN + WIN["funding"] * 60)
    assert out["state"] == "VOID"
    with e.vm.expect_revert("only an unfunded case"):
        call(e, "void", 0)
    open_case(e)
    fund(e, 1)
    with e.vm.expect_revert("only an unfunded case"):
        call(e, "void", 1, when=e.now + WIN["funding"] * 60)


# ------------------------------------------------------------------ settlement


def test_clear_pays_the_payee_who_withdraws(env):
    e = env
    open_case(e)
    fund(e)
    e.world = World().company(PAYEE, (P1, "percent", "100", ())).person(P1, "DIFFERENT")
    walk(e)
    out = settle(e)
    assert out["result"] == "CLEAR" and out["moves"] == [{"what": "payment", "to": "payee", "wei": str(AMOUNT)}]
    assert case(e)["state"] == "PAID" and credit(e, "payee") == AMOUNT
    w = call(e, "withdraw", 0, who="payee")
    assert int(w["amount"]) == AMOUNT and e.sent == [(e.hex["payee"], AMOUNT)]
    with e.vm.expect_revert("nothing to settle"):
        settle(e)


def test_blocked_goes_to_the_vault_with_a_report(env):
    e = env
    open_case(e, reference="Invoice 42")
    fund(e)
    e.world = World().company(PAYEE, (A, "percent", "50", ())).company(A, (P1, "percent", "50", ())).person(P1, "SAME")
    walk(e)
    out = settle(e)
    assert out["result"] == "BLOCKED" and out["moves"] == [{"what": "payment", "to": "vault", "wei": str(AMOUNT)}]
    d = case(e)
    assert d["state"] == "BLOCKED" and d["vault"] == str(AMOUNT)
    r = d["report"]
    assert r["payee_id"] == PAYEE and r["regime"] == "US" and r["edition"] == ED and r["reference"] == "Invoice 42" and r["entries"] == ["US-1000"]
    assert [(x["node"], x["why"]) for x in r["path"]] == [(PAYEE, "OWNED"), (A, "OWNED"), (P1, "LISTED")]
    t = e.c.totals()
    assert int(t["vault"]) == AMOUNT and int(t["escrow"]) == 0 and credit(e, "payer") == 0 and credit(e, "payee") == 0
    with e.vm.expect_revert("only a HELD case can be cancelled"):
        call(e, "cancel", 0, who="payer")


def test_blocked_early_before_the_walk_is_complete(env):
    e = env
    open_case(e)
    fund(e)
    e.world = World().company(PAYEE, (P1, "percent", "60", ()), (A, "percent", "40", ())).person(P1, "SAME")
    expand(e, PAYEE)
    screen(e, P1)
    assert case(e)["to_walk"] == [A]
    out = settle(e)
    assert out["result"] == "BLOCKED", out


def test_clear_early_when_the_unknown_part_cannot_matter(env):
    e = env
    open_case(e, regime="UK")
    fund(e)
    e.world = World("UK").company(PAYEE, (P1, "percent", "70", ()), (A, "percent", "30", ())).person(P1, "DIFFERENT")
    expand(e, PAYEE)
    screen(e, P1)
    assert settle(e)["result"] == "CLEAR"


def test_indeterminate_waits_for_the_walk_or_its_deadline(env):
    e = env
    open_case(e)
    fund(e)
    e.world = World().company(PAYEE, (P1, "percent", "30", ()), (A, "percent", "30", ())).person(P1, "SAME")
    expand(e, PAYEE)
    screen(e, P1)
    with e.vm.expect_revert("still to read or screen: C-100002"):
        settle(e)
    out = settle(e, when=case(e)["walk_until"])
    assert out["result"] == "INDETERMINATE" and out["unknown"] == [PAYEE, A], out
    assert case(e)["state"] == "HELD"


def test_settlement_waits_for_finality(env):
    e = env
    open_case(e)
    fund(e)
    e.world = World().company(PAYEE, (P1, "percent", "100", ())).person(P1, "DIFFERENT")
    expand(e, PAYEE)
    screen(e, P1, marks=False)
    with e.vm.expect_revert("not finalized yet: P-500001"):
        settle(e)
    lost = list(e.msgs)
    del e.msgs[:]
    out = call(e, "remark", 0)
    assert out["posted"] == [P1] and len(e.msgs) == 1 and e.msgs[0]["calldata"]["args"] == lost[0]["calldata"]["args"]
    deliver(e)
    with e.vm.expect_revert("nothing to mark"):
        call(e, "remark", 0)
    assert settle(e)["result"] == "CLEAR"


def test_marks_only_from_the_contract_and_only_with_the_right_hash(env):
    e = env
    open_case(e)
    fund(e)
    e.world = World().company(PAYEE, (P1, "percent", "100", ()))
    expand(e, PAYEE, marks=False)
    m = e.msgs[0]
    with e.vm.expect_revert("only this contract can mark finality"):
        call(e, "mark_final", *m["calldata"]["args"])
    e.vm.sender = e.vm._contract_address
    assert e.c.mark_final(0, PAYEE, "0" * 64)["ok"] is False
    assert e.c.mark_final(0, P1, m["calldata"]["args"][2])["ok"] is False
    out = deliver(e)
    assert out[0][1]["ok"] is True and case(e)["nodes"][PAYEE]["marked"] is True
    e.vm.sender = e.vm._contract_address
    assert e.c.mark_final(*m["calldata"]["args"])["ok"] is False  # once only


def test_a_mark_from_an_earlier_attempt_does_not_count(env):
    e = env
    open_case(e)
    fund(e)
    w = World().company(PAYEE, (P1, "percent", "100", ()))
    w.pages[reg_url(PAYEE)] = ""
    expand(e, PAYEE, world=w)  # FAILED: no mark posted
    assert e.msgs == []
    w.company(PAYEE, (P1, "percent", "100", ()))
    expand(e, PAYEE, world=w, marks=False)
    h = e.msgs[0]["calldata"]["args"][2]
    e.vm.sender = e.vm._contract_address
    assert e.c.mark_final(0, PAYEE, h.replace(h[0], "f" if h[0] != "f" else "e", 1))["ok"] is False


# ------------------------------------------------------------------ held: cancel


def test_cancel_after_the_hold_window_with_refund_terms(env):
    e = env
    held_by_unsure(e)
    d = case(e)
    with e.vm.expect_revert("held until"):
        call(e, "cancel", 0, who="payer", when=d["hold_until"] - 60)
    with e.vm.expect_revert("only the payer can cancel"):
        call(e, "cancel", 0, who="payee", when=d["hold_until"])
    out = call(e, "cancel", 0, who="payer", when=d["hold_until"])
    assert out["state"] == "CANCELLED" and credit(e, "payer") == AMOUNT


def test_hold_terms_forbid_cancelling(env):
    e = env
    held_by_unsure(e, on_indeterminate="HOLD")
    with e.vm.expect_revert("the terms say HOLD"):
        call(e, "cancel", 0, who="payer", when=case(e)["hold_until"] + 60)


# ------------------------------------------------------------------ held: appeal and review


def appeal(e, node, who="payee", value=BOND, when=None):
    return call(e, "appeal", 0, node, who=who, value=value, when=when)


def test_range_appeal_reads_the_register_of_members_then_pays(env):
    e = env
    open_case(e, windows={"funding": 10, "walk": 10, "appeal": 30, "hold": 40})
    fund(e)
    w = World().company(PAYEE, (P1, "band", ("25", True, "50", False), ())).person(P1, "SAME")
    e.world = w
    walk(e)
    assert settle(e)["result"] == "INDETERMINATE"
    w.members(PAYEE, (P1, "shares", ("3,000", "10,000"), ()), (P2, "shares", ("7,000", "10,000"), ())).person(P2, "DIFFERENT")
    a = appeal(e, PAYEE, when=case(e)["walk_until"] + 60)  # the first walk window is over; the review opens a new one
    assert a["ok"] is True and a["state"] == "REVIEW" and int(e.c.totals()["bonds_held"]) == BOND
    w.install(e.vm)
    r = call(e, "review", 0)
    assert r["kind"] == "REVIEWED" and r["added"] == [P2] and r["holders"][0]["lo"] == "3/10", r
    deliver(e)
    d = case(e)
    assert d["state"] == "WALKING" and d["nodes"][PAYEE]["source"] == "MEMBERS" and d["to_walk"] == [P2]
    screen(e, P2, world=w)
    out = settle(e)
    assert out["result"] == "CLEAR" and {"what": "appeal bond", "to": "payee", "wei": str(BOND)} in out["moves"], out
    assert credit(e, "payee") == AMOUNT + BOND and case(e)["appeals"][0]["state"] == "SETTLED"
    r = call(e, "appeal", 0, PAYEE, who="payee", value=BOND)
    assert r["ok"] is False and "only a HELD case" in r["error"]


def test_unsure_review_same_freezes_a_payee_bond_too(env):
    e = env
    w = held_by_unsure(e)
    w.person(P1, "UNSURE", entry="US-1000", review="SAME")
    appeal(e, P1)
    w.install(e.vm)
    r = call(e, "review", 0)
    assert r["verdict"] == "SAME" and r["entry"] == "US-1000"
    deliver(e)
    out = settle(e)
    assert out["result"] == "BLOCKED" and {"what": "appeal bond", "to": "vault", "wei": str(BOND)} in out["moves"], out
    t = e.c.totals()
    assert int(t["vault"]) == AMOUNT + BOND and credit(e, "payee") == 0
    assert case(e)["frozen_bonds"] == [{"j": 0, "by": e.hex["payee"], "wei": str(BOND)}]


def test_unsure_review_same_by_the_payer_returns_its_bond(env):
    e = env
    w = held_by_unsure(e)
    w.person(P1, "UNSURE", entry="US-1000", review="SAME")
    appeal(e, P1, who="payer")
    w.install(e.vm)
    call(e, "review", 0)
    deliver(e)
    out = settle(e)
    assert out["result"] == "BLOCKED" and {"what": "appeal bond", "to": "payer", "wei": str(BOND)} in out["moves"]
    assert credit(e, "payer") == BOND


def test_unsure_review_different_pays(env):
    e = env
    w = held_by_unsure(e)
    w.person(P1, "UNSURE", entry="US-1000", review="DIFFERENT")
    appeal(e, P1)
    w.install(e.vm)
    r = call(e, "review", 0)
    assert r["verdict"] == "DIFFERENT" and r["entry"] == ""
    deliver(e)
    out = settle(e)
    assert out["result"] == "CLEAR" and credit(e, "payee") == AMOUNT + BOND


def test_review_still_unsure_sends_the_payee_bond_to_the_payer(env):
    e = env
    w = held_by_unsure(e)
    w.person(P1, "UNSURE", entry="US-1000", review="UNSURE")
    appeal(e, P1)
    w.install(e.vm)
    call(e, "review", 0)
    deliver(e)
    out = settle(e)
    assert out["result"] == "INDETERMINATE" and {"what": "appeal bond", "to": "payer", "wei": str(BOND)} in out["moves"]
    assert credit(e, "payer") == BOND and case(e)["state"] == "HELD"
    r = appeal(e, P1)  # reviewed from the full entry already
    assert r["ok"] is False and "screened UNSURE against the list" in r["error"]


def test_review_still_unsure_returns_a_payer_bond(env):
    e = env
    w = held_by_unsure(e)
    w.person(P1, "UNSURE", entry="US-1000", review="UNSURE")
    appeal(e, P1, who="payer")
    w.install(e.vm)
    call(e, "review", 0)
    deliver(e)
    out = settle(e)
    assert {"what": "appeal bond", "to": "payer", "wei": str(BOND)} in out["moves"] and credit(e, "payer") == BOND


def test_review_reads_only_the_stored_entry(env):
    e = env
    w = held_by_unsure(e)
    w.person(P1, "UNSURE", entry="US-1000", review=("SAME", {"verdict": "SAME", "entry": "US-1001"}))
    appeal(e, P1)
    w.install(e.vm)
    r = call(e, "review", 0)
    assert r["kind"] == "NONE" and r["reason"] == "S_ENTRY"
    assert case(e)["state"] == "REVIEW"


def test_review_lapses_and_the_bond_goes_back(env):
    e = env
    w = held_by_unsure(e)
    appeal(e, P1)
    w.install(e.vm)  # no full-entry page: the review cannot render it
    r = call(e, "review", 0)
    assert r["kind"] == "NONE" and r["reason"] == "L_DARK"
    a = case(e)["appeals"][0]
    with e.vm.expect_revert("the review can be run until"):
        settle(e)
    with e.vm.expect_revert("review window closed"):
        call(e, "review", 0, when=a["review_until"])
    out = settle(e)
    assert out["lapsed"] is True and out["state"] == "HELD" and credit(e, "payee") == BOND
    assert case(e)["appeals"][0]["state"] == "LAPSED"


def test_review_validator_consensus(env):
    e = env
    w = held_by_unsure(e)
    w.person(P1, "UNSURE", entry="US-1000", review="DIFFERENT")
    appeal(e, P1)
    w.install(e.vm)
    call(e, "review", 0)
    assert e.vm.run_validator() is True
    assert e.vm.run_validator(leader_result={"kind": "VERDICT", "reason": "", "verdict": "SAME", "entry": "US-1000"}) is False


@pytest.mark.parametrize("who,value,node,msg", [
    ("keeper", BOND, P1, "only the payer or the payee"),
    ("payee", BOND - 1, P1, "exactly the appeal bond"),
    ("payee", BOND, "P-777777", "no such node"),
    ("payee", BOND, PAYEE, "only a company whose summary page gave a range"),
])
def test_appeal_refusals(env, who, value, node, msg):
    e = env
    held_by_unsure(e)
    r = appeal(e, node, who=who, value=value)
    assert r["ok"] is False and msg in r["error"], r
    assert e.c.credit_of(e.hex[who]) == str(value)


def test_appeal_only_while_held_and_in_time(env):
    e = env
    open_case(e)
    r = appeal(e, PAYEE)
    assert r["ok"] is False and "only a HELD case" in r["error"]
    open_case(e)
    fund(e, 1)
    e.world = World().company(PAYEE, (P1, "percent", "60", ())).person(P1, "UNSURE")
    walk(e, 1)
    settle(e, 1)
    d = case(e, 1)
    r = call(e, "appeal", 1, P1, who="payee", value=BOND, when=d["appeal_until"])
    assert r["ok"] is False and "appeal window closed" in r["error"]


def test_appeal_on_a_node_that_does_not_decide(env):
    e = env
    open_case(e)
    fund(e)
    e.world = (World().company(PAYEE, (P1, "percent", "60", ()), (A, "percent", "40", ()))
               .company(A, (P2, "band", ("25", True, "50", False), ())).person(P1, "UNSURE").person(P2, "DIFFERENT"))
    walk(e)
    out = settle(e)
    assert out["result"] == "INDETERMINATE" and A not in out["unknown"], out
    r = appeal(e, A)  # A's range does not matter: its only holder is not listed
    assert r["ok"] is False and "does not decide the outcome" in r["error"], r
    r = appeal(e, P2)
    assert r["ok"] is False and "only a person screened UNSURE" in r["error"], r
    r = appeal(e, P1)
    assert r["ok"] is True


def test_at_most_three_appeals(env):
    e = env
    w = held_by_unsure(e)
    for k in range(3):
        appeal(e, P1)
        r = call(e, "settle", 0, when=case(e)["appeals"][-1]["review_until"])
        assert r["lapsed"] is True
    r = appeal(e, P1)
    assert r["ok"] is False and "at most 3 appeals" in r["error"]


def test_review_refusals(env):
    e = env
    held_by_unsure(e)
    with e.vm.expect_revert("no review is waiting"):
        call(e, "review", 0)


# ------------------------------------------------------------------ the authority


def blocked(e, **over):
    open_case(e, **over)
    fund(e)
    e.world = World(over.get("regime", "US")).company(PAYEE, (P1, "percent", "60", ())).person(P1, "SAME")
    walk(e)
    assert settle(e)["result"] == "BLOCKED"


def test_licence_releases_a_blocked_payment_to_the_payee(env):
    e = env
    blocked(e)
    out = call(e, "license", 0, "DEMO-LIC-1", "PAYEE", who="authority")
    assert out["state"] == "RELEASED" and credit(e, "payee") == AMOUNT
    d = case(e)
    assert d["licence"]["ref"] == "DEMO-LIC-1" and d["licence"]["from"] == "BLOCKED" and int(e.c.totals()["vault"]) == 0


def test_licence_returns_a_blocked_payment_to_the_payer(env):
    e = env
    blocked(e)
    call(e, "license", 0, "DEMO-LIC-2", "PAYER", who="authority")
    assert credit(e, "payer") == AMOUNT and credit(e, "payee") == 0


def test_licence_of_a_held_payment_and_frozen_bonds(env):
    e = env
    w = held_by_unsure(e)
    call(e, "license", 0, "DEMO-LIC-3", "PAYER", who="authority")
    assert credit(e, "payer") == AMOUNT and case(e)["licence"]["from"] == "HELD"
    open_case(e)
    fund(e, 1)
    w = World().company(PAYEE, (P1, "percent", "60", ())).person(P1, "UNSURE", entry="US-1000", review="SAME")
    e.world = w
    walk(e, 1)
    settle(e, 1)
    call(e, "appeal", 1, P1, who="payee", value=BOND)
    w.install(e.vm)
    call(e, "review", 1)
    deliver(e)
    assert settle(e, 1)["result"] == "BLOCKED"
    out = call(e, "license", 1, "DEMO-LIC-4", "PAYER", who="authority")
    assert credit(e, "payer") == 2 * AMOUNT + BOND and credit(e, "payee") == 0  # a licence releases everything the case holds, to release_to
    assert out["moves"] == [{"what": "payment and frozen bonds", "to": "payer", "wei": str(AMOUNT + BOND)}] and int(e.c.totals()["vault"]) == 0


def test_licence_refusals(env):
    e = env
    blocked(e)
    with e.vm.expect_revert("only the authority"):
        call(e, "license", 0, "X", "PAYEE", who="payer")
    with e.vm.expect_revert("release_to must be PAYEE or PAYER"):
        call(e, "license", 0, "X", "BOTH", who="authority")
    with e.vm.expect_revert("licence reference"):
        call(e, "license", 0, "   ", "PAYEE", who="authority")
    call(e, "license", 0, "DEMO-LIC-5", "PAYEE", who="authority")
    with e.vm.expect_revert("only a BLOCKED or HELD payment"):
        call(e, "license", 0, "DEMO-LIC-6", "PAYEE", who="authority")


def test_a_later_edition_and_a_rescreen_pay_a_delisted_payee(env):
    e = env
    blocked(e)
    with e.vm.expect_revert("no later edition"):
        call(e, "rescreen", 0)
    out = call(e, "publish_edition", ED2, who="authority")
    assert out["edition"] == ED2 and e.c.totals()["editions"] == [ED, ED2]
    out = call(e, "rescreen", 0)  # anyone
    assert out["state"] == "WALKING" and out["edition"] == ED2
    d = case(e)
    assert d["order"] == [PAYEE] and list(d["nodes"]) == [PAYEE] and d["rescreens"][0]["from"] == ED
    t = e.c.totals()
    assert int(t["vault"]) == AMOUNT and int(t["escrow"]) == 0  # the money stays frozen during the new walk
    assert d["report"] is not None and d["frozen"] is True
    e.world = World("US", ED2).company(PAYEE, (P1, "percent", "60", ())).person(P1, "DIFFERENT")
    walk(e)
    out = settle(e)
    assert out["result"] == "CLEAR" and credit(e, "payee") == AMOUNT
    assert [h["result"] for h in case(e)["history"]] == ["BLOCKED", "CLEAR"]


def test_a_rescreen_can_find_the_payee_blocked_again(env):
    e = env
    blocked(e)
    call(e, "publish_edition", ED2, who="authority")
    call(e, "rescreen", 0)
    e.world = World("US", ED2).company(PAYEE, (P1, "percent", "60", ())).person(P1, "SAME")
    walk(e)
    assert settle(e)["result"] == "BLOCKED" and int(e.c.totals()["vault"]) == AMOUNT


def test_new_cases_use_the_new_edition(env):
    e = env
    call(e, "publish_edition", ED2, who="authority")
    open_case(e)
    assert case(e)["edition"] == ED2


def test_edition_and_rescreen_refusals(env):
    e = env
    blocked(e)
    with e.vm.expect_revert("only the authority can publish"):
        call(e, "publish_edition", ED2, who="payer")
    with e.vm.expect_revert("must be later than"):
        call(e, "publish_edition", ED, who="authority")
    with e.vm.expect_revert("edition must be a date"):
        call(e, "publish_edition", "2026-13-01", who="authority")
    call(e, "publish_edition", ED2, who="authority")
    call(e, "rescreen", 0)
    with e.vm.expect_revert("only a BLOCKED or HELD payment can be screened again"):
        call(e, "rescreen", 0)


def test_a_rescreen_holds_a_frozen_bond_until_the_next_settlement(env):
    e = env
    w = held_by_unsure(e)
    w.person(P1, "UNSURE", entry="US-1000", review="SAME")
    appeal(e, P1)
    w.install(e.vm)
    call(e, "review", 0)
    deliver(e)
    assert settle(e)["result"] == "BLOCKED"
    call(e, "publish_edition", ED2, who="authority")
    call(e, "rescreen", 0)
    t = e.c.totals()
    assert credit(e, "payee") == 0 and int(t["vault"]) == AMOUNT + BOND and int(t["bonds_held"]) == 0 and int(t["escrow"]) == 0  # not released early
    e.world = World("US", ED2).company(PAYEE, (P1, "percent", "60", ())).person(P1, "DIFFERENT")
    walk(e)
    out = settle(e)
    assert out["result"] == "CLEAR" and {"what": "appeal bond", "to": "payee", "wei": str(BOND)} in out["moves"], out
    assert credit(e, "payee") == AMOUNT + BOND and int(e.c.totals()["vault"]) == 0


def test_a_rescreen_that_blocks_again_freezes_the_bond_again(env):
    e = env
    w = held_by_unsure(e)
    w.person(P1, "UNSURE", entry="US-1000", review="SAME")
    appeal(e, P1)
    w.install(e.vm)
    call(e, "review", 0)
    deliver(e)
    settle(e)
    call(e, "publish_edition", ED2, who="authority")
    call(e, "rescreen", 0)
    e.world = World("US", ED2).company(PAYEE, (P1, "percent", "60", ())).person(P1, "SAME")
    walk(e)
    out = settle(e)
    assert out["result"] == "BLOCKED" and int(e.c.totals()["vault"]) == AMOUNT + BOND and credit(e, "payee") == 0


# ------------------------------------------------------------------ withdrawals and views


def test_withdraw_rules(env):
    e = env
    with e.vm.expect_revert("nothing to withdraw"):
        call(e, "withdraw", 0, who="payee")
    open_case(e)
    fund(e, value=3)  # refused: 3 wei credited back
    with e.vm.expect_revert("amount must be 1 to 3"):
        call(e, "withdraw", 4, who="payer")
    with e.vm.expect_revert("must be a whole number"):
        call(e, "withdraw", True, who="payer")
    out = call(e, "withdraw", 2, who="payer")
    assert out["amount"] == "2" and out["left"] == "1"
    out = call(e, "withdraw", 0, who="payer")
    assert out["amount"] == "1" and e.sent == [(e.hex["payer"], 2), (e.hex["payer"], 1)]


def test_views(env):
    e = env
    open_case(e)
    open_case(e, regime="UK", payee_id="C-100005")
    fund(e)
    ls = e.c.list_cases(0, 10)
    assert [(x["id"], x["payee_id"], x["regime"], x["state"]) for x in ls] == [(0, PAYEE, "US", "WALKING"), (1, "C-100005", "UK", "FUNDING")]
    assert e.c.list_cases(1, 1)[0]["id"] == 1 and e.c.list_cases(5, 3) == []
    d = case(e)
    assert d["terms"]["regime"] == "US" and d["assessment"]["result"] == "INDETERMINATE" and d["to_walk"] == [PAYEE]
    with e.vm.expect_revert("regime must be US, EU or UK"):
        e.c.assess(0, "XX")
    with e.vm.expect_revert("no such case"):
        e.c.get_case(5)
    t = e.c.totals()
    assert t["cases"] == 2 and t["adds_up"] is True


# ------------------------------------------------------------------ once BLOCKED, only CLEAR or a licence releases money (final audit)


def test_a_rescreen_nobody_walks_cannot_refund_a_blocked_payment(env):
    """The audit's proof of concept: BLOCKED, any later edition, rescreen, nobody walks, settle after the walk window, cancel."""
    e = env
    blocked(e)
    report = case(e)["report"]
    call(e, "publish_edition", ED2, who="authority")
    out = call(e, "rescreen", 0, who="payer")
    assert case(e)["walk_until"] - e.now >= 60 * 60  # a contract minimum, whatever the terms
    out = settle(e, when=case(e)["walk_until"], who="payer")
    assert out["result"] == "INDETERMINATE" and out["state"] == "BLOCKED", out
    d = case(e)
    assert d["report"] == report and int(e.c.totals()["vault"]) == AMOUNT and credit(e, "payer") == 0
    with e.vm.expect_revert("only a HELD case can be cancelled"):
        call(e, "cancel", 0, who="payer", when=e.now + WIN["hold"] * 60 + 1)
    r = call(e, "appeal", 0, PAYEE, who="payee", value=BOND)
    assert r["ok"] is False and "only a HELD case" in r["error"]
    out = call(e, "license", 0, "DEMO-LIC-9", "PAYEE", who="authority")  # the licence still works
    assert credit(e, "payee") == AMOUNT + BOND  # the payment, and the refused appeal's bond credited back


def test_under_hold_terms_the_report_survives_a_rescreen(env):
    e = env
    blocked(e, on_indeterminate="HOLD")
    call(e, "publish_edition", ED2, who="authority")
    call(e, "rescreen", 0)
    assert case(e)["report"]["path"][0]["node"] == PAYEE
    settle(e, when=case(e)["walk_until"])
    assert case(e)["state"] == "BLOCKED" and case(e)["report"] is not None


def test_an_indeterminate_rescreen_refreezes_a_frozen_bond(env):
    e = env
    w = held_by_unsure(e)
    w.person(P1, "UNSURE", entry="US-1000", review="SAME")
    appeal(e, P1)
    w.install(e.vm)
    call(e, "review", 0)
    deliver(e)
    settle(e)
    call(e, "publish_edition", ED2, who="authority")
    call(e, "rescreen", 0)
    e.world = World("US", ED2).company(PAYEE, (P1, "percent", "60", ())).person(P1, "UNSURE")
    walk(e)
    out = settle(e)
    assert out["result"] == "INDETERMINATE" and out["state"] == "BLOCKED"
    assert int(e.c.totals()["vault"]) == AMOUNT + BOND and credit(e, "payee") == 0 and credit(e, "payer") == 0


def test_a_held_case_rescreened_stays_in_escrow(env):
    e = env
    held_by_unsure(e)
    call(e, "publish_edition", ED2, who="authority")
    call(e, "rescreen", 0)
    t = e.c.totals()
    assert int(t["escrow"]) == AMOUNT and int(t["vault"]) == 0 and case(e)["frozen"] is False


def test_a_rescreen_leaves_at_least_an_hour_to_walk(env):
    e = env
    blocked(e, windows={"funding": 10, "walk": 10, "appeal": 20, "hold": 30})
    call(e, "publish_edition", ED2, who="authority")
    call(e, "rescreen", 0)
    assert case(e)["walk_until"] == e.now + 60 * 60
