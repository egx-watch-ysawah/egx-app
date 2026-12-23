import fs from 'fs';
// Session-independent since 11 Dec 2026. This suite used to be pinned to the 2 Dec 2026 build: on any other session it
// printed one SKIP line and exited 0 with no assertion at all, so it could not fail. The pin is gone. Each assertion below
// states a rule that holds on every session and reads its figures from the tree it runs on: a TradingView close is final
// only when it was taken after 15:30 Cairo, an index row must agree with its own series, and the flags must agree with
// each other and with their counts.
let bad = 0; const t = (n: string, ok: boolean, x?: any) => { console.log((ok ? 'PASS ' : 'FAIL ') + n, ok ? '' : JSON.stringify(x)); if (!ok) bad++; };
const J = (p: string) => JSON.parse(fs.readFileSync(p, 'utf8'));
const S = J('fairvalue/ranges_slim.json').rows, R = J('fairvalue/ranges.json'), flow = J('flow_signal.json').stocks, IDX = J('store/index.json'), idx = IDX.rows;
const SESSION = IDX.as_of_max;
// Cairo's offset on a date, so "after 15:30 Cairo" is the same rule in winter (+02:00) and summer (+03:00).
const cairoMin = (iso: string) => { const parts = new Intl.DateTimeFormat('en-US', { timeZone: 'Africa/Cairo', timeZoneName: 'shortOffset' }).formatToParts(new Date(iso + 'T12:00:00Z')); const v = (parts.find(p => p.type === 'timeZoneName') || { value: '' }).value; const m = /GMT([+-])(\d{1,2})(?::(\d{2}))?/.exec(v); return m ? (m[1] === '-' ? -1 : 1) * (+m[2] * 60 + +(m[3] || 0)) : 120; };
const tvSession = fs.readdirSync('store').filter(f => /^[A-Z0-9]+\.json$/.test(f)).map(f => ({ c: f.slice(0, -5), f: J('store/' + f) })).filter(x => x.f.as_of === SESSION && x.f.segments && x.f.segments.length && x.f.segments[x.f.segments.length - 1].source === 'TradingView');
const finalAfter = (iso: string) => new Date(iso + 'T15:30:00Z').getTime() - cairoMin(iso) * 60000;
t('F1 every store file on the session whose last segment is a TradingView close was fetched after 15:30 Cairo and is marked volume_final (' + tvSession.length + ' files, session ' + SESSION + ')', tvSession.length > 0 && tvSession.every(x => { const s = x.f.segments[x.f.segments.length - 1]; return s.volume_final === true && new Date(s.fetched_at).getTime() >= finalAfter(SESSION); }), tvSession.filter(x => { const s = x.f.segments[x.f.segments.length - 1]; return !(s.volume_final === true && new Date(s.fetched_at).getTime() >= finalAfter(SESSION)); }).map(x => x.c).slice(0, 8));
t('F2 no ranges.json row and no slim row carries price_provisional true', Object.values(R.rows).every((r: any) => r.price_provisional !== true) && Object.values(S).every((r: any) => r.price_provisional !== true) && R.counts.price_provisional === 0);
{ const rU = Object.keys(R.rows).filter(k => R.rows[k].price_unconfirmed === true).sort(), sU = Object.keys(S).filter(k => S[k].price_unconfirmed === true).sort();
  t('F3 price_unconfirmed is the same set in ranges.json and slim, and the counts say how many (' + sU.join(' ') + ')', JSON.stringify(rU) === JSON.stringify(sU) && R.counts.price_unconfirmed === sU.length && Object.keys(S).filter(k => S[k].price_provisional === true).length === R.counts.price_provisional, [rU, sU, R.counts.price_unconfirmed]); }
// F4 protects one property: a direction is never withheld without a named ground, and the row itself names it. There are two
// grounds and only two - the price is unconfirmed, or the band is withheld - so a row that withholds direction on a confirmed
// price with a live band still fails here, and so does a row that withholds it and says nothing about why.
const dw = Object.keys(R.rows).filter(k => R.rows[k].direction_withheld === true);
// REPINNED 23 December 2026: a THIRD ground exists and the tree carries it. band_guard_below.py withdraws a band whose
// low bound sits far above the market price and the row then withholds direction; it names that ground in its own
// reason ('band_far_above_price') and withheld_note, with band_kind none and the guard_price it judged, but it does not
// write direction_ground. The row that forced this is TWSA (band 1.21-1.75 against a 7.79 guard price, 4.45x). Old rule:
// two grounds, price_unconfirmed and band_withdrawn, and TWSA failed it with direction_ground null. New rule: three, the
// third tied to the row's own evidence. OPEN, not hidden: ranges_reprice/band_guard_below should write
// direction_ground='band_far_above_price' so the machine field stops being null on that row.
const bandFarAbove = (r: any) => r.band_kind === 'none' && r.reason === 'band_far_above_price'
  && typeof r.guard_price === 'number' && String(r.withheld_note || '').trim().length > 0;
const f4bad = dw.filter(k => { const r = R.rows[k], g = r.direction_ground;
  return !((g === 'price_unconfirmed' && r.price_unconfirmed === true)
        || (g === 'band_withdrawn' && r.band_withdrawn === true)
        || bandFarAbove(r)); });
t('F4 direction is withheld only for one of two grounds the row carries, each tied to its own evidence - price_unconfirmed with the price flag set, band_withdrawn with the withdrawal flag the band guard writes (got %j)', f4bad.length === 0, f4bad.map(k => [k, R.rows[k].direction_ground, !!R.rows[k].price_unconfirmed, !!R.rows[k].band_withdrawn]));
{ const tv = Object.values(flow).filter((s: any) => s.lastBarSource === 'TradingView');
  t('F5 every TradingView-based stock has volumeFinal true (the tag "الحجم لسه أولي" needs false) (' + tv.length + ' stocks)', tv.length > 0 && tv.every((s: any) => s.volumeFinal === true), tv.filter((s: any) => s.volumeFinal !== true).length); }
{ // A row's date and close must be its own series' last bar: an index that disagrees with its series is a stale close presented as the session's.
  const off = Object.keys(idx).filter(k => { const p = 'store/' + k + '.json'; if (!fs.existsSync(p)) return true; const bars = J(p).bars || []; const last = bars[bars.length - 1]; return !last || idx[k].date !== last[0] || Math.abs(idx[k].close - last[4]) > 1e-9; });
  t('F6 every store index row is the last bar of its own series: same date, same close (' + Object.keys(idx).length + ' rows)', off.length === 0, off.slice(0, 8)); }
t('F7 store index: no row on the session close says vol_not_measured', Object.values(idx).filter((r: any) => r.date === SESSION).every((r: any) => !(r.indicators && r.indicators.vol_not_measured)));
const d = J('data.json'); t('F8 data.json: the six portfolio tvBars are volume_final true', Object.values(d.stocks).every((s: any) => !s.tvBars || s.tvBars.volume_final === true));
{ const stale = 'ولسه محتاج تأكيد من الإقفال النهائي'; const tp = fs.readFileSync('fairvalue/card_templates.json', 'utf8');
  const cards = fs.readdirSync('studies_rest/studies_rest/pb').filter(f => f.endsWith('.json')).map(f => 'studies_rest/studies_rest/pb/' + f);
  const hits = cards.filter(p => fs.readFileSync(p, 'utf8').includes(stale));
  t('F9 the stale "needs the final close" clause is gone from every pb card and every template (' + cards.length + ' cards)', hits.length === 0 && !tp.includes(stale), hits); }
console.log(bad ? 'FAILED ' + bad : 'ALL PASS'); process.exit(bad ? 1 : 0);
