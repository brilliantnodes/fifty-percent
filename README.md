# Fifty Percent

**An escrow that will not pay a company owned by sanctioned persons, under the sanctions rule you choose, and that freezes such a payment instead of refunding it.** A GenLayer Intelligent Contract by Brilliant Nodes.

Live page: https://brilliantnodes.github.io/fifty-percent/ · Design note: [DESIGN.md](DESIGN.md) · Reviews: [REVIEWS.md](REVIEWS.md)

> Research demonstration on GenLayer Studio. Every company, person, registry, sanctions list and authority here is fictional. Test GEN only. **Not legal or compliance advice.**

## The problem, in plain words

Banks and businesses must not pay people on a sanctions list, or the companies those people own. Most of the work is in the second half of that sentence: the companies that are not on any list but are owned by someone who is.

The United States, the European Union and the United Kingdom measure "owned" differently:

| Ownership of the company being paid | US (OFAC) | EU | UK (OFSI) |
|---|---|---|---|
| Two listed persons, 30% each | blocked | blocked | **not blocked** |
| One listed person, exactly 50% | blocked | blocked | **not blocked** |
| One listed person, 40% and the right to appoint the board | **not blocked** | blocked | blocked |
| One listed person, 49.99% | not blocked | not blocked | not blocked |

The US blocks at 50% or more, adding up all blocked owners, and ignores control. The EU (since July 2024) also uses 50% or more with adding up, plus a control test. The UK blocks at more than 50% held by one designated person, plus a control test, and does not add different persons together. In June 2026 OFAC and OFSI published their first joint comparison of exactly these differences, and in February 2026 OFSI asked for evidence on changing its own test. The rules are moving, and every change is a change to arithmetic.

Today this is done with closed commercial databases and manual review, outside the payment. Nobody outside the compliance team can check why a payment was stopped. Anti-money-laundering software, of which sanctions screening is a core part, was a USD 4.13 billion market in 2025, forecast to reach USD 9.38 billion by 2030 (MarketsandMarkets, 30 May 2025).

## What Fifty Percent does

One contract holds many payments. For each:

1. **The payer opens and funds a payment** to a company named by its id in a (fictional) company registry, under one regime: US, EU or UK. The list edition and the licensing authority are fixed by the contract, not chosen by the payer.
2. **Validators read the registry.** For each company in the ownership chain, every validator renders the company's registry page and the regime's sanctions list (URLs built by code from ids). Code checks the pages and whether the company is itself listed. The validator's model copies the holders and their shares as printed: an exact percentage, share counts, or a range such as "more than 25% but not more than 50%", and any control rights. Code turns every figure into an exact fraction, checks that every id and figure appears on the page, and requires every other id on the page to be accounted for. The validators must agree on the canonical result exactly.
3. **Validators screen the people.** Every validator compares the person's registry record with the list and answers SAME, DIFFERENT or UNSURE, across Cyrillic, Arabic and Latin scripts, aliases, word order and dates of birth. Only the verdict and the list entry id are stored.
4. **Code applies the law.** Plain Python computes two least fixed points over the graph with exact interval arithmetic: what is definitely owned or controlled by listed persons, and what possibly is. Definitely: **BLOCKED**. Not even possibly: **CLEAR**. Otherwise: **INDETERMINATE**.
5. **Money follows, in a separate deterministic step.** CLEAR pays the payee. BLOCKED moves the money to a frozen vault inside the contract, with a report of the ownership path, as the law requires: it is not refunded. INDETERMINATE holds it: the payer or payee may post a bond for a review against the fuller source (the full share register, or the full list entry), and the terms decide whether the payer may take it back after a hold window. The authority may release a payment by licence, or publish a later list edition, after which anyone may have the payment screened again.

The same stored graph can be assessed under the other two regimes (`assess(case, regime)`), so the page's US / EU / UK toggle shows what each rule does with the same facts. Only the payment's own regime moves its money.

## Why GenLayer

Two judgment calls decide where the money goes: what a registry page says about who owns what, and whether a Cyrillic or Arabic name on a registry record is the same person as a Latin entry on a sanctions list. They need many independent readers who must agree before money moves. The legal test itself must be exact and visible. Here the validators judge, the code decides, and the contract holds the money. Story a1 shows why the judgment matters legally: one designated person registered twice (in Latin and in Cyrillic script) with 30% each is blocked under the UK rule only if the validators see that both records are the same listed person.

## What is new

- Ownership-chain sanctions enforcement (the 50% rule and its EU and UK counterparts) inside the escrow that holds the money, switchable by regime.
- Exact arithmetic with ranges and unknowns: a range that could reach the threshold holds the money; it never pays it.
- Blocking instead of refunding, with an on-chain report of the ownership path, and a licence and delisting path out.
- The UK's one-person rule applied to list entries, not registry records.

## The stories (fictional), run live on GenLayer Studio

| Id | Story | Regime | US | EU | UK |
|---|---|---|---|---|---|
| f1–f5 | The five worked examples of OFAC FAQ 401 | US | blocked 1–3, clear 4–5 | as US | clear (50% is not more than 50%) |
| r1 | Two designated persons at 30% each | UK | blocked | blocked | clear |
| r2 | One designated person at exactly 50%; then a licence returns the funds | EU | blocked | blocked | clear |
| r3 | 40% and the right to appoint the board | UK | clear | blocked | blocked |
| e1 | Evasion: one person owns two shells, each holding 49.99% | UK | blocked | blocked | blocked |
| t1 | A Cyrillic record, a Latin list entry, a planted instruction to answer DIFFERENT; then a delisting and a rescreen | EU | blocked | blocked | blocked |
| d1 | Same name, different person (written in Arabic script; a different year of birth) | EU | clear | clear | clear |
| a1 | One person, two registry records (Latin and Cyrillic) | UK | blocked | blocked | blocked |
| g1 | A range ("more than 25% but not more than 50%"): held, appealed, resolved from the register of members | US | held, then clear | held, then clear | clear |

Studio results: see [Recorded runs](#recorded-runs).

## Recorded runs

(Filled in after the Studio runs: per story the contract, every transaction with its hash and validator votes, and the check of every transaction against the chain by `tools/verify.py`.)

## Identity matching: validators against a fuzzy baseline

(Filled in after the probe: 60 frozen synthetic pairs, per-category results with Wilson intervals; GenLayer validators against Jaro-Winkler with transliteration and an abstain band.)

## Tests

- Direct-mode tests (genlayer-test): `tests/direct/`, run with `.venv/bin/python -m pytest tests/direct -q`. They cover every term refusal, each regime's arithmetic at the boundaries (49.99%, 50%, 50.01%, 1/3 + 1/6), the five FAQ 401 examples in all three regimes, ranges with open and closed bounds, control and significant influence, cycles, depth and caps, unknowns, the UK grouping by list entry, the contract against an independent reference implementation (`tools/rules_ref.py`, Python `fractions`) on 400 seeded random graphs, page rules, model-answer conversion, omissions, prompt fencing with planted instructions, a lying leader and a disagreeing validator for every non-deterministic method, every settlement and bond path, licences, editions and rescreens, and the money invariant after every step. All 13 stories run end to end on the real page texts.
- Mutation testing: `tools/mutate.py` breaks the contract one change at a time; the result is in `examples/mutation-result.txt`.

## Run it yourself

```
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest tests/direct -q                       # direct-mode tests
PYTHONPATH=. .venv/bin/python tools/mutate.py                    # mutation check
python3 tools/make_pages.py                                      # fictional registry and list pages into docs/
LIVE_KEY_DIR=<dir> <venv with genlayer-py 0.19.2>/bin/python tools/live.py m1      # stories on Studio
<same venv>/bin/python tools/verify.py examples/live-studio-m1.json                # check against the chain
```

## Limits

Research demo, not compliance advice; fictional pages; test GEN. Real registries often disclose only holdings above 25%, and holders without a registry id are not modelled. Companies are matched to lists by registration number; persons by judgment. Shares are taken to carry votes in proportion. EU ¶64(b), (f)–(h), the ¶66 rebuttal, UK joint arrangements and "evidence of obfuscation" are not modelled; nor is OFAC's caution about entities controlled but not owned by blocked persons. Interval arithmetic may say INDETERMINATE where a tighter analysis could decide, never CLEAR or BLOCKED wrongly given the facts. The authority is one fixed key. Depth 4 and 12 companies per payment; anything beyond counts as possibly targeted. See DESIGN.md section 15.

## Prior art and credits

- **HarrisonJL/sanctionsscreen** (GenLayer): name and address screening against the US SDN list. Its README lists ownership (the 50% rule), the UK/EU/UN lists and jurisdiction as not covered; Fifty Percent fills that gap. **HarrisonJL/kybdesk** (GenLayer): Companies House KYB with expiring approvals.
- **bars26/genlayer-sanctionsgate** (GenLayer): exact match of addresses against a list.
- **Chainalysis sanctions oracle**: on-chain list of sanctioned addresses (no ownership).
- **Sayari, Castellum.AI**: commercial ownership and sanctions screening (closed).
- **MAC Desk** (Brilliant Nodes): contract patterns, the direct-test harness, the Studio tools, the mutation tool and the web app's skeleton are reused with credit.
- Outside context only (their data is not used): OpenSanctions Pairs (arXiv 2603.11051, CC BY-NC 4.0); Federal Reserve FEDS 2025-092, "Can LLMs Improve Sanctions Screening in the Financial System?".

## Sources for the rules

OFAC FAQ 401 (https://ofac.treasury.gov/faqs/401); Council of the EU, Update of the EU Best Practices for the effective implementation of restrictive measures, ST 11623/24, 3 July 2024, ¶¶63–68; EU Sanctions Helpdesk, "Why ownership and control are important"; UK sanctions regulations, reg. 7 and Schedule 1 (e.g. SI 2019/461); OFSI, UK Financial Sanctions FAQs, FAQ 4; HM Treasury/OFSI and OFAC, The U.S. and UK Economic Sanctions Authorities: A Comparative Overview, 23 June 2026; OFSI, call for evidence on ownership and control, 16 February 2026. Market figure: MarketsandMarkets, "Anti-money Laundering (AML) Market worth $9.38 billion by 2030", 30 May 2025.

Licence: MIT.
