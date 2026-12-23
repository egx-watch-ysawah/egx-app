# Gate sort

Every gate in the two build workflows, one line each: file, line, the class it is written as today, and why.

Classes: **numbers** proves a figure wrong and may stop the publish; **reports** reports wording, layout, generated-file
hygiene or a shape it cannot interpret and must let the data publish; **crash** is neither (a program falling over) and
behaves like reports; **precondition** decides whether the run may start, stops it before anything exists to publish, and
is therefore never a statement about data. `scripts/gate_run.py` is the wrapper that keeps numbers, reports and crashes
apart; a precondition runs before the wrapper's ledger exists at all.

25 gates: 12 numbers, 12 reports, 1 precondition. The line column is generated: `python3 scripts/gate_sort_gen.py` rewrites it from the
workflows, and `--check` fails when it has drifted. A line typed by hand is a line that is wrong by the next insertion.

| file | line | gate | class | why |
| --- | --- | --- | --- | --- |
| `.github/workflows/daily.yml` | 72 | test_ready_pages.py (first check) | reports | ready list vs page files: shape/hygiene |
| `.github/workflows/daily.yml` | 74 | test_page_sections.py (first check) | reports | a page lost a section its peers carry: shape |
| `.github/workflows/daily.yml` | 122 | test_ready_pages.py (second check) | reports | same gate, on the tree about to be built |
| `.github/workflows/daily.yml` | 124 | test_page_sections.py (second check) | reports | same gate, on the tree about to be built |
| `.github/workflows/daily.yml` | 126 | scripts/check_decision_cards.py | reports | a ready code draws no card: coverage, not a number |
| `.github/workflows/daily.yml` | 132 | build-step suites (card status wiring, jump events, source chunks) | reports | wiring/assertions about shape, not a figure on a page |
| `.github/workflows/daily.yml` | 141 | scripts/card_number_basis_check.py | reports | a sentence prints a figure its card does not carry: wording; already reports (|| true) |
| `.github/workflows/daily.yml` | 174 | scripts/publish_guard.py | numbers | the published data must not be older than the last completed session: a claim about the data itself |
| `.github/workflows/close-build.yml` | 61 | close_build_gate.py | precondition | decides whether the run may start: trading day, time, not built yet, scan present, no open block issue. Not a statement about data and not a report; it stops the run before anything exists to publish, which is the correct behaviour and stays as it is |
| `.github/workflows/close-build.yml` | 121 | 2b. store closes only, before the analysis | numbers | the store commit gate: closes only, and it is the one that must not be wrong |
| `.github/workflows/close-build.yml` | 172 | 2c2. the store's contract again, after the repair that rewrites it | numbers | the same contract as 2b, run again after the only step that rewrites the store: `store_extend_session` writes with `open(...,'w')`, so a crash in 2c can leave a truncated file on disk, steps 3-6 read it and 6b never commits `store/`. A half-written store stops the build here, before anything reads it |
| `.github/workflows/close-build.yml` | 211 | 4z. committed slim against slim_regen (classified none/wording/numeric) | reports | its own numeric half is 4zg, after the data commit; 4z reports |
| `.github/workflows/close-build.yml` | 285 | 4z3. card_status regenerates; an unsound file is kept out of the data commit | reports | soundness of a derived file, gate 4z3g after the commit |
| `.github/workflows/close-build.yml` | 349 | 5c. comeback check for the 45 removed codes | reports | report only by its own text: writes comeback_report.json, touches no stock file, a failure only warns |
| `.github/workflows/close-build.yml` | 356 | 5d. the two range files agree | numbers | ranges vs ranges_baseline: a disagreement is a figure proved wrong |
| `.github/workflows/close-build.yml` | 362 | 6. data checks before the data commit | numbers | the store, the session, the flags and the rule tests: the numbers side of the line |
| `.github/workflows/close-build.yml` | 437 | 4zg. slim difference fails the run after the commit | numbers | a numeric difference between the committed slim and slim_regen |
| `.github/workflows/close-build.yml` | 442 | 4z3g. unsound card_status fails the run after the commit | reports | a derived file was kept out: report by name |
| `.github/workflows/close-build.yml` | 446 | 5bg. a failed signals write fails the run after the commit | reports | a write failed: report by name |
| `.github/workflows/close-build.yml` | 455 | 4z2. a page price sentence is its card's | numbers | a page printing a price the card does not hold: a figure proved wrong |
| `.github/workflows/close-build.yml` | 458 | 7. card and page checks after the commit | numbers | the card tests and page checks: a figure or an assertion on the data |
| `.github/workflows/close-build.yml` | 476 | 7a3. page prices against the slim | numbers | a page prints a price the app does not hold |
| `.github/workflows/close-build.yml` | 504 | 7a. card tests, exit code and assertion count per suite | numbers | a suite that asserts nothing fails; a red verdict is a number |
| `.github/workflows/close-build.yml` | 509 | 7a2. a missing list cannot state a policy | numbers | a policy line over a missing list: a claim about the data |
| `.github/workflows/close-build.yml` | 572 | 8. price freshness gate | numbers | the price a reader gets is the session just closed |

**Not a gate, and it used to be in no column at all: step 2c.** The per-code repair writes, commits and pushes, and it
carries `continue-on-error: true` since 23 December 2026. It is a data step, so it is not sorted here: its failure is a
repair that did not happen, not a number proved wrong, and without the flag a crash in it took the run down with no
list - the 20 December shape. The flag is safe only because 2c2 checks the store's contract immediately afterwards and
does not carry the flag: a crash is named and the run continues, a broken store stops the run. The class it belongs to
is the same one `scripts/gate_run.py` would give it, which is the argument for the wrapper running in a build rather
than only existing: today that classification is a per-step flag that nothing checks.
