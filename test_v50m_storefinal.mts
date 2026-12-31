// Fails when an older live tick can replace a store TradingView bar that is the session's and fetched at or after 15:00.
// Real store files for the six, MOCK live tick. Run from the repo root: tsx test_v50m_storefinal.mts
//
// THE SESSION IS READ FROM THE STORE, NOT PINNED (31 December 2026). This suite used to name 2 December 2026 in eleven
// places, so from 3 December it asserted that yesterday was still yesterday: M2, M0 and M10 went red on a store that had
// simply moved on, and a red that a date explains teaches the reader to ignore the suite. What it means to assert is a
// relationship - a store bar for the store's own last session, fetched at or after 15:00 that day, with the TV bar final,
// is final, and a live tick dated that same day cannot replace it - so the session is taken from store/UNIP.json at run
// time and the rule is asserted against whichever session the files hold.
import fs from 'fs';
(globalThis as any).window = {}; (globalThis as any).fetch = async () => ({ ok: false });
const { DATA } = await import('./data.ts'); const { storeToStock } = await import('./storestock.ts'); const { mergeStore, SIX } = await import('./storehydrate.ts');
const { storeFinalToday, closedQuote } = await import('./ui2026/LivePrice.tsx'); const { inSessionNow } = await import('./feed.ts');
let bad = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) bad++; };
for (const k of SIX) { const f = JSON.parse(fs.readFileSync('store/' + k + '.json', 'utf8')); const old = DATA.stocks[k]; const m = mergeStore(old, storeToStock(k, old.name, f), f); if (m) DATA.stocks[k] = m; t('M1 ' + k + ' merged and carries storeFetched', !!m && m.storeFetched === f.fetched_at, m && m.storeFetched); }
const last = (k: string) => DATA.stocks[k].bars[DATA.stocks[k].bars.length - 1][0];
// The store's own last session for UNIP, and the session before it: both read from the store file, never typed.
const UBARS = JSON.parse(fs.readFileSync('store/UNIP.json', 'utf8')).bars as any[][];
const S: string = UBARS[UBARS.length - 1][0];          // the session the store bar is for
const PREV: string = UBARS[UBARS.length - 2][0];       // the session before it, which the base comes from
const NEXT: string = new Date(new Date(S + 'T00:00:00Z').getTime() + 86400000).toISOString().slice(0, 10);
t('M2 UNIP: the store bar is the store\'s own last session (' + S + ') and the TV bar makes it final', last('UNIP') === S && storeFinalToday(DATA.stocks.UNIP), [last('UNIP'), S, DATA.stocks.UNIP.storeFetched, DATA.stocks.UNIP.tvBars && DATA.stocks.UNIP.tvBars.last_bar_from_tv]);
t('M3 all six are final today', SIX.every(k => storeFinalToday(DATA.stocks[k])), SIX.map(k => k + ':' + storeFinalToday(DATA.stocks[k])));
const U = DATA.stocks.UNIP;
t('M4 fetched before 15:00 on the session is not final', !storeFinalToday({ ...U, storeFetched: S + 'T14:44:00+02:00' }));
t('M5 store bar older than the fetch day is not final', !storeFinalToday({ ...U, storeFetched: NEXT + 'T16:42:00+02:00' }));
t('M6 last bar not from TradingView is not final', !storeFinalToday({ ...U, tvBars: { ...U.tvBars, last_bar_from_tv: false } }));
t('M7 no store fields: not final (stocks without a store file are unchanged)', !storeFinalToday({ bars: U.bars }) && !storeFinalToday(null));
const { IDXREF } = await import('./livepx.ts'); const { refFromStoreIndex } = await import('./storeindex.ts');
const R = refFromStoreIndex(JSON.parse(fs.readFileSync('store/index.json', 'utf8')), S); Object.keys(R).forEach(k => { IDXREF[k] = R[k]; }); // the live app's state after v50f: base = the session before
t('M0 setup: UNIP base is the previous session\'s close (' + PREV + ') from the store index', !!IDXREF.UNIP && IDXREF.UNIP[1] === PREV, IDXREF.UNIP);
const RealDate = Date; const at = (iso: string) => { const F = new RealDate(iso).getTime(); (globalThis as any).Date = class extends RealDate { constructor(...a: any[]) { if (a.length) super(...(a as [any])); else super(F); } static now() { return F; } }; };
const mk = (iso: string): any => ({ fetched_at_utc: iso, prices: { UNIP: { price: 0.329, prev: IDXREF.UNIP[0], volume: 1 } } });
at(S + 'T16:00:00Z'); // 18:00 Cairo on the session, market closed (mocked clock, so this always runs)
t('M8 closedQuote(UNIP) is null with a 14:44 tick of the same session (the store close wins)', inSessionNow() === false && closedQuote({ rows: {} } as any, mk(S + 'T12:44:34Z'), 'UNIP') === null);
at(S + 'T09:00:00Z'); t('M8b the same state in the open session (11:00 Cairo): null, nothing to show as closed', inSessionNow() === true && closedQuote({ rows: {} } as any, mk(S + 'T08:44:34Z'), 'UNIP') === null);
// A tick dated after the store bar must still show: the base for the next session is the store close of the session.
// A tick dated after the store's final bar must still show. Built from the store's own last two sessions rather than
// from a next calendar day: on the day the store's last bar IS the latest session there is no later row to read, and a
// calendar day the market did not trade is not a state the app can be in. So the store is put back to how it stood on
// the previous session (bars truncated there) and the tick is dated the session that followed it.
const A: string = UBARS[UBARS.length - 2][0];   // the session the store stood on
const B: string = UBARS[UBARS.length - 1][0];   // the session that followed it
const closeA = UBARS[UBARS.length - 2][4];
const savedBars = DATA.stocks.UNIP.bars;
DATA.stocks.UNIP.bars = savedBars.filter((r: any) => String(r[0]) <= A);
IDXREF.UNIP = [closeA, A];
at(B + 'T16:00:00Z'); const q: any = closedQuote({ rows: {} } as any, { fetched_at_utc: B + 'T12:44:34Z', prices: { UNIP: { price: 0.329, prev: closeA, volume: 1 } } } as any, 'UNIP');
t('M10 a tick dated ' + B + ' after the store\'s final bar of ' + A + ' is NOT hidden (snapshot, base ' + A + ')', !!q && q.snap === true && q.bd === A, q);
DATA.stocks.UNIP.bars = savedBars;
(globalThis as any).Date = RealDate;
process.exit(bad ? 1 : 0);
