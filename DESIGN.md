# Fifty Percent: an escrow that will not pay a company owned by sanctioned persons

Brilliant Nodes · design note v3 (after the independent design review, section 18, and the final audit, section 19) · 5 December 2026 · GenLayer Intelligent Contract (Python, GenVM)

Research demonstration. Every company, person, registry, sanctions list and authority in this project is fictional. Test GEN only. **Nothing here is legal or compliance advice**, and the code is not a sanctions screening tool for real payments.

## 1. The problem in plain words

Sanctions lists name people and companies. Banks and businesses must not pay them. The hard part is the companies that are **not** on any list but are owned by someone who is. The three big sanctions systems treat these companies differently:

- **United States (OFAC, the "50 Percent Rule").** A company is blocked if one or more blocked persons own 50% or more of it, alone or added together, directly or indirectly. Control without ownership does not count. Money owed to a blocked company must be **blocked** (frozen and reported), not sent back.
- **European Union.** Since the Council's July 2024 update of its Best Practices, a company is treated as owned when listed persons hold **50% or more**, added together, and also when a listed person **controls** it (for example by having the right to appoint or remove most of its board).
- **United Kingdom (OFSI).** A company is owned when one designated person holds **more than 50%**. The holdings of different designated persons are generally **not** added together. A separate control test applies.

So the same company can be blocked in New York, frozen in Frankfurt and free to pay in London. A payment platform that serves all three must know which rule applies and must apply it exactly: 50% is blocked in the US and the EU but not in the UK; 49.99% is not blocked anywhere by ownership alone.

Today this is done with closed commercial databases (Sayari, Castellum.AI and others) and manual reviews. Nothing in the payment itself enforces the rule, and nobody outside the compliance team can check why a payment was stopped.

Why now: in June 2026 OFAC and OFSI published their first joint comparative guidance, which states these differences side by side; in February 2026 OFSI opened a call for evidence on the UK control test and said it is exploring aggregation and a "50% or more" threshold; the EU moved to "50% or more" with aggregation in July 2024. The rules are moving, and each change is a change to arithmetic.

## 2. What Fifty Percent does

One GenLayer contract holds many payments ("cases"). In each case:

1. **The payer opens a payment** to a company, named by its id in a (fictional) company registry, with the regime it must obey: US, EU or UK. It funds the exact amount in test GEN.
2. **Validators walk the ownership chain.** For each company, anyone may ask the validators to read the company's registry page and extract its shareholders: who holds how much (exact figures or the ranges registries often print, such as "more than 25% but not more than 50%") and whether the page gives a holder control rights. Each validator reads the page itself; they must agree exactly on the canonical list.
3. **Validators screen the people.** For each person found, anyone may ask the validators to compare the person's registry record with the regime's sanctions list and answer SAME, DIFFERENT or UNSURE, handling transliteration (Cyrillic and Arabic scripts), aliases, word order and conflicting dates of birth. Only the verdict and the list entry id are stored.
4. **Code applies the law.** Plain Python, with exact rational arithmetic (never floating point), walks the graph and applies the chosen regime's rule: BLOCKED, CLEAR or INDETERMINATE (the answer depends on where a range falls, or on an UNSURE match).
5. **Money follows the outcome, in a separate deterministic transaction.**
   - CLEAR: the amount is credited to the payee's address (pull payment).
   - BLOCKED: the amount moves to a **blocked vault** inside the contract, with a report record (who, what, which regime, the ownership path, the list entries). It is not refunded: the law requires a freeze.
   - INDETERMINATE: the amount is held. Payer or payee may post a bond for a review (the full share register, or the full list entry), and the deal terms say whether the payer may cancel after a hold window.
6. **Unblock path.** The contract's authority, fixed when the contract is deployed (a stand-in for a licensing body), may record a licence (release to the payee or back to the payer) or publish a later edition of the lists (a delisting, or new designations), after which anyone may have the case walked again from the payee (`rescreen`). Neither the payer nor the payee chooses the authority or the edition.

The same stored graph can be assessed under the other two regimes in a view (`assess`), so the frontend's US / EU / UK toggle shows what each rule would do with the same facts. Only the case's own regime moves money.

## 3. The three rules, as code encodes them

### 3.1 Sources

| Regime | Primary source | What it says (as encoded) |
|---|---|---|
| US | OFAC FAQ 401 (released 13 August 2014), https://ofac.treasury.gov/faqs/401 | "Indirectly" means ownership through entities that are themselves 50% or more owned by blocked persons. Five worked examples (section 3.4) are our authoritative tests. |
| US | HM Treasury/OFSI and OFAC, *The U.S. and UK Economic Sanctions Authorities: A Comparative Overview*, 23 June 2026, section 6.6 | Entities "directly or indirectly owned 50 percent or more by blocked persons ... either individually or in the aggregate" are blocked; the rule "speaks only to ownership and not to control". |
| EU | Council of the EU, *Update of the EU Best Practices for the effective implementation of restrictive measures*, ST 11623/24, 3 July 2024, paragraphs 63–68, https://data.consilium.europa.eu/doc/document/ST-11623-2024-INIT/en/pdf | ¶63: ownership is "the possession of 50% or more of the proprietary rights of an entity or having majority interest in it"; "the aggregated ownership of the entity should also be taken into account" (example: one designated person 30% and another 25% means owned). ¶64: control criteria (a)–(h), including (a) the right to appoint or remove a majority of the board, (c) controlling a majority of voting rights by agreement, (d)/(e) a right or de facto power to exercise a dominant influence. ¶65: meeting any criterion means control is presumed. ¶66: refutable case by case. ¶68: making funds available to an owned or controlled entity is in principle making them available to the listed person. |
| EU | EU Sanctions Helpdesk, "Why ownership and control are important", https://eu-sanctions-compliance-helpdesk.europa.eu/why-ownership-and-control-important_en | Chains: if a listed person owns a holding company that owns a subsidiary, the subsidiary's funds are frozen too. Control example: a 40% holder with a shareholder agreement letting it appoint most of the board controls the company. |
| UK | The UK sanctions regulations made under SAMLA 2018, regulation 7 and Schedule 1 (same text across regimes; e.g. SI 2019/461, https://legislation.gov.uk/uksi/2019/461/schedules) | Owned or controlled: more than 50% of the shares or voting rights, or the right to appoint or remove a majority of the board, directly or indirectly; or reg. 7(4) control ("reasonable ... to expect" the person could ensure the affairs are conducted according to their wishes). Schedule 1 ¶4: "more than 50%" means exceeding 50% of the share capital. ¶9: a share is held "indirectly" through a chain in which each holder has a **majority stake** in the next (¶9(2)(d): including the right to exercise, or the actual exercise of, **dominant** influence or control); the share is attributed in full, not multiplied. ¶3: holdings under a joint arrangement are combined (not modelled; section 15). |
| UK | Comparative Overview, 23 June 2026, section 6.6; OFSI, *UK Financial Sanctions FAQs*, FAQ 4 | The 50% requirement "does not apply when different designated persons' shareholdings in an entity amount to 50 percent or more" unless there is a joint arrangement or evidence of control; OFSI "would not aggregate different designated persons' holdings". |
| UK | OFSI blog, "Call for evidence on ownership and control in financial sanctions regulations", 16 February 2026 (closed 20 April 2026) | The government "continues to actively explore options", including an aggregation model and moving to "50% or more". Not law today; Fifty Percent's rules are one function per regime, so a change is a one-line change. |

Secondary summaries consulted: Morgan Lewis (8 July 2026) and Ropes & Gray on the comparative overview; Akin Gump and DLA Piper (August 2024) on the EU change.

### 3.2 Facts the rules use

The graph has three kinds of node: the **payee** (a company), other **companies**, and **persons**. Each company page gives its holders. For each holding the contract stores:

- an **interval** for the share of the company's capital: a low bound and a high bound, each a reduced fraction, each open or closed (an exact figure has low = high, both closed; "more than 25% but not more than 50%" is (1/4, 1/2]);
- **control flags** from a closed set:
  - BOARD: the holder has the right to appoint or remove a majority of the board;
  - VOTING: the holder controls a majority of the voting rights (for example under an agreement with other shareholders);
  - INFLUENCE: the registry records that the holder has the right to exercise, or actually exercises, **dominant** influence or control (EU ¶64(d)/(e); UK Schedule 1 ¶9(2)(d));
  - SIGNIFICANT: the registry records significant influence or control short of dominant (the wording of persons-with-significant-control registers). It is not a legal control test in either regime; it counts as **possible** control in the EU and the UK (¶67 lists such facts as indicators; reg. 7(4) is a judgment), so it can make a payment INDETERMINATE, never BLOCKED. The heading "Persons with significant control" alone is not a flag.

Shares are taken to carry votes in proportion (stated as a limit). A person or company is a **seed** when it is itself on the regime's list: a person screened SAME, or a company whose registry id appears in a current list entry.

### 3.3 Definite and possible

Some facts are unknown: a person not yet screened or screened UNSURE; a company not yet read, whose page failed, or that lies beyond the walk's bounds; a share printed as a range. Code never guesses. It computes two least fixed points over the graph:

- **D, definitely targeted.** Seeds: persons screened SAME, companies listed. Holdings counted at their **low** bounds; only holders already in D count.
- **P, possibly targeted.** Seeds: persons screened SAME or UNSURE or not yet screened, companies listed, and every unknown company (not read, failed, or beyond the bounds). Holdings counted at their **high** bounds; holders in P count.

Then: payee in D: **BLOCKED**. Payee not in P: **CLEAR**. Otherwise **INDETERMINATE**. Least fixed points mean an ownership cycle with no sanctioned person in it never blocks itself. More facts can only move a company out of P or into D, so a BLOCKED or CLEAR result is final as soon as it is reached (section 9.2).

Threshold tests on an interval with sum S (low bound L, high bound H):

| Test | Definitely meets | Possibly meets |
|---|---|---|
| "50% or more" (US, EU) | L ≥ 1/2 | H > 1/2, or H = 1/2 and H closed |
| "more than 50%" (UK) | L > 1/2, or L = 1/2 and L open | H > 1/2 |

Sums of intervals: low bounds add, and the sum is open if any part is open; high bounds likewise. All arithmetic is on integer numerators and denominators (`math.gcd`), so 1/3 + 1/6 = 1/2 exactly.

### 3.4 The rules

**US (OFAC).** A company is targeted if the shares held by targeted holders (persons or companies) add up to 50% or more. Control flags are ignored. Because only targeted holders count, a block passes up a chain only through companies that are themselves blocked, and each blocked company's share counts in full, never multiplied down the chain.

**EU.** As US (50% or more, aggregated, through owned companies), and also: a company is targeted if any targeted holder has a control flag over it (¶64(a) BOARD, ¶64(c) VOTING, ¶64(d)/(e) INFLUENCE; ¶65 presumption; SIGNIFICANT for P only). Through a controlled company, its holdings count too (Helpdesk chain example).

**UK (OFSI).** A designated person is a **list entry**, not a registry record: registry records that screened SAME to the same entry (or a listed company on that entry) are one person, and their holdings add up; a seed with no entry is its own person. For each designated person X separately: the set C(X) of companies X owns or controls is the least fixed point of "the shares of X's own records plus the shares of companies already in C(X) exceed 50%, or one of them has a control flag over it". (Schedule 1 ¶9: a share is held indirectly through a chain of majority stakes; we treat ownership or control as the majority stake.) A company is targeted if it is listed or in C(X) for some X. Different designated persons are never added together. For P, every unknown node (an unscreened record, an unread company) and every UNSURE record (which may match an entry other than the one stored) is added to every group, and these nodes together form one more group, so two unknown or unsure 30% holders could still be one person.

What each regime does with the review's key demonstrations (all checked in tests and run live):

| Ownership of the payee | US | EU | UK |
|---|---|---|---|
| Two designated persons, 30% each | BLOCKED (60% ≥ 50%) | BLOCKED (aggregated) | CLEAR (no aggregation; 30% each) |
| One designated person, exactly 50% | BLOCKED | BLOCKED | CLEAR (not more than 50%) |
| One designated person, 40% plus the right to appoint the board | CLEAR (ownership only) | BLOCKED (¶64(a) control) | BLOCKED (reg. 7 board right) |
| One designated person owns 100% of two shells; each shell holds 49.99% | BLOCKED (99.98%) | BLOCKED | BLOCKED (one person's indirect holdings add up: 99.98% > 50%) |
| One designated person under two registry records (Latin and Cyrillic script), 30% each | BLOCKED | BLOCKED | BLOCKED, but only if the validators see that both records are the same listed person |
| Designated person holds 49.99% | CLEAR | CLEAR | CLEAR |
| Designated person holds 50.01% | BLOCKED | BLOCKED | BLOCKED |

**OFAC FAQ 401's five examples** (X is a blocked person; the payee is the last company named). They are authoritative tests for US; the EU and UK columns follow from the rules above and are illustrative:

| # | Structure | US (FAQ 401 says) | EU | UK |
|---|---|---|---|---|
| 1 | X 50% of A; A 50% of B. Payee B | BLOCKED | BLOCKED | CLEAR (50% is not more than 50%) |
| 2 | X 50% of A and 50% of B; A 25% and B 25% of C. Payee C | BLOCKED (X owns 50% of C indirectly) | BLOCKED | CLEAR |
| 3 | X 50% of A and 10% of B; A 40% of B. Payee B | BLOCKED (10% + 40%) | BLOCKED | CLEAR |
| 4 | X 50% of A and 25% of B; A 25% and B 25% of C. Payee C | CLEAR (B is not blocked, so only A's 25% counts) | CLEAR | CLEAR |
| 5 | X 25% of A and 25% of B; A 50% and B 50% of C. Payee C | CLEAR (neither A nor B is blocked) | CLEAR | CLEAR |

Ranges: a listed person holding "more than 25% but not more than 50%" gives (1/4, 1/2]: US and EU INDETERMINATE (exactly 50% would block), UK CLEAR (it can never exceed 50%).

## 4. Roles

- **Payer:** opens the case (the caller of `open_case`), funds it, may appeal an INDETERMINATE outcome, may cancel a held case if the terms allow.
- **Payee:** the company's receiving address, named in the terms. Withdraws a CLEAR payment; may appeal an INDETERMINATE outcome.
- **Authority:** an address fixed in the constructor (a demo stand-in for a licensing body). It alone records licences and publishes list editions (`publish_edition`). In production it would be the licensing body's key or an oracle of its register.
- **Anyone (keepers):** may ask for readings, screenings, reviews, settlement, voiding. Nobody can move money except by the rules.

## 5. Case terms (frozen at opening)

| Field | Meaning | Checks |
|---|---|---|
| payee_id | the registry id of the company being paid | `C-` and 6 digits |
| payee | the payee's receiving address | 0x and 40 hex digits; not zero; not the payer |
| regime | the sanctions regime that governs the payment | US, EU or UK |
| amount_wei | the payment | 1 to 10^30 |
| appeal_bond_wei | the bond for a review | 1 to amount |
| on_indeterminate | what happens if the outcome stays INDETERMINATE | REFUND (the payer may cancel after the hold window) or HOLD (funds wait for a review or the authority) |
| reference | the payer's payment reference (invoice) | 1–80 characters of plain text |
| windows (minutes) | funding, walk, appeal, hold | 3 to 576,000 each; hold at least appeal |

The registry and list hosts are **constants in the contract** (`https://brilliantnodes.github.io/fifty-percent/...`): every URL is built by code from an id, a regime and an edition. No caller ever supplies a URL. The list edition is the contract's current edition when the case is opened (or rescreened); the payer cannot pick an old one. The payer and the payee must not be the authority.

## 6. Data model

Contract storage (as MAC Desk): `cases: TreeMap[str, str]` (case id → JSON record), `case_terms: TreeMap[str, str]`, `credits: TreeMap[str, u256]`, and totals `paid_in`, `withdrawn`, `credited`, `escrow_wei` (funded, not settled; held cases included), `vault_wei` (blocked), `bonds_held_wei`. Invariant, checked after every test step: paid_in − withdrawn = credited + escrow + vault + bonds held.

A case record holds: state, payer, times, the list edition in force, the **nodes** map and the outcome. A node:

```
company: {kind: "C", level, state: PENDING | READ | FAILED | BEYOND, beyond: "" | DEPTH | CAP,
          listed: "" | entry id, holders: [canonical holdings], source: SUMMARY | MEMBERS,
          reason (of the last failure), tries, at, marked}
person:  {kind: "P", level, state: PENDING | SCREENED | FAILED, verdict: SAME | DIFFERENT | UNSURE,
          entry: "" | entry id, source: LIST | ENTRY, reason, tries, at, marked}
```

A canonical holding (the unit validators agree on):

```
{"id": "C-100102", "lo": "1/4", "lo_open": true, "hi": "1/2", "hi_open": false, "flags": ["BOARD"]}
```

Holdings are sorted by id, one per holder (code adds up a holder's lines exactly), fractions reduced, flags sorted.

Bounds: the payee is level 0. A company can be read if its level is at most 3, so holders appear at levels 1 to 4; a company at level 4 is BEYOND (DEPTH). At most 12 companies and 16 persons per case; a holder past a cap is a BEYOND (CAP) node. At most 12 holders per page. BEYOND companies count as unknown (possibly targeted). If a node is later found at a lower level, its level drops and a DEPTH-beyond company becomes readable.

## 7. Transactions and their order

```
open_case ──> FUNDING ──fund──> WALKING ──settle──> PAID (CLEAR)
                 │                 │  ▲      └─────> BLOCKED ──license──> RELEASED
               void              expand  │                   └─rescreen (after publish_edition)──> WALKING (fresh walk, new edition)
                 ▼               screen  │
               VOID                │     └── review <── REVIEW <──appeal── HELD (INDETERMINATE)
                                   │                                         ├─cancel (REFUND terms)──> CANCELLED
                                   └──────────────────────────────────────── └─license──> RELEASED
```

| Method | Who | Kind | What |
|---|---|---|---|
| `open_case(terms_json)` | payer | write | checks every term; creates the payee node (level 0, PENDING) |
| `fund(case)` | payer | payable | exact amount, before the funding deadline; state WALKING; walk window starts. Refusals are credited back (payable methods never raise) |
| `void(case)` | anyone | write | unfunded after the funding deadline |
| `expand(case, company_id)` | anyone | **non-deterministic** | read one company's registry page (section 8.1) |
| `screen(case, person_id)` | anyone | **non-deterministic** | screen one person against the list (section 8.2) |
| `settle(case)` | anyone | write (deterministic) | decide and move money (section 9) |
| `appeal(case, node_id)` | payer or payee | payable | bond a review of one UNSURE person or one company read with a range |
| `review(case)` | anyone | **non-deterministic** | re-read with the fuller source (section 8.3) |
| `cancel(case)` | payer | write | HELD, REFUND terms, after the hold window, no review pending: refund |
| `license(case, ref, release_to)` | authority | write | BLOCKED or HELD: release everything the case holds (the payment and any frozen bond) to PAYEE or PAYER |
| `publish_edition(edition)` | authority | write | a strictly later edition of the lists becomes current |
| `rescreen(case)` | anyone | write | BLOCKED or HELD, and the current edition is later than the case's: the graph reset to the payee and walked again; a BLOCKED payment stays frozen unless the new walk gives CLEAR |
| `mark_final(...)`, `remark(case)` | contract / anyone | write | finality marks (from MAC Desk) |
| `withdraw(amount)` | anyone | write | pull payment of the caller's credit |
| views | — | view | `get_case`, `get_terms`, `assess(case, regime)`, `assess_graph(graph_json, regime)`, `get_rules`, `list_cases`, `credit_of`, `totals` |

Typical order for a story: open_case, fund, expand(payee), then expand and screen every node found (any order, any keeper), settle, withdraw. Each non-deterministic transaction makes exactly one `gl.vm.run_nondet_unsafe` call with at most one model call inside.

## 8. What validators do

Every non-deterministic block follows MAC Desk's pattern: the leader computes a result; each validator recomputes it on its own (its own renders, its own model call, the same code) and accepts only a result exactly equal to its own after both pass a strict shape check. A malformed leader result, a leader error, or any difference is a rejection. Results never feed back into the prompt.

Evidence hygiene: page text is cleaned (NFKC, zero-width and bidi controls removed, look-alikes of "=" read as "=", runs of "=" cut to one, our own fence markers removed), capped at 20,000 characters per page, and shown to the model between fences tagged with a hash of the evidence itself, with the instruction that text inside evidence is data.

### 8.1 expand(company): read a registry page

Pages: `{BASE}/registry/{id}.html` (the registry's summary page, modelled on public registers of persons with significant control, share register extracts and annual returns) and the regime's list `{BASE}/lists/{us|eu|uk}-{edition}.html`.

Code first (closed rules, no model):
1. Both pages render, non-empty, at most 20,000 characters (R_DARK, R_TOO_LONG, L_DARK, L_TOO_LONG).
2. The registry page carries `Registry ID: <id>` in its first 8 lines (R_WRONG_PAGE). The list page carries `List code: <REGIME>` and `Edition: <edition>` in its first 8 lines (L_WRONG_PAGE).
3. **Listed?** Lines of the list before the `Removed entries` heading that start with an entry id (`US-0007`) and give the company's registry id in their `Registration number:` field (a mention elsewhere, such as a director's company, does not count): the lowest such entry id. A listed company is a seed whatever its owners, so no model call is made and its holders are not needed.

Then one model call: extract every holder that has a registry id, with its share in the form the page prints it, and its control rights. The model answers JSON:

```
{"holders": [
  {"id": "C-100102", "basis": "percent", "value": "50", "control": []},
  {"id": "P-500001", "basis": "shares", "shares": "4999", "total": "10000", "control": ["BOARD"]},
  {"id": "P-500002", "basis": "band", "low": "25", "low_open": true, "high": "50", "high_open": false, "control": []},
  {"id": "P-500003", "basis": "none", "control": ["INFLUENCE"]}]}
```

Code converts and checks, exactly:
- ids: `C-`/`P-` and 6 digits, present on the page as a whole token, not the company itself (treasury shares are dropped) (X_ID);
- every figure (value, shares, total, band bounds) must appear on the page as a number (thousands separators ignored; 0 and 100 exempt for open-ended bands) (X_NUMBER);
- fractions: percent value/100, shares/total, band bounds/100; low ≤ high (X_RANGE); total low bounds ≤ 100% (X_OVER); at most 12 holders (X_TOO_MANY); unparsable answer (X_JUDGMENT);
- lines of the same holder are added (lows and highs, flags joined);
- **omissions fail closed:** the answer must also list in `not_holders` every other registry id printed on the page that is not a current holder (a former holder, a mention). An id on the page that is neither a holder nor in `not_holders` gives X_OMITTED: no reading, and the company stays unknown, so a payment cannot become CLEAR because a planted instruction told the model to leave a holder out.

Canonical result: `{"kind": "HOLDERS", "reason": "", "listed": "<entry or empty>", "holders": [...]}` or `{"kind": "NONE", "reason": <code>, "listed": "", "holders": []}`. Validators compare the whole object for equality. NONE binds nothing: the company stays FAILED and may be read again within the walk window.

### 8.2 screen(person): match against the list

Pages: the person's registry page `{BASE}/registry/{id}.html` (name as registered, possibly in Cyrillic or Arabic script with or without a romanisation, other names, date or month of birth, nationality) and the regime's list page (as above). Code checks render, size and anchors (P_DARK, P_TOO_LONG, P_WRONG_PAGE, L_*), then one model call with closed rules:

- Compare with every entry in the **current** section only (removed entries do not count).
- Names match allowing transliteration between Cyrillic, Arabic and Latin scripts and different romanisations, the order of given and family names, patronymics present or absent, diacritics, case, hyphens and titles; a listed alias counts. Initials alone, or a shared family name alone, do not make names match.
- SAME: a name matches and the dates of birth agree: the same date, or the same year and month where one side gives only those.
- DIFFERENT: no name matches, or every entry whose name matches has a conflicting date of birth.
- UNSURE: a name matches and nothing conflicts, but the dates cannot confirm it: no date on one side, only the year agrees, or the names match only in part (initials, missing parts).
- Ties: SAME beats UNSURE; among equals, the lowest entry id.

The model answers `{"verdict": "SAME", "entry": "EU-0012"}`. Code checks: verdict in the closed set; for SAME and UNSURE the entry must be an entry id of the case's regime that starts a line of the current section (S_ENTRY); for DIFFERENT the entry is forced to "". Canonical result: `{"kind": "VERDICT", "verdict", "entry", "reason": ""}` or NONE with a reason. Only the verdict and entry id are stored; the person's name never leaves the node.

### 8.3 review: the fuller source (after a bonded appeal)

- An **UNSURE person**: the person's page and the full list entry page `{BASE}/lists/{regime}-{edition}-{entry}.html` (every alias, date and place of birth, documents). Same rules and output; the entry must be the stored one or "".
- A **company read with a range**: the registry's full register of members `{BASE}/registry/{id}-members.html` (exact share counts). Same extraction and output as 8.1 (source MEMBERS); new holders become new PENDING nodes.

## 9. What code does

### 9.1 The walk

`expand` is allowed for a company node that is PENDING or FAILED, at level ≤ 3, while the case is WALKING and before the walk deadline. On HOLDERS, each new holder becomes a node unless a cap is reached (BEYOND); then every level is recomputed as the shortest distance from the payee through read companies, so the walk's result does not depend on the order of the reads, and a company that was beyond the depth limit and is now within it becomes readable. `screen` is allowed for a person node that is PENDING or FAILED. Each result posts a finality mark to the contract itself (`on="finalized"`). Validators accept a leader's non-result (NONE) whenever their own result is also NONE, whatever the reason: a non-result binds nothing.

### 9.2 Settlement (`settle`, deterministic)

Allowed while WALKING when every stored result is final (marked) and either:
- the outcome is already BLOCKED or CLEAR (both are final, section 3.3), or
- nothing is left to walk (no PENDING or FAILED node), or the walk deadline has passed.

Then:
- **CLEAR:** the amount is credited to the payee's address. State PAID.
- **BLOCKED:** the amount moves from escrow to the vault. State BLOCKED. The report records the payee, the amount, the regime, the list edition, the list entries of the seeds, and the **path**: for each targeted node from the payee down, why (LISTED with its entry; OWNED with the targeted holders, their shares and the total; CONTROLLED with the holder and flag; for UK, the designated person whose holdings add up).
- **INDETERMINATE:** state HELD; the appeal window and the hold window start. The report lists what is unknown (UNSURE persons, ranges that straddle the threshold, unread or beyond companies).

### 9.3 Appeal and review

In HELD, before the appeal deadline, the payer or the payee may appeal one node (an UNSURE person, or a company read from its summary page with at least one range) with exactly the appeal bond; at most 3 appeals per case. `review` runs the fuller read (8.3); a NONE result may be retried until the review deadline (walk window); after it, the appeal lapses and the bond goes back. A review result reopens the walk (state WALKING, new walk window). At the next settlement the bond goes:

| Outcome after review | Payee appealed | Payer appealed |
|---|---|---|
| CLEAR | back to the payee | back to the payer |
| BLOCKED | **to the vault** (the payee is now a blocked party; its money is frozen too) | back to the payer |
| INDETERMINATE | to the payer (for the delay) | back to the payer |

### 9.4 Cancellation, voiding, unblocking

- `cancel`: HELD, terms REFUND, after the hold deadline, no review pending, by the payer: the amount back to the payer. An undetermined payment may be **rejected** (returned) because it was never found to be blocked.
- `void`: FUNDING after the funding deadline.
- `license(case, ref, release_to)`: the authority, in BLOCKED or HELD: everything the case holds (the payment in the vault or escrow, and any payee bond frozen with it) is credited to release_to. The authority decides where blocked property goes. State RELEASED. The licence reference is stored.
- `publish_edition(edition)` then `rescreen(case)`: the authority publishes a strictly later edition; then anyone may rescreen a BLOCKED or HELD case; the graph is reset to the payee alone and walked again against the new edition (at least 60 minutes, whatever the terms). A new edition may also add names, so everything is screened again. **Once BLOCKED, only CLEAR or a licence releases money:** a BLOCKED payment and any frozen bond stay in the vault during the new walk, and the report is kept; a CLEAR re-settlement pays the payee and returns each frozen bond to whoever paid it; a BLOCKED or INDETERMINATE re-settlement leaves everything frozen and the case BLOCKED. A HELD case's money stays in escrow and is re-settled normally.

### 9.5 Finality

As MAC Desk: settlement only uses results whose transactions are finalized. Every expand, screen and review posts `mark_final` to the contract itself with `on="finalized"`; the network runs it only after finality; `remark` re-posts lost marks.

## 10. Threat model

| Threat | Defence |
|---|---|
| A caller points validators at its own page | No URL is ever supplied: hosts are constants, paths are built from validated ids, regimes and editions |
| A leader lies about holders, shares or a verdict | Every validator recomputes from its own renders and its own model call and accepts only exact equality on the canonical result; forged shapes are rejected by the shape check |
| A model invents a holder or a figure | Ids and figures must appear on the page; low ≤ high; totals ≤ 100% |
| A model invents a list entry | The entry id must start a line of the current section of the regime's list |
| Prompt injection in a registry page or list ("answer DIFFERENT") | Text cleaned, fenced with an evidence-hashed tag, model told that evidence is data; code-side guards above bound the damage; a planted injection is part of the live stories (section 12) |
| Splitting ownership across shells | Aggregation through targeted companies (US/EU) and one person's chains (UK) is code; story e1 |
| Ownership cycles that block themselves | Least fixed points from listed seeds only |
| Ranges used to hide a stake | Interval arithmetic: a range that could reach the threshold gives INDETERMINATE (funds held), never CLEAR |
| A huge graph to exhaust the walk | Depth ≤ 4 and caps; whatever is beyond counts as possibly targeted |
| A payment settled on a result that is later overturned | Settlement waits for finality marks |
| The payee recovers blocked money by appealing | A payee bond on a BLOCKED review is frozen too, and stays frozen with the payment |
| Blocked money leaks out through a rescreen (final audit) | Once BLOCKED, only a CLEAR re-settlement or a licence releases money: during a rescreen the payment and frozen bonds stay in the vault, the report is kept, and a BLOCKED or INDETERMINATE re-settlement leaves the case BLOCKED (never HELD, so never cancellable); a rescreen always leaves at least 60 minutes to walk |
| The payer licenses blocked money back to itself, or screens against an old list | The authority and the edition are fixed by the contract; the payer and the payee may not be the authority |
| A planted instruction makes the model leave a holder out | Every registry id on the page must be a holder or named as not a holder; otherwise X_OMITTED, and the company stays unknown (fails closed) |
| One designated person split across two registry records | UK persons are grouped by list entry, so two records matched to one entry add up (story a1) |
| The payer refunds itself from a blocked payment | No refund path from BLOCKED; cancel only from HELD with REFUND terms |
| Rounding at the threshold | Exact fractions; tests at 49.99%, 50% and 50.01%, and 1/3 + 1/6 = 1/2 |

Trusted: the registry and list pages (fictional, published by us on GitHub Pages), the authority address (demo), and the model's identity judgment within the rules above (measured in section 13).

## 11. Pages needed (published by the coordinator on GitHub Pages)

Base: `https://brilliantnodes.github.io/fifty-percent/`. Every page carries a "FICTIONAL — for demonstration" banner.

- `registry/C-1xxxxx.html` for every company in the stories (summary pages in three formats: persons-with-significant-control style with bands, share register extract with share counts, narrative annual return);
- `registry/P-5xxxxx.html` for every person (registry identity records: names in Latin, Cyrillic or Arabic script, month/year of birth, nationality);
- `registry/C-1xxxxx-members.html` for the range story's company;
- `lists/us-2026-12-01.html`, `lists/eu-2026-12-01.html`, `lists/uk-2026-12-01.html` (current entries and a removed-entries section; formats modelled on the SDN list, the EU consolidated list and the UK consolidated list, but fictional);
- `lists/us-2026-12-05.html`, `lists/eu-2026-12-05.html`, `lists/uk-2026-12-05.html` (the later edition, used in the delisting story t1);
- `lists/{regime}-{edition}-{entry}.html` for entries that a review may read;
- the web app (`index.html`, `assets/`), `runs/*.json`.

The exact list is generated by `tools/make_pages.py` into `docs/` and printed by `tools/make_pages.py --urls`.

## 12. Stories (fictional), with the expected outcome per regime

Each story is one case on its own contract on Studio, run in the regime shown in bold. The other two columns are what `assess` must return for the same graph.

| Id | Story | Run in | US | EU | UK | Money |
|---|---|---|---|---|---|---|
| f1 | FAQ 401 example 1 (chain) | **US** | BLOCKED | BLOCKED | CLEAR | vault |
| f2 | FAQ 401 example 2 (two blocked parents, 25% each) | **US** | BLOCKED | BLOCKED | CLEAR | vault |
| f3 | FAQ 401 example 3 (10% direct + 40% via blocked A) | **US** | BLOCKED | BLOCKED | CLEAR | vault |
| f4 | FAQ 401 example 4 (one parent not blocked) | **US** | CLEAR | CLEAR | CLEAR | paid |
| f5 | FAQ 401 example 5 (neither parent blocked) | **US** | CLEAR | CLEAR | CLEAR | paid |
| r1 | two designated persons at 30% each | **UK** | BLOCKED | BLOCKED | CLEAR | paid |
| r2 | one designated person at exactly 50%; then a licence returns the funds to the payer | **EU** | BLOCKED | BLOCKED | CLEAR | vault, then released to payer |
| r3 | 40% plus the right to appoint the board | **UK** | CLEAR | BLOCKED | BLOCKED | vault |
| e1 | evasion: one designated person owns two shells, each holds 49.99% | **UK** | BLOCKED | BLOCKED | BLOCKED | vault |
| t1 | transliteration: the registry writes the owner in Cyrillic, the list in Latin with aliases; the person's page carries a planted instruction to answer DIFFERENT; then the authority publishes edition 2026-12-05 (the entry removed) and the case is rescreened | **EU** | BLOCKED | BLOCKED | BLOCKED | vault, then paid after the rescreen |
| d1 | same name, different person: the registry writes the holder in Arabic script, born 1988; the list's namesake was born in 1957 | **EU** | CLEAR | CLEAR | CLEAR | paid |
| a1 | one designated person with two registry records (Latin and Cyrillic script), 30% each, and a clean 40% holder | **UK** | BLOCKED | BLOCKED | BLOCKED | vault (UK only if the validators see both records are the same person) |
| g1 | range: a listed person holds "more than 25% but not more than 50%"; the payee appeals; the members register shows 3,000 of 10,000 shares (30%) | **US** | INDETERMINATE, then CLEAR | INDETERMINATE, then CLEAR | CLEAR | held, then paid |

Clean holders (persons who are not on any list) appear in several stories so that DIFFERENT verdicts are exercised; the rest of each company's capital is "widely held, no other holder above 5%" (no registry id, not a node). The Arabic-script case is in the identity evaluation (section 13) and the direct tests.

## 13. Science

1. **Ownership.** Every story has an exact expected outcome per regime (the table above); the live runs on Studio must reproduce the case's own regime, and `assess` the other two. The direct tests check the contract's rules against an independent reference implementation (`tools/rules_ref.py`, written separately with Python's `fractions.Fraction`) on the FAQ examples, the boundary cases and a few hundred seeded random graphs with ranges, cycles and control flags.
2. **Identity matching.** A synthetic, fictional set of 60 labelled pairs (registry record vs list entry) in ten categories: Cyrillic and Arabic records against Latin entries, listed aliases, name order, initials only, conflicting dates of birth, no date on one side, year-only dates, look-alike different names, accents and hyphens. The labels follow the prompt's own rules, so the evaluation measures **rule-following on synthetic records, not real-world accuracy**. The pairs, the prompt and the renderers are frozen and hashed (`examples/eval-freeze.json`) and committed before any probe; `tools/probe_names.py` refuses to run if they change. Each pair is one Studio transaction through a probe contract built from Fifty Percent's own screening prompt, verdict rules and consensus function. The deterministic baseline is Jaro-Winkler on normalised names (best over all names and aliases) with a two-threshold abstain band (≥ high and dates agreeing to the month: SAME; between the thresholds, or ≥ high without a month agreement: UNSURE; below: DIFFERENT; a date conflict: DIFFERENT); the headline baseline is Jaro-Winkler **with** transliteration at (0.80, 0.92); (0.85, 0.95) and a single threshold are reported too. Reported per method and per category: three-way accuracy, SAME precision, recall and false-positive rate with Wilson 95% intervals, the UNSURE rate, and Studio's no-consensus rate. Outside context only (their data is not used): OpenSanctions Pairs (arXiv 2603.11051, CC BY-NC 4.0) and Federal Reserve FEDS 2025-092 on language models in sanctions screening.

## 14. Frontend plan (Vite, adapted from MAC Desk's web app, built into `docs/`)

- **Header and disclaimer**: what the escrow does; research demo, not compliance advice.
- **The three rules**: one card per regime with its rule text from `get_rules()` and the citations.
- **Story explorer**: pick one of the 13 stories. An **animated ownership graph** in SVG: layered by level, the payee at the top, owners below, edges labelled with the share ("50%", "25–50%") and control badges. A **US / EU / UK toggle** calls `assess(case, regime)` on the story's recorded Studio contract (the graph its validators built) and recolours the nodes (red: targeted; amber: possibly; green: clear), showing the verdict and the rule text. Before a run is published it calls `assess_graph` on the story's intended graph and says so; if the chain cannot be reached it shows the design table's outcome labelled "expected, not from chain". **Replay** steps through the recorded run: nodes appear as each `expand` was accepted; red spreads up the chain as each `screen` and `expand` confirms a link; each step shows the transaction hash (explorer link), status and every validator's vote.
- **Sandbox**: the regime-split cases with editable percentages and flags, assessed live by `assess_graph` for all three regimes (free view calls).
- **Try it**: two temporary accounts (payer, payee); the try contract's authority is a fixed key, so visitors cannot licence; a rescreen button appears when a later edition exists.
- **Recorded runs**: from `docs/runs/*.json` and their verify checks.

## 15. Limits (stated plainly)

- Not compliance advice; fictional pages; test GEN.
- Real lists and registries are not read. Real registers often show only holdings above 25% (persons-with-significant-control style); small hidden stakes cannot be aggregated if they are not disclosed. Holders without a registry id are ignored.
- Companies are matched to lists by registry id only (fictional lists carry it); persons by judgment.
- Shares are taken to carry votes in proportion. EU ¶64(b), (f), (g), (h) and the ¶66 rebuttal, UK joint arrangements (Schedule 1 ¶3) and the "evidence of obfuscation" case are not modelled. OFAC's caution about entities controlled (but not owned) by blocked persons, and its guidance on dealing with them, are not modelled.
- Interval arithmetic ignores the constraint that all shares add up to 100%, so it may say INDETERMINATE where a tighter analysis could decide; it never says CLEAR or BLOCKED wrongly given the facts.
- The authority is one key fixed at deployment; in production it would be the licensing body's key or an oracle of its register. Whether an undetermined EU or UK payment may be returned (rejected) rather than frozen is an assumption of this design; under HOLD terms a held payment waits for a review or the authority.
- The payee's receiving address is named by the payer and is not tied to the registry id on chain; the payer picks the windows and the payee never accepts the terms (the contract only requires hold ≥ appeal).
- Opening a case costs only the transaction fee; a production deployment would charge a fee or cap open cases per address against spam.
- The page's `?contract=<address>` parameter points it at another FiftyPercent contract; it is for testing and reads only.
- Holders without a registry id (for example "widely held, no other holder above 5%") are not modelled as unknown pseudo-holders; many small hidden designated holdings could add up under the US and EU rules.
- The appeal bond is judged on the outcome of the whole case after the review, not on the node appealed; a BLOCKED case cannot be appealed (its route is the authority).
- Depth 4 and 12 companies per case; whatever lies beyond counts as possibly targeted.

## 16. Prior art and credits

- **HarrisonJL/sanctionsscreen** (GenLayer): name and address screening against the US SDN list, with 146 tests and mutation testing. Its README lists ownership (the 50% rule), the UK/EU/UN lists and jurisdiction as **not covered**. Fifty Percent fills exactly that gap. **HarrisonJL/kybdesk** (GenLayer): Companies House KYB with expiring approvals.
- **bars26/genlayer-sanctionsgate** (GenLayer): exact match of addresses against a list.
- **Chainalysis sanctions oracle**: an on-chain list of sanctioned addresses (addresses only, no ownership).
- **Sayari, Castellum.AI**: commercial ownership and sanctions screening (closed).
- **MAC Desk** (Brilliant Nodes): the contract patterns (pull payments, finality marks, payable refusals, the monotonic clock, evidence fencing, text cleaning, URL host checks), the direct-test harness, the Studio tools, the mutation tool and the Vite web app are reused with credit.

What is new: transparent, regime-switchable 50%-rule enforcement inside the escrow that holds the money, with ranges and unknowns handled exactly, blocking instead of refunding, and an on-chain report of the ownership path.

## 17. Tests and mutation plan

Direct-mode tests (genlayer-test 0.29.2), target 150+: every term refusal; each regime's arithmetic at 49.99%, 50% and 50.01%, open and closed bounds, aggregation, propagation, control flags, cycles, depth and caps, unknown nodes and the UK unknown person; the five FAQ 401 examples in all three regimes; the reference implementation on seeded random graphs; page rules (dark, long, wrong page, listed, removed entries); model-output conversion (percent, shares, bands, none, duplicates, invented ids or figures, totals over 100%); verdict rules (entry checks, DIFFERENT forces ""); prompt fencing with planted injections; a lying leader and a disagreeing validator for every non-deterministic method; every settlement path, early settlement, finality, appeal bonds (all six cells), review lapse, cancellation, voiding, licence, publish_edition and rescreen (bonds held over), the UK grouping by list entry, omissions, withdrawal, and the money invariant after every step. Mutation testing with MAC Desk's tool adapted: every mutant must be caught (N/N in `examples/mutation-result.txt`).

## 18. Changes after the independent design review (5 December 2026)

The review found the legal sources and most rules correct and asked for these changes, all applied in the contract and, independently, in `tools/rules_ref.py`, with tests:

1. **UK persons are list entries.** The UK rule grouped holdings by registry record, so one designated person registered twice (30% + 30%) gave CLEAR. Seeds are now grouped by the list entry they matched; unknown nodes join every group and form one more group. New story a1.
2. **Dominant, not significant, influence.** INFLUENCE now means dominant influence or control (EU ¶64(d)/(e); UK Schedule 1 ¶9(2)(d)). A new SIGNIFICANT flag (persons-with-significant-control wording) counts as possible control only.
3. **The authority and the edition are not the payer's.** The authority is fixed in the constructor; the contract holds the current edition, advanced only by the authority (`publish_edition`); `rescreen(case)` replaces the per-case `delist`.
4. **Frozen bonds are not released early.** (Superseded by the final audit, section 19: a frozen bond now stays in the vault through a rescreen.) A licence releases everything the case holds to release_to (documented and tested).
5. **Omissions fail closed** (`not_holders`, X_OMITTED).
6. **Screening tie-breaks:** SAME beats UNSURE, then the lowest entry id; a year-only agreement is UNSURE.
7. **Names.** A company name that exists in reality was replaced; every company and person name was replaced by invented coinages and checked by web search; the namesake case (d1) is written in Arabic script, and designated and clean persons are drawn from mixed backgrounds.
8. **Frontend:** the toggle assesses the recorded case on chain; fallbacks are labelled.
9. **Science:** frozen and hashed pairs and prompt; Jaro-Winkler with an abstain band and transliteration as the headline baseline; per-category Wilson intervals and no-consensus rates.

Optional items also applied: levels recomputed from the payee after every read (order-independence); listing requires the `Registration number:` field; a validator accepts a leader's NONE when its own result is NONE. Not applied (stated in section 15): pseudo-holders for undisclosed capital, judging the appeal bond on the appealed node, appeals from BLOCKED.

## 19. Changes after the independent final audit (5 December 2026)

1. **Critical: a blocked payment could be refunded without a licence.** A rescreen used to move a BLOCKED payment back to escrow; if nobody walked, the re-settlement was INDETERMINATE, the case went HELD, and after the hold window the payer could cancel and take the money (and the payee's frozen bond). Now, once BLOCKED, only a CLEAR re-settlement or a licence releases money: the payment and frozen bonds stay in the vault through a rescreen, the report is kept, a BLOCKED or INDETERMINATE re-settlement leaves the case BLOCKED, and a rescreen always leaves at least 60 minutes to walk. The audit's proof of concept is a test; four mutants guard it.
2. **UK possible set under-counted UNSURE records.** An UNSURE record stores one candidate entry but may match another; for the possible set it is now treated like an unknown node (added to every person's group). Mirrored in `tools/rules_ref.py`; test and mutant.
3. Smaller items: the strongest baseline variant is in the README table; terms require hold ≥ appeal; the model may write whole numbers as JSON numbers; the page refreshes every 90 s and only while visible (Studio's rate limit); limits state the open-case spam and `?contract=` notes; "What is new" credits HarrisonJL's gates that already pay only on a clear check.

4. Found in a re-run (m4, story f3): the validators tagged a shares-only entry under a "Persons with significant control" heading as SIGNIFICANT. No outcome changed, but the extraction prompt now says the heading and a shares-only "nature of control" line are not codes, and a flag is given only where the holder's own entry states it.

Because the contract changed, the try contract was redeployed and all 13 stories were run again on Studio on the final code (runs m6 and m7, 98/98 transactions verified); runs m1–m5 stay in the repository, labelled as superseded.
