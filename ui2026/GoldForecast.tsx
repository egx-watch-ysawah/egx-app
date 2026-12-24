import React from 'react';
import { useLive, livePrice, useGoldSnap, fromHigh } from './GoldVisual';

// Gold opinion + forecasts as numbers and charts. Every target keeps its source, publish date and a confirmed/unconfirmed mark.
// Colors: green = target above today's price, red = below. Sign (+/−) and ▲▼ are always written too.
export type Tgt = { n: number; org: string; v: number; hi?: number; d: string; kind: string; pub: string; urls: [string, string][]; extra?: string };
export const STAMP = '27 نوفمبر 2026، 21:10 القاهرة';
// Reviewed list (main, 27 Nov 2026 21:10). Only these rows, each with its link.
export const TARGETS: Tgt[] = [
  { n: 1, org: 'ستاندرد تشارترد', v: 4000, d: '2027-02-20', kind: 'بعد 3 شهور', pub: 'توقع 20 نوفمبر', urls: [['المصدر (PDF)', 'https://www.sc.com/en/uploads/sites/66/content/docs/wm-weekly-market-view-staying-diversified-adding-us-mega-caps-20-november-2026.pdf']] },
  { n: 2, org: 'جولدمان ساكس', v: 4150, d: '2026-12-31', kind: 'آخر 2026', pub: '6 نوفمبر', urls: [['المصدر', 'https://www.miningweekly.com/article/goldman-sachs-trims-gold-forecasts-as-fed-stays-hawkish-2026-11-06']] },
  { n: 3, org: 'UBS', v: 4500, d: '2026-12-31', kind: 'آخر 2026', pub: '18 و21 نوفمبر', urls: [['المصدر 21 نوفمبر', 'https://www.investing.com/news/commodities-news/ubs-flags-further-gold-weakness-before-fed-ratecut-expectations-return-5043537'], ['المصدر 18 نوفمبر', 'https://www.boerse-express.com/news/articles/ubs-aktie-goldprognose-gesenkt-964375']] },
  { n: 4, org: 'ستاندرد تشارترد', v: 4500, d: '2027-11-20', kind: 'بعد 12 شهر', pub: 'توقع 20 نوفمبر', urls: [['المصدر (PDF)', 'https://www.sc.com/en/uploads/sites/66/content/docs/wm-weekly-market-view-staying-diversified-adding-us-mega-caps-20-november-2026.pdf']] },
  { n: 5, org: 'جي بي مورغان', v: 4500, hi: 4600, d: '2027-12-31', kind: 'آخر 2027', pub: '24 و27 نوفمبر', urls: [['كيتكو 27 نوفمبر', 'https://www.kitco.com/news/article/2026-11-27/gold-will-reach-4600oz-q4-2027-rates-fall-usd-gives-back-10-overvaluation'], ['رويترز 24 نوفمبر', 'https://www.tradingview.com/news/reuters.com%2C2026:newsml_L3N4751FV:0-jp-morgan-cuts-base-metals-outlook-sees-gold-at-4-500-by-end-2027/']] },
  { n: 6, org: 'جولدمان ساكس', v: 4650, d: '2027-12-31', kind: 'آخر 2027', pub: '17 نوفمبر', urls: [['المصدر', 'https://www.kitco.com/news/article/2026-11-17/gold-will-reclaim-5600oz-2028-rate-cuts-bring-western-investors-back']], extra: 'مخاطر ذكرها جولدمان: 4,585 لو الفيدرالي رفع 4 مرات، و4,265 لو 300 طن خرجت من الصناديق' },
  { n: 7, org: 'UBS', v: 5000, d: '2027-12-31', kind: 'آخر 2027', pub: '18 و21 نوفمبر', urls: [['المصدر', 'https://www.investing.com/news/commodities-news/ubs-flags-further-gold-weakness-before-fed-ratecut-expectations-return-5043537']], extra: 'في الطريق: مارس 4,200 · يونيو 4,600 · سبتمبر 4,800' },
  { n: 8, org: 'جولدمان ساكس', v: 5600, d: '2028-12-31', kind: 'آخر 2028، بشرط تخفيض الفايدة', pub: '17 نوفمبر', urls: [['المصدر', 'https://www.kitco.com/news/article/2026-11-17/gold-will-reclaim-5600oz-2028-rate-cuts-bring-western-investors-back']] },
];
const WB_URL = 'https://www.worldbank.org/en/news/press-release/2026/10/28/commodity-markets-outlook-october-2026';
export const WB = [{ y: 2026, v: 4600 }, { y: 2027, v: 4250 }, { y: 2028, v: 4000 }];
const MON = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر'];
const adt = (iso: string) => { const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso); return m ? Number(m[3]) + ' ' + MON[Number(m[2]) - 1] + ' ' + m[1] : iso; };
const n0 = (v: number) => Math.round(v).toLocaleString('en-US');
const pc = (v: number) => (v > 0 ? '▲ +' : v < 0 ? '▼ ناقص ' : '') + Math.abs(v).toFixed(0) + '%';
const cl = (v: number) => (v > 0 ? 'up' : v < 0 ? 'dn' : 'gr');
// Every macro reading carries its own as-of date, and a date that is not today says so instead of looking like this morning's (9 Dec 2026).
const asOfAr = (d: string, today: string) => arD(d) + (d === today ? '' : ' · مش النهارده');
const T = (iso: string) => Date.parse(iso + 'T00:00:00Z');
// The last successful read, written by scripts/gold_price.py and committed by the live loop. It is a dated read, never a stand-in constant.
const LAST_URL = 'https://raw.githubusercontent.com/egx-watch-ysawah/egx-app/main/gold/last_price.json';
let LAST_P: Promise<{ p: number; at: string } | null> | null = null;
const loadLast = (): Promise<{ p: number; at: string } | null> => LAST_P || (LAST_P = fetch(LAST_URL + '?t=' + Date.now(), { cache: 'no-store' }).then(r => (r.ok ? r.json() : null)).catch(() => null).then((j: any) => (j && j.kind === 'gold-last-price' && typeof j.price === 'number' && j.price > 0 && typeof j.read_at_utc === 'string') ? { p: j.price, at: j.read_at_utc } : null));
const lastReadAr = (iso: string) => { const t = Date.parse(iso); if (!isFinite(t)) return ''; try { return new Intl.DateTimeFormat('ar-EG', { timeZone: 'Africa/Cairo', day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' }).format(new Date(t)); } catch (e) { return ''; } };

// ---- gold/macro.json (scheduled Action: Fed rate, real yield, dollar index, meeting odds, key levels) ----
type Macro = { builtAt: string; builtAtTs?: number; fedRate: { lower: number; upper: number; through: string }; realYield: { value: number; through: string }; dollarIndex: { value: number; through: string };
  fedWatch: null | { meeting: string; hikeProb: number; contract?: string; contractThrough: string; effThrough?: string; effRate?: number; derived: boolean };
  levels: { hi20: number; lo20: number; hi5: number; lo5: number; through: string } };
// Read from raw.githubusercontent (like live_prices.json): bot commits with GITHUB_TOKEN do not trigger the publish workflow,
// so same-origin dist copies would go stale; raw serves the latest commit immediately.
const MACRO_URL = 'https://raw.githubusercontent.com/egx-watch-ysawah/egx-app/main/gold/macro.json';
const NEWS_URL = 'https://raw.githubusercontent.com/egx-watch-ysawah/egx-app/main/gold/news.json';
let MAC_P: Promise<Macro | null> | null = null;
const loadMacro = (): Promise<Macro | null> => MAC_P || (MAC_P = fetch(MACRO_URL + '?t=' + Date.now(), { cache: 'no-store' }).then(r => (r.ok ? r.json() : null)).catch(() => null).then((j: any) =>
  j && j.kind === 'gold-macro'
  && j.fedRate && j.fedRate.lower > 0 && j.fedRate.upper >= j.fedRate.lower && j.fedRate.upper < 15 && /^\d{4}-\d{2}-\d{2}$/.test(j.fedRate.through)
  && j.realYield && j.realYield.value >= 0 && j.realYield.value < 10 && /^\d{4}-\d{2}-\d{2}$/.test(j.realYield.through)
  && j.dollarIndex && j.dollarIndex.value > 50 && j.dollarIndex.value < 250 && /^\d{4}-\d{2}-\d{2}$/.test(j.dollarIndex.through)
  && j.levels && j.levels.lo5 > 0 && j.levels.lo5 <= j.levels.hi5 && j.levels.hi5 <= j.levels.hi20 && j.levels.lo20 <= j.levels.lo5 && j.levels.hi20 < 20000
  && (j.fedWatch === null || (j.fedWatch && j.fedWatch.hikeProb >= 0 && j.fedWatch.hikeProb <= 100 && /^\d{4}-\d{2}-\d{2}$/.test(j.fedWatch.meeting)))
  ? j as Macro : null));
// The macro job runs twice a day, at 00:50 and 14:50 Cairo (22:50Z and 12:50Z). A file built on an earlier Cairo day
// means today's run did not land, and the numbers under it belong to the earlier day. Saying so is the page's job: the
// price at the top of the tab carries today's stamp, so an unrefreshed macro figure beside it reads as this morning's
// unless the page names its own date. Returns the Cairo date the file belongs to when it is stale, otherwise null.
const MACRO_STALE_H = 3; // a file built an hour or two ago is last night's run, not a missed one
export const macroStaleDay = (m: Macro | null | undefined, now = Date.now()): string | null => {
  if (!m) return null;
  const t = Number(m.builtAtTs) || Date.parse(String(m.builtAt || '').replace(' ', 'T') + ':00+02:00');
  if (!isFinite(t) || now - t <= MACRO_STALE_H * 3600e3) return null;
  const day = (x: number) => new Intl.DateTimeFormat('en-CA', { timeZone: 'Africa/Cairo' }).format(new Date(x));
  const built = day(t);
  return built === day(now) ? null : built;
};
export function useMacro(): Macro | null | undefined {
  const [m, setM] = React.useState<Macro | null | undefined>(undefined);
  React.useEffect(() => { let on = true; loadMacro().then(x => on && setM(x)); return () => { on = false; }; }, []);
  return m;
}

const READ_MAX_MS = 24 * 3600 * 1000;
// Why there is no price, when the reason is a read we have but cannot use.
const reasonNoPx = (g: { oldRead?: string }) => g.oldRead ? 'آخر قراءة كانت ' + g.oldRead + '، أقدم من 24 ساعة' : 'قراءة السعر مش متاحة دلوقتي';
const whyNoPx = (g: { oldRead?: string }) => g.oldRead ? 'آخر قراءة أقدم من 24 ساعة، فمفيش مقارنة بالأهداف' : 'السعر مش متاح دلوقتي، فمفيش مقارنة بالأهداف';
export function useGoldPx(): { p: number | null; src: string; live: boolean; oldRead?: string } {
  const l = useLive(); const { snap } = useGoldSnap();
  const [last, setLast] = React.useState<{ p: number; at: string } | null | undefined>(undefined);
  React.useEffect(() => { let on = true; loadLast().then(x => on && setLast(x)); return () => { on = false; }; }, []);
  const lp = livePrice(l, snap);
  if (lp && lp.live && lp.p > 0) return { p: lp.p, src: lp.src, live: true };
  // No live read: show the last successful one with its own stamp, so an old number reads as old. No read at all: no price.
  // A read older than a day is not a price any more, so it is dropped and the page says why instead of showing it.
  if (last) { const t = Date.parse(last.at); if (isFinite(t) && Date.now() - t <= READ_MAX_MS) return { p: last.p, src: 'آخر قراءة ' + lastReadAr(last.at), live: false }; return { p: null, src: '', live: false, oldRead: lastReadAr(last.at) }; }
  return { p: null, src: '', live: false };
}

export function ForecastChart({ px, why }: { px: number | null; why?: string }) {
  const has = px != null && isFinite(px); const pv = has ? (px as number) : 0;
  const W = 360, H = 250, L = 38, R = 8, Tp = 12, B = 26;
  const t0 = Date.now(), t1 = T('2028-12-31') + 20 * 864e5;
  const lo = 3400, hi = 5800;
  const x = (t: number) => L + ((t - t0) / (t1 - t0)) * (W - L - R);
  const y = (v: number) => Tp + (1 - (v - lo) / (hi - lo)) * (H - Tp - B);
  const byDate: Record<string, Tgt[]> = {};
  TARGETS.forEach(a => { (byDate[a.d] = byDate[a.d] || []).push(a); });
  const pos = (a: Tgt) => { const g = byDate[a.d]; const i = g.indexOf(a); return x(T(a.d)) + (i - (g.length - 1) / 2) * 21 - (a.d === '2028-12-31' ? 14 : 0); };
  const yrs = ['2027-01-01', '2028-01-01', '2029-01-01'];
  const lv = (v: number, below: boolean) => <g key={v}><line x1={L} x2={W - R} y1={y(v)} y2={y(v)} stroke="#a5aab2" strokeWidth="1" strokeDasharray="1 3" /><text x={W - R} y={y(v) + (below ? 12 : -4)} textAnchor="end" fontSize="10" fill="#b4bac4">{n0(v)}</text></g>;
  return <svg className="gf-svg" viewBox={`0 0 ${W} ${H}`} role="img" aria-label="سعر الذهب دلوقتي ومستويات وأهداف منشورة بتواريخها" dir="ltr" style={{ direction: 'ltr', unicodeBidi: 'isolate' }}>
    {[4000, 4500, 5000, 5500].map(v => <g key={v}><line x1={L} x2={W - R} y1={y(v)} y2={y(v)} stroke="#1e252f" /><text x={L - 4} y={y(v) + 3} textAnchor="end" fontSize="10" fill="#a5aab2">{n0(v)}</text></g>)}
    <text x={L - 4} y={y(3500) + 3} textAnchor="end" fontSize="10" fill="#a5aab2">3,500</text>
    {yrs.map(d => <g key={d}><line x1={x(T(d))} x2={x(T(d))} y1={Tp} y2={H - B} stroke="#1e252f" strokeDasharray="2 3" /><text x={x(T(d)) - 4} y={H - 8} textAnchor="end" fontSize="10" fill="#a5aab2">{Number(d.slice(0, 4)) - 1}</text></g>)}
    {lv(5405, true)}
    {lv(4000, true)}
    {lv(3500, true)}
    {has ? <><line x1={L} x2={W - R} y1={y(pv)} y2={y(pv)} stroke="#edeef0" strokeDasharray="5 4" />
    <text x={W - R} y={y(pv) - 4} textAnchor="end" fontSize="10.5" fill="#edeef0">{n0(pv)}</text>
    <circle cx={L} cy={y(pv)} r="4.5" fill="#edeef0" /></> : <text x={W / 2} y={H / 2} textAnchor="middle" fontSize="11" fill="#b4bac4">{why || 'السعر مش متاح دلوقتي، فمفيش مقارنة بالأهداف'}</text>}
    {TARGETS.map(a => { const cx = pos(a); const mid = a.hi ? (a.v + a.hi) / 2 : a.v; const col = !has ? '#a5aab2' : mid > pv ? '#25b896' : '#de575b'; const cy = y(mid);
      return <g key={a.n}>
        {a.hi ? <line x1={cx} x2={cx} y1={y(a.hi)} y2={y(a.v)} stroke={col} strokeWidth="5" strokeLinecap="round" opacity=".55" /> : null}
        <circle cx={cx} cy={cy} r="9" fill={col} stroke={col} strokeWidth="1.6" />
        <text x={cx} y={cy + 3.5} textAnchor="middle" fontSize="10" fontWeight="700" fill="#0b0f12">{a.n}</text></g>; })}
  </svg>;
}

const Key = ({ px }: { px: number | null }) => <><p className="gf-key lv"><span><b>• • •</b> 5,405 قمة إقفال (29 يناير) من GoldPrice.com (سعر فوري)، من إقفال لإقفال</span><span><b>• • •</b> 4,000 كان دعم، اتكسر 23 أكتوبر</span><span><b>• • •</b> 3,500 قاع 20 نوفمبر (سعر فوري): إقفال 3,538، أقل سعر في اليوم 3,503</span><span><b>- - -</b> السعر دلوقتي{px != null ? ' ' + n0(px) : ' مش متاح'}</span></p>{px != null ? <p className="gf-key"><span><b className="up">أخضر</b> أعلى من السعر · <b className="dn">أحمر</b> أقل</span></p> : null}</>;
// The "targets above today's price" line is a fact about the price, so it is derived from the price, and it is not said at all without one.
const targetsAbove = (px: number | null) => px == null ? '' : TARGETS.every(a => a.v > px) ? ' وأهداف آخر 2026 أعلى من السعر دلوقتي' : TARGETS.every(a => a.v <= px) ? ' وأهداف آخر 2026 تحت السعر دلوقتي' : ' وأهداف آخر 2026 ' + TARGETS.filter(a => a.v > px).length + ' منها فوق السعر دلوقتي والباقي تحته';
const cairoDay = () => T(new Intl.DateTimeFormat('en-CA', { timeZone: 'Africa/Cairo' }).format(new Date()));
// US releases the card counts down to. The date is the fact; the day count and the passed wording are computed
// from it, so a row never counts backwards past its own date.
// The events and their lines come from gold_news_events.json. There is no literal list and no fallback: a list in this
// file was complete when it was written and stale the moment an event passed, and a fallback would be the same trap with
// a longer fuse. An event whose line is not written prints that, never a status word.
import NEWS from '../gold_news_events.json';

// The two calls the Fed row makes, kept pure so a test can hold them: whether the effective rate the odds are
// measured against sits inside the band in force, and what a given probability is allowed to be called.
// A probability of exactly 50 is not a view in either direction: the market is split, and the row says so.
export const oddsHonest = (band: { lower: number; upper: number }, effRate: number) =>
  Number.isFinite(effRate) && effRate >= band.lower && effRate <= band.upper;
export const oddsWord = (p: number) => (p > 50 ? 'السوق شايف رفع' : p === 50 ? 'السوق منقسم' : 'السوق شايف تثبيت');

// Overview block: price now, US rate, next event, chart. No verdict, no strength rating.
export function VerdictVisual() {
  const g = useGoldPx();
  const m = useMacro();
  const dd = (d: string) => { const n = Math.round((T(d) - cairoDay()) / 864e5); return n >= 0 ? String(n) : '-' };
  const cairoToday = new Intl.DateTimeFormat('en-CA', { timeZone: 'Africa/Cairo' }).format(new Date());
  const fw0 = m && m.fedWatch ? m.fedWatch : null;
  // Odds are only honest before the decision: the statement lands at 21:00 Cairo on the meeting's second day, so
  // odds are shown only while the meeting is still ahead, and once it has passed the row states what was decided.
  // Odds are also only honest while the effective rate they are measured against is current: the odds are
  // (post-meeting implied rate - FRED DFF effective rate) / 25bp, so while DFF's observation is older than the band in
  // force, a decision already taken reads as a fresh hike priced at 100%. Keyed on the dates, not on a day count, so
  // the row returns by itself the moment FRED publishes and nobody has to notice.
  // The test is on the value, not on the date: FRED's DFF series lags the target-band series by a business day,
  // so a date comparison hid the row on ordinary days. What the guard was built for is an effective rate that
  // sits outside the band in force (3.89 under a 4.00-4.25 band read as a fresh hike priced at 100%); that is
  // what this catches, and a rate inside the band means the odds are measured against the band in force.
  const dffCurrent = !!(m && fw0 && oddsHonest(m.fedRate, Number((fw0 as any).effRate)));
  const fw = fw0 && fw0.meeting > cairoToday && dffCurrent ? fw0 : null;
  const ldec = m && (m as any).lastDecision && /^\d{4}-\d{2}-\d{2}$/.test(String((m as any).lastDecision.date)) && (m as any).lastDecision.date <= cairoToday ? (m as any).lastDecision : null;
  const meetD = fw ? fw.meeting : ldec ? ldec.date : null; // no meeting date when the macro file is missing: an absent date is honest, a fixed one is not
  const wdLine = (d: string) => new Intl.DateTimeFormat('ar-EG', { weekday: 'long', timeZone: 'Africa/Cairo' }).format(new Date(d + 'T12:00:00Z')) + ' ' + arD(d);
  const staleDay = macroStaleDay(m);
  const macroStamp = (b: string) => { const m = /^(\d{4}-\d{2}-\d{2})[ T](\d{2}:\d{2})/.exec(b || ''); return m ? arD(m[1]) + ' ' + m[2] : ''; };
const decWord = (d: any) => { const bp = Number(d.changeBp) || 0; const band = Number(d.lower).toFixed(2) + '–' + Number(d.upper).toFixed(2) + '%'; return (bp > 0 ? 'رفع ' + bp + ' نقطة أساس' : bp < 0 ? 'خفض ' + Math.abs(bp) + ' نقطة أساس' : 'تثبيت') + ' · ' + band; };
  return <section className="gd-card gf" id="gld-verdict"><h3>الذهب بالأرقام</h3>
    {staleDay ? <p className="gld-stale">أرقام الفايدة والدولار مش اتحدثت النهارده · الأرقام اللي تحت من {arD(staleDay)}.</p> : null}
    <div className="gf-t3 two">
      <span><i>سعر الأونصة دلوقتي</i><b className="gr" dir="ltr">{g.p == null ? 'مش متاح' : g.p.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</b><em>{g.p == null ? reasonNoPx(g) : 'دولار · ' + (g.live ? 'gold-api لايف' : g.src)}</em></span>
      <span><i>الفايدة الأمريكية</i><b className="gr" dir="ltr">{m ? m.fedRate.lower.toFixed(2) + '–' + m.fedRate.upper.toFixed(2) + '%' : 'مش متاحة'}</b><em>{m ? asOfAr(m.fedRate.through, cairoToday) : 'قراءة الفايدة مش متاحة دلوقتي'}</em></span>
    </div>
    <div className="gf-evs">
      <div className="gf-e3">{fw && meetD && <span className="gf-dd"><b dir="ltr">{dd(meetD)}</b><small>يوم</small></span>}
        <div><b>{'قرار الفيدرالي' + (meetD ? ' · ' + wdLine(meetD) : '')}</b>
          {fw ? <>
            <div className="gf-rf"><b dir="ltr" className="gr">{'~' + fw.hikeProb + '%'}</b><small>احتمال الرفع: {oddsWord(fw.hikeProb)} (محسوبة من عقود الفايدة {fw.contract || ''}، {arD(fw.contractThrough)})</small></div>
            <div className="gf-bt gf-p" dir="ltr"><div className="gf-bf" style={{ width: fw.hikeProb + '%' }} /></div>
            {fw.hikeProb > 50 ? <p className="gf-e">الفايدة العالية بتضغط على الذهب.</p> : null}</>
          : ldec ? <div className="gf-rf"><b dir="ltr" className="gr">{decWord(ldec)}</b></div>
          : <div className="gf-rf"><small>مفيش نسبة دلوقتي</small></div>}
        </div></div>
      {(NEWS as any).events.map((e: any) => { const past = T(e.date) < cairoDay(); return <div className="gf-e3 s" key={e.date}>
        {past ? null : <span className="gf-dd"><b dir="ltr">{dd(e.date)}</b><small>يوم</small></span>}
        <div><b>{e.name_ar}</b><small>{wdLine(e.date)}{past ? '' : ' · ' + (e.time_ar || '15:30 القاهرة')}</small>
          {past ? (e.written && e.line_ar ? <p className="gf-e">{e.line_ar}</p> : <p className="gf-e">الخط بتاع الحدث ده لسه مش مكتوب.</p>) : null}</div></div>; })}
    </div>
    {m && macroStamp(m.builtAt) ? <p className="gf-ex">أرقام الفايدة والدولار من ملف اتحدّث {macroStamp(m.builtAt)} بتوقيت القاهرة.</p> : null}
    <h4 className="gf-h">السعر ومستويات وأهداف الجهات</h4>
    <ForecastChart px={g.p} why={g.p == null ? whyNoPx(g) : undefined} /><Key px={g.p} />
    <p className="gf-ex">الأرقام بتواريخها في تبويب التوقعات. أهداف الجهات مش توقعنا.</p>
  </section>;
}

export function ForecastBoard() {
  const g = useGoldPx();
  return <div className="gf">
    <GoldRange />
    <section className="gd-card"><h3>أهداف الجهات (مش توقعنا)</h3>
      <p className="gf-ex">آراء جهات منشورة، بتواريخها. آخر مراجعة {STAMP}.</p>
      <ForecastChart px={g.p} why={g.p == null ? whyNoPx(g) : undefined} /><Key px={g.p} />
      <p className="gf-p">البنوك كتبت أهدافها وهي عارفة إن الفيدرالي هيرفع الفايدة (جولدمان واليو بي إس ذكروا الرفع صراحة)، وقالوا إن الذهب هيفضل تحت ضغط الأول، والصعود مربوط بتوقف الرفع وبدء التخفيض في 2027.</p>
      <p className="gf-p">دي آراء بنوك بتواريخها، مش توقعنا.{targetsAbove(g.p)} والمصادر ما شرحتش إزاي هتوصل لها. القرار قرارك.</p>
      {g.p != null ? <div className="gf-tb">{[...TARGETS].sort((x, y) => (x.d < y.d ? 1 : x.d > y.d ? -1 : x.n - y.n)).map(a => {
        const mid = a.hi ? (a.v + a.hi) / 2 : a.v; const gp = (mid / g.p - 1) * 100;
        return <div className="gf-tr" key={a.n}>
          <span className={'gf-n f ' + cl(gp)}>{a.n}</span>
          <div className="gf-m"><b>{a.org}</b><span dir="ltr" className="gf-v1">{a.hi ? n0(a.v) + ' – ' + n0(a.hi) : n0(a.v)}</span></div>
          <div className="gf-g"><b className={cl(gp)} dir="ltr">{a.hi ? pc((a.v / g.p - 1) * 100) + ' / ' + pc((a.hi / g.p - 1) * 100) : pc(gp)}</b><small>{adt(a.d)}</small></div>
          <p className="gf-e">{a.kind}{a.pub ? ' · ' + a.pub : ''} · {a.urls.map(([t, u], i) => <React.Fragment key={u}>{i ? ' · ' : ''}<a href={u} target="_blank" rel="noreferrer">{t}</a></React.Fragment>)}</p>{a.extra ? <p className="gf-e">{a.extra}</p> : null}
        </div>; })}
        <div className="gf-tr wb"><span className="gf-n na">-</span>
          <div className="gf-m"><b>البنك الدولي</b><span className="gf-wb" dir="ltr">{WB.map(w => <span key={w.y}><i>{w.y}</i><b>{n0(w.v)}</b></span>)}</span></div>
          <p className="gf-e">متوسط السنة كلها، مش سعر يوم (28 أكتوبر). مش على الرسم. <a href={WB_URL} target="_blank" rel="noreferrer">المصدر</a></p></div>
      </div> : <p className="gf-ex">السعر مش متاح دلوقتي، فمش بنحسب فرق كل هدف عن السعر.</p>}
      {g.p != null ? <p className="gf-ex">النسبة = الفرق عن السعر الآن ({g.live ? 'لايف' : g.src}). تاريخ "بعد 3 شهور" محسوب من تاريخ النشر.</p> : null}
    </section>
    <GoldFooter />
  </div>;
}

export const GOLD_SKIN3 = `
.gf h3{margin:0 0 8px}.gf-h{margin:14px 0 4px!important;color:#edeef0!important;font-size:14px!important}
.gf-v{display:flex;flex-direction:column;gap:8px}.gf-r{background:#0b0f12;border-radius:12px;padding:10px 12px;display:flex;flex-direction:column;gap:4px}
.gf-k{font-size:12px;color:#a5aab2}.gf-pill{align-self:flex-start;font-size:15px;color:#edeef0;border-radius:999px;padding:4px 12px;border:1px solid #1e252f;background:#111822}.gf-pill.up{color:#25b896;border-color:#25b89655}
.gf-r p,.gf-ex{margin:0;font-size:12px!important;line-height:1.55!important;color:#b4bac4}.gf-ex.warn{color:#de575b}
.gf-meter{display:flex;gap:4px;direction:ltr;align-self:flex-start}.gf-meter i{width:34px;height:8px;border-radius:4px;background:#1e252f}.gf-meter i.on{background:#b4bac4}
.gf-t3{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;margin:10px 0}.gf-t3.one{grid-template-columns:1fr}.gf-t3 span{display:flex;flex-direction:column;align-items:center;text-align:center;gap:2px;background:#0b0f12;border-radius:10px;padding:8px 4px}
.gf-t3 i{font-style:normal;font-size:11.5px;color:#a5aab2}.gf-t3 b{font-size:20px;font-variant-numeric:tabular-nums;color:#edeef0}.gf-t3 b.up{color:#25b896}.gf-t3 b.dn{color:#de575b}.gf-t3 em{font-style:normal;font-size:11px;color:#a5aab2;line-height:1.4}
.gf-svg{width:100%;height:auto;display:block;margin:6px 0;background:#0b0f12;border-radius:10px}
.gf-key{display:flex;flex-wrap:wrap;gap:6px 12px;margin:2px 0 8px!important;font-size:11.5px!important;color:#b4bac4}.gf-key span{display:inline-flex;align-items:center;gap:5px}.gf-key i{width:12px;height:12px;border-radius:50%;display:inline-block;border:1.6px solid #25b896}.gf-key i.f{background:#25b896}.gf-key i.h{border-style:dashed}.gf-key .up{color:#25b896}.gf-key .dn{color:#de575b}
.gf-tb{display:flex;flex-direction:column}.gf-tr{display:grid;grid-template-columns:30px 1fr auto;column-gap:10px;align-items:center;padding:10px 0;border-top:1px solid #1e252f}.gf-tr:first-child{border-top:0}
.gf-n{width:26px;height:26px;border-radius:50%;display:inline-flex;align-items:center;justify-content:center;font-size:12px;font-weight:700;border:1.6px solid}.gf-n.f.up{background:#25b896;color:#0b0f12;border-color:#25b896}.gf-n.f.dn{background:#de575b;color:#0b0f12;border-color:#de575b}.gf-n.h{color:#edeef0;border-style:dashed}.gf-n.h.up{border-color:#25b896}.gf-n.h.dn{border-color:#de575b}
.gf-m{display:flex;flex-direction:column;gap:1px;min-width:0}.gf-m b{font-size:13.5px;color:#edeef0}.gf-v1{font-size:19px;font-weight:700;color:#edeef0;font-variant-numeric:tabular-nums;text-align:end}
.gf-g{display:flex;flex-direction:column;align-items:flex-end;gap:1px}.gf-g b{font-size:14px;font-variant-numeric:tabular-nums}.gf-g b.up{color:#25b896}.gf-g b.dn{color:#de575b}.gf-g small{font-size:11px;color:#a5aab2}
.gf-e{grid-column:1/-1;margin:2px 0 0!important;font-size:11.5px!important;line-height:1.5!important;color:#a5aab2}.gf-e a{color:#b4bac4;text-decoration:underline;display:inline-flex;align-items:center;min-height:44px}
.gf-ev{display:flex;flex-direction:column;gap:8px}.gf-e3{display:flex;gap:10px;background:#0b0f12;border-radius:12px;padding:10px}.gf-e3>div{flex:1 1 auto;min-width:0}
.gf-dd{flex:0 0 56px;min-height:56px;display:flex;flex-direction:column;align-items:center;justify-content:center;background:#111822;border-radius:10px}.gf-dd b{font-size:26px;color:#edeef0;font-variant-numeric:tabular-nums}.gf-dd small{font-size:11px;color:#a5aab2}
.gf-e3>div>b{font-size:14px;color:#edeef0;display:block}.gf-e3>div>small{font-size:11.5px;color:#a5aab2;display:block}.gf-rf{display:flex;align-items:baseline;gap:8px;flex-wrap:wrap;margin-top:4px}.gf-rf b{font-size:17px}.gf-rf b.gr{color:#edeef0}.gf-rf b.na{color:#a5aab2;font-size:14px}.gf-rf small{font-size:11px;color:#a5aab2}
.gf-bars{display:flex;flex-direction:column;gap:8px;margin-bottom:8px}.gf-b{display:grid;grid-template-columns:96px 1fr 48px;gap:8px;align-items:center;font-size:12px;color:#b4bac4}.gf-b b{font-size:13px;color:#edeef0;font-variant-numeric:tabular-nums;text-align:end}
.gf-bt{position:relative;height:10px;background:#1e252f;border-radius:5px;overflow:hidden}.gf-bf{height:100%;background:#a5aab2;border-radius:5px}.gf-bt u{position:absolute;top:0;bottom:0;width:2px;background:#edeef0}
`;
export const GOLD_SKIN3B = `
.gf-lk{display:flex;flex-wrap:wrap;align-items:center;gap:0 10px}
.gf-t3 .gf-w{grid-column:1/-1}
.gf-wb{display:flex;gap:6px}.gf-wb span{display:flex;flex-direction:column;align-items:center;background:#0b0f12;border-radius:8px;padding:4px 8px}.gf-wb i{font-style:normal;font-size:11px;color:#a5aab2}.gf-wb b{font-size:15px;color:#edeef0}
.gf-key.lv{flex-direction:column;gap:3px}.gf-key.lv b{color:#a5aab2;letter-spacing:1px;margin-inline-end:4px}
.gf-evs{display:flex;flex-direction:column;gap:8px}.gf-e3.s{align-items:center}.gf-e3.s .gf-dd{padding:6px 0}
.gf-t3.two{grid-template-columns:1fr 1fr}.gf-p{margin:6px 0}.gf-v1.sm{font-size:13px;text-align:start}.gf-n.na{border:0;color:#a5aab2}.gf-foot{padding:6px 2px}
`;

const F = (u: string, t: string) => <a href={u} target="_blank" rel="noreferrer">{t}</a>;
export function GoldFooter() { return <p className="gf-ex gf-foot">ده رأي الجهات، مش توقعنا.<br />بنحدث لما الجهة تنشر رقم جديد.<br />مش نصيحة، والقرار قرارك.</p>; }
// Rest of the gold tab: only dated, sourced numbers. No opinion lines, no backtests.

// Same-window scenario panel. Reads gold/scenario.json (daily Action). Past co-movement only, never a forecast.
type ScnSet = { n: number; upOf10: number; median: number; p10: number; p90: number };
type Scn = { goldThrough: string; dollarThrough: string; windowDays: number; from: string; dollarMove20d: number; dollarMoveFrom: string; dollarUp: ScnSet; dollarDown: ScnSet;
  // the same-window current reading (24 December 2026): both legs on one window, and the gold's own last close kept apart from it
  goldMove20d?: number; windowFrom?: string; windowTo?: string; goldLiveThrough?: string };
let SCN_P: Promise<Scn | null> | null = null;
const okSet = (x: any) => x && [x.n, x.upOf10, x.median, x.p10, x.p90].every((v: any) => typeof v === 'number' && isFinite(v)) && x.n >= 300 && x.p10 <= x.median && x.median <= x.p90;
const loadScn = (): Promise<Scn | null> => SCN_P || (SCN_P = fetch('gold/scenario.json?t=' + Date.now(), { cache: 'no-store' }).then(r => (r.ok ? r.json() : null)).catch(() => null).then((j: any) =>
  j && j.kind === 'same-window' && okSet(j.dollarUp) && okSet(j.dollarDown) && typeof j.dollarMove20d === 'number' && /^\d{4}-\d{2}-\d{2}$/.test(j.goldThrough) && /^\d{4}-\d{2}-\d{2}$/.test(j.dollarThrough) ? j as Scn : null));
const dAge = (iso: string) => Math.floor((Date.now() - Date.parse(iso + 'T00:00:00Z')) / 864e5);
const AXL = -10, AXH = 12;
const sp = (v: number) => (v > 0 ? '+' : v < 0 ? 'ناقص ' : '') + Math.abs(v).toFixed(1) + '%';
function ScnBlock({ title, s, px }: { title: string; s: ScnSet; px: number }) {
  const X = (v: number) => ((Math.max(AXL, Math.min(AXH, v)) - AXL) / (AXH - AXL) * 100) + '%';
  const k = Math.round(s.upOf10); const col = s.median > 0 ? '#25b896' : '#de575b';
  return <div className="sc-b">
    <div className="sc-h"><b>{title}</b><span className="sc-n" dir="ltr" style={{ color: s.upOf10 >= 5 ? '#25b896' : '#de575b' }}>{s.upOf10.toFixed(1)} / 10</span></div>
    <div className="sc-d" dir="ltr">{Array.from({ length: 10 }, (_, i) => <i key={i} className={i < k ? 'u' : 'd'}>{i < k ? '▲' : '▼'}</i>)}</div>
    <div className="sc-r" dir="ltr"><div className="sc-ln" /><div className="sc-z" style={{ left: X(0) }} />
      <div className="sc-rg" style={{ left: X(s.p10), width: 'calc(' + X(s.p90) + ' - ' + X(s.p10) + ')' }} />
      <div className="sc-m" style={{ left: X(s.median), background: col }} /></div>
    <div className="sc-t" dir="ltr"><span>{sp(s.p10)}</span><b style={{ color: col }}>{sp(s.median)}</b><span>{sp(s.p90)}</span></div>
  </div>;
}
// What the panel can honestly say, decided in one place so a test can read it without a DOM. Two questions, kept apart:
// is the file current at all (the old 10-day test), and is the dollar leg current RELATIVE to the gold (the H.10 weekly
// lag is five days; a gap of more than a week means the dollar series stopped, not that it is a week behind). The second
// question exists because a failed dollar fetch keeps the previous dollar part on purpose, and a number that is a week
// older than the gold beside it must print an absence, not itself.
export function scnView(s: Scn | null): { state: 'none' | 'old' | 'behind' | 'ok'; lagDays: number; why: string } {
  if (!s) return { state: 'none', lagDays: 0, why: 'الحساب مش جاهز دلوقتي (ملف الأرقام ما اتحملش)' };
  const wTo = s.windowTo || s.dollarThrough;
  const lag = s.goldLiveThrough && /^\d{4}-\d{2}-\d{2}$/.test(s.goldLiveThrough) ? Math.max(0, dAge(wTo) - dAge(s.goldLiveThrough)) : 0;
  if (dAge(s.goldThrough) > 10 || dAge(s.dollarThrough) > 10) return { state: 'old', lagDays: lag, why: 'البيانات قديمة: الذهب لحد ' + arD(s.goldThrough) + '، الدولار لحد ' + arD(s.dollarThrough) };
  if (lag > 7) return { state: 'behind', lagDays: lag, why: 'الدولار مش متاح للفترة الحالية: آخر قراءة للدولار ' + arD(wTo) + ' والذهب لحد ' + arD(s.goldLiveThrough || '') + '، فرق ' + lag + ' يوم، أكتر من تأخير النشر الأسبوعي.' };
  return { state: 'ok', lagDays: lag, why: '' };
}
export function GoldScenario() {
  const [s, setS] = React.useState<Scn | null | undefined>(undefined);
  const g = useGoldPx();
  React.useEffect(() => { let on = true; loadScn().then(x => on && setS(x)); return () => { on = false; }; }, []);
  if (s === undefined) return null;
  const v = scnView(s); const wTo = s ? (s.windowTo || s.dollarThrough) : '';
  const stale = v.state !== 'ok';
  return <section className="gd-card sc"><style>{SCN_CSS}</style><h3>الدولار والذهب في نفس الشهر</h3>
    {stale ? <div className="sc-na"><b>لسه مش موجود</b><span>{v.why}</span></div> : s && <>
      <p className="gf-e">اللي حصل فعلًا في شهور (20 يوم تداول) الدولار اتحرك فيها، مش توقع. كل خانة شهر، والشريط من أقل 10% لأعلى 10%، والنقطة الوسيط.</p>
      <div className="sc-t2"><span className="sc-i"><i>الدولار في نفس الـ20 يوم</i><b dir="ltr">{(s.dollarMove20d > 0 ? '▲ +' : s.dollarMove20d < 0 ? '▼ ناقص ' : '') + Math.abs(s.dollarMove20d).toFixed(2)}%</b><em>لحد {arD(wTo)}</em></span>
        {typeof s.goldMove20d === 'number' ? <span className="sc-i"><i>الذهب في نفس الـ20 يوم</i><b dir="ltr">{(s.goldMove20d > 0 ? '▲ +' : s.goldMove20d < 0 ? '▼ ناقص ' : '') + Math.abs(s.goldMove20d).toFixed(2)}%</b><em>لحد {arD(wTo)}</em></span>
          : g.p != null ? <span className="sc-i"><i>الذهب الآن</i><b dir="ltr">{n0(g.p)}</b><em>{g.live ? 'لايف' : g.src}</em></span> : <span className="sc-i"><i>الذهب الآن</i><b>مش متاح</b><em>{reasonNoPx(g)}</em></span>}</div>
      {g.p != null ? <><ScnBlock title="الدولار طلع من 1% لـ 4%" s={s.dollarUp} px={g.p} />
      <ScnBlock title="الدولار نزل أكتر من 1%" s={s.dollarDown} px={g.p} /></> : null}
      <p className="gf-e">ذهب: عقود كوميكس الآجلة (Yahoo) · دولار: Fed H.10 (DTWEXBGS) · الفترة من {arD(s.windowFrom || s.dollarMoveFrom)} لـ {arD(wTo)} على الطرفين · {s.dollarUp.n} و{s.dollarDown.n} فترة من {s.from.slice(0, 4)}. مش نصيحة.</p></>}
  </section>;
}
const arD = (iso: string) => { const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso); const M = ['يناير','فبراير','مارس','أبريل','مايو','يونيو','يوليو','أغسطس','سبتمبر','أكتوبر','نوفمبر','ديسمبر']; return m ? Number(m[3]) + ' ' + M[Number(m[2]) - 1] + ' ' + m[1] : iso; };
const SCN_CSS = `.sc-b{border-top:1px solid #1e252f;margin-top:12px;padding-top:12px}.sc-h{display:flex;justify-content:space-between;align-items:baseline;gap:8px}.sc-h b{font-size:14px;color:#edeef0}.sc-n{font-size:24px;font-weight:700;white-space:nowrap}
.sc-d{display:flex;gap:3px;margin:8px 0}.sc-d i{font-style:normal;font-size:11px;flex:1;height:28px;border-radius:6px;display:flex;align-items:center;justify-content:center}.sc-d i.u{background:#25b89626;color:#25b896}.sc-d i.d{background:#de575b26;color:#de575b}
.sc-r{position:relative;height:30px;margin:6px 0 2px}.sc-ln{position:absolute;top:14px;left:0;right:0;height:2px;background:#1e252f}.sc-z{position:absolute;top:2px;width:2px;height:26px;background:#a5aab2}.sc-rg{position:absolute;top:10px;height:10px;border-radius:5px;background:#3a4350}.sc-m{position:absolute;top:7px;width:16px;height:16px;border-radius:50%;margin-left:-8px;border:2px solid #111822}
.sc-t{display:flex;justify-content:space-between;font-size:12px;color:#b4bac4}.sc-t b{font-size:13px}.sc-t2{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin:10px 0}.sc-i{background:#0b0f12;border-radius:10px;padding:10px;text-align:center;display:flex;flex-direction:column;gap:2px}.sc-i i{font-style:normal;font-size:11.5px;color:#b4bac4}.sc-i b{font-size:19px;color:#edeef0}.sc-i em{font-style:normal;font-size:11px;color:#a5aab2}
.sc-na{border:1px dashed #3a4350;border-radius:10px;padding:14px;text-align:center;display:flex;flex-direction:column;gap:4px}.sc-na b{font-size:18px;color:#b4bac4}.sc-na span{font-size:12px;color:#a5aab2}`;

// Price-range panel. Range = lognormal 80% band from EWMA volatility (computed daily in gold/scenario.json -> range), applied to the LIVE price. A range, not a direction.
type Rng = { sigmaDaily: number; sigmaAnnual: number; goldThrough: string; inside20: number; inside60: number; calibFrom: string };
let RNG_P: Promise<Rng | null> | null = null;
const loadRng = (): Promise<Rng | null> => RNG_P || (RNG_P = fetch('gold/scenario.json?t=' + Date.now(), { cache: 'no-store' }).then(r => (r.ok ? r.json() : null)).catch(() => null).then((j: any) => {
  const r = j && j.range; return r && [r.sigmaDaily, r.sigmaAnnual, r.inside20, r.inside60].every((v: any) => typeof v === 'number' && isFinite(v)) && r.sigmaDaily > 0.2 && r.sigmaDaily < 10 && /^\d{4}-\d{2}-\d{2}$/.test(r.goldThrough) ? r as Rng : null; }));
const ZR = 1.2816;
function RangeBar({ label, H, r, px, lo0, hi0 }: { label: string; H: number; r: Rng; px: number; lo0: number; hi0: number }) {
  const sg = r.sigmaDaily / 100 * Math.sqrt(H); const lo = px * Math.exp(-ZR * sg), hi = px * Math.exp(ZR * sg);
  const X = (v: number) => ((v - lo0) / (hi0 - lo0) * 100);
  return <div className="rg-b"><div className="rg-h"><b>{label}</b></div>
    <div className="rg-bar" dir="ltr"><div className="rg-f" style={{ left: X(lo) + '%', width: (X(hi) - X(lo)) + '%' }} /><div className="rg-p" style={{ left: X(px) + '%' }} /></div>
    <div className="rg-n" dir="ltr"><span className="dn"><small>أقل سعر ممكن</small><b>{n0(lo)}</b><small>{'ناقص ' + Math.abs((lo / px - 1) * 100).toFixed(1) + '%'}</small></span><span className="rg-c"><b>{n0(px)}</b><small>السعر دلوقتي</small></span><span className="up"><small>أعلى سعر ممكن</small><b>{n0(hi)}</b><small>{'+' + ((hi / px - 1) * 100).toFixed(1) + '%'}</small></span></div></div>;
}
export function GoldRange() {
  const [r, setR] = React.useState<Rng | null | undefined>(undefined);
  const g = useGoldPx();
  React.useEffect(() => { let on = true; loadRng().then(x => on && setR(x)); return () => { on = false; }; }, []);
  if (r === undefined) return null;
  const noPx = g.p == null; const stale = !r || dAge(r.goldThrough) > 10 || noPx;
  return <section className="gd-card sc"><style>{SCN_CSS + RG_CSS}</style><h3>الذهب ممكن يزيد ويقل لحد كام</h3>
    {stale ? <div className="sc-na"><b>لسه مش موجود</b><span>{noPx ? 'سعر الذهب مش متاح دلوقتي، فمفيش مدى نحسبه.' : r ? 'البيانات قديمة: الذهب لحد ' + arD(r.goldThrough) : 'الحساب مش جاهز دلوقتي (ملف الأرقام ما اتحملش)'}</span></div> : r && (() => {
      const hi60 = g.p * Math.exp(ZR * r.sigmaDaily / 100 * Math.sqrt(60)), lo60 = g.p * Math.exp(-ZR * r.sigmaDaily / 100 * Math.sqrt(60));
      const pad = (hi60 - lo60) * 0.04; const lo0 = lo60 - pad, hi0 = hi60 + pad;
      return <>
        <p className="gf-e">ده مش توقع إنه يطلع ولا ينزل، ومش نصيحة.</p>
        <RangeBar label="شهر (20 يوم تداول)" H={20} r={r} px={g.p} lo0={lo0} hi0={hi0} />
        <RangeBar label="3 شهور (60 يوم تداول)" H={60} r={r} px={g.p} lo0={lo0} hi0={hi0} />
        <div className="sc-t2"><span className="sc-i"><i>تقلب الذهب دلوقتي</i><b>حوالي <bdi dir="ltr">{Math.round(r.sigmaAnnual)}%</bdi> في السنة</b><em>{r.sigmaDaily.toFixed(2)}% في اليوم</em></span>
          <span className="sc-i"><i>فضل بين الأقل والأعلى تاريخيًا</i><b dir="ltr">{Math.round(r.inside20)}% / {Math.round(r.inside60)}%</b><em>شهر / 3 شهور · من {r.calibFrom.slice(0, 4)}</em></span></div>
        <p className="gf-e">في أغلب الشهور الذهب فضل بين أقل وأعلى سعر زي دول. سعر الذهب: {g.live ? 'لايف، ' : ''}{g.src} · التقلب من إقفالات عقود كوميكس (Yahoo) لحد {arD(r.goldThrough)}.</p>
        <details className="rg-det"><summary>إزاي أقل وأعلى سعر دول بيتحسبوا؟</summary>
          <div className="rg-dv"><div><small>أيام هادية</small><div className="rg-bar" dir="ltr"><div className="rg-f" style={{ left: '38%', width: '24%' }} /><div className="rg-p" style={{ left: '50%' }} /></div><b>الفرق أصغر</b></div>
            <div><small>أيام متقلبة</small><div className="rg-bar" dir="ltr"><div className="rg-f" style={{ left: '12%', width: '76%' }} /><div className="rg-p" style={{ left: '50%' }} /></div><b>الفرق أكبر</b></div></div>
          <p><b>إيه اللي بيحرك الذهب؟</b> الفايدة الأمريكية (لما تطلع الذهب بيضغط عليه في العادة)، والدولار (لما يقوى الذهب بيتأثر)، والأحداث: الحروب، الأخبار، وقرارات البنوك المركزية.</p>
          <p><b>طب ليه مش بنتوقع منهم؟</b> جربناهم على سنين فاتت، ولا واحد منهم لوحده قدر يتوقع الذهب هيطلع ولا هينزل. عشان كده مش بنخمّن الاتجاه.</p>
          <p><b>بنحسبها إزاي؟</b> من حركة الذهب الفعلية الأيام اللي فاتت، دلوقتي حوالي <bdi dir="ltr">{r.sigmaDaily.toFixed(1)}%</bdi> في اليوم، والأيام القريبة وزنها أكتر. الحركة دي فيها أثر الفايدة والدولار والأحداث أصلًا.</p>
          <p><b>لما الأخبار تسخن؟</b> الذهب بيتحرك أكتر، فالفرق بين أقل وأعلى سعر بيكبر لوحده. ولما الدنيا تهدى بيصغر. وبتتحدث تلقائي كل يوم.</p>
          <p><b>اتجربت صح؟</b> من <bdi dir="ltr">{r.calibFrom.slice(0, 4)}</bdi> الذهب فضل بين أقل وأعلى سعر <bdi dir="ltr">{Math.round(r.inside20)}%</bdi> من الشهور (شهر) و<bdi dir="ltr">{Math.round(r.inside60)}%</bdi> (3 شهور). يعني مرات طلع بره أقل وأعلى سعر دول. مش بيقول هيطلع ولا هينزل.</p>
          <p><b>تتابعهم فين؟</b> لوحتا الفايدة والدولار تحت على تاب الذهب.</p></details></>; })()}
  </section>;
}
const RG_CSS = `.rg-det{margin-top:12px;background:#0b0f12;border-radius:12px}.rg-det summary{min-height:44px;display:flex;align-items:center;justify-content:space-between;padding:0 14px;font-size:14px;color:#b4bac4;cursor:pointer;list-style:none}.rg-det summary::-webkit-details-marker{display:none}.rg-det summary::after{content:'+';font-size:18px}.rg-det[open] summary::after{content:'−'}.rg-det>p{margin:0;padding:8px 14px;font-size:13px;line-height:1.7;color:#b4bac4}.rg-det>p b{color:#edeef0}.rg-det>p:last-child{padding-bottom:14px}.rg-dv{display:grid;grid-template-columns:1fr 1fr;gap:10px;padding:4px 14px 8px}.rg-dv small{display:block;font-size:12px;color:#a5aab2}.rg-dv b{font-size:12.5px;color:#edeef0}.rg-dv .rg-bar{background:#111822;margin:6px 0}.rg-b{margin-top:12px}.rg-h b{font-size:13px;color:#edeef0}.rg-bar{position:relative;height:26px;margin:8px 0 6px;background:#0b0f12;border-radius:13px}.rg-f{position:absolute;top:4px;height:18px;border-radius:9px;background:linear-gradient(90deg,#de575b55,#3a4350 40%,#3a4350 60%,#25b89655)}.rg-p{position:absolute;top:0;width:3px;height:26px;margin-left:-1px;background:#edeef0;border-radius:2px}
.rg-n{display:grid;grid-template-columns:1fr auto 1fr;align-items:start;gap:6px}.rg-n span{display:flex;flex-direction:column;gap:1px}.rg-n span:first-child{align-items:flex-start}.rg-n span:last-child{align-items:flex-end}.rg-c{align-items:center}.rg-n b{font-size:20px}.rg-n small{font-size:12px;color:#b4bac4}.rg-n .dn b{color:#de575b}.rg-n .up b{color:#25b896}.rg-n .rg-c b{color:#edeef0}`;

export function GoldFacts() {
  const m = useMacro();
  const today = new Intl.DateTimeFormat('en-CA', { timeZone: 'Africa/Cairo' }).format(new Date());
  // No macro file, no numbers: the card says the readings are not available rather than printing a last-known value that reads as this morning's.
  return <div className="gf">
    <section className="gd-card"><h3>الفايدة والدولار</h3>
      {!m ? <p className="gf-e">قراءات الفايدة والدولار مش متاحة دلوقتي، فمش بنعرض أرقام.</p> : <div className="gf-t3">
        <span className="gf-w"><i>الفايدة الأمريكية</i><b dir="ltr">{m.fedRate.lower.toFixed(2) + '–' + m.fedRate.upper.toFixed(2) + '%'}</b><em>{asOfAr(m.fedRate.through, today)}</em></span>
        <span><i>العائد الحقيقي</i><b dir="ltr">{m.realYield.value.toFixed(2) + '%'}</b><em>{asOfAr(m.realYield.through, today)}</em></span>
        <span><i>مؤشر الدولار الواسع (مش DXY)</i><b dir="ltr">{m.dollarIndex.value.toFixed(2)}</b><em>{asOfAr(m.dollarIndex.through, today)}</em></span>
      </div>}
      {m ? <p className="gf-e gf-lk"><span>الفايدة: آخر رفع 9 ديسمبر</span>{F('https://www.federalreserve.gov/newsevents/pressreleases/monetary20261209a.htm', 'الفيدرالي')}<span>العائد الحقيقي</span>{F('https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_real_yield_curve', 'Treasury')}<span>الدولار</span>{F('https://www.federalreserve.gov/releases/h10/current/', 'Fed H.10 (DTWEXBGS)')}</p> : null}
    </section>
    <GoldScenario />
    <section className="gd-card"><h3>شراء البنوك المركزية</h3>
      <div className="gf-bars">
        <div className="gf-b"><span>الربع التالت 2026</span><div className="gf-bt" dir="ltr"><div className="gf-bf" style={{ width: '100%' }} /></div><b dir="ltr">321</b></div>
        <div className="gf-b"><span>متوسط الربع في 5 سنين</span><div className="gf-bt" dir="ltr"><div className="gf-bf" style={{ width: (227 / 321 * 100) + '%' }} /></div><b dir="ltr">227</b></div>
      </div>
      <div className="gf-t3 two"><span><i>من أول السنة</i><b dir="ltr">675</b><em>طن، تقدير</em></span><span><i>المعلن منهم</i><b dir="ltr">120</b><em>طن، من الـ321</em></span></div>
      <p className="gf-e gf-lk"><span>بالطن، تقدير مجلس الذهب العالمي (يوليو لسبتمبر 2026)، والباقي غير معلن</span>{F('https://www.gold.org/goldhub/research/gold-demand-trends/gold-demand-trends-q3-2026/central-banks', 'WGC')}</p>
    </section>
    <details className="gd-more gd-card"><summary>المصادر</summary><ul className="gd-bl">
      <li>{F('https://www.goldprice.com/gold-price-today/2026-11-25', 'GoldPrice.com')}: القمة 5,405.00 (29 يناير) وأدنى إقفال 3,538.19 (20 نوفمبر)، إقفال يومي.</li>
      <li>{F('https://www.reuters.com/world/china/asia-gold-india-gold-premiums-decadal-high-china-demand-undeterred-by-price-rise-2026-01-30/', 'رويترز')}: أعلى سعر لحظي 5,594.82 (29 يناير).</li>
      <li>gold-api.com: السعر الفوري. CoinGecko (PAXG): خط 90 يوم. ExchangeRate-API: الدولار. OANDA عبر TradingView: الشارت.</li>
    </ul></details>
    <GoldFooter />
  </div>;
}

// ---- المضارب: short-horizon board. Range + levels only; no direction call, so it can never contradict the macro panel. ----
export function SpecBoard() {
  const g = useGoldPx();
  const m = useMacro();
  const [r, setR] = React.useState<Rng | null | undefined>(undefined);
  React.useEffect(() => { let on = true; loadRng().then(x => on && setR(x)); return () => { on = false; }; }, []);
  return <div className="gf">
    <section className="gd-card sc"><style>{SCN_CSS + RG_CSS}</style><h3>مدى الأسبوع</h3>
      {r === undefined ? null : (!r || dAge(r.goldThrough) > 10 || g.p == null) ? <div className="sc-na"><b>لسه مش موجود</b><span>{g.p == null ? 'سعر الذهب مش متاح دلوقتي، فمفيش مدى نحسبه.' : r ? 'البيانات القديمة: الذهب لحد ' + arD(r.goldThrough) : 'الحساب مش جاهز دلوقتي (ملف الأرقام ما اتحملش)'}</span></div> : (() => {
        const sg5 = r.sigmaDaily / 100 * Math.sqrt(5);
        const hi5r = g.p * Math.exp(ZR * sg5), lo5r = g.p * Math.exp(-ZR * sg5);
        const pad = (hi5r - lo5r) * 0.06;
        return <>
          <p className="gf-e">ده مش توقع إنه يطلع ولا ينزل، ومش نصيحة. للمدى الأطول شوف تاب المستثمر.</p>
          <RangeBar label="أسبوع (5 أيام تداول)" H={5} r={r} px={g.p} lo0={lo5r - pad} hi0={hi5r + pad} />
          <p className="gf-e">نفس طريقة حساب مدى الشهر، على أسبوع. المدى القصير بيتأثر بالأخبار لحظة بلحظة: تابع تاب الأخبار، والأحداث في تاب الذهب.</p></>; })()}
    </section>
    <section className="gd-card sc"><style>{SCN_CSS}</style><h3>أعلى وأقل سعر قبل كده</h3>
      {m === undefined ? null : !m ? <div className="sc-na"><b>لسه مش موجود</b><span>ملف الأرقام ما اتحملش</span></div> : <>
        <div className="sc-t2">
          <span className="sc-i"><i>آخر أسبوع</i><b dir="ltr">{n0(m.levels.lo5)} – {n0(m.levels.hi5)}</b><em>أقل – أعلى سعر</em></span>
          <span className="sc-i"><i>آخر 4 أسابيع</i><b dir="ltr">{n0(m.levels.lo20)} – {n0(m.levels.hi20)}</b><em>أقل – أعلى سعر</em></span>
        </div>
        <p className="gf-e">من عقود كوميكس الآجلة (مش السعر الفوري، والآجلة بتتداول أعلى من الفوري) لحد {arD(m.levels.through)}. دي مناطق السعر ارتد منها أو وقف عندها الفترة اللي فاتت، مش توقع إنه هيرتد منها تاني.</p></>}
    </section>
    <GoldFooter />
  </div>;
}

// ---- الأخبار: gold/news.json (hourly Action, Google News RSS). Headlines as published, each with source and Cairo time. ----
type News = { builtAt: string; builtAtTs?: number; items: { t: string; u: string; s: string; at: string; lang: string }[] };
let NEWS_P: Promise<News | null> | null = null;
const loadNews = (): Promise<News | null> => NEWS_P || (NEWS_P = fetch(NEWS_URL + '?t=' + Date.now(), { cache: 'no-store' }).then(r => (r.ok ? r.json() : null)).catch(() => null).then((j: any) =>
  j && j.kind === 'gold-news' && Array.isArray(j.items) && j.items.length >= 5 && j.items.every((x: any) => x && typeof x.t === 'string' && x.t.length > 3 && /^https:\/\//.test(x.u) && /^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$/.test(x.at))
  ? j as News : null));
export function NewsBoard() {
  const [nw, setNw] = React.useState<News | null | undefined>(undefined);
  React.useEffect(() => { let on = true; loadNews().then(x => on && setNw(x)); return () => { on = false; }; }, []);
  if (nw === undefined) return null;
  return <div className="gf">
    <section className="gd-card sc"><style>{SCN_CSS + NEWS_CSS}</style><h3>أخبار الذهب</h3>
      {!nw ? <div className="sc-na"><b>الأخبار مش متاحة دلوقتي</b><span>ملف الأخبار ما اتحملش</span></div> : <>
        <p className="gf-e">عناوين زي ما نُشرت، من جوجل نيوز (عربي وإنجليزي)، بنراجعها كل ساعة · آخر تغيير في العناوين <bdi dir="ltr">{nw.builtAt}</bdi>. العناوين رأي ناشريها مش رأي التطبيق، وعنوان مش معناه إنه مؤكد، والقرار قرارك.</p>
        {nw.items.map((x, i) => <div className="gld-item gn-i" key={i}>
          <a href={x.u} target="_blank" rel="noreferrer" dir={x.lang === 'ar' ? 'rtl' : 'ltr'}>{x.t}</a>
          <small>{x.s ? x.s + ' · ' : ''}{arD(x.at.slice(0, 10))}، <bdi dir="ltr">{x.at.slice(11)}</bdi> القاهرة</small>
        </div>)}
      </>}
    </section>
    <p className="gf-ex gf-foot">العناوين رأي ناشريها مش رأي التطبيق.<br />مش نصيحة، والقرار قرارك.</p>
  </div>;
}
const NEWS_CSS = `.gn-i a{display:block;font-size:13.5px;line-height:1.6;color:#edeef0;text-decoration:none;padding:2px 0;min-height:44px}.gn-i a:active{color:#e8c14a}.gn-i small{display:block;font-size:11.5px;color:#8c9bb3;margin-top:2px}`;
