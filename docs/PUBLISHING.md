# Publishing the site

Short, because there is one rule.

Publishing happens in three ways and no others:

1. The two scheduled builds in `.github/workflows/daily.yml`, `30 13 * * 0-4` and `45 17 * * 0-4`. Both crons are UTC: in Cairo that is 15:30 and 19:45 in winter (UTC+2), and 16:30 and 20:45 in summer (UTC+3). Unlike `news-pull.yml`, `daily.yml` carries no two-season cron pair, so the summer times are an hour later than the winter ones. That is the cron, not a defect.
2. The completion of one of the six data workflows listed under `workflow_run` in `daily.yml` (gold-scenario, peer-compare, signals-gen, close-build, opportunities, price-sync). These are themselves scheduled, and the build runs only when the workflow that finished succeeded.
3. An explicit dispatch: Actions, daily-build, Run workflow, or `gh workflow run daily.yml --ref main`.

A push to main publishes nothing. Commits to page files, data files, workflows or docs land on main and wait for the next scheduled build or for a dispatch.

## Why this changed, 11 December 2026

Until then `daily.yml` also ran on `push`, so every commit to main was a publish. That is a side effect nobody asked for, and it produced a workaround: disable daily-build, commit, re-enable. The workaround was worse than the defect it avoided. A disabled workflow does not fire on a push, so a push made inside the window silently lost its build (the guard commit 5531fd7f at 23:48Z on 10 December is the instance), and a dispatch made inside the window fails with `422 workflow is disabled`, an error that reads like a permissions problem and cost an hour of diagnosis on the gold-macro run at 23:55Z. Removing the push trigger removes both, because a push that publishes nothing needs no window.

## What each path does to the data, 23 December 2026

The two paths are not the same, and the difference runs opposite to the obvious guess:

- **An explicit dispatch runs the data steps.** The publish guard prints `event=workflow_dispatch ... data_steps=success` and "the published store is as new as the last completed session". The dispatch that published build my0mw4s5 on 23 December 2026 refreshed and committed `b48f8c7` "daily data refresh" and `7bb8a27` "index data refresh" of its own.
- **A `workflow_run` deploy skips them.** The same guard prints `data_steps=skipped` and a warning that the run deployed the tree without running its data steps, "whatever the conclusion says". Build my0jty63 at 21:51 on 23 December was that case: green, published, and it refreshed nothing.

So the automatic deploy - the path that fires most often - is the one that can publish a store older than the commit it is publishing, and the manual path is a full build. Read the guard line in the run log before treating a green deploy as a refresh: the conclusion says nothing about it.

## What starts a build

A build runs on the two crons, on an explicit dispatch, and when any workflow in the `workflow_run` list in `daily.yml` finishes successfully. That list is the set of workflows that commit a file the site serves: `build.mjs` copies those files into `dist`, so a commit to one of them changes nothing a reader sees until a build runs.

On the list: gold-scenario, peer-compare, signals-gen, close-build, opportunities, price-sync, news-pull, prelim-bar, fundamentals, gold-macro, gold-news, gold-snapshot, apply-card-templates, remove-template-rows.

Every one of them commits a file that `build.mjs` copies into `dist`: `studies_rest/studies_rest/pages` (news-pull), `prelim_bars.json` and `prelim_health.json` (prelim-bar, the first fetched by the app at runtime), `fundamentals.json` (fundamentals), `gold/macro.json`, `gold/news.json`, `gold/history.jsonl` and `gold/scenario.json` (the four gold workflows), `fairvalue/card_templates.json` (apply-card-templates and remove-template-rows, both one-off maintenance runs), and the store, page, peer and signal files the six that were already listed write.

No workflow commits only files no reader sees, so none is left off for that reason. The workflows not on the list do not commit at all (caller-check, served-paths-check, indices, store-staleness, live-prices, card-templates, price-sync is listed), and daily-build itself is the build.

## The deploy asks the tree, not the run, 24 December 2026

Point 2 above was the whole rule until this change: a `workflow_run` deploy ran only when the workflow that finished
succeeded. That is wrong for close-build in one direction and silent in another. Wrong: its red is almost always the
CARD side, committed after the data at 6b, so a correct data layer was withheld - on 24 December the session was
committed at 17:55:18Z and the site served 23 December until an unrelated push carried it. Silent: `GITHUB_TOKEN` commits
fire no push, so that `workflow_run` was the data commit's only route. And the conclusion cannot tell a red card side
from a red data side, which is the distinction the site depends on.

So the deploy now reads a fact in the tree. close-build's step 2b commits the store with `fairvalue/data_publish.json`
naming the session and `checked: false`; step 6b, which runs only when step 6's data checks passed, upgrades the same
session to `checked: true` in the data commit; and `daily.yml`'s first step publishes only a marker that names the store's
newest session AND says checked (`scripts/publish_marker.py --check`, with its own tests run on every deploy). close-build
is a named exception to point 2 because the gate, not the conclusion, now decides.

The marker has two jobs, and the second is not about deploys. It blesses a publish, and it remembers which store session
was ever checked. Step 2b commits the store before step 6 checks it, so a store can sit on main that no data check
passed - on 24 December `data: store 2026-12-24` landed at 15:12:54Z on the run whose step 6 then failed, and
`publish_guard` saw a current session and called it current. Now that store reads as `checked: false`, and every route to
the site refuses it - the crons and the other workflows' deploys included, which a dispatch from close-build would have
left open. A run that cannot publish therefore leaves a store the site will not publish, which is the intended cost: on a
night whose data checks fail, the site stays on the last blessed session until the retry commits a checked one (up to
about two and a half hours, the 18:00 Cairo retry against the 15:12Z store commit). Step 2c's per-code repair writes
nothing to the marker, and the reason is a property of the code rather than a promise about it: `repair_codes` takes
`top = max(as_of)` over the manifest's non-none rows and `_repair_one` fills `sessions_between(the code's last bar, top)`,
so a repair fills holes only up to the store's own top row and cannot move the session the marker names. Only two steps
can move it - 2b, which commits the store's new top and writes the marker in the same commit, and 6b, which blesses that
same session - so the marker's subject cannot change without one of them writing it. Every other writer of store data is
a hole-filler, and the next person to touch this should start from that sentence rather than from a list of steps to
watch.

**A new workflow that commits reader-facing data must be added to the `workflow_run` list in the same change that adds it.** The list cannot fail; a missing name is silent, and silence looks like a quiet day.

**A change to `.github/workflows/**` or to `scripts/gate_sort_gen.py` regenerates `docs/GATE_SORT.md` in the same commit.** The table carries each gate's line number, so inserting one line above a gate moves every row below it. A workflow cannot close this half: the check has to see main, and a push reaches main before anything can run on it. The edit is the only place the two can be one act, so whoever edits a workflow runs `python3 scripts/gate_sort_gen.py` before committing. On 25 December the census line added to close-build step 7 shifted four rows, and the drift was found by the next check rather than by the edit.

**A new workflow lands with its entry on `failure-alarm.yml`'s `workflow_run` list, or it does not land.** A workflow that is not on that list is a workflow whose failure is private: it goes red, and no person hears about it. That is the same fault as a guard that does not run where the decision is made, one level up, and it is why `gate-sort-guard` was added to the list in the same commit that created it. The coverage job at 21:15 Cairo compares the repo's workflows against the list and opens an issue naming any that is missing, but it is a backstop on a daily clock, not the edit: a workflow that exists for a day without an entry has a day of private failure. The list is compared by the workflow's `name:` field, not its filename.

## A page correction is not live when it lands

daily.yml triggers on push for `**.tsx` and `**.css` only. A commit that touches only `studies_rest` pages is on
no push path: it reaches a reader through a `workflow_run` from one of the fifteen listed workflows (close-build,
price-sync, news-pull, apply-card-templates and the rest) or through the crons at 13:30Z and 17:45Z.

So a page correction that lands at 10:00 reaches a reader at 15:30, and that gap is the review window, not an
inconvenience - do not add a trigger to close it. If a fix cannot wait, the way to make it sooner is a
deliberate commit to a listed workflow.
