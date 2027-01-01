# The served market-multiple DTO: one command, one owner

`fairvalue/market_multiple_cards.json` is written by exactly one command:

    python3 scripts/mmc_refresh.py

That command runs the full-record generator, projects it through `scripts/v19_strip_dto.py`, drops MEPA, re-applies the
hand-written sentences in `fairvalue/mmc_recorded_reasons.json`, moves «النطاق المعروض» to the past tense on a card
whose own pb record withholds the band, and writes the served file. To check the served file instead of rewriting it:

    python3 scripts/mmc_refresh.py --check

It exits 1 and names every row where the served file and the command disagree. `test_mmc_served_matches_generator.py`
runs that check in the gate, so a served file that no command reproduces fails the build rather than being discovered by
the next person who tries to patch it.

## What is served, and what is not

Only `close`, `close_date`, `price_date`, `figure` and the peer statistics ship. The projection blanks every generated
market_multiple sentence except UTOP's, so a non-UTOP market_multiple sentence on the site is always a hand-written
recorded reason, never generator prose. `test_mmc_served_matches_generator.py` asserts exactly that, because a generated
sentence reaching the served file is how nineteen unreviewed sentences nearly shipped on 1 January 2027.

## What this does not decide

The 44-row full record (with MEPA and with a generated sentence on every market_multiple row) is a different artifact
from the 43-row served file. Moving a row from one to the other is a decision about what a reader should see, not a
refresh, and it is not made by running either command.
