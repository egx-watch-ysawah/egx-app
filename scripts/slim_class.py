#!/usr/bin/env python3
"""slim_class.py REGEN COMMITTED: classify how a regenerated slim differs from the committed one.

WHY THIS IS A FILE (main, 1 January 2027). This logic lived in a heredoc inside the close-build step, so nothing could
run it except the whole workflow: a classifier that cannot be executed alone cannot be proved, and this one decides
whether a session's derived file is carried or held out of the data commit. It now takes the two files as arguments and
prints one word - numeric or wording - so a test can hand it a deliberately stale pair and watch it name the difference.

Prints nothing when the files are identical: the caller compares first, and "none" is the caller's word, not this
script's guess.
"""

import json, sys
# A FIELD WHOSE VALUE IS A SENTENCE IS NOT A NUMBER (main, 30 December 2026). feed_status_ar is the apology
# feed_status_gen writes when a series has a gap and removes when it heals - a sentence, in the same family as
# confidence_ar. It was not in this list, so a change to that sentence classified the whole slim as NUMERIC and
# held it out of the data commit: a wording change cost the session its derived file, and the reader kept
# yesterday's. The list stays a text-only allowlist and not a numeric-key list, for the reason written above.
TEXT_ONLY = ('confidence_ar', 'confidence_level', 'feed_status_ar')
regen = json.load(open(sys.argv[1]))['rows']
committed = json.load(open(sys.argv[2]))['rows']
def flat(row):
    out = {}
    for k, v in row.items():
        if isinstance(v, dict):
            for kk, vv in v.items():
                out[k + '.' + kk] = vv
        else:
            out[k] = v
    return out
diff = [c for c in set(list(regen) + list(committed))
        if json.dumps(regen.get(c), sort_keys=True) != json.dumps(committed.get(c), sort_keys=True)]
kinds = set()
for c in diff:
    if (c in regen) != (c in committed):
        kinds.add('numeric')
        continue
    a, b = flat(committed.get(c) or {}), flat(regen.get(c) or {})
    for k in set(list(a) + list(b)):
        if json.dumps(a.get(k), sort_keys=True) != json.dumps(b.get(k), sort_keys=True):
            text = k in TEXT_ONLY and isinstance(a.get(k, b.get(k)), str) and isinstance(b.get(k, a.get(k)), str)
            kinds.add('wording' if text else 'numeric')
# NONE IS THIS SCRIPT'S WORD TOO (main, 1 January 2027): run alone on an identical pair it used to print 'wording',
# because an empty set fell through to the else. The caller compares first, so the workflow never saw it - and that is
# exactly the kind of agreement-by-accident this file exists to remove.
print('none' if not kinds else ('numeric' if 'numeric' in kinds else 'wording'))
sys.stderr.write('rows that differ (%d of %d): %s\n' % (len(diff), len(committed), ' '.join(diff[:30])))
