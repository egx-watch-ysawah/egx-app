// Fails when an older live tick can replace a store TradingView bar that is today's and fetched at or after 15:00. Real store files for the six, MOCK live tick. Run from the repo root: tsx test_v50m_storefinal.mts
import fs from 'fs';
(globalThis as any).window = {}; (globalThis as any).fetch = async () => ({ ok: false });
const { DATA } = await import('./data.ts'); const { storeToStock } = await import('./storestock.ts'); const { mergeStore, SIX } = await import('./storehydrate.ts');
const { storeFinalToday, closedQuote } = await import('./ui2026/LivePrice.tsx'); const { inSessionNow } = await import('./feed.ts');
let bad = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) bad++; };
for (const k of SIX) { const f = JSON.parse(fs.readFileSync('store/' + k + '.json', 'utf8')); const old = DATA.stocks[k]; const m = mergeStore(old, storeToStock(k, old.name, f), f); if (m) DATA.stocks[k] = m; t('M1 ' + k + ' merged and carries storeFetched', !!m && m.storeFetched === f.fetched_at, m && m.storeFetched); }
const last = (k: string) => DATA.stocks[k].bars[DATA.stocks[k].bars.length - 1][0];
t('M2 UNIP: store bar is today (30/11), fetched 16:42, TV bar: final today', last('UNIP') === '2026-11-30' && storeFinalToday(DATA.stocks.UNIP), [last('UNIP'), DATA.stocks.UNIP.storeFetched, DATA.stocks.UNIP.tvBars && DATA.stocks.UNIP.tvBars.last_bar_from_tv]);
t('M3 all six are final today', SIX.every(k => storeFinalToday(DATA.stocks[k])), SIX.map(k => k + ':' + storeFinalToday(DATA.stocks[k])));
const U = DATA.stocks.UNIP;
t('M4 fetched before 15:00 is not final', !storeFinalToday({ ...U, storeFetched: '2026-11-30T14:44:00+02:00' }));
t('M5 store bar older than the fetch day is not final', !storeFinalToday({ ...U, storeFetched: '2026-12-01T16:42:00+02:00' }));
t('M6 last bar not from TradingView is not final', !storeFinalToday({ ...U, tvBars: { ...U.tvBars, last_bar_from_tv: false } }));
t('M7 no store fields: not final (stocks without a store file are unchanged)', !storeFinalToday({ bars: U.bars }) && !storeFinalToday(null));
const { IDXREF } = await import('./livepx.ts'); const { refFromStoreIndex } = await import('./storeindex.ts');
const R = refFromStoreIndex(JSON.parse(fs.readFileSync('store/index.json', 'utf8')), '2026-11-30'); Object.keys(R).forEach(k => { IDXREF[k] = R[k]; }); // the live app's state after v50f: base = prev_close of 29/11
t('M0 setup: UNIP base is the 29/11 prev_close from the store index', !!IDXREF.UNIP && IDXREF.UNIP[1] === '2026-11-29', IDXREF.UNIP);
const RealDate = Date; const at = (iso: string) => { const F = new RealDate(iso).getTime(); (globalThis as any).Date = class extends RealDate { constructor(...a: any[]) { if (a.length) super(...(a as [any])); else super(F); } static now() { return F; } }; };
const mk = (iso: string): any => ({ fetched_at_utc: iso, prices: { UNIP: { price: 0.329, prev: IDXREF.UNIP[0], volume: 1 } } });
at('2026-11-30T16:00:00Z'); // 18:00 Cairo Monday 30/11, market closed (mocked clock, so this always runs)
t('M8 closedQuote(UNIP) is null with the 14:44 tick 0.329 of the same day (store close wins)', inSessionNow() === false && closedQuote({ rows: {} } as any, mk('2026-11-30T12:44:34Z'), 'UNIP') === null);
at('2026-11-30T09:00:00Z'); t('M8b same state in the open session (11:00 Cairo): null, nothing to show as closed', inSessionNow() === true && closedQuote({ rows: {} } as any, mk('2026-11-30T08:44:34Z'), 'UNIP') === null);
// A tick dated after the store bar must still show: base for 1/12 is the store close of 30/11 (IDXREF as v50f builds it on 1/12)
const R2 = refFromStoreIndex(JSON.parse(fs.readFileSync('store/index.json', 'utf8')), '2026-12-01'); IDXREF.UNIP = R2.UNIP;
const close = JSON.parse(fs.readFileSync('store/UNIP.json', 'utf8')).bars.slice(-1)[0][4];
at('2026-12-01T16:00:00Z'); const q: any = closedQuote({ rows: {} } as any, { fetched_at_utc: '2026-12-01T12:44:34Z', prices: { UNIP: { price: 0.329, prev: close, volume: 1 } } } as any, 'UNIP');
t('M10 tick dated 1/12 after a final store bar of 30/11 is NOT hidden (snapshot, base 30/11)', !!q && q.snap === true && q.price === 0.329 && q.bd === '2026-11-30', q);
(globalThis as any).Date = RealDate;
process.exit(bad ? 1 : 0);
