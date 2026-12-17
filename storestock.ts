import React from 'react';
import { buildStock, strengthOf } from './clientidx';
import { hasFile } from './ui2026/FileIndex';
import { TMO_MS, fetchT, retryOnce } from './net';
// Step 2 of the one-store plan: the stock page reads bars from store/CODE.json (written by scripts/store_build.py) and computes the indicators with the same
// engine as before (buildStock). Display only. The in-session overlay (live_prices.json, prelim_bars.json, intraday votes) is NOT read here and is not changed:
// live_loop.py keeps reading idx/CODE.json. A store file never carries indicators; bars are used exactly as stored.
export const STORE_FIRST = true; // one flag: false = the stock page ignores the store and behaves as before
export const STORE_STATUS = ['normal', 'short', 'flagged'];
const fin = (v: any) => typeof v === 'number' && Number.isFinite(v);
const ymd = (v: any) => typeof v === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(v);
// A store file is used only when it passes every check; otherwise null and the page falls back to the old sources. Never a guess.
export function validStore(f: any, code: string): boolean {
  if (!f || typeof f !== 'object' || String(f.code).toUpperCase() !== String(code).toUpperCase() || !STORE_STATUS.includes(f.status)) return false;
  if (!Array.isArray(f.bars) || f.bars.length < 60 || !Array.isArray(f.segments) || !f.segments.length || !ymd(f.as_of)) return false;
  let prev = '';
  for (const b of f.bars) { if (!Array.isArray(b) || b.length < 6 || !ymd(b[0]) || b[0] <= prev || !b.slice(1, 6).every(fin)) return false; prev = b[0]; }
  return String(f.bars[f.bars.length - 1][0]) === f.as_of;
}
export const storeSource = (f: any): string => {
  const src: string[] = Array.from(new Set<string>((f.segments || []).map((g: any) => String(g.source)))); return src.map(x => /^Starta/i.test(x) ? 'Starta Markets' : x).join(' + ');
};
const ZERO_PLAN = { entry: 0, stop: 0, target: 0, trail: 0, tv: 0 };
export function storeToStock(code: string, name: string, f: any): any | null {
  if (!validStore(f, code)) return null;
  if (typeof f.name === 'string' && f.name.trim() && f.name.trim().toUpperCase() !== String(code).toUpperCase()) name = f.name.trim(); // the file's own name, when it is not just the code
  const raw = f.bars.map((b: any[]) => ({ date: b[0], open: b[1], high: b[2], low: b[3], close: b[4], volume: b[5] }));
  const b = buildStock(code, name, raw); if (!('s' in b) || b.s.nohist) return null;
  let s: any = b.s;
  const segs = f.segments as any[]; const tvSegs = segs.filter(g => g.source === 'TradingView'); const tvLast = tvSegs.length ? tvSegs[tvSegs.length - 1] : null;
  const tvOnly = segs.every(g => g.source === 'TradingView'); const lastSrc = String(segs[segs.length - 1].source);
  const hc = typeof f.historyCount === 'number' && f.historyCount >= s.bars.length ? f.historyCount : s.bars.length; // the store keeps the last bars only: the true count when the file has it, else the bars length
  const strs = (x: any) => (Array.isArray(x) ? x.filter((y: any) => typeof y === 'string') : []);
  s = { ...s, name, source: undefined, sourceName: storeSource(f), historyCount: hc, qualityChecked: false, storeFile: true, storeStatus: f.status, storeAsOf: f.as_of, storeFetched: f.fetched_at, storeNotes: strs(f.notes), storeLimits: strs(f.limits), storeSegments: segs, storeTvFrom: tvLast ? tvLast.from : null, storeTvVolFinal: tvLast ? tvLast.volume_final !== false : null, storeTvOnly: tvOnly, storeLastSrc: lastSrc === 'TradingView' ? 'TradingView' : 'Starta Markets', storeContinuity: f.continuity || null, storeZero: typeof f.zero_volume_dropped === 'number' ? f.zero_volume_dropped : 0, short: s.short || f.status === 'short', no200: !!s.no200 || strs(f.limits).includes('sma200_not_calculated') }; // zero_volume null = unknown: no line
  if (strs(f.limits).includes('trend_vote_absent') && s.votes && f.status !== 'flagged') { // under 200 sessions: no SMA200, so no trend vote; strength is partial (same rule as the store limits and the reviewed tv_stocks numbers)
    const v = { ...s.votes }; delete v.trend; s = { ...s, votes: v, strengthPartial: true, plan: s.plan ? { ...s.plan, strength: strengthOf(v, (s.fire || []).length) } : s.plan };
  }
  if (!tvOnly && tvLast && tvLast.volume_final === false && String(segs[segs.length - 1].source) === 'TradingView' && f.status !== 'flagged' && s.votes) { // the last stored bar is a TradingView bar whose volume is not final (the file's own segment says volume_final false). mkdata.py's rule, the reference engine: that volume is not measured unless it is at least 150% of the 20-bar average, so the volume vote is dropped on that bar. The close and volx stay as stored; only a mixed file ending on TradingView (the six) is affected, a TradingView-only file keeps its votes as the stored bars give them.
    const bars = s.bars || []; const vv = bars.slice(-21, -1).map((x: any[]) => +x[5]); const av = vv.length ? vv.reduce((a: number, b: number) => a + b, 0) / vv.length : NaN; // the 20 bars before the last one: the engine's vavg excludes the current bar
    const lastVol = bars.length ? +(bars[bars.length - 1] as any[])[5] : NaN;
    if (!(av > 0 && lastVol / av >= 1.5)) { const v = { ...s.votes, vol: 0 }; s = { ...s, votes: v, storeTvVolNotMeasured: true, plan: s.plan ? { ...s.plan, strength: strengthOf(v, (s.fire || []).length) } : s.plan }; }
  }
  if (tvOnly) s.tvfile = true; // the bars are TradingView bars already: withTv must not append another TradingView close
  if (f.status === 'flagged') {
    const jd: [string, number | null][] = Array.isArray(f.jumps) ? f.jumps.map((q: any) => (Array.isArray(q) ? [q[0], typeof q[1] === 'number' ? q[1] : null] : [q, null])).filter((q: any) => ymd(q[0])) : []; // the data engineer's jump list (a jump can sit before the first stored bar): never recomputed here
    s = { ...s, jump: true, storeFlag: true, noind: true, storeJumps: jd, votes: {}, fire: [], plan: ZERO_PLAN, rsi: NaN, volx: NaN };
  }
  return s;
}
const cache: Record<string, Promise<{ j: any; fail: boolean }>> = {};
// fail is true only when the file exists but could not be read (timeout or network error), never for a file that is not there.
// The store file is requested straight away, in parallel with files_index.json, instead of after it: the index only
// decided whether a 404 was worth asking for, and a 404 is a real answer that is never retried. One less serial hop.
// The continuity record is cached by code the moment a store file lands, so every component on the page reads the same
// fact whether or not it holds the page's store stock. Without this a second card on the same page sees nothing.
export const CONT: Record<string, any> = {};
export const loadStoreFileX = (code: string): Promise<{ j: any; fail: boolean }> => cache[code] || (cache[code] = retryOnce(() => fetchT('store/' + code + '.json')).then(r => (r.ok ? r.json().then((j: any) => { CONT[String(code).toUpperCase()] = (j && j.continuity) || null; return { j, fail: false }; }) : { j: null, fail: r.status !== 404 })).catch(() => ({ j: null, fail: true })).then((x: any) => { if (!x.j) delete cache[code]; return x; }));
export const loadStoreFile = (code: string): Promise<any> => loadStoreFileX(code).then(x => x.j);
// slow: still reading past the first timeout. fail: the file exists but could not be read.
export function useStoreStock(code: string, name: string, enabled: boolean): { s: any | null; done: boolean; slow: boolean; fail: boolean } {
  const [f, setF] = React.useState<{ code: string; j: any; fail: boolean } | null>(null);
  const [sl, setSl] = React.useState(false);
  React.useEffect(() => { if (!enabled) return; let on = true; setSl(false); const t: any = setTimeout(() => { if (on) setSl(true); }, TMO_MS); loadStoreFileX(code).then(x => { clearTimeout(t); if (on) { setSl(false); setF({ code, j: x.j, fail: x.fail }); } }); return () => { on = false; clearTimeout(t); }; }, [code, enabled]);
  const done = !enabled || (!!f && f.code === code);
  const s = React.useMemo(() => (enabled && f && f.code === code ? storeToStock(code, name, f.j) : null), [f, code, name, enabled]);
  return { s, done, slow: !!enabled && !done && sl, fail: !!(enabled && f && f.code === code && f.fail) };
}
const MON = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر'];
const dAr = (d: string) => (ymd(d) ? +d.slice(8, 10) + ' ' + MON[+d.slice(5, 7) - 1] : '');
const dm = (d: string) => d.slice(8, 10) + '/' + d.slice(5, 7);
const dmy = (d: string) => d.slice(8, 10) + '/' + d.slice(5, 7) + '/' + d.slice(0, 4);
// Source label under the chart: where the bars come from, by segment. Dates are the file's own. Arabic wording: needs a native review.
export function StoreNote({ s }: { s: any }): React.ReactElement | null {
  if (!s || !s.storeFile) return null;
  const tv = !!s.storeTvFrom; const N: string[] = s.storeNotes || []; const SPLIT = N.includes('adjustment_unverified_against_disclosure') || N.includes('splits_unverified'); const known = SPLIT || N.includes('dividends_not_adjusted');
  const split = tv && (!known || SPLIT); const div = tv && (!known || N.includes('dividends_not_adjusted'));
  const z = s.storeZero as number; const stSeg = (s.storeSegments || []).filter((g: any) => /^Starta/i.test(String(g.source))).pop(); const stTo = stSeg && ymd(stSeg.to) ? String(stSeg.to) : '';
  const l1 = s.storeTvOnly ? 'المصدر: TradingView، لحد ' + dAr(String(s.storeAsOf)) + '. مفيش مراجعة تانية للأسعار دي.' : tv ? 'الشموع اليومية' + (stTo ? ' لحد ' + dm(stTo) : '') + '، وبعدها من TradingView (من ' + dm(String(s.storeTvFrom)) + ' لحد ' + dm(String(s.storeAsOf)) + '). الجزء ده مالوش مراجعة تانية.' : 'الشموع اليومية لحد ' + dm(String(s.storeAsOf)) + '.';
  const l2 = (split ? 'التجزئة والأسهم المجانية: مش متأكدين إنها معدلة في الأسعار دي. ' : '') + (div ? 'توزيعات الأرباح مش معدلة.' : '') + (tv && s.storeTvVolFinal === false ? ' حجم آخر جلسة مش نهائي.' : '') + (z > 0 ? ' ' + (z === 1 ? 'يوم واحد من غير تداول اتشال من الشارت وماتعوضش بسعر تاني.' : (z === 2 ? 'يومين' : z + ' أيام') + ' من غير تداول اتشالوا من الشارت وماتعوضوش بسعر تاني.') : '');
  return React.createElement('div', { className: 'eg-note', 'data-store-note': '1', dir: 'rtl' }, React.createElement('p', { style: { margin: 0 } }, l1), l2.trim() ? React.createElement('p', { style: { margin: '4px 0 0' } }, l2.trim()) : null);
}
export function StoreFlagBanner({ s }: { s: any }): React.ReactElement | null {
  if (!s || !s.storeFlag) return null; const d: [string, number | null][] = s.storeJumps || [];
  const parts = d.slice(0, 6).map((q, i) => (i ? '، ' : '') + dmy(q[0]) + (q[1] == null ? '' : q[1] < 0 ? ' (ناقص ' + Math.abs(q[1] * 100).toFixed(1) + '%)' : ' (+' + (q[1] * 100).toFixed(1) + '%)')).join('') + (d.length > 6 ? ' و' + (d.length - 6) + ' تاريخ كمان' : '');
  return React.createElement('div', { className: 'gd-sum tvs-flag', role: 'note', 'data-store-flag': '1', dir: 'rtl' }, React.createElement('b', null, 'تنبيه:'), ' أسعار السهم ده فيها قفزة كبيرة في السعر' + (d.length ? ' في: ' + parts : '') + '. ممكن يكون السبب تجزئة أو توزيع أو خطأ في البيانات، فالمؤشرات والتصويت والخطة مش معروضة. الشارت بيعرض الأسعار زي ما هي.');
}
export function StoreShortNote({ s }: { s: any }): React.ReactElement | null {
  if (!s || !s.storeFile || !(s.historyCount < 250) || !s.no200) return null;
  return React.createElement('p', { className: 'eg-note', 'data-store-short': '1' }, 'أعلى وأقل سعر في 52 أسبوع بيغطوا ' + s.historyCount + ' جلسة بس، لأن ده كل تاريخ السهم عندنا.');
}
