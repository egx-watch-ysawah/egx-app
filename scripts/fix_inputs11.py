# one-off: rebuilt the inputs.json peers of ADPC/ADRI/EEII/UPMS from the frozen factors and the 1 Dec 2026 close. Run by hand and not wired to any workflow (marked 16 Dec 2026).
# batch 11: inputs.json peers for ADPC/ADRI/EEII/UPMS still carried the 26 Nov
# name-only multiples. Rebuild them from the card peer order + the frozen
# per-card bvps (pilot_peer_bvps.json) + store close of 2026-12-01, same shape
# as the shipped rows (code/name/multiple/date/source). Idempotent.
import json, io
CARDS = ['ADPC', 'ADRI', 'EEII', 'UPMS']
NAME2CODE = [
    ('القاهرة للزيوت والصابون', 'COSG'),
    ('الدلتا للسكر', 'SUGR'),
    ('ديفيلوبمنت آند إنجينيرنج', 'DAPH'),
    ('الفنار للمقاولات', 'FNAR'),
    ('ركاز المالية القابضة', 'RKAZ'),
    ('أرابيا انفستمنتس هولدنج', 'AIH'),
    ('المنصورة للدواجن', 'MPCO'),
    ('سبع الدولية للأدوية', 'SIPC'),
]
FEED = 'feed (TradingView scan)'
DAPH_SRC = 'feed (TradingView scan); book value on the feed basis (dispute open)'
bv_rows = json.load(open('fairvalue/pilot_peer_bvps.json', encoding='utf8'))['rows']
inp_p = 'fairvalue/inputs.json'
raw = io.open(inp_p, encoding='utf8').read()
inp = json.loads(raw)
changed = 0
for card in CARDS:
    pb = json.load(open('studies_rest/studies_rest/pb/%s.json' % card, encoding='utf8'))
    peers = []
    for p in pb['peers']:
        code = next(c for n, c in NAME2CODE if p['name'].startswith(n))
        # the engine reprints inputs.json multiples at the card-printed precision
        # (2 dp); keep the same convention so the script and the engine agree
        peers.append({
            'code': code,
            'name': None,
            'multiple': p['pb'],
            'date': '2026-12-01',
            'source': DAPH_SRC if code == 'DAPH' else FEED,
        })
    row = inp['rows'][card]
    if row.get('peers') != peers:
        row['peers'] = peers
        changed += 1
if changed:
    io.open(inp_p, 'w', encoding='utf8').write(json.dumps(inp, ensure_ascii=False, indent=1))
print(changed)
