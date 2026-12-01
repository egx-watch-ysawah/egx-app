import { useEffect, useState } from 'react';
import { inSessionNow } from './feed';
import { tvRef, useTvFile } from './tvclose';
// live_prices.json {source, note, fetched_at_utc, count, missing[], prices:{CODE:{price, chg, chg_abs, prev, volume}}}. TradingView, delayed 15 min, single source.
export const LIVE_PRICES_URL = 'https://raw.githubusercontent.com/egx-watch-ysawah/egx-app/main/live_prices.json';
// Pilot: the live stock-page block shows only for these codes. Widen this one list to roll out to all stocks.
export const LIVE_PRICE_CODES: string[] = ['ORHD'];
// Rollout gate: false = pilot (ORHD only). true = every stock page and the portfolio fallback use live_prices.json. One flag for the release engineer.
export const LIVE_PRICE_ALL = true;
export const isLiveCode = (k: string) => LIVE_PRICE_ALL || LIVE_PRICE_CODES.includes(String(k).toUpperCase());
export const STALE_MIN = 20; // a direct feed stamp older than this is stale
export const FILE_STALE_MIN = 30; // file-based live sources (live_prices.json, signals files): the writer's stamp is the feed stamp, already up to 15 min old
export const HOLD_OLD_CLOSE = ['ARCC', 'CIEB', 'ISPH', 'OBRI', 'TAQA']; // prev-close mismatch under investigation: stay on the last close until cleared
export type LivePx = { price: number; chg: number; chg_abs: number; prev: number; volume: number; has_ref?: boolean; last_trade?: boolean; ref_src?: string; ref_date?: string }; // has_ref === false: the writer has no official close for this code, so price only (no change, no arrow)
export type LiveFile = { fetched_at_utc: string; source?: string; prices: Record<string, LivePx>; held_back?: Record<string, string> } | null;
import { getIndex } from './sharedidx';
import { loadStoreIndex, refFromStoreIndex } from './storeindex';
let cur: LiveFile = null; let lastAt = 0; let busy = false; const subs = new Set<(f: LiveFile) => void>(); let timer: any = null;
// Last-session close for stocks that are not in the bundled data: idx/index.json rows {code, close, date}. Used only as the day-change reference and the sanity check.
export const IDXREF: Record<string, [number, string]> = {}; let refTried = 0;
async function loadRef() {
  if (Object.keys(IDXREF).length || Date.now() - refTried < 60000) return; refTried = Date.now();
  try { const j = await getIndex(); if (!j) return; for (const x of (j && Array.isArray(j.rows) ? j.rows : [])) if (x && x.code && x.close > 0 && /^\d{4}-\d{2}-\d{2}$/.test(String(x.date || ''))) IDXREF[String(x.code)] = [x.close, String(x.date)]; } catch { /* no reference: those rows stay hidden */ }
  try { const si = await loadStoreIndex(); const r = refFromStoreIndex(si, new Date().toLocaleDateString('en-CA', { timeZone: 'Africa/Cairo' })); Object.keys(r).forEach(k => { IDXREF[k] = r[k]; }); } catch { /* the idx reference stays */ }
}
async function load() {
  if (busy || Date.now() - lastAt < 4000) return; busy = true; lastAt = Date.now(); await loadRef();
  try { const ac = new AbortController(); const to = setTimeout(() => ac.abort(), 8000); let r: Response; try { r = await fetch(LIVE_PRICES_URL + '?t=' + Date.now(), { cache: 'no-store', signal: ac.signal }); } finally { clearTimeout(to); } if (r.ok) { const j = await r.json(); if (j && j.prices && typeof j.fetched_at_utc === 'string') { cur = j; subs.forEach(f => f(cur)); } } } catch { /* keep the last good file */ }
  busy = false;
}
export function useLivePrices(): LiveFile {
  useTvFile(); // loads tv_close_rows.json for the shared base rule
  const [f, setF] = useState<LiveFile>(cur);
  useEffect(() => { subs.add(setF); load(); if (!timer) timer = setInterval(() => { if (document.visibilityState === 'visible' && inSessionNow()) load(); }, 60000); setF(cur); return () => { subs.delete(setF); }; }, []);
  return f;
}
// A list row whose day move is over the trading limit, or that the writer holds back for a move over 10.5%, shows no price and no change.
export const wildRow = (f: LiveFile, code: string, chg: number | null | undefined) => Math.abs(chg || 0) > 10.5 || !!(f && f.held_back && f.held_back[code] === 'chg_over_10.5');
export const ageMin = (iso: string) => { const t = Date.parse(iso); return isNaN(t) ? Infinity : (Date.now() - t) / 60000; };
// A usable live row: in session, listed, not held back, numbers valid. lastClose is the shipped close; a prev that is far from it means the feed and our close disagree, so keep the old close.
export function liveRow(f: LiveFile, k: string, lastClose?: number): { r: LivePx; stale: boolean } | null {
  if (!f || !inSessionNow() || HOLD_OLD_CLOSE.includes(k)) return null; if (f.held_back && f.held_back[k]) return null; const r = f.prices[k];
  if (!r || !(r.price > 0)) return null;
  if (typeof (r as any).date === 'string' && (r as any).date < new Date().toLocaleDateString('en-CA', { timeZone: 'Africa/Cairo' })) return null; // a row dated before today is a past close, never a live price
  if (r.has_ref !== false && (!(r.prev > 0) || !Number.isFinite(r.chg) || !Number.isFinite(r.chg_abs))) return null;
  const tb = r.ref_src === 'tv' ? tvRef(k, null) : null; // prev is the TradingView close: compare it with that close, not the shipped Starta one
  if (r.has_ref !== false && lastClose && lastClose > 0 && !(tb && Math.abs(r.prev / tb.close - 1) <= 0.005) && Math.abs(r.prev / lastClose - 1) > 0.005) return null;
  return { r, stale: ageMin(f.fetched_at_utc) > FILE_STALE_MIN };
}
