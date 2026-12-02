#!/usr/bin/env python3
# Date-guard regression (2 Dec): the sources[].date writer must re-stamp only when the card's OWN price
# session moved. Live case from git history: batch 1b (18f12d0) re-stamped ISPH's source to 2026-12-01
# while its price was pinned at 2026-11-26 (withheld); 247aab4 reverted the data. The guard keeps the
# older date+label in that case and still lets a moved-price card re-stamp.
# Fixture: current ISPH state with pb.as_of rolled back one session, so old_asof == the source date and
# the writer block is reached. Peers stay at 2026-12-01 (idempotent reprice; band and marker unchanged).
import importlib.util, io, json, os, shutil, subprocess, sys
SRC = sys.argv[1] if len(sys.argv) > 1 else '.'
_OUT = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')   # kept alive for the module run
sys.stdout = _OUT
SRCLBL = 'أسعار ومضاعفات الشركات المقارنة (مسح TradingView، 28 نوفمبر 2026، شمعة 26 نوفمبر)'

def setup(tmp, price_date):
    subprocess.check_call(['bash', '-c', 'rm -rf %s && cp -r %s %s' % (tmp, SRC, tmp)])
    cf = json.load(open(os.path.join(tmp, 'fairvalue/peer_reprice_codes.json'), encoding='utf-8'))
    cf['codes'] = ['ISPH', 'MEPA']   # scoped for speed; sentence_base_old / guard_exempt preserved
    json.dump(cf, open(os.path.join(tmp, 'fairvalue/peer_reprice_codes.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    p = os.path.join(tmp, 'studies_rest/studies_rest/pb/ISPH.json')
    pb = json.load(open(p, encoding='utf-8'))
    assert pb['price_date'] == '2026-11-26' and pb['as_of'] == '2026-12-01', 'fixture anchor: ISPH moved peers, pinned price'
    sc = [s for s in pb['sources'] if s.get('date') == '2026-11-26' and 'ومضاعفات' in (s.get('label') or '')]
    assert len(sc) == 1 and sc[0]['label'] == SRCLBL, 'fixture anchor: ISPH dated source row'
    pb['as_of'] = '2026-11-26'   # the pre-run state: writer block sees old_asof == the source date
    pb['price_date'] = price_date
    json.dump(pb, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    open(p, 'a', encoding='utf-8').write('\n')

def run(tmp):
    spec = importlib.util.spec_from_file_location('eng', os.path.join(SRC, 'scripts/pilot_peer_reprice.py'))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    rep = m.run(tmp, dry=False)
    pb = json.load(open(os.path.join(tmp, 'studies_rest/studies_rest/pb/ISPH.json'), encoding='utf-8'))
    sc = [s for s in pb['sources'] if 'ومضاعفات' in (s.get('label') or '')]
    return rep, pb, sc

# CASE A: own price pinned at 2026-11-26 while the peer session is 2026-12-01 -> older date+label kept
setup('/tmp/t46dgA', '2026-11-26')
rep, pb, sc = run('/tmp/t46dgA')
assert 'before' in rep.get('ISPH', {}), 'ISPH did not convert: %s' % rep.get('ISPH')
assert pb['as_of'] == '2026-12-01', 'reprice did not move as_of (writer block never reached)'
assert len(sc) == 1 and sc[0]['date'] == '2026-11-26' and sc[0]['label'] == SRCLBL, 'GUARD HOLE: pinned-price card re-stamped %s' % sc
# CASE B (control): own price moved to the new session -> the re-stamp fires
setup('/tmp/t46dgB', '2026-12-01')
rep, pb, sc = run('/tmp/t46dgB')
assert 'before' in rep.get('ISPH', {}), 'ISPH control did not convert: %s' % rep.get('ISPH')
assert len(sc) == 1 and sc[0]['date'] == '2026-12-01', 'control failed: moved-price card did not re-stamp: %s' % sc
assert sc[0]['label'] == SRCLBL, 'label text must not change when its Arabic date does not match the old session date'
assert 'before' in rep.get('MEPA', {}), 'control failed: MEPA should still convert'
print('PASS engine date guard: pinned-price ISPH keeps its 26-Nov source date+label while peers move to 1-Dec (as_of moves, writer blocked); moved-price control re-stamps; MEPA control converts')
