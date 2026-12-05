# Progress (UTC)

- 2026-12-05 09:25 Started. Read the common brief, background notes and MAC Desk.
- 09:30 Rules verified from primary sources: OFAC FAQ 401 (5 examples); Council ST 11623/24 (3 Jul 2024) ¶63-68; EU Helpdesk; UK regs reg 7 + Schedule 1; OFSI FAQ 4; OFAC-OFSI Comparative Overview (23 Jun 2026) §6.6; OFSI call for evidence (16 Feb 2026).
- 09:39 DESIGN.md v1 committed (milestone 1).
- 09:53 Contract, reference rules (tools/rules_ref.py), 12 stories, 147 fictional pages, story tests on the real page texts.
- 10:00 245 direct tests; mutation tool (first run 114/123: two redundant checks removed from the contract, sharper tests added).
- 10:28 Studio shakedown m0 (story f1, pre-review contract): pages render from GitHub Pages, extraction exact, BLOCKED as expected, finality marks in 32 s.
- 10:30-10:46 Independent design review applied in full (DESIGN.md section 18): UK persons grouped by list entry; dominant vs significant influence; authority and edition fixed by the contract (publish_edition, rescreen); frozen bonds held over a rescreen; omissions fail closed; screening tie-breaks; listing field; NONE agrees with NONE; order-independent levels; all names replaced by invented coinages and web-checked; new story a1; frontend assesses the recorded case. 280 tests; 137/137 mutants. Evaluation set frozen (60 pairs; examples/eval-freeze.json). Pushed; pages frozen.
- 10:47 Try contract deployed (config/try.json). Studio run m1 started: t1, g1, a1, d1.

Next: run m2 (the other nine stories); identity probe (60 pairs) on Studio; verify both runs; publish runs (tools/publish_runs.py); README results.
Blockers: none.
