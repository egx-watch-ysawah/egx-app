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
export const HOLD_OLD_CLOSE: string[] = []; // same list as live_common.py (empty since 3 Dec 2026)
export type LivePx = { price: number; chg?: number; chg_abs?: number; prev: number; volume: number; has_ref?: boolean; last_trade?: boolean; may_be_prev_session?: boolean; ref_src?: string; ref_date?: string }; // may_be_prev_session: price and volume both equal the previous session's bar, so the price is kept and no change is printed // has_ref === false: the writer has no official close for this code, so price only (no change, no arrow)
// settled === false: the capture was taken before the 15:30 Cairo settlement, so its prices are the last trade before the
// close and not the close (the writer marks it; PriceStale prints it). Absent on files written before 25 December 2026.
export type LiveFile = { fetched_at_utc: string; source?: string; session_date?: string; note?: string; settled?: boolean; settlement_rule?: string; prices: Record<string, LivePx>; held_back?: Record<string, string> } | null;
import { getIndex } from './sharedidx';
import { loadStoreIndex, refFromStoreIndex } from './storeindex';
let cur: LiveFile = null; let lastAt = 0; let busy = false; const subs = new Set<(f: LiveFile) => void>(); let timer: any = null;
// The loader's own health, so the page can stop claiming it is still working. fails counts consecutive failures;
// lastOkAt is when a good file last landed, which is the only honest way to say how old what the reader sees is.
let fails = 0; let lastOkAt = 0; let lastStamp = ''; let stalled = false; const healthSubs = new Set<() => void>(); const notifyHealth = () => healthSubs.forEach(f => f());
export const FEED_FAIL_LIMIT = 3; // after this many failures in a row the page says so instead of spinning
// One whole attempt gets this long, reference fetch and prices fetch alike. A request that never settles is the
// worst case for a reader: without a deadline the page keeps claiming it is loading and never says anything.
export const FEED_TIMEOUT_MS = 8000;
// Last-session close for stocks that are not in the bundled data: idx/index.json rows {code, close, date}. Used only as the day-change reference and the sanity check.
export const IDXREF: Record<string, [number, string]> = {}; let refTried = 0;
async function loadRef() {
  if (Object.keys(IDXREF).length || Date.now() - refTried < 60000) return; refTried = Date.now();
  try { const j = await getIndex(); if (!j) return; for (const x of (j && Array.isArray(j.rows) ? j.rows : [])) if (x && x.code && x.close > 0 && /^\d{4}-\d{2}-\d{2}$/.test(String(x.date || ''))) IDXREF[String(x.code)] = [x.close, String(x.date)]; } catch { /* no reference: those rows stay hidden */ }
  try { const si = await loadStoreIndex(); const r = refFromStoreIndex(si, new Date().toLocaleDateString('en-CA', { timeZone: 'Africa/Cairo' })); Object.keys(r).forEach(k => { IDXREF[k] = r[k]; }); } catch { /* the idx reference stays */ }
}
async function load() {
  if (busy || Date.now() - lastAt < 4000) return;
  busy = true; lastAt = Date.now();
  // The latch clears in finally, whatever happens: a throw before it used to leave busy true for the rest of the
  // session, so every retry returned immediately and the page sat on its spinner without ever trying again.
  let timedOut = false;
  try {
    // The reference fetch is best effort, so a stall there cannot hold the prices attempt hostage: past the
    // deadline the prices fetch runs anyway and the reference fills in later if it lands.
    await Promise.race([loadRef().catch(() => {}), new Promise(res => setTimeout(res, FEED_TIMEOUT_MS))]);
    const ac = new AbortController(); const to = setTimeout(() => { timedOut = true; ac.abort(); }, FEED_TIMEOUT_MS);
    let r: Response;
    try { r = await fetch(LIVE_PRICES_URL + '?t=' + Date.now(), { cache: 'no-store', signal: ac.signal }); } finally { clearTimeout(to); }
    if (!r.ok) throw new Error('live_prices.json answered ' + r.status);
    const j = await r.json();
    if (!(j && j.prices && typeof j.fetched_at_utc === 'string')) throw new Error('live_prices.json has no prices block');
    cur = j; lastOkAt = Date.now(); lastStamp = String(j.fetched_at_utc || '');
    if (fails || stalled) { fails = 0; stalled = false; notifyHealth(); }
    subs.forEach(f => f(cur));
  } catch (e) {
    fails++; if (timedOut) stalled = true;
    // logged, not swallowed: the console is the only place a silent retry loop shows its work
    console.warn('[live_prices] load failed (' + fails + ' in a row' + (timedOut ? ', no answer in ' + FEED_TIMEOUT_MS + 'ms' : '') + ')', e);
    notifyHealth();
  } finally { busy = false; }
}
// Health as the page sees it: how many loads failed in a row, and when a good file last landed.
// The last read time we could actually parse, for a surface that has to say since when it cannot read one. A plain
// getter rather than the hook: the sentence that needs it is built inside a render, not at the top of a component,
// and a hook called from a branch is a hook-order crash waiting for the second render.
export const lastGoodStamp = (): string => lastStamp;
export function useFeedHealth(): { fails: number; lastOkAt: number; lastStamp: string; stalled: boolean } {
  const [, tick] = useState(0);
  useEffect(() => { const f = () => tick(x => x + 1); healthSubs.add(f); return () => { healthSubs.delete(f); }; }, []);
  return { fails, lastOkAt, lastStamp, stalled };
}
export function useLivePrices(): LiveFile {
  useTvFile(); // loads tv_close_rows.json for the shared base rule
  const [f, setF] = useState<LiveFile>(cur);
  useEffect(() => { subs.add(setF); load(); if (!timer) timer = setInterval(() => { if (document.visibilityState === 'visible' && inSessionNow()) load(); }, 60000); setF(cur); return () => { subs.delete(setF); }; }, []);
  return f;
}
// A list row whose day move is over the exchange's band, or that the writer holds back for a move beyond it with no candle to check,
// shows no price and no change. The band is 20%, not the 10.5% this carried: our own history has 1,248 days above 10.5% (QA 10 Dec 2026).
export const wildRow = (f: LiveFile, code: string, chg: number | null | undefined) => Math.abs(chg || 0) > 20.5 || !!(f && f.held_back && String(f.held_back[code] || '').indexOf('chg_over_') === 0);
// The three ranking tabs rank every app stock from live_prices.json, not only the list the page was opened on.
// Out of all three tabs: the writer's rejected and prev_mismatch codes, and every held_back row (old close, no volume today, dormant, over the cap).
// The band cap is the same one the rows already use: a move above it keeps its price and drops its %.
export type RankRow = { code: string; chg: number | null; val: number | null; vol: number | null; price: number; date?: string; base?: any };
export function rankMarket(f: LiveFile, sort: 'val' | 'up' | 'down', base: Record<string, any> = {}): RankRow[] {
  if (!f || !f.prices) return [];
  const off = new Set<string>([...((f as any).rejected || []), ...((f as any).prev_mismatch || []), ...Object.keys((f as any).held_back || {})].map((c: any) => String(c).toUpperCase()));
  const out: RankRow[] = [];
  Object.keys(f.prices).forEach(code => {
    if (off.has(code)) return;
    const x: any = (f.prices as any)[code]; if (!(x && x.price > 0)) return;
    const raw = x.has_ref === false || !Number.isFinite(x.chg) ? null : x.chg;
    const chg = raw != null && Math.abs(raw) > 20.5 ? null : raw;
    const vol = Number.isFinite(x.volume) && x.volume > 0 ? x.volume : null;
    out.push({ code, chg, vol, val: vol != null ? x.price * vol : null, price: x.price, date: x.date, base: base[code] });
  });
  return out.filter(r => sort === 'val' ? r.val != null : r.chg != null).sort((a, b) => sort === 'val' ? (b.val as number) - (a.val as number) : sort === 'up' ? (b.chg as number) - (a.chg as number) : (a.chg as number) - (b.chg as number));
}
// The three ranking tabs drop the writer's rejected, prev_mismatch and held_back rows. A reader who sees a percentage on
// a stock page and no row in the ranking reads that as a fault, so the page names the codes it left out and the class of
// reason - the same treatment the withheld bands got. The words are the app's own, never the writer's English reason
// strings, because those name a formula and this line names a fact about the row (main, 22 December 2026, option 3).
const OUT_WHY: Record<string, string> = {
  prev_mismatch: 'إقفال المصدر اللي قبله مختلف عن الإقفال المرجعي عندنا',
  rejected: 'السعر بعيد عن الإقفال المرجعي أكتر من الحد',
  study_close_too_old: 'إقفاله أقدم من الجلسة اللي بنحسب عليها',
  no_volume_today: 'مفيش تداول عليه النهاردة',
  dormant: 'مش بيتداول',
  over_cap: 'حركته فوق حد التداول',
};
export function outOfRanking(f: LiveFile): { code: string; why: string }[] {
  const out: { code: string; why: string }[] = [];
  // f IS NULL UNTIL live_prices.json ARRIVES (main, 24 December 2026). LiveFile is `... | null`, and this function read
  // f.held_back without asking - so on a cold load, when the first paint happens before the file lands, it threw
  // "Cannot read properties of null (reading 'held_back')", React unmounted the tree, and the page stayed blank for the
  // life of the tab. Every other reader of held_back in this file guards f first; this one did not.
  if (!f) return out;
  const up = (c: any) => String(c || '').toUpperCase();
  const hb = (f as any).held_back || {};
  ((f as any).prev_mismatch || []).forEach((c: any) => out.push({ code: up(c), why: OUT_WHY.prev_mismatch }));
  ((f as any).rejected || []).forEach((c: any) => out.push({ code: up(c), why: OUT_WHY.rejected }));
  Object.keys(hb).forEach(c => {
    const k = String(hb[c] || '');
    out.push({ code: up(c), why: OUT_WHY[k] || (k.indexOf('chg_over_') === 0 ? OUT_WHY.over_cap : 'متوقف') });
  });
  return out;
}
// One line, grouped by reason, so twelve missing codes cost four clauses instead of twelve lines.
export function outOfRankingAr(f: LiveFile): string {
  const g: Record<string, string[]> = {};
  outOfRanking(f).forEach(x => { (g[x.why] = g[x.why] || []).push(x.code); });
  const parts = Object.keys(g).map(w => g[w].join('، ') + ' — ' + w);
  return parts.length ? 'مش في الترتيب: ' + parts.join(' · ') + '.' : '';
}

// The one line under the three ranking tabs: the ranking covers every app stock. The count is the universe's own total, never a literal.
// Wording approved by Youssef (3 Dec 2026).
// A member of the list with no live row today stays on the page: its last close, the close date, and no % change (chg null).
export function staleMembers(baseRows: any[], rankedCodes: Set<string>, which: string): any[] {
  return (baseRows || []).filter((r: any) => r && r.code !== 'VLMR' && Array.isArray(r.lists) && r.lists.includes(which) && !rankedCodes.has(r.code) && ((r.close > 0) || (r.price > 0)) && /^\d{4}-\d{2}-\d{2}$/.test(String(r.date || '')))
    .map((r: any) => ({ ...r, live: false, chg: null, price: r.close > 0 ? r.close : r.price, val: null, vol: null, staleClose: String(r.date).slice(0, 10) }));
}
export const scopeAr = (n?: number) => 'الترتيب على كل أسهم التطبيق' + (n && n > 0 ? ' (' + n + ' سهم)' : '') + '، مش على القايمة دي لوحدها.';
// The writer's own held_by_reason buckets in words, so the held-back codes are a number the reader can see, not something explained elsewhere.
const HELD_AR: Record<string, string> = {
  'chg_over_20.5': 'حركته فوق حد التداول',
  'chg_over_10.5': 'حركته فوق حد التداول',
  study_close_too_old: 'إقفال دراستهم قديم',
  stale_feed: 'مصدر سعرهم متأخر',
  old_close: 'إقفاله قديم',
  no_volume: 'مفيش تداول عليه النهاردة',
  no_volume_today: 'مفيش تداول عليه النهاردة', // ELNA 9 Dec: no trade today, which is not a feed problem
  dormant: 'مش بيتداول',
};
export function heldByReason(f: LiveFile): { held: number; reasons: { n: number; why: string }[] } | null {
  if (!f) return null;
  const hb: any = (f as any).held_by_reason || {};
  const reasons = Object.keys(hb).filter(k => Number(hb[k]) > 0 && !!HELD_AR[k]).map(k => ({ n: Number(hb[k]), why: HELD_AR[k] })); // an unknown bucket drops out of the sentence instead of becoming 'سبب تاني'
  const held = reasons.reduce((a, r) => a + r.n, 0);
  return held > 0 ? { held, reasons } : null;
}
export const reasonsAr = (rs: { n: number; why: string }[]) => rs.map((r, i) => (i ? '، و' : '') + (r.n === 1 ? 'سهم واحد ' : r.n + ' ') + r.why).join('');
// The same breakdown for a page counting its own list: only when the buckets add up to the number that page is showing.
export function heldTailAr(f: LiveFile, n: number): string {
  // the same union the market line reads: a page showing n rows without a price gets the same reasons, and the same
  // admission when a reason is missing, instead of falling silent because the held_back buckets do not add up to n.
  return noPriceWhyTailAr(f, n);
}
// EVERY CODE WITHOUT A PRICE HAS A REASON SOMEWHERE, SO THE SENTENCE MUST PRINT IT (main, 1 January 2027). The tail
// used to appear only when the held_back buckets added up to the whole shortfall. On 1 January 2027 they did not: six
// held back (three study_close_too_old, three no_volume_today), two rejected by the price sanity guard (ELEC -35.9% and
// RUBX -47.3% from the reference close) and one the source had no row for (AIH). The reader was told "9 stocks have no
// price" and given no reason at all, so the explanation disappeared exactly when it was incomplete. The writer records
// all three kinds; this reads all three, and says how many carry no recorded reason instead of dropping the tail.
export function noPriceWhyTailAr(f: LiveFile, held: number): string {
  if (!f || held <= 0) return '';
  const parts: string[] = [];
  let covered = 0;
  const hb = heldByReason(f);
  if (hb) { parts.push(reasonsAr(hb.reasons)); covered += hb.held; }
  const rejected = ((f as any).rejected || []).length;
  if (rejected) { parts.push(rejected === 1 ? 'سهم واحد رفضه فحص السعر' : rejected + ' سهم رفضهم فحص السعر'); covered += rejected; }
  const missing = ((f as any).missing || []).length;
  if (missing) { parts.push(missing === 1 ? 'سهم واحد مفيش له صف عند المصدر' : missing + ' سهم مفيش لهم صف عند المصدر'); covered += missing; }
  const rest = Math.max(0, held - covered);
  if (rest) parts.push(rest === 1 ? 'سهم واحد مفيش سبب مسجل له' : rest + ' سهم مفيش سبب مسجل لهم');
  return parts.length ? ': ' + parts.join('، و') : '';
}

// One sentence for the whole market: the total, how many carry a price today, and the rest by reason. The total comes from universe.json and the count from the live file, never a literal.
// Youssef holds the total as one number he can trust, so the two are always printed together (9 Dec 2026).
export function marketCountAr(f: LiveFile, total?: number): string {
  if (!f || !f.prices || !total || total <= 0) return '';
  const live = Object.keys(f.prices).filter(c => { const x: any = (f.prices as any)[c]; return x && x.price > 0; }).length;
  if (!(live > 0)) return '';
  const held = Math.max(0, total - live);
  const why = noPriceWhyTailAr(f, held);
  return 'الأسعار على ' + live + ' سهم من ' + total + (held > 0 ? '، و' + held + ' سهم مفيش ليهم سعر دلوقتي' + why : '') + '.';
}

// The same count as marketCountAr, but said about the price file rather than about the page, for the note where the
// filters are explained. Naming the file keeps it from being read as a second figure for what the rows show.
export function priceFileCountAr(f: LiveFile, total?: number): string {
  if (!f || !f.prices || !total || total <= 0) return '';
  const live = Object.keys(f.prices).filter(c => { const x: any = (f.prices as any)[c]; return x && x.price > 0; }).length;
  if (!(live > 0)) return '';
  const held = Math.max(0, total - live);
  const why = noPriceWhyTailAr(f, held);
  return 'في ملف الأسعار: ' + live + ' من ' + total + ' سهم عليهم سعر' + (held > 0 ? '، و' + held + ' من غير سعر' + why : '') + '.';
}

// Why one stock has no price on the page, in that stock's own words. The price writer is the only authority for it: a study
// file's "price not ready" describes the study, not the row, and printing it as the row's reason is a different statement.
const HELD_ROW_AR: Record<string, string> = {
  'chg_over_20.5': 'حركة اليوم أكبر من حد التداول',
  'chg_over_10.5': 'حركة اليوم أكبر من حد التداول',
  study_close_too_old: 'آخر إقفال مرجعي عندنا أقدم من 5 جلسات',
  stale_feed: 'مصدر السعر متأخر',
  old_close: 'آخر إقفال عندنا قديم',
  no_volume: 'مفيش تداول عليه النهاردة',
  no_volume_today: 'مفيش تداول عليه النهاردة',
  no_study_close: 'مفيش إقفال مرجعي عندنا',
  far_from_study_close: 'سعره بعيد عن آخر إقفال عندنا',
  dormant: 'مش بيتداول',
};
export function noPriceWhyAr(f: LiveFile, code: string): string {
  const hb: any = f && (f as any).held_back;
  const r = hb ? hb[String(code).toUpperCase()] : '';
  return (r && HELD_ROW_AR[r]) || '';
}

// A READ TIME WE CANNOT PARSE IS NOT A READ TIME (main, 26 December 2026). This returned Infinity, and Infinity is a number
// a page will print: the hover on a detail page read «وقريناه من Infinity دقيقة». null is the absence; every caller now says
// what an unknown age means instead of inheriting a number from it.
export const ageMin = (iso: string): number | null => { const t = Date.parse(String(iso || '')); return isNaN(t) ? null : (Date.now() - t) / 60000; };
// An age nobody can read is not a young age: a staleness test on an unreadable stamp says stale, which hides a price rather
// than printing a time we do not have.
export const olderThan = (iso: string, minutes: number): boolean => { const a = ageMin(iso); return a === null ? true : a > minutes; };
// A usable live row: in session, listed, not held back, numbers valid. lastClose is the shipped close; a prev that is far from it means the feed and our close disagree, so keep the old close.
export function liveRow(f: LiveFile, k: string, lastClose?: number): { r: LivePx; stale: boolean } | null {
  if (!f || !inSessionNow() || HOLD_OLD_CLOSE.includes(k)) return null; if (f.held_back && f.held_back[k]) return null; const r = f.prices[k];
  if (!r || !(r.price > 0)) return null;
  if (typeof (r as any).date === 'string' && (r as any).date < new Date().toLocaleDateString('en-CA', { timeZone: 'Africa/Cairo' })) return null; // a row dated before today is a past close, never a live price
  if (r.has_ref !== false && !r.may_be_prev_session && (!(r.prev > 0) || !Number.isFinite(r.chg) || !Number.isFinite(r.chg_abs))) return null;   // a flagged row has no change on purpose: it still carries its price
  const tb = r.ref_src === 'tv' ? tvRef(k, null) : null; // prev is the TradingView close: compare it with that close, not the shipped Starta one
  if (r.has_ref !== false && lastClose && lastClose > 0 && !(tb && Math.abs(r.prev / tb.close - 1) <= 0.005) && Math.abs(r.prev / lastClose - 1) > 0.005) return null;
  // AN UNREADABLE FILE READ TIME REMOVES THE LIVE BLOCK FOR EVERY CODE, AND THE PAGE SAYS WHY (main, 26 December 2026).
  // To be exact about what this does, because the commit that introduced it was titled the other way round: the stamp
  // is FILE-level, so returning null here costs every code its live row at once - 224 pages, not one. That is the
  // intended shape: one malformed field must not look like 224 quiet pages with no explanation, so the block stays and
  // noQuoteReason names the case and the last read time we could parse. What it must never do is print a number from a
  // stamp nobody can read, and it must never let an empty block and a broken block look the same. The staleness test
  // below stays where the age is readable, so a readable-but-old file still marks rows stale individually.
  const _age = ageMin(f.fetched_at_utc);
  if (_age === null) return null;
  return { r, stale: _age > FILE_STALE_MIN };
}
