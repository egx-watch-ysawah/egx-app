# Gate sort

Every gate in the two build workflows, one line each: file, line, the class it is written as today, and why.

Classes: **numbers** proves a figure wrong and may stop the publish; **reports** reports wording, layout, generated-file
hygiene or a shape it cannot interpret and must let the data publish; **crash** is neither (a program falling over) and
behaves like reports; **precondition** decides whether the run may start, stops it before anything exists to publish, and
is therefore never a statement about data. `scripts/gate_run.py` is the wrapper that keeps numbers, reports and crashes
apart; a precondition runs before the wrapper's ledger exists at all.

24 gates: 11 numbers, 12 reports, 1 precondition.

| file | line | gate | class | why |
| --- | --- | --- | --- | --- |
| `.github/workflows/daily.yml` | 63 | test_ready_pages.py (first check) | reports | ready list vs page files: shape/hygiene |
| `.github/workflows/daily.yml` | 65 | test_page_sections.py (first check) | reports | a page lost a section its peers carry: shape |
| `.github/workflows/daily.yml` | 113 | test_ready_pages.py (second check) | reports | same gate, on the tree about to be built |
| `.github/workflows/daily.yml` | 115 | test_page_sections.py (second check) | reports | same gate, on the tree about to be built |
| `.github/workflows/daily.yml` | 117 | scripts/check_decision_cards.py | reports | a ready code draws no card: coverage, not a number |
| `.github/workflows/daily.yml` | 124 | build-step suites (card status wiring, jump events, source chunks) | reports | wiring/assertions about shape, not a figure on a page |
| `.github/workflows/daily.yml` | 141 | scripts/card_number_basis_check.py | reports | a sentence prints a figure its card does not carry: wording; already reports (|| true) |
| `.github/workflows/daily.yml` | 147 | scripts/publish_guard.py | numbers | the published data must not be older than the last completed session: a claim about the data itself |
| `.github/workflows/close-build.yml` | 61 | close_build_gate.py | precondition | decides whether the run may start: trading day, time, not built yet, scan present, no open block issue. Not a statement about data and not a report; it stops the run before anything exists to publish, which is the correct behaviour and stays as it is |
| `.github/workflows/close-build.yml` | 100 | 2b. store closes only, before the analysis | numbers | the store commit gate: closes only, and it is the one that must not be wrong |
| `.github/workflows/close-build.yml` | 141 | 4z. committed slim against slim_regen (classified none/wording/numeric) | reports | its own numeric half is 4zg, after the data commit; 4z reports |
| `.github/workflows/close-build.yml` | 215 | 4z3. card_status regenerates; an unsound file is kept out of the data commit | reports | soundness of a derived file, gate 4z3g after the commit |
| `.github/workflows/close-build.yml` | 278 | 5c. comeback check for the 45 removed codes | reports | report only by its own text: writes comeback_report.json, touches no stock file, a failure only warns |
| `.github/workflows/close-build.yml` | 285 | 5d. the two range files agree | numbers | ranges vs ranges_baseline: a disagreement is a figure proved wrong |
| `.github/workflows/close-build.yml` | 291 | 6. data checks before the data commit | numbers | the store, the session, the flags and the rule tests: the numbers side of the line |
| `.github/workflows/close-build.yml` | 363 | 4zg. slim difference fails the run after the commit | numbers | a numeric difference between the committed slim and slim_regen |
| `.github/workflows/close-build.yml` | 368 | 4z3g. unsound card_status fails the run after the commit | reports | a derived file was kept out: report by name |
| `.github/workflows/close-build.yml` | 372 | 5bg. a failed signals write fails the run after the commit | reports | a write failed: report by name |
| `.github/workflows/close-build.yml` | 381 | 4z2. a page price sentence is its card's | numbers | a page printing a price the card does not hold: a figure proved wrong |
| `.github/workflows/close-build.yml` | 384 | 7. card and page checks after the commit | numbers | the card tests and page checks: a figure or an assertion on the data |
| `.github/workflows/close-build.yml` | 402 | 7a3. page prices against the slim | numbers | a page prints a price the app does not hold |
| `.github/workflows/close-build.yml` | 415 | 7a. card tests, exit code and assertion count per suite | numbers | a suite that asserts nothing fails; a red verdict is a number |
| `.github/workflows/close-build.yml` | 420 | 7a2. a missing list cannot state a policy | numbers | a policy line over a missing list: a claim about the data |
| `.github/workflows/close-build.yml` | 483 | 8. price freshness gate | numbers | the price a reader gets is the session just closed |
