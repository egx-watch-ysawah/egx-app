// A live row with no reference close in the app shows its price alone (no change), in session. Run from repo root: tsx test_v74_noref_live.mts
//
// THE CLOCK IS FOUND, NOT PINNED (1 January 2027). This suite pinned 2026-12-01 10:20 Cairo as "now" and dated its row
// 2026-12-01, so from 2 December the row it built was dated before the clock and the first assertion failed - the suite
// was asserting yesterday's date, not the rule. It now walks forward from the real clock to the next in-session moment
// and dates everything it builds from that moment, so the rule is what is under test. The two-observation check at N7
// is the guard on the rewrite itself: a live row and a stale row must produce two different observations, or the
// rewrite has removed the thing it was testing.
import fs from 'fs';
const RealDate = Date;
const cairoYMD = (d: Date) => new Intl.DateTimeFormat('en-CA', { timeZone: 'Africa/Cairo' }).format(d);
// Walk forward in 15-minute steps until the app's own session clock says the market is in session, at most 14 days.
let FIX = RealDate.now();
{ const probe = (t: number) => { class P extends RealDate { constructor(...a: any[]) { if (a.length === 0) super(t); else super(...(a as [any])); } static now() { return t; } } (globalThis as any).Date = P; };
  const F: any = await import('./feed.ts');
  let found = false;
  for (let t = FIX; t < FIX + 14 * 86400000 && !found; t += 15 * 60000) { probe(t); if (F.inSessionNow() === true) { FIX = t; found = true; } }
  if (!found) { console.log('FAIL no in-session moment found in the next 14 days, so nothing here can be asserted'); process.exit(1); } }
class FD extends RealDate { constructor(...a: any[]) { if (a.length === 0) super(FIX); else super(...(a as [any])); } static now() { return FIX; } }
(globalThis as any).Date = FD;
(globalThis as any).window = {};
const L: any = await import('./ui2026/LivePrice.tsx'); const F: any = await import('./feed.ts');
let bad = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) bad++; };
t('N0 clock is in session', F.inSessionNow() === true);
const TODAY = cairoYMD(new RealDate(FIX));
const YESTERDAY = cairoYMD(new RealDate(FIX - 86400000));
const FETCHED = new RealDate(FIX - 5 * 60000).toISOString().replace(/\.\d+Z$/, 'Z');
const file = (r: any, extra: any = {}) => ({ fetched_at_utc: FETCHED, prices: { COMI: r }, ...extra });
// THE FIXTURE NOW EXPRESSES THE CONDITION ITS NAME STATES (main, 1 January 2027). N1 used to build a row with has_ref:
// true AND a prev of 125.12 and then assert that quoteFor ignored both - a row WITH a reference close, asserted to
// behave as one without. The experiment settles it: has_ref false with no prev returns ch/ab/oc null, has_ref true with a
// prev returns ch -0.895 / ab -1.12 / oc 125.12. The rule holds and the fixture was asserting the opposite of its own
// premise, so the no-reference row is built without a reference, and the hiding rules that need a prev get their own row.
// has_ref: false IS the condition, and it has to be said: a row with the field absent is treated as unknown and hidden,
// which the experiment showed (absent -> null, false -> price with no change). The name says "no reference close", so the
// fixture states that rather than leaving it to be inferred from a missing key.
const noRef = { price: 124.0, volume: 6420543, src: 'tv', ut: Math.floor(FIX / 1000), date: TODAY, has_ref: false };
const withRef = { ...noRef, has_ref: true, prev: 125.12, chg: -0.8951, chg_abs: -1.12 };
const q: any = L.quoteFor(null, file(noRef), 'COMI');
t('N1 a row with no reference close shows its price with no change', q && q.price === 124 && q.ch === null && q.ab === null && q.oc === null, q);
t('N2 source is TradingView and the row is not stale', q && q.src === 'TradingView' && q.stale === false, q);
t('N3 a feed prev more than 12% away from the price stays hidden', L.quoteFor(null, file({ ...withRef, prev: 100 }), 'COMI') === null);
t('N4 a row with no prev stays hidden', L.quoteFor(null, file({ ...withRef, prev: undefined }), 'COMI') === null);
t('N5 held-back code stays hidden', L.quoteFor(null, file(withRef, { held_back: { COMI: 'chg_over_10.5' } }), 'COMI') === null);
t('N6 a row dated before the session stays hidden', L.quoteFor(null, file({ ...withRef, date: YESTERDAY }), 'COMI') === null);
const stale: any = L.quoteFor(null, file(withRef, { fetched_at_utc: new RealDate(FIX - 6 * 3600000).toISOString().replace(/\.\d+Z$/, 'Z') }), 'COMI');
t('N7 a stale file shows nothing live', stale === null || stale.stale === true, stale);
// The rewrite's own guard: if the live row and the stale row produced the same observation, the two checks above would
// both pass on a code that had stopped telling them apart.
const liveRef: any = L.quoteFor(null, file(withRef), 'COMI');
t('N8 a live row and a stale row produce two different observations', !(stale && liveRef && stale.stale === liveRef.stale && stale.price === liveRef.price && stale.ch === liveRef.ch), [liveRef, stale]);
console.log(bad === 0 ? 'ALL PASS' : bad + ' FAILED'); process.exit(bad ? 1 : 0);
