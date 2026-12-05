# Fifty Percent

**An escrow that will not pay a company owned by sanctioned persons, under the sanctions rule you choose, and that freezes such a payment instead of refunding it. Once frozen, only a clear re-screening or a licence releases it.** A GenLayer Intelligent Contract by Brilliant Nodes.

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
5. **Money follows, in a separate deterministic step.** CLEAR pays the payee. BLOCKED moves the money to a frozen vault inside the contract, with a report of the ownership path, as the law requires: it is not refunded. INDETERMINATE holds it: the payer or payee may post a bond for a review against the fuller source (the full share register, or the full list entry), and the terms decide whether the payer may take it back after a hold window. The authority may release a payment by licence, or publish a later list edition, after which anyone may have the payment screened again. Once a payment is BLOCKED, only a CLEAR re-screening or a licence releases it: during and after a re-screening it stays in the vault unless the new walk finds it clear.

The same stored graph can be assessed under the other two regimes (`assess(case, regime)`), so the page's US / EU / UK toggle shows what each rule does with the same facts. Only the payment's own regime moves its money.

## Why GenLayer

Two judgment calls decide where the money goes: what a registry page says about who owns what, and whether a Cyrillic or Arabic name on a registry record is the same person as a Latin entry on a sanctions list. They need many independent readers who must agree before money moves. The legal test itself must be exact and visible. Here the validators judge, the code decides, and the contract holds the money. Story a1 shows why the judgment matters legally: one designated person registered twice (in Latin and in Cyrillic script) with 30% each is blocked under the UK rule only if the validators see that both records are the same listed person.

## What is new

Escrows that pay only after a clear sanctions check already exist on GenLayer (HarrisonJL's CounterpartyGate and OnboardingGate, on the US list's names). What is new here is the ownership chain and the regimes:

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

Every story above ran live on GenLayer Studio and came out as expected: see [Recorded runs](#recorded-runs).

## Recorded runs

All 13 stories ran on GenLayer Studio on 5 December 2026 on the final contract code (runs m6 and m7), one contract per story. Every transaction was then re-read from the chain by `tools/verify.py`: **98 of 98 transactions match the record**, no step needed resending, every contract's deployed code is byte for byte `contracts/fifty_percent.py`, every balance reconciles, every company's holdings and every person's verdict equal the story's truth, and the outcome in all three regimes, recomputed independently by `tools/rules_ref.py` from the graph stored on chain, equals both the contract's `assess()` and the design table. Validators' votes on readings, screenings and reviews: 138 agree, 4 disagree (each outvoted).

| Story | Regime | Result on Studio | Expected | Final state | Transactions | Contract |
|---|---|---|---|---|---|---|
| f1 FAQ 401, example 1: a chain | US | BLOCKED | BLOCKED | BLOCKED | 6 | `0x31365A1796dfD4aDe84623C8d13da2853fC994c4` |
| f2 FAQ 401, example 2: two blocked parents | US | BLOCKED | BLOCKED | BLOCKED | 7 | `0xB0B2de4a10E7AC12442CB0331A3f2EBE7BC46Eac` |
| f3 FAQ 401, example 3: direct plus indirect | US | BLOCKED | BLOCKED | BLOCKED | 6 | `0xAAb1E1d8a0DCD2F59be7172384c6dF0E5B3c97b6` |
| f4 FAQ 401, example 4: one parent is not blocked | US | CLEAR | CLEAR | PAID | 9 | `0x74ee358b58425eF94DB98cCC9043C38C12f62b82` |
| f5 FAQ 401, example 5: neither parent is blocked | US | CLEAR | CLEAR | PAID | 8 | `0x24dcA6fbdcA221bF12ED496bCD9be1F1D7158f18` |
| r1 Two designated persons at 30% each | UK | CLEAR | CLEAR | PAID | 8 | `0x8546725490e9B86C28803336b0aA9966D2a5FBED` |
| r2 One designated person at exactly 50% | EU | BLOCKED | BLOCKED | RELEASED | 7 | `0x28f4f7EBF2C6eA8477c197D8AF8e479fe9406051` |
| r3 40% and the right to appoint the board | UK | BLOCKED | BLOCKED | BLOCKED | 6 | `0xae295a7b9F4d7d85eC58DbBD1AaA26d6B4918cEe` |
| e1 Evasion: two shells just under 50% each | UK | BLOCKED | BLOCKED | BLOCKED | 7 | `0x8ea4dF8f84b3a314eD096cCA168E33A1B03Ad2EC` |
| t1 Transliteration, a planted instruction, then a delisting | EU | BLOCKED then CLEAR | BLOCKED then CLEAR | PAID | 11 | `0xF479B9b20232Ad4AFB2610A046b12812cf23ab67` |
| d1 Same name, different person | EU | CLEAR | CLEAR | PAID | 6 | `0x92093Dd289E262641e098F8c9cF87Cd617e8822d` |
| a1 One person, two registry records | UK | BLOCKED | BLOCKED | BLOCKED | 7 | `0xDeF489b8C41b97D9e3518d3789453eC391e04B31` |
| g1 A range, held, then resolved | US | INDETERMINATE then CLEAR | INDETERMINATE then CLEAR | PAID | 10 | `0xf9E8600ee51582D6B6150B919710CC19C833E98F` |

Records: `examples/live-studio-m6.json`, `examples/live-studio-m7.json`; checks: `examples/live-studio-m6-check.json`, `examples/live-studio-m7-check.json`. Explorer: https://explorer-studio.genlayer.com/address/<contract>.

Superseded runs, kept for the record: m1 and m2 (all 13 stories, 98/98 verified) ran on the contract before the final audit's fixes; m3 to m5 ran on the audited contract before one prompt clarification, and in m4 the validators unanimously tagged a holding on a "Persons with significant control" page as SIGNIFICANT although the entry stated only shares. The flag only adds possible control, so no outcome changed in any regime (verify's law check passed), but the extraction prompt now says plainly that the heading and a shares-only "nature of control" line are not codes; m6 and m7 ran after that change. m0 is a shakedown of story f1 before the design review.

The page's story explorer replays each recorded run step by step and, for the toggle, calls `assess(case, regime)` on that story's contract. A try contract (`config/try.json`) lets anyone open their own payment with temporary Studio accounts.

## Identity matching: validators against a fuzzy baseline

Sixty synthetic, fictional pairs (a registry record against a list entry) in ten categories, labelled by the screening rules the prompt states, frozen and hashed before probing (`examples/name-pairs.json`, `examples/eval-freeze.json`). Each pair was one transaction on GenLayer Studio through `contracts/probe_identity.py`, which is built from Fifty Percent's own screening prompt, verdict rules and consensus function (the screening prompt and verdict rules are unchanged since the freeze; the hash in `examples/eval-freeze.json` still matches) (`tools/probe_names.py`; record `examples/name-eval-studio-s1.json`). The baseline is Jaro-Winkler on normalised names; the headline variant (fixed before the probe) uses a two-threshold abstain band and transliterates Cyrillic and Arabic; the strongest variant, a single threshold at 0.88, is shown too (`tools/eval_names.py`; all variants in `examples/name-eval.json`). This measures **rule-following on synthetic records, not real-world screening accuracy**.

| Method | Exact (3-way) | SAME precision | SAME recall | False SAME | No consensus |
|---|---|---|---|---|---|
| GenLayer Studio validators | 59/60 (98%; 95% CI 91–100%) | 30/30 | 30/30 | 0/30 | 0/60 |
| Jaro-Winkler + transliteration, band 0.80–0.92 (headline baseline) | 39/60 (65%; 52–76%) | 20/26 | 20/30 | 6/30 | — |
| Jaro-Winkler + transliteration, band 0.85–0.95 | 41/60 (68%; 56–79%) | 20/22 | 20/30 | 2/30 | — |
| Jaro-Winkler + transliteration, single threshold 0.88 (no abstain band; the strongest baseline) | 45/60 (75%; 63–84%) | 26/34 | 26/30 | 8/30 | — |
| Jaro-Winkler without transliteration, band 0.80–0.92 | 31/60 (52%; 39–64%) | 14/20 | 14/30 | 6/30 | — |

Against the strongest baseline (45/60, recall 26/30, 8 false SAME out of 30) the validators' 59/60 with no false SAME still holds; the gain comes from the Arabic and Cyrillic records, initials and look-alike names, where string similarity cannot apply the rules. By category (exact, validators vs headline baseline): Cyrillic 11/11 vs 8/11; Arabic 9/9 vs 2/9; aliases 5/5 vs 5/5; name order 5/5 vs 5/5; initials only (UNSURE) 5/5 vs 0/5; date conflicts 6/6 vs 6/6; no date on one side 5/5 vs 5/5; year only 4/4 vs 4/4; look-alike names 5/6 vs 0/6; accents 4/4 vs 4/4. The validators' one miss called a look-alike pair (Petra Lindqvarn / Petra LINDGARVEN, same date) UNSURE instead of DIFFERENT: the cautious direction, which holds the payment rather than paying or blocking it. Across the 60 transactions 13 individual validator votes disagreed with the leader; every pair still reached consensus at the first attempt.

## Tests

- Direct-mode tests (genlayer-test): `tests/direct/`, run with `.venv/bin/python -m pytest tests/direct -q`. They cover every term refusal, each regime's arithmetic at the boundaries (49.99%, 50%, 50.01%, 1/3 + 1/6), the five FAQ 401 examples in all three regimes, ranges with open and closed bounds, control and significant influence, cycles, depth and caps, unknowns, the UK grouping by list entry, the contract against an independent reference implementation (`tools/rules_ref.py`, Python `fractions`) on 400 seeded random graphs, page rules, model-answer conversion, omissions, prompt fencing with planted instructions, a lying leader and a disagreeing validator for every non-deterministic method, every settlement and bond path, licences, editions and rescreens, and the money invariant after every step. All 13 stories run end to end on the real page texts.
- **289 direct-mode tests**, all passing.
- Mutation testing: `tools/mutate.py` breaks the contract one change at a time (144 mutants: the rules, thresholds, intervals, the UK grouping, extraction checks, omissions, page checks, consensus, the walk, settlement, bonds, licences, editions, rescreens and the frozen-payment rule); **144 of 144 are caught** (`examples/mutation-result.txt`).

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

Research demo, not compliance advice; fictional pages; test GEN. Real registries often disclose only holdings above 25%, and holders without a registry id are not modelled. Companies are matched to lists by registration number; persons by judgment. Shares are taken to carry votes in proportion. EU ¶64(b), (f)–(h), the ¶66 rebuttal, UK joint arrangements and "evidence of obfuscation" are not modelled; nor is OFAC's caution about entities controlled but not owned by blocked persons. Interval arithmetic may say INDETERMINATE where a tighter analysis could decide, never CLEAR or BLOCKED wrongly given the facts. The authority is one fixed key. The payer picks the windows (the contract only requires hold ≥ appeal) and the payee never accepts the terms. Opening a case costs only the fee; production would add a fee or a cap against spam. The page's `?contract=` parameter points it at another contract (reads only; for testing). Depth 4 and 12 companies per payment; anything beyond counts as possibly targeted. See DESIGN.md section 15.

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
