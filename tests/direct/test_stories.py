"""Every story end to end in direct mode, on the real page texts that tools/make_pages.py publishes: the walk, the settlement
in the story's own regime, and assess() for the other two regimes, against the expected table (DESIGN section 12) and the
independent reference (tools/rules_ref.py)."""
import pytest

from tests.direct.common import (  # noqa: F401
    accounts, env, mod, story_world, open_case, fund, walk, settle, case, credit, call, deliver, AMOUNT, BOND, ED, ED2, WIN, OPEN,
)
import stories as st
import rules_ref as ref

REGIMES = ("US", "EU", "UK")


def run_story(e, key):
    s = st.STORIES[key]
    e.world = story_world(key)
    open_case(e, regime=s["regime"], payee_id=s["payee"])
    fund(e)
    walk(e)
    return s, settle(e)


@pytest.mark.parametrize("key", st.ORDER)
def test_story_outcome_in_its_regime(env, key):
    s, out = run_story(env, key)
    assert out["result"] == s["expect"][s["regime"]], out
    d = case(env)
    assert d["state"] == {"BLOCKED": "BLOCKED", "CLEAR": "PAID", "INDETERMINATE": "HELD"}[out["result"]]
    assert set(d["nodes"]) == set(s["companies"]) | set(st.persons_of(s))


@pytest.mark.parametrize("key", st.ORDER)
def test_story_assessed_in_every_regime(env, key):
    s, _out = run_story(env, key)
    for r in REGIMES:
        a = env.c.assess(0, r)
        assert a["result"] == s["expect"][r], (r, a)
        assert a["result"] == ref.outcome(r, st.ref_graph(s, r)), r
        assert a["status"] == ref.statuses(r, st.ref_graph(s, r)), r
