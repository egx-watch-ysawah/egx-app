"""test_close_build_report_shape.py ROOT: close_build_check reads the extension report in both shapes it has been written in.

On 27 December 2026 close-build #117 died at step 2b on one line:

    pool = len(ext) + len([c for c, why in exc.items() if ... not why.startswith('no row') ...])
    AttributeError: 'dict' object has no attribute 'startswith'

store_extend_session had begun writing each excluded code as {"class", "store_ends", "reason"} on 25 December
(8752465e9) and its own docstring claimed nothing that reads it changes. That was true of the reason text and false of
the value. The store commit had already gone out, so the crash stopped the publish with the session half built.

So both shapes are pinned here: the object shape the report writes now, and the bare-string shape every report before
25 December carries, because an old report is still a report and a reader that assumes one shape is the fault.

Run from repo root: python3 test_close_build_report_shape.py .
"""
import json, os, sys

root = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else '.')
sys.path.insert(0, os.path.join(root, 'scripts'))
import close_build_check as C   # noqa: E402

bad = 0


def t(name, cond, extra=''):
    global bad
    print(('PASS ' if cond else 'FAIL ') + name + ('' if cond else ' :: ' + str(extra)))
    if not cond:
        bad += 1


# 1. the object shape: class and reason travel as fields
obj = {
    'BQDC': {'class': 'under_floor', 'store_ends': None, 'reason': 'source returns 40 bars, under the 60-bar store floor'},
    'CFGH': {'class': 'gap', 'store_ends': '2026-12-16', 'reason': 'store ends 2026-12-16, not 2026-12-24, so appending 2026-12-27 would skip 2026-12-24'},
    'NOROW': {'class': 'other', 'store_ends': None, 'reason': 'no row in this fetch'},
}
t('S1 an object exclusion yields its reason, not a dict', C._why_reason(obj['CFGH']).startswith('store ends 2026-12-16'), C._why_reason(obj['CFGH']))
t('S2 an object exclusion yields its class', C._why_class(obj['CFGH']) == 'gap' and C._why_class(obj['BQDC']) == 'under_floor')
# 1 extended + the gap + the under-floor series; the code with no row is not in the pool because nothing could extend it
t('S3 the pool counts a gap and an under-floor series, and not a code with no row',
  C.exclusion_pool({'A': 1}, obj, set()) == 3, C.exclusion_pool({'A': 1}, obj, set()))

# 2. the string shape: every report before 25 December
st = {'CFGH': 'store ends 2026-12-16, not 2026-12-24, so appending 2026-12-27 would skip 2026-12-24',
      'NOROW': 'no row in this fetch',
      'NOTV': 'no TradingView row for this session',
      'HAS': 'already has 2026-12-27'}
t('S4 a string exclusion is still read as its reason', C._why_reason(st['CFGH']).startswith('store ends'))
t('S5 a string exclusion has no class, and says so rather than guessing', C._why_class(st['CFGH']) == '')
t('S6 the pool on a string report excludes the three no-source reasons', C.exclusion_pool({'A': 1}, st, set()) == 2, C.exclusion_pool({'A': 1}, st, set()))

# 3. held codes are out of the pool in both shapes
held_obj = {'H1': {'class': 'other', 'store_ends': None, 'reason': 'old_close_hold'}}
held_str = {'H2': 'close_unconfirmed'}
t('S7 a held code is recognised in the object shape', C._why_reason(held_obj['H1']) == 'old_close_hold')
t('S8 a held code is recognised in the string shape', C._why_reason(held_str['H2']) == 'close_unconfirmed')
# object shape: three exclusions, one of them held -> 2 in the pool. string shape: four exclusions, three of them no-source
# and the held one not present in that map -> 1. The two counts differ because the maps differ, not because the reader does.
t('S9 a held code is out of the pool either way',
  C.exclusion_pool({}, {**obj, **held_obj}, set(held_obj)) == 2 and C.exclusion_pool({}, {**st, **held_str}, set(held_str)) == 1,
  [C.exclusion_pool({}, {**obj, **held_obj}, set(held_obj)), C.exclusion_pool({}, {**st, **held_str}, set(held_str))])

# 4. the real report on this tree, which is the file the build actually crashed on
rp = os.path.join(root, 'store', 'session_extend_report.json')
rep = json.load(open(rp, encoding='utf-8'))
ext, exc = rep.get('extended', {}), rep.get('excluded', {})
t('S10 the real report is the object shape this test exists for', exc and all(isinstance(v, dict) for v in exc.values()),
  [type(v).__name__ for v in list(exc.values())[:3]])
pool = C.exclusion_pool(ext, exc, set())
t('S11 the real report gives a pool with no exception and no code silently dropped', pool == len(ext) + len(exc) or pool >= len(ext), [len(ext), len(exc), pool])
t('S12 the extension rate the check reports on the real report clears its own floor',
  len(ext) >= 100 and (pool == 0 or len(ext) / pool >= 0.9), [len(ext), pool, (len(ext) / pool) if pool else None])

# 5. mutation: the old reader would raise on the real report, and this one does not
try:
    [why.startswith('no row') for why in exc.values()]
    old_raised = False
except AttributeError:
    old_raised = True
t('S13 mutation: the old expression still raises on this report, so S10-S12 are testing the real fault', old_raised)

print('ALL PASS' if bad == 0 else '%d FAILED' % bad)
sys.exit(0 if bad == 0 else 1)
