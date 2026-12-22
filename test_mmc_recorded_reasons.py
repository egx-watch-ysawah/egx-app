#!/usr/bin/env python3
"""test_mmc_recorded_reasons.py: a hand-written market_multiple sentence must survive the nightly
regeneration. The close-build runs market_multiple_card.py (which writes its own computed prose for
every non-UTOP market_multiple row) and then v19_strip_dto.py (which blanks that prose), so a recorded
reason kept only in the served JSON is erased by the next build. It lives in
fairvalue/mmc_recorded_reasons.json and mmc_refresh re-applies it after the strip.
Asserts: every recorded sentence is present verbatim in the built output, the allowlist still blanks
the generated prose, UTOP keeps its generated sentence, hold_only sentences are untouched, the merge
is idempotent, and a recorded code with no row is named rather than dropped.

On HEAD this file fails before its first check: mmc_refresh.py unpacks sys.argv at import, there is no
recorded-reasons file to read, and the pipeline run it drives blanks every non-UTOP market_multiple
sentence. That is a real failure of the change it tests, not a passing baseline: on HEAD the count is
fourteen rows losing a hand-written reason (AFMC AIFI AMES AMII BIOC CPME DOMT INFI MENA MMAT MOED
SDTI SNFC VERT). Do not read a crash at import as 0 failures."""
import json, os, sys, tempfile, subprocess, shutil

root = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else '.')
bad = []; n = [0]
def chk(name, cond):
    n[0] += 1
    # One line per check, in the shape the card gate counts: a suite that prints only a summary is a suite the gate
    # cannot see, and an invisible suite is one that cannot fail a build (13 Dec 2026).
    print(('PASS ' if cond else 'FAIL ') + name)
    if not cond: bad.append(name)

sys.path.insert(0, os.path.join(root, 'scripts'))
import mmc_refresh

REC = os.path.join(root, 'fairvalue/mmc_recorded_reasons.json')
chk('recorded reasons file exists', os.path.exists(REC))
doc = json.load(open(REC, encoding='utf8')) if os.path.exists(REC) else {}
rec = (doc.get('rows') or {})
chk('recorded file declares its contract', doc.get('contract') == 'recorded_reason')
chk('recorded file carries a date', bool(doc.get('recorded_as_of')))
chk('recorded file is not empty', len(rec) >= 1)
for code in ('BIOC', 'INFI', 'AMES'):
    chk('%s has a recorded sentence' % code, isinstance((rec.get(code) or {}).get('sentence_ar'), str) and rec[code]['sentence_ar'].strip() != '')
chk('UTOP is not recorded (its sentence is generated)', 'UTOP' not in rec)

tmp = tempfile.mkdtemp()
full = os.path.join(tmp, 'full.json')
r = subprocess.run([sys.executable, os.path.join(root, 'scripts/market_multiple_card.py'), '--root', root, '--out', full],
                   capture_output=True, text=True)
chk('the generator runs', r.returncode == 0 and os.path.exists(full))
src = json.load(open(full, encoding='utf8'))['rows']
out, applied, missing = mmc_refresh.build(root, full, os.path.join(root, 'scripts/v19_strip_dto.py'))
rows = out['rows']
chk('MEPA is dropped from the served file', 'MEPA' not in rows)
chk('row count equals the generator minus MEPA', len(rows) == len([c for c in src if c != 'MEPA']))
chk('every recorded code applied', applied == len(rec))
chk('no recorded code is missing a row', missing == [])
for code in sorted(rec):
    want = rec[code]['sentence_ar']
    # The card may carry a rewritten claim: on a withheld band the displayed-range claim is corrected from «النطاق المعروض»
    # to «النطاق اللي كان معروض» (mmc_refresh.fix_displayed_claim, 22 December 2026). Comparing against the pre-rewrite
    # string made six cards red for a change that was approved, so the expectation now goes through the same rule the
    # generator uses - and it still fails if the sentence is dropped, reworded by anything else, or the rule stops firing.
    _g = {'rows': {code: {'sentence_ar': want, 'state': 'market_multiple'}}}
    mmc_refresh.fix_displayed_claim(_g, root)
    want = _g['rows'][code].get('sentence_ar', want)
    chk(('%s keeps its recorded sentence, with the displayed-band claim corrected on a withheld band '
         '(got %r, wanted %r)') % (code, rows.get(code, {}).get('sentence_ar'), want),
        rows.get(code, {}).get('sentence_ar') == want)
    chk('%s is still a market_multiple row' % code, rows.get(code, {}).get('state') == 'market_multiple')
blanked = [c for c, row in rows.items() if row.get('state') == 'market_multiple' and c != 'UTOP' and c not in rec and (row.get('sentence_ar') or '').strip()]
chk('the allowlist still blanks generated market_multiple prose', blanked == [])
chk('UTOP keeps its generated sentence', (rows.get('UTOP') or {}).get('sentence_ar', '').strip() != '' and rows['UTOP']['sentence_ar'] != (rec.get('UTOP') or {}).get('sentence_ar'))
hold_src = [c for c, row in src.items() if row.get('state') == 'hold_only' and (row.get('sentence_ar') or '').strip()]
hold_out = [c for c, row in rows.items() if row.get('state') == 'hold_only' and (row.get('sentence_ar') or '').strip()]
chk('hold_only sentences are untouched', hold_src == hold_out and len(hold_src) > 0)
out2, applied2, _ = mmc_refresh.build(root, full, os.path.join(root, 'scripts/v19_strip_dto.py'))
chk('re-applying is idempotent', json.dumps(out2['rows'], sort_keys=True, ensure_ascii=False) == json.dumps(rows, sort_keys=True, ensure_ascii=False))

# a root with no recorded file must not crash and must not invent a sentence
bare = tempfile.mkdtemp(); os.makedirs(os.path.join(bare, 'fairvalue'))
out3, applied3, missing3 = mmc_refresh.build(bare, full, os.path.join(root, 'scripts/v19_strip_dto.py'))
chk('no recorded file: nothing applied', applied3 == 0 and missing3 == [])
chk('no recorded file: the strip output stands', (out3['rows'].get('BIOC') or {}).get('sentence_ar') == '')
# a recorded code with no row is named, not dropped
orphan = tempfile.mkdtemp(); os.makedirs(os.path.join(orphan, 'fairvalue'))
shutil.copy(REC, os.path.join(orphan, 'fairvalue/mmc_recorded_reasons.json'))
d = json.load(open(os.path.join(orphan, 'fairvalue/mmc_recorded_reasons.json'), encoding='utf8'))
d['rows']['ZZZZ'] = {'sentence_ar': 'x'}
json.dump(d, open(os.path.join(orphan, 'fairvalue/mmc_recorded_reasons.json'), 'w', encoding='utf8'), ensure_ascii=False)
out4, applied4, missing4 = mmc_refresh.build(orphan, full, os.path.join(root, 'scripts/v19_strip_dto.py'))
chk('an orphan recorded code is named', any(m.startswith('ZZZZ') for m in missing4))
chk('an orphan does not stop the rest', applied4 == len(rec))

shutil.rmtree(tmp, ignore_errors=True); shutil.rmtree(bare, ignore_errors=True); shutil.rmtree(orphan, ignore_errors=True)
# The summary must not start with PASS or FAIL: the gate counts assertion lines, and a summary counted as one would
# double the total and hide the real count.
print('ALL PASS (%d checks)' % n[0] if not bad else 'FAILED %d of %d checks' % (len(bad), n[0]))
sys.exit(1 if bad else 0)
