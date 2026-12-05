# Reviews

The coordinator runs independent reviews of the design, the contract and the docs, and records them here.

## Design review, 5 December 2026: READY WITH CHANGES

Verified correct: the legal sources and most rules (OFAC FAQ 401 and all five examples; Council ST 11623/24 ¶63–68; UK SI 2019/461 reg. 7 and Schedule 1; OFSI FAQ 4; the OFAC–OFSI comparative overview of 23 June 2026).

Nine required changes, all applied the same day in the contract and, independently, in `tools/rules_ref.py`, with tests (DESIGN.md section 18): UK persons grouped by list entry (new story a1); dominant vs significant influence; authority and edition fixed by the contract (`publish_edition`, `rescreen`); frozen bonds held over a rescreen and the licence destination documented; omissions fail closed (X_OMITTED); screening tie-breaks; real-name check and renames with balanced names; the toggle assesses the recorded case; a frozen evaluation with an abstain-band baseline and Wilson intervals. Optional changes applied: order-independent levels, the listing field, NONE agrees with NONE.

## Final audit, 5 December 2026: SUBMIT AFTER FIXES

Verified: 280 tests, 137/137 mutants, 98/98 transactions FINALIZED, code hashes, the identity-evaluation numbers.

Required fixes, all applied (DESIGN.md section 19): (1) critical: a BLOCKED payment could leave the vault through a rescreen that nobody walked and then be cancelled back to the payer; now, once BLOCKED, only a CLEAR re-settlement or a licence releases money, the report is kept, and a rescreen leaves at least 60 minutes to walk (the audit's proof of concept is a test); (2) the UK possible set now treats UNSURE records like unknown nodes; (3) the strongest baseline variant is in the README; (4) README and DESIGN updated; (5) 90-second refresh while visible, hold ≥ appeal, JSON numbers accepted, prior-art credit for the existing clear-check gates, spam and `?contract=` notes. The try contract was redeployed and all 13 stories re-run on Studio on the final code as runs m6 and m7: 98/98 transactions verified, 289 tests, 144/144 mutants (runs m1–m5 kept, labelled superseded; see README).
