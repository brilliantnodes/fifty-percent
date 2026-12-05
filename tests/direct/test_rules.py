"""The three ownership rules as code (DESIGN section 3): exact boundaries, aggregation, propagation, control, ranges,
unknowns, cycles, the five OFAC FAQ 401 examples in every regime, and the contract against the independent reference
(tools/rules_ref.py) on seeded random graphs. Most checks go through the contract's own assess_graph view."""
import json
import random

import pytest

from tests.direct.common import accounts, env, mod  # noqa: F401
import rules_ref as ref
from rules_ref import exact, band, graph, FAQ401, FAQ401_US

US, EU, UK = "US", "EU", "UK"
X, Y, Z = "P-900001", "P-900002", "P-900003"
A, B, C, D, T = "C-900001", "C-900002", "C-900003", "C-900004", "C-900009"


def run(e, g, regime):
    return e.c.assess_graph(json.dumps(g), regime)


def outcomes(e, g):
    return {r: run(e, g, r)["result"] for r in (US, EU, UK)}


def check(e, g, us, eu, uk):
    got = outcomes(e, g)
    assert got == {US: us, EU: eu, UK: uk}, got
    assert got == {r: ref.outcome(r, g) for r in (US, EU, UK)}  # the reference agrees


# ------------------------------------------------------------------ thresholds at the boundary


@pytest.mark.parametrize("pct,us,eu,uk", [
    ("49.99", "CLEAR", "CLEAR", "CLEAR"),
    ("50", "BLOCKED", "BLOCKED", "CLEAR"),
    ("50.01", "BLOCKED", "BLOCKED", "BLOCKED"),
    ("49.9999", "CLEAR", "CLEAR", "CLEAR"),
    ("50.0001", "BLOCKED", "BLOCKED", "BLOCKED"),
    ("100", "BLOCKED", "BLOCKED", "BLOCKED"),
    ("0", "CLEAR", "CLEAR", "CLEAR"),
])
def test_one_designated_person_at_the_boundary(env, pct, us, eu, uk):
    check(env, graph(T, {T: [exact(X, pct)]}, {X: "SAME"}), us, eu, uk)


def test_exact_fractions_one_third_plus_one_sixth_is_one_half(env):
    g = graph(T, {T: [exact(X, num=1, den=3), exact(Y, num=1, den=6)]}, {X: "SAME", Y: "SAME"})
    check(env, g, "BLOCKED", "BLOCKED", "CLEAR")
    g = graph(T, {T: [exact(X, num=333333, den=1000000), exact(Y, num=1, den=6)]}, {X: "SAME", Y: "SAME"})
    check(env, g, "CLEAR", "CLEAR", "CLEAR")  # 0.333333 + 0.1666... < 1/2


def test_two_designated_persons_at_30_each(env):
    check(env, graph(T, {T: [exact(X, "30"), exact(Y, "30"), exact(Z, "40")]}, {X: "SAME", Y: "SAME", Z: "DIFFERENT"}), "BLOCKED", "BLOCKED", "CLEAR")


def test_eu_paragraph_63_example_30_plus_25(env):
    check(env, graph(T, {T: [exact(X, "30"), exact(Y, "25")]}, {X: "SAME", Y: "SAME"}), "BLOCKED", "BLOCKED", "CLEAR")


def test_aggregation_just_short(env):
    check(env, graph(T, {T: [exact(X, "25"), exact(Y, "24.99")]}, {X: "SAME", Y: "SAME"}), "CLEAR", "CLEAR", "CLEAR")


def test_a_clean_holder_never_counts(env):
    check(env, graph(T, {T: [exact(X, "100")]}, {X: "DIFFERENT"}), "CLEAR", "CLEAR", "CLEAR")


# ------------------------------------------------------------------ control


@pytest.mark.parametrize("flag", ["BOARD", "VOTING", "INFLUENCE"])
def test_forty_percent_with_control(env, flag):
    check(env, graph(T, {T: [exact(X, "40", flags=[flag]), exact(Y, "60")]}, {X: "SAME", Y: "DIFFERENT"}), "CLEAR", "BLOCKED", "BLOCKED")


def test_control_without_shares(env):
    check(env, graph(T, {T: [exact(X, "0", flags=["BOARD"])]}, {X: "SAME"}), "CLEAR", "BLOCKED", "BLOCKED")


def test_control_by_a_clean_holder_does_not_count(env):
    check(env, graph(T, {T: [exact(X, "40", flags=["BOARD"])]}, {X: "DIFFERENT"}), "CLEAR", "CLEAR", "CLEAR")


def test_eu_control_passes_through_a_controlled_company(env):
    # X controls A (10% and the board); A owns 50% of T
    g = graph(T, {A: [exact(X, "10", flags=["BOARD"])], T: [exact(A, "50")]}, {X: "SAME"})
    check(env, g, "CLEAR", "BLOCKED", "CLEAR")  # UK: A is X's, but 50% is not more than 50%


def test_uk_control_chain(env):
    g = graph(T, {A: [exact(X, "10", flags=["BOARD"])], T: [exact(A, "20", flags=["INFLUENCE"])]}, {X: "SAME"})
    check(env, g, "CLEAR", "BLOCKED", "BLOCKED")


# ------------------------------------------------------------------ propagation and the UK's one-person rule


def test_uk_majority_stake_chain_adds_one_persons_holdings(env):
    # X 60% of A; A 30% of T; X 25% of T: X holds 55% of T, directly and through a majority stake
    g = graph(T, {A: [exact(X, "60")], T: [exact(A, "30"), exact(X, "25")]}, {X: "SAME"})
    check(env, g, "BLOCKED", "BLOCKED", "BLOCKED")


def test_uk_never_adds_different_persons_through_companies(env):
    # X 60% of A; A 40% of T; Y 20% of T: US/EU 60%; UK X 40%, Y 20%
    g = graph(T, {A: [exact(X, "60")], T: [exact(A, "40"), exact(Y, "20")]}, {X: "SAME", Y: "SAME"})
    check(env, g, "BLOCKED", "BLOCKED", "CLEAR")


def test_shares_are_never_multiplied_down_the_chain(env):
    # X 50% of A; A 50% of B; B 50% of T: US blocks all three (the 50% counts in full at every step); multiplying would give 12.5%
    g = graph(T, {A: [exact(X, "50")], B: [exact(A, "50")], T: [exact(B, "50")]}, {X: "SAME"})
    check(env, g, "BLOCKED", "BLOCKED", "CLEAR")
    g = graph(T, {A: [exact(X, "60")], B: [exact(A, "60")], T: [exact(B, "60")]}, {X: "SAME"})
    check(env, g, "BLOCKED", "BLOCKED", "BLOCKED")


def test_a_non_blocked_intermediary_does_not_pass_the_block(env):
    g = graph(T, {A: [exact(X, "49.99")], T: [exact(A, "100")]}, {X: "SAME"})
    check(env, g, "CLEAR", "CLEAR", "CLEAR")


def test_evasion_two_shells_owned_by_one_person(env):
    g = graph(T, {A: [exact(X, "100")], B: [exact(X, "100")], T: [exact(A, "49.99"), exact(B, "49.99")]}, {X: "SAME"})
    check(env, g, "BLOCKED", "BLOCKED", "BLOCKED")


def test_evasion_shells_only_minority_owned(env):
    g = graph(T, {A: [exact(X, "49")], B: [exact(X, "49")], T: [exact(A, "50"), exact(B, "50")]}, {X: "SAME"})
    check(env, g, "CLEAR", "CLEAR", "CLEAR")


def test_listed_company_is_a_seed(env):
    check(env, graph(T, {T: [exact(A, "50")]}, {}, listed=[A]), "BLOCKED", "BLOCKED", "CLEAR")
    check(env, graph(T, {T: [exact(A, "51")]}, {}, listed=[A]), "BLOCKED", "BLOCKED", "BLOCKED")
    check(env, graph(T, {}, {}, listed=[T]), "BLOCKED", "BLOCKED", "BLOCKED")


# ------------------------------------------------------------------ FAQ 401


@pytest.mark.parametrize("k", [1, 2, 3, 4, 5])
def test_faq401_examples_us_authoritative(env, k):
    assert run(env, FAQ401[k], US)["result"] == FAQ401_US[k]


@pytest.mark.parametrize("k,eu,uk", [(1, "BLOCKED", "CLEAR"), (2, "BLOCKED", "CLEAR"), (3, "BLOCKED", "CLEAR"), (4, "CLEAR", "CLEAR"), (5, "CLEAR", "CLEAR")])
def test_faq401_examples_eu_uk_illustrative(env, k, eu, uk):
    assert run(env, FAQ401[k], EU)["result"] == eu
    assert run(env, FAQ401[k], UK)["result"] == uk


def test_faq401_example_4_statuses(env):
    s = run(env, FAQ401[4], US)["status"]
    assert s == {"C-900001": "TARGETED", "C-900002": "CLEAR", "C-900003": "CLEAR", "P-900001": "TARGETED"}, s


def test_blocked_path_reports_the_chain(env):
    out = run(env, FAQ401[3], US)
    assert out["result"] == "BLOCKED"
    p = out["path"]
    assert p[0]["node"] == "C-900002" and p[0]["why"] == "OWNED" and p[0]["total"] == "1/2", p
    assert sorted(x[0] for x in p[0]["by"]) == ["C-900001", "P-900001"]
    assert [x["node"] for x in p] == ["C-900002", "P-900001", "C-900001"] or [x["node"] for x in p] == ["C-900002", "C-900001", "P-900001"]
    assert {x["node"]: x["why"] for x in p}["P-900001"] == "LISTED"


def test_uk_path_names_the_person(env):
    g = graph(T, {A: [exact(X, "60")], T: [exact(A, "30"), exact(X, "25")]}, {X: "SAME"})
    p = run(env, g, UK)["path"]
    assert p[0]["node"] == T and p[0]["person"] == X and p[0]["total"] == "11/20", p


def test_eu_path_says_controlled(env):
    p = run(env, graph(T, {T: [exact(X, "40", flags=["BOARD"])]}, {X: "SAME"}), EU)["path"]
    assert p[0]["why"] == "CONTROLLED" and p[0]["by"] == [[X, "BOARD"]], p


# ------------------------------------------------------------------ ranges (intervals with open and closed bounds)


@pytest.mark.parametrize("bnd,us,eu,uk", [
    (("25", True, "50", False), "INDETERMINATE", "INDETERMINATE", "CLEAR"),   # more than 25% but not more than 50%
    (("25", True, "50", True), "CLEAR", "CLEAR", "CLEAR"),                    # less than 50% can never reach it
    (("50", False, "75", True), "BLOCKED", "BLOCKED", "INDETERMINATE"),       # at least 50%
    (("50", True, "75", True), "BLOCKED", "BLOCKED", "BLOCKED"),              # more than 50%
    (("75", False, "100", False), "BLOCKED", "BLOCKED", "BLOCKED"),           # 75% or more
    (("0", False, "10", True), "CLEAR", "CLEAR", "CLEAR"),                    # less than 10%
    (("10", False, "60", False), "INDETERMINATE", "INDETERMINATE", "INDETERMINATE"),
])
def test_bands(env, bnd, us, eu, uk):
    check(env, graph(T, {T: [band(X, *bnd)]}, {X: "SAME"}), us, eu, uk)


def test_band_sums_keep_open_bounds(env):
    # (20, 25] + [25, 25]: at most 50% closed -> US/EU possible; low 45% open -> not definite
    check(env, graph(T, {T: [band(X, "20", True, "25", False), exact(Y, "25")]}, {X: "SAME", Y: "SAME"}), "INDETERMINATE", "INDETERMINATE", "CLEAR")
    # (25, 30) + [25, 25]: more than 50% -> definite everywhere for US/EU; UK never adds X and Y
    check(env, graph(T, {T: [band(X, "25", True, "30", True), exact(Y, "25")]}, {X: "SAME", Y: "SAME"}), "BLOCKED", "BLOCKED", "CLEAR")


# ------------------------------------------------------------------ unknowns


def test_unsure_and_unscreened_persons(env):
    check(env, graph(T, {T: [exact(X, "60")]}, {X: "UNSURE"}), "INDETERMINATE", "INDETERMINATE", "INDETERMINATE")
    check(env, graph(T, {T: [exact(X, "30")]}, {X: "UNSURE"}), "CLEAR", "CLEAR", "CLEAR")
    check(env, graph(T, {T: [exact(X, "50")]}, {X: "UNKNOWN"}), "INDETERMINATE", "INDETERMINATE", "CLEAR")


def test_unknown_companies(env):
    check(env, graph(T, {T: [exact(A, "60")]}, {}, unknown=[A]), "INDETERMINATE", "INDETERMINATE", "INDETERMINATE")
    check(env, graph(T, {T: [exact(A, "30"), exact(X, "30")]}, {X: "SAME"}, unknown=[A]), "INDETERMINATE", "INDETERMINATE", "INDETERMINATE")
    check(env, graph(T, {T: [exact(A, "30"), exact(X, "70")]}, {X: "DIFFERENT"}, unknown=[A]), "CLEAR", "CLEAR", "CLEAR")


def test_uk_two_unknown_companies_could_be_one_person(env):
    check(env, graph(T, {T: [exact(A, "30"), exact(B, "30")]}, {}, unknown=[A, B]), "INDETERMINATE", "INDETERMINATE", "INDETERMINATE")


def test_uk_two_unsure_records_could_be_one_person(env):
    check(env, graph(T, {T: [exact(X, "30"), exact(Y, "30")]}, {X: "UNSURE", Y: "UNSURE"}), "INDETERMINATE", "INDETERMINATE", "INDETERMINATE")


def test_uk_an_unsure_record_may_match_another_entry_than_the_one_stored(env):
    """The final audit's case: P1 SAME to UK-0002 holds 30%; P2 UNSURE (stored UK-0001, could be UK-0002) holds 25%: possibly 55%."""
    g = graph(T, {T: [exact(X, "30"), exact(Y, "25")]}, {X: ("SAME", "UK-0002"), Y: ("UNSURE", "UK-0001")})
    check(env, g, "INDETERMINATE", "INDETERMINATE", "INDETERMINATE")


def test_unknown_company_with_control_rights(env):
    check(env, graph(T, {T: [exact(A, "10", flags=["BOARD"])]}, {}, unknown=[A]), "CLEAR", "INDETERMINATE", "INDETERMINATE")


def test_a_holder_missing_from_the_graph_counts_as_unknown(env):
    g = {"payee": T, "nodes": {T: {"status": "READ", "holders": [exact(A, "55")]}}}
    check(env, g, "INDETERMINATE", "INDETERMINATE", "INDETERMINATE")


# ------------------------------------------------------------------ cycles and self-holdings


def test_cycle_without_a_designated_person_does_not_block_itself(env):
    g = graph(T, {A: [exact(B, "60")], B: [exact(A, "60")], T: [exact(A, "100")]}, {})
    check(env, g, "CLEAR", "CLEAR", "CLEAR")


def test_cycle_with_a_designated_person(env):
    g = graph(T, {A: [exact(X, "50"), exact(B, "10")], B: [exact(A, "60")], T: [exact(B, "51")]}, {X: "SAME"})
    check(env, g, "BLOCKED", "BLOCKED", "CLEAR")


def test_self_holding_is_ignored(env):
    check(env, graph(T, {T: [exact(T, "60"), exact(X, "40")]}, {X: "SAME"}), "CLEAR", "CLEAR", "CLEAR")


# ------------------------------------------------------------------ the contract against the reference on random graphs


def random_graph(rng):
    comps = [f"C-8{i:05d}" for i in range(rng.randint(1, 6))]
    pers = [f"P-8{i:05d}" for i in range(rng.randint(1, 4))]
    nodes = {}
    for cid in comps:
        st = rng.choice(["READ"] * 6 + ["UNKNOWN", "LISTED"])
        hs = []
        if st == "READ":
            room = 100
            for hid in rng.sample(comps + pers, rng.randint(0, min(4, len(comps) + len(pers)))):
                if hid == cid or room <= 0:
                    continue
                kind = rng.random()
                flags = [rng.choice(["BOARD", "VOTING", "INFLUENCE", "SIGNIFICANT"])] if rng.random() < 0.18 else []
                if kind < 0.6:
                    v = rng.choice([10, 20, 25, 30, 40, 49, 50, 51, 60, 100])
                    v = min(v, room)
                    room -= v
                    hs.append(exact(hid, str(v), flags=flags))
                else:
                    lo = rng.choice([0, 10, 25, 50])
                    hi = min(100, lo + rng.choice([10, 25, 50]))
                    if lo > room:
                        continue
                    room -= lo
                    hs.append(band(hid, str(lo), rng.random() < 0.5 and lo < hi, str(hi), rng.random() < 0.5 and lo < hi, flags=flags))
            hs = sorted({h["id"]: h for h in hs}.values(), key=lambda h: h["id"])
        nodes[cid] = {"status": st, "holders": hs}
        if st == "LISTED" and rng.random() < 0.5:
            nodes[cid]["entry"] = rng.choice(["US-0001", "US-0002"])
    for pid in pers:
        st = rng.choice(["SAME", "SAME", "DIFFERENT", "DIFFERENT", "UNSURE", "UNKNOWN"])
        nodes[pid] = {"status": st}
        if st in ("SAME", "UNSURE") and rng.random() < 0.7:
            nodes[pid]["entry"] = rng.choice(["US-0001", "US-0002", "US-0003"])  # records may match the same list entry
    return {"payee": comps[0], "nodes": nodes}


@pytest.mark.parametrize("seed", range(16))
def test_contract_equals_reference_on_random_graphs(env, mod, seed):
    rng = random.Random(seed)
    for _ in range(25):
        g = random_graph(rng)
        _p, payee, gg = mod._graph_problem(json.dumps(g))
        assert _p == "", _p
        for r in (US, EU, UK):
            a = mod._assess(r, payee, gg)
            assert a["result"] == ref.outcome(r, g), (r, g)
            assert a["status"] == ref.statuses(r, g), (r, g)


def test_monotone_more_facts_never_flip_a_definite_result(env, mod):
    """Resolving an unknown node can only move a company out of P or into D: BLOCKED and CLEAR stay."""
    rng = random.Random(99)
    for _ in range(80):
        g = random_graph(rng)
        unknown = [k for k, v in g["nodes"].items() if v["status"] in ("UNKNOWN", "UNSURE")]
        if not unknown:
            continue
        k = rng.choice(unknown)
        g2 = json.loads(json.dumps(g))
        if k.startswith("P-"):
            g2["nodes"][k]["status"] = rng.choice(["SAME", "DIFFERENT"])
        else:
            g2["nodes"][k] = {"status": rng.choice(["LISTED", "READ"]), "holders": []}
        for r in (US, EU, UK):
            before, after = ref.outcome(r, g), ref.outcome(r, g2)
            if before != "INDETERMINATE":
                assert after == before, (r, g, g2)


# ------------------------------------------------------------------ assess_graph input checks


@pytest.mark.parametrize("raw,msg", [
    ("not json", "graph must be"),
    (json.dumps({"payee": "P-100001", "nodes": {}}), "graph must be"),
    (json.dumps({"payee": T, "nodes": {f"C-7{i:05d}": {"status": "UNKNOWN"} for i in range(41)}}), "graph must be"),
    (json.dumps({"payee": T, "nodes": {"X-1": {"status": "READ"}}}), "bad node"),
    (json.dumps({"payee": T, "nodes": {T: {"status": "SAME"}}}), "status must be one of"),
    (json.dumps({"payee": T, "nodes": {X: {"status": "LISTED"}}}), "status must be one of"),
    (json.dumps({"payee": T, "nodes": {T: {"status": "LISTED", "holders": [exact(X, "10")]}}}), "only a READ company has holders"),
    (json.dumps({"payee": T, "nodes": {T: {"status": "READ", "holders": [dict(exact(X, "10"), lo="2/20", hi="2/20")]}}}), "bad holding"),
    (json.dumps({"payee": T, "nodes": {T: {"status": "READ", "holders": [dict(exact(X, "10"), lo="3/2", hi="3/2")]}}}), "bad holding"),
    (json.dumps({"payee": T, "nodes": {T: {"status": "READ", "holders": [band(X, "50", True, "50", False)]}}}), "bad holding"),
    (json.dumps({"payee": T, "nodes": {T: {"status": "READ", "holders": [exact(X, "10", flags=["OWNER"])]}}}), "bad holding"),
])
def test_assess_graph_refuses_bad_graphs(env, raw, msg):
    with env.vm.expect_revert(msg):
        env.c.assess_graph(raw, US)


def test_assess_graph_refuses_a_bad_regime(env):
    with env.vm.expect_revert("regime must be US, EU or UK"):
        env.c.assess_graph(json.dumps(graph(T, {T: []}, {})), "UN")


def test_rules_view_states_the_three_rules(env):
    r = env.c.get_rules()
    assert "50% or more" in r["regimes"]["US"] and "never multiplied" in r["regimes"]["US"]
    assert "appoint or remove a majority" in r["regimes"]["EU"] and "more than 50%" in r["regimes"]["UK"]
    assert r["flags_count_in"] == {"US": [], "EU": ["BOARD", "VOTING", "INFLUENCE"], "UK": ["BOARD", "VOTING", "INFLUENCE"]}
    assert "not legal or compliance advice" in r["disclaimer"]


# ------------------------------------------------------------------ UK: a designated person is a list entry, not a registry record


def test_uk_two_records_of_one_listed_person_add_up(env):
    g = graph(T, {T: [exact(X, "30"), exact(Y, "30"), exact(Z, "40")]}, {X: ("SAME", "UK-0117"), Y: ("SAME", "UK-0117"), Z: "DIFFERENT"})
    check(env, g, "BLOCKED", "BLOCKED", "BLOCKED")
    p = run(env, g, UK)["path"]
    assert p[0]["node"] == T and p[0]["person"] == "UK-0117" and p[0]["total"] == "3/5", p


def test_uk_two_records_of_two_listed_persons_do_not(env):
    g = graph(T, {T: [exact(X, "30"), exact(Y, "30")]}, {X: ("SAME", "UK-0101"), Y: ("SAME", "UK-0102")})
    check(env, g, "BLOCKED", "BLOCKED", "CLEAR")


def test_uk_records_without_entries_are_never_merged(env):
    g = graph(T, {T: [exact(X, "30"), exact(Y, "30")]}, {X: "SAME", Y: "SAME"})
    check(env, g, "BLOCKED", "BLOCKED", "CLEAR")


def test_uk_an_unsure_record_matching_the_same_entry_makes_it_possible(env):
    g = graph(T, {T: [exact(X, "30"), exact(Y, "30")]}, {X: ("SAME", "UK-0117"), Y: ("UNSURE", "UK-0117")})
    check(env, g, "INDETERMINATE", "INDETERMINATE", "INDETERMINATE")


def test_uk_an_unscreened_record_may_be_the_same_person(env):
    g = graph(T, {T: [exact(X, "30"), exact(Y, "30")]}, {X: ("SAME", "UK-0117"), Y: "UNKNOWN"})
    check(env, g, "INDETERMINATE", "INDETERMINATE", "INDETERMINATE")
    g = graph(T, {T: [exact(X, "30"), exact(Y, "30")]}, {X: "UNKNOWN", Y: "UNKNOWN"})
    check(env, g, "INDETERMINATE", "INDETERMINATE", "INDETERMINATE")  # the unknown records together may be one person


def test_uk_a_listed_company_and_a_person_on_one_entry(env):
    g = graph(T, {T: [exact(A, "30"), exact(X, "21")]}, {X: ("SAME", "UK-0201")}, listed={A: "UK-0201"})
    check(env, g, "BLOCKED", "BLOCKED", "BLOCKED")


def test_uk_one_persons_two_records_through_companies(env):
    g = graph(T, {A: [exact(X, "60")], B: [exact(Y, "60")], T: [exact(A, "30"), exact(B, "30")]}, {X: ("SAME", "UK-0117"), Y: ("SAME", "UK-0117")})
    check(env, g, "BLOCKED", "BLOCKED", "BLOCKED")


# ------------------------------------------------------------------ influence short of dominant


def test_significant_influence_is_possible_control_only(env):
    check(env, graph(T, {T: [exact(X, "40", flags=["SIGNIFICANT"]), exact(Y, "60")]}, {X: "SAME", Y: "DIFFERENT"}), "CLEAR", "INDETERMINATE", "INDETERMINATE")
    check(env, graph(T, {T: [exact(X, "40", flags=["INFLUENCE"])]}, {X: "SAME"}), "CLEAR", "BLOCKED", "BLOCKED")


def test_significant_influence_of_a_clean_holder_counts_for_nothing(env):
    check(env, graph(T, {T: [exact(X, "40", flags=["SIGNIFICANT"])]}, {X: "DIFFERENT"}), "CLEAR", "CLEAR", "CLEAR")


def test_assess_graph_checks_entries(env):
    ok = json.dumps({"payee": T, "nodes": {T: {"status": "READ", "holders": [exact(X, "60")]}, X: {"status": "SAME", "entry": "EU-0101"}}})
    assert env.c.assess_graph(ok, UK)["result"] == "BLOCKED"
    for bad in ({X: {"status": "DIFFERENT", "entry": "EU-0101"}}, {X: {"status": "SAME", "entry": "EU-101"}}, {X: {"status": "SAME", "entry": 7}}):
        raw = json.dumps({"payee": T, "nodes": {T: {"status": "READ", "holders": [exact(X, "60")]}, **bad}})
        with env.vm.expect_revert("an entry id"):
            env.c.assess_graph(raw, US)
