// Fails when a stock whose store holds today's final TradingView bar (fetched at or after 15:00) still gets the live prelim snapshot or the "official until 26 Nov" banner. Real store files. Run: tsx test_v87_prelimhide.mts
import fs from 'fs';
(globalThis as any).window = {}; (globalThis as any).fetch = async () => ({ ok: false });
const { DATA } = await import('./data.ts'); const { storeToStock } = await import('./storestock.ts');
const { storeFinalToday, closedQuote, registerStorePage } = await import('./ui2026/LivePrice.tsx'); const { inSessionNow } = await import('./feed.ts');
const { IDXREF } = await import('./livepx.ts'); const { refFromStoreIndex } = await import('./storeindex.ts');
let bad = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) bad++; };
const five = ['AIFI', 'KABO', 'ADIB', 'CSAG', 'MEPA']; const S: any = {};
for (const k of five) { const f = JSON.parse(fs.readFileSync('store/' + k + '.json', 'utf8')); S[k] = storeToStock(k, k, f); }
t('P1 all five are final today (store bar 2/12, TV, fetched 15:43)', five.every(k => storeFinalToday(S[k])), five.map(k => k + ':' + S[k].storeLastSrc + ':' + S[k].storeTvVolFinal + ':' + S[k].storeFetched));
t('P2 fetched before 15:00: not final', five.every(k => !storeFinalToday({ ...S[k], storeFetched: '2026-12-02T14:44:00+02:00' })));
t('P3 not final when the volume is still marked not final', !storeFinalToday({ ...S.AIFI, storeTvVolFinal: false }));
t('P4 last segment not TradingView: not final', !storeFinalToday({ ...S.AIFI, storeLastSrc: 'Starta Markets' }));
t('P5 bar older than the fetch day: not final', !storeFinalToday({ ...S.AIFI, storeFetched: '2026-12-03T16:42:00+02:00' }));
const R = refFromStoreIndex(JSON.parse(fs.readFileSync('store/index.json', 'utf8')), '2026-12-02'); Object.keys(R).forEach(k => { IDXREF[k] = R[k]; });
const RealDate = Date; (globalThis as any).Date = class extends RealDate { constructor(...a: any[]) { if (a.length) super(...(a as [any])); else super(new RealDate('2026-12-02T16:00:00Z').getTime()); } static now() { return new RealDate('2026-12-02T16:00:00Z').getTime(); } };
const inData = five.filter(k => !!DATA.stocks[k]); // as in the app: these are not in data.json, the page registers its store stock
five.forEach(k => registerStorePage(k, S[k]));
const mk = (k: string): any => ({ fetched_at_utc: '2026-12-02T12:44:34Z', prices: { [k]: { price: S[k].close, prev: IDXREF[k] ? IDXREF[k][0] : S[k].close, volume: 1 } } });
t('P6a setup: IDXREF has a base for each of the five', five.every(k => !!IDXREF[k]), five.map(k => k + ':' + !!IDXREF[k]));
t('P6 closedQuote is null for all five at 18:00 with the 14:44 tick', inSessionNow() === false && five.every(k => closedQuote({ rows: {} } as any, mk(k), k) === null));
t('P6b none of the five is in data.json (the registry is the path under test)', inData.length === 0, inData);
const src = fs.readFileSync('idx.tsx', 'utf8');
t('P8 idx.tsx registers the page store stock', /registerStorePage\(code, s\);/.test(fs.readFileSync('idx.tsx', 'utf8')));
t('P7 the banner is skipped when the store bar is final today', /storeFinalToday\(s\) \? null : <IdxBlockedNote/.test(src));
console.log(bad ? 'FAILED ' + bad : 'ALL PASS'); process.exit(bad ? 1 : 0);
