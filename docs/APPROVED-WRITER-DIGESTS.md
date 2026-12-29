# Approved writer digests, and why the hash you compute will not match them

main approved two writers by digest on 28 December 2026, relayed on 29 December at 11:20:

| file | approved digest |
| --- | --- |
| scripts/market_assumption_note.py | 58d74ec8feec4cd3433364eff3651016 |
| scripts/series_step_detect.py | c938480aa435be1aa1e3231d4198f809 |

Both files are at origin/main and both run in the close build: step 5e runs the note writer, step 5f runs the step
detector. **Their digests now are not the approved ones**, and that is expected rather than a fault:

| file | digest at 34e3db0 | moved by |
| --- | --- | --- |
| scripts/market_assumption_note.py | 1681f39621483b9f848332b593efe87e | the formatting commit and the refusal-sentence commit below |
| scripts/series_step_detect.py | 70a028eae0661899bf88cc0eb7ca8939 | the formatting commit below |

What moved them, and why it is not a changed rule:

1. **Writers keep the page's own formatting** (29 December 2026). market_assumption_note.py wrote its pages with
   indent=1 while the pages are written with indent=2, so 36 real changes arrived as 114 files and 32,439 insertions
   against 32,211 deletions, and a page that only gained a stamp could not be told from a page that changed.
   series_step_detect.py dropped the trailing newline. Both now write the shape the pages already have. The rules the
   two scripts apply are untouched; the write call is not a rule.
2. **A refused note says so on the page** (29 December 2026). The note writer refuses five records - AIFI, CCAP and
   GPIM because a percentage against a base case of 0.0009 / -0.2840 / 0.0069 means nothing, EPCO and IEEC because the
   note points at a best case the page does not compute - and it now sets `market_assumption.note_stale_ar` so the page
   says the note is old instead of carrying it silently. This is the writer's own output, not its rule for reading a
   page's cases.

## What the landed writer actually changed, since the commit log does not say it

The six patches landed inside 38d6b5e («AIH: the page says the source carries no bar, because that is what happened»),
whose message is about AIH. The counts a reader needs are therefore here:

- 119 pages carry `market_assumption.note_ar`;
- **36 sentences rewritten**, and of those **32 moved the best-case number** the note printed;
- **78 gained the date only** (`note_generated_at`, `note_built_from`) and were otherwise untouched;
- **5 refused** with their reason and left byte-identical: AIFI, CCAP, EPCO, GPIM, IEEC.

The writer is idempotent: a second run reports 0 rewritten and marks 0 pages, which is how the stamp is kept off the
114 pages that do not need it.

## How to check a digest yourself

    md5sum scripts/market_assumption_note.py scripts/series_step_detect.py

If it does not match the approved number and the reason is not in this file, the file changed without the reason being
written down - which is the fault this file exists to prevent, not the fault of the digest.
