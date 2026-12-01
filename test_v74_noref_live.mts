// A live row with no reference close in the app shows its price alone (no change), in session. Run from repo root: tsx test_v74_noref_live.mts
import fs from 'fs';
const RealDate = Date; const FIX = RealDate.parse('2026-12-01T08:20:00Z'); // Tue 1 Dec 2026 10:20 Cairo, in session
class FD extends RealDate { constructor(...a: any[]) { if (a.length === 0) super(FIX); else super(...(a as [any])); } static now() { return FIX; } }
(globalThis as any).Date = FD;
(globalThis as any).window = {};
const L: any = await import('./ui2026/LivePrice.tsx'); const F: any = await import('./feed.ts');
let bad = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) bad++; };
t('N0 clock is in session', F.inSessionNow() === true);
const file = (r: any, extra: any = {}) => ({ fetched_at_utc: '2026-12-01T08:15:00Z', prices: { COMI: r }, ...extra });
const row = { price: 124.0, chg: -0.8951, chg_abs: -1.12, prev: 125.12, volume: 6420543, has_ref: true, src: 'tv', ut: 1796112143, date: '2026-12-01' };
const q: any = L.quoteFor(null, file(row), 'COMI');
t('N1 COMI (no reference in the app, has_ref true) now shows 124 with no change', q && q.price === 124 && q.ch === null && q.ab === null && q.oc === null, q);
t('N2 source is TradingView and the row is not stale', q && q.src === 'TradingView' && q.stale === false, q);
t('N3 a feed prev more than 12% away from the price stays hidden', L.quoteFor(null, file({ ...row, prev: 100 }), 'COMI') === null);
t('N4 no prev at all stays hidden', L.quoteFor(null, file({ ...row, prev: undefined }), 'COMI') === null);
t('N5 held-back code stays hidden', L.quoteFor(null, file(row, { held_back: { COMI: 'chg_over_10.5' } }), 'COMI') === null);
t('N6 a row dated before today stays hidden', L.quoteFor(null, file({ ...row, date: '2026-11-30' }), 'COMI') === null);
t('N7 a stale file (older than 30 min) shows nothing live', (() => { const x: any = L.quoteFor(null, file(row, { fetched_at_utc: '2026-12-01T07:00:00Z' }), 'COMI'); return x === null || x.stale === true; })());
console.log(bad === 0 ? 'ALL PASS' : bad + ' FAILED'); process.exit(bad ? 1 : 0);
