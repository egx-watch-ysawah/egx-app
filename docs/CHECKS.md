# Which green lights mean something

A green run means "this ran", not "this is right". The difference is whether there is a question behind it that can be
answered false. This file is the map: every workflow in the repository, what it is for, what would have to happen for it
to go red, and when it last ran.

Three classes, and every workflow is one of them:

- **Check** - asserts something that can be false, and runs on a clock. Its green is evidence about the world.
- **Gate on a change** - runs when code changes. The change is the question, so it does not need a heartbeat; it needs
  to run on the thing it guards.
- **Action** - does something and reports that it ran. Its green says nothing about whether the result is right. An
  action that is dressed as a check is the fault this file exists to name.

**Last ran is a snapshot, taken 17 December 2026 at 13:02 UTC, and a date is not a monitor.** It is here because a
workflow that stopped running is invisible in a list of schedules: price-sync's last run before this map was 15 December
13:21, and it had failed. The live answer for any row is that workflow's Actions page. Refresh the column when you
touch this file; a stale date here is the same fault as the ones the column exists to catch, so it carries the date it
was taken.

## The map

| workflow | class | runs when | last ran (UTC) | what answers false |
|---|---|---|---|---|
| daily-build | gate on a change + build | cron 13:30, 17:45 UTC Sun-Thu; on every watched workflow; dispatch | 2026-12-17 12:57 | the ready-list, page-section, decision-card and publish-guard gates, and the build-step suites |
| close-build | build with gates | cron 16:40 and 18:00 Cairo, retries; dispatch | 2026-12-16 16:30 | the fetch gate, 4z slim, 5d range agreement, price freshness |
| failure-alarm | check (about the pipeline itself) | on every workflow_run; cron 19:15 UTC | 2026-12-17 13:00 | a run that concluded failure or timed_out; a red-run issue left open after a green |
| served-paths-check | check | every push; cron 15:25 UTC | 2026-12-17 12:59 | a runtime path the published site does not serve |
| caller-check | check | every push; cron 06:15 UTC | 2026-12-17 12:59 | a script, data file or export with no consumer |
| price-sync | check | cron 19:00 UTC Sun-Thu; push on its own files | 2026-12-15 13:21 (failed) | a card printing a number that disagrees with its own price |
| store-staleness | check (alarm) | cron 18:30 UTC Sun-Thu | 2026-12-16 19:14 | a store row more than one session behind - reports into an issue, does not fail the run |
| peer-compare | check | cron 13:30 and 15:00 UTC Sun-Thu | 2026-12-16 15:37 | a peer file that is not up_to_date |
| signals-gen | data job with gates | cron 14:00 and 18:00 UTC Sun-Thu; on prelim-bar, flow-signal, close-build | 2026-12-16 18:32 | the signal script's own refusal |
| prelim-bar | data job | cron 12:30, 13:30, 14:30 UTC Sun-Thu | 2026-12-16 15:10 | the script refuses to build before 15:20 Cairo |
| news-pull | data job with a guard | cron 15:30, 16:30, 17:30, 18:30 UTC Sun-Thu | 2026-12-17 05:03 | a field outside the news box changing |
| fundamentals | data job | cron 15:30 UTC Sun-Thu | 2026-12-16 16:00 | the script's own exit |
| opportunities | data job with a gate | on close-build; push on opportunities_picks.json | 2026-12-16 16:30 | a row that is not on the final close |
| indices | data job | cron every 15 min 08:00-12:00 UTC Sun-Thu | 2026-12-17 12:41 | the script's own exit; a blocked source is a warning, not a red |
| live-prices | data job | cron 06:15-11:45 UTC Sun-Thu | 2026-12-17 12:17 | the script's own exit |
| gold-news | data job | cron hourly | 2026-12-17 12:57 | the script's own exit; a push that fails three times |
| close-tick | gate on a change (the push is the change) | push touching .github/close-tick.txt; dispatch | 2027-01-02 05:24 | the tick's own verdict: a bar still missing after a heal with nothing dispatched, a close dispatched twice, or a heal in words it cannot read |
| gold-macro | data job | cron 12:50 and 22:50 UTC | 2026-12-16 23:16 | the script's own exit; a push that fails three times |
| gold-scenario | data job | cron 22:40 UTC Mon-Fri | 2026-12-16 23:04 | the script's own exit; a push that fails three times |
| gold-snapshot | data job | cron 21:05 and 22:05 UTC Mon-Fri | 2026-12-16 22:27 | the script's own exit; a push that fails three times |
| apply-card-templates | action | dispatch only | 2026-12-08 13:40 | nothing - a one-off maintenance run, and green means it ran |
| remove-template-rows | action | dispatch only | 2026-12-08 13:00 | nothing - a one-off maintenance run, and green means it ran |
| card-tests | gate on a change | dispatch, with inputs | 2026-12-12 08:42 | the card suites, including a break-pin case that proves the guard fires |

`datacedar-check` is gone (17 December 2026). It made three API calls and printed them: no assertion, no gate, exit 0
whatever came back, and nothing in the repository read the source. It was a green light with no question behind it, and
scheduling it would have made the same light daily. If DataCedar is ever wired in as a source, its check needs two
assertions that can be false - a symbol count, and a newest bar that is not more than one session stale - and then a
daily cron.

## Prop gates: a render gated on a prop no mount passes

THE SHAPE: `{fair ? <…> : …}` where `fair` is a prop and every mount of the component leaves it out, so one arm of the
render is built on every card and drawn on none. It is the dead-branch shape's other half, and `scripts/dead_branch_scan.mjs`
deliberately does not report prop gates - a scanner that flags props drowns its own signal.

`scripts/prop_gate_scan.mjs` covers that half. It lists every prop used as a render gate inside its own component, then
every JSX call site of that component, and reports the gates no mount passes. Run: `node scripts/prop_gate_scan.mjs .`

WHAT IT CANNOT TELL APART, printed with every run: a ternary whose two arms both render is not a gate (a styling
switch); an initial-state read (`useState(!!prop)`) is not a gate; a spread prop (`{...x}`) makes that call site
UNKNOWN rather than clean; and a prop passed through an intermediate variable is invisible. A hit is a CANDIDATE, and a
render diff decides.

LAST MEASURED: 1 January 2027 at head a965bca - 40 gated props over 97 components in 77 files; 4 gates no mount
passes, of which 2 were the two false-positive classes above (FinVal6.bony, RangeCard.initialOpen) and 2 were real:
PairBars.unit, deleted because its information is drawn by SummaryTab.tsx:213, and V7Card.fair, which is the only
renderer for market_assumption, rate_explain_ar, price_to_book_ar, footer_ar and sensitivity_lines_ar and is awaiting a
decision rather than a deletion.

## What a red run does to the site

A red run does not take the site down and does not stop the next deploy. The site goes **stale, not dark**.

daily-build is what publishes, and it fires from three places: its own crons at 13:30 and 17:45 UTC Sun-Thu, a
dispatch, and the completion of any of fourteen workflows - gold-scenario, peer-compare, signals-gen, close-build,
opportunities, price-sync, news-pull, prelim-bar, fundamentals, gold-macro, gold-news, gold-snapshot,
apply-card-templates, remove-template-rows.

Its job condition is `github.event_name != 'workflow_run' || github.event.workflow_run.conclusion == 'success'`, so a
workflow_run from a red close-build is skipped. That is the only place a colour is consulted. Every other trigger
deploys whatever is on main at that moment:

- signals-gen has no conclusion filter on its own trigger (`workflows: [prelim-bar, flow-signal, close-build]`), so it
  runs when close-build finishes whatever its colour. On 17 December 2026 it ran on a red close-build, succeeded, and
  its success is what deployed the session's data at 15:17 UTC.
- A close build that fails before step 6b, the data commit, leaves the previous session live; the next deploy from any
  other workflow, or the 17:45 UTC cron, publishes main as it stands. Nothing deploys only if every one of the fourteen
  fails and both crons are missed.

The same shape explains why a red close-build cannot go green the same evening: close_build_gate.py refuses a second
build for a session the store already carries ("store already has <date>"). A red card-text check - steps 7 and 7a,
which run after the data is committed - therefore stays red until the next session's build. That is not a fault. It is
the same two-commit design that keeps a card assertion from ever holding the data back.

## What runs it, and what happens when that does not

Every check in this file needs two more facts than the table has room for: **what runs it**, and **what happens when
that thing does not run**. A check whose runner is a schedule is only as good as the schedule, and a check whose runner
is a step in a build does not run at all when the build declines.

Two cases from 2 January 2027, and they are the same fault in two places:

- **PP1 and PP11 in test_close_build.py were red from 30 December and nothing ran them.** On 31 December the run failed
  at 4zg, which sits before the card side, and every run after it declined at the gate. Neither assertion had executed
  for three days, and a red assertion nothing runs is worth less than no assertion: it looks like coverage.
- **A suite that is not in `scripts/card_test_gate.py`'s SUITES list is not run by any workflow.** `test_heldcard` was
  written, passed by hand, and outside the list, so the build could never fail on it.

The rule, and it is a rule about the file rather than about any one check: when a check is added, its runner is named
beside it, and when a runner can decline, skip or be absent, say what the check does then. A check that only runs when
everything before it succeeded is a check on the good days.

### A suite that says nothing is hung, and it is named

On 2 January 2027 two suites in the gate's list never returned in one box: `test_portfolio_privacy` and
`test_engine_date_guard` each sat out a full 600-second budget having executed a single assertion and printed nothing, so
a run cost 1,200 seconds before the gate could report anything and neither check protected anything while it waited. A
suite that produces nothing had been indistinguishable from a slow pass.

The gate now watches each suite's output. A suite that prints nothing at all for 90 seconds is killed, reported as
**STALLED** by name with the seconds it was silent, and the run fails. The 600-second budget is unchanged: shortening it
would turn a real hang into a pass. **The 90 seconds is a judgement, not a measurement** - it means "hung" because every
suite in this gate prints as it works. A suite that legitimately needs to be silent for longer must print a progress
line; the next person changes the suite, not the window. `GATE_STALL_SECONDS` overrides it for testing. It was proved by
a probe suite that printed one line and slept 600 seconds: with a three-second window the gate named it and finished in
3.0 seconds, and the probe was removed before the change landed.

**The cause of the original hang is unknown, and this is written down as unknown.** It did not reproduce in either box:
publisher 5 ran both suites by hand in a full checkout - privacy 6.2 s green, date guard 1.5 s with FAILURES 0 - and
through the gate with `--only` in 3.8 s, on node v22.24.0 with `.mts` through `/usr/bin/tsx` and python 3.10.12, in a box
with network. In a sparse checkout both suites fail fast with ENOENT rather than hanging, so a missing file cannot
produce 600 seconds of silence. The box that produced it was rebuilt several times after 02:52 and its state is gone.
What the record holds is the repair, not a diagnosis: a recurrence now costs a named failure in 90 seconds instead of a
lost box and a silent 20 minutes.

## A render check is a cache-busted cold load

The build stamp is not enough to tell you which build you are looking at. The stamp is written into the HTML, and the
app loads its data files once into a module-level cache at boot: a tab that has been open across a deploy keeps the
previous build's capital_returns.json, result_card.json and page JSON in memory, and the stamp it displays is the one
from the HTML it loaded with. So a render check taken in an already-open tab is a check of the previous deploy, and it
looks exactly like a check of this one.

On 2 January 2027 that cost a wrong reading: CLHO's page showed the old ROCE sentence - «مدخلات حسابه مش مسجلة في
السجل» - after the record had been given both ends, and only a cache-busted cold load showed +16.00% with the متوسط
marker. The rule: open the page fresh with a cache-busting query, and read the stamp on that load before reading
anything else. A rule that lives only in prose gets skipped, which is why test_page_unavailable_door.py and the render
checks below it are written to run against a fresh load rather than against whatever tab is open.

## Keeping this true

A new workflow gets a row and a class in the same change that adds it. A workflow that cannot go red is either given an
assertion or deleted; leaving it is the one thing not to do, because the next person reads the green and not the
workflow.
