#!/usr/bin/env python3
"""The served market-multiple DTO must be reproducible from one documented command (1 January 2027).

Why: on 1 January three different generators could each produce a plausible fairvalue/market_multiple_cards.json and
nothing in the tree said which one the site was served from. A patch was cut from the wrong one, and the disagreement
only surfaced when a second person tried to apply it. This suite closes that hole: it runs the command the repo
documents - python3 scripts/mmc_refresh.py --check - and fails when the served file and that command disagree.

It also asserts the shape that makes the command the owner, so a green here cannot mean "the file was not compared":
  * the served file has 43 rows and no MEPA (the projection drops it);
  * every non-UTOP market_multiple sentence in the served file is a hand-written recorded reason from
    fairvalue/mmc_recorded_reasons.json - the projection blanks generated prose on those rows, so a generated sentence
    appearing there is the exact failure that would have shipped nineteen unreviewed sentences on 1 January.
"""
import json, os, subprocess, sys

ROOT = os.path.dirname(os.path.abspath(__file__))
SERVED = os.path.join(ROOT, 'fairvalue/market_multiple_cards.json')
RECORDED = os.path.join(ROOT, 'fairvalue/mmc_recorded_reasons.json')
DISPLAYED_CLAIM = 'النطاق المعروض'
DISPLAYED_PAST = 'النطاق اللي كان معروض'

fails = 0


def t(name, ok, detail=''):
    global fails
    print(('PASS ' if ok else 'FAIL ') + name + ((' :: ' + detail) if detail and not ok else ''))
    if not ok:
        fails += 1


def main():
    r = subprocess.run([sys.executable, 'scripts/mmc_refresh.py', '--check'], cwd=ROOT,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    out = r.stdout
    t('the one documented command (python3 scripts/mmc_refresh.py --check) exits 0', r.returncode == 0,
      (out.strip().splitlines() or ['(no output)'])[-1])
    t('the command reports a byte-for-byte match with the served file',
      'matches this command byte for byte' in out, (out.strip().splitlines() or ['(no output)'])[-1])
    t('the command names the row count it wrote', ' rows' in out, out[-200:])

    doc = json.load(open(SERVED, encoding='utf-8'))
    rows = doc['rows']
    t('served file has 43 rows and no MEPA', len(rows) == 43 and 'MEPA' not in rows,
      '%d rows, MEPA %s' % (len(rows), 'present' if 'MEPA' in rows else 'absent'))

    rec = json.load(open(RECORDED, encoding='utf-8'))['rows']
    allowed = set()
    for v in rec.values():
        s = v['sentence_ar'] if isinstance(v, dict) else v
        if isinstance(s, str):
            allowed.add(s.strip())
            allowed.add(s.replace(DISPLAYED_CLAIM, DISPLAYED_PAST, 1).strip())
    stray = [c for c, row in rows.items()
             if c != 'UTOP' and row.get('state') == 'market_multiple' and (row.get('sentence_ar') or '').strip()
             and (row.get('sentence_ar') or '').strip() not in allowed]
    t('every non-UTOP market_multiple sentence is a recorded reason (%d codes)' % len(rows), not stray,
      'not recorded: ' + ' '.join(stray))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
