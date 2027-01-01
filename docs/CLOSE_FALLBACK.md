# How a close gets built when the scheduler does not fire it

GitHub's scheduler on this repository is unreliable: crons arrive hours late or not at all (31 December 2026: the
21:00 price-sync never ran, every news-pull cron was four to six hours late, caller-check's 08:15 cron fired once in its
whole history). A close that is not built leaves the store on the previous session and the pages serving yesterday's
figures as current, which no reader can see and no check that only parses the served files would catch.

So the designed fallback is a dispatch by whoever is awake: **a person or a wake, and a wake is not a person - a person
can forget, a wake cannot.** The wake prompts live in the scheduler; this file exists so that a reader of the repository
can find them.

## The three wakes that carry it

| wake | when (Africa/Cairo) | what it does |
| --- | --- | --- |
| `wakeschedule-01MAXPYYJ06Z997NJXK7Y42GAD` | every 20 minutes | SESSION AND CLOSE FALLBACK while the scheduler is unreliable: reads "today" as the current Cairo date and dispatches the missing close. The general one. |
| `wakeschedule-01MA2VRHCWQ0WVT2P5W8DGEKVG` | 15:30, Sunday to Thursday | Checks the day's news-pull run before dispatching, so a close is not started on a session whose inputs have not been pulled. |
| `wakeschedule-01MAKADWT02S3ZQ1F79DG6007T` | 16:40, Sunday to Thursday | "Do not wait on the cron": checks whether a close-build ran for today and dispatches it if not, then reads the served pages. |

A dispatch needs a credential that can call the dispatch endpoint. The deploy key used for pushes cannot, and the
repository token returns 403 there, so the wake-dispatch path is bounded by whatever token is in hand.

## If all of them fail

Then the session is lost: the store stays one session behind, the pages keep serving the previous session's figures,
and the site says so only where it says it. That is stated here rather than designed around. The next close rebuilds
from the store that exists; it does not backfill the missed session unless a backfill is run by hand.
