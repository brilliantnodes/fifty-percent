"""Case terms (DESIGN section 5): every refusal, and the canonical form."""
import json

import pytest

from tests.direct.common import accounts, env, terms, call, OPEN, AMOUNT, BOND, WIN, CONTRACT  # noqa: F401


def refused(e, t, msg):
    raw = t if isinstance(t, str) else json.dumps(t)
    with e.vm.expect_revert(msg):
        call(e, "open_case", raw, who="payer", when=OPEN)


def T(e, **over):
    return terms(e.hex["payee"], e.hex["authority"], **over)


def test_canonical_terms_and_first_node(env):
    e = env
    out = call(env, "open_case", json.dumps(T(e, amount_wei=AMOUNT, appeal_bond_wei=str(BOND), reference="  Invoice   7 ")), who="payer", when=OPEN)
    assert out["ok"] is True and out["case"] == 0
    t = e.c.get_terms(0)
    assert t["amount_wei"] == str(AMOUNT) and t["reference"] == "Invoice 7" and t["payee"] == e.hex["payee"]
    d = e.c.get_case(0)
    assert d["state"] == "FUNDING" and d["payer"] == e.hex["payer"] and d["order"] == ["C-100001"]
    assert d["nodes"]["C-100001"]["level"] == 0 and d["nodes"]["C-100001"]["state"] == "PENDING"


@pytest.mark.parametrize("raw,msg", [
    ("not json", "not valid JSON"),
    ("[1, 2]", "must be a JSON object"),
    ("", "terms must be JSON text"),
    ("{" + " " * 3001 + "}", "terms must be JSON text"),
])
def test_terms_text(env, raw, msg):
    refused(env, raw, msg)


def test_unknown_and_missing_fields(env):
    t = T(env)
    t["fee"] = 1
    refused(env, t, "unknown field: fee")
    t = T(env)
    del t["windows"]
    refused(env, t, "missing field: windows")


@pytest.mark.parametrize("field,value,msg", [
    ("payee_id", "P-100001", "payee_id must be a company"),
    ("payee_id", "C-10001", "payee_id must be a company"),
    ("payee_id", "c-100001", "payee_id must be a company"),
    ("payee", "0x1234", "payee must be an address"),
    ("payee", "0x" + "0" * 40, "payee must not be the zero address"),
    ("regime", "UN", "regime must be US, EU or UK"),
    ("regime", "us", "regime must be US, EU or UK"),
    ("authority", "0x" + "1" * 40, "unknown field: authority"),
    ("list_edition", "2026-12-01", "unknown field: list_edition"),
    ("amount_wei", 0, "amount_wei must be a whole number"),
    ("amount_wei", "010", "amount_wei must be a whole number"),
    ("amount_wei", str(10**30 + 1), "amount_wei must be a whole number"),
    ("amount_wei", True, "amount_wei must be a whole number"),
    ("appeal_bond_wei", 0, "appeal_bond_wei must be"),
    ("appeal_bond_wei", str(AMOUNT + 1), "appeal_bond_wei must be"),
    ("on_indeterminate", "WAIT", "on_indeterminate must be REFUND or HOLD"),
    ("reference", "", "reference is required"),
    ("reference", "x" * 81, "reference must be at most 80"),
    ("reference", "Invoice {7}", "plain text on one line"),
    ("reference", "Invoice\n7", "plain text on one line"),
])
def test_field_refusals(env, field, value, msg):
    refused(env, T(env, **{field: value}), msg)


def test_parties_must_differ(env):
    e = env
    refused(e, T(e, payee=e.hex["payer"]), "the payee must not be the payer")
    refused(e, T(e, payee=e.hex["authority"]), "neither the payer nor the payee may be the authority")
    with e.vm.expect_revert("neither the payer nor the payee may be the authority"):
        call(e, "open_case", json.dumps(T(e)), who="authority", when=OPEN)


def test_the_authority_and_the_edition_come_from_the_contract(env):
    e = env
    t = e.c.totals()
    assert t["authority"] == e.hex["authority"] and t["edition"] == "2026-12-01" and t["editions"] == ["2026-12-01"]
    call(e, "open_case", json.dumps(T(e)), who="payer", when=OPEN)
    d = e.c.get_case(0)
    assert d["edition"] == "2026-12-01" and d["authority"] == e.hex["authority"]


@pytest.mark.parametrize("auth,edition,msg", [
    ("0x1234", "2026-12-01", "authority must be an address"),
    ("0x" + "0" * 40, "2026-12-01", "authority must not be the zero address"),
    ("0x" + "a" * 40, "2026-13-01", "edition must be a date"),
    ("0x" + "a" * 40, "1 Dec 2026", "edition must be a date"),
])
def test_constructor_refusals(direct_vm, direct_deploy, auth, edition, msg):
    with direct_vm.expect_revert(msg):
        direct_deploy(CONTRACT, auth, edition)


@pytest.mark.parametrize("windows,msg", [
    ({"funding": 10, "walk": 60, "appeal": 20}, "windows must give"),
    ({**WIN, "extra": 5}, "windows must give"),
    ({**WIN, "walk": 2}, "windows.walk must be 3 to 576000"),
    ({**WIN, "hold": 576001}, "windows.hold must be 3 to 576000"),
    ({**WIN, "funding": True}, "windows.funding must be"),
    ({**WIN, "appeal": "20"}, "windows.appeal must be"),
    ([10, 60, 20, 30], "windows must give"),
    ({**WIN, "appeal": 40, "hold": 30}, "windows.hold must be at least windows.appeal"),
])
def test_window_refusals(env, windows, msg):
    refused(env, T(env, windows=windows), msg)
