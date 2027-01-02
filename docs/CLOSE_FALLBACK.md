# How a close gets built when the scheduler does not fire it

GitHub's scheduler on this repository is unreliable: crons arrive hours late or not at all (31 December 2026: the
21:00 price-sync never ran, every news-pull cron was four to six hours late, caller-check's 08:15 cron fired once in its
whole history). A close that is not built leaves the store on the previous session and the pages serving yesterday's
figures as current, which no reader can see and no check that only parses the served files would catch.

So the designed fallback is a dispatch by whoever is awake: **a person or a wake, and a wake is not a person - a person
can forget, a wake cannot.** The wake prompts live in the scheduler; this file exists so that a reader of the repository
can find them.

## The four legs

| leg | trigger | what it does |
| --- | --- | --- |
| the close tick | a push touching `.github/close-tick.txt`, pressed by a wake at 15:35 Cairo Sunday to Thursday | runs `scripts/close_tick.py`: heals the preliminary bar and, when it is still missing, dispatches close-build. Prints one of four words. |
| `prelim-watch` | its own crons at 17:20 and 19:30 Cairo | the same self-check on a different clock, dispatching close-build when the bar is still stale after a heal. |
| `wakeschedule-01MA2VRHCWQ0WVT2P5W8DGEKVG` | 15:30, Sunday to Thursday | checks the day's news-pull run before dispatching, so a close is not started on a session whose inputs have not been pulled. |
| `wakeschedule-01MAKADWT02S3ZQ1F79DG6007T` | 16:40, Sunday to Thursday | "Do not wait on the cron": checks whether a close-build ran for today and dispatches it if not, then reads the served pages. |

The 20-minute click fallback (`wakeschedule-01MAXPYYJ06Z997NJXK7Y42GAD`) was replaced by the close tick on 2 January
2027. It pressed the same button by hand every twenty minutes; the tick presses it from a push and says in its own
output which of four things it did: `dispatched`, `nothing to do`, `not a trading day`, `close-build already running`.

## Why a push, and what replaces it

Every other leg ends in a wake on GitHub's scheduler, and the scheduler is the thing that fails. A wake that does not
fire cannot be noticed from inside the repository, because the run it would have made is the evidence that it fired. A
push is made and sent from outside, so the workflow runs because something outside pressed it.

That is also the tick's limit, and it is stated rather than designed around: the push is still made by a wake on the same
scheduler. **The tick is a stopgap. What replaces it is a cron outside GitHub** - a scheduled machine of the user's, or a
hosted scheduler - pressing the same button without a push.

A dispatch needs a credential that can call the dispatch endpoint. The deploy key used for pushes cannot (it returns 401),
so the tick dispatches with the workflow's own `GITHUB_TOKEN` under `permissions: actions: write`, which is the path
`prelim-watch` already uses and which the bot-dispatched runs on this repository record.

## If all of them fail

Then the session is lost: the store stays one session behind, the pages keep serving the previous session's figures,
and the site says so only where it says it. **The floor is that something outside GitHub presses the button.** If nothing
outside GitHub does, nothing inside this repository helps. That is stated here rather than designed around. The next
close rebuilds from the store that exists; it does not backfill the missed session unless a backfill is run by hand.
