#!/usr/bin/env python3
"""slim_class.py REGEN COMMITTED [STORE_SESSION]: classify how a regenerated slim differs from the committed one.

WHY THIS IS A FILE (main, 1 January 2027). This logic lived in a heredoc inside the close-build step, so nothing could
run it except the whole workflow: a classifier that cannot be executed alone cannot be proved, and this one decides
whether a session's derived file is carried or held out of the data commit. It now takes the two files as arguments and
prints one word - numeric or wording - so a test can hand it a deliberately stale pair and watch it name the difference.

Four words, and each one decides what the site keeps:
  none             the committed file is exactly what slim_regen makes of the committed inputs
  wording          only sentences differ; the slim is carried into the data commit and the run still goes red
  numeric          a number differs; the slim is held out of the data commit and the run goes red
  session-advance  the numbers differ because the session moved: the committed file is stamped for an earlier session
                   and the regeneration is stamped for the session the store holds. The slim is carried and the run
                   stays green, because what publishes is the regeneration from the store being published, and the only
                   thing tolerated is that the committed file is one session behind it.

SESSION-ADVANCE IS NOT A SELF-CLAIM. It is granted only when the two files disagree about WHICH session they are for and
the regeneration's stamp matches the store's own market_session - a fact read from the store, not from the slim. A file
that claims the same session as the regeneration and still disagrees with it has no excuse: that is numeric, and it is
the case this word must never swallow. The tolerance runs one way: an earlier committed stamp is carried, a later one is
numeric, because a slim stamped ahead of the store is describing a session nobody has.

Prints "none" for an identical pair. The caller compares first, and used to be the only thing that made "none" true.
"""

import json, sys
# A FIELD WHOSE VALUE IS A SENTENCE IS NOT A NUMBER (main, 30 December 2026). feed_status_ar is the apology
# feed_status_gen writes when a series has a gap and removes when it heals - a sentence, in the same family as
# confidence_ar. It was not in this list, so a change to that sentence classified the whole slim as NUMERIC and
# held it out of the data commit: a wording change cost the session its derived file, and the reader kept
# yesterday's. The list stays a text-only allowlist and not a numeric-key list, for the reason written above.
TEXT_ONLY = ('confidence_ar', 'confidence_level', 'feed_status_ar')
_regen_doc = json.load(open(sys.argv[1]))
_committed_doc = json.load(open(sys.argv[2]))
STORE_SESSION = (sys.argv[3].strip() if len(sys.argv) > 3 else '')
regen = _regen_doc['rows']
committed = _committed_doc['rows']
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
# A DIFFERENCE IN THE FILE IS NOT ONLY A DIFFERENCE IN ITS ROWS. The stamp at the top of the file is what says which
# session the rows are for, so two files whose rows agree and whose stamps do not are still two different files, and
# calling that "none" would report on the comparison instead of on the object - the exact fault this file exists to
# catch. The canonical dump is the comparison; the rows are the explanation.
_identical = json.dumps(_regen_doc, sort_keys=True) == json.dumps(_committed_doc, sort_keys=True)
_advanced = bool(STORE_SESSION) and _regen_doc.get('session') == STORE_SESSION \
    and _committed_doc.get('session') and _committed_doc.get('session') < _regen_doc.get('session')
# THE SESSION MOVED, SO THE NUMBERS MOVED WITH IT. The stamps are ISO dates, so the string comparison is the
# chronological one; a committed stamp that is not earlier than the regeneration falls through to the row diff.
if _identical:
    verdict = 'none'
elif _advanced:
    verdict = 'session-advance'
elif not kinds:
    verdict = 'numeric'
else:
    verdict = 'numeric' if 'numeric' in kinds else 'wording'
print(verdict)
sys.stderr.write('rows that differ (%d of %d): %s\n' % (len(diff), len(committed), ' '.join(diff[:30])))
if verdict == 'session-advance':
    sys.stderr.write('committed session %s -> regenerated session %s (store market_session %s)\n'
                     % (_committed_doc.get('session'), _regen_doc.get('session'), STORE_SESSION))
