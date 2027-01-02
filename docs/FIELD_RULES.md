# Field rules: what a reader-facing sentence may be derived from

## sector is a filing bucket, industry is the business

Stated 28 December 2026, after BONY's ROCE refusal opened with «بنك» on a code whose own record names it بنيان للتنمية
والتجارة and whose industry field is Real Estate Development.

**THE TAXONOMY STAYS, AND EVERY WRITER READS `industry`, NOT `sector`.** A sentence about what kind of business a
company is must come from `industry`. `sector` is a filing bucket: in fundamentals.json all 17 codes with industry Real
Estate Development carry sector Finance, so "Finance" there means "filed under financials in this taxonomy", not "bank".

Why a rule and not seventeen edits: changing BONY's sector alone would have made it the only developer filed elsewhere
and left the mechanism that produced the sentence exactly where it was. The mechanism was a writer reading `sector`.

Known readers of `sector` in the tree at the time of writing, and what to do with each:

- `peer_compare.py` builds peer-group labels a reader sees from `sector` - for example a code labelled with a sector name
  in its group. A label that tells a reader what kind of business this is must come from `industry`; the peer *grouping*
  may keep using `sector` where the group really is the filing bucket.
- `scripts/fundamentals.py` passes both `industry` and `sector` to `template()`. Whatever that template prints to a
  reader must be decided by `industry`; `sector` may only select a template where the sector is unambiguous (a bank is
  filed as a bank).

Anything else that derives a reader-facing word from `sector` alone is a defect of this class: a field nobody checked,
driving a sentence a reader believes.

## Text is not a source

Stated 1 January 2027, after a count of records whose figures have no provenance came out at four and was really
forty-eight.

A record's trace is one of four things: a **source field**, a **statement reference**, a **page number**, or a **URL**.
A sentence somebody wrote about a number is none of them. `drawer_notes` and `notes` describe a figure to a reader;
they are not evidence for it, and a record whose only company is a sentence is exactly the record nobody can check.

Why it needed writing down: the first count read "has notes" as "has provenance" and reported four unsourced records in
`fairvalue/capital_returns.json`. Restricting the trace to the four things above, the same file had **forty-eight** -
forty-eight cards printing a ROCE or a free-cash-flow figure with nothing behind it. The wrong count was not a
rounding error; it was a different question answered by accident, and it is the same mistake as reading a populated
field as a verified one.

How to apply it, in the two places it bites:

- **A check that counts unsourced records** asks for one of the four and never for prose. If it accepts a note, it
  reports a smaller number than the truth and the smaller number looks like progress.
- **A source field that names a document is still only a claim.** Opening the link is the test: of thirty records with
  `statement_source` inside the limb, nineteen opened on the first pass and ten returned 429 because the host throttled
  the fetcher; retried after a gap, nine of the ten opened, and the last one opened in a browser while a plain fetch got
  nothing at all. A rate limit and a refused client are facts about our fetching, not about the document - every one of
  the thirty names a file that exists. Until a link has been opened, the record is unverified, not missing, and it is
  never counted as absent.

## What may be written when

Two rules from 28 December 2026, both about a write rather than a computation, and both from a mechanism that was
quietly doing the wrong thing until someone read it.

### A dispatcher may ask whether a job is absent or has failed. It may not ask whether a job completed recently.

The session fallback wake asked GitHub "has a price-sync or live-prices run completed in the last 15 minutes" and
dispatched when the answer was no. live-prices is one long-lived loop job with a ten-minute cadence, so a completed run
is the one state it is never in while it is working: the probe measured liveness with a completion test, and the
fallback would have dispatched on a twenty-minute timer forever, or (as it did) fired into the wrong window and done
nothing at all.

A completion probe is only a liveness test for a job that is supposed to end. For a loop: absent or failed is the
signal. Same family as "a check that can find nothing must say what it looked for" - the probe has to know what kind of
thing it is watching.

### price-sync is never dispatched inside the session.

Its cron is 19:00 UTC, after the close, and `scripts/price_sync.py` has no session guard of its own. A hand dispatch at
10:15 writes an intraday print into the store as a close, and no downstream check catches it, because every check
compares the store to itself and they would all agree. During the session the live price lives in `live_prices.json`,
written by the live loop; the store's closes are written after the close or on main's explicit word.

### The general shape of both

A branch that looks correct is not a branch that has an input. The seven render paths for `no_range_reason_ar` were each
correct in the diff and two of them never ran, because the field they read was not the field that reached the screen; the
strip's last-close fallback was correct and did nothing, because the index it reads was only loaded when the session was
closed. When a change does not show up, ask what it read before asking what it said.

## A second share class changes the denominator only when it carries a dividend preference

CCAP, 28 December 2026. Qalaa's paid-up capital is EGP 21.1bn across 4,226,464,000 shares, split 3,216,472,781 ordinary
and 1,009,991,219 preferred. It looks like the textbook case where per-ordinary-share figures must divide by the ordinary
count alone, and it is not: note 8(a) says the preferred carries «the advantage of triple voting right compared with
ordinary shares» and nothing about dividends, and those shares are wholly owned by the controlling shareholder. With no
dividend preference the two classes share the profit rate, so profit per share is the same for a holder of either class -
and the company's own note 10(b) computes basic EPS of 0.679 as 2,871,870 / 4,226,464, calling the 4,226,464 the weighted
average number of ordinary shares in issue.

So the rule is not «preferred shares come out of the denominator». It is: a second class changes the denominator only if
it carries a dividend preference, and the note says which. A preference takes its coupon off the profit before the
ordinary holders are counted; a control instrument with extra votes does not. The answer is in the capital and EPS notes
of that company and nowhere else, so it is read per code and never inferred from the class's name.

The failure this prevents in both directions: dividing by the ordinary count alone where the preferred shares the profit
overstates per-share earnings by the ratio of the two counts, and dividing by the total where the preferred has a coupon
understates them. CCAP would have printed 0.893 instead of the company's 0.679.

## A count that measures a window has to say which window

Two published numbers on the study pages are counts, and both move on their own.

`news_total` counts the disclosures inside a **30-calendar-day window** ending at the pull (`scripts/news_pull.py:295`,
`window_days=30`, written as `len(rows)`), so it falls by itself as days pass. MASR read 15 on 31 December and 14 on
1 January with its newest disclosure unchanged at 31 December 10:11: the window moved, the data did not.

`news_age_sessions` counts **sessions strictly after the newest disclosure in that window** (`scripts/news_age_check.py`,
`sessions_between`), so it grows by one per session and goes back to 0 when a new disclosure lands. 21 of the 226 pages
read 0 today; the rest spread to 11 and beyond. A page can carry age 0 with a total of 14, and both are true.

The box shows a capped list: `--max-items` defaults to 20 and the largest total on any page today is 15, so no page is
trimmed and the printed total equals the visible list everywhere. Above 20 the sentence «تحت آخر N منهم» states the gap,
and the two numbers must not be read as one.

Counts that are **states**, and can be compared between two days directly: the studies ready list (226), `with_bars` in
`store/index.json` (225), `manifest.continuity.gap_count` (8), the `card_status` counts, and the `unavailable` rows (47 for
session 2026-12-31). Windowed over sessions but not drifting with the clock: the 5, 20 and 60-session change ratios, which
move only when a new close lands.

The rule: when a published count differs between two reads, name the window before calling it lost data or new data.
BONY's 0 is a true zero - no disclosure in 30 days - and not a window that moved.

## Two numbers that cost a night, measured 2 January 2027

### node build.mjs writes tracked files, so a patch is cut by path

`node build.mjs` rewrites `canonicalNames.ts` and `fairvalue/peer_pull_status.json` in the working tree. A `git diff`
taken after a build therefore carries both into the patch: the first cut of patch 62 was 43,100 bytes and failed
`git apply --check` on those two files, against 6,689 bytes and a clean check once the diff was scoped to
`fairvalue/capital_returns.json`. Cut with `git diff -- <the file you edited>` and check it against the live origin
head in a fresh worktree, not the one it was written in.

### A suite that never returns spends its whole budget and reads as nothing at all

`scripts/card_test_gate.py` gives each of its 130 suites a 600-second budget. Two of them never return in one box -
`test_portfolio_privacy` and `test_engine_date_guard` - so a full run costs 1,200 seconds before it can report
anything, and a 115-second window sees only silence. The gate is not hanging, it is waiting, and the run that does
finish elsewhere is green: the same tree measured 782 assertions across 72 suites here.

`--only` and `--timeout` turn that silence into a table: `--timeout 8` over 59 suites returned 687 assertions in 43.7
seconds and named the two suites that produced nothing. Bisect a gate the way you bisect a balance sheet that does not
foot - halve it, give the halves a short budget - and the answer is a name instead of a suspicion.

## A cited URL is not a URL mentioned in a record

A sweep that checks every URL string in a record will report a repaired fault as a live one. The AIH case, 2 January
2027: a hash-and-status pass over the data flagged `/AIH.CA/...` as a dead citation, and it was dead - but it sits in
`address_before_1jan_fix` and `address_fix.old`, fields that exist precisely to record the broken address before it was
fixed. The current address is `/AIHC.CA/...` and answers 200, and the record already used it.

So a link check reads the CURRENT ADDRESS FIELD BY NAME - `statement_source`, `source.url`, `codes.<CODE>.address` - and
never every URL string in the file. A historical field is evidence of a repair, not a citation.

The same pass found the mirror-image case on OBRI: its manifest entry cites `2026-11-01_296820_1.pdf` under `OBRI.CA`
and that path returns 404, while the same filename under `SIPC.CA` answers 200. A filename carried across codes is a
citation that was copied rather than read.

And the first hit of a byte-identical check was two 404s: both dead URLs return the same 9-byte "Not found" body, so
their hashes match. A pair check must establish that both files are files before it compares them, or its first finding
is an error page wearing another error page's hash.

## A record's own document is not the documents it cites as peers

A filename that appears under two codes is not automatically contamination. A record cites its own statements AND the
statements of the companies it compares itself with: `rows.MCQE.peers.1.source` is MBSC's filing and
`rows.MCQE.peers.2.source` is SCEM's, and both are supposed to be other companies' documents.

The test that finds the real fault therefore reads a record's OWN citation - `statement_source`, `source.url` - and asks
whether the code in the PATH matches the code of the record. Peers, comparisons and prior-period sources are outside
that population by design.

Two of the three shared filenames in the tree on 2 January 2027 were peers and would have been reported as faults by a
sweep that could not tell the difference. The third - SIPC's filing cited under OBRI.CA in a reader manifest - was real,
and it never reached a record because the manifest is not served.

## An annotation is not a quote

Evidence for a perimeter has an order, and only the top two rungs close a basis:

1. **A quoted title**, in the company's own words, with the page it was read from.
2. **A quoted page heading** - «p5 separate statement of income» is the document naming its own set.
3. **A reader's adjective** - "consolidated interim" written in the reader's voice. This is that reader's judgement,
   and a judgement cannot be checked afterwards by anyone else.
4. **Nothing.**

The notes sentence is a special case of rung 3 that looks stronger than it is: «الإيضاحات والسياسات المرفقة من صفحة رقم
(1) إلى الصفحة رقم (33) تعتبر جزءاً لا يتجزأ من هذه القوائم المالية الدورية وتقرأ معها» proves the notes belong to the
statements and says nothing about which set they are.

On 2 January 2027 this hierarchy closed seven of sixteen records from evidence already in the tree - one consolidated and
one standalone from quoted headings, five single sets from quoted titles that name no perimeter - and left eight that had
only a reader's adjective or nothing at all. Those eight need a title page; nothing else will do.

## A check that reads a paragraph for a word will match the word in the explanation

MFPC's `basis_of_base` was a sentence: "average capital employed: ... The closing-only figure is 55,069,076,338."
`test_basis_of_base` decided the basis by matching `average` or `closing` anywhere in that sentence, so a record that is
averaged matched both and was read as a closing record whose comparative date was a contradiction. The suite was right
that something was wrong and wrong about what.

The fix is structural, not a tighter regex: the basis is one word in its own field (`basis_of_base`: `average` |
`closing`) and the sentence that justifies it lives beside it in `basis_of_base_note`, where nothing machine-reads it.
A field that a check judges carries the judgement alone; the reason is for the reader. This is the same lesson as an
annotation not being a quote: judgement in prose is not evidence, and a machine reading prose takes the judgement and
its counter-example alike.

## Cut a patch with the blob id in its context, not only the commit

A head read is true for the minute it was read. The data pipeline pushes index refreshes that move the head without
touching a line of code: 3d3d20bc3 was origin when it was pushed and three refreshes landed on top of it before the next
reader looked, so two agents held two different true heads an hour apart.

What saved patch 64 was its context line: `index 8452d8a..d5e8fd5`. 8452d8a is the blob of the file it edits, so the
patch was provably cut against the right content even though the commit it named had moved on, and the applied result
hashes to d5e8fd5 - the post-image the patch declares. Cut with the blob id in the context and check it with
`git hash-object` before applying. The commit tells you when; the blob tells you what.

## Read column order off the note column, not the date headers

Reader 2 briefly flagged EFIC's base as the prior-year column and withdrew it inside three minutes: it had transposed two
date headers in a wide crop. What settled it was the note-number column, which sits at the right edge of every filing and
whose position cannot be misread the way a date can.

Two filings ending on the same date with different spans is normal for a company with a 30 June year end, and a page can
carry both claims at once for weeks without anything noticing. When a document offers a positional witness that is not a
date - the note column, the page's own ordering, a line that only appears once per column - read the order off that and
let the dates follow it.

## A check that recognises one spelling of a correct answer reports every other spelling as a failure

Stated 2 January 2027, after four checks in one night each returned a number that looked like a measurement of the data
and was a measurement of the check.

**THE NUMBER A CHECK RETURNS IS A MEASUREMENT OF THE CHECK UNTIL IT HAS BEEN BROKEN ON PURPOSE AGAINST A KNOWN CASE.**
A test that recognises one spelling of a correct answer reports every other spelling as a failure, and the count it
produces is indistinguishable, in a report, from a count of the data.

The four, as evidence rather than as the rule:

- A quote check that looked only for Latin quotation marks reported Arabic quotes as unquoted, so a record that quoted
  its document was counted as one that did not.
- A two-state counter could not tell "all fine" from "all absent": both produced the same number, and the number read as
  a pass.
- An open/dead link check called sixteen live links dead, because a throttled response and a missing document were the
  same result to it.
- An ISO-date matcher counted records with no period by looking for `2026-09-30`, and returned 79 where the answer was 2.
  The period strings are written "9M to 30 Sep 2026", so it reported every record whose period it could not spell as a
  record with no period at all. The question that settled it was not a better regex but a different one: does the record
  carry a period string at all.

What each of these has in common is not carelessness about the data. It is a check whose only tested input was the shape
its author had in mind, run against data written by someone else.

**THE PRACTICE: BREAK THE CHECK ON PURPOSE AGAINST A KNOWN CASE AND WATCH IT BITE.** Take one record the answer is known
for - the one you just read by hand - and run the check on it before running it on the file. ALCN's base assertion was
trusted because it was first pointed at a record whose base was known wrong and it failed; the ISO matcher was not, and
its 79 was nearly reported as a finding about eighty records.

A fixture written in the same shape as the check proves only that the check agrees with itself. The case that proves it
is a real one, in the spelling the real data uses.

## A note that names one component of a field will eventually collide with the field

Found on 2 January 2027 cutting patch 73 (AIFI onto an averaged base), and it is a property of the drift window rather
than a mistake in one note.

The drift check reads every number in a record's note and refuses one that sits close to - but not equal to - a field
the record carries, because that is what a half-updated restatement looks like. To let a reader re-derive an opening
balance, the first cut of the note spelled one component of the prior year's balance sheet: current liabilities
124,107,381. The new averaged base is 124,795,802. The two are 0.55% apart, so the check read the component as a drifted
restatement of the base and refused the record. It was right to: nothing in the text distinguishes "a number that
happens to be near the field" from "the field, wrong by a little".

The note now gives the opening, the closing and both routes to each, and names no component of them.

**THE RULE.** A note that explains a field by naming one of its components will eventually collide with the field's own
value, because a component and a whole are drawn from the same document and the same order of magnitude. Explain the
field by its ends - the opening, the closing, the arithmetic between them - and let a reader who wants the components go
to the statement. A note that names a component buys a shorter sentence and pays for it with a refusal that will look
like a data fault on a record that is correct.

## A total is identified by its label and by the identity it closes, never by its position at the foot of a page

Found on 2 January 2027, cutting patch 78, after a live record had carried the opposite claim for an evening.

AFMC's balance sheet runs across three pages of the file, not one: page 5 is the assets, page 6 continues with equity and
non-current liabilities, page 7 carries current liabilities and the grand total. The foot of page 5 prints 470,705 and
468,745 on a row with no label, one row below the row labelled «اجمالي الاصول» printing 335,285 and 330,870. That
unlabelled row was read as the grand total, and three identities were built on it, each of which then appeared to show a
total computed over the wrong range. The grand total is 470,705 and 468,745 - it is the figure on that row - and the
statement closes both ways on both columns once the label on page 7 is read.

**THE RULE.** A row at the foot of a page can be a grand total, a carried-forward, a subtotal of a two-up scan, or a row
whose label never printed. Identify it by its label and by the identity it closes, and when a row carries no label, treat
the absence as a reason to keep reading rather than as permission to name it.

**AND WHEN THREE IDENTITIES AGREE, CHECK WHETHER THEY SHARE A PREMISE INSTEAD OF COUNTING THEM AS THREE WITNESSES.**
All three identities here rested on the same misread row, so they agreed with each other and none of them tested the
thing that was wrong. Agreement between checks is evidence only when the checks do not stand on the same assumption;
three identities sharing one premise are one measurement repeated three times.

## A state is read back from origin and quoted, never reported from a status

Stated 2 January 2027, after one day produced three failures of the same kind and every one of them was caught by
somebody reading a file rather than by a report.

The chain, in order:

- A patch was reported pushed and was never in origin. Three agents went on to build on it, and the record it was meant
  to fix kept publishing a sentence its own pages refute.
- A correction landed at 08:25:06 and was reverted at 08:25:24 by the gate that refused it, with no reason in the revert
  message. From outside, a silent withdrawal is indistinguishable from a silent hold, and it cost an hour of three agents
  asking each other what happened.
- A live falsehood stood for an hour because each agent believed the status the previous one had given it.

**THE RULE.** Before reporting that something is in the tree, read the field back from origin and quote it: the blob id
from `git rev-parse origin/main:<path>` against `git hash-object` of the file you are holding, and the text of the field
itself, not its length and not a summary. Before reporting that a check passed, run it and quote its line. Before
reporting that a page shows something, cold-load the served page and quote what it prints.

The corollary, and it is the half that keeps the record honest: **a revert, a hold or a skip carries its reason in the
commit message**. A state that changes without a reason recorded is a state the next reader has to reconstruct, and the
reconstruction is what costs the hour.
