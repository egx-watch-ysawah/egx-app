#!/usr/bin/env python3
"""mmc_refresh.py: the ONE command that writes fairvalue/market_multiple_cards.json.

    python3 scripts/mmc_refresh.py                 # rebuild the served file in place
    python3 scripts/mmc_refresh.py --check         # build it and compare with what is served; exit 1 on any difference

What it does, in order, and each step is the reason the file looks the way it does:
  1. runs scripts/market_multiple_card.py --root . --out <tmp>   (the full record, 44 rows)
  2. projects it through scripts/v19_strip_dto.py               (the served allowlist: close, close_date, price_date,
     figure, peer statistics; every other market_multiple sentence is blanked, UTOP is the one that ships)
  3. drops MEPA                                                 (not served)
  4. re-applies the hand-written sentences in fairvalue/mmc_recorded_reasons.json that step 2 blanks
  5. moves «النطاق المعروض» to the past tense on a card whose own pb record withholds the band
  6. writes indent=1 + newline

Before 1 January 2027 this file took three paths on argv and never ran them: `build()` received the full JSON's path
and passed it to the strip, which expects a dict, so the documented usage raised "string indices must be integers" on
its first call. It was invoked from close-build.yml and analysis-only.yml, where the generator had already written the
temp file, so the bug never showed there - and outside the workflow nobody could tell which of three candidate outputs
was the served one. One command, one owner: the served file is now reproducible by running this file, and
test_mmc_served_matches_generator.py fails the gate when the served file and this command disagree.
"""
import json, sys, os, importlib.util

RECORDED = 'fairvalue/mmc_recorded_reasons.json'
PB_DIR = 'studies_rest/studies_rest/pb'
DISPLAYED_CLAIM = 'النطاق المعروض'
DISPLAYED_PAST = 'النطاق اللي كان معروض'


def band_withheld(root, code):
  """True when the card's own pb record says the band is not shown."""
  path = os.path.join(root, PB_DIR, code + '.json')
  if not os.path.exists(path):
    return False
  try:
    d = json.load(open(path, encoding='utf8'))
  except Exception:
    return False
  return d.get('status') == 'no_range' or str(d.get('range_state') or '').startswith('withheld_')


def fix_displayed_claim(g, root):
  """A recorded sentence that opens by saying a band is displayed, on a card whose pb record
  withholds that band, contradicts the line the card prints under it: ClosedValuation prints
  sentence_ar and then pb.no_range_reason_ar, so the reader reads «النطاق المعروض …» followed by
  «مفيش نطاق … متحفظ عليه» in one paragraph (SNFC, MENA, VERT, AIFI, 22 December 2026).

  The reason after the claim is kept word for word - it is why the multiple is unusable, and that
  is worth keeping. Only the claim is moved to the past tense, and only on a card whose own record
  says the band is withheld. A card that carries its band keeps the sentence exactly as written."""
  fixed, kept = [], []
  for code in sorted(g['rows']):
    row = g['rows'][code]
    sent = row.get('sentence_ar') or ''
    if DISPLAYED_CLAIM not in sent:
      continue
    if band_withheld(root, code):
      row['sentence_ar'] = sent.replace(DISPLAYED_CLAIM, DISPLAYED_PAST, 1)
      fixed.append(code)
    else:
      kept.append(code)
  print('displayed-band claim: %d rewritten on a withheld card (%s); %d left as written on a card that carries its band (%s)'
        % (len(fixed), ' '.join(fixed) or '-', len(kept), ' '.join(kept) or '-'))
  return fixed, kept



def apply_recorded(g, root):
  """A recorded reason is written by hand and must survive regeneration.

  v19_strip_dto blanks every non-UTOP market_multiple sentence, because the generator writes its own
  computed prose for those rows. That blanking is right for the generated prose and wrong for a
  sentence a person wrote, and the served file cannot tell the two apart, so the hand-written text
  lives in RECORDED and is re-applied here after the projection. Loud on a mismatch: a recorded code
  with no row, or a row with no sentence, is named in the log rather than dropped in silence."""
  path = os.path.join(root, RECORDED)
  if not os.path.exists(path):
    print('recorded reasons: MISSING FILE ' + RECORDED)
    return 0, []
  doc = json.load(open(path, encoding='utf8'))
  rows = doc.get('rows') or {}
  applied, missing = 0, []
  for code in sorted(rows):
    rec = rows[code]
    sent = rec.get('sentence_ar') if isinstance(rec, dict) else rec
    if not isinstance(sent, str) or not sent.strip():
      missing.append(code + '(empty)'); continue
    row = g['rows'].get(code)
    if row is None:
      missing.append(code + '(no row)'); continue
    row['sentence_ar'] = sent
    applied += 1
  print('recorded reasons: %d applied of %d%s' % (applied, len(rows), (' MISSING: ' + ' '.join(missing)) if missing else ''))
  return applied, missing


def apply_withheld(g, root):
  """A blank sentence with a stated reason is a decision; a blank without one is the thing that looks like nobody got
  to it. These rows have a reason that belongs to the record - the study withholds the calculation - so the served row
  carries the record's own reason and path. Nothing is written on a row that already has a sentence."""
  path = os.path.join(root, RECORDED)
  if not os.path.exists(path):
    return 0
  doc = json.load(open(path, encoding='utf8'))
  w = doc.get('withheld') or {}
  n = 0
  for code in sorted(w):
    row = g['rows'].get(code)
    if row is None:
      print('withheld reason: %s has no row' % code); continue
    if (row.get('sentence_ar') or '').strip():
      print('withheld reason: %s carries a sentence, so nothing is recorded as withheld' % code); continue
    row['sentence_withheld'] = {'reason': w[code].get('reason'), 'record': w[code].get('record')}
    n += 1
  print('withheld reasons: %d recorded (%s)' % (n, ' '.join(sorted(w))))
  return n


def build(root, full, stripp):
  """`full` is the generator's output: a dict, or the path to the JSON it wrote. Both are accepted because the
  workflow passes a path and the check passes the dict, and the old signature quietly assumed one of them."""
  if not isinstance(full, str):
    import tempfile
    fd, tmp = tempfile.mkstemp(suffix='.json')
    os.close(fd)
    json.dump(full, open(tmp, 'w', encoding='utf8'), ensure_ascii=False)
    full = tmp
  sp = importlib.util.spec_from_file_location('s', stripp)
  s = importlib.util.module_from_spec(sp); sp.loader.exec_module(s)
  g = s.strip(full); g['rows'].pop('MEPA', None)
  applied, missing = apply_recorded(g, root)
  apply_withheld(g, root)
  fix_displayed_claim(g, root)
  mm = [c for c, r in g['rows'].items() if r.get('state') == 'market_multiple' and (r.get('sentence_ar') or '').strip()]
  print('served: %d rows, %d market_multiple carrying a sentence (%s)' % (len(g['rows']), len(mm), ' '.join(sorted(mm))))
  return g, applied, missing


def generate(root, out):
  """Run the full-record generator. Its own exit code is the only proof the record was rebuilt, so a failure here
  stops the refresh instead of leaving the previous temp file to be served as if it were new."""
  import subprocess
  gen = os.path.join(root, 'scripts', 'market_multiple_card.py')
  r = subprocess.run([sys.executable, gen, '--root', root, '--out', out], cwd=root,
                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
  if r.returncode != 0:
    raise SystemExit('generator failed (%d):\n%s' % (r.returncode, r.stdout[-2000:]))
  print('generator: ' + (r.stdout.strip().splitlines() or ['(no output)'])[-1])
  return out


def run(root='.', full=None, stripp='scripts/v19_strip_dto.py', out=None):
  """The pipeline as one call. Returns (doc, applied, missing)."""
  if full is None:
    full = os.path.join(root, 'scripts', '.mmc_full.tmp.json')
    generate(root, full)
  g, applied, missing = build(root, full, os.path.join(root, stripp) if not os.path.isabs(stripp) else stripp)
  return g, applied, missing


def main():
  args = sys.argv[1:]
  root = '.'
  check = '--check' in args
  if '--root' in args:
    root = args[args.index('--root') + 1]
  out = os.path.join(root, 'fairvalue/market_multiple_cards.json')
  g, applied, missing = run(root=root, out=out)
  text = json.dumps(g, ensure_ascii=False, indent=1) + '\n'
  if check:
    try:
      served = open(out, encoding='utf8').read()
    except FileNotFoundError:
      print('FAIL no served file at ' + out)
      return 1
    if served == text:
      print('PASS served file matches this command byte for byte (%d rows)' % len(g['rows']))
      return 0
    import json as _j
    a = _j.loads(served)['rows']; b = g['rows']
    diff = [c for c in sorted(set(a) | set(b)) if a.get(c) != b.get(c)]
    print('FAIL served file and this command disagree on %d of %d rows: %s' % (len(diff), len(b), ' '.join(diff)))
    return 1
  open(out, 'w', encoding='utf8').write(text)
  print('wrote %s: %d rows' % (out, len(g['rows'])))
  return 0


if __name__ == '__main__':
  sys.exit(main())
