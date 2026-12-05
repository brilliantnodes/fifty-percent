# Reviews

The coordinator runs independent reviews of the design, the contract and the docs, and records them here.

## Design review, 5 December 2026: READY WITH CHANGES

Verified correct: the legal sources and most rules (OFAC FAQ 401 and all five examples; Council ST 11623/24 ¶63–68; UK SI 2019/461 reg. 7 and Schedule 1; OFSI FAQ 4; the OFAC–OFSI comparative overview of 23 June 2026).

Nine required changes, all applied the same day in the contract and, independently, in `tools/rules_ref.py`, with tests (DESIGN.md section 18): UK persons grouped by list entry (new story a1); dominant vs significant influence; authority and edition fixed by the contract (`publish_edition`, `rescreen`); frozen bonds held over a rescreen and the licence destination documented; omissions fail closed (X_OMITTED); screening tie-breaks; real-name check and renames with balanced names; the toggle assesses the recorded case; a frozen evaluation with an abstain-band baseline and Wilson intervals. Optional changes applied: order-independent levels, the listing field, NONE agrees with NONE.
