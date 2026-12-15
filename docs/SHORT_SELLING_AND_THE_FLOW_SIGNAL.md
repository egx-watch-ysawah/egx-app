# Short selling and the flow signal

Prepared 15 December 2026. Not wired to anything, nothing live. The file this note belongs to is
`fairvalue/short_sellable.json`.

## What the signal reads today

`scripts/flow_signal.py` (and `scripts/flow_shared.py`, same rules off the shared official bars) computes three
conditions on the last completed session for each covered stock, from daily OHLCV only:

- **A**: traded value (close × volume) above 2× the median value of the previous 60 sessions.
- **B**: close in the top third of the day's range.
- **C**: up-day share of the last 10 sessions' volume above 60%, and close above the 20-session average.

A fire is kept only if no kept fire landed in the previous 5 sessions. `rawFired` is A & B & C on the last session;
`fired` is the deduped state.

As of the session of 14 December 2026 the file covers 95 stocks and one is firing: AIFI, at 2.55× the 60-session
median value with an up-day volume share of 69% and a close above its 20-session average. None of the six holdings is
firing (HRHO last fired 7 December, ORHD 29 November, PHAR 9 November, BONY 3 June, MASR and UNIP 6 September).

The reader sees this in the panel «إشارة تجميع (سعر وحجم)» in `ui2026/FlowSignal.tsx`, whose verdict line reads
«فيه إشارة تجميع على السهم في آخر جلسة» and whose footer says «ده وصف للي حصل، مش توقع».

## What it would need to know to call a sale "borrowed"

To tell a borrowed sale from an ordinary one you have to know who sold and whether they owned the shares. In
practice that is one of two things:

- a short-sale marking at trade level, so a sale can be tagged as short at the moment it prints; or
- per-stock securities-lending balances: quantity borrowed, quantity returned, and the fee. Short interest is the
  net of the first two, and its rise and fall is what separates opening a short from covering one.

Neither is in our data. Our bars are open, high, low, close and volume (plus stored TradingView closes for the recent
sessions). There is no order type, no participant, no borrow record and no marking that survives into the daily bar.

## What it can know

Nothing about borrowing. A borrowed sale and an ordinary sale print identically in the tape, and both are inside the
same volume figure. The ambiguity does not resolve in one direction either: A together with B is the footprint of
buyers absorbing a large seller just as much as it is the footprint of accumulation, and C is a ten-session mix of
volume across up days, which attributes nothing to anybody. A borrowed sale that is covered later also shows up as a
purchase, so the same mechanism can raise A and C twice over without any long-only buying behind it.

So the honest answer is: **we cannot tell.** The signal measures trading pressure on a stock. It does not measure who
bought, and it cannot say whether the seller owned the shares.

## What follows

A caveat, attached to the list rather than written into any one stock's prose. From Thursday 17 December 2026 the 80
securities in `fairvalue/short_sellable.json` may be lent and sold short, so for those codes a fire is a statement
about buying pressure and must not be read as long-only accumulation. Because the trigger is the list, the caveat
travels with it: a code on the list carries the caveat, a code off it does not, and no page needs editing when the
list changes.

Two limits belong with the caveat:

- The list is a name match. It prints issuer names, not tickers, so a wrong code would put the caveat on the wrong
  stock. `fairvalue/short_sellable.json` records the name each code matched on and leaves a null code where the match
  is not certain; a null row carries no caveat rather than a guessed one. In this version all 80 rows are matched, six
  of them by hand with the reason recorded in the row.
- The document read is the FRA's announcement of the EGX Board's decision, dated 13 December 2026, not the Board
  decision itself. The caveat describes the regime that announcement sets out from 17 December 2026.

What would remove the caveat is a short-interest or borrow feed. With one, a fire could be split into sales that
carried a borrow and sales that did not, and the signal would be able to say something about the seller. Until then
the caveat is the correct form of the answer, not a temporary hedge.
