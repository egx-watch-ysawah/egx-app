#!/usr/bin/env python3
"""mmc_refresh.py: rebuild fairvalue/market_multiple_cards.json on the store close. Runs market_multiple_card.py (full facts), keeps the served allowlist projection
(same one as before: only close, close_date, price_date, figure and peer statistics ship; UTOP is the only generated market_multiple sentence that ships), drops MEPA (not served in main),
re-applies the hand-written sentences from fairvalue/mmc_recorded_reasons.json that the projection blanks, writes indent=1 + newline.
Usage: python3 scripts/mmc_refresh.py <root> <full_json> <strip_script>"""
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


def build(root, full, stripp):
  sp = importlib.util.spec_from_file_location('s', stripp)
  s = importlib.util.module_from_spec(sp); sp.loader.exec_module(s)
  g = s.strip(full); g['rows'].pop('MEPA', None)
  applied, missing = apply_recorded(g, root)
  fix_displayed_claim(g, root)
  mm = [c for c, r in g['rows'].items() if r.get('state') == 'market_multiple' and (r.get('sentence_ar') or '').strip()]
  print('served: %d rows, %d market_multiple carrying a sentence (%s)' % (len(g['rows']), len(mm), ' '.join(sorted(mm))))
  return g, applied, missing


def main():
  root, full, stripp = sys.argv[1:4]
  g, applied, missing = build(root, full, stripp)
  open(f'{root}/fairvalue/market_multiple_cards.json', 'w', encoding='utf8').write(json.dumps(g, ensure_ascii=False, indent=1) + '\n')
  print(len(g['rows']), 'rows')


if __name__ == '__main__':
  main()
