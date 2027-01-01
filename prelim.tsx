import React, { useEffect, useState } from 'react';
import { useLivePrices } from './livepx';
import { arD, useSV } from './ui2026/StockStatus';
import { loadStoreIndex } from './storeindex';
import { useTvClose, TvLine } from './tvclose';

// Preliminary (unofficial) daily bar from prelim_bars.json. Display only: it never enters rows()/resample(), indicators, flow or ledgers.
export type PrelimBar = { date: string; o: number; h: number; l: number; c: number; v: number | null; pt?: boolean; ut?: number | null };
type PF = { preliminary: boolean; date: string; built: string; bars: Record<string, any[]> };
let cache: { at: number; p: Promise<PF | null> } | null = null;
const load = (): Promise<PF | null> => {
  if (cache && Date.now() - cache.at < 60000) return cache.p;
  const p = fetch('prelim_bars.json', { cache: 'no-store' }).then(x => (x.ok ? x.json() : null)).then((j: any) => (j && j.preliminary === true && j.bars && typeof j.bars === 'object' && typeof j.built_at_cairo === 'string' ? { preliminary: true, date: String(j.date || ''), built: String(j.built_at_cairo), bars: j.bars } : null)).catch(() => null);
  cache = { at: Date.now(), p }; return p;
};
const BLOCKED = ['not_trading_yet', 'no_trades_in_data', 'temporary_listing_sme', 'halted', 'new_listing', 'feed_lag', 'dormant'];
export function pickPrelim(f: PF | null, code: string, lastOfficial: string | null, status: string | undefined, nowMs: number = Date.now()): PrelimBar | null {
  if (!f || f.preliminary !== true) return null;
  if (status && BLOCKED.includes(status)) return null;
  const today = new Date(nowMs).toLocaleDateString('en-CA', { timeZone: 'Africa/Cairo' });
  const m = /^(\d{4}-\d{2}-\d{2})T(\d{2}:\d{2})/.exec(f.built); if (!m || m[1] !== today || m[2] < '15:20') return null;
  if (String(f.date) !== today) return null;
  const a = f.bars[code]; if (!Array.isArray(a) || !a.length) return null;
  const r = a[a.length - 1]; if (!Array.isArray(r) || r.length < 5) return null;
  const date = String(r[0]); const pt = r[1] == null && r[2] == null && r[3] == null; const [o, h, l, c] = pt ? [Number(r[4]), Number(r[4]), Number(r[4]), Number(r[4])] : [r[1], r[2], r[3], r[4]].map(Number);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(date) || ![o, h, l, c].every(x => Number.isFinite(x) && x > 0) || h < Math.max(o, c, l) - 1e-9 || l > Math.min(o, c, h) + 1e-9) return null;
  if (date !== f.date || date !== today) return null;
  if (lastOfficial && date <= lastOfficial) return null;
  const v = r.length > 5 && r[5] != null && Number.isFinite(Number(r[5])) && Number(r[5]) >= 0 ? Number(r[5]) : null;
  const ut = r.length > 6 && Number.isFinite(Number(r[6])) && Number(r[6]) > 1e9 ? Number(r[6]) : null; // r[6] is the update time (epoch seconds), never volume
  return { date, o, h, l, c, v, pt, ut };
}
// One shared store for every screen: one load, one refresh timer, one tick for all subscribers (stock page, portfolio row, list rows, home panel).
// A failed refresh keeps the last good file; pickPrelim still re-checks today and the build time on every tick.
const subs = new Set<(n: number) => void>(); let shared: PF | null = null; let ver = 0; let timer: any = null;
const pull = () => load().then(x => { if (x) shared = x; ver++; subs.forEach(fn => fn(ver)); });
function usePrelimStore(off: boolean): PF | null {
  const [, setV] = useState(ver);
  useEffect(() => {
    if (off) return; subs.add(setV); setV(ver); pull();
    if (!timer) timer = setInterval(() => { pull(); }, 120000);
    return () => { subs.delete(setV); if (!subs.size && timer) { clearInterval(timer); timer = null; } };
  }, [off]);
  return off ? null : shared;
}
export function usePrelim(code: string, lastOfficial: string | null, status: string | undefined, off: boolean): PrelimBar | null {
  return pickPrelim(usePrelimStore(off), code, lastOfficial, status);
}
const pxf = (v: number) => (v >= 1 ? v.toFixed(2) : v.toFixed(3));
// Day and month only, the form the approved CPCI pilot sentence uses.
const ARDM = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر'];
const dmAr = (x: string) => (+x.slice(8, 10)) + ' ' + (ARDM[+x.slice(5, 7) - 1] || '');
// Compact line for list rows and the home panel: label, date, preliminary close. Same decimals as the row price. No volume, never the row price.
// Needs the last official date (otherwise hidden), takes the status from the status file (blocked statuses hidden), hides USD-priced codes, and hides itself when it equals the official last close.
export function PrelimTag({ code, lastOfficial, lastClose }: { code: string; lastOfficial?: string | null; lastClose?: number | null }) {
  const lpf = useLivePrices();
  const sv = useSV(); const sr = sv && sv.rows ? sv.rows[code] : null; const usd = !!(sv && sv.cur && sv.cur[code] === 'USD');
  const ok = typeof lastOfficial === 'string' && /^\d{4}-\d{2}-\d{2}/.test(lastOfficial);
  const p = usePrelim(code, ok ? String(lastOfficial).slice(0, 10) : null, sr ? sr.status : undefined, !ok || usd);
  const tv = useTvClose(code, ok ? String(lastOfficial).slice(0, 10) : null, !ok || usd || !!(sr && BLOCKED.includes(sr.status)));
  if (tv) return <TvLine tv={tv} at={lpf && (lpf as any).fetched_at_utc ? String((lpf as any).fetched_at_utc) : ''} />;
  if (!p || !/^\d{4}-\d{2}-\d{2}$/.test(p.date)) return null;
  if (typeof lastClose === 'number' && isFinite(lastClose) && pxf(lastClose) === pxf(p.c)) return null;
  return <small data-prelim-row="1" dir="rtl" style={{ display: 'block', color: '#b4bac4', fontSize: 12, lineHeight: 1.6 }}><span title={PRELIM_TIP} style={{ display: 'inline-block', border: '1px dashed #a5aab2', borderRadius: 8, padding: '0 6px', marginInlineEnd: 6, color: '#e6e9ee' }}>أولية</span>إقفال أولي بتاريخ {p.date.slice(8, 10) + '/' + p.date.slice(5, 7)}: <bdi dir="ltr">{pxf(p.c)}</bdi></small>;
}
export const PRELIM_TIP = 'شمعة أولية من TradingView';
const hm = (ut?: number | null) => (ut ? new Date(ut * 1000).toLocaleTimeString('en-GB', { timeZone: 'Africa/Cairo', hour: '2-digit', minute: '2-digit' }) : '');
export function PrelimNote({ p, line, code }: { p: PrelimBar; line?: boolean; code?: string }) {
  // CPCI wording pilot only (owner-approved 17 Dec 2026 18:15, go-ahead 19:42): data-not-here wording, no close claim.
  if (code === 'CPCI' && /^\d{4}-\d{2}-\d{2}$/.test(p.date)) return <p className="eg-note" style={{ margin: '8px 0', lineHeight: 1.9 }} data-prelim="1">دي قراءة من TradingView لجلسة {dmAr(p.date)}، مش إقفال معتمد في التطبيق.</p>;
  if (p.pt || line) return <p className="eg-note" style={{ margin: '8px 0', lineHeight: 1.9 }} data-prelim="1"><span title={PRELIM_TIP} style={{ display: 'inline-block', border: '1px dashed #a5aab2', borderRadius: 8, padding: '0 8px', marginInlineEnd: 6, color: '#e6e9ee' }}>أولي</span>{p.pt ? 'نقطة أولية' : 'خط أولي'} بتاريخ {arD(p.date)} من TradingView: إقفال أولي <bdi dir="ltr">{p.c}</bdi> جنيه{hm(p.ut) ? '، آخر تحديث للمصدر ' + hm(p.ut) : ''}. بتتبدل بإقفال البورصة الرسمي. {p.v == null ? 'الحجم مش معروف دلوقتي.' : 'الحجم أولي، ممكن يتغير.'} السعر في أول الصفحة من آخر لقطة سعر، والرقم ده إقفال أولي لنفس اليوم.</p>;
  return <p className="eg-note" style={{ margin: '8px 0', lineHeight: 1.9 }} data-prelim="1">
    <span title={PRELIM_TIP} style={{ display: 'inline-block', border: '1px dashed #a5aab2', borderRadius: 8, padding: '0 8px', marginInlineEnd: 6, color: '#e6e9ee' }}>أولي</span>
    شمعة أولية بتاريخ {arD(p.date)} من TradingView. فتح <bdi dir="ltr">{p.o}</bdi>، أعلى <bdi dir="ltr">{p.h}</bdi>، أقل <bdi dir="ltr">{p.l}</bdi>، إقفال أولي <bdi dir="ltr">{p.c}</bdi> جنيه{hm(p.ut) ? '، آخر تحديث للمصدر ' + hm(p.ut) : ''}. {p.v == null ? 'الحجم مش معروف دلوقتي.' : 'الحجم أولي، ممكن يتغير.'} السعر في أول الصفحة من آخر لقطة سعر، والرقم ده إقفال أولي لنفس اليوم.
  </p>;
}
export function PrelimPoint({ code, status }: { code: string; status: string | undefined }) {
  const p = usePrelim(code, null, status, false);
  if (!p || p.pt !== true) return null;
  return <div className="eg-note" style={{ margin: '8px 0' }} data-prelim-point="1"><b>نقطة أولية بتاريخ {arD(p.date)}:</b> إقفال أولي <bdi dir="ltr">{p.c}</bdi> جنيه من TradingView. مفيش تاريخ رسمي كفاية للسهم ده نعرض له شارت، وده رقم أولي. {p.v == null ? 'الحجم مش معروف دلوقتي.' : 'الحجم أولي، ممكن يتغير.'}</div>;
}

// idx/source_status.json: when the index source is blocked, idx-based lists and stock pages say so and never read as fresh.
let ssP: Promise<any> | null = null;
const loadSS = () => ssP || (ssP = fetch('idx/source_status.json?t=' + Math.floor(Date.now() / 60000), { cache: 'no-store' }).then(x => (x.ok ? x.json() : null)).catch(() => null));
// list banner tail: the count of stocks still on an older close, with singular and dual forms
export function staleTail(n: number): string {
  if (n === 1) return 'ما عدا سهم واحد لسه واقف عند إقفال أقدم، والتحديث لسه ما وصلش له.';
  if (n === 2) return 'ما عدا سهمين لسه واقفين عند إقفالات أقدم، والتحديث لسه ما وصلش لهم.';
  return 'ما عدا ' + n + ' أسهم لسه واقفة عند إقفالات أقدم، والتحديث لسه ما وصلش ليها.';
}
// The index file itself, dated: idx/source_status.json says when the index data last refreshed and whether the source is
// answering. List rows can carry newer closes (the portfolio patch) while the constituent list and its reference closes
// are older, so this line is about the index data, not the prices.
export function IdxDated({ snap }: { snap?: string }) {
  const [j, setJ] = useState<any>(null);
  const [votesD, setVotesD] = useState<string>('');
  const [sparkD, setSparkD] = useState<string>('');
  useEffect(() => { let on = true; fetch('idx/source_status.json', { cache: 'no-store' }).then(r => (r.ok ? r.json() : null)).catch(() => null).then(x => on && setJ(x)); return () => { on = false; }; }, []);
  useEffect(() => { let on = true;
    // ONE CALLER THE MEMO DID NOT COVER (main, 26 December 2026): this fetched store/index.json itself, without the
    // minute bucket, so it was the extra request QA counted and the one page that would keep reading the file behind the
    // cache's back the day the memo's answer changed. It reads the shared loader now, like the other eleven callers.
    loadStoreIndex().then((x: any) => { if (!on || !x || !x.rows) return; let m = ''; Object.keys(x.rows).forEach((k: string) => { const dd = String((x.rows[k] || {}).date || ''); if (dd > m) m = dd; }); if (m) setVotesD(m); }).catch(() => null);
    fetch('idx/spark.json', { cache: 'no-store' }).then(r => (r.ok ? r.json() : null)).catch(() => null).then((x: any) => { if (on && x && typeof x._asof === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(x._asof)) setSparkD(x._asof); }).catch(() => null);
    return () => { on = false; }; }, []);
  const blocked = !!(j && j.status === 'blocked');
  const behind = !!(sparkD && votesD && sparkD < votesD);
  if (!blocked && !behind) return null;
  const d = blocked ? String(j.last_ok || '').slice(0, 10) : '';
  if (blocked && !/^\d{4}-\d{2}-\d{2}$/.test(d)) return null;
  const sd = String(snap || '').slice(0, 10);
  if (blocked && sd && d >= sd) return null;
  const tail = <>{(votesD || sparkD) && ' '}{votesD ? 'الفحوص الفنية (فوق أو تحت متوسط 200 و50، والدايرة من 5) محسوبة على إقفال آخر جلسة عندنا، ' + arD(votesD) + '.' : ''}{sparkD ? ' الخط = إقفال آخر 30 جلسة لحد ' + arD(sparkD) + '.' : ''}</>;
  return <p className="eg-note" data-idx-dated="1" style={{ margin: '4px 0' }}>{blocked ? <>بيانات الفهرس (القايمة والإقفالات المرجعية) آخر تحديث {arD(d)}: مصدرها اليومي اتوقف عن الرد، والأسعار اللي فوق من آخر لقطة.</> : null}{tail}</p>;
}
export function IdxBlockedNote({ tv, live, cur, stale, own, storeAsOf }: { tv?: string; live?: boolean; cur?: string; stale?: number; own?: string; storeAsOf?: string }) {
  const [j, setJ] = useState<any>(null);
  useEffect(() => { let on = true; loadSS().then(x => on && setJ(x)); return () => { on = false; }; }, []);
  if (!j || j.status !== 'blocked' || live) return null;
  const rawD = String(j.last_ok || '').slice(0, 10);
  const ownD = /^\d{4}-\d{2}-\d{2}$/.test(String(own || '').slice(0, 10)) ? String(own).slice(0, 10) : '';
  const d = arD(tv && ownD && ownD > rawD ? ownD : rawD);
  // the official date the first clause names is the store's own as_of, never the intraday session date: with the intraday
  // close in hand the sentence used to read "the official date here is 9 December, and 09/12 has not arrived" on the same line.
  const stD = /^\d{4}-\d{2}-\d{2}$/.test(String(storeAsOf || '').slice(0, 10)) ? String(storeAsOf).slice(0, 10) : rawD; // a stock page names the stock's own date, never an older chain date
  // THE TV BRANCH IGNORED `own`, AND THAT WAS A CLAIM THE PAGE DISPROVED (24 December 2026). It printed «التاريخ الرسمي عندنا
  // لحد 26 نوفمبر 2026» above a close dated 30 November, on every stock whose own close is newer than the blocked index
  // chain. The later of the two dates leads, because it is the one that describes what is on the page, and when the two
  // differ the sentence says which is which: the stock's own close and the list's are different facts and one number
  // cannot tell a reader which he is looking at. With no own date the sentence is unchanged, and still true.
  return <p className="eg-note" role="status" data-idx-blocked="1" style={{ margin: '8px 0', border: '1px solid #e0a030', borderRadius: 10, padding: '8px 10px', color: '#e6e9ee' }}>{tv ? (stD ? 'التاريخ الرسمي عندنا لحد ' + arD(ownD && ownD > stD ? ownD : stD) + (ownD && ownD > stD ? ' للسهم ده (والقايمة لحد ' + arD(stD) + ')' : '') + '، و' : '') + 'لسه ما نزلش عندنا ' + tv.slice(8, 10) + '/' + tv.slice(5, 7) + '. إقفال ' + tv.slice(8, 10) + '/' + tv.slice(5, 7) + ' من TradingView.' : d ? (cur && stale && cur > rawD ? 'أسعار القايمة لحد إقفال ' + arD(cur) + '، ' + staleTail(stale) : ownD ? 'سعر إقفال السهم ده لسه واقف عند ' + arD(ownD) + '، والتحديث لسه ما وصلش له.' : 'أسعار إقفال القايمة لحد ' + d + '، والتحديث لسه ما وصلش') : 'تحديث أسعار القايمة لسه ما وصلش'}</p>;
}
