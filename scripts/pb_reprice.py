"""Re-price pb/CODE.json from fairvalue/ranges.json (price, date, marker, flags) and re-render templated text at that price."""
import json, glob, os, re, sys, importlib.util
root = os.path.abspath(sys.argv[1]); sys.path.insert(0, f'{root}/scripts')
import card_templates as ct
# BRIDGE, deleted in pass 2: three card sentences printed a typed multiple beside a live price slot (MEPA's
# price-to-book, DTPP's earnings and book multiples, AIDC's sensitivity band). They are rewritten to slots here,
# before the templates are read, so every one of those numbers is computed at draw time from the card's own
# price, bases and band multiples and can never print a stored figure. Idempotent. The right shape is the
# template carrying the slot plus one generic recompute check replacing the per-card assertions; that is pass 2.
_BRIDGE_ROWS = {
    'MEPA': [('"السعر {price:2} (3 ديسمبر 2026) يعني 3.77 على القيمة الدفترية',
              '"السعر {price:2} ({price_date:0}) يعني {pb:2} على القيمة الدفترية'),
             ('هو طبعة TradingView ليوم 3 ديسمبر 2026.', 'هو طبعة TradingView ليوم {price_date:0}.')],
    'DTPP': [('"السعر {price:2} (3 ديسمبر 2026) يعني حوالي 8.0 على الربح المحوّل لسنة، وحوالي 4.3 على القيمة الدفترية 13.48."',
              '"السعر {price:2} ({price_date:0}) يعني حوالي {pe:1} على الربح المحوّل لسنة، وحوالي {x_vs:1:13.48} على القيمة الدفترية 13.48."'),
             ('والسعر {price:2} (3 ديسمبر 2026) أقل من الطرف الأدنى',
              'والسعر {price:2} ({price_date:0}) أقل من الطرف الأدنى')],
    'AIDC': [],   # rewritten below by shape, not by an exact string
}
# AIDC's band sentence is matched by its shape, not by the numbers it happens to print: pilot_peer_reprice runs
# before this and rewrites the sentence to the new band, so an exact-string match misses on any session where the
# band moved and leaves a typed band beside the card's stored multiples (that is how 3.14 printed against 1.115).
_AIDC_BAND = re.compile(r'قيمة دفترية ([\d.]+) والنطاق [\d.]+ / [\d.]+ / [\d.]+\.')
def _slot_bridge(root):
    p = f'{root}/fairvalue/card_templates.json'
    raw = open(p, encoding='utf-8').read(); before = raw
    for code, edits in _BRIDGE_ROWS.items():
        i = raw.find('"%s": {' % code)
        if i < 0: continue
        win = raw[i:i + 9000]
        for old, new in edits:
            if new not in win and old in win: win = win.replace(old, new, 1)
        if code == 'AIDC':
            m = _AIDC_BAND.search(win)
            if m:
                base = re.search(r'قيمة دفترية ([\d.]+)', m.group(0)).group(1)
                win = win.replace(m.group(0), 'قيمة دفترية %s والنطاق {band:2:%s:low} / {band:2:%s:base} / {band:2:%s:high}.' % (base, base, base, base), 1)
        raw = raw[:i] + win + raw[i + 9000:]
    if raw != before:
        json.loads(raw)   # never write a broken file
        open(p, 'w', encoding='utf-8').write(raw)
_slot_bridge(root)
R = json.load(open(f'{root}/fairvalue/ranges.json'))['rows']
inp = json.load(open(f'{root}/fairvalue/inputs.json'))['rows']
T = json.load(open(f'{root}/fairvalue/card_templates.json'))['rows']
HOLD_ONLY_FIX = ('AALR', 'AMPI', 'AFMC', 'LUTS')
log = {'changed': [], 'marker_mismatch_vs_pb_range': [], 'text_changed': [], 'no_row': [], 'skipped_roundtrip': []}
for f in sorted(glob.glob(f'{root}/studies_rest/studies_rest/pb/*.json')):
    d = json.load(open(f)); code = d['code']; r = R.get(code)
    if r and r.get('withheld'): log['no_row'].append(code); continue   # withheld rows (AFMC) keep their own no-range card
    if not r or r.get('price') is None: log['no_row'].append(code); continue
    t = T.get(code) or {}
    d2 = dict(d); d2['range'] = ct.aligned_range(root, inp, code, d)
    p = r['price']; c = ct.ctx_of(d2, inp.get(code), p, r['price_date'])
    old = (d['price'], d['price_marker'], d['price_date'])
    mk = r['marker'] or (ct.marker(c) if d['range'] else None)   # AFMC: ranges.json has no range, pb card keeps its study range
    if d['range'] and ct.marker(c) != mk: log['marker_mismatch_vs_pb_range'].append([code, ct.marker(c), mk])
    v = ct.values(c)
    d['price'] = p; d['price_date'] = r['price_date']; d['price_marker'] = mk
    d['above_range_flag'] = mk == 'above'
    d['above_range_pct'] = round(v['above_pct'], 1) if mk == 'above' and 'above_pct' in v else None
    d['below_range_pct'] = -round(v['below_pct'], 1) if mk == 'below' and 'below_pct' in v else None
    if mk != 'below' and d.get('below_range_flag'): d['below_range_flag'] = None
    if mk == 'below' and 'below_range_flag' in d and d['below_range_flag'] is not None: d['below_range_flag'] = True
    if t.get('fields') and t.get('templated'):
        c_old = ct.ctx_of(d2, inp.get(code))
        for k, tv in t['fields'].items():
            if k not in d: continue
            if isinstance(d[k], list):
                kept = (t.get('index_map') or {}).get(k)
                if kept is None or len(kept) != len(tv): continue
                m = dict(zip(kept, tv)); out = []
                for i, orig in enumerate(d[k]):
                    s_ = m.get(i)
                    if s_ is None: out.append(orig); continue
                    if ct.render_field(s_, c_old, k) != orig: log['skipped_roundtrip'].append([code, k, i])  # reworded template: pb shows what the app shows
                    n = ct.render_field(s_, c, k)
                    if n: out.append(n)
                if out != d[k]: log['text_changed'].append([code, k]); d[k] = out
            elif isinstance(tv, str):
                if ct.render_field(tv, c_old, k) != d[k]: log['skipped_roundtrip'].append([code, k])
                n = ct.render_field(tv, c, k)
                if n != d[k]: log['text_changed'].append([code, k]); d[k] = n
    if code in HOLD_ONLY_FIX:   # hold_only cards carry no template: headline numbers recomputed by formula, price-multiple clauses removed
        import re
        h = d['headline_ar']; po = re.search(r'السعر ([\d.]+)', h).group(1); dec = len(po.split('.')[1]) if '.' in po else 0
        h = re.sub(r'السعر [\d.]+', 'السعر ' + format(p, '.%df' % dec).rstrip('0').rstrip('.') if dec == 0 else 'السعر ' + format(p, '.%df' % dec), h, count=1)
        h = re.sub(r'بحوالي [\d.]+%', 'بحوالي %.1f%%' % v['above_pct'], h, count=1)
        if h != d['headline_ar']: log['text_changed'].append([code, 'headline_ar']); d['headline_ar'] = h
        new = []
        for x in d.get('lines_ar', []):
            y = re.sub(r'،\s*والسعر بيساوي حوالي [\d.]+ مرة (الأرباح|القيمة الدفترية)(، وده رقم مرتفع جدا لمطحن)?', '', x)
            if re.match(r'^السعر يساوي حوالي [\d.]+ مرة القيمة الدفترية', y): y = ''
            if y != x: log['text_changed'].append([code, 'lines_ar'])
            if y: new.append(y)
        d['lines_ar'] = new
    if old != (d['price'], d['price_marker'], d['price_date']) or [x for x in log['text_changed'] if x[0] == code]:
        log['changed'].append(code)
    open(f, 'w', encoding='utf-8').write(json.dumps(d, ensure_ascii=False, indent=2) + '\n')
print({k: len(v) for k, v in log.items()}); json.dump(log, open('/tmp/pb_reprice_log.json', 'w'), ensure_ascii=False, indent=1)
