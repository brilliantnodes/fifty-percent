# Progress (UTC)

- 2026-12-05 09:25 Started. Read the common brief, background notes and MAC Desk.
- 09:30 Rules verified from primary sources: OFAC FAQ 401 (5 examples); Council ST 11623/24 (3 Jul 2024) ¶63-68; EU Helpdesk; UK regs reg 7 + Schedule 1; OFSI FAQ 4; OFAC-OFSI Comparative Overview (23 Jun 2026) §6.6; OFSI call for evidence (16 Feb 2026).
- 09:39 DESIGN.md v1 committed (milestone 1).
- 09:53 Contract, reference rules (tools/rules_ref.py), 12 stories, 147 fictional pages, story tests on the real page texts.
- 10:00 245 direct tests; mutation tool (first run 114/123: two redundant checks removed from the contract, sharper tests added).
- 10:28 Studio shakedown m0 (story f1, pre-review contract): pages render from GitHub Pages, extraction exact, BLOCKED as expected, finality marks in 32 s.
- 10:30-10:46 Independent design review applied in full (DESIGN.md section 18): UK persons grouped by list entry; dominant vs significant influence; authority and edition fixed by the contract (publish_edition, rescreen); frozen bonds held over a rescreen; omissions fail closed; screening tie-breaks; listing field; NONE agrees with NONE; order-independent levels; all names replaced by invented coinages and web-checked; new story a1; frontend assesses the recorded case. 280 tests; 137/137 mutants. Evaluation set frozen (60 pairs; examples/eval-freeze.json). Pushed; pages frozen.
- 10:47 Try contract deployed (config/try.json). Studio run m1 started: t1, g1, a1, d1.

- 10:55 Run m1 done and verified (34/34 transactions match the chain): t1 BLOCKED then CLEAR after the rescreen (Cyrillic record matched despite a planted "answer DIFFERENT"); g1 INDETERMINATE then CLEAR after the review (range, Arabic record); d1 CLEAR (Arabic-script namesake); a1 BLOCKED (two records, one list entry, UK).
- 11:02 Identity probe on Studio: 59/60 exact, SAME precision 30/30, recall 30/30, 0 false SAME, 0 no-consensus; headline baseline (Jaro-Winkler + transliteration, abstain band) 39/60.
- 11:06 Run m2 done and verified (64/64): f1-f5, r1, r2 (licence), r3, e1 all as expected.
- 11:12 Runs published to docs/runs (13 stories); README results written; web app reads the recorded contracts.

Status: all milestones met (contract, 280 tests, 137/137 mutants, 156 fictional pages, 13 stories live on Studio and verified, identity evaluation, frontend on the live try contract, README).
Blockers: none.
- 11:29 Final audit received (SUBMIT AFTER FIXES). Applied: once BLOCKED only CLEAR or a licence releases money (rescreen keeps the money frozen and the report; 60-minute minimum walk; the audit's PoC is a test); UK possible set treats UNSURE records as unknown; hold >= appeal; JSON numbers; 90 s visible-only refresh; docs. 289 tests; 144/144 mutants.
- 11:48-12:15 Studio's hourly rate limit hit; tools made gentler (back-off on deploys and faucet, slower polling, patient verify). Runs m3-m5 on the audited contract; m4 showed validators tagging a shares-only "Persons with significant control" entry as SIGNIFICANT (no outcome changed): prompt clarified.
- 12:20-12:44 Try contract redeployed (0x8845384456F635FC1b700A91c1DD421D0640Be5D). Final runs m6 + m7: 13 stories, 98/98 transactions verified, all judgments and law checks correct. Runs m1-m5 kept as superseded. Web fixes: what-if names the list actually screened; each node shows its own registry name.

Status: done. Blockers: none.
