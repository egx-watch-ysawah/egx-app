// One shared live-price layer. Every screen reads prices through here, so one stock has one number on every screen.
// Rule per stock (quoteFor): a fresh Starta row that passes the reference check, else the live_prices.json row, else nothing.
// The two sources are fetched by one loop each (feed.ts, livepx.ts); both are shared singletons, so one fetch serves all screens.
import { useEffect, useState } from 'react';
import { useStarta, inSessionNow, baseCloseDate, isTradingDay, CLOSE_SETTLED, predatesClose } from './feed';
import { useLivePrices } from './livepx';
import { quoteFor, LiveQ } from './ui2026/LivePrice';
import { tvRef } from './tvclose';
export type { LiveQ };
export type LiveStore = { feed: ReturnType<typeof useStarta>; file: ReturnType<typeof useLivePrices> };
export function useLiveStore(): LiveStore { const feed = useStarta(); const file = useLivePrices(); return { feed, file }; }
export const quote = (s: LiveStore, k: string): LiveQ | null => quoteFor(s.feed, s.file, k);
// First read: wait until both price sources have answered (or 10.5 s since the app started), so the first state is the same as every later state and no early close-based read flashes before the snapshot.
const T0 = Date.now(); const READY_MS = 10500;
export function useStoreReady(): boolean {
  const s = useLiveStore(); const [, tick] = useState(0);
  const done = (!!s.file && !!s.feed) || Date.now() - T0 >= READY_MS;
  useEffect(() => { if (done) return; const t = setTimeout(() => tick(x => x + 1), Math.max(50, READY_MS - (Date.now() - T0) + 50)); return () => clearTimeout(t); }, [done]);
  return done;
}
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
// Market closed: the last snapshot (dated after the list's shipped close) gives the price; the change is that price against the shipped close price of the same row. Used only when the snapshot's own previous close matches the shipped close (within 0.5%), so the base is checked, not assumed.
export const cairoYMD = (iso: string) => { const t = new Date(iso); if (isNaN(+t)) return null; const p: any = Object.fromEntries(new Intl.DateTimeFormat('en-GB', { timeZone: 'Africa/Cairo', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).formatToParts(t).map(z => [z.type, z.value])); return { d: p.year + '-' + p.month + '-' + p.day, y: +p.year, mo: +p.month, da: +p.day, m: +p.hour * 60 + +p.minute }; };
// at: the price's own time (the row's stamp), which is the one a reader needs to tell a close from a snapshot. ts: the
// writer's stamp. preClose: the price was taken before the session close, so it is not that session's close.
export type ClosedSnap = { price: number; ch: number; ts: string; at: string; preClose: boolean; src: string; vol: number | null };
export const closedSnap = (s: LiveStore, code: string, base: number, baseDate: string): ClosedSnap | 'over' | null => {
  if (!s || !(base > 0) || !baseDate || inSessionNow()) return null;
  const fr = s.feed && s.feed.rows[code]; let c: { price: number; prev: number; ts: string; at: string; src: string; vol: number | null } | null = null;
  // The price's own time comes from the file row whatever branch prices it: the feed row carries the writer's stamp, not a quote time.
  const frFile = s.file && !(s.file.held_back && s.file.held_back[code]) ? s.file.prices[code] : null;
  const ownAt = frFile && Number((frFile as any).ut) > 0 ? new Date(Number((frFile as any).ut) * 1000).toISOString() : '';
  if (fr && fr.src !== 'tv' && fr.price > 0 && fr.prev > 0 && fr.at) c = { price: fr.price, prev: fr.prev, ts: fr.at, at: ownAt || fr.at, src: 'Starta Markets', vol: Number.isFinite(fr.vol) ? fr.vol : null };
  else if (s.file && !(s.file.held_back && s.file.held_back[code])) { const r = s.file.prices[code]; const ut = Number((r as any) && (r as any).ut); const at = ownAt || (Number.isFinite(ut) && ut > 0 ? new Date(ut * 1000).toISOString() : s.file.fetched_at_utc); if (r && r.price > 0 && r.prev > 0 && r.has_ref !== false) c = { price: r.price, prev: r.prev, ts: s.file.fetched_at_utc, at, src: 'TradingView', vol: Number.isFinite(r.volume) ? r.volume : null }; }
  if (!c) return null;
  const t = cairoYMD(c.ts); if (!t || t.d <= baseDate || !isTradingDay(t.y, t.mo, t.da) || t.m < CLOSE_SETTLED) return null; // dated after the close, a trading day, stamped at or after the day settled (14:25); an older stamp falls back to the shipped close
  if (Math.abs(c.prev / base - 1) > 0.005) return null; // its previous close is not our shipped close: no honest base
  const pr = (v: number) => +(v >= 1 ? v.toFixed(2) : v.toFixed(3)); // the percent is computed from the prices as printed (same decimals as the rows), so price and percent always agree
  const price = pr(c.price), ch = 100 * (price / pr(base) - 1); if (Math.abs(ch) > 20.5) return 'over'; // the exchange's band, not 10.5: the same cap the rows and the rankings use
  return { price, ch, ts: c.ts, at: c.at, preClose: predatesClose(c.at), src: c.src, vol: c.vol };
};
const overlayClosed = (d: any, st: LiveStore) => {
  const LD = baseCloseDate(d.rows.filter((r: any) => r.code !== 'VLMR').map((r: any) => r.date)); if (!LD) return d;
  let n = 0; const tss: string[] = []; let anyFile = false;
  const rows = d.rows.map((r: any) => {
    if (r.date !== LD || r.single_source === true || !(r.price > 0)) return r;
    const tb = tvRef(r.code, LD); const q = (tb ? closedSnap(st, r.code, tb.close, tb.date) : null) || closedSnap(st, r.code, r.price, LD); if (!q) return r; // a TradingView close newer than the shipped one is the base first
    if (q === 'over') return { ...r, over: true, live: false };
    n++; tss.push(q.at); if (q.src !== 'Starta Markets') anyFile = true; // the price's own time, not the writer's stamp: the row's time is what the price is
    return { ...r, price: q.price, chg: q.ch, live: true, snap: true, ssrc: q.src, sts: q.at, snapPre: q.preClose, vol: q.vol, val: q.vol === null ? null : q.price * q.vol };
  });
  if (!n) return d;
  tss.sort();
  return { ...d, rows, asof: tss[0], tsMixed: new Set(tss.map(x => x.slice(0, 16))).size > 1, src: anyFile ? 'tv' : 'starta', nLive: n, snap: true }; // asof = the OLDEST snapshot time
};
export const overlayRows = (d: any, st: LiveStore) => {
  if (d && Array.isArray(d.rows) && st && (st.feed || st.file) && !inSessionNow()) return overlayClosed(d, st);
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
