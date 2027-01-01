import React, { useEffect, useState } from 'react';
import { buildStock, strengthOf } from './clientidx';
import { isTradingDay } from './feed';
import { loadStoreIndex } from './storeindex';
import { hm, delayLabel, ageMin } from './delaytext';
// tv_close_rows.json (data engineer): after 15:20 Cairo the TradingView scan counts as the close until the Starta bar for the same date arrives.
// rows[code] = {session_date, open, high, low, close, prev_close, chg_pct, volume, stamp_utc, confirmed, status:'pending_starta', volume_basis:'tv_not_final'}.
// When Starta's bar arrives the row disappears and reconcile = {date, closes_differ:[{code, tv_close, starta_close, diff_pct}]} says what differed.
// The UI reads it only: it appends the bar for the indicators while the row exists and Starta lacks that date, and drops it when Starta has it.
export const TV_CLOSE_URL = 'https://raw.githubusercontent.com/egx-watch-ysawah/egx-app/main/tv_close_rows.json';

// ONE COMPUTED SOURCE FOR THE DATE THE OFFICIAL LAYER WAS CUT (main, 30 December 2026). The official closes stopped at
// this instant, and more than one sentence on the page needs that date. Each component hunting for its own field is how a
// page ends up with two answers: s.officialDate exists on some store files and not others, so the sentence that should
// name the cut date simply hid on GSSC. idx/source_status.json is written by the fetch that knows when the source last
// answered, so it is the single source, read once per page load and cached for the session.
export const SOURCE_STATUS_URL = 'idx/source_status.json';
// THE COUNT IS A FACT ABOUT THE LAYER, NOT ABOUT THE STOCK (main, 30 December 2026). Counting the sessions since the cut
// off each card's own series told three cards three different stories - 23, 22 and 13 on one page load - and no reader
// reads that as "each stock has its own history"; he reads it as the app not agreeing with itself. A stock with a hole in
// its series still lives in the same market, so the count comes from the market's own session list (store/index.json's
// as_of_max) and every card computes it with this one function.
let _mktCache: string | null | undefined;
let _mktPromise: Promise<string | null> | null = null;
export function useMarketSession(): string | null {
  const [m, setM] = useState<string | null>(_mktCache === undefined ? null : _mktCache);
  useEffect(() => {
    if (_mktCache !== undefined) { setM(_mktCache); return; }
    if (!_mktPromise) {
      _mktPromise = loadStoreIndex()
        .then((si: any) => { const v = si && typeof si.as_of_max === 'string' ? si.as_of_max.slice(0, 10) : null; _mktCache = v; return v; })
        .catch(() => { _mktCache = null; return null; });
    }
    _mktPromise.then((v: string | null) => setM(v));
  }, []);
  return m;
}
// Trading sessions strictly after `cut` and up to and including `through`, off the one holiday list the whole app uses.
export function sessionsSinceCut(cut: string, through: string): number | null {
  const a = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(cut || ''));
  const b = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(through || ''));
  if (!a || !b) return null;
  let d = new Date(Date.UTC(+a[1], +a[2] - 1, +a[3]));
  const end = new Date(Date.UTC(+b[1], +b[2] - 1, +b[3]));
  if (isNaN(+d) || isNaN(+end) || end <= d) return null;
  let n = 0;
  while (d < end) {
    d = new Date(d.getTime() + 86400000);
    if (isTradingDay(d.getUTCFullYear(), d.getUTCMonth() + 1, d.getUTCDate())) n++;
  }
  return n;
}
let _cutCache: string | null | undefined;
let _cutPromise: Promise<string | null> | null = null;
export function useOfficialCut(): string | null {
  const [cut, setCut] = useState<string | null>(_cutCache === undefined ? null : _cutCache);
  useEffect(() => {
    if (_cutCache !== undefined) { setCut(_cutCache); return; }
    if (!_cutPromise) {
      _cutPromise = fetch(SOURCE_STATUS_URL + '?t=' + Date.now(), { cache: 'no-store' })
        .then(r => (r.ok ? r.json() : null))
        .then((j: any) => { const ok = j && typeof j.last_ok === 'string' ? j.last_ok.slice(0, 10) : null; _cutCache = ok; return ok; })
        .catch(() => { _cutCache = null; return null; });
    }
    _cutPromise.then((v: string | null) => setCut(v));
  }, []);
  return cut;
}
export type TvRow = { bars?: any[][]; nchain?: number; chain_first?: string; code?: string; session_date: string; open: number; high: number; low: number; close: number; prev_close: number | null; chg_pct: number | null; volume: number | null; stamp_utc?: string; confirmed?: boolean; counted_as_close?: boolean; status?: string; volume_basis?: string };
export type TvDiff = { code: string; scan_close?: number; store_close?: number; diff_pct?: number; tv_close?: number; starta_close?: number };
export type TvFile = { date: string | null; built_at_cairo?: string; rows: Record<string, TvRow>; reconcile?: { date: string | null; reconciled?: boolean; label_ar?: string; checked_at?: string; closes_differ?: TvDiff[]; scan_source?: string; ref_source?: string; last?: { date: string; checked_at?: string; compared?: number; differ?: number; scan_source?: string; store_source?: string; corroborated?: boolean } | null } | null; chain?: string[]; chain_first?: string | null; gap?: { date: string; reason?: string } | null; series?: Record<string, any[][]> };
let cur: TvFile | null = null; let lastAt = 0; let busy = false; let timer: any = null; const subs = new Set<(f: TvFile | null) => void>();
const isYmd = (x: any) => typeof x === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(x);
async function load() {
  if (busy || Date.now() - lastAt < 4000) return; busy = true; lastAt = Date.now();
  try {
    const r = await fetch(TV_CLOSE_URL + '?t=' + Date.now(), { cache: 'no-store' });
    if (r.ok) { const j: any = await r.json(); if (j && typeof j === 'object' && j.rows && typeof j.rows === 'object') { cur = { date: isYmd(j.date) ? j.date : null, built_at_cairo: j.built_at_cairo, rows: j.rows, reconcile: j.reconcile && typeof j.reconcile === 'object' ? j.reconcile : null, chain: Array.isArray(j.chain) ? j.chain.filter(isYmd) : undefined, chain_first: isYmd(j.chain_first) ? j.chain_first : null, gap: j.gap && typeof j.gap === 'object' && isYmd(j.gap.date) ? { date: j.gap.date, reason: typeof j.gap.reason === 'string' ? j.gap.reason : undefined } : null, series: j.series && typeof j.series === 'object' ? j.series : undefined }; subs.forEach(f => f(cur)); } }
    else if (r.status === 404) { cur = { date: null, rows: {}, reconcile: null }; subs.forEach(f => f(cur)); } // no file means no rows
  } catch { /* keep the last good file */ }
  busy = false;
}
export function useTvFile(): TvFile | null {
  const [f, setF] = useState<TvFile | null>(cur);
  useEffect(() => { subs.add(setF); load(); if (!timer) timer = setInterval(() => { if (document.visibilityState === 'visible') load(); }, 120000); setF(cur); return () => { subs.delete(setF); if (!subs.size && timer) { clearInterval(timer); timer = null; } }; }, []);
  return f;
}
const fin = (x: any): x is number => typeof x === 'number' && Number.isFinite(x);
// A usable close row: confirmed by the writer's cutoff, same date as the file, newer than the last official bar, sane OHLC. Pure.
const pickCache = new WeakMap<object, Map<string, TvRow | null>>(); // same inputs give the same object, so useMemo in the screens stays stable
export function pickTv(f: TvFile | null, code: string, lastOfficial?: string | null): TvRow | null {
  if (!f) return null; let m = pickCache.get(f); if (!m) { m = new Map(); pickCache.set(f, m); }
  const k = code + '|' + (lastOfficial || '') + '|' + new Date().toLocaleDateString('en-CA', { timeZone: 'Africa/Cairo' }); if (m.has(k)) return m.get(k) as TvRow | null;
  const r = pickTv0(f, code, lastOfficial); m.set(k, r); return r;
}
function pickTv0(f: TvFile | null, code: string, lastOfficial?: string | null): TvRow | null {
  if (!f || !f.rows) return null; const r = f.rows[code]; if (!r || typeof r !== 'object') return null;
  if (r.counted_as_close === false || (r.counted_as_close !== true && r.confirmed !== true) || !isYmd(r.session_date) || (f.date && r.session_date !== f.date)) return null;
  if (lastOfficial && /^\d{4}-\d{2}-\d{2}/.test(lastOfficial) && r.session_date <= String(lastOfficial).slice(0, 10)) return null; // Starta has this date: the row is dropped
  const ser = f.series && Array.isArray(f.series[code]) ? f.series[code] : null; // chained bars (data engineer): append all of them, in date order
  if (lastOfficial && /^\d{4}-\d{2}-\d{2}/.test(lastOfficial)) { const a = new Date(String(lastOfficial).slice(0, 10) + 'T12:00:00Z'); const z = new Date((ser && isYmd(r.chain_first) ? r.chain_first : r.session_date) + 'T12:00:00Z'); for (a.setUTCDate(a.getUTCDate() + 1); a < z; a.setUTCDate(a.getUTCDate() + 1)) if (isTradingDay(a.getUTCFullYear(), a.getUTCMonth() + 1, a.getUTCDate())) return null; } // only the first trading session after Starta's last bar, no gap
  const { open: o, high: h, low: l, close: c } = r; if (![o, h, l, c].every(x => fin(x) && x > 0) || h < Math.max(o, c, l) - 1e-9 || l > Math.min(o, c, h) + 1e-9) return null;
  const today = new Date().toLocaleDateString('en-CA', { timeZone: 'Africa/Cairo' }); if (r.session_date > today) return null;
  if (!ser) return r;
  const bars = chainBars(ser, lastOfficial, today); if (!bars.length) return null;
  const lt = bars[bars.length - 1]; const pc = bars.length > 1 ? bars[bars.length - 2][4] : null; // a one-bar series that is not the row's own date has no known previous close here
  if (lt[0] === r.session_date && bars.length > 0) return { ...r, bars, nchain: bars.length, chain_first: bars[0][0] };
  return { ...r, session_date: lt[0], open: lt[1], high: lt[2], low: lt[3], close: lt[4], volume: lt[5], prev_close: fin(pc) ? pc : null, chg_pct: fin(pc) && pc > 0 ? Math.round((lt[4] / pc - 1) * 10000) / 100 : null, bars, nchain: bars.length, chain_first: bars[0][0] };
}
// Chained bars [date, o, h, l, c, v]: they start on the first trading session after Starta's last bar, follow one trading session at a time, and stop at the first hole or bad bar. Never filled.
function chainBars(ser: any[][], lastOfficial: string | null | undefined, today: string): any[][] {
  const out: any[][] = []; const ymd = (d: Date) => d.toISOString().slice(0, 10);
  const nextTd = (from: string) => { const a = new Date(from.slice(0, 10) + 'T12:00:00Z'); do { a.setUTCDate(a.getUTCDate() + 1); } while (!isTradingDay(a.getUTCFullYear(), a.getUTCMonth() + 1, a.getUTCDate())); return ymd(a); };
  let prev = lastOfficial && /^\d{4}-\d{2}-\d{2}/.test(lastOfficial) ? String(lastOfficial).slice(0, 10) : null; if (!prev) return out;
  for (const b of ser) {
    if (!Array.isArray(b) || b.length < 6) break; const d = b[0];
    if (!isYmd(d)) break; if (out.length === 0 && d <= prev) continue; // bars Starta already has are skipped
    if (d !== nextTd(prev) || d > today) break;
    const [, o, h, l, c, v] = b; if (![o, h, l, c, v].every(x => fin(x) && x > 0) || h < Math.max(o, c, l) - 1e-9 || l > Math.min(o, c, h) + 1e-9) break;
    out.push([d, o, h, l, c, v]); prev = d;
  }
  return out;
}
// True when the file carries a usable close row for the code (any chain depth); a presence test that needs no official bar date.
export function hasTvRow(f: TvFile | null, code: string): boolean { const r: any = f && f.rows ? f.rows[code] : null; return !!r && typeof r === 'object' && r.counted_as_close !== false && (r.counted_as_close === true || r.confirmed === true) && isYmd(r.session_date) && (!f || !f.date || r.session_date === f.date); }
// The TV close as the day-change reference while Starta's bar for that date has not landed (next session). Null when no usable row.
export function tvRef(code: string, lastOfficial?: string | null): { close: number; date: string } | null { const r = pickTv(cur, code, lastOfficial); return r ? { close: r.close, date: r.session_date } : null; }
export function useTvClose(code: string, lastOfficial?: string | null, off?: boolean): TvRow | null {
  const f = useTvFile(); return off ? null : pickTv(f, code, lastOfficial);
}
// The difference notice: only when the reconcile date is the newest official date of this stock and the code is in closes_differ.
export function pickDiff(f: TvFile | null, code: string, lastOfficial?: string | null): { date: string; scan: number; store: number; scanSource: string; storeSource: string } | null {
  const rc: any = f && f.reconcile; if (!rc || !isYmd(rc.date) || !lastOfficial || String(lastOfficial).slice(0, 10) !== rc.date) return null;
  const d: any = Array.isArray(rc.closes_differ) ? rc.closes_differ.find((x: any) => x && x.code === code) : null;
  const scan = d ? (fin(d.scan_close) ? d.scan_close : d.tv_close) : null;      // scan_close is the stored scan; tv_close is the name it carried before 17 Dec 2026
  const store = d ? (fin(d.store_close) ? d.store_close : d.starta_close) : null; // store_close is the store's close; starta_close was the name it carried
  return fin(scan) && fin(store) && scan > 0 && store > 0 ? { date: rc.date, scan, store, scanSource: rc.scan_source || 'TradingView scan', storeSource: rc.ref_source || '' } : null;
}
export const dmAr = (ymd: string) => String(ymd).slice(8, 10) + '/' + String(ymd).slice(5, 7);
export const pxTv = (v: number) => (v >= 1 ? v.toFixed(2) : v.toFixed(3));
// Stock s (from idx/CODE.json) plus the TradingView bar, run through the same engine as the file build. Signals (fire) stay as the file has them: the UI never recomputes signals.
export function withTv(s: any, tv: TvRow | null, code: string): any {
  if (!s || !tv || s.nohist || s.tvfile || !Array.isArray(s.bars) || s.bars.length < 60 || !fin(tv.volume) || (tv.volume as number) <= 0) return s;
  const last = String(s.bars[s.bars.length - 1][0]); if (tv.session_date <= last) return s;
  const add = Array.isArray(tv.bars) && tv.bars.length ? tv.bars.filter((x: any[]) => String(x[0]) > last) : [[tv.session_date, tv.open, tv.high, tv.low, tv.close, tv.volume]];
  const raw = s.bars.map((b: any[]) => ({ date: b[0], open: b[1], high: b[2], low: b[3], close: b[4], volume: b[5] })).concat(add.map((x: any[]) => ({ date: x[0], open: x[1], high: x[2], low: x[3], close: x[4], volume: x[5] })));
  const b = buildStock(code, s.name, raw); if (!('s' in b) || b.s.nohist || !Array.isArray(b.s.bars) || b.s.bars.length < 2 || b.s.bars[b.s.bars.length - 1][0] !== tv.session_date) return s;
  // TradingView volume is not final: under 150% of the average it is "not measured", so it adds no vote and the strength drops that vote's 10 points. Signals are never recomputed, the original fire list stays.
  const nb: any = b.s; const vp = !(nb.volx >= 1.5);
  if (vp && nb.votes) nb.votes = { ...nb.votes, vol: 0 }; // TradingView volume under 150% counts as not measured: no vote
  if (nb.plan && nb.votes) nb.plan = { ...nb.plan, strength: strengthOf(nb.votes, (s.fire || []).length) }; // same formula as buildStock, with the original fire list
  return { ...s, ...b.s, volPending: vp, name: s.name, fire: s.fire, source: s.source, sourceName: s.sourceName, tv: true, tvRow: tv, officialDate: last, officialClose: s.close };
}
export function useTvStock(s: any, code: string) {
  const f = useTvFile(); const last = s && Array.isArray(s.bars) && s.bars.length ? String(s.bars[s.bars.length - 1][0]) : null;
  const tv = !s || s.nohist ? null : pickTv(f, code, last);
  const s2 = React.useMemo(() => withTv(s, tv, code), [s, tv, code]);
  return { s: s2, tv: s2 && s2.tv ? (tv as TvRow) : null, row: tv, diff: pickDiff(f, code, last), recon: f ? f.reconcile : null, gap: f && f.gap && last && f.gap.date > last ? f.gap : null };
}
// The one close line, same wording everywhere: "آخر إقفال dd/mm: X من TradingView، متأخر حوالي N دقيقة · قراءة HH:MM · وحجمه مش نهائي".
//
// THE DELAY WORD CARRIED NO NUMBER (main, 1 January 2027). This line said «متأخر وحجمه مش نهائي» - a delay claim with no
// number - and it is the surface that appears exactly when the store is behind the sessions the scan has captured, which
// is the moment a reader most needs to know how late the number is. The age is the source's own fifteen minutes plus how
// long ago WE read the live file, which is the same rule TvPriceBlock has used since 30 December; the clock printed beside
// it is that same read, so a reader can check the number against the stamp. When the read time cannot be read the sentence
// says the one thing that is true instead of inventing a number.
//
// IT IS UNVERIFIED ON A LIVE PAGE, AND THE REASON IS THE FILE: tv_close_rows.json carries 0 rows and a null date whenever
// the store is already current with the last session (it is a fallback for the sessions the store has not caught up with),
// so no page renders this line tonight. The rendering test is the only evidence this change has, and the next person
// should know that rather than assume somebody watched it work.
export function TvLine({ tv, at }: { tv: TvRow; compact?: boolean; at: string }) {
  const readAt = String(at || '');
  const readAge = ageMin(readAt); const delayMin = readAge === null ? null : 15 + Math.round(readAge);
  return <small data-tv-close="1" dir="rtl" style={{ display: 'block', color: '#b4bac4', fontSize: 12, lineHeight: 1.6 }}>آخر إقفال {dmAr(tv.session_date)}: <bdi dir="ltr">{pxTv(tv.close)}</bdi> من TradingView، {delayLabel(delayMin)}{readAt ? <> · قراءة <bdi dir="ltr">{hm(readAt)}</bdi></> : null} · وحجمه مش نهائي</small>;
}
// Coverage of a list: how many of its priced rows have a usable TradingView close row (same pickTv rule as the stock page). One name for one price.
export function tvCov(f: TvFile | null, rows: any[]): { n: number; total: number; date: string } {
  const live = (rows || []).filter(r => r && r.live !== false); let n = 0;
  for (const r of live) { const c = r.code || r.symbol; if (c && pickTv(f, c, r.date || null)) n++; }
  return { n, total: live.length, date: (f && f.date) || '' };
}
export const tvPhrase = (c: { n: number; total: number; date: string }, old: string) => !c.n || !c.date ? old : c.n === c.total ? 'إقفال ' + dmAr(c.date) + ' من TradingView' : 'إقفال ' + dmAr(c.date) + ' من TradingView لـ' + c.n + ' من ' + c.total + ' سهم، والباقي ' + old;
export const tvSess = (tv: TvRow | null | undefined) => tv && (tv.nchain || 0) > 1 ? 'آخر ' + tv.nchain + ' جلسات لحد ' + dmAr(tv.session_date) + ' من TradingView' : 'آخر جلسة ' + (tv ? dmAr(tv.session_date) : '') + ' من TradingView';
export function TvGapNote({ g, tv }: { g: { date: string; reason?: string }; tv?: TvRow | null }) {
  return <p className="eg-note" data-tv-gap="1" role="status" style={{ margin: '8px 0', border: '1px solid #e0a030', borderRadius: 10, padding: '8px 10px', color: '#e6e9ee', lineHeight: 1.9 }}>جلسة {dmAr(g.date)} ناقصة من TradingView، فالأرقام واقفة عند {tv ? 'آخر يوم متسلسل ' + dmAr(tv.session_date) : 'آخر إقفال يومي'}.</p>;
}
// One short line next to the close line, only for stocks whose chart carries the TradingView bar. Dated by the stock's own last bar.
export function TvVolLine({ tv }: { tv: TvRow | null | undefined }) {
  if (!tv || !isYmd(tv.session_date)) return null;
  return <small className="eg-note" data-tv-vol="1" dir="rtl" style={{ display: 'block', margin: '4px 0' }}>آخر جلسة {dmAr(tv.session_date)} من TradingView، الحجم مش نهائي</small>;
}
export function TvNote({ tv }: { tv: TvRow }) {
  if ((tv.nchain || 0) > 1) return <p className="eg-note" data-tv-close-note="1" style={{ margin: '8px 0', lineHeight: 1.9 }}>شموع {dmAr(String(tv.chain_first))} لحد {dmAr(tv.session_date)} ({tv.nchain} جلسات) في الشارت من TradingView. آخر شمعة {dmAr(tv.session_date)}: فتح <bdi dir="ltr">{pxTv(tv.open)}</bdi>، أعلى <bdi dir="ltr">{pxTv(tv.high)}</bdi>، أقل <bdi dir="ltr">{pxTv(tv.low)}</bdi>، إقفال <bdi dir="ltr">{pxTv(tv.close)}</bdi> جنيه. المؤشرات محسوبة بالشموع دي. الحجم حجم TradingView، وممكن يختلف لما الحجم النهائي يوصل.</p>;
  return <p className="eg-note" data-tv-close-note="1" style={{ margin: '8px 0', lineHeight: 1.9 }}>شمعة {dmAr(tv.session_date)} في الشارت من TradingView. فتح <bdi dir="ltr">{pxTv(tv.open)}</bdi>، أعلى <bdi dir="ltr">{pxTv(tv.high)}</bdi>، أقل <bdi dir="ltr">{pxTv(tv.low)}</bdi>، إقفال <bdi dir="ltr">{pxTv(tv.close)}</bdi> جنيه. المؤشرات محسوبة بالشمعة دي. الحجم حجم TradingView، وممكن يختلف لما الحجم النهائي يوصل.</p>;
}
const srcOf = (x?: string) => { const t = String(x || '').split(' (')[0].trim(); return t === 'TradingView scan' ? 'TradingView' : (t || 'غير مسجل'); };   // «TradingView scan (delayed 15 min)» reads as «TradingView»: the delay is said on the close line
export function TvDiffNote({ d }: { d: { date: string; scan: number; store: number; scanSource?: string; storeSource?: string } }) {
  return <p className="eg-note" data-tv-diff="1" role="status" style={{ margin: '8px 0', border: '1px solid #e0a030', borderRadius: 10, padding: '8px 10px', color: '#e6e9ee', lineHeight: 1.9 }}>إقفال {dmAr(d.date)} اليومي في المتجر <bdi dir="ltr">{pxTv(d.store)}</bdi> من <bdi dir="ltr">{srcOf(d.storeSource)}</bdi>، وكان على المسح <bdi dir="ltr">{pxTv(d.scan)}</bdi> من <bdi dir="ltr">{srcOf(d.scanSource)}</bdi>. الأرقام تحت على الإقفال اليومي.</p>;
}
// A run that reconciled nothing says so, and names the last session it did reconcile with its result. The file used to
// reprint the newest ledger entry in the shape of a current one, so a reader saw a reconcile block that described no
// session at all (17 Dec 2026).
// THE COMPARISON BLOCK MAY NOT DATE ITSELF THIRTEEN DAYS BACK UNDER A CURRENT PRICE (main, 30 December 2026). This note
// used to print the last recorded comparison's date whenever a run reconciled nothing - and after 16 December it always
// reconciled nothing, because the second source (the official layer) is closed by our own decision, so there is nothing
// left to compare TradingView against. The page then carried «آخر مقارنة اتسجلت: إقفال 16/12» under a 29/12 price: a
// sentence admitting staleness in the middle of the page whose job is the comparison. There is nothing to refresh - a
// comparison needs a second source and we retired it - so the block says what is true, computed from the store the page
// already holds: the official layer is closed by our choice, the last official close is this session, and N sessions have
// passed since. It never blames the source and it claims nothing about the band's base.
export function TvReconNote({ rc, bars, officialDate }: { rc: any; bars?: any[][]; officialDate?: string | null }) {
  const cut = useOfficialCut();
  const market = useMarketSession();
  if (!rc || rc.reconciled !== false) return null;
  const L = rc.last;
  // A comparison between the store and its own source is not a comparison, and its difference count is not a number a
  // reader should carry. On 16 December 2026 the build compared the 15:26:55 scan with the bar it had itself written
  // from the same TradingView feed, and the page printed "51 فرق" as if it were a disagreement between two sources
  // (main, 21 December: a true number in the wrong slot). The record stays in the file with its uncorroborated flag;
  // the page prints the counts only for a comparison that actually had two sources.
  const two = !!L && L.corroborated === true;
  if (two) return <p className="eg-note" data-tv-recon="1" role="status" style={{ margin: '8px 0', color: '#b4bac4', lineHeight: 1.9 }}>آخر مقارنة بين مصدرين: إقفال {dmAr(L.date)}، {L.compared} سهم، {L.differ} فرق{L.store_source ? '، والمتجر على ' + L.store_source : ''}.</p>;
  // the computed cut date first, the page's own field only as a fallback: one answer, the same on every card
  const offSrc = String(cut || officialDate || '');
  const off = isYmd(offSrc) ? offSrc : '';
  const n = off ? sessionsSinceCut(off, String(market || '')) : null;
  return <p className="eg-note" data-tv-recon="1" role="status" style={{ margin: '8px 0', color: '#b4bac4', lineHeight: 1.9 }}>مفيش مقارنة بين مصدرين في التشغيل ده: الطبقة الرسمية للإقفالات مقفولة عندنا{off ? <>, وآخر إقفال رسمي عندنا <bdi>{dmAr(off)}</bdi>{n != null ? <>, وعدّت من ساعته <bdi>{n}</bdi> جلسة</> : null}</> : null}. الأسعار والمضاعفات من TradingView، وأرقام القوائم من آخر إفصاح منشور بتاريخه.</p>;
}

// Youssef's source-finality rule, and it is about the SOURCE's claim and not about what to call the price: a TradingView close taken
// after 15:30 Cairo is the FINAL close. 3:00 pm was the earlier value he set on 30 November (with 3:30 named then as the safe
// fallback); on 1 December 18:52 he corrected it to 3:30 - "ومن بعد ٣.٣٠ يبقى اقفال نهائي"
// (/memory/knowledge/preferences/egx-app-preferences.md, "Close wording"). scripts/final_close_rule.py already enforces 15:30 for
// the same rule, so this is the screen catching up with the library, not a new policy. The word «إقفال» itself comes from the clock
// (feed.ts CLOSE_SETTLED, 14:25): this cutoff only gates the «من TradingView» final-claim suffix and volume_final, never the noun.
export const tvFinalDm = (iso: any): string => { const t = typeof iso === 'string' ? new Date(iso) : null; if (!t || isNaN(+t)) return ''; const p: any = Object.fromEntries(new Intl.DateTimeFormat('en-GB', { timeZone: 'Africa/Cairo', year: 'numeric', day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit', hour12: false }).formatToParts(t).map(x => [x.type, x.value])); if (!isTradingDay(+p.year, +p.month, +p.day)) return ''; const m = (+p.hour % 24) * 60 + +p.minute; return m >= 15 * 60 + 30 ? p.day + '/' + p.month : ''; }; // isTradingDay: weekend and the holiday list (feed.ts)
export const tvFinalWord = (iso: any): string => { const d = tvFinalDm(iso); return d ? 'إقفال ' + d + ' · من TradingView' : ''; };
// Whole-line wording only when EVERY snapshot row is TradingView with a final stamp; a mixed list keeps the per-coverage wording.
export const tvAllFinalWord = (rows: any[], asof: any): string => { const s = (rows || []).filter((r: any) => r && r.snap); return s.length > 0 && s.every((r: any) => r.ssrc === 'TradingView' && !!tvFinalDm(r.sts)) ? tvFinalWord(asof) : ''; };
