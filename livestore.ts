// One shared live-price layer. Every screen reads prices through here, so one stock has one number on every screen.
// Rule per stock (quoteFor): a fresh Starta row that passes the reference check, else the live_prices.json row, else nothing.
// The two sources are fetched by one loop each (feed.ts, livepx.ts); both are shared singletons, so one fetch serves all screens.
import { useStarta, inSessionNow } from './feed';
import { useLivePrices } from './livepx';
import { quoteFor, LiveQ } from './ui2026/LivePrice';
export type { LiveQ };
export type LiveStore = { feed: ReturnType<typeof useStarta>; file: ReturnType<typeof useLivePrices> };
export function useLiveStore(): LiveStore { const feed = useStarta(); const file = useLivePrices(); return { feed, file }; }
export const quote = (s: LiveStore, k: string): LiveQ | null => quoteFor(s.feed, s.file, k);
export const liveOpen = () => inSessionNow();
// One stamp for the whole app: the median stamp of every live quote the store holds (all stocks, both sources). Every screen shows this same time, so no screen looks fresher than another.
export const storeStamp = (s: LiveStore): string | undefined => {
  if (!s || !(s.feed || s.file)) return undefined;
  const keys = new Set<string>([...Object.keys((s.feed && s.feed.rows) || {}), ...Object.keys((s.file && s.file.prices) || {})]);
  const a: string[] = []; keys.forEach(k => { const q = quote(s, k); if (q && !q.stale && !q.over && q.ts) a.push(q.ts); });
  a.sort(); return a.length ? a[Math.floor((a.length - 1) / 2)] : undefined; // median: one slow stock does not drag the stamp of the whole app, and each quote is already limited by its own staleness check
};

// Lists read the one shared price layer: a row is live only when the store has a verified price for it, so a list row and the stock page show the same number.
// In session with at least one live row: a row with no live price keeps its shipped close but has no change (never a close-day change next to today's changes), and a rejected row has no price.
// Volume basis: the same source as the price shown (Starta row volume for a Starta price, the file volume for a file price); a non-live row takes the file volume or none. value = price x that volume, only for live rows.
export const overlayRows = (d: any, st: LiveStore) => {
  if (!d || !Array.isArray(d.rows) || !st || !(st.feed || st.file) || !inSessionNow()) return d;
  let n = 0; const tss: string[] = []; let anyFile = false;
  const vols = (code: string, src: string) => { const s = st.feed && st.feed.rows[code]; const fv = st.file && st.file.prices[code] ? st.file.prices[code].volume : undefined; return src === 'Starta Markets' ? (s && Number.isFinite(s.vol) ? s.vol : null) : Number.isFinite(fv as number) ? (fv as number) : null; };
  const rows = d.rows.map((r: any) => {
    const q = quote(st, r.code);
    if (q && !q.stale && !q.over) { const vol = vols(r.code, q.src); n++; if (q.ts) tss.push(q.ts); if (q.src !== 'Starta Markets') anyFile = true; return { ...r, price: q.price, chg: q.ch, live: true, vol, val: vol === null ? null : q.price * vol }; }
    const fv = vols(r.code, 'file');
    return { ...r, chg: null, live: false, over: !!(q && q.over), vol: fv, val: null };
  });
  if (!n) return d;
  return { ...d, rows, asof: storeStamp(st) || tss.sort()[0] || (st.feed ? st.feed.at : st.file!.fetched_at_utc), src: anyFile ? 'tv' : 'starta', nLive: n }; // the stamp is the app-wide store stamp (storeStamp); the source is TradingView if any live row comes from the file
};
