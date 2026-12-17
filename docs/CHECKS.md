# Which green lights mean something

A green run means "this ran", not "this is right". The difference is whether there is a question behind it that can be
answered false. This file is the map: every workflow in the repository, what it is for, and what would have to happen for
it to go red.

Three classes, and every workflow is one of them:

- **Check** - asserts something that can be false, and runs on a clock. Its green is evidence about the world.
- **Gate on a change** - runs when code changes. The change is the question, so it does not need a heartbeat; it needs
  to run on the thing it guards.
- **Action** - does something and reports that it ran. Its green says nothing about whether the result is right. An
  action that is dressed as a check is the fault this file exists to name.

## The map

| workflow | class | runs when | what answers false |
|---|---|---|---|
| daily-build | gate on a change + build | cron 13:30, 17:45 UTC Sun-Thu; on every watched workflow; dispatch | the ready-list, page-section, decision-card and publish-guard gates, and the build-step suites |
| close-build | build with gates | cron 16:40 and 18:00 Cairo, retries; dispatch | the fetch gate, 4z slim, 5d range agreement, price freshness |
| failure-alarm | check (about the pipeline itself) | on every workflow_run; cron 19:15 UTC | a run that concluded failure or timed_out; a red-run issue left open after a green |
| served-paths-check | check | every push; cron 15:25 UTC | a runtime path the published site does not serve |
| caller-check | check | every push; cron 06:15 UTC | a script, data file or export with no consumer |
| price-sync | check | cron 19:00 UTC Sun-Thu; push on its own files | a card printing a number that disagrees with its own price |
| store-staleness | check (alarm) | cron 18:30 UTC Sun-Thu | a store row more than one session behind - reports into an issue, does not fail the run |
| peer-compare | check | cron 13:30 and 15:00 UTC Sun-Thu | a peer file that is not up_to_date |
| signals-gen | data job with gates | cron 14:00 and 18:00 UTC Sun-Thu; on prelim-bar, flow-signal, close-build | the signal script's own refusal |
| prelim-bar | data job | cron 12:30, 13:30, 14:30 UTC Sun-Thu | the script refuses to build before 15:20 Cairo |
| news-pull | data job with a guard | cron 15:30, 16:30, 17:30, 18:30 UTC Sun-Thu | a field outside the news box changing |
| fundamentals | data job | cron 15:30 UTC Sun-Thu | the script's own exit |
| opportunities | data job with a gate | on close-build; push on opportunities_picks.json | a row that is not on the final close |
| indices | data job | cron every 15 min 08:00-12:00 UTC Sun-Thu | the script's own exit; a blocked source is a warning, not a red |
| live-prices | data job | cron 06:15-11:45 UTC Sun-Thu | the script's own exit |
| gold-macro, gold-news, gold-scenario, gold-snapshot | data jobs | their own crons, hourly to twice daily | the script's own exit; a push that fails three times |
| apply-card-templates, remove-template-rows | action | dispatch only | nothing - a one-off maintenance run, and green means it ran |
| card-tests | gate on a change | dispatch, with inputs | the card suites, including a break-pin case that proves the guard fires |

`datacedar-check` is gone (17 December 2026). It made three API calls and printed them: no assertion, no gate, exit 0
whatever came back, and nothing in the repository read the source. It was a green light with no question behind it, and
scheduling it would have made the same light daily. If DataCedar is ever wired in as a source, its check needs two
assertions that can be false - a symbol count, and a newest bar that is not more than one session stale - and then a
daily cron.

## Keeping this true

A new workflow gets a row and a class in the same change that adds it. A workflow that cannot go red is either given an
assertion or deleted; leaving it is the one thing not to do, because the next person reads the green and not the
workflow.
