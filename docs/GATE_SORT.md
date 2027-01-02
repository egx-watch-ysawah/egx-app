# Gate sort

Every gate in the two build workflows, one line each: file, line, the class it is written as today, and why.

Classes: **numbers** proves a figure wrong and may stop the publish; **reports** reports wording, layout, generated-file
hygiene or a shape it cannot interpret and must let the data publish; **crash** is neither (a program falling over) and
behaves like reports; **precondition** decides whether the run may start, stops it before anything exists to publish, and
is therefore never a statement about data. `scripts/gate_run.py` is the wrapper that keeps numbers, reports and crashes
apart; a precondition runs before the wrapper's ledger exists at all.

34 gates: 16 numbers, 16 reports, 2 preconditions. **Reports-class gates that can currently hold a deploy: 0 of 13.** Every
one of them is `continue-on-error` and reports into the run summary, and the deploy alarm reads the count - a shape fault
is red in the run and the data still publishes, which is the rule (main, 25 December 2026). Until that date six of them
failed the daily build outright, so a wording fault left the data on main and the reader on the previous build. The line column is generated: `python3 scripts/gate_sort_gen.py` rewrites it from the
workflows, and `--check` fails when it has drifted. A line typed by hand is a line that is wrong by the next insertion.

**Reports-only means «cannot hold the data», not «cannot fail the run»** (main, 28 December 2026). Four of the nine
reports-class steps in close-build are deliberately not `continue-on-error`, for three different reasons: 4z3g and 5bg
fail the run *on purpose* after the data is committed, because they hold the green rather than the data; 5c3 and 5c2
cannot fail at all, because their scripts exit 0 whatever they find; and the 7 and 7a5 rows sit inside steps that hold
the card-text commit, not the data commit. A reader who takes «reports-only» to mean «cannot fail the run» will think
this table is wrong the first time 4z3g goes red.

**The ordering this table exists to prove** (read off the step positions, not inferred): in close-build the store commit
is step 2b at line 155 and every reports-class gate comes after it, the first being 4z at line 271; the only thing before
it is the precondition, which decides whether the run may start and says nothing about data. In daily.yml there is no
store commit - the store is close-build's - and its own data-refresh commit at line 102 precedes all seven of its
reports-class gates, which are all `continue-on-error`, so none of them can hold the deploy at line 449.

| file | line | gate | class | why |
| --- | --- | --- | --- | --- |
| `.github/workflows/daily.yml` | 109 | scripts/publish_marker.py (with its own tests) | precondition | a deploy may publish only a data set its own commit blessed, and the marker also remembers which store session was ever checked (2b writes committed-and-unchecked, 6b upgrades to checked): a claim about the tree's provenance, decided before anything is built, and the one gate that separates a red card side from a red data side |
| `.github/workflows/daily.yml` | 202 | test_ready_pages.py (first check) | reports | ready list vs page files: shape/hygiene; continue-on-error, does not hold the publish |
| `.github/workflows/daily.yml` | 206 | test_page_sections.py (first check) | reports | a page lost a section its peers carry: shape; continue-on-error, does not hold the publish |
| `.github/workflows/daily.yml` | 213 | test_page_unavailable_door.py | numbers | an absence row a page carries has no door on the card that mounts for it: gating, a served row a reader cannot see is the fault of 28 Dec, 31 Dec and 2 Jan |
| `.github/workflows/daily.yml` | 275 | test_ready_pages.py (second check) | reports | same gate, on the tree about to be built; continue-on-error, does not hold the publish |
| `.github/workflows/daily.yml` | 279 | test_page_sections.py (second check) | reports | same gate, on the tree about to be built; continue-on-error, does not hold the publish |
| `.github/workflows/daily.yml` | 283 | scripts/check_decision_cards.py | reports | a ready code draws no card: coverage, not a number; continue-on-error, does not hold the publish |
| `.github/workflows/daily.yml` | 300 | build-step suites (card status wiring, jump events, source chunks) | reports | wiring/assertions about shape, not a figure on a page; continue-on-error, does not hold the publish. It ran FOUR suites and this row named three: the fourth was the price suite below, a numbers gate riding inside a reports step until 25 December 2026 |
| `.github/workflows/daily.yml` | 318 | test_page_price_vs_slim.py (a page's price must be one the app holds) | numbers | a page prints a price the app does not hold: a figure proved wrong, the same invariant close-build 7a3 carries as numbers. It blocked the publish inside a reports step before 25 December 2026, and the table did not name it. Runs through gate_run since the same day: a verdict (exit 2) holds the publish, a crash (exit 3) reports, because the store is today's by publish_guard and by the settlement rule, so a crash means unchecked page text over checked prices |
| `.github/workflows/daily.yml` | 336 | scripts/card_number_basis_check.py | reports | a sentence prints a figure its card does not carry: wording; already reports (reports only, never blocks) |
| `.github/workflows/daily.yml` | 364 | scripts/publish_guard.py | numbers | the published data must not be older than the last completed session: a claim about the data itself |
| `.github/workflows/close-build.yml` | 81 | close_build_gate.py | precondition | decides whether the run may start: trading day, time, not built yet, scan present, no open block issue. Not a statement about data and not a report; it stops the run before anything exists to publish, which is the correct behaviour and stays as it is |
| `.github/workflows/close-build.yml` | 159 | 2b. store closes only, before the analysis | numbers | the store commit gate: closes only, and it is the one that must not be wrong |
| `.github/workflows/close-build.yml` | 228 | 2c2. the store's contract again, after the repair that rewrites it | numbers | the same contract as 2b, run again after the only step that rewrites the store: `store_extend_session` writes with `open(...,'w')`, so a crash in 2c can leave a truncated file on disk, steps 3-6 read it and 6b never commits `store/`. A half-written store stops the build here, before anything reads it |
| `.github/workflows/close-build.yml` | 288 | 4z. committed slim against slim_regen (classified none/wording/numeric) | reports | its own numeric half is 4zg, after the data commit; 4z reports |
| `.github/workflows/close-build.yml` | 359 | 4z3. card_status regenerates; an unsound file is kept out of the data commit | reports | soundness of a derived file, gate 4z3g after the commit |
| `.github/workflows/close-build.yml` | 449 | 5c. comeback check for the 45 removed codes | reports | report only by its own text: writes comeback_report.json, touches no stock file, a failure only warns |
| `.github/workflows/close-build.yml` | 825 | 5c2. the card page's prose against the five conversion rules | reports | its counts are the numbers the prose sweep is measured against; it exits 0 whatever it finds, so it reports and never holds the publish. It is tabled because it was added as a gate and the table did not name it - the drift the gate marker now prevents |
| `.github/workflows/close-build.yml` | 800 | 5c3. our closes against a free second vendor | reports | a vendor disagreement is evidence for a human, not a publish blocker, so it exits 0 whatever it finds. It is tabled because it landed with no caller and caller-check went red on the next push: the row and the marker are how the next gate avoids that |
| `.github/workflows/close-build.yml` | 842 | 6c. every code whose store ends before the session | numbers | a store that stops early is a named gap and fails the run after the data commit, never the publish: the companion to page_invariant_gate, which can only compare a card to its own store. Added 28 December 2026 and unmarked until now |
| `.github/workflows/close-build.yml` | 456 | 5d. the two range files agree | numbers | ranges vs ranges_baseline: a disagreement is a figure proved wrong |
| `.github/workflows/close-build.yml` | 569 | 6. data checks before the data commit | numbers | the store, the session, the flags and the rule tests: the numbers side of the line |
| `.github/workflows/close-build.yml` | 767 | 4zg. slim difference fails the run after the commit | numbers | a numeric difference between the committed slim and slim_regen |
| `.github/workflows/close-build.yml` | 778 | 4z3g. unsound card_status fails the run after the commit | reports | a derived file was kept out: report by name |
| `.github/workflows/close-build.yml` | 782 | 5bg. a failed signals write fails the run after the commit | reports | a write failed: report by name |
| `.github/workflows/close-build.yml` | 882 | 4z2. a page price sentence is its card's | numbers | a page printing a price the card does not hold: a figure proved wrong |
| `.github/workflows/close-build.yml` | 885 | 7. card and page checks after the commit | numbers | the card tests and page checks: a figure or an assertion on the data |
| `.github/workflows/close-build.yml` | 916 | 7a3. page prices against the slim | numbers | a page prints a price the app does not hold |
| `.github/workflows/close-build.yml` | 1150 | 7a. card tests, exit code and assertion count per suite | numbers | a suite that asserts nothing fails; a red verdict is a number |
| `.github/workflows/close-build.yml` | 1181 | 7a2. a missing list cannot state a policy | numbers | a policy line over a missing list: a claim about the data |
| `.github/workflows/close-build.yml` | 1269 | 8. price freshness gate | numbers | the price a reader gets is the session just closed |
| `.github/workflows/close-build.yml` | 1083 | scripts/card_band_identity_check.py | reports | a card's own multiples do not reproduce its own range from its own base: the card argues with itself, which every other check skips because each compares a card to a different file. Reports only until its population is zero - 14 on 26 December, ten after the band writes - and the flip condition is printed in its own output. |
| `.github/workflows/close-build.yml` | 906 | scripts/news_age_check.py | numbers | a page's news age must be the settled sessions since its own disclosure date, and may not name a session that has not settled. 27 December 2026: run 82 printed 29 where 28 belonged on all 226 pages, the first correction would have repeated it from the 10:00 open to the 15:30 settlement, and no check read the field, so six green checks passed through it twice in one morning, and its own output says so. |
| `.github/workflows/close-build.yml` | 907 | scripts/input_freshness_check.py | reports | six inputs under fairvalue/ are kept by a person and five carry no date, so a stale copy cannot be told from a current one: it dates what can be dated, fails a mapping that points at a code which no longer exists, and reports the undated files and unresolved peer names. Reports, because a file with no date is a fact about the file, not a fault in today's numbers |

**How many of these run through the wrapper: two, on 25 December 2026.** `daily.yml`'s publish guard and
`close-build.yml`'s price freshness gate are invoked as `gate_run.py --class numbers --name ... -- <command>`, so their
exit code is read as a class rather than as a bare 1. The other 22 numbers/reports gates are still plain steps. The
wiring is a migration done one gate at a time, and `run_card_gate.py` prints how many remain ("unwired: N of 24") so the
count is visible in the run instead of being remembered. It also fails when a wired gate has no row here, or when the
row's class disagrees with the class the wrapper ran it as: a table that describes an enforcement nothing runs is the
defect this wrapper was written for, and the description drifting from the wiring is the same defect one step later.

**Not a gate, and it used to be in no column at all: step 2c.** The per-code repair writes, commits and pushes, and it
carries `continue-on-error: true` since 23 December 2026. It is a data step, so it is not sorted here: its failure is a
repair that did not happen, not a number proved wrong, and without the flag a crash in it took the run down with no
list - the 20 December shape. The flag is safe only because 2c2 checks the store's contract immediately afterwards and
does not carry the flag: a crash is named and the run continues, a broken store stops the run. The class it belongs to
is the same one `scripts/gate_run.py` would give it, which is the argument for the wrapper running in a build rather
than only existing: today that classification is a per-step flag that nothing checks.
