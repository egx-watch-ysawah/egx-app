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

// One session definition for the whole app (Cairo, Sunday to Thursday), kept as three separate facts because the day has three ends:
// CONTINUOUS_END 14:15 is when trading stops being continuous (the closing auction starts), CLOSE_SETTLED 14:25 is when the day's
// price is fixed (the auction stops at a random moment between 14:23 and 14:25, and from 14:25 every trade executes at that closing
// price), and DAY_END 14:30 is when the trading day is over (trade at the closing price ends). Source: exchange board decision
// 681/2021 and the exchange's own trading-hours table (continuous 10:00-14:15, closing auction 14:15-14:25, trade at the closing
// price 14:25-14:30). Our prices are about 15 minutes late, so the last snapshot is still read until DATA_END 14:50: inSessionNow()
// is that data window and not a session fact, and marketOpenNow() answers only the continuous-trading question.
// The close date of a set of rows: the date held by the most rows, a tie going to the latest. One outlier row cannot move it. Lists, the bar and the ticker all use this one definition.
export const baseCloseDate = (dates: any[]): string => { const cnt: Record<string, number> = {}; dates.forEach(x => { if (typeof x === 'string' && x) cnt[x] = (cnt[x] || 0) + 1; }); let best = ''; Object.keys(cnt).forEach(k => { if (!best || cnt[k] > cnt[best] || (cnt[k] === cnt[best] && k > best)) best = k; }); return best; };
// The close date a set of rows supports: the newest date among the rows that carry a price. A row without a price cannot set a close in
// either direction - it cannot pull the close forward to a date nothing is priced at, and a stale unpriced row cannot drag it back. This
// is the one definition of a list's close date, and it is not the date most rows carry: a majority is not a date, and where most rows are
// stale the mode names a stale date as the close. (The mode, baseCloseDate above, is kept only for the breadth mixing guard in HomePanel.)
export const lastPricedDate = (rows: any[]): string => {
  let best = '';
  (rows || []).forEach((r: any) => {
    const d = r && typeof r.date === 'string' ? r.date : '';
    if (!/^\d{4}-\d{2}-\d{2}$/.test(d) || !(Number(r && r.price) > 0)) return;
    if (d > best) best = d;
  });
  return best;
};
// One rule, one function: a change is measured from the trading session BEFORE the session of the price being displayed. The price
// session is the live snapshot's own date when a snapshot is on screen, and the list's close date when the list's own closes are on
// screen; either way the base is the session before it. Kept as a function so no caller can fix one state and leave the other - on
// 24 Dec 2026 a base resolved from the list close alone printed the wrong session whenever a later snapshot was displayed.
export const changeBase = (priceSession: string): string => (priceSession && /^\d{4}-\d{2}-\d{2}$/.test(priceSession) ? prevTradingDay(priceSession) : '');
export const SESSION_OPEN = 10 * 60, CONTINUOUS_END = 14 * 60 + 15, CLOSE_SETTLED = 14 * 60 + 25, DAY_END = 14 * 60 + 30, DATA_END = 14 * 60 + 50;
// A price's own clock time in Cairo, in minutes of the day. The writer's file stamp says when the file was read; the row's
// own time says when that price was taken, and the two differ by the feed's 15-minute delay.
export const cairoMinOf = (iso: string): number | null => { const t = new Date(iso); if (isNaN(+t)) return null; const p: any = Object.fromEntries(new Intl.DateTimeFormat('en-GB', { timeZone: 'Africa/Cairo', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).formatToParts(t).map(x => [x.type, x.value])); return (+p.hour % 24) * 60 + +p.minute; };
// A price taken before the day settled is not that day's close: it is the last trade the feed had seen. The day settles when the
// closing auction stops, which is a random moment between 14:23 and 14:25, so the boundary is CLOSE_SETTLED 14:25: a print from
// 14:25 to 14:30 executes at the closing price and IS the day, while a print inside the auction (14:15 to 14:25) is only indicative
// and stays a snapshot. One rule for every screen that has to say which of the two it is holding (10 Dec 2026: MLIC's quote was
// 14:29:56, a trade at the closing price, so it was the day's close and the header that called it a snapshot was the wrong surface).
export const predatesClose = (iso: string | null | undefined): boolean => { const m = iso ? cairoMinOf(iso) : null; return m !== null && m < CLOSE_SETTLED; };
const HOL_SET = new Set<string>((HOLS as any).dates || []); // one holiday list: egx_holidays.json, also read by live_prices.py
const pad = (n: number) => String(n).padStart(2, '0');
export const isTradingDay = (y: number, m: number, d: number) => new Date(Date.UTC(y, m - 1, d)).getUTCDay() <= 4 && !HOL_SET.has(y + '-' + pad(m) + '-' + pad(d));
// The trading session before a date, on the same rule (Sunday to Thursday, holidays out). This is the close a day change is measured from when the price is a later session.
export const prevTradingDay = (iso: string): string => { if (!/^\d{4}-\d{2}-\d{2}$/.test(iso)) return ''; const t = new Date(iso + 'T00:00:00Z'); for (let i = 0; i < 12; i++) { t.setUTCDate(t.getUTCDate() - 1); if (isTradingDay(t.getUTCFullYear(), t.getUTCMonth() + 1, t.getUTCDate())) return t.toISOString().slice(0, 10); } return ''; };
const cairoMin = () => { const p: any = Object.fromEntries(new Intl.DateTimeFormat('en-US', { timeZone: 'Africa/Cairo', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).formatToParts(new Date()).map(x => [x.type, x.value])); return { day: isTradingDay(+p.year, +p.month, +p.day), m: +p.hour * 60 + +p.minute }; };
export function inSessionNow(): boolean { const c = cairoMin(); return c.day && c.m >= SESSION_OPEN && c.m <= DATA_END; }
// Which part of the session a Cairo minute is in, so a label can say what is actually happening instead of calling every minute to
// 14:30 "open": continuous trading, then the closing auction, then trade at the closing price, then the data window and after.
export type SessionPhase = 'pre' | 'continuous' | 'auction' | 'tradeAtClose' | 'after';
export const sessionPhase = (m: number): SessionPhase => m < SESSION_OPEN ? 'pre' : m < CONTINUOUS_END ? 'continuous' : m < CLOSE_SETTLED ? 'auction' : m < DAY_END ? 'tradeAtClose' : 'after';
export const phaseAr = (p: SessionPhase): string => p === 'auction' ? 'مزاد الإغلاق' : p === 'tradeAtClose' ? 'التداول بسعر الإقفال' : p === 'continuous' ? 'التداول المستمر' : '';
export function marketPhaseNow(): SessionPhase | 'off' { const c = cairoMin(); return c.day ? sessionPhase(c.m) : 'off'; }
export function marketOpenNow(): boolean { return marketPhaseNow() === 'continuous'; }

// A relative word may only be used when the figure really is the current session's. Both arguments are required on
// purpose: a call site that cannot name the date of the figure it decorates must not compile, rather than silently
// inheriting a guess. 'آخر جلسة' is not a fallback - it asserts a session relationship the page may not have.
const AR_MONTHS = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر'];
export const arDate = (d: string) => {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(d || ''));
  return m ? (+m[3]) + ' ' + AR_MONTHS[+m[2] - 1] + ' ' + m[1] : String(d || '');
};
export const cairoToday = () => new Intl.DateTimeFormat('en-CA', { timeZone: 'Africa/Cairo' }).format(new Date());
const isToday = (figDate: string, sessDate: string) => {
  const f = String(figDate || '').slice(0, 10), x = String(sessDate || '').slice(0, 10);
  return !!f && f === x && x === cairoToday();
};
export const tdA = (figDate: string, sessDate: string) => (isToday(figDate, sessDate) ? 'النهارده' : arDate(figDate));
export const tdW = (figDate: string, sessDate: string) => (isToday(figDate, sessDate) ? 'النهارده' : 'في ' + arDate(figDate));
export const tdP = (figDate: string, sessDate: string) => (isToday(figDate, sessDate) ? 'سعر النهارده' : 'سعر إقفال ' + arDate(figDate));
let lastAt = 0;
export type SourceState = { starta: 'ok' | 'down' | 'off'; tv: 'ok' | 'stale' | 'down' | 'off' };
export let sourceState: SourceState = { starta: 'off', tv: 'off' }; // starta stays 'off': the app no longer calls it
export let fileAt = ''; // stamp of the last live_prices.json read
export let disagree: string[] = []; // one source only, nothing to compare

// Rows from live_prices.json in the feed shape. src 'tv' rows are read by the shared store through the file itself, so this feed only serves the portfolio board and the refresh bar.
// One attempt, with its own timeout. A request that never answers (phone resumed from background, weak network) must not
// keep busy=true forever, so every attempt carries its own abort.
async function fetchOnce(url: string, ms: number): Promise<Response | null> {
  const ac = new AbortController(); const to = setTimeout(() => ac.abort(), ms);
  try { const r = await fetch(url, { cache: 'no-store', signal: ac.signal }); return r.ok ? r : null; } finally { clearTimeout(to); }
}

async function fetchFile(): Promise<{ at: string; rows: Record<string, StartaRow> } | null> {
  // Three attempts before this gives up. On 14 Dec 2026 the home page died on ONE 8-second attempt with a DOMException and
  // sat on «بيتحمّل...», so a slow or flaky connection got a page that gave up instead of one that retried.
  // The first attempt is cache-busted; the retries drop the busting parameter on purpose, so a copy the CDN already holds
  // can be served — an older file that prints its own fetched_at is better than nothing. 8 s, then 4 s, then 4 s.
  const tries: [string, number][] = [[LIVE_PRICES_URL + '?t=' + Date.now(), 8000], [LIVE_PRICES_URL, 4000], [LIVE_PRICES_URL, 4000]];
  for (let i = 0; i < tries.length; i++) {
    try {
      const r = await fetchOnce(tries[i][0], tries[i][1]);
      if (!r) continue;
      const j = await r.json();
      if (!j || !j.prices || typeof j.fetched_at_utc !== 'string') continue;   // a bad body is a failed attempt, not a failed file
      const t0 = Date.parse(j.fetched_at_utc); if (!Number.isFinite(t0)) continue;
      const stale = (Date.now() - t0) / 60000 > FILE_STALE_MIN;
      const rows: Record<string, StartaRow> = {};
      for (const k of Object.keys(j.prices)) {
        const x = j.prices[k]; if (!x || !(x.price > 0) || x.has_ref === false || !(x.prev > 0) || !Number.isFinite(x.chg)) continue;
        if (j.held_back && j.held_back[k]) continue;
        rows[k] = { price: x.price, prev: x.prev, chg: x.chg, vol: Number.isFinite(x.volume) ? x.volume : 0, at: j.fetched_at_utc, stale, src: 'tv', got: Date.now() };
      }
      if (Object.keys(rows).length > 20) return { at: j.fetched_at_utc, rows };
    } catch { /* this attempt failed: try the next one */ }
  }
  return null;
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
