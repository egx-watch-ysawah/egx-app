# The reverse check: how to see what it does, without a token

The publish guard's reverse check blocks. That was not always true, and the file said otherwise in a comment for eight
days after it started blocking, so "is the deployed build running a guard that reports or a guard that blocks?" is a
question worth being able to answer from a shell rather than from an Actions log - which returns 403 without a token and
does not render in the DOM.

## Reproduce it

    python3 scripts/publish_guard.py .

That is the whole of the daily-build step ("A build must not publish data older than the last completed session",
`if: always()`, with `PUBLISH_GUARD_DATA_STEPS` passed through). It takes a second.

## What the output looks like when the guard is present and blocking

    publish guard (reverse check, store_as_of_max=2026-12-23): context only, not a lag: market store_as_of_max=2026-12-23, store rows older than it=11, store rows with no date=0
    publish guard: event=unknown now=… expected_session=2026-12-23 store_as_of_max=2026-12-23 rows=225 data_steps=not reported
    publish guard: 11 code(s) rest on a close older than the session their header carries, withheld per code rather than stopping the publish: ELNA …, MPRC …, …
    publish guard: the published store is as new as the last completed session (2026-12-23)

## Why the shape is the evidence and the count is not

A guard that is absent prints nothing. A report-only guard prints no withholding verdict. This prints a header, a market
context line, the withholding line and a verdict. A count of zero, by contrast, means the same thing whether the guard
ran or not - which is why it cannot be used as evidence that it did.

## Limits, stated

This is a local run of the same command on the same tree, not the log of a particular workflow run. For run 51549544716
the guard code is byte-identical since `fa7027bf`, so the wording is the same - but "same command, same tree, same
output" is an argument, not the run's own log. Anyone who needs the literal log line needs a token.

The withholding line names the codes that rest on a close older than their header - the reverse check's own population -
on every run, whether or not anything is ahead. `--reverse-verbose` is off by default because that output lands in a
public log; the withholding line exists for a different purpose and is not gated by it.
