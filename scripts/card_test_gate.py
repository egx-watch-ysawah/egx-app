#!/usr/bin/env python3
"""The card test gate: run every card suite, record what each one actually proved, and fail the build on a suite that proved nothing.

Why this exists. Step 7a used to name the eleven card suites in a loop with an empty body, so they never ran in the
build, and then ran them under continue-on-error, so a red suite could not fail the build. Four of the suites (v51,
v84, v85, v86) were also pinned to the 2 Dec 2026 session and printed SKIP on every later day: they exited 0 having
asserted nothing. A green build therefore meant the code compiled, not that the code was right.

This script is the gate. For each suite it records the exit code and how many assertions the suite executed (its PASS
and FAIL lines). A suite that executes no assertion fails this step whatever its exit code says, because an empty run
is the one result that looks exactly like a pass. A suite that asserts and fails also fails the step: THE GATE IS ON BY
DEFAULT (main, 31 December 2026). It used to be off unless --verdict was passed, so a bare run printed a red suite and
exited 0 - an exit code that means "I saw a failure and did not fail" reads as a pass to every caller that checks only
the code, and a caller that reads only the code is the normal case. --report-only restores the old behaviour for a local
loop, and its name now says what it does instead of hiding it behind the absence of a flag.

Usage: python3 scripts/card_test_gate.py [--only NAME[,NAME]] [--list] [--report-only]
Exit: 0 all suites ran and passed, 1 a suite asserted nothing, 2 a suite asserted and failed.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys

# The card suites. test_unavail_reasons.mts is here because it was written, passed by hand, and was never in the list:
# a suite that is not in the list is a suite that cannot fail the build.
SUITES = [
    'test_period_sentence',
    'test_basis_of_base',
    'test_period_months_agreement',
    'test_unit_against_magnitude',
    'test_note_number_drift',
    'test_prior_duplicate',   # one number cannot be both a ROCE prior and a free-cash-flow prior: five records carried
                              # the same figure in both fields, CIRA's 26.76 written into a percentage field and an
                              # amount-in-pounds field in one hunk (main, 2 January 2027)
    'test_refused_holds_no_value',
    'test_roce_reread_list',
    'test_roce_names_agree',   # the card and the verdict writer accept the same ROCE input names, checked against each
                               # other because two lists in two languages drift (1 January 2027)
    'test_basis_source_quotes',  # every stated basis quotes a line that can be found on its own page, and a basis read from
    'test_shard_adapter',    # a reader's shard is converted at the boundary, the join stays strict, and the capex guard
                             # bites on a new figure carried without its ocf and capex (1 January 2027)
    'test_fcf_capex_sign',   # capex is the cash spent and free cash flow is ocf less capex, read off the record's own three
                             # fields: fifteen records once held a bracketed outflow as a negative capex, which adds instead of
                             # subtracting, and a build that cannot see it produces the next fifteen the same way (1 January 2027)
                                 # a page is a basis the record carries (1 January 2027: RAYA's quote was two headings joined
                                 # by a slash - a quote nobody could find, which reads as evidence)
    'test_verdict_rule',      # the verdict word is derived from verdict_rule_ar in the record, or refused by name; a bare fcf refuses
    'test_flow_session_lag',   # re-anchored to the three-code contract: a pause is 2 and does not fail the run, a missing stamp is 1 and does
    'test_caller_scope',
    'test_v75_notlisted',
    'test_v88_banner',
    'test_v91_movers',
    'test_engine_date_guard',   # picks its subject at run time from peer_reprice_codes.json and fails naming what each candidate said
    'test_if_condition_numbers',   # classifies every condition number in every templated card and fails when it finds none to classify
    'test_v51_multiples',
    'test_v55_templates',
    'test_v78_rangewords',
    'test_v79_provwire',
    'test_v81_heldlabel',
    'test_heldcard',   # written, passed by hand, and outside this list until now: a suite outside the list cannot fail a build
    'test_provenance_source',   # every card page hands the close to the source the row names for it (29 December 2026)
    'test_note_stale',   # a refused market-assumption note says so on the page, and blames the note not the page (29 December 2026)
    'test_roce_pilot',   # the ROCE/free-cash-flow pilot is two codes, an empty note renders nothing, and a three-month
                         # period reads as three months (1 January 2027)
    'test_capital_returns_face',   # the face must not assert a comparison it has not got, and the bar shows where a segment ends (29 December 2026)
    'test_v83_dates',
    'test_v84_closedmatch',
    'test_v85_datedslot',
    'test_v86_finalclose',
    'test_continuity_follows_store',
    'test_backfill_behind',
    'test_spark_split',   # 28 Dec 2026: the شرارة thresholds chosen on the first half and reported on the second - a mutant that reports the fitted half must fail, or the split is decorative   # 28 Dec 2026: the per-code verdict before anything is appended - a gap that begins at a recorded action or at a units change stops the code and names it, and the CLI honours --fetch (it did not: main() loaded the fetch document and reset it four lines later)   # 28 Dec 2026: a code's continuity block says what that code's own store says - a healed code carries none, and the repair recomputes in the run that fills, because the block used to be built before the thing that changed the answer (EASB's page said its last close was the 27th and that it was seven sessions short of the 27th)
    'test_v92_sigdates',
    'test_v99_setupcode',
    # The close-state base: which session the change is measured from. Written by the crypto desk on 24 December and
    # run by hand only, which is why the base could be generalised wrongly for an hour that afternoon: I1 pins the
    # snapshot case (a 24 Dec snapshot measured from the 23 Dec close) and I2 the list's own closes (23 Dec measured
    # from 22 Dec), so a change that collapses the two states into one expression fails here instead of shipping.
    'test_v98_idxstamp',
    'test_v100_goldoddsband',
    'test_unavail_reasons',
    'test_notnear',
    'test_v101_snapsaysclose',
    'test_v102_sessionclock',
    'test_v50h_final',
    'test_v74_nostarta2',
    'test_v74_nostarta',
    'test_decision_cards',
    'test_portfolio_privacy',   # the holdings must not be in the published tree: a short literal holding every full-page code, a named key, a separating flag. Its codes come from full_pages.json, not from a fixture in the suite (28 December 2026)
    'test_missing_policy',
    'test_negative_mixeddate',
    'test_v50d_index',
    'test_v50f_ref',
    'test_v70_universe',
    'test_v71_rangecard',
    'test_v74_tvline',
    'test_v77_sigwords',
    'test_v80_flowprov',
    'test_v87_prelimhide',
    'test_v89_routecase',
    'test_v90_timeout',
    'test_v96_storechain',
    'test_v97_goldodds',
    'test_price_stamp_guard',
    'test_mmc_recorded_reasons',
    # WIRED ON 24 DECEMBER 2026, all nine green when run by hand and none of them in any workflow: a suite outside this
    # list cannot fail a build, which is how test_pages_price_check sat red on main from 07:05 with a green build over it.
    'test_band_guard_below',
    'test_band_page_guard_control',
    'test_close_build_gate_outcome',
    'test_close_tick',   # the close tick's four words, its refusal of a heal it cannot read, and the duplicate tick
                          # that must not duplicate a close (2 January 2027): a workflow whose only other proof is the
                          # real dispatch is a claim, and its quiet failures are all of the "picks the nearest word" shape
    'test_blessed_session_guard',   # the guard that refuses to publish a session nothing blessed: six cases, three of them refusals (29 December 2026)   # a red release gate must stop the commits it gates: every committing step in close-build names steps.release_gate.outcome (29 December 2026)   # the negative controls for the band guard: a present-tense band on a withholding card, and the retrospective carrying the band's own bounds, must both still be refused (29 December 2026)
    'test_card_number_basis_check',
    'test_corporate_actions',
    'test_multiples_basis',      # .mjs, run through node by suite_target
    'test_v103_readtime',       # 26 Dec 2026: no minute count from a stamp nothing can parse, and a no-price row that says so
    'test_news_age',            # 26 Dec 2026: the BONY age line, counted Sun-Thu off the closure list
    'test_v104_newsage',        # 26 Dec 2026: the sentence BONY's page actually prints, from its own numbers
    'test_v105_storeindex',     # 26 Dec 2026: one minute, one fetch of store/index.json
    'test_v106_stalelabel',     # 26 Dec 2026: a body does not talk about the close its file does not carry
    'test_news_pull_retry',
    'test_pages_price_check',
    # 27 December 2026: close-build #117 died at step 2b because store_extend_session began writing objects where
    # close_build_check expected strings. The reader now reads both shapes and this suite pins both, with a mutation
    # check that the old expression still raises on the real report.
    'test_close_build_report_shape',
    'test_pb_ratio_on_wording',
    'test_pilot_named_band',
    'test_short_list',
    # WIRED ON 24 DECEMBER 2026, the tenth of the ten: it needed its rewrite first. The old version named eleven codes
    # and their dates, so it could only prove yesterday's answer was still yesterday's answer; the rewritten suite
    # derives released and held from fairvalue/card_status.json at run time and asserts the invariants instead, so it
    # follows the decision file rather than a list somebody has to remember to update.
    'test_valuation_clear',
    # WIRED ON 29 DECEMBER 2026: the enumerator was a script nobody called - the check for unwired things was itself
    # unwired, and that is what happens to a control a person has to remember to run. It asserts its own ENUMERATION
    # (every committing workflow is placed), not the guard call sites, because a check that is red from the day it is
    # wired teaches everyone to ignore red; the 0-of-N stays a named red in its output.
    'scripts/reader_path_writers',
    # WIRED ON 30 DECEMBER 2026, eleven at once, out of the twenty that no workflow ran. The qualification was the only
    # one that matters for "green first, then wire": each of these asserts live behaviour and each returned 0 when run by
    # hand on this HEAD. A file named test_ that nothing runs is not coverage - it reads as coverage, which is worse than
    # no file at all - so they become guards in one change rather than eleven notes in a list. The other nine of the
    # twenty stay out on purpose: eight are red and one is a runner, not a test.
    'test_continuity_excuse',   # the excuse names the code's own continuity state, not a sentence composed beside it
    'test_failure_alarm',       # a close must name a publish: the run number, the jobs that ran, the publish step's result
    'test_page_base_check',     # a page's printed multiple and the base it prints beside it agree with the card's own
    'test_page_ratio_band',     # the ratio a page prints sits inside the band its own card draws
    'test_pages_price_mult',    # every page's multiple equals the price it prints over the base it names
    'test_price_arabic_digits', # Arabic-Indic digits in a price are normalised before anything compares them
    'test_publish_gate',        # nothing publishes a session the gate did not bless
    'test_tv_reconcile_labels', # a TradingView row's label says which session it is and whether it is final
    'test_verdict_gen',         # a verdict is generated from the record it names, and an absent record is not a verdict
    'test_v103_catalogue',      # the catalogue of cards and routes answers for every code the app claims to cover
    # WIRED ON 1 JANUARY 2027, the day it was found: the collapsed range card printed the شرارة rate with no label,
    # straight after the range counts, beside a paragraph saying the card prints no direction percentage. Both numbers
    # were true and about different populations; the label is what says so, and this holds it in both places.
    'test_range_card_signal_label',
    # WIRED ON 1 JANUARY 2027: the live loop printed each child's status and carried on, and the workflow runs it as its
    # only step - so a failed price step left the job green and the site serving the old price file. The test drives the
    # real loop with a step that fails on purpose and asserts the process exits non-zero, which is what colours the job.
    'test_live_loop_failure_reaches_the_job',
    'test_card_price_date',     # a price a card prints as its own carries the card's own close date (DTPP FIRE MEPA RAKT, 31 Dec 2026)
    'test_v104_batch1',         # the first batch's assertions, one per defect it was written against
    # WIRED ON 31 DECEMBER 2026, six at once, out of the nineteen that neither a workflow step nor this list ran. The
    # qualification is the same one as 30 December and it is the only one that matters for "green first, then wire":
    # each of the six asserts a relationship and each returned 0 having executed assertions when run by hand on d710a88.
    # The other thirteen of the nineteen stay out, and they are counted here so the number is a measurement and not a
    # note: eleven ran and failed (test_capital_returns 2 of 65, test_score_movement_guard 1 of 4,
    # test_store_extend_move_guard 2, test_v50m_storefinal 3 of 16, test_v57_hold_ui 33 of 38, test_v65_visual 2 of 197,
    # test_v68_guard 18 of 493, test_v74_noref_live 1 of 8, test_v76_slim 5 of 11, test_v92_bootshell 2 of 10,
    # test_v66_build 3 of 3) and two crashed before their first assertion (test_card_ratio imports a .tmp_cardtext.mjs
    # that nothing generates in a clean tree; test_v66_runtime is a browser script and MutationObserver does not exist
    # in node). A red suite wired into a gate that fails on red does not become coverage: it becomes the red everyone
    # learns to skip, which is the shape this file was written to end.
    'test_decline_verdict',        # a declined decline says it was a decline, from the record's own field
    'test_declined_issue',         # the declined issue is a check that can fail, not a wording change
    'test_page_ratio_period',      # the period rule names the period or removes the multiple, on a frozen pre-rewrite fixture
    'test_pages_price_sync_book',  # a page's price and its book multiple move together or the sentence is refused
    'test_publish_claim',          # a close names the publish it claims: the run, the jobs, the publish step's result
    'test_deploy_trigger_covers_build_inputs',   # the push trigger follows build.mjs: an ignore list, no served type,
                                               # no build input, no catch-all, self-tested before it judges (1 January 2027)
    'test_mmc_served_matches_generator',   # the served DTO is reproducible from the one documented command, and its
                                           # non-UTOP sentences are recorded reasons, not generated prose (1 January 2027)
    'test_mmc_refresh_direction',   # a refresh moves rows forward and never backwards: no sentence lost, no figure withdrawn
    'test_release_gate_scope',     # the gate's scope travels with its verdict, so an empty release_gate is not two facts
    'test_v50m_storefinal',        # the session is read from the store, so the rule is asserted, not yesterday's date
    # WIRED ON 31 DECEMBER 2026, the second of the two the wiring pass named next. It ran nowhere because it imported
    # .tmp_cardtext.mjs, a file the header told a person to build by hand; in a clean tree the import threw before the
    # first assertion, so what looked like a broken suite was a missing step. It now builds cardtext.ts itself with
    # esbuild into os.tmpdir() and imports the built file: 10 assertions, exit 0 in a tree with no .tmp_cardtext.mjs.
    'test_card_ratio',             # a printed multiple equals the price over the book on the same line, and the fixer is called on every path
    # WIRED ON 31 DECEMBER 2026, the third of the three the wiring pass named next, and only after the two assertions that
    # pinned December's numbers were rewritten as the relationships they meant and the pb-read rule was asserted where it
    # now lives (pbcard.ts loadPbCard, by behaviour: one read per code, no cache-busting query, an abort signal, three
    # tries with a backoff, a 404 means no card, a failure is not cached). V8, the comparison tab's JSX wording, is
    # DECISION-GATED and prints SKIP: greening it by editing the assertion would hide the sentence it protects.
    'test_v76_slim',               # the slim range and confidence are the file's own, and the pb read times out, backs off and is shared
    # WIRED ON 1 JANUARY 2027. Six suites became guards on 31 December 2026; a guard that runs but cannot fail is the same
    # fault one step later, so each of the six is run against a copy of the file it guards with one relationship broken and
    # must go red - a FAIL line, no traceback, non-zero exit. It proves the six can fail, in the gate, every run.
    'test_gate_six_controls',      # each of the six suites wired on 31 December 2026 goes red when its relationship is broken
    # WIRED ON 1 JANUARY 2027, batch 18's own six. The batch that closed six holes wrote six suites and wired none of
    # them: every one green, every one running nowhere. That is the same fault wearing the fix's clothes, and it is the
    # third time this week the repair arrived with the defect attached. The rule that comes out of it, and it belongs
    # here beside the list rather than in a note:
    #
    #   A SUITE IS NOT WRITTEN UNTIL IT IS WIRED, AND NOT WIRED UNTIL IT HAS A CONTROL. IN THE SAME COMMIT.
    #
    # A test file that exists and runs nowhere is a comment with syntax checking. Each of these six is proved by
    # test_batch18_six_controls, which breaks the relationship it guards and requires the suite to go red.
    'test_book_branch_control',    # a broken book branch makes the period rule's test fail, so the branch is guarded not mentioned
    'test_fcf_bar_labels',         # the two limbs of the free-cash-flow bar say which is operating flow and which is capex
    'test_legacy_signal_off_card', # the legacy six_signal line is off the card while its data stays in the store
    'test_page_population_assert', # a population check fails when the population is absent, so 0 disagreeing cannot mean 0 pages
    'test_signals_basis_order',    # the sentence naming the two bases precedes the numbers it qualifies
    'test_v7_field_fallback',      # V7Card takes each field from the bundle or the page JSON, per field and not per card
    'test_batch18_six_controls',   # each of the six above goes red when the relationship it guards is broken
    # WIRED ON 1 JANUARY 2027, after its two red assertions were triaged rather than adjusted: both were about files the
    # code had left (chartPolicy moved to ChartFull.tsx; the noind withholding now prints a sentence instead of returning
    # null), so the assertions were rewritten to the properties and 197 assert and pass. test_v74_noref_live is NOT here:
    # its pinned date is rewritten, but N1 then disagreed with the code and that goes to main as a finding.
    'test_v65_visual',             # the chart policy is applied before the live and legacy render, and neither derived section renders without the noind guard
    'test_gate_wiring_controls',   # the same, proved: the guard removed from guide.tsx makes test_v65_visual go red
    'test_v74_noref_live',         # a row the writer marked has_ref false shows its price and no change; the hiding rules still hide
    'test_workflow_parse_check',   # every workflow file parses and declares a job; the colon that made two files invalid on 31 December 2026 is one of its five red cases
    'test_statement_manifest',   # the four coverage states sum to the page population, and the manifest names every page rather than a subset
    'test_score_movement_guard',   # the card's movement is explained by the rows this rebuild promoted, and three ways of not explaining it stop the run
    'test_capital_returns_join',   # every rule the join has, proved on fixtures: create, fill, finding, malformed, carried, refused, source-pair, withdrawal
    'test_capital_returns',   # the unit is on the cash figure and its scale, the drawer keeps the statement's own wording, and a refusal never becomes a dash
    'test_fcf_object_shape',       # the free-cash-flow row prints a figure or a named absence, never a currency label with no amount
    'test_slim_class',            # the slim classifier says none / wording / numeric, and a changed number is never called wording
    'test_signals_reference',    # the base rate the card prints is the one the script computes, and the sample is a sample
    'test_body_line_arithmetic', # a frozen line's multiple must be the price it prints divided by the base it names
    'test_chunk_link_check',       # every chunk import resolves on the built bundle, and an unresolved one fails it
    'test_type_name_check',        # no undefined name in the source: the class that took the stock pages down
]

# A suite reports an assertion one of two ways: the card suites print "PASS name" / "FAIL name" / "SKIP name" at the
# start of a line, and the older ones print "  ok   name" / "  FAIL name" (test_v99_setupcode). Both are counted, because
# a suite that asserts in a shape this gate cannot see is a suite this gate would wrongly call empty.
COUNT = re.compile(r'^\s*(PASS|FAIL|SKIP|ok)\b')
# A unittest suite states its own count: 'Ran 6 tests in 0.07s'. Without this the gate read two suites that assert
# six and eight times as hollow, because their output is unittest's and not our PASS lines (24 December 2026).
RAN = re.compile(r'^Ran (\d+) tests? in ')


def runner(root):
    """The tsx to run the suites with: the repo's own installed binary first, then a local npx that may not download."""
    local = os.path.join(root, 'node_modules', '.bin', 'tsx')
    if os.path.isfile(local) and os.access(local, os.X_OK):
        return [local], 'node_modules/.bin/tsx'
    onpath = shutil.which('tsx')
    if onpath:
        return [onpath], onpath
    return ['npx', '--no-install', 'tsx'], 'npx --no-install tsx'


def fixture(root):
    """data.ts is generated by build.mjs from data.json, and two suites import a UI module chain that reads it.
    Without it those suites crash before their first assertion, which the guard would then report as an empty run: the
    fixture exists so the guard fails a suite for asserting nothing, never for a missing build artifact. Same bytes
    build.mjs writes, and it is only written when it is missing."""
    data_ts = os.path.join(root, 'data.ts')
    data_json = os.path.join(root, 'data.json')
    if not os.path.exists(data_ts) and os.path.exists(data_json):
        with open(data_json, encoding='utf-8') as fh:
            body = fh.read()
        with open(data_ts, 'w', encoding='utf-8') as fh:
            fh.write('export const DATA: any = ' + body + ';\n')
        print('data.ts was missing (build.mjs writes it from data.json): wrote it so the suites that import the UI chain can run')


def tail(r, n=4):
    return [l[:300] for l in r['output'].splitlines() if l.strip()][-n:]


def cause(r):
    """The one line that says why a suite never reached an assertion: its last error line, or its last output line."""
    lines = [l.strip() for l in r['output'].splitlines() if l.strip()]
    for l in reversed(lines):
        if 'Error' in l or 'error' in l or 'SyntaxError' in l or 'Cannot find' in l:
            return l[:200]
    return (lines[-1][:200] if lines else 'no output at all')


def suite_target(cmd, name, root):
    """Which file to run and with what. Most suites are .mts and run through tsx; a few are .py and run through python3.
    The suffix is read from the tree instead of assumed, because a suite registered under a name that does not exist is a
    crash the gate would otherwise report as a suite that proved nothing."""
    if os.path.exists(os.path.join(root, name + '.mts')):
        return cmd + [name + '.mts']
    if os.path.exists(os.path.join(root, name + '.py')):
        return [sys.executable, name + '.py']
    if os.path.exists(os.path.join(root, name + '.mjs')):
        return ['node', name + '.mjs']
    return cmd + [name + '.mts']


# A SUITE THAT SAYS NOTHING IS NOT A SUITE THAT IS THINKING (main, 2 January 2027). Two suites never returned in one box:
# test_portfolio_privacy and test_engine_date_guard each sat out their whole 600-second budget having executed a single
# assertion and printed nothing, so a full run cost 1,200 seconds before the gate could report anything, and those two
# checks protected nothing in the meantime. The budget stays as it is - shortening it would turn a real hang into a pass.
# What is added is a stall watchdog: a suite that prints nothing at all for STALL_SECONDS is hung, not slow, so it is
# killed and named. Every suite in this gate prints as it goes, so silence is the signal.
#
# THE WINDOW IS A JUDGEMENT, NOT A MEASUREMENT (main, 2 January 2027): 90 seconds of silence means "hung" because every
# suite here prints as it works, not because 90 was measured against anything. A suite that legitimately needs to be
# silent for longer must print a progress line - the next person changes the suite, not the window.
STALL_SECONDS = float(os.environ.get('GATE_STALL_SECONDS') or 90)


def run_suite(cmd, name, root, timeout):
    import threading
    import time as _time
    argv = suite_target(cmd, name, root)
    proc = subprocess.Popen(argv, cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    lines, last, stalled = [], _time.time(), False

    def reader():
        nonlocal last
        try:
            for line in proc.stdout:
                lines.append(line)
                last = _time.time()
        except Exception:
            pass

    th = threading.Thread(target=reader, daemon=True)
    th.start()
    deadline = _time.time() + timeout
    while True:
        if proc.poll() is not None:
            break
        now = _time.time()
        if now - last > STALL_SECONDS:
            stalled = True
            silent = round(now - last)
            proc.kill()
            break
        if now > deadline:
            proc.kill()
            raise subprocess.TimeoutExpired(argv, timeout)
        _time.sleep(0.2)
    th.join(2.0)
    out = ''.join(lines)
    counts = {'PASS': 0, 'FAIL': 0, 'SKIP': 0}
    fails = []
    for line in out.splitlines():
        m = COUNT.match(line)
        if not m:
            continue
        kind = 'PASS' if m.group(1) == 'ok' else m.group(1)
        counts[kind] += 1
        if kind == 'FAIL':
            fails.append(line.strip()[:300])
    token_assertions = counts['PASS'] + counts['FAIL']
    # A unittest suite states its own count: 'Ran 8 tests in 0.09s'. That statement outranks the token count, always,
    # because the token count measures the shape of the log and not the suite: a warning that splits a 'test_x ... ok'
    # line leaves a bare 'ok' behind, and two such lines made this gate read 2 assertions for a suite that ran 8 while
    # its number fell from 6 to 2 as the suite gained two tests (test_card_number_basis_check, 31 December 2026).
    # The token count stays for the suites that state no count of their own; it is the weaker source and is labelled so.
    ran = None
    for line in out.splitlines():
        m = RAN.match(line)
        if m:
            ran = int(m.group(1))
            break
    if ran is not None:
        counts = {'PASS': ran if proc.returncode == 0 else 0, 'FAIL': ran if proc.returncode != 0 else 0,
                  'SKIP': counts['SKIP']}
        assertions = ran
    else:
        assertions = token_assertions
    return {'suite': name, 'rc': proc.returncode, 'stall': stalled, 'silent': silent if stalled else 0,
            'pass': counts['PASS'], 'fail': counts['FAIL'],
            'skip': counts['SKIP'], 'assertions': assertions, 'fails': fails, 'output': out}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--verdict', action='store_true',
                    help='the gate is on by default; this flag is kept so every existing caller and workflow keeps working')
    ap.add_argument('--report-only', action='store_true',
                    help='report a red suite loudly and still exit 0 - the old default, now the only way to get it')
    ap.add_argument('--only', default='', help='run only these suites (comma separated), for a quick local loop')
    ap.add_argument('--list', action='store_true', help='print the suite list and exit')
    ap.add_argument('--timeout', type=int, default=600)
    ap.add_argument('--root', default='.')
    args = ap.parse_args()
    if args.list:
        print('\n'.join(SUITES))
        return 0
    suites = [s for s in SUITES if not args.only or s in args.only.split(',')]
    root = os.path.abspath(args.root)
    cmd, how = runner(root)
    fixture(root)

    results, hollow, red, broken, stalled_runs = [], [], [], [], []
    for name in suites:
        try:
            r = run_suite(cmd, name, root, args.timeout)
        except subprocess.TimeoutExpired:
            r = {'suite': name, 'rc': 'timeout', 'pass': 0, 'fail': 0, 'skip': 0, 'assertions': 0,
                 'fails': ['timed out after %ds' % args.timeout], 'output': ''}
        results.append(r)
        # The guard. No assertion executed is a failure of this step whatever the exit code says: that is exactly how
        # four suites and a loop with an empty body looked green for nine days. The two shapes are named apart, because
        # whoever reads the log in a hurry needs to know whether the suite was hollow or whether it fell over before it
        # could run: the first is a test that stopped testing, the second is usually the environment.
        # STALL FIRST: a killed suite has no exit code and may have lost its buffered output, so the empty-assertion
        # branches would report it as hollow or crashed and the reason - silence - would be lost.
        if r.get('stall'):
            stalled_runs.append(r)
        elif r['assertions'] == 0:
            if r['rc'] in (0,):
                hollow.append(r)
            else:
                broken.append(r)
        elif r['fail'] or r['rc'] not in (0,):
            red.append(r)

    lines = ['| suite | exit | pass | fail | skip | assertions | verdict |', '| --- | --- | --- | --- | --- | --- | --- |']
    for r in results:
        if r.get('stall'):
            verdict = 'STALLED'
        elif r['assertions'] == 0:
            verdict = 'ASSERTED NOTHING' if r['rc'] in (0,) else 'CRASHED'
        elif r['fail'] or r['rc'] not in (0,):
            verdict = 'RED'
        else:
            verdict = 'green'
        lines.append('| %s | %s | %d | %d | %d | %d | %s |' % (
            r['suite'], r['rc'], r['pass'], r['fail'], r['skip'], r['assertions'], verdict))
    table = '\n'.join(lines)
    total = sum(r['assertions'] for r in results)

    print('card tests, run with %s' % how)
    print(table)
    print('%d suites, %d assertions executed' % (len(results), total))
    for r in hollow:
        print('ASSERTED NOTHING: %s exited 0 having executed no assertion. The suite is hollow, not green: an empty run '
              'is the one result that looks exactly like a pass.' % r['suite'])
        for l in tail(r):
            print('    ' + l)
    for r in broken:
        print('CRASHED: %s exited %s before executing a single assertion (%s). The suite did not run, so it is not a '
              'pass: the build fails here so a crashed suite is never counted as green.' % (r['suite'], r['rc'], cause(r)))
    for r in stalled_runs:
        print('STALLED: %s printed nothing for %d second(s) and was killed before its %ds budget. A suite that says nothing '
              'is hung, not slow, and it has been protecting nothing: it executed %d assertion(s) and named none of them.'
              % (r['suite'], r['silent'], args.timeout, r['assertions']))
    for r in red:
        print('RED: %s exited %s with %d failing assertion(s)' % (r['suite'], r['rc'], r['fail']))
        for f in r['fails'][:5]:
            print('    ' + f)

    # A card served from its stored sentence is not an error here and must not cost the build, but it must be visible:
    # the renderer records every fallback with the card code, the template key and the token that caused it, and the
    # suite prints them plus one count line. Silence is how notnear= looked like a rendered card for a day.
    served = []
    for r in results:
        for line in r['output'].splitlines():
            if line.startswith('STORED_SENTENCES_SERVED=') or line.startswith('BAD_TEMPLATE '):
                served.append(line.strip())
    for line in served:
        print(line)

    # A GREEN SUITE THAT LOOKED AT NOTHING IS NOT THE SAME AS A GREEN SUITE THAT FOUND NOTHING (main, 2 January 2027).
    # The suites print their populations on two-space-indented count lines - PRIORS, PERIOD, STATEMENT DATE, QUOTE
    # FIELDS - and those lines were invisible here, so a guard whose population is empty read as a guard at work. They
    # print now, so the number a reader needs is beside the green rather than inside a log nobody opens.
    counts = []
    for r in results:
        for line in r['output'].splitlines():
            t = line.rstrip()
            if re.match(r'^  [A-Z][A-Z /-]{2,}:', t):
                counts.append('%s | %s' % (r['suite'], t.strip()))
    if counts:
        print('POPULATIONS the green suites looked at:')
        for line in counts:
            print('  ' + line)

    summary = os.environ.get('GITHUB_STEP_SUMMARY')
    if summary:
        with open(summary, 'a', encoding='utf-8') as fh:
            fh.write('### Card tests\n\n' + table + '\n\n%d suites, %d assertions executed.\n' % (len(results), total))
            for r in hollow:
                fh.write('\n**ASSERTED NOTHING**: `%s` exited 0 having executed no assertion. The suite is hollow, not green.\n' % r['suite'])
            for r in broken:
                fh.write('\n**CRASHED**: `%s` exited %s before executing a single assertion (%s). The suite did not run.\n' % (r['suite'], r['rc'], cause(r)))
            for r in red:
                fh.write('\n**RED**: `%s` failed %d assertion(s).\n' % (r['suite'], r['fail']))
            for line in served:
                fh.write('\n`%s`\n' % line)

    report = {'runner': how, 'suites': [{k: v for k, v in r.items() if k != 'output'} for r in results],
              'assertions': total, 'hollow': [r['suite'] for r in hollow], 'crashed': [r['suite'] for r in broken],
              'red': [r['suite'] for r in red]}
    if os.environ.get('CARD_TESTS_JSON'):
        with open(os.environ['CARD_TESTS_JSON'], 'w', encoding='utf-8') as fh:
            json.dump(report, fh, indent=1)
    print(json.dumps({'hollow': report['hollow'], 'crashed': report['crashed'], 'red': report['red'],
                      'stalled': [r['suite'] for r in stalled_runs], 'assertions': total}))

    if stalled_runs:
        print('FAILED: %d suite(s) stalled with no output and were killed by name (%s). A hang is not a pass and it is not '
              'a slow run either.' % (len(stalled_runs), ', '.join(r['suite'] for r in stalled_runs)))
        return 1
    if hollow or broken:
        print('FAILED: %d suite(s) executed no assertion (%d hollow, %d crashed). An empty run is not a pass.'
              % (len(hollow) + len(broken), len(hollow), len(broken)))
        return 1
    if not args.report_only and red:
        print('FAILED: %d suite(s) asserted and failed. A red suite fails this gate unless --report-only is passed.'
              % len(red))
        return 2
    if red:
        print('reported, not gating: %d suite(s) are red (--report-only is on)' % len(red))
    return 0


if __name__ == '__main__':
    sys.exit(main())
