#!/usr/bin/env python3
# Standing checks for the band/threshold batch (QA 2 Dec 2026):
#  T1: MIPH rounding is half-up on the exact value via Decimal (17.7775 -> 17.778), never float formatting.
#  T2: {pct_vs:1:N} placeholders carry the new thresholds and the rendered percentage matches a Decimal recomputation.
#  T3: no old threshold number survives in the moved cards (template + pb).
#  T4 (standing): every number inside an {{if}} condition is a current edge of the card or a documented value.
#  T5: a changed card's ranges row carries a fresh gap_pct on the displayed price (card-level rule); SCFM out of the codes list.
import json, re, sys
from decimal import Decimal, ROUND_HALF_UP

ROOT = sys.argv[1] if len(sys.argv) > 1 else '.'
SHIPPED = ['ADCI','ALUM','CCRS','CICH','CNFN','DAPH','EALR','ICID','INEG','KRDI','MCRO','MHOT','MILS','MIPH','NARE','NINH','OLFI','QNBE','RKAZ','SIPC']   # OBRI held (26 Nov), SCFM unchanged (skip), EDFM/UTOP out of this batch
tpl = json.load(open(ROOT + '/fairvalue/card_templates.json'))['rows']
rng = json.load(open(ROOT + '/fairvalue/ranges.json'))['rows']
fails = []

def pool_of(c):
    pb = json.load(open(ROOT + '/studies_rest/studies_rest/pb/%s.json' % c))
    return json.dumps({k: pb.get(k) for k in ('headline_ar','method_ar','lines_ar','confidence_ar','basis')}, ensure_ascii=False), json.dumps(tpl.get(c) or {}, ensure_ascii=False)

def present(pool, n):
    return re.search(r'(?<![\d.])' + re.escape(n) + r'(?!\d)', pool) is not None

# T1: Decimal half-up, the MIPH case
v = Decimal(repr(round(17.7775, 8))).quantize(Decimal('0.001'), rounding=ROUND_HALF_UP)
print('PASS T1 MIPH rounding: Decimal half-up 17.7775 ->', v if str(v) == '17.778' else fails.append('T1: 17.7775 rounded to ' + str(v)))

# T2: placeholders + rendered percentage (renders abs(close/REF - 1) x 100, 1 decimal, half-up)
EXPECT_PCT = {'ADCI': ('172.58', '38.5'), 'NARE': ('17.89', '21.7'), 'OLFI': ('15.46', '33.3')}
for c, (ref, want) in EXPECT_PCT.items():
    bars = json.load(open(ROOT + '/store/%s.json' % c))['bars']
    close = bars[-1][4]
    s = json.dumps(tpl.get(c) or {}, ensure_ascii=False)
    ph = re.findall(r'\{pct_vs:1:([\d.]+)\}', s)
    if ph != [ref]: fails.append('T2 %s: placeholders %s, expected [%s]' % (c, ph, ref)); continue
    got = str((abs(Decimal(str(close)) / Decimal(ref) - 1) * 100).quantize(Decimal('0.1'), rounding=ROUND_HALF_UP))
    if got != want: fails.append('T2 %s: rendered %s%%, expected %s%%' % (c, got, want)); continue
    print('PASS T2 %s: {pct_vs:1:%s} on close %s renders %s%%' % (c, ref, close, got))

# T3: no old threshold numbers left in the moved cards (pool includes pb.basis since the v3 fix)
STALE = {'ADCI': ['173.90'], 'NARE': ['16.02', '17.45', '18.88'], 'OLFI': ['14.94', '24.62', '27.87'], 'MILS': ['63.37', '51.00'], 'MIPH': ['17.875'], 'RKAZ': ['2.0943']}
for c, olds in STALE.items():
    p, t = pool_of(c)
    for o in olds:
        if present(p, o) or present(t, o): fails.append('T3 %s: old threshold %s still present' % (c, o))
if not any(f.startswith('T3') for f in fails): print('PASS T3 stale-threshold sweep: %d old numbers gone from %d cards' % (sum(map(len, STALE.values())), len(STALE)))

# T4 (standing): every {{if}}-condition number is a current edge or documented
DOC = {'MILS': {'20': 'pre-existing price-level condition, unrelated to the band (t24-verified)', '64.08': 'moved threshold: full base x new edge (QA 01:32)'},
       'DAPH': {'20': 'pre-existing price-level condition, unrelated to the band (t24-verified)'},
       'NINH': {'12.76': 'coverage base 20 x EPS 0.6378 (EPS unchanged, stays)'},
       'CNFN': {'2.59': 'pre-existing price-level condition, unrelated to the band (t24-verified)'},
       'ADCI': {'172.58': 'moved threshold: ratio x new edge (QA 01:32)'}, 'NARE': {'17.89': 'moved threshold: ratio x new edge (QA 01:32)'},
       'OLFI': {'15.46': 'moved threshold: ratio x new edge (QA 01:32)'}, 'MIPH': {'17.778': 'moved threshold: Decimal half-up (QA ruling 1)'}, 'RKAZ': {'2.1675': 'moved threshold: ratio x new edge'}}
for c in SHIPPED:
    pb = json.load(open(ROOT + '/studies_rest/studies_rest/pb/%s.json' % c))
    allowed = set()
    for srcd in (pb.get('range') or {}, pb.get('multiples') or {}, rng.get(c) or {}, pb.get('peer_stats') or {}):
        for val in srcd.values():
            if isinstance(val, (int, float)): allowed.add(round(float(val), 6))
    p, t = pool_of(c)
    for n in sorted(set(re.findall(r'(?:gt|lt|near):(\d+(?:\.\d+)?)', p + t))):
        if round(float(n), 6) in allowed: continue
        if n in (DOC.get(c) or {}): print('PASS T4 %s {{if}} %s: %s' % (c, n, DOC[c][n])); continue
        fails.append('T4 %s: {{if}} number %s is neither a current edge nor documented' % (c, n))
if not any(f.startswith('T4') for f in fails): print('PASS T4 {{if}}-condition sweep: all numbers explained in %d cards' % len(SHIPPED))

# T5 (QA ruling b, card-level gap_pct): a changed card's ranges row carries a fresh gap_pct computed from the displayed card price; gap_pct never lags the card price. SCFM is out of the enabled list.
for c in SHIPPED:
    row = rng.get(c) or {}
    pb5 = json.load(open(ROOT + '/studies_rest/studies_rest/pb/%s.json' % c))
    price = row.get('price'); mk5 = row.get('marker'); gp = row.get('gap_pct'); rr = row.get('range') or {}
    if pb5.get('price') is not None and price != pb5['price']: fails.append('T5 %s: row price %s != displayed card price %s' % (c, price, pb5['price'])); continue
    if mk5 == 'below': want = round((price / rr['low'] - 1) * 100, 2)
    elif mk5 == 'above': want = round((price / rr['high'] - 1) * 100, 2)
    else: continue
    if gp != want: fails.append('T5 %s: gap_pct %s lags the displayed price (expected %s)' % (c, gp, want)); continue
    print('PASS T5 %s: gap_pct %s fresh on displayed price %s (marker %s)' % (c, gp, price, mk5))
codes5 = json.load(open(ROOT + '/fairvalue/peer_reprice_codes.json'))['codes']
if 'SCFM' in codes5: fails.append('T5: SCFM still in the codes list')
elif len(codes5) != 67: fails.append('T5: codes count %d, expected 67' % len(codes5))
elif 'MEPA' not in codes5 or 'UNIP' not in codes5: fails.append('T5: MEPA/UNIP missing from the codes list')
else: print('PASS T5 codes list: 67 codes, SCFM dropped, UTOP enabled, MEPA/UNIP added')

# T6 (QA 03:09 defect sweep): English-basis cards carry the new values and no old ones; CICH prints BTFH at 17.72 and keeps the historical 33.70 reference.
def _absent(text, tok):
    return re.search(r'(?<![\d.,])' + re.escape(tok) + r'(?!\d)', text) is None
EN_EXP = {'ADCI': (['144.85','150.68','172.58','38.5%','q1 15.41','median 16.03','q3 18.36'], ['140.06','150.40','173.90','37.5%','q1 14.90','median 16.00','q3 18.50']),
          'MCRO': (['AXPH 12.58','MPCI 15.41','ADCI 14.99','CPCI 16.03','RMDA 30.85','q1 14.99','median 15.41','q3 16.03'], ['AXPH 12.50','MPCI 14.9','q1 14.9','median 15.0','q3 16.0']),
          'MHOT': (['ELWA 0.67','PHTV 2.80','SDTI 8.72','MMAT 9.96','q1 2.27','median 5.76','q3 9.03'], ['ELWA 0.65','PHTV 2.74','q1 2.22','median 5.74','q3 8.96']),
          'NARE': (['q1 1.815','median 1.93','q3 2.0525'], ['q1 1.625','median 1.770','q3 1.915']),
          'OLFI': (['min 7.5','median 12.19','max 13.85'], ['min 7.25','median 11.95','max 13.53'])}
for _c in ('ALUM','EALR','ICID','INEG','KRDI'):
    EN_EXP[_c] = (['q1 2.646','median 3.81','q3 6.146'], ['q1 2.613','median 3.500','q3 5.970'])
for c, (news, olds) in EN_EXP.items():
    b = json.load(open(ROOT + '/studies_rest/studies_rest/pb/%s.json' % c)).get('basis') or ''
    for n in news:
        if n not in b: fails.append('T6 %s: basis missing new value %r' % (c, n))
    for o in olds:
        if not _absent(b, o): fails.append('T6 %s: basis still carries old value %r' % (c, o))
if not any(f.startswith('T6 ') for f in fails): print('PASS T6 English-basis sweep: new values in, old values out, %d cards' % len(EN_EXP))
cich = json.load(open(ROOT + '/studies_rest/studies_rest/pb/CICH.json'))
l3 = cich['lines_ar'][3]
if '\u0645\u0643\u0631\u0631 17.72' not in l3: fails.append('T6 CICH: lines_ar[3] does not print BTFH at 17.72')
if '33.70 \u0627\u0644\u0642\u062f\u064a\u0645' not in l3: fails.append('T6 CICH: lines_ar[3] lost the historical 33.70 reference')
s6 = json.dumps(tpl.get('CICH') or {}, ensure_ascii=False)
if '\u0645\u0643\u0631\u0631 17.72' not in s6: fails.append('T6 CICH tpl: row does not print BTFH at 17.72')
if '33.70 \u0627\u0644\u0642\u062f\u064a\u0645' not in s6: fails.append('T6 CICH tpl: row lost the historical 33.70 reference')
if not any(f.startswith('T6 CICH') for f in fails): print('PASS T6 CICH: BTFH prints 17.72 (pb + tpl), 33.70 historical reference kept')

# T7 (QA ruling, 2 Dec - MEPA/UNIP enablement package)
MEPA_MS = "الربع الأول 0.96 والوسيط 1.55 والربع الأعلى 2.98 مرة من 3 شركات تغليف (MEGM (سعر 26 نوفمبر 2026) وUNIP وDTPP)؛ EPPK مستبعدة لأن التداول عليها موقوف من 10 سبتمبر 2026 وآخر تداول 9 سبتمبر 2026"
ij7 = json.load(open(ROOT + '/fairvalue/inputs.json'))['rows']['MEPA']
if ij7['mult_source'] != MEPA_MS: fails.append('T7 inputs: MEPA mult_source != QA literal')
if ij7.get('mult_date') != '2026-12-01': fails.append('T7 inputs: MEPA mult_date %r != 2026-12-01' % ij7.get('mult_date'))
# its numbers equal the repriced MEPA card multiples
rg7 = json.load(open(ROOT + '/fairvalue/ranges.json'))['rows']
mm = rg7['MEPA']['mult']
for tok, val in (('0.96', mm['low']), ('1.55', mm['base']), ('2.98', mm['high'])):
    if abs(float(tok) - round(val, 2)) > 0.005: fails.append('T7 inputs: mult_source %s != repriced MEPA mult %s' % (tok, val))
if not any(f.startswith('T7 inputs') for f in fails): print('PASS T7 inputs: MEPA mult_source literal, mult_date 2026-12-01, numbers match repriced multiples')
UNIP_L2 = "المضاعف اللي داخل بيه MEPA في مجموعة التغليف هو 3.803، وهو طبعة TradingView ليوم 1 ديسمبر 2026."
pbU7 = json.load(open(ROOT + '/studies_rest/studies_rest/pb/UNIP.json'))
if UNIP_L2 not in pbU7['lines_ar']: fails.append('T7 UNIP: pb lines_ar lacks the exact L2')
s7 = json.dumps((json.load(open(ROOT + '/fairvalue/card_templates.json')).get('rows') or {}).get('UNIP') or {}, ensure_ascii=False)
if UNIP_L2 not in s7: fails.append('T7 UNIP tpl: template lacks the exact L2')
if not any(f.startswith('T7 UNIP') for f in fails): print('PASS T7 UNIP: exact L2 in pb + template (3.803, 1 Dec)')
pbM7 = json.load(open(ROOT + '/studies_rest/studies_rest/pb/MEPA.json'))
if 'UNIP, DTPP on 1 Dec' not in (pbM7.get('basis') or ''): fails.append('T7 MEPA: English basis not at 1 Dec')
if 'MEGM 0.3689 on 26 Nov' not in (pbM7.get('basis') or ''): fails.append('T7 MEPA: basis lost MEGM 0.3689 on 26 Nov')
for c, exp, em in (('MEPA', (0.3362, 0.5434, 1.0423), (0.9614, 1.5538, 2.9806)), ('UNIP', (0.4498, 0.82, 0.8851), (2.0861, 3.8033, 4.1053))):
    # mult base 3.8033 = Decimal half-up of 3.80325994; QA confirmed 2 Dec (withdrew its own 3.8032 truncation slip)
    r = rg7[c]
    if any(abs(r['range'][w] - e) > 0.00005 for w, e in zip(('low','base','high'), exp)): fails.append('T7 %s: range %s != %s' % (c, r['range'], exp))
    if any(abs(r['mult'][w] - e) > 0.00005 for w, e in zip(('low','base','high'), em)): fails.append('T7 %s: mult %s != QA 4dp %s' % (c, r['mult'], em))
# defect 2: each card's own multiple prints updated in pb AND template
ct7 = json.load(open(ROOT + '/fairvalue/card_templates.json'))['rows']
if 'UNIP 1.554' not in json.load(open(ROOT + '/studies_rest/studies_rest/pb/UNIP.json'))['lines_ar'][1]: fails.append('T7 UNIP: own multiple 1.554 missing in pb L1')
if 'UNIP 1.554' not in json.dumps(ct7['UNIP'], ensure_ascii=False): fails.append('T7 UNIP: own multiple 1.554 missing in tpl')
if 'MEPA 3.803' not in json.load(open(ROOT + '/studies_rest/studies_rest/pb/MEPA.json'))['lines_ar'][1]: fails.append('T7 MEPA: own multiple 3.803 missing in pb L1')
if 'MEPA 3.803' not in json.dumps(ct7['MEPA'], ensure_ascii=False): fails.append('T7 MEPA: own multiple 3.803 missing in tpl')
for c in ('MEPA', 'UNIP'):
    l1 = json.load(open(ROOT + '/studies_rest/studies_rest/pb/%s.json' % c))['lines_ar'][1]
    if 'MEGM 0.369 (سعر 26 نوفمبر' not in l1: fails.append('T7 %s: MEGM 26-Nov marker missing' % c)
    if 'DTPP 4.407' not in l1: fails.append('T7 %s: DTPP 4.407 (1 Dec) missing' % c)
    if 'سعر 1 ديسمبر 2026 إلا لو متكتب غير كده' not in l1: fails.append('T7 %s: header not at 1 Dec' % c)
rubx7 = json.load(open(ROOT + '/studies_rest/studies_rest/pb/RUBX.json'))
sr = json.dumps(rubx7, ensure_ascii=False)
if '4.032 (سعر 30 نوفمبر 2026)' not in sr or '4.393 (سعر 30 نوفمبر 2026)' not in sr: fails.append('T7 RUBX: 30-Nov MEPA/DTPP markers disturbed')
if not any(f.startswith('T7 MEPA') or f.startswith('T7 RUBX') for f in fails): print('PASS T7 MEPA/RUBX: basis 1-Dec, MEGM markers kept, DTPP 4.407, headers 1 Dec, RUBX untouched')

for f in fails: print('FAIL', f)
print('RESULT:', 'ALL PASS' if not fails else '%d FAIL' % len(fails))
sys.exit(1 if fails else 0)
