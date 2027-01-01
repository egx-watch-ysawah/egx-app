# Scoring method for the Flow+Peers tab (v1, Nov 28 2026)
What the tab claims (read from app code, not assumed):
- Accumulation sign (A: value >2x median 60; B: close in top third; C: 10-session up-volume share >60% and close>SMA20). App says it is a description, not a forecast. The forecast-like part: "when the same combination happened before in this stock, what followed" (5/10/20 sessions: win %, mean change).
- Peers: cheaper/dearer vs peer median P/B and P/E. A valuation hint, not a dated forecast.
Scoring (fixed in advance, no changes after seeing results):
1. Event: stock with fired=true (deduped, >5 sessions since last fire) in flow_signal.json for session D. Record combo, close at D, stock's own historical win%/mean for h5/h10/h20, EGX30 close at D.
2. Outcome at h=1,5,10,20 sessions after D (closes, same source, timestamped, unconfirmed flagged).
3. HIT (main, h5 and h10 reported separately): stock return > 0 AND > EGX30 return same window. Also report raw up/down alone. Tie (|ret|<0.1%) = no call.
4. Excluded and listed with reason: suspended/halted days, no trade, window with >25% single-day glitch, stale prices. Never dropped silently.
5. Day rate = hits / events matured that day, always with n. Running rate = all matured events. Compare to the stock's own historical win% and to base rate (all stocks same window), else a rate means nothing.
6. Sessions with no event: reported as "no signals", not as 100%/0%.
7. Peers: score separately, h20, "cheaper" vs peer-median relative return. Start after signals scoring is stable.
8. Small n: under 30 matured events say "too early to judge".

## Card rules (added 2026-12-06, from main)
9. Name the basis of every figure. If a close is confirmed only against TradingView, the card says so; a second vendor (e.g. stockanalysis.com quote page) is named as such and never described as a cross-check of itself. The app's own tv_reconcile is not a second source while the Starta segment is frozen (Starta API 403 since 2026-11-26).
10. events_today stays null, with a reason field, whenever the flow file for the session is not published yet. "Not published" is never shown as "no signals".
11. Report a matured batch as it is (0 of 3 is 0 of 3) and never present a count under 30 as a verdict in either direction.

## Card rule 12 - unconfirmable is a terminal state
A signal on a code with no outside source (the 14 listed in register.md) is reported as unconfirmable at the
moment it fires, with the reason. It is never carried as pending, because pending that can never resolve
reads to the user exactly like a number nobody verified. Unconfirmable signals are counted on their own line
in the card, not inside total_matured and not as missing data.

## Card rule 13 - size beside the count
The card carries mean_excess_pct and median_excess_pct beside the hit count, both measured as the stock's
5-session return minus the EGX30's over the same window. A low hit rate with small hits and large misses
must not read like a mild problem. Median sits next to the mean so one outlier cannot carry the story.

## Card rule 14 - a session file is not the fire list
The flow file published for a session is a snapshot, not the whole market: the 10 December 2026 file carries 95 stocks of 221.
Absence from it proves nothing, so the fire list comes from the per-code flow_combo_<CODE>.json files, deduped the way the app
dedupes (no re-fire within five sessions). VLMRA fired on 26 November - its combo dates run 2026-03-12, 2026-04-22, 2026-09-02,
2026-11-26 - and the 10 December file itself names it with lastFire 2026-11-26 and sessionsSinceLastFire 10. A rebuild that read
only session files dropped VLMRA, and would drop every other code the snapshot left out. Three sources agree on that fire: the
per-code combo file, the session file's own row, and the store bar the signal was computed on.

## Card rule 15 - count the column pairs before reading a figure (15 Dec 2026)
On a scanned statement, count the column pairs on the page and name which pair was taken, beside the figure. MPRC's
page 6 carries four pairs, 9M 2026, 9M 2025, Q3 2026 and Q3 2025, and the nine-month profit was read off the wrong pair
and reported as a defect six times the size of the real one. A four-column page read as two is invisible from the numbers
alone, which is why the count is printed rather than trusted. The same statement distinguishes profit from total
comprehensive income; both appeared in that filing, and they are not the same line.

## Card rule 16 - open the card's own basis fields first (15 Dec 2026)
On any question about a card figure, the first thing opened is the card's own account of that figure, before any
arithmetic of my own: the basis fields it carries (`eps.basis`, `basis`, `multiples`, `open_caveats`) and, for a number
printed inside a sentence, the template line that prints it, because a slot like `{pe:1}` or `{x_vs:2:21.75}` is computed
at render and its printed value can be stale while the formula is right.
Twice on 15 December a correction was reported to main before those fields were read: MPRC's EPS 3.59 was reported as
3.47 because the FX gain was removed gross rather than after tax as `eps.basis` states, and the band was reported as
about to move when it was correct all along. Both retractions would have been stopped at source by reading the basis
first. A figure with no basis field at all is a different finding from a figure whose basis does not reproduce: the first
is an unsupported number and gets corrected to the statement, the second is a defect in the derivation.

## Card rule 17 - a slot argument is a formatter or a value, and only its meaning tells you which (15 Dec 2026)
`{price:3}` prints the card's own price at three decimals; the 3 is a format spec. `{x_vs:2:21.75}` prints 21.75 and
the 2 is the format spec; the last argument is a value. They look identical inside the braces, so a linter that counts
numbers in slots has to know which is which, and getting it wrong inflates the count in both directions: the first
version of the card number basis check read every argument as a printed figure and reported 1,766 unsupported literals
where the honest number was 1,252. A control slot (`{if:...}`) prints nothing at all. MPRC's 21.75 shipped as the
parameter of a slot, which is why this distinction is a rule and not a footnote.

## Rule 18 - a workflow change is a browser job, not a token job (15 Dec 2026)
The repo token we hold works for data and code and returns 403 on any tree that contains `.github/workflows`. That is
not a temporary permission gap: it is the token's scope, and it means every workflow change in this repo goes through the
browser, which is slower and needs a session. So a workflow change is never the cheap option. When the same outcome can be
reached inside a script the build already runs, do it in the script. Written down because the next person will try the
token first, lose an hour, and conclude the repo is broken.
Corollary, from the same day: a check that reports is safe to wire without a review, because it cannot cost a publish.
Promote a reporting check to blocking only after it has run clean on five builds, and say when it has.

## Rule 19 - a cron is a request, not a promise (15 Dec 2026)
On 14 December 2026 the close-build workflow's 13:40Z and 14:40Z crons produced no run at all; the only schedule-triggered
run that day was 15:34Z, and the last one before that was 13 December. The YAML was correct throughout, and the workflow's
state was active. So any step that assumes "the build will have run by now" is assuming something nobody can guarantee, and
the only honest answer to "is it scheduled to fire" is the record of what fired, not the file that asks for it.
Consequence, applied the same day: `scripts/publish_guard.py` in `daily.yml` asks whether the store a build is about to
publish is as new as the last session that had closed when it ran, instead of trusting that some earlier run refreshed it,
and the 15:45 Cairo check reads the Actions record for a run rather than the cron.

## Rule 20 - a guard is written from its boundary backwards (15 Dec 2026)
Three guards were built on 15 December and all three were right about the case in front of them and silent about where they
stop. The card-number check catches a number with no basis and cannot catch a word with no date: `النهارده` on a 6 December
curve passes it. The renderer guard demands a figure it can find and cannot see a relative word at all. The publish guard
reads `as_of_max`, a maximum, so one refreshed row makes the whole store look current and a ten-code fetch passes.
That is not three defects, it is one habit. So the next check is written from its boundary backwards: before writing the
case that prompted it, write the sentence that says what it does NOT reach, put that sentence in the docstring, and decide
then whether the boundary is acceptable. A guard whose boundary nobody wrote down is a guard that will be trusted past it,
which is worse than no guard at all, because it reports a green that nobody re-checks.

## Rule 21 - a time word on a figure is usually a figure whose date nobody tracked (15 Dec 2026)
When the three wording helpers in `feed.ts` were changed to require the figure's date and the session date, eight of the
twelve call sites could not supply one and had to be rewritten to say the thing without a time claim. Two thirds. That is
not a dating bug with a few exceptions: it means «النهارده» was decoration on a figure whose date no one was keeping, and the
fix is to find out what the date is, not to pass a parameter and hope. So when a sentence decorates a number with a time
word, the first question is what date that number actually has, and "we do not know" is a finding rather than a reason to
fall back to a vaguer word. `آخر جلسة` was exactly that fallback, and it asserted a session relationship the page did not have.

## Rule 22 - two correct checks that never meet (15 Dec 2026)
On 15 December the 09:08Z build was green, published an unchanged tree and skipped every data step. The publish guard, added
that morning, passed it and was right to: at 11:08 Cairo the last completed session was 14 December and the store was on
14 December. The guard answered "is the published data as new as it should be". The run answered "I published nothing new".
Both answers were true, and nothing in the pipeline put them next to each other, so a run that refreshed nothing looked
exactly like a run that refreshed everything.
That is not a missing check. It is two correct checks that never meet, and it is the failure mode to look for before adding
a third: when a new guard answers its own question correctly, ask which other question, answered correctly elsewhere, would
make this one's green misleading.

## Rule 23 - a stamp written by one producer is not evidence of another producer's work (24 Dec 2026)
On 23 December the after-close build ran six times between 15:25Z and 19:22Z and every run was green. Not one of them built
the close. Each printed `session=2026-12-23` and then `reason=store already has 2026-12-23 and the analysis is at
2026-12-23`, so `run=false` and every step was skipped. The store and `fairvalue/card_status.json` both did say the 23rd, and
the stamp the gate trusted for "the analysis has this session" had been written by the live loop at 14:42 Cairo, twelve
minutes after the close. The pass never ran. At 07:54 the next morning `signals_prelim.json` still said `settled: false` and
`signals_votes_intraday.json` still named 2026-12-22 as its close, which are two of the things that pass writes.

The gate was not wrong about what it read. It was asked "has this session been stamped" and answered as if the question were
"did the after-close pass run", and a date cannot tell those apart, because the loop stamps the same date for its own
reasons. The fix is not a better stamp: the gate now reads the settle files, which only the pass itself writes, so an
unsettled session means the pass did not run and the run is that pass rather than a second build (`close_build_gate.py`,
`intraday_unsettled`). Step 4a also stopped reporting itself by having been called: it settles and then runs
`close_build_check.py "$S" --settle-only`, which fails the run when the settle did not take, on the day it ran.

This is the sixth instance this week of one shape, so name the shape rather than the six fixes: a check or a label answering
a question about someone else's work from a field its author was free to write. `60fe703` compared a printed figure with the
value already rounded to its own precision. `fc56551` printed a card sentence authored at another marker. `5892eae` found a
guard named in a report that had never been written. `dea7798` let an empty run overwrite a scan record that carried a chain.
`bd2c430` and `1c7b785` kept a red that could never go green, so red stopped meaning broken. Each one is the same mistake
wearing a different field: the thing that proves the work was written by something other than the work.

So the question to ask of any new check before it is trusted: who writes each field it reads, and is that the same thing that
does the work? When the writer and the doer differ, the check is answering the writer's question, and it will be green for
every state the writer can reach, including the one where nothing happened.

## Rule 24 - a suite that cannot run protects nothing, and the defect it was written for ships (24 Dec 2026)
On 24 December a stock page printed «التاريخ الرسمي عندنا لحد 26 نوفمبر 2026» above a close dated 30 November. The tv
branch of `IdxBlockedNote` ignored the `own` prop that `idx.tsx` handed it, so every stock whose own close was newer than
the blocked index chain - 226 of 228 pages - carried a date claim its own content disproved, for four weeks. The suite
written for exactly that, `test_v88_banner.mts`, asserted the right sentence and had never been wired to a workflow.

The same morning, the same sentence in different clothes: 23 cards printed a band width their own range contradicted
(AMII 254.8 against 200.93), and the suite that compares those two surfaces, `test_v76_slim.mts`, was in no workflow
either. The day before, an index panel merged two datasets into one date and read as a month dead.

Three defects, one cause: coverage that exists in the tree and runs nowhere. A suite nobody runs is not a weaker guard,
it is no guard at all, and it is worse than none because it reads as coverage on a listing. So a test file that is not in
`scripts/card_test_gate.py`'s SUITES and is not named by a workflow is a defect in its own right. The audit of the 29 that
were in that state is why the gate now runs 46 suites and 589 assertions, and why nine of them were green and never run:
the most expensive kind of asset, because it looks like coverage and delivers none.

## Rule 25 - a refusal is a decision, and a decision nobody can count is a decision nobody can audit (24 Dec 2026)
The reprice pass refuses a row when its printed band does not reproduce from the multiples it stores, and a refused row
keeps the band it already had. That is the right call row by row. What it is not is visible: a run that wrote 12 rows
and refused 40 printed the same shape as one that wrote 12 and refused none, so the refusal that left eight bands on a
peer set their cards no longer print looked exactly like a row that was never due. Nothing failed, because nothing was
counted.

Every refusal path in the build is a place where the correct action is to do nothing, and doing nothing is the only
action that leaves no trace. So a pass reports three numbers beside its work - changed, read and left alone, refused -
with the reasons counted. Not a gate: visible first, because a refusal count tells you which refusals are right only
once you can see them.

Same family as the unwired suite (rule 24) and the calendar that carried a date its own rows disproved: a mechanism that
works correctly and leaves no evidence that it ran.

## Rule 26 - before you trust a check, ask what it thinks it is looking at, and make it print that (24 Dec 2026)
Five times in one morning a check was right and its population was wrong. The calendar was compared against a date
nobody had written. The unwired suite was coverage that ran nowhere. The reprice pass refused forty rows a run and said
so only in a JSON field. The date gate demanded a `mult_date` of five codes on a required-return model that has no such
thing. And then it demanded one of twenty-six rows that turned out to be the coverage-set multiple - one standing
fallback, 8.9 / 13.7 / 20.0, worn by forty-two rows as if each had read its own peers.

In every case the check did what it was written to do, on a set it had never been asked to describe. So every check
prints what it measured before it complains: 130 peer-multiple, 20 coverage-set, 5 required-return, 8 not computed is a
sentence that says what the gate is blind to without anyone having to ask. A number without its population is a number
that can be right about the wrong thing for four weeks.

## Rule 27 - a second read that renders does not clear a crash that depends on which page you are on (24 Dec 2026)
At 10:41 the served app returned an empty dark page on the home route. I read the same URL again four minutes later, got
2,421 characters of text, and told main it had been a mid-deploy moment. It was not. A live update commit had left
`store.file!.fetched_at_utc` unguarded in the TradingView snapshot note on the list page, so the tree threw and unmounted
whenever that file was null: on some pages, at some moments, and never on the one I happened to re-read. The site was
down and I reported it as fine.

A retry answers "is it working now", which is not the question. The question is "which pages, under which conditions",
and one page cannot answer it for another. So a blank or broken read is a defect until a different route and a fresh
load have each rendered; re-reading the same URL is a coin flip, not evidence.

The deploy that carried the crash was mine, and what it carried was a tooltip. A cosmetic defect did not justify a deploy
during an open session: the reason to deploy has to be bigger than the thing being fixed.

## Rule 28 - a test that matches source text is testing a spelling, not a behaviour (24 Dec 2026)
Four red suites were read as four behaviour failures. Three of them were matching strings in files: `test_v98` looked for
`const PD = prevTradingDay(LD) || LD;` where the code now says `const LD = baseCloseDate(...)`, `test_v65_visual` read
`Chart.tsx` for a policy that moved to `ChartFull.tsx`, and `test_v66_build` copied `build.mjs` alone into a temp
directory, so it died on a missing import before reaching any of the validation it exists to check. The rule each guards
was live in all three cases; only the spelling had moved.

The cost is not the red. It is that a spelling failure reads exactly like a behaviour failure, so the suite that would
catch a real regression is indistinguishable from one that has been wrong for weeks - and the first instinct on reading
it is to doubt the build rather than the test.

So: a suite asserts what the code does, through the code's own surface, or it names the text it matches and why that text
is the contract. And before reading a red as a defect, check that the test can still reach the thing it is testing: the
right file, the right module, the right dependency.


## The middle glyph is the one the identity catches, 1 January 2027

Four codes in one day had a digit the eye filled in wrongly, and arithmetic settled every one of them without a re-read. The leading-digit rule (Arabic-Indic ٦ draws like a Latin 7, ٧ like a V) covers the first position; these are the middle positions, and they fail because the surrounding number makes the wrong digit predictable.

- **SMFR**, balance sheet, current liabilities: the line prints as 1,095,015 at 600 dpi. Its own column requires 1,595,015 - 802 + 28,741,925 + 1,595,015 + 3,791,999 = 34,129,741, which is the printed subtotal, and that subtotal is proved again by total assets less total equity. A ٥ printing as a ٠.
- **TYCN**, balance sheet, accumulated losses: the line prints as 10,204,125. Equity 18,705,858 + non-current 10,000,000 + current 1,329,059 = 30,034,917 = total assets, and that needs accumulated losses of 15,204,125 - later confirmed outright by the statement of changes in equity, which prints (١٥ ٢٠٤ ١٢٥) for the same date. The same ٥-as-٠.

Both were logged as the arithmetic gives them and flagged as open digits, not silently corrected: the correction is only allowed where a second proof names the digit, and in TYCN a second document did.

**A total that closes both ways is not proof the inputs are right.** SMFR's balance sheet closed both ways, to the pound, in both columns - and its columns were reversed relative to the printed header. What corrected it was the cash tie across two statements: the cash-flow column closing at 4,579,386 and opening at 8,643,107, which only one assignment of the balance sheet's columns can satisfy. The order that produced it: **the identity first when the doubt is a figure on the page, the cash tie when the doubt is which column the figure sits in.** A single page can be internally perfect and internally backwards.

## A hold that lives in memory is not a hold, 1 January 2027

The capital-return arrow was described as "a pilot on ABUK". `ui2026/CapitalReturns.tsx` has no allowlist, no feature flag and no mention of ABUK: the arrow renders for any record whose `drawer_notes` carry three lines tagged `(العائد)` or `(التدفق الحر)` and prefixed معناها / بتأثر / مقارنة, and a record without the tags gets no arrow at all. ABUK's own notes are untagged, so the pilot code was not in the pilot; the arrow has been live on BONY for as long as that record has carried tags. The only thing that has ever limited the arrow is whether a record carries the tags. A real limit has to be built, in the data or in the component.

**A sentence in an auditor's mouth is the worst card error.** `warning_ar` renders under the label «تحفظ المراجع» - auditor's reservation. An interpretation written for the reader must never go in that field, however well it fits the space: it borrows the auditor's authority for words the auditor never wrote.

## The range tests the inputs; the identity only proves they close

Where a computed rate has a known plausible range, the range tests the inputs. A 94 per cent effective tax rate is impossible, so
the leading digit had to be wrong. This catches errors the balance-sheet identity accepts, because an identity is satisfied by any
set of figures that happens to close.

Reader 2 found a revenue printed as 450,234,284 that it had read as 45,634,284, caught by a 94% tax rate and not by the identity,
which would have accepted the wrong figure.

Both tests are worth running and they are not the same test: THE IDENTITY CATCHES A GLYPH, THE RANGE CATCHES A FIGURE. Use whichever
the page gives you, and where both are available, the range first.
