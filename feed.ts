import { useEffect, useState } from 'react';
import HOLS from './egx_holidays.json';
// The app's live rows come from our own shared file live_prices.json (TradingView, delayed 15 min). No direct call to any market site from the browser.
export type StartaRow = { price: number; prev: number; chg: number; vol: number; at: string; stale: boolean; src?: 'starta' | 'tv'; hi?: number; lo?: number; got?: number };
export type StartaFeed = { at: string; rows: Record<string, StartaRow> } | null;
import { LIVE_PRICES_URL, FILE_STALE_MIN } from './livepx';
let feed: StartaFeed = null;
const subs = new Set<(f: StartaFeed) => void>();
let timer: any = null;
let busy = false;

// One session definition for the whole app (Cairo, Sunday to Thursday). The exchange session is 10:00 to 14:30 (continuous trading to 14:15, closing auction to 14:30).
// Our prices are about 15 minutes late, so the last snapshot is still read until 14:50: inSessionNow() is that data window; marketOpenNow() is the exchange session for labels.
// The close date of a set of rows: the date held by the most rows, a tie going to the latest. One outlier row cannot move it. Lists, the bar and the ticker all use this one definition.
export const baseCloseDate = (dates: any[]): string => { const cnt: Record<string, number> = {}; dates.forEach(x => { if (typeof x === 'string' && x) cnt[x] = (cnt[x] || 0) + 1; }); let best = ''; Object.keys(cnt).forEach(k => { if (!best || cnt[k] > cnt[best] || (cnt[k] === cnt[best] && k > best)) best = k; }); return best; };
export const SESSION_OPEN = 10 * 60, SESSION_CLOSE = 14 * 60 + 30, SNAPSHOT_END = 14 * 60 + 50;
// A price's own clock time in Cairo, in minutes of the day. The writer's file stamp says when the file was read; the row's
// own time says when that price was taken, and the two differ by the feed's 15-minute delay.
export const cairoMinOf = (iso: string): number | null => { const t = new Date(iso); if (isNaN(+t)) return null; const p: any = Object.fromEntries(new Intl.DateTimeFormat('en-GB', { timeZone: 'Africa/Cairo', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).formatToParts(t).map(x => [x.type, x.value])); return (+p.hour % 24) * 60 + +p.minute; };
// A delayed snapshot taken before the session close is not that session's close: it is the last trade the feed had seen.
// One rule for every screen that has to say which of the two it is holding (10 Dec 2026: MLIC's quote was 14:29:56, its
// file was stamped 14:43, and the decision card called that price the close of 10 December).
export const predatesClose = (iso: string | null | undefined): boolean => { const m = iso ? cairoMinOf(iso) : null; return m !== null && m < SESSION_CLOSE; };
const HOL_SET = new Set<string>((HOLS as any).dates || []); // one holiday list: egx_holidays.json, also read by live_prices.py
const pad = (n: number) => String(n).padStart(2, '0');
export const isTradingDay = (y: number, m: number, d: number) => new Date(Date.UTC(y, m - 1, d)).getUTCDay() <= 4 && !HOL_SET.has(y + '-' + pad(m) + '-' + pad(d));
// The trading session before a date, on the same rule (Sunday to Thursday, holidays out). This is the close a day change is measured from when the price is a later session.
export const prevTradingDay = (iso: string): string => { if (!/^\d{4}-\d{2}-\d{2}$/.test(iso)) return ''; const t = new Date(iso + 'T00:00:00Z'); for (let i = 0; i < 12; i++) { t.setUTCDate(t.getUTCDate() - 1); if (isTradingDay(t.getUTCFullYear(), t.getUTCMonth() + 1, t.getUTCDate())) return t.toISOString().slice(0, 10); } return ''; };
const cairoMin = () => { const p: any = Object.fromEntries(new Intl.DateTimeFormat('en-US', { timeZone: 'Africa/Cairo', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).formatToParts(new Date()).map(x => [x.type, x.value])); return { day: isTradingDay(+p.year, +p.month, +p.day), m: +p.hour * 60 + +p.minute }; };
export function inSessionNow(): boolean { const c = cairoMin(); return c.day && c.m >= SESSION_OPEN && c.m <= SNAPSHOT_END; }
export function marketOpenNow(): boolean { const c = cairoMin(); return c.day && c.m >= SESSION_OPEN && c.m < SESSION_CLOSE; }

// Wording helper: "today" only while the market is in session, otherwise the last session.
export const tdA = () => (inSessionNow() ? 'النهارده' : 'آخر جلسة');
export const tdW = () => (inSessionNow() ? 'النهارده' : 'في آخر جلسة');
export const tdP = () => (inSessionNow() ? 'سعر النهارده' : 'سعر آخر جلسة');

let lastAt = 0;
export type SourceState = { starta: 'ok' | 'down' | 'off'; tv: 'ok' | 'stale' | 'down' | 'off' };
export let sourceState: SourceState = { starta: 'off', tv: 'off' }; // starta stays 'off': the app no longer calls it
export let fileAt = ''; // stamp of the last live_prices.json read
export let disagree: string[] = []; // one source only, nothing to compare

// Rows from live_prices.json in the feed shape. src 'tv' rows are read by the shared store through the file itself, so this feed only serves the portfolio board and the refresh bar.
async function fetchFile(): Promise<{ at: string; rows: Record<string, StartaRow> } | null> {
  try {
    const ac = new AbortController(); const to = setTimeout(() => ac.abort(), 8000); // a request that never answers (phone resumed from background, weak network) must not keep busy=true forever
    let r: Response; try { r = await fetch(LIVE_PRICES_URL + '?t=' + Date.now(), { cache: 'no-store', signal: ac.signal }); } finally { clearTimeout(to); }
    if (!r.ok) return null;
    const j = await r.json();
    if (!j || !j.prices || typeof j.fetched_at_utc !== 'string') return null;
    const t0 = Date.parse(j.fetched_at_utc); if (!Number.isFinite(t0)) return null;
    const stale = (Date.now() - t0) / 60000 > FILE_STALE_MIN;
    const rows: Record<string, StartaRow> = {};
    for (const k of Object.keys(j.prices)) {
      const x = j.prices[k]; if (!x || !(x.price > 0) || x.has_ref === false || !(x.prev > 0) || !Number.isFinite(x.chg)) continue;
      if (j.held_back && j.held_back[k]) continue;
      rows[k] = { price: x.price, prev: x.prev, chg: x.chg, vol: Number.isFinite(x.volume) ? x.volume : 0, at: j.fetched_at_utc, stale, src: 'tv', got: Date.now() };
    }
    return Object.keys(rows).length > 20 ? { at: j.fetched_at_utc, rows } : null;
  } catch { return null; }
}

export async function loadStarta(force = false): Promise<StartaFeed> {
  if (busy) return feed;
  if (!force && Date.now() - lastAt < 4000) return feed;
  busy = true; lastAt = Date.now();
  try {
    const f = await fetchFile();
    sourceState = { starta: 'off', tv: !f ? 'down' : Object.values(f.rows).some(x => x.stale) ? 'stale' : 'ok' };
    if (f) { feed = f; fileAt = f.at; subs.forEach(fn => fn(feed)); }
  } catch { /* keep the last good data */ }
  busy = false;
  return feed;
}

export const getFeed = () => feed;

function start() {
  if (timer) return;
  loadStarta();
  timer = setInterval(() => { if (document.visibilityState === 'visible' && inSessionNow()) loadStarta(); }, 60000);
  document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible') loadStarta(); });
}

export function useStarta(): StartaFeed {
  const [f, setF] = useState<StartaFeed>(feed);
  useEffect(() => { subs.add(setF); start(); setF(feed); return () => { subs.delete(setF); }; }, []);
  return f;
}
