# Known defects

Written by the publisher, newest first. One entry per defect that is real, reproducible and not yet fixed, with the date it was found and the thing that proves it. An entry leaves this file when it is fixed, and the commit that fixes it says which entry it closes.

Every count in this file says whether it measured a page a reader sees or a renderer's output. They are not the same thing, and this file got that wrong once.

## 2026-12-31 — SUGR's ex-FX base reproduces nothing and was never derived: UNRESOLVED, and the generator is upstream

SUGR's assumption sentence printed «ربح السنة في حساب الربحية من غير فروق العملة (0.49 جنيه للسهم) ... حوالي 118 مرة»,
and 0.49 x 142,198,075 = 69.7m. Nothing on the page or the card produces 69.7m: not the nine-month profit 185.2m, not
the card's own basis (ex-FX 24.2m, annualised 32.3m, EPS 0.2269), not the statement's printed EPS 1.13, not the book
value 19. The ratio to the card's basis is 2.16 and 2.16 is producible from nothing on either file, so the base is
self-consistent - 69.7m reproduces the 118x, and the 118x reproduces the 1.0%-of-price clause - and sourceless.

**The sentence is repaired and the input is not found. This entry stays open as UNRESOLVED, not fixed.** The multiple
was dropped by `scripts/page_ratio_rule.py` (a base that reproduces nothing from the page's own figures does not
print), so SUGR no longer shows a wrong multiple; it still shows the base, and the base is still unexplained.

Two facts narrow it. First, 0.49 is in SUGR's page at its FIRST committed version, 3437abd, and is unchanged through
every build since, so nothing recomputed it and nothing ever checked it - it is not drift and not a stale carry-forward
from a figure that was later corrected. Second, 3437abd is a 1,732-file bulk import by the Instinct Agent on 28
December, and no script in this repository writes `assumptions_ar`: `page_ratio_rule.py` rewrites numbers inside those
sentences and never writes their words. **So the page generator that emitted 0.49 is upstream of this repository and we
do not hold it.** That is the finding, and it is the same shape as the assumption sentences having no writer: a figure
the app shows is produced by a process nothing here can inspect.

**And the limit this establishes is worth more than the defect: some of the figures this app prints - on 228 pages -
come from a process outside every tree we hold.** No check inside this repository can verify such a figure from first
principles, because the statement, the field and the computation all live upstream. The only check that can work here
is disagreement: a figure that does not reproduce from anything else the page or the card prints. That is exactly what
caught SUGR - 0.49 produced 69.7m, which produced the 118x, which produced the 1.0%-of-price clause, and none of it
reproduced from 185.2m, 24.2m, 32.3m, 0.2269, 1.13 or 19. So the next person should look upstream for the cause and
should not spend another day looking in here for it; what belongs here is the disagreement check, which is now
`period_findings()` and the rules beside it.

What closes this entry: the field, read, or computation that produced 0.49, named with its source and its date - or a
decision that the sentence's base is generated fresh from the statement each build rather than carried.

## 2026-12-25 — The check and the thing checked shared a blind spot: price_only_sync compared dates and never prices

A card whose `price_date` already matched the store's bar date was treated as synchronised and skipped. A restatement
changes the price AT a date the card already carries, so `corporate_action_restate` rewrote EASB's 2026-12-16 close from
5.47 to 4.376 and `price_only_sync` could not see it: the card kept printing 5.47 at that same date for a day and nothing
was red. Fixed in e6499eb5 (same date with a different close is a card that has to move). **This is not the two-records
class — it is one record compared on the wrong field**, which is why both sides agreed: the sync asked "is the date
current?" and the restater changed everything except the date. The question to ask of a comparison is which field proves
the two sides agree, not which field is convenient.

## 2026-12-25 — Two records of one fact, one updated: the store advanced and its manifest row stayed behind

The per-code repair wrote `store/COSG.json` to 2026-12-24 and left COSG's row in `store/manifest.json` on 2026-12-21, so
`backfill_behind` still reported the code behind and the count could never go down — a store that had advanced and a
record that said it had not. Fixed in ed2d674f (the manifest row is rebuilt from the store file for every code the repair
touches). The same shape appeared twice more the same day: EASB's store was restated 5.47 -> 4.376 and its card kept
printing 5.47 for a day because `price_only_sync` compared dates and never prices (fixed in e6499eb5), and MPRC's card
printed a band on an EPS base dated before a re-basing the source had already applied. **The class is the one to watch:
one fact, two records, one of them written by a different code path.** Any writer that updates a value must be asked
which other file already holds it.

## 2026-12-24 — A build that died before the settle left its date stamp behind, and the gate read the stamp as proof it had finished

The site has been in two states at once and both were presented as the same session: the cards are current to 23 December
and `flow_signal.json` is at 20 December, because the only writer of the flow signal is close-build step 3, and every
scheduled run since has declined at the gate before reaching it. The cause is not two writers disagreeing. It is one
build that wrote half its output, failed, and left a date stamp that made every later run think the work was done.

What proves it, from the runs themselves and not from a summary:

- Run 104 (2026-12-23T16:42:11Z) logged `session=2026-12-23`, `reason=store already has 2026-12-23 and the analysis is at
  2026-12-23`, `timeok=true`. Nine steps succeeded, thirty-two were skipped. Runs 102 and 105 have the same shape. Run 106
  declined at 21:22 Cairo, after the 21:00 cutoff, and that decline is honest.
- The analysis for 23 December was written at 2026-12-23T14:57:45Z by commit df5cc74, and the card templates six seconds
  later by 489927b8 - the last commit in this repository whose message is the generator's own. Both came from run 101, a
  close-build dispatched at 16:51 Cairo, which committed them and then went red at 2, 4zg, 5bg and 7a. Run 100, dispatched
  at 16:42, did the same and failed at 6, 4zg and 7a. So the build did execute that afternoon; it died before the settle
  step and left the analysis committed behind it.
- `signals_prelim.json` said `session_date 2026-12-23, settled false` in that commit and in every later commit that day.

So a full analysis was committed by a run that failed before it settled the session, and the gate then read the date
stamp it left as proof the after-close pass had run, and declined every later run. The guard locked the door behind work
that had not finished - and the settle, the step that makes a close final, never ran at all that day.

Partly fixed the same day: 4034d8d makes the gate run when the settle files say the session was never settled, and 45efe6c
judges the decline so a run whose every build step was skipped cannot report success.

Still open: nothing stops an analysis run outside the scheduled build from writing `computed_for` for an unsettled
session, and the flow signal still has exactly one writer, in the build body that was not executing.

## 2026-12-21 — The news box's closed line is undated on the 10 pages that hold no items, and «في آخر 30 يوم» ages without saying so

Found while answering whether a failed nightly pull can leave a page reading as current. Two separate things, both
open, both waiting on a copy decision from the owner. Nothing here is fixed.

1. **The closed line.** `news.tsx` builds the line a reader sees without opening the box from the items' own `date_ar`,
   and that is right: MASR reads «آخر الأخبار — 8 إفصاحات، آخرها 15 ديسمبر 2026» and COMI «آخر الأخبار — 4 إفصاحات،
   آخرها 10 نوفمبر 2026», each dated by the newest filing and never by the build or by the pull stamp, so a failed pull
   leaves a box that reads as old. The exception is the 10 pages whose box holds no items at all (EHDR, ELWA, GOUR,
   IRON, KWIN, OCDI, OLFI, QNBE, RKAZ, SIPC): `!pmItems.length` returns a bare «آخر الأخبار» with no date. Rendered
   proof, 2026-12-21, EHDR on the المالي tab: closed line «آخر الأخبار»; opened, «مفيش عندنا ملف أخبار للسهم ده. قرأنا
   الإفصاحات الرسمية من البورصة في آخر 30 يوم: مفيش ولا إفصاح. آخر إفصاح عند الشركة قبل كده يوم 8 نوفمبر 2026.» The
   date is inside, not on the line a reader sees. Proposed shape, not built: «آخر الأخبار — مفيش إفصاحات حديثة، آخر
   تحديث 20 ديسمبر 2026», from `news_as_of_ar`'s date.

2. **The window sentence.** `scripts/news_pull.py` writes «قرأنا الإفصاحات الرسمية من البورصة في آخر 30 يوم» into
   `news_disclosure_ar`. The count and the item dates inside it are real, but the window is relative and ages
   silently: a page whose pull stopped in November still says «في آخر 30 يوم» in December. The pull's own stamp
   («آخر تحديث للصندوق: ...») sits in the same paragraph and is the only thing dating it. Naming the window by its two
   dates instead is a copy decision, not a defect fix, and it is the owner's call.

Counts here measured the page a reader sees: 226 pages with a news box, 216 carrying items, 10 carrying none, read off
the deployed site on 2026-12-21 and cross-checked against `studies_rest/studies_rest/pages/*.json`.

## 2026-12-16 — tv_close_rows.json is empty after the close, and that is the design working, not a failure

Found while asking why the page showed a 16 December close labelled TradingView while the file that should let a reader
verify it was empty: `tv_close_rows.json` rebuilt at 17:27 with `date: null`, empty `chain`, empty `rows`, empty
`series`.

It is the designed end state. `signals_gen.py` keeps a TradingView scan bar per session only while the store has no bar
for that date: "when Starta's bar for a stored date arrives (date <= as_of): compare, record, drop the TV rows of that
date". At 17:25 the store's `as_of` was 2026-12-16, so both stored days - 15 and 16 December - were compared and dropped
in the same pass and the chain came out empty. The stand-in was superseded, so it stopped existing.

The check that replaces it is recorded per date in `signals_live_ledger.json` under `tv_reconcile`, not on any page:
15 December compared 221 with 0 differences; 16 December compared 221 with 51 differences, median 0.90%, largest 7.50%
(UNIT 15.73 against the store's 16.91), 35 codes over half a percent. Those 51 are the reason the drop exists.

Two gaps this leaves, neither fixed: no page tells a reader that the close was checked against a second source at all,
and the 15:26 prelim snapshot those scan rows came from is also the input to the preliminary sparks block, so an early
close in that file has a path to a page that is not this one.

## 2026-12-16 — A build can publish a tree nobody regenerated, and the guard cannot see the tree

`daily.yml` gates its data steps on the event: `if: github.event_name != 'push' && github.event_name != 'workflow_run'`
on "Refresh data", "Save refreshed data" and "Refresh index data". Every deploy in ordinary operation is a `workflow_run`
or a `push`, so a deploy regenerates nothing. It builds the tree exactly as committed and publishes it. That is by
design - the data is written by the workflows that own it, not by the deploy - but it means the deploy is only ever as
consistent as main happens to be at that moment, and nothing on that path checks.

The publish guard does not close the gap: it reads `store/index.json` and compares its newest session to the last
completed one. It asks whether the store is current, never whether the files that read the store agree with it.

On 16 December both halves met. The 15 December store was written by hand (50fb095c) because the 16:40 build the day
before had died at 4z before its data commit. The store said 2026-12-15 and the slim was regenerated with it, while
`fairvalue/ranges.json` stayed priced at 14 December for 221 rows, the pb cards at 10 December for 211, and
`card_status` and `signals_tab` at 14 December. `scripts/page_price_vs_slim.py` on that tree reports DIFFERS page after
page - ADIB printing 46.80 against a slim of 45.50, AFMC 127.82 against 123.98 - and the guard passed the tree anyway,
because the store was as new as the session. A deploy would have published a 15 December price above a 14 December
analysis on a page readers open during the session. Caught before it ran, and the store was held back (d7f6f6d8) so the
guard would fail and nothing could deploy.

The check that would have caught it in the deploy path already exists and already gates the other path:
`scripts/page_price_vs_slim.py` runs as a gating step in close-build (7a3) and not in daily-build. A build that publishes
without regenerating should at least assert that the tree it is about to publish agrees with itself. Not built.

Both halves are the defect: a deploy that regenerates nothing, and a guard that checks one file's date instead of the
tree's agreement. Either one alone would have been survivable; together they publish whatever main holds.
## 2026-12-16 — A session can vanish between two builds, because the store writer never asks what came before

`scripts/store_extend_session.py` appends one session's TradingView close to every store file. It has four guards, and
none of them is about continuity: an invalid bar (`0 < l <= min(o,c) <= max(o,c) <= h and v > 0`), a move over 12 percent
against the previous close, an overlap disagreement over 0.5 percent on the last three stored dates, and `already has
DATE`, which skips a file whose last bar is at or after the date being appended. Nothing asks whether the last bar is the
session immediately before the one being appended.

So a missed session is not an error, it is an accepted input. On 15 December the 16:40 build died at step 13 (4z) before
step 6b committed, so the store kept 14 December, and today's gate publishes today's session (`session = d.isoformat()`
in `scripts/close_build_gate.py`). Today's build would therefore have appended 16 December onto a store whose last bar was
14 December: the series would have run 14, 16, and 15 December would never have been in it at all, with its 222 scan rows
sitting unused in `tv_close_hist.json`. No gate would have caught it: `close_build_check.py` compares each code's last
segment date to the session being published, and 16 December is the session being published.

Caught on 16 December before the build ran, and the session was written by hand from the rows already on main
(50fb095c: `store_extend_session 2026-12-15` extended 221 codes and excluded 7 with the reasons in
`store/session_extend_report.json`, then `store_index.mjs`, then `slim_regen`). That is a repair, not a fix.

The guard that should exist: before appending session S to a file, the file's last bar must be the trading session
immediately before S, or the run stops and says which code and which date. A store with a hole in it is worse than a
store that refused to build, because the hole is silent and the refusal is not.

Not fixed. The repair of one session is done; the check that would have made it unnecessary does not exist.

## 2026-12-16 — A deletion justified by a claim nobody checked, and the gate that proved the deletion right

c180ecd emptied the caller allowlist and deleted six data files on one sentence: the derivation behind them is committed
and rerun every build. For `fairvalue/band_rules.json` that sentence is false, and the file is the proof of both halves of
this entry. Nothing in the tree at c180ecd^ mentions band_rules in any .py, .mjs, .ts, .tsx or .yml, so there was no
committed generator to rerun and no second copy anywhere. The file was 156,389 bytes and 7,031 lines with 14 top-level
keys, four of them assert_ blocks (A2_peer_count, A3_constant_drift, band_has_caption, method_question_move) and the rest
captions and contract data; it was written once by a review pass in c40bf029 on 1 December and nothing has written it
since.

The first response was to restore it (91001ee8, +7,031 lines, blob 55aa9f06, byte-identical to the deleted file) on the
reasoning that a deletion resting on a false reason must be undone. That reasoning was wrong and main went red inside a
minute: caller-check fails with `FAIL data: fairvalue/band_rules.json (no code reads band_rules.json)`, on the
push-triggered run 49739366072 at 06:57:31Z and again on the scheduled run 49739510484 at 06:58:33Z. The revert
(7dd9e676) put main back to green (run 49744087794).

So the correction of record is three statements, not one. The deletion was correct. The sentence justifying it was false.
And the caller-check is the proof of the first: a gate that fails a data file because no code reads it establishes that
nothing consumes the file, which is a fact no grep can dispute because the check is the grep. A false reason for a correct
action is not the same as a wrong action, and treating the two as the same is what made the restore.

The class is open, and it is the reason this entry stays. Nothing in the tree checks a deletion's stated reason, so
"the derivation is committed and rerun every build" is unverified until a person greps for the derivation. The other two
files in that sentence, `fairvalue/panel.json` and `fairvalue/peer_multiples.json`, are still deleted on a reason nobody
has shown true in either direction. Until a check exists, the rule is that a deletion's message names the file that
rebuilds the deleted thing, and the reviewer greps for that name before the commit is trusted.

## 2026-12-14 — Two frozen card lines that print a price, both low, neither fixed

Found while fixing the UTOP card on 14 December, measured from the renderer's own output, not from a page a reader
sees: pb_reprice's skipped_roundtrip log on origin/main reports 322 card lines it keeps rather than re-renders, 203 of
them kept, across 134 cards. 118 of those cards carry a price written into the prose. Checked one by one against each
card's own price and against the store close, they split: 115 print the card's price and the card is at the close;
2 print a price that is not the card's own (below); 1 prints the card's price but the card itself is a session behind
(JUFO, 21.77 on 9 December against a close of 21.98 on 10 December — the next price sync moves both the field and the
sentence). So the frozen population is a refresh path that has stopped round-tripping, not a hundred and eighteen
wrong pages, and the number that would actually mislead a reader is one: PHTV, fixed on 14 December by removing a
band-edge sentence whose condition no longer held at the current price.

The two that are real but left alone, by the parent's decision on 14 December, because neither misleads about the
session it names:

- FIRE. studies_rest/studies_rest/pb/FIRE.json lines_ar[4] says the price is 4.1 dated 10 December 2026, and the card's
  price is 4.14 on the same date. One decimal short, same session. It reads as a rounded price, not an old one.
- JUFO. The card's price is 21.77 on 9 December against a store close of 21.98 on 10 December, so the card and the
  sentence agree with each other and both are a session behind. That is a price-sync question, not a prose question.

Neither is fixed here. Both leave this file when a build moves them or someone decides the wording.

## 2026-12-13 — A share count that reproduces from nothing, in three files

AIH's card carries 1,558,168,698 shares in studies_rest/studies_rest/pb/AIH.json (eps.shares, eps.shares_status, the basis prose) and in both fairvalue rows (ranges.json basis, ranges_slim.json basis). Note 17 of the 9M 2026 consolidated statements states 1,558,128,698 three times: capital 296,044,453 at 19 piastres, and the split-off entity's 171,394,157 at 11 piastres. Both capital lines reproduce on 1,558,128,698 and on no other count, so the file is 40,000 shares high.

The BVPS of 0.104768 is consistent with the file's own count: 163,246,025 / 1,558,168,698 = 0.104768 to six decimals. The book per share was not computed elsewhere and pasted in; one wrong input was carried through the arithmetic correctly, which is why the error survived a card reviewed three times. On note 17's count the book is 0.104771 (163,246,025 / 1,558,128,698 = 0.1047706). Neither figure moves the band's endpoints at two or three decimals; what is wrong is the record. Corrected on 13 December after the arithmetic was re-run: an earlier draft of this entry said the BVPS reproduced from neither count and that the book had been computed elsewhere, and both of those were wrong.

Read from the statements on 13 December, page 4 (balance sheet) and note 17, page 24, of https://foudalens.com/disclosures/AIHC.CA/financial_statement/2026-11-30_298764_1.pdf. The balance sheet also pins the anchor: capital 296,044,453 + split reserve 26,377,872 + legal (1) + fair value reserve 14,737,219 - revaluation deficit 52,207,561 - 9M26 loss 121,705,957 = 163,246,025, and with minority 47,324,416 the total equity is 210,570,441.

Not fixed, and the reason it is not fixed here: the band this BVPS multiplies is Youssef's 2 December instruction and the review is his to decide.

Whether this is one row or a class is open. 124 of the 228 pb files carry a share count, each written into its own file with no single source of truth, and only 3 of them state a share count, a capital and a nominal value in a form a script can test, so a sweep of the tree cannot answer it. The check that caught this one is cheap per card and needs the statements: capital divided by nominal, or parent equity divided by the printed book per share. Until that runs, treat every card's share count as unverified.

A tolerance worth writing down before anyone runs this again: an equity stated in millions to one decimal cannot test a book to six decimals. Running the printed book against parent equity divided by the count over the 37 cards that state all three in a scriptable form flagged 11, and 8 of them (APSW AXPH FNAR ISMA MEPA NCCW NINH UNIT) differ only by what a 0.05m rounding produces. The other 3 (GIHD IBCT RUBX) were the sweep's own fault and not the cards': a "= X جنيه للسهم" pattern reads an earnings-per-share sentence as a book, and an equity pattern that ignores the period takes a prior-year equity against the current book. Each card is consistent on its own stated book: GIHD 63.4m / 5,625,000 = 11.27, IBCT 70.12m / 24.34m = 2.88, RUBX 240.93m / 61.52m = 3.9163. A usable test has to anchor the book to the sentence that states the count and the period together, and reject a per-share figure that belongs to an earnings sentence; below that bar the check cannot be automated from the prose, and the statements decide card by card.

## 2026-12-13 — A base that lives in the card and not in the row the build computes from

Four rows — APSW, EGTS, TWSA, CERA — carried a base in their pb card and lost it, or lost its date, in `fairvalue/ranges.json`, the file the build computes the band from. The page printed a band out of the card while the row said `computed: false`, `reason: «no base»`, with no base, no base_date, no base_source, no method and no mult. That is one class, not four accidents: nothing compares the row to the card, so the two can drift apart in silence and the page keeps printing whichever one it happens to read.

Restored on 13 Dec: APSW (0.2455 at 30 September 2026) and EGTS (0.47309 at 31 March 2026), each band derived from the base and the card's own peer block and reproducing the card exactly. Re-cut on 13 Dec: TWSA, from a 30 June book three months old to the filed 30 September statements (1.17597, band 1.21 / 1.33 / 1.75). Relabelled on 13 Dec, not restored: CERA, whose base is real (TTM EPS 0.01419) but whose multipliers are the app's own coverage set with n = 0 ceramic peers, so the sentence says reference set rather than peer band.

The fifth shape is one level up, and it is the same defect: a card can carry the base and still not carry `base_date`, and `DecisionCard`'s footer picks `base_date` before `mult_date` before `as_of`, so the page named the peer-panel date as the date of the band's base. APSW's and EGTS's cards got `base_date` on 13 Dec; 203 of the 225 cards already carried one.

A check comparing a row's base to its card's base is cheap and would have caught all four: both files are in the tree, both carry the number, and the comparison is one field per code. Not built today. Until it exists, the rule is that a band's base belongs in the row the build computes from, with its date and its source, and the card's base is the cross-check.

**A press number sitting inside a band sentence: counted, 3 cards, none live.** CERA's band sentence carried a 20.41m currency loss that came from جريدة المال, not from a line of the statements, and it was re-sourced on 13 Dec to the filing (standalone 9M 2026, printed page 3, row «(خسائر) فروق عملة», (20,407,921) nine months). Swept on 13 Dec across all 228 pb cards and every text field (headline_ar, method_ar, confidence_ar, lines_ar): a named outlet or an explicit press attribution in the same string that carries the band figures or the gap occurs on exactly three cards, ALCN, BIOC and CLHO — and on all three the band is withdrawn and the press attribution is the stated reason for the withdrawal («النطاق اتشال … أرقام صحفية» / «من أخبار»). No card carries a press attribution inside a sentence about a live band.

The limit of that count, stated so it is not read as a clean bill: it is a string scan for an attribution. A press number pasted into a band sentence without naming its source would not be caught by it, and CERA's was caught only because it named جريدة المال. Catching the unattributed case needs the number traced to a leg record, which is the trailing-twelve-month leg item, not this one.

**A source that answers plausibly and wrongly.** Right after a merge, `raw.githubusercontent.com` can serve the previous version of a file: seconds after #53 merged it returned the pre-change `fairvalue/ranges.json`, which reads exactly like a merge that did not take. Anything that reads a file straight after a merge reads it through the contents API; raw is evidence only once enough time has passed that we are no longer guessing how much.

## 2026-12-13 — A card's band decision lives only in its prose

Eleven codes carry a live band in `fairvalue/ranges.json` (`computed: true`, `band_kind: formula`) whose decision card used to print «مفيش نطاق معروض» beside it: AIFI AMES AMII CPME DOMT MENA MMAT MOED SDTI SNFC VERT. Found by a sweep of every `market_multiple` sentence that denies a range against `ranges.json`, after QA photographed six of them on build mxlliozm at 10:53. The cards print the band, so the band stays and the sentence became a caveat on it (`fairvalue/mmc_recorded_reasons.json`, the same change that makes a recorded reason survive the nightly regeneration).

What is still missing: the decision itself is written only in the Arabic caveat. In the data, `direction_withheld` is `false` on all eleven, and it must stay untouched, because it already means "the direction claim is withheld because the price is soft": `scripts/ranges_reprice.py` line 53 sets it as `bool(prov and near)`, `scripts/unconfirmed_flags.py` line 23 sets it on a computed row whose price is unconfirmed, and `scripts/close_build_check.py` line 39 fails the build when a `price_unconfirmed` computed row lacks it. Putting the band decision in that field would give one field two meanings and break a gate that works.

The fix, on a day the pipeline is not otherwise being touched: a field of its own, written by `ranges_reprice` from the card rather than from a second hand-maintained copy, plus a check that it cannot lapse (the 2 Dec KABO/SCTS lapse is the precedent). Not done on 13 Dec because the recorded-reason change landed the same day.

## 2026-12-13 — A tool that cannot see a state the repo deliberately contains, and a note checked in the bundle and not on a page

**range_withdraw.py is blind to the six rows 333c3e3 created.** The script withdraws a card whose plan row carries no band, and it decides that with `plan_band(row)`, which tests `row.range.low/high`. Commit 333c3e32 (11 Dec 2026, "the six held bands keep their range pair while computed stays false") put the band back on six rows on purpose — AIH, APSW, CERA, EGTS, SPIN, TWSA — each with `computed: false`, `reason: "no base"`, `band_kind: "none"` and a `range` identical to `stored_range`. Run on the tree of 13 Dec, `python3 scripts/range_withdraw.py . --check` reports `cards_withdrawn: 0`: the tool sees a band on every row it was built to withdraw. Do not "fix" `plan_band()` to honour `computed`/`band_kind` as a maintenance step. The first honest run would withdraw all six cards at once, and AIH's band is the user's own instruction of 2 Dec 2026 («اعرض وراجع حساباته» — show it, and review its figures), which is his to reverse, not ours. Settle the AIH review first, then this state, as a decision.

**A note corrected for two held codes was verified in the bundle, not on a page.** notes.json's AIH and ASPI entries were rewritten on 13 Dec (e362dea5) because the old sentence — no September 2026 statements published at the time of the review, from a 24-25 November search — contradicts what both pages now read. `NoteCard` and `SourcesBar` render only for a code that is not held (`held ? null : <OnTab id="f">…` in `idx.tsx`), and both codes are on the held list, so the corrected text cannot appear on either page yet. What was checked: the deployed notes chunk (`c/UJVAF4O5.js`) carries both new sentences, and the retired sentence survives only on the nine other `no_statements` codes (GDWA PRDC AIFI ISMQ ARAB EGTS KABO SDTI MOED). A bundle check is not a page check: this note stays untested against a real render until one of the two holds lifts, and whoever lifts it should read the note on the page before calling it done.

## 2026-12-11 — A dispatch that counts, and two reads that were not what they looked like

Two procedures from a day that lost three clicks and one false alarm. Both belong to the publishing trigger, not to the incident that produced them.

**Dispatching a workflow.** The button inside the Run-workflow dialog stays `disabled` while the branch list loads, so a click on it - by ref, by coordinates, by anything - does nothing and reports nothing. Coordinates are not the problem and clicking harder is not the fix; two dispatches failed that way on 11 Dec before the control was inspected. The procedure that works: open the dialog with the outer control, poll the button **inside** the dialog until `disabled` is false, click that element, then confirm the run exists through the API (`actions/workflows/<id>/runs`, newest run, `created_at` after the click). A dispatch counts when the API shows the run, never when a click returns true. A click that works navigates the page, because the dialog is a form, so an execute-js call reporting "the page navigated" after the click is the submit landing and not a failure.

**Reading a decision card.** On a stock page the decision card leaves the DOM when the summary tab (الخلاصة) is selected - the tab replaces the card area - so a read taken after that click finds no card at all and reads exactly like a change that removed it. Read the decision card on the default view. And when the question is whether a deploy changed something, clear the service worker and the caches first; a stale bundle answers a different question than the one being asked.

**Before calling a page broken.** Three times on 11 Dec a correct page read as broken in one reader: a confidence line that was live, a decision card that had not been removed, and a list route that returned 79 characters of shell where 228 rows render. Each time the page was fine and the reader's copy of the bundle was not. So the check comes first, and it is a step in the read, not a doubt to note afterwards: clear the service worker registrations and the caches in the browser doing the reading, then navigate to a URL with a cache-buster query before the hash - `/?cb=<unix-seconds>#/all` - so the document is one the service worker has no copy of. Say which cache you cleared and that you cleared it, because a read without that step answers a different question. 79 characters of shell is what a boot that never completes looks like; a missing page says so in words.

## 2026-12-11 — A label rename is not done when the data is renamed

The note `splits_unverified` was renamed to `adjustment_unverified_against_disclosure` across 217 series files, the index and the manifest. The rename changed the data and left the reader: `storestock.ts` decided whether to print the page's splits caveat by testing for the old literal, so on the renamed tree that sentence stopped rendering for every series that carried it. Nothing printed to say it had gone. No reader saw it, because the rename has not been published, but the tree was wrong for about an hour.

The rule this earns: before any rename, grep the whole codebase for the literal and list every file that reads it or writes it. Change the readers in the same change, or keep the old value readable as a fallback, and only then run the migration. A rename that cannot be made backward-compatible needs its readers changed first and the data after.

Searched on 11 December, every file in the repo that carries the literal: 122 `tv_stocks/*.json` source pulls, where the word is what the source said at the time and stays; `storestock.ts`, the reader, which now accepts both labels so a series pulled before the rename still reads correctly; `scripts/rename_splits_note.py`, the migration itself, whose OLD constant must keep the old word to find anything; and this entry. No script, test or workflow compares against it.

A second writer was found in the same search and disarmed: `scripts/held_five_segment.py` built its store notes from a constant naming the retired label, so re-running that one-off on a fresh tree would have written the old label back into five store files. Its guard only protects the tree it already ran on. The constant now names the new label.

## 2026-12-11 — One jump recorded twice, and no cause on any of them

`jumps_detail` writes one entry per move over 25 percent, so a print that drops and recovers is two entries, and a reader of the list cannot tell one event from two. The 37 recorded legs across 20 series are 31 events.

Measured on 11 December by grouping each leg with an opposite leg within four sessions: 31 episodes. Four restore the level within 5 percent of where it started (MOIN 2025-04-29, MOIN 2026-01-06, NIPH 2025-08-06, ARAB 2025-03-11). Three are one bar sitting on a different basis from its neighbours, with the correct value not established (CRST 2025-09-22, HBCO 2026-09-21, INEG 2026-11-16). 24 are single legs with no reversal recorded, and each says so rather than naming a cause.

Fixed in the commit that adds `scripts/build_jump_events.py`, which closes this entry. It writes `jump_events` into each series: one record per episode, both legs inside it, and a cause or an explicit unknown. `test_jump_events.py` fails on the tree before the script runs (20 series, 37 legs, no episodes) and passes after (38 legs in 31 episodes). The MOIN record carries the 6 January down leg that the 25 percent threshold missed, because the audit established it; causes taken from a company's disclosure live in `scripts/jump_causes_audited.json` and the script never asserts a cause it cannot see in the bars.

## 2026-12-11 — A missing split-shaped move is evidence the series is already adjusted, not evidence that the adjustment is missing

Read this before any adjustment work. 121 series carry `adjustment: splits` and none shows a split-shaped drop, which was read as "the adjustment was never applied". MOIN shows the opposite. The 0.3-for-1 bonus disclosed for MOIN has its last entitlement day on 11 January 2026 and a reference price from 12 January, and the series moves -2.34 percent across that date instead of the -23 percent an unadjusted series would show, on ordinary volume (77,986 shares). The 6 January bar is the 5 January close divided by exactly 1.3000, the bonus factor, so the factor is in the source's pipeline and one bar took it twice. The raw pull (`tv_stocks/MOIN.json`, as of 30 November 2026) carries the same seven closes as the store, so the fault is TradingView's and not ours.

So do not apply a factor to a series because the jump is missing. The missing jump is the proof the factor is already in, and applying one would count it twice. What is unverified is whether the source's factor matches the company's disclosure, which is what `adjustment_unverified_against_disclosure` says and all it says.

## 2026-12-11 — A hand-written note counted as a box, so a generated empty sentence overwrote it

`has_box()` in `scripts/news_pull.py` returned true when a page carried `news_as_of_ar` **or** `news_disclosure_ar`. QNBE carries a hand-written coverage note in `news_disclosure_ar` and no box, so the page counted as boxed: the per-code probe ran, found nothing inside the window, and the generated empty sentence replaced the note. OCDI is the same shape, with a hand-written note and a manual review stamp reading «آخر مراجعة للأخبار والإفصاحات: 26 نوفمبر 2026».

The two sentences do not say the same thing. The note says we have not opened the company's recent disclosures ourselves. The generated sentence says the 30-day window holds no disclosure. Replacing the first with the second turns an honest «we have not checked» into a confident «there is nothing there», and that is the one class of sentence that must not be published.

Found on 11 December in run 48686261183: the box count moved from 140 page files / 135 with a box / 5 without to 140 / 136 / 4, and the page that moved was QNBE. OCDI was found by asking the same question of the five pages that kept the generated sentence.

Fixed in b93022a5. `has_box()` now requires the stamp **and** `news_total`, because the script writes the two together and nothing else writes them; a page carrying a note and no box is skipped, and the run summary names its codes and the count beside them, so the skip can be checked page by page instead of taken on trust. QNBE and OCDI restored byte-identical to 7574a875, blobs `22e8d21d` and `5de01bc1`.

The fix had one consequence that had to be repaired with it. Requiring the stamp and the total moved FAIT, which carries a hand note and no total, off the probe path and onto the skip path, and the run stopped printing the WARN that announced the two-code mapping gap below. A quiet defect is worse than a loud one, and the change that quieted it was ours, so the skip path now probes as well: read-only, never writing the page, only on pages carrying a hand note, and the summary names each code with the number the probe found so the warning is per code and not a count.

## 2026-12-11 — Two codes in one parenthesis, and the page loses every disclosure in the window

The exchange's feed prints a company's Reuters codes inside a parenthesis in the subject, and some items print two. `reuters_code()` matches only a single-code parenthesis and `subject_ar()` strips only a single-code marker, so an item carrying two codes maps to neither page.

Measured on 11 December over the 30-day window: 1467 feed items, 233 companies mapped, and 4 items in the window carrying a two-code parenthesis, 2 of them FAIT's and 2 VLMR's. FAIT loses all five of its window disclosures and VLMR undercounts by two.

The per-code probe in the pull finds them, which is why the run summary now prints «WARN FAIT: 5 disclosure(s) in the window that the wide feed did not map to this code; page left as it is». The page is left alone rather than told its window is empty; the counting is still wrong until `reuters_code()` reads every code in the parenthesis.

## 2026-12-10 — A value written in a shape the reader of it cannot see

`scripts/pages_price_sync.py` recomputes a card's market cap only when the sentence carries the string "مليار جنيه" with that exact phrasing. DSCW's line reads "القيمة السوقية 3.99 مليار (1.39 ضرب 2.68 مليار سهم)", which never matches, so the cap stayed at the 1-2 December price of 1.49 while the price fell to 1.39. Of the 124 cards carrying a price and a share count, DSCW is the only one the sync cannot reach and the only one wrong.

This is the third instance today of one failure: a value written in a shape its own reader cannot see, the other two being the guarded cards whose published sentence the app discards and the withdrawn cards whose method sentence still narrates the band. The second half of the fix belongs to the frozen-card-line work: when the sync cannot match a sentence it must say so, not leave the old number standing, so the next one of these fails loudly instead of quietly.

## 2026-12-10 — Two rows, one commit, because the editor writes one file at a time

ZEOT's re-cut and VALU's withdrawal share commit 270a4d95 in `fairvalue/ranges.json`, and their `ranges_slim.json` rows share 3767cfc3. Nothing is missing: the desk's two patches each touch that one file, and the web editor commits one file per commit, so both rows went in together. ZEOT's caveat typo is in the same commit as its re-cut for the same reason. Read this before hunting for a commit that does not exist.

## 2026-12-10 — The build writes sentences the page will not show, and the guard replaces instead of annotating

`valuationGuard.ts` line 3 holds `GUARDED_CODES`, 48 codes, with the comment "Closed local pilot contract". It was added on 1 Dec 2026 in `ea2768e9`, whose message is one line and carries no reason. Its data source is `status_projection.json` (`as_of` 2026-12-01): 34 `dto_codes` plus the codes that have no row in `market_multiple_cards.json`. That file's own `ownership` block says the DTO is authoritative for a code with a row and the projection is a label only for a code without one.

`multiples.ts` does not follow that. Lines 107, 113, 168 and 306 return `safeLegacy(d)` for every guarded code except UTOP, which replaces the card outright: `headline_ar` becomes the generic review line, `price` and `range` become null. So the guard does not annotate a card, it substitutes for one, and the sentence the build wrote into that card is written for nobody.

What a reader actually sees, checked on the live site on 10 Dec at build 09:52, five pages read directly:
- 11 guarded codes have a `hold_only` row whose `sentence_ar` is a dated, sourced reason, and the page shows it: AALR, ACAMD, ADRI, AMPI, CAED, DGTZ, EALR, LUTS, MOIN, NIPH, TYCN. Read on a page: ADRI, CAED, MOIN. The other eight were not read before this entry was written.
- 9 guarded codes carry a sourced label in `status_projection.json`, and the page shows it: AMER, GPIM, ICID, IDRE, NHPS, SUGR, OCPH, PHGC, SCFM. Read on a page: AMER.
- 15 guarded codes have a DTO row whose state is `market_multiple` but whose `sentence_ar` is empty, and no projection label. These print the generic "under review" line with no date and no path out: AFMC, AIFI, AMES, AMII, BIOC, CPME, DOMT, INFI, MENA, MMAT, MOED, SDTI, SNFC, VERT, ZEOT. AIFI and BIOC verified live; the rest by the same code path.

Correction of record: this was first reported as 39 pages printing the review line, counted by calling `fillTemplatePb` directly and never opening a page. The number is 15. A renderer's output is not a reader's experience, and the count that matters is the one taken from the page.

So the defect is not that the app holds 48 codes. Where a reason exists the app is right and the build's sentence is wrong: for CAED the build publishes "above the range by 1679%" from inputs its own DTO calls not sensible. The defect is the 15 with no reason, and the implementation that discards a published sentence to print a generic one in its place.

## 2026-12-10 — Two renderers, one template grammar, and the reader sees the one that was behind

`scripts/card_templates.py` writes the card text at build time. `multiples.ts` re-renders the same templates in the browser at draw time. They do not agree, and the one a reader sees is the one that was behind.

Two disagreements, both found today by rendering all 169 templated cards through both renderers and comparing:

1. Slot precision. `{low:2}` and `{high:2}` print differently: the build keeps the value's own precision and pads to the slot (`13.30`, `0.5441`), the app prints exactly the slot's decimals and drops the trailing zero (`13.3`, `0.54`). On a card whose bound is `0.5441` that is a different number in the last digits, on a card nobody is looking at.
2. The `notnear=` condition. The build understands it; the app does not, and fails closed (`multiples.ts` line 166: unknown tokens are `bad_template`). Four cards use it (ARCC, AREH, FWRY, JUFO), so at any price inside their range the app cannot render them at all and leaves the stored sentence standing. They read correctly today only because the build wrote them today; tomorrow their sentence stops following the price. **Fixed 2026-12-11, commit `539ccc969e`**: `notnear=REF` is now the exact complement of `near=REF` in `multiples.ts` - same ref set, same threshold, same tie guard inverted - proved red then green by `test_notnear.mts` (9 failures on main before, 13 assertions after), and the renderer now records every card it serves from its stored sentence (`badTemplates()`, with code, template key and token), which `scripts/card_test_gate.py` prints into the build log and the run summary.

Proof, 2026-12-10, every templated card with a price, both renderers, the card's own price as the input: 114 render identically; 13 differ only in slot precision; 37 show the app's review/hold placeholder where the build wrote a price sentence (a separate gate, not a formatting fault); 1 (UTOP) takes a different branch.

Order of work: precision first, then the token, both before a close. After both, the invariant is one sentence: the app renders what the build wrote, character for character.

## 2026-12-10 — Editing a file too large to replace whole

A script file passed to the browser is capped at 262,144 bytes, so a whole-file replace cannot carry a file like `fairvalue/card_templates.json` (436,325 bytes). Do not try: the edit silently never runs and the hour is gone.

Do this instead. Open the editor page, read the buffer with `view.state.doc.toString()`, find the row by its key, bound the window at the next row key, check each string you intend to change appears exactly once inside that window, dispatch only those ranges, then hash the **whole buffer** and compare it with the sha256 of the locally edited file. Submit only on an exact match. Proof: GBCO's row, 2026-12-10, whole-buffer sha256 `6e27364c7780f62ee1f32fe0c6a1c8599e83d6de58d014ccfcd21709e358e622` matched the local file before the commit went in.

## 2026-12-10 — Three page states that read alike unless you name the route

A study page is drawn from the card, so the page and the card can disagree in two directions, and the app has a different sentence for each state:

1. `#/s/CODE` — the page. Renders the study from the card.
2. `#/CODE` — a bare code. The app only knows `#/s/CODE`, so it answers «اللينك ده مش معروف عندنا». This is not a missing page; it is the wrong address.
3. `#/s/CODE` on a code with no store row at all — «اللينك ده قديم أو الصفحة اتشالت». SIDC and EEPM answer this. CME joined them on 2026-12-10: its list badge reads ready while the page says the page is gone.

Read a missing page off the bare route and it looks like state 3, which is how three existing pages were reported as absent on 2026-12-10. The check, every time: open `#/s/CODE`, quote the sentence the page gives, and name the route in the report. A bare code and a code under `/s/` are different addresses.

## Deleted suites (24 December 2026)

Four test files were deleted rather than repaired, each because it describes a shape the repo no longer produces. They
are recorded here so the next reader does not rediscover them as gaps.

- `test_amia_swdy_lift.py` - a data-presence regression for the AMIA/SWDY price-hold lift of 2 December, pinned to the
  settled 30 November closes and that day's TradingView segment. The lift is history; the assertions can only be kept
  green by freezing the store at a session it has moved past. Delete-with-a-note was the decision taken earlier.
- `test_band_threshold_batch.py` - the 2 December band/threshold batch (MIPH rounding, the moved `{pct_vs}` thresholds,
  no old threshold surviving). Its T4 - every number inside an `{{if}}` condition is a current edge or a documented value
  - is superseded by `test_if_condition_numbers`, which does that for every templated card instead of for one batch.
- `test_v93_guidechunk.mts` - it looks for a dynamic-import entry in the built bundle and finds an empty list. The split
  it was written for still happens and is still measured: C9 recorded the first load at 1542 KB raw against 2841 KB
  before the split. The entry no longer reaches its chunks the way the test expects, and nothing in the build intends to
  restore that shape.
- `test_v94_scenchunk.mts` - it asserts that no stale chunk files are left behind, and after a clean `rm -rf dist && npm
  run build` it names twelve files that the build has just written. The sweep it expected no longer happens; restoring it
  would mean a build step whose only job is to satisfy a test.

## 2026-12-24 — A hand-run gate reports on the tree it was run in, not on origin

`close_build_gate.py` reads its scan condition with `json.load(open(os.path.join(root, 'tv_close_hist.json')))`, which
opens whatever is checked out. On a runner that is a fresh checkout of the commit under test, so the read is honest. On
a hand-run it is the local tree, and a tree older than origin answers a question about an older file.

That happened on 24 December. Two agents read the same file ten minutes apart and disagreed by 225 rows to zero. Neither
read was wrong: `tv_close_hist.json` only carries the `2026-12-24` key from commit `dec88ef` (16:19 Cairo), so a tree
checked out before that commit returns `{}` and prints `0`, while origin/main carried 225 rows for the session, built
`2026-12-24T16:18:49+02:00`. The hand-run verdict was a true statement about a stale file.

Two habits follow, and neither needs a code change:

- A hand-run gate verdict is only as good as the checkout it ran in. State the SHA with the verdict, or fetch and reset
  to origin/main before running it by hand.
- The window test runs before the scan test, so an early run says nothing about the scan in either direction. Run #107
  declined on `before 16:40 Cairo` and never reached the scan check; its silence about rows is not evidence of zero rows.

## 2026-12-24 — The gate wrapper slipped to Friday, and it is not the only object nothing calls

`scripts/gate_run.py` was to be wired into `daily.yml` and `close-build.yml` on 24 December, with that day's close build as its proof. It was not wired. The file landed alone in `6e25e1e`; `daily.yml` does not mention it, and `close-build.yml` mentions it once, in a comment that says "no workflow yet runs through it". So the sentence in `GATE_SORT.md` describes an enforcement that does not exist. The date slipped; Friday 25 December is a new date, not an extension of the old one.

Friday is three things in one commit, in this order: regenerate the sort table, confirm `gate_sort_gen.py --check` exits 0, then wire the two callers, then put that check where a red stops the build. The table check fails today - seven drifted lines in `daily.yml`, `publish_guard.py` at 174 in the table against 205 in the workflow - so the table is the entry condition, not a detail.

Four objects on this day exist and are called by nothing: `gate_run.py`, `gate_sort_gen.py --check`, `card_templates.py` (wired only into a manual workflow, which is why the templates were last written by hand), and `score.py`. That is one property of the repo, not four accidents: a thing can be written, committed, documented and never invoked, and nothing fails. The repair is a check in the shape of `caller_check.py`, pointed at `scripts/`: fail when a file is named by no workflow and by no other script, with an allowlist and a reason per entry. It lands after Friday's three, as its own commit, and it does not get to share a commit with the wrapper.

## 2026-12-24 — The same fault from the other side: a file the build reads that no repository holds

The orphan list on this day was about things that exist and are never called. This is its sibling: things that are called and do not exist anywhere they can be rebuilt.

Three instances on 24 December. The icon set: `build.mjs` copies `icon-192.png`, `icon-512.png` and `icon-maskable-512.png` into `dist`, and `git ls-tree` on origin/main returned nothing for all three - they lived only in working trees a previous build had written, so a fresh clone built a site with no icons and nothing failed. The templates: `fairvalue/card_templates.json` was last written by hand because the generator that should write it is wired into no workflow. And the two rules files the crypto desk found hand-edited rather than produced by a step.

Committing the icons makes a fresh clone build; it does not stop the next such file. The check that covers both sides, to be written with the orphan check and in the same shape: every path a build step opens for reading must be tracked, or named as generated by a step that runs before it - and, on the other side, every file under `scripts/` must be named by a workflow or by another script, with an allowlist and a reason per entry. One check, two directions, and neither of them is a document claiming an enforcement that does not exist.

## 2026-12-24 — A repair that reports success on the condition it was written for

The eighth instance in one day of a green that means "the program ran". Step 2c's per-code repair exists to advance a code
whose store row is behind the store's top session. On 24 December eleven codes were behind with a `2026-12-24` bar
sitting in `tv_close_hist.json`, and step 2c went green without advancing any of them: it runs
`store_extend_session.py --repair`, then `git diff --cached --quiet && { echo "the repair changed nothing"; exit 0; }`.
That sentence is true and it is the sentence that hid the fault.

The detection was right. `store/index.json` carries `date` and `as_of` on all 225 rows, they agree, and the step's BEHIND
count said eleven - the correct eleven. The repair then walks each code's missing sessions oldest first from the fetch
this run wrote, applying the 0.5 per cent three-session guard and the 12 per cent previous-close guard, and stops that
code at the first bar that does not reconcile. A code ten sessions behind has its first missing session ten sessions
before the fetch's own window, so there is nothing to reconcile it against and the guard refuses. The guard is right for
a one-session hole and structurally cannot fix a ten-session gap, and the step has no way to tell "nothing needed
repairing" from "nothing could be".

Three parts to the repair, not tonight: step 2c names what it could not advance, with each code's store date and the
reason, and does not go red for it; the repair gets a bounded backfill (sixty sessions) that reaches back to each code's
own last session with the guards still applied at every bar; and a gap bigger than the bound is marked STALE IN THE STORE
with its reason and date rather than left looking like a code that was simply not extended. A reports-only gate reads the
state file and prints the count and the names after the commit, so the number cannot go green and be forgotten.

## 2026-12-24 — A search that keys on a prefix reports the object as missing

Three instances in one day of the same fault: a check that cannot find the object it is looking for reports the object as
missing, and the report is indistinguishable from a real gap.

1. AJWA's method sentence was filed as an unexplained gap for six hours because the search looked for the «الطريقة:»
   prefix. The card renders perfectly; its sentence begins «من غير نطاق:», which the component's own regex already
   allows. The gap was in the search, not the card. «الطريقة:» looked like the name of the thing and was one of two ways
   the sentence can begin.
2. The served-store check whose first version passed on strings and crashed on its first live run, because its test
   population was not its production population.
3. The counterfactual sample drawn from a gate's own passes, so the population it measured was the population that had
   already succeeded.

The habit that fixes all three: check the OBJECT, not a label for the object. Compare each card's own `method_ar` to the
page text rather than searching the page for a word that usually introduces it. Where a prefix is unavoidable, the check
must name the set of prefixes it accepts, and where that set is a guess it must say the guess rather than presenting one
prefix as the rule.

## 2026-12-28 — A renamed feed symbol stopped a close, twice, and nothing looked for it before the build

The feed stopped carrying AIH and started carrying AIHC. peer_compare.py looked for AIH, did not find it, called the
whole feed failed and exited 1. close-build's step 4c refused the session, the data commit was skipped, and the site
stayed on the previous session. The alias that fixed it (AIH read as AIHC, printed when it fires) is a patch on the
symptom. Two things are owed and neither was done tonight:

1. A pre-close check that reads the feed's symbol set and the app's own code list and names every code whose feed
   symbol is absent, BEFORE the build rather than inside it. A delisted code and a renamed one look identical to that
   check, and that is fine: both need a human or a rule to say which. The build should not be where it is discovered,
   and it should not be discovered at step 4c after twenty minutes of work.
2. A feed that cannot resolve one symbol should name that symbol and carry on with the rest, the way the page-level
   guards already do. One ticker cost a close, two re-runs and an hour tonight.

The desk's pre-close check does not cover this: it reads the desk's own files - its tools, manifests and digests - and
this was a source-side rename. A check that reads only what we wrote cannot see what the vendor changed.
