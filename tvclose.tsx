import React, { useEffect, useState } from 'react';
import { buildStock, strengthOf } from './clientidx';
import { isTradingDay } from './feed';
// tv_close_rows.json (data engineer): after 15:20 Cairo the TradingView scan counts as the close until the Starta bar for the same date arrives.
// rows[code] = {session_date, open, high, low, close, prev_close, chg_pct, volume, stamp_utc, confirmed, status:'pending_starta', volume_basis:'tv_not_final'}.
// When Starta's bar arrives the row disappears and reconcile = {date, closes_differ:[{code, tv_close, starta_close, diff_pct}]} says what differed.
// The UI reads it only: it appends the bar for the indicators while the row exists and Starta lacks that date, and drops it when Starta has it.
export const TV_CLOSE_URL = 'https://raw.githubusercontent.com/egx-watch-ysawah/egx-app/main/tv_close_rows.json';
export type TvRow = { code?: string; session_date: string; open: number; high: number; low: number; close: number; prev_close: number | null; chg_pct: number | null; volume: number | null; stamp_utc?: string; confirmed?: boolean; counted_as_close?: boolean; status?: string; volume_basis?: string };
export type TvDiff = { code: string; tv_close: number; starta_close: number; diff_pct?: number };
export type TvFile = { date: string | null; built_at_cairo?: string; rows: Record<string, TvRow>; reconcile?: { date: string; checked_at?: string; closes_differ?: TvDiff[] } | null };
let cur: TvFile | null = null; let lastAt = 0; let busy = false; let timer: any = null; const subs = new Set<(f: TvFile | null) => void>();
const isYmd = (x: any) => typeof x === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(x);
async function load() {
  if (busy || Date.now() - lastAt < 4000) return; busy = true; lastAt = Date.now();
  try {
    const r = await fetch(TV_CLOSE_URL + '?t=' + Date.now(), { cache: 'no-store' });
    if (r.ok) { const j: any = await r.json(); if (j && typeof j === 'object' && j.rows && typeof j.rows === 'object') { cur = { date: isYmd(j.date) ? j.date : null, built_at_cairo: j.built_at_cairo, rows: j.rows, reconcile: j.reconcile && typeof j.reconcile === 'object' ? j.reconcile : null }; subs.forEach(f => f(cur)); } }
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
export function pickTv(f: TvFile | null, code: string, lastOfficial?: string | null): TvRow | null {
  if (!f || !f.rows) return null; const r = f.rows[code]; if (!r || typeof r !== 'object') return null;
  if (r.counted_as_close === false || (r.counted_as_close !== true && r.confirmed !== true) || !isYmd(r.session_date) || (f.date && r.session_date !== f.date)) return null;
  if (lastOfficial && /^\d{4}-\d{2}-\d{2}/.test(lastOfficial) && r.session_date <= String(lastOfficial).slice(0, 10)) return null; // Starta has this date: the row is dropped
  if (lastOfficial && /^\d{4}-\d{2}-\d{2}/.test(lastOfficial)) { const a = new Date(String(lastOfficial).slice(0, 10) + 'T12:00:00Z'); const z = new Date(r.session_date + 'T12:00:00Z'); for (a.setUTCDate(a.getUTCDate() + 1); a < z; a.setUTCDate(a.getUTCDate() + 1)) if (isTradingDay(a.getUTCFullYear(), a.getUTCMonth() + 1, a.getUTCDate())) return null; } // only the first trading session after Starta's last bar, no gap
  const { open: o, high: h, low: l, close: c } = r; if (![o, h, l, c].every(x => fin(x) && x > 0) || h < Math.max(o, c, l) - 1e-9 || l > Math.min(o, c, h) + 1e-9) return null;
  const today = new Date().toLocaleDateString('en-CA', { timeZone: 'Africa/Cairo' }); if (r.session_date > today) return null;
  return r;
}
// The TV close as the day-change reference while Starta's bar for that date has not landed (next session). Null when no usable row.
export function tvRef(code: string, lastOfficial?: string | null): { close: number; date: string } | null { const r = pickTv(cur, code, lastOfficial); return r ? { close: r.close, date: r.session_date } : null; }
export function useTvClose(code: string, lastOfficial?: string | null, off?: boolean): TvRow | null {
  const f = useTvFile(); return off ? null : pickTv(f, code, lastOfficial);
}
// The difference notice: only when the reconcile date is the newest official date of this stock and the code is in closes_differ.
export function pickDiff(f: TvFile | null, code: string, lastOfficial?: string | null): { date: string; tv: number; starta: number } | null {
  const rc = f && f.reconcile; if (!rc || !isYmd(rc.date) || !lastOfficial || String(lastOfficial).slice(0, 10) !== rc.date) return null;
  const d = Array.isArray(rc.closes_differ) ? rc.closes_differ.find(x => x && x.code === code) : null;
  return d && fin(d.tv_close) && fin(d.starta_close) && d.tv_close > 0 && d.starta_close > 0 ? { date: rc.date, tv: d.tv_close, starta: d.starta_close } : null;
}
export function useTvDiff(code: string, lastOfficial?: string | null) { const f = useTvFile(); return pickDiff(f, code, lastOfficial); }
export const dmAr = (ymd: string) => String(ymd).slice(8, 10) + '/' + String(ymd).slice(5, 7);
export const pxTv = (v: number) => (v >= 1 ? v.toFixed(2) : v.toFixed(3));
// Stock s (from idx/CODE.json) plus the TradingView bar, run through the same engine as the file build. Signals (fire) stay as the file has them: the UI never recomputes signals.
export function withTv(s: any, tv: TvRow | null, code: string): any {
  if (!s || !tv || s.nohist || !Array.isArray(s.bars) || s.bars.length < 60 || !fin(tv.volume) || (tv.volume as number) <= 0) return s;
  const last = String(s.bars[s.bars.length - 1][0]); if (tv.session_date <= last) return s;
  const raw = s.bars.map((b: any[]) => ({ date: b[0], open: b[1], high: b[2], low: b[3], close: b[4], volume: b[5] })).concat([{ date: tv.session_date, open: tv.open, high: tv.high, low: tv.low, close: tv.close, volume: tv.volume }]);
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
  return { s: s2, tv: s2 && s2.tv ? (tv as TvRow) : null, row: tv, diff: pickDiff(f, code, last) };
}
// The one close line, same wording everywhere: "إقفال dd/mm: X · من TradingView".
export function TvLine({ tv }: { tv: TvRow; compact?: boolean }) {
  return <small data-tv-close="1" dir="rtl" style={{ display: 'block', color: '#b4bac4', fontSize: 12, lineHeight: 1.6 }}>إقفال {dmAr(tv.session_date)}: <bdi dir="ltr">{pxTv(tv.close)}</bdi> · من TradingView</small>;
}
export function TvNote({ tv }: { tv: TvRow }) {
  return <p className="eg-note" data-tv-close-note="1" style={{ margin: '8px 0', lineHeight: 1.9 }}>شمعة {dmAr(tv.session_date)} في الشارت من TradingView. فتح <bdi dir="ltr">{pxTv(tv.open)}</bdi>، أعلى <bdi dir="ltr">{pxTv(tv.high)}</bdi>، أقل <bdi dir="ltr">{pxTv(tv.low)}</bdi>، إقفال <bdi dir="ltr">{pxTv(tv.close)}</bdi> جنيه. المؤشرات محسوبة بالشمعة دي. الحجم حجم TradingView، وممكن يختلف عن حجم ستارتا لما يوصل.</p>;
}
export function TvDiffNote({ d }: { d: { date: string; tv: number; starta: number } }) {
  return <p className="eg-note" data-tv-diff="1" role="status" style={{ margin: '8px 0', border: '1px solid #e0a030', borderRadius: 10, padding: '8px 10px', color: '#e6e9ee', lineHeight: 1.9 }}>إقفال {dmAr(d.date)} الرسمي من ستارتا <bdi dir="ltr">{pxTv(d.starta)}</bdi>، وكان على TradingView <bdi dir="ltr">{pxTv(d.tv)}</bdi>. الأرقام تحت على إقفال ستارتا.</p>;
}
