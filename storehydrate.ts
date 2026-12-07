import { DATA } from './data';
import { storeToStock, loadStoreFile, STORE_FIRST } from './storestock';
// Step 2b: the six portfolio stocks (and everything that reads DATA.stocks: portfolio tab, home board, signals list) read their bars and indicators from store/CODE.json first.
// data.json stays as the fallback and keeps its non-engine fields (bt, buckets, base, jumps, dropped, score, source links). Display only: live_prices, prelim and tvclose overlays are not touched.
export const SIX: string[] = Object.keys(DATA.stocks); // the stocks data.json carries, not a list written here
const ENGINE = ['close', 'date', 'chg5', 'chg20', 'chg60', 'rsi', 'votes', 'volx', 'plan', 'fire', 'bars', 'hi52', 'lo52', 'historyCount', 'no200', 'short', 'jump'];
// Pure merge: old = DATA.stocks[k], ns = storeToStock(...), f = the store file. Returns null when the store must not replace data.json.
export function mergeStore(old: any, ns: any, f: any): any | null {
  if (!old || !ns || ns.noind || f.status === 'flagged') return null; // flagged stays on data.json (its own jump handling)
  if (typeof old.date === 'string' && String(f.as_of) < old.date) return null; // a store older than data.json never rolls the app back
  const m: any = { ...old }; ENGINE.forEach(k => { if (k in ns) m[k] = ns[k]; });
  m.legacy = { n: Array.isArray(old.bars) ? old.bars.length : 0, pageBars: ns.bars.length, date: old.date }; // the old-engine score, base, bt and buckets stay as data.json has them, with their own basis
  const n = ns.bars.length; if (Array.isArray(old.bars) && old.bars.length > n && JSON.stringify(old.bars.slice(-n)) === JSON.stringify(ns.bars)) m.bars = old.bars; // the store keeps the last 420 bars: the longer data.json history stays for the chart when the last 420 are identical
  if (old.date === ns.date && old.plan) ['adx', 'pdi_gt', 'bbpos'].forEach(k => { if (k in old.plan && !(k in ns.plan)) m.plan = { ...m.plan, [k]: old.plan[k] }; }); // indicator fields the client engine does not write
  const segs: any[] = f.segments || []; const tv = segs.filter(g => g.source === 'TradingView').pop();
  if (tv) { const dates = f.bars.map((b: any[]) => b[0]).filter((d: string) => d >= tv.from); const ob = old.tvBars || {}; m.tvBars = { ...ob, dates, source: ob.source || 'TradingView', volume_final: tv.volume_final === true, last_bar_from_tv: dates.length > 0 && dates[dates.length - 1] === f.as_of }; } else delete m.tvBars;
  m.sourceName = ns.sourceName; m.storeFile = false; m.storeLastSrc = ns.storeLastSrc; m.fromStore = true; m.storeAsOf = f.as_of; m.storeFetched = f.fetched_at;
  return m;
}
let ran: Promise<void> | null = null;
// Called once before the first render. Any failure leaves data.json untouched.
export function hydrateSix(): Promise<void> {
  if (!STORE_FIRST) return Promise.resolve();
  return ran || (ran = Promise.all(SIX.map(async k => {
    try { if ((window as any).__egxHydrateOff) return; const old = DATA.stocks && DATA.stocks[k]; if (!old) return; const f = await loadStoreFile(k); const ns = f ? storeToStock(k, old.name, f) : null; const m = ns ? mergeStore(old, ns, f) : null; if (m && !(window as any).__egxHydrateOff) DATA.stocks[k] = m; } catch (e) { /* keep data.json */ }
  })).then(() => undefined));
}
