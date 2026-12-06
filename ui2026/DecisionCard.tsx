import {guarded} from '../valuationGuard';
import {ClosedValuation} from './ClosedValuation';
import React, { useEffect, useState } from 'react';
import { applyTemplatePb } from '../multiples';
import { useStatus, useCur } from './StockStatus';
import { useLiveQ } from './LivePrice';
import { loadSlim, slimOf } from '../rangesSlim';
import { provisionalView, DIRECTION_WITHHELD_LINE } from '../rangewords';
import { isLiveCode } from '../livepx';

// Decision card for one stock, inside the الفني tab. Reads the same fair-value file the fair-value tab reads.
const DAYS = ['الأحد', 'الاتنين', 'التلات', 'الأربع', 'الخميس', 'الجمعة', 'السبت'];
const MONTHS = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر'];
const dateAr = (iso: string) => {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(iso || '')); if (!m) return '';
  const d = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3]));
  return DAYS[d.getUTCDay()] + ' ' + (+m[3]) + ' ' + MONTHS[+m[2] - 1] + ' ' + m[1];
};
const f2 = (v: number) => (v < 0 ? 'ناقص ' : '') + Math.abs(v).toFixed(Math.abs(v) < 1 ? 3 : 2);
const N = ({ v }: { v: number }) => (v < 0 ? <bdi>ناقص <bdi dir="ltr">{f2(Math.abs(v))}</bdi></bdi> : <bdi dir="ltr">{f2(v)}</bdi>);
let cache: Promise<any> | null = null;
const ld: Record<string, Promise<any>> = {};
// pb files: a failed or slow fetch is retried quickly (3 tries, 8 s each, default caching) and never cached as "no file"; only a real 404 means the stock has no card.
const FAILED = 'fail';
const sleep = (ms: number) => new Promise(r => setTimeout(r, ms));
const ploadRaw = (c: string): Promise<any> => ld['pb/' + c] || (ld['pb/' + c] = (async () => {
  for (let i = 0; i < 3; i++) {
    try { const ac = new AbortController(); const t = setTimeout(() => ac.abort(), 8000); const r = await fetch('studies_rest/studies_rest/pb/' + c + '.json?t=' + Date.now(), { signal: ac.signal, priority: 'high' } as any); clearTimeout(t); if (r.ok) return await r.json(); if (r.status === 404) return null; } catch { /* retry */ }
    await sleep(300 * (i + 1));
  }
  delete ld['pb/' + c]; return FAILED;
})());
// the study file is cached, the store-driven part (flagged withholding, template redraw) is applied on every read so a row that returns to normal clears it
const pload = (c: string): Promise<any> => ploadRaw(c).then(j => (j && j !== FAILED && typeof j === 'object' ? applyTemplatePb(c, j) : j));
const load = (f: string) => ld[f] || (ld[f] = fetch('studies_rest/studies_rest/' + f, { cache: 'no-store' }).then(r => (r.ok ? r.json() : null)).catch(() => null));

const CSS = `
.dc{background:#111822;border:1px solid #1e252f;border-radius:14px;padding:14px;margin:10px 0;color:#dbdde1;direction:rtl}
.dc-top{display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap}
.dc-t{font-size:16px;font-weight:700;color:#fff}
.dc-tag{font-size:12px;border:1px solid #454950;color:#a5aab2;border-radius:10px;padding:2px 8px;white-space:nowrap}
.dc-fresh{display:inline-block;font-size:12.5px;color:#b4bac4;background:#0b0f12;border:1px solid #1e252f;border-radius:10px;padding:4px 10px;margin:8px 0 2px}
.dc-px{font-size:26px;font-weight:700;color:#fff;margin:6px 0 0}.dc-px small{font-size:13px;color:#a5aab2;font-weight:400;margin-inline-start:6px}
.dc-rg{font-size:14px;line-height:1.8;color:#dbdde1;margin:6px 0 0}.dc-rg b{color:#fff}
.dc-bar{position:relative;direction:ltr;height:10px;background:#0b0f12;border:1px solid #1e252f;border-radius:6px;margin:22px 4px 6px}
.dc-span{position:absolute;top:2px;bottom:2px;background:#2b323c;border-radius:4px}
.dc-ov{position:absolute;top:-1px;bottom:-1px;background:#6a717c;border-radius:5px}
.dc-pt{position:absolute;top:-8px;bottom:-8px;width:3px;background:#fff;border-radius:2px}
.dc-pl{position:absolute;top:-26px;transform:translateX(-50%);font-size:12px;color:#fff;white-space:nowrap}
.dc-ax{display:flex;justify-content:space-between;direction:ltr;font-size:12px;color:#a5aab2;margin:0 4px}
.dc-leg{font-size:12px;color:#b4bac4;line-height:1.8;margin:6px 0 0;display:flex;gap:12px;flex-wrap:wrap}
.dc-leg i{display:inline-block;width:12px;height:8px;border-radius:3px;margin-inline-end:5px;vertical-align:middle}
.dc-v{margin:12px 0 4px;padding:10px 12px;border:1px solid #454950;border-radius:10px;background:#0b0f12;font-size:15px;line-height:1.8;color:#fff;font-weight:700}
.dc-v span{display:block;font-size:12.5px;font-weight:400;color:#b4bac4}
.dc ol{margin:8px 0 0;padding-inline-start:20px;font-size:13.5px;line-height:1.9;color:#dbdde1}
.dc ol li{margin:3px 0}
.dc-ft{font-size:12px;line-height:1.8;color:#a5aab2;margin:10px 0 0}
`;

// P/B-only card (one comparison, weaker than the two-method cards). Reads studies_rest/pb/<CODE>.json.
const PBCSS = `
.dc-pbt{font-size:12px;border:1px solid #454950;color:#b4bac4;border-radius:10px;padding:2px 8px;white-space:nowrap}
.dc-pbt.w{border-color:#de575b;color:#e8898c}
.dc-det{margin:10px 0 0}.dc-det summary{min-height:44px;display:flex;align-items:center;font-size:13px;color:#b4bac4;cursor:pointer}
.dc-det ul{margin:0;padding-inline-start:20px;font-size:12.5px;line-height:1.9;color:#b4bac4}
`;
const nameOf = (p: any) => (p && (p.name_ar || p.name) ? (p.name_ar || p.name) : <bdi dir="ltr">{p && p.code}</bdi>);
const peerLabel = (m: 'pb' | 'pe') => (m === 'pe' ? 'P/E' : 'P/B');
const peerCode = (p: any) => { const c = p && p.code ? String(p.code) : ''; if (c) return c.toUpperCase(); const nm = String((p && (p.name_ar || p.name)) || '').trim(); if (/^[A-Z0-9]{3,6}$/.test(nm)) return nm; const m = nm.match(/\(([A-Z]{3,6})\)/); return m ? m[1] : ''; };
const peerVal = (p: any, m: 'pb' | 'pe') => (p && typeof (m === 'pe' ? p.pe : p.pb) === 'number' ? Number(m === 'pe' ? p.pe : p.pb) : null);
const peerMetricOf = (peers: any): 'pb' | 'pe' => { const a = Array.isArray(peers) ? peers : []; const hb = a.some((p: any) => p && typeof p.pb === 'number'); const he = a.some((p: any) => p && typeof p.pe === 'number'); return !hb && he ? 'pe' : 'pb'; };
const loadNames = () => ld['company_names'] || (ld['company_names'] = fetch('company_names.json', { cache: 'no-store' }).then(function (r) { return r.ok ? r.json() : {}; }).catch(function () { return {}; }));
function useNameMap(): any { const [m, setM] = React.useState<any>(null); React.useEffect(function () { let on = true; loadNames().then(function (x: any) { if (on) setM(x || {}); }); return function () { on = false; }; }, []); return m; }
// one peer list for every card: the summary counts exactly the rows it prints, names come from the one canonical map, and the label is the metric the card studies
function PeerList({ peers, metric }: { peers: any; metric: 'pb' | 'pe' }) {
  const map = useNameMap();
  if (!map) return null;
  const rows = (Array.isArray(peers) ? peers : []).filter(function (p: any) { return p && p.applied !== false && peerVal(p, metric) != null && !!(map[peerCode(p)] || peerCode(p) || p.name_ar || p.name); });
  if (!rows.length) return null;
  const nm = function (p: any) { return map[peerCode(p)] || p.name_ar || p.name || peerCode(p); };
  const anyTicker = rows.some(function (p: any) { return !map[peerCode(p)] && !p.name_ar && !p.name; });
  return <details className="dc-det" open><summary>الشركات المقارنة ({rows.length})</summary><ul>{rows.map(function (p: any, i: number) { return <li key={i}>{nm(p)}: {peerLabel(metric)} <N v={peerVal(p, metric) as number} /> مرة{(() => { const dd = p.date ? dateAr(String(p.date)).split(' ').slice(1).join(' ') : ''; return dd ? ' (' + dd + ')' : ''; })()}{p.used_in_range === false ? '، مستبعدة من النطاق' : ''}{p.weak_comparable === true ? '، مقارنة ضعيفة' : ''}</li>; })}</ul>{anyTicker ? <p className="pd" style={{ margin: '6px 0 0' }}>الشركات اللي ملهاش اسم عربي في الجدول بتظهر بكودها.</p> : null}</details>;
}

const LEVEL: Record<string, string> = { industry: 'من نفس النشاط', sector: 'من قطاع أوسع مش نفس النشاط', industry_small: 'من نفس النشاط، وعددهم قليل', sector_small: 'من قطاع أوسع مش نفس النشاط، وعددهم قليل' };
const NOR = (st: string, ms: string) => (st === 'non_egp' ? 'النطاق بالجنيه بس، والسهم ده بيتداول بالدولار.'
  : st === 'no_feed' ? 'السهم مش موجود في بيانات السوق اللي بنقارن بيها.'
  : st === 'no_group' ? 'تصنيف نشاط السهم في بيانات السوق، فمنعرفش نقارنه بمين.'
  : /book value/.test(ms) ? 'القيمة الدفترية للسهم. مفيش قوائم مالية ولا رقم ليها في بيانات السوق، فمقدرناش نحسب نطاق.'
  : /peers/.test(ms) ? 'شركات مقارنة. أقل من شركتين في نفس القطاع عندهم P/B، فمفيش نطاق نحسبه.'
  : 'سبب النقص مش متسجل، فمفيش نطاق نحسبه.');

// numbers with a percent sign stay left-to-right inside Arabic text
const T = (t: any) => String(t == null ? '' : t).split(/(\d[\d.,]*%)/).map((x, i) => (i % 2 ? <bdi key={i} dir="ltr">{x}</bdi> : x));
// the six individually studied stocks (file carries its own Arabic lines); the card only lays them out
function LegacyFinal6({ d, price, pdt, prev, style, head, foot, stl, stlTr, nt, src }: { d: any; price: number | null; pdt: string; prev?: number; style: any; head: any; foot: any; stl?: string; stlTr?: boolean; nt?: boolean; src?: string }) {
  const cw = useCur(String(d.code || '')).word || 'جنيه';
  const [slimR, setSlimR] = useState<any>(null); useEffect(() => { let on = true; Promise.resolve(loadSlim()).then((x: any) => on && setSlimR(x)).catch(() => {}); return () => { on = false; }; }, []);
  const prov = provisionalView(slimOf(slimR, String(d.code || ''))); // data flags price_provisional / direction_withheld, null on old data
  const lq = useLiveQ(isLiveCode(String(d.code || '')) ? String(d.code) : ''); const liveOn = !!lq && !lq.stale && !lq.over; // live block above: this card speaks of the close, so 'السعر' never carries two numbers
  const rg = d.range && typeof d.range.low === 'number' && typeof d.range.high === 'number' ? d.range : null;
  const today = new Date().toLocaleDateString('en-CA', { timeZone: 'Africa/Cairo' });
  const bonus = d.pending_bonus_shares && d.pending_bonus_shares.tag === 'pending_bonus_shares' ? d.pending_bonus_shares : null;
  const rightsRaw = d.pending_rights_issue && typeof d.pending_rights_issue === 'object' && (!d.pending_rights_issue.tag || d.pending_rights_issue.tag === 'pending_rights_issue') ? d.pending_rights_issue : null;
  const rights = rightsRaw ? { ...rightsRaw, pre_bonus_line_ar: rightsRaw.pre_bonus_line_ar || rightsRaw.note_ar || '' } : null;
  const corpRaw = d.pending_corporate_action && d.pending_corporate_action.type === 'combination_new_shares' ? d.pending_corporate_action : null;
  const corp = corpRaw ? { ...corpRaw, pre_bonus_line_ar: corpRaw.pre_bonus_line_ar || corpRaw.line_ar || corpRaw.note_ar || '' } : null;
  const pb = bonus || rights || corp;
  const exHide = !!pb && typeof pb.ex_date === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(pb.ex_date) && pb.hide_range_from_ex_date !== false && today >= pb.ex_date;
  const same = price != null && typeof d.price === 'number' && Math.abs(price - d.price) < 0.005;
  const dropPct = pb && price != null && typeof prev === 'number' && prev > 0 && price <= prev * 0.6 ? Math.round((1 - price / prev) * 100) : null;
  const holdFl = d.hold_flagged === true; // store marks the close as under review (flagged): the card is withheld until the close is confirmed
  // One page, held on purpose: SEIG prints a range its own block disowns (the book value in the market data has no date,
  // the share count is 2.5m against 5m, and the same block says there is no comparison), so that page prints no range
  // anywhere: no study-card range, no price-inside-range line, and the reason below instead of them. The ledger entry
  // keeps its date, its status and its 20-session scoring. This is not a class rule.
  const HELD_RANGE_WHY: Record<string, string> = { SEIG: 'النطاق مش معروض للسهم ده: القيمة الدفترية اللي في بيانات السوق من غير تاريخ، وعدد الأسهم فيها 2.5 مليون بدل 5 ملايين، فالنطاق مش موثوق، ومفيش مقارنة بالشركات اللي زيه.' };
  const holdWhy = HELD_RANGE_WHY[String(d.code || '').toUpperCase()] || '';
  const holdNo = d.hold_no_headline === true || holdFl || !!holdWhy; // more than 100% over the range and no market-vs-peers headline possible: no range text, no bar
  const hid = dropPct != null || exHide || holdNo;
  const show = !!rg && !hid;
  const pos = show && price != null ? (price > rg.high ? 'فوق' : price < rg.low ? 'تحت' : 'جوه') : '';
  // band-edge / flat cards: the card's own headline and band_edge_ar speak; the page never computes its own above/below box for them
  const edgeTxt = !stl && typeof d.band_edge_ar === 'string' ? d.band_edge_ar.trim() : '';
  const gapOut = show && price != null ? (price > rg.high ? price - rg.high : price < rg.low ? rg.low - price : 0) : 0;
  const nearIn = show && gapOut > 0 && d.price_marker === 'inside' && gapOut < 0.2 * (rg.high - rg.low);
  const flatBand = !!rg && rg.low === rg.high;
  const cardSays = show && !!String(d.headline_ar || '').trim() && (!!edgeTxt || nearIn || flatBand);
  const pm = stl ? null : price != null && show ? (cardSays ? Math.min(rg.high, Math.max(rg.low, price)) : price) : price;
  const lo = show ? Math.min(rg.low, pm != null ? pm : rg.low) * 0.94 : 0, hi = show ? Math.max(rg.high, pm != null ? pm : rg.high) * 1.04 : 1;
  const X = (v: number) => (hi > lo ? ((v - lo) / (hi - lo)) * 100 : 50);
  const tag = String(d.confidence_ar || '').split(':')[0] || 'ثقة منخفضة';
  const elsewhere = !rg && typeof d.range_elsewhere_ar === 'string' ? d.range_elsewhere_ar.trim() : ''; // data flag: the range is on another tab (bank pages), so this card says where instead of 'no range'
  const head1 = holdWhy ? holdWhy : holdFl ? 'إقفال سهم ' + String(d.name_ar || d.code || '') + ' محتاج تأكيد قبل ما نعرض نطاقه، فالنطاق مش معروض دلوقتي.' : holdNo ? 'السعر بعيد عن النطاق المحسوب بأكتر من 100%، فالنطاق مش بنعرضه لسهم ' + String(d.name_ar || d.code || '') + '، ومفيش مقارنة بالشركات المشابهة نقدر نعرضها.' : exHide ? 'النطاق القديم اتشال من تاريخ استحقاق ' + (rights && pb === rights ? 'زيادة رأس المال' : corp && pb === corp ? 'تغيير عدد الأسهم' : 'الأسهم المجانية') + '، بنحدّث الأرقام.' : dropPct != null ? 'السعر نزل حوالي ' + dropPct + '% في جلسة واحدة، فبنخفي النطاق القديم لحد ما نحدّث الأرقام.'
    : stl ? (stlTr ? 'آخر تداول كان يوم ' + dateAr(stl) : 'آخر إقفال عندنا كان ' + dateAr(stl).split(' ').slice(1).join(' ')) + ' فمش بنقارن.'
    : elsewhere ? elsewhere
    : same || price == null || cardSays ? String(d.headline_ar || '')
    : !rg ? 'مفيش نطاق لسهم ' + String(d.name_ar || '') + '.'
    : null;
  const pd = d.pending_dividend && d.pending_dividend.tag === 'cash_dividend_in_price' ? d.pending_dividend : null;
  const pdAlive = !!pd && (!pd.last_day_with_right || String(pd.last_day_with_right) >= today);
  const pdIdx = pd && Number.isInteger(pd.line_index_in_lines_ar) ? pd.line_index_in_lines_ar : -1;
  const pdLine = pdAlive && pdIdx >= 0 && Array.isArray(d.lines_ar) ? String(d.lines_ar[pdIdx] || '') || null : null;
  const mlab = d.multiples && typeof d.multiples === 'object' ? d.multiples : null;
  const ofr0 = d.reference_only && d.reference_only.offer && d.reference_only.offer.line_ar ? d.reference_only.offer : null;
  const ofr = ofr0 && String(ofr0.show_until || ofr0.fra_deadline || '9999') >= today ? ofr0 : null;
  const isOfrLine = (t: string) => !!ofr0 && typeof ofr0.low === 'number' && typeof ofr0.high === 'number' && t.indexOf(String(ofr0.low)) >= 0 && t.indexOf(String(ofr0.high)) >= 0;
  const lines: string[] = hid ? [] : (Array.isArray(d.lines_ar) ? d.lines_ar : []).map(String).filter((t: string, i: number) => !(pb && t === pb.pre_bonus_line_ar) && !(rights && pb === rights && (t.indexOf('النطاق قبل زيادة رأس المال') === 0 || t.indexOf('زيادة رأس مال مؤكدة المواعيد') === 0)) && !(pd && i === pdIdx) && !isOfrLine(t));
  const rs = d.second_line && d.second_line.range ? d.second_line : null;
  const pending = pb ? <div className="dc-v" data-tag={rights && pb === rights ? 'pending_rights_issue' : corp && pb === corp ? 'pending_corporate_action' : 'pending_bonus_shares'}>{T(pb.pre_bonus_line_ar)}{rights && pb === rights || corp && pb === corp ? null : <span>أسهم مجانية معلنة وتاريخها لسه ماتأكدش.</span>}</div> : null;
  return <section className="dc" aria-label="ملخص القرار">{style}{head}
    <div className="dc-top" style={{ marginTop: 8 }}><span className="dc-pbt">{rg && !holdNo ? 'نطاق تقريبي' : elsewhere ? 'النطاق في الخلاصة' : 'مفيش نطاق'}</span>{elsewhere ? null : <span className="dc-pbt w">{tag}</span>}</div>
    {holdNo ? null : <p className="dc-ft" style={{ marginTop: 8 }}>{T(d.method_ar)}</p>}{!holdNo && show && mlab && mlab.show_high_label === true && mlab.low_label ? <p className="dc-ft">الحد الأدنى: {T(mlab.low_label)}</p> : null}{!holdNo && show && mlab && mlab.show_high_label === true && mlab.high_label ? <p className="dc-ft">الحد الأعلى: {T(mlab.high_label)}</p> : null}
    {price != null && pdt ? <div className="dc-px"><N v={price} /><small>{cw}{nt ? '، آخر إقفال عندنا ' + dateAr(pdt).split(' ').slice(1).join(' ') + (src ? ' حسب ' + src : '') + '، وتاريخ آخر تداول مش معروف' : '، ' + (prov && !holdFl ? prov.label : 'إقفال ' + dateAr(pdt))}{holdFl ? ' (قيد التأكيد)' : ''}</small></div> : null}
    {show ? <div className="dc-rg">نطاق تقريبي: من <b><N v={rg.low} /></b> لـ <b><N v={rg.high} /></b> {cw}.</div> : null}
    {show ? <div className="dc-ft">مقارنة بأقران، مش قيمة عادلة للسهم.</div> : null}
    {show && rg.low !== rg.high ? <><div className="dc-bar" role="img" aria-label="السعر مقابل النطاق">
      <div className="dc-ov" style={{ left: X(rg.low) + '%', width: Math.max(1, X(rg.high) - X(rg.low)) + '%' }} />
      {pm != null && price != null && <><div className="dc-pt" style={{ left: X(pm) + '%' }} /><div className="dc-pl" style={{ left: Math.min(88, Math.max(12, X(pm))) + '%' }}><bdi dir="ltr">{f2(price)}</bdi></div></>}
    </div>
    <div className="dc-ax" style={{ position: 'relative', height: 20, display: 'block' }}>{X(rg.high) - X(rg.low) < 24 ? <span style={{ position: 'absolute', left: Math.min(90, Math.max(10, (X(rg.low) + X(rg.high)) / 2)) + '%', transform: 'translateX(-50%)' }}>{f2(rg.low)} إلى {f2(rg.high)}</span> : <><span style={{ position: 'absolute', left: Math.min(94, Math.max(6, X(rg.low))) + '%', transform: 'translateX(-50%)' }}>{f2(rg.low)}</span><span style={{ position: 'absolute', left: Math.min(94, Math.max(6, X(rg.high))) + '%', transform: 'translateX(-50%)' }}>{f2(rg.high)}</span></>}</div></> : null}
    {prov && prov.withheld && show && !stl ? <div className="dc-v">{prov.line}</div> : head1 != null ? <div className="dc-v">{T(liveOn ? String(head1).replace(/^السعر /, 'الإقفال ') : head1)}</div> : <div className="dc-v">{liveOn ? 'الإقفال' : 'السعر'} {pos} النطاق التقريبي ({f2(rg.low)} إلى {f2(rg.high)}).<span>ده وصف للأرقام الحالية، مش حكم.</span></div>}
    {cardSays && edgeTxt ? <div className="dc-v" data-tag="band_edge">{T(edgeTxt)}</div> : null}
    {!holdNo && !same && price != null && typeof d.price === 'number' ? <p className="dc-ft">الأرقام والسطور تحت محسوبة على سعر {f2(d.price)} يوم {dateAr(String(d.price_date || d.as_of || '')).split(' ').slice(1).join(' ')}{pdt ? <>، والسعر المعروض فوق <bdi dir="ltr">{f2(price)}</bdi> بتاريخ {dateAr(pdt).split(' ').slice(1).join(' ')}</> : null}.</p> : null}
    {show ? pending : null}
    {pdLine ? <div className="dc-v" data-tag="cash_dividend_in_price">{T(pdLine)}<span>{liveOn ? 'الإقفال' : 'السعر'} ده قبل التوزيع.</span></div> : null}
    {ofr ? <div className="dc-v" data-tag="offer_band_reference">{T(ofr.line_ar)}</div> : null}
    {!hid && rs ? <div className="dc-v">{T(rs.label_ar)}: من <N v={rs.range.low} /> لـ <N v={rs.range.high} /> جنيه.</div> : null}
    {holdNo ? null : <ol>
      {lines.filter((t: string) => !(rs && t === rs.line_ar)).map((t: string, i: number) => <li key={'l' + i}>{T((liveOn ? t.replace(/^السعر /, 'الإقفال ') : t) + (stl && t.indexOf('مرة') >= 0 && d.price != null && new RegExp('(^|[^0-9.])' + String(d.price).replace(/\./g, '\\.') + '(?![0-9])').test(t) ? ' (سعر ' + dateAr(price != null && Math.abs(price - d.price) < 0.005 ? stl : String(d.price_date || d.as_of || '')).split(' ').slice(1).join(' ') + ')' : ''))}</li>)}
      <li>{T(d.confidence_ar)}</li>
    </ol>}
    {!holdNo && <PeerList peers={d.peers} metric={peerMetricOf(d.peers)} />}
    {holdNo || (price != null && stl && !show) ? null : price != null && stl ? <p className="dc-ft">النطاق محسوب على أرقام {dateAr(String(d.price_date || d.as_of || '')).split(' ').slice(1).join(' ')}، والسعر اللي فوق من {dateAr(stl).split(' ').slice(1).join(' ')}.</p> : price != null ? <p className="dc-ft">أرقام الإقفال بتاريخ {dateAr(String(d.price_date || d.as_of || '')).split(' ').slice(1).join(' ')}.</p> : <p className="dc-ft">لسه مفيش سعر تداول للسهم ده، فمفيش علامة سعر على النطاق ولا نسبة.</p>}
    {foot}
  </section>;
}

function PBCard({ code, close, date: dt, prev }: { code: string; close?: number; date?: string; prev?: number }) {
  const [d0, setD] = useState<any>(undefined); const [rt, setRt] = useState(0);
  const d = d0 && typeof d0.price === 'string' && d0.price.trim() !== '' && isFinite(Number(d0.price)) ? { ...d0, price: Number(d0.price) } : d0;
  const stx = useStatus(code);
  // status stocks: price is the last real close with its own date (none for stocks that never traded)
  const sp = stx && stx.status !== 'not_trading_yet' && typeof stx.last_close === 'number' && stx.last_close > 0 && (stx.last_close_as_of || stx.last_traded) ? stx : null;
  const spd = sp ? String(sp.last_close_as_of || sp.last_traded) : '';
  useEffect(() => { let on = true; setD(undefined); pload(code).then(j => on && setD(j)); return () => { on = false; }; }, [code, rt]);
  const style = <style>{CSS + PBCSS}</style>; const foot0 = <p className="dc-ft">دي قراءة تحليلية مش توصية بشراء أو بيع، والقرار النهائي قرارك ومسؤوليتك.</p>;
  const sess = '2026-11-26';
  const ddiff = (a: string, b: string) => Math.round((Date.parse(b + 'T00:00:00Z') - Date.parse(a + 'T00:00:00Z')) / 864e5);
  const stale = !!sp && ['halted', 'dormant', 'thin'].includes(stx.status) && ddiff(spd, sess) > 14;
  const date = dt ? String(dt).slice(0, 10) : '';
  if (d === undefined) return <section className="dc" aria-label="ملخص القرار">{style}{<div className="dc-top"><span className="dc-t">ملخص القرار</span><span className="dc-tag">تجريبي</span></div>}<p className="dc-ft">بيتحمّل النطاق...</p></section>;
  if (d === FAILED) return <section className="dc" aria-label="ملخص القرار">{style}{<div className="dc-top"><span className="dc-t">ملخص القرار</span><span className="dc-tag">تجريبي</span></div>}<div className="dc-v">مقدرتش أحمّل النطاق دلوقتي. ده مش معناه إن مفيش نطاق للسهم.</div><button type="button" className="eg-chip" style={{ minHeight: 44, marginTop: 8 }} onClick={() => setRt(x => x + 1)}>جرب تاني</button>{foot0}</section>;
  if (d && d.headline_ar && Array.isArray(d.lines_ar) && (typeof d.price === 'number' || d.price === null)) {
    const live = typeof close === 'number' && close > 0 && date;
    // no confirmed trading (status file): never the par or feed price; only the dated last confirmed close when the status file has one
    const blk0 = !!stx && ['not_trading_yet', 'no_trades_in_data', 'temporary_listing_sme', 'halted'].includes(stx.status);
    const fst = sp && (blk0 || ['dormant', 'thin'].includes(stx.status)) && ddiff(spd, sess) > 14 ? spd : '';
    const blk = blk0 || !!fst;
    const bpx = blk ? (sp ? sp.last_close : null) : live ? close! : d.price; const bdt = blk ? (sp ? spd : '') : live ? date : String(d.price_date || d.as_of || '');
    return <Final6 d={d} price={bpx} pdt={bdt} prev={blk ? undefined : prev} stl={fst} stlTr={!!(sp && sp.last_traded)} nt={!!(blk && sp && !sp.last_traded)} src={stx && typeof stx.status_ar === 'string' && stx.status_ar.indexOf('African Markets') >= 0 && sp && !sp.last_traded ? 'African Markets' : ''} style={style} head={<div className="dc-top"><span className="dc-t">ملخص القرار</span><span className="dc-tag">تجريبي</span></div>} foot={<p className="dc-ft">دي قراءة تحليلية مش توصية بشراء أو بيع، والقرار النهائي قرارك ومسؤوليتك.</p>} />;
  }
  const method = d && d.method ? String(d.method) : 'pb_peers';
  const hist = method === 'price_history_52w', usd = !!d && (d.currency === 'USD' || method === 'usd_pb_peers');
  const unit = usd ? 'دولار' : 'جنيه';
  // USD stocks: no currency conversion, compare in USD only, with the file's own price
  // pages that pass no live close (status pages): use the file price with the file's own date
  const fpx = !stx && !usd && !(typeof close === 'number' && close > 0) && d && typeof d.price === 'number' && d.price > 0 ? d.price : null;
  const eff = date || (fpx != null ? String(d.price_date || d.as_of || '') : '');
  const price = sp ? sp.last_close : stx ? null : fpx != null ? fpx : usd ? (d && typeof d.price === 'number' ? d.price : null) : (typeof close === 'number' && close > 0 ? close : null);
  const pdt = sp ? spd : usd ? String(d && d.as_of || '') : eff;
  const head = <div className="dc-top"><span className="dc-t">ملخص القرار</span><span className="dc-tag">تجريبي</span></div>;
  const foot = <p className="dc-ft">دي قراءة تحليلية مش توصية بشراء أو بيع، والقرار النهائي قرارك ومسؤوليتك.</p>;
  const placeholder = (!stx || stx.status === 'no_trades_in_data') && !!d && d.method === 'none' && (Array.isArray(d.review_flags) ? d.review_flags : []).some((f: any) => /52-week low = high = last price/.test(String(f)));
  const newl = !!d && !!d.single_source && d.single_source.is_single_source === true;
  const sinceFirst = !!d && d.range_label === 'since_first_trade';
  const px = !placeholder && price != null && pdt ? <div className="dc-px"><N v={price} /><small>{unit}، {usd ? 'سعر ' : 'إقفال '}{dateAr(pdt)}</small>{newl || (sp && stx && stx.status === 'new_listing') ? <p className="dc-ft">السعر من مصدر واحد.</p> : null}</div> : null;
  const rg = d && d.range && typeof d.range.low === 'number' && typeof d.range.high === 'number' ? d.range : null;
  const neg = !!d && !!rg && !hist && (rg.low <= 0 || (typeof d.own_bvps === 'number' && d.own_bvps <= 0));
  if (!d || !rg || neg) {
    const line = neg ? 'القيمة الدفترية للسهم تحت الصفر، فمفيش نطاق P/B ليه معنى.' : !d ? 'مفيش نطاق سعر تقديري للسهم ده.' : d.method === 'none' && d.confidence_ar ? String(d.confidence_ar) : 'مفيش نطاق: ' + (d.missing_ar ? String(d.missing_ar).replace(/[.،]$/, '') : NOR(String(d.status || ''), String(d.missing || ''))) + '.';
    return <section className="dc" aria-label="ملخص القرار">{style}{head}{px}{placeholder ? <div className="dc-ft">مفيش تداول في بياناتنا.</div> : null}<div className="dc-v">{line}</div>{d && d.profile && d.profile.last_updated ? <p className="dc-ft">ملف الشركة على موقع arabfinance.com آخر تحديث له: <bdi dir="ltr">{String(d.profile.last_updated)}</bdi>.</p> : null}{foot}</section>;
  }
  const mm = d.multiples || {};
  const tag = String(d.confidence_ar || '').split(':')[0] || 'ثقة منخفضة';
  const lvl = String(d.confidence_level || ''), noConf = lvl === 'none';
  const weak = d.tier === 3 || /ضعيفة/.test(tag) || lvl === 'very_weak' || noConf;
  const same = price != null && !!pdt && (!!sp || usd || (d.price_date || d.as_of) === eff || (hist && String(d.as_of) === eff));
  const flat = rg.low === rg.high;
  const W52 = sinceFirst || (stx && stx.status === 'new_listing') ? 'من أول تداول' : 'في آخر 52 أسبوع';
  const hiPb = typeof d.own_pb_at_price === 'number' && d.own_pb_at_price >= 20;
  const far = same && !stale && price != null && price > 0 && rg.low > 0 && rg.high > 0 ? (price * 2.5 <= rg.low ? { dir: 'تحته', x: rg.low / price } : price >= rg.high * 2.5 ? { dir: 'فوقه', x: price / rg.high } : null) : null;
  const noRg = !hist && !flat && (weak || !!far || hiPb);
  const lo = Math.min(rg.low, price != null ? price : rg.low) * 0.94, hi = Math.max(rg.high, price != null ? price : rg.high) * 1.04, X = (v: number) => (hi > lo ? ((v - lo) / (hi - lo)) * 100 : 50);
  const pos = same ? (price! > rg.high ? 'فوق' : price! < rg.low ? 'تحت' : 'جوه') : '';
  const bvDate = /[\u0600-\u06FF]|^\d/.test(String(d.own_bvps_date || '')) ? String(d.own_bvps_date) : 'آخر ربع في بيانات السوق، تاريخه مش معروف';
  const conv = /USD/.test(String(d.own_bvps_source || ''));
  const bvSrc = conv ? 'محوّلة من قوائم مالية بالدولار' : d.own_bvps_source === 'reviewed statements' ? 'من القوائم المالية' : 'من بيانات السوق';
  const flags: React.ReactNode[] = [];
  (Array.isArray(d.review_flags) ? d.review_flags : []).forEach((f: any, i: number) => {
    const t = String(f);
    if (/spread very wide/.test(t) && typeof mm.min === 'number' && typeof mm.max === 'number') flags.push(<li key={'f' + i}>مدى P/B بين الشركات المقارنة واسع جدا: من <N v={mm.min} /> لـ <N v={mm.max} /> مرة.</li>);
    else if (/raises the top of the range/.test(t)) { const m = /\(([\d.]+) vs ([\d.]+) without it\)/.exec(t); if (m) flags.push(<li key={'f' + i}>شركة مقارنة واحدة (جديدة في البورصة وخسرانة) رفعت أعلى النطاق: الحد الأعلى <N v={+m[1]} /> بيها و<N v={+m[2]} /> من غيرها.</li>); }
    else if (/^feed drift/.test(t)) {
      const o = /own P\/B moved ([\d.]+) \((\d+:\d+) file\) -> ([\d.]+) \((\d+) Nov pull\)/.exec(t), q = /peer P\/B changed vs (\d+:\d+) file: ([A-Z0-9,]+)/.exec(t);
      if (o) flags.push(<li key={'fo' + i}>P/B بتاع السهم نفسه اتحرك في بيانات السوق: من <N v={+o[1]} /> (ملف الساعة <bdi dir="ltr">{o[2]}</bdi>) لـ <N v={+o[3]} /> (سحبة {o[4]} نوفمبر).</li>);
      if (q) flags.push(<li key={'fq' + i}>P/B شركات مقارنة (<bdi dir="ltr">{q[2].split(',').join(' ، ')}</bdi>) اتغير عن ملف الساعة <bdi dir="ltr">{q[1]}</bdi>، فالنطاق ممكن يتحرك.</li>);
    }
    else if (/differs from feed/.test(t)) flags.push(<li key={'f' + i}>القيمة الدفترية للسهم في القوائم مختلفة عن اللي بتطلع من بيانات السوق، فالنطاق ممكن يتحرك.</li>);
    else if (/USD peers/.test(t)) flags.push(<li key={'f' + i}>الشركات المقارنة المسعّرة بالدولار قليلة ومن قطاعات مختلطة، فالنطاق واسع جدا وللاستدلال بس.</li>);
  });
  const peers: any[] = Array.isArray(d.peers) ? d.peers : [];
  const rs = /pulled (\d+) Nov (\d{4})/.exec(String(d.range_source || ''));
  const pdate = d.peer_data_date_ar ? String(d.peer_data_date_ar)
    : hist ? (W52 === 'من أول تداول' ? 'مدى السعر من أول تداول من بيانات السوق' : 'مدى الـ52 أسبوع من بيانات السوق') + (rs ? ' (سحبة ' + rs[1] + ' نوفمبر ' + rs[2] + ')' : '') + (price != null && pdt && !placeholder ? '، وسعر الإقفال ' + dateAr(pdt).split(' ').slice(1).join(' ') + '.' : '.')
    : 'بيانات الشركات المقارنة بتاريخ ' + dateAr(String(d.as_of || '')).split(' ').slice(1).join(' ') + '.';
  const mline = d.method_ar ? String(d.method_ar) : 'نطاق من مقارنة السعر بالقيمة الدفترية (P/B) للشركات المشابهة';
import {ClosedValuation} from './ClosedValuation';
import React, { useEffect, useState } from 'react';
import { applyTemplatePb } from '../multiples';
import { useStatus, useCur } from './StockStatus';
import { useLiveQ } from './LivePrice';
import { loadSlim, slimOf } from '../rangesSlim';
import { provisionalView, DIRECTION_WITHHELD_LINE } from '../rangewords';
import { isLiveCode } from '../livepx';

// Decision card for one stock, inside the الفني tab. Reads the same fair-value file the fair-value tab reads.
const DAYS = ['الأحد', 'الاتنين', 'التلات', 'الأربع', 'الخميس', 'الجمعة', 'السبت'];
const MONTHS = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر'];
const dateAr = (iso: string) => {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(iso || '')); if (!m) return '';
  const d = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3]));
  return DAYS[d.getUTCDay()] + ' ' + (+m[3]) + ' ' + MONTHS[+m[2] - 1] + ' ' + m[1];
};
const f2 = (v: number) => (v < 0 ? 'ناقص ' : '') + Math.abs(v).toFixed(Math.abs(v) < 1 ? 3 : 2);
const N = ({ v }: { v: number }) => (v < 0 ? <bdi>ناقص <bdi dir="ltr">{f2(Math.abs(v))}</bdi></bdi> : <bdi dir="ltr">{f2(v)}</bdi>);
let cache: Promise<any> | null = null;
const ld: Record<string, Promise<any>> = {};
// pb files: a failed or slow fetch is retried quickly (3 tries, 8 s each, default caching) and never cached as "no file"; only a real 404 means the stock has no card.
const FAILED = 'fail';
const sleep = (ms: number) => new Promise(r => setTimeout(r, ms));
const ploadRaw = (c: string): Promise<any> => ld['pb/' + c] || (ld['pb/' + c] = (async () => {
  for (let i = 0; i < 3; i++) {
    try { const ac = new AbortController(); const t = setTimeout(() => ac.abort(), 8000); const r = await fetch('studies_rest/studies_rest/pb/' + c + '.json?t=' + Date.now(), { signal: ac.signal, priority: 'high' } as any); clearTimeout(t); if (r.ok) return await r.json(); if (r.status === 404) return null; } catch { /* retry */ }
    await sleep(300 * (i + 1));
  }
  delete ld['pb/' + c]; return FAILED;
})());
// the study file is cached, the store-driven part (flagged withholding, template redraw) is applied on every read so a row that returns to normal clears it
const pload = (c: string): Promise<any> => ploadRaw(c).then(j => (j && j !== FAILED && typeof j === 'object' ? applyTemplatePb(c, j) : j));
const load = (f: string) => ld[f] || (ld[f] = fetch('studies_rest/studies_rest/' + f, { cache: 'no-store' }).then(r => (r.ok ? r.json() : null)).catch(() => null));

const CSS = `
.dc{background:#111822;border:1px solid #1e252f;border-radius:14px;padding:14px;margin:10px 0;color:#dbdde1;direction:rtl}
.dc-top{display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap}
.dc-t{font-size:16px;font-weight:700;color:#fff}
.dc-tag{font-size:12px;border:1px solid #454950;color:#a5aab2;border-radius:10px;padding:2px 8px;white-space:nowrap}
.dc-fresh{display:inline-block;font-size:12.5px;color:#b4bac4;background:#0b0f12;border:1px solid #1e252f;border-radius:10px;padding:4px 10px;margin:8px 0 2px}
.dc-px{font-size:26px;font-weight:700;color:#fff;margin:6px 0 0}.dc-px small{font-size:13px;color:#a5aab2;font-weight:400;margin-inline-start:6px}
.dc-rg{font-size:14px;line-height:1.8;color:#dbdde1;margin:6px 0 0}.dc-rg b{color:#fff}
.dc-bar{position:relative;direction:ltr;height:10px;background:#0b0f12;border:1px solid #1e252f;border-radius:6px;margin:22px 4px 6px}
.dc-span{position:absolute;top:2px;bottom:2px;background:#2b323c;border-radius:4px}
.dc-ov{position:absolute;top:-1px;bottom:-1px;background:#6a717c;border-radius:5px}
.dc-pt{position:absolute;top:-8px;bottom:-8px;width:3px;background:#fff;border-radius:2px}
.dc-pl{position:absolute;top:-26px;transform:translateX(-50%);font-size:12px;color:#fff;white-space:nowrap}
.dc-ax{display:flex;justify-content:space-between;direction:ltr;font-size:12px;color:#a5aab2;margin:0 4px}
.dc-leg{font-size:12px;color:#b4bac4;line-height:1.8;margin:6px 0 0;display:flex;gap:12px;flex-wrap:wrap}
.dc-leg i{display:inline-block;width:12px;height:8px;border-radius:3px;margin-inline-end:5px;vertical-align:middle}
.dc-v{margin:12px 0 4px;padding:10px 12px;border:1px solid #454950;border-radius:10px;background:#0b0f12;font-size:15px;line-height:1.8;color:#fff;font-weight:700}
.dc-v span{display:block;font-size:12.5px;font-weight:400;color:#b4bac4}
.dc ol{margin:8px 0 0;padding-inline-start:20px;font-size:13.5px;line-height:1.9;color:#dbdde1}
.dc ol li{margin:3px 0}
.dc-ft{font-size:12px;line-height:1.8;color:#a5aab2;margin:10px 0 0}
`;

// P/B-only card (one comparison, weaker than the two-method cards). Reads studies_rest/pb/<CODE>.json.
const PBCSS = `
.dc-pbt{font-size:12px;border:1px solid #454950;color:#b4bac4;border-radius:10px;padding:2px 8px;white-space:nowrap}
.dc-pbt.w{border-color:#de575b;color:#e8898c}
.dc-det{margin:10px 0 0}.dc-det summary{min-height:44px;display:flex;align-items:center;font-size:13px;color:#b4bac4;cursor:pointer}
.dc-det ul{margin:0;padding-inline-start:20px;font-size:12.5px;line-height:1.9;color:#b4bac4}
`;
const nameOf = (p: any) => (p && (p.name_ar || p.name) ? (p.name_ar || p.name) : <bdi dir="ltr">{p && p.code}</bdi>);
const peerLabel = (m: 'pb' | 'pe') => (m === 'pe' ? 'P/E' : 'P/B');
const peerCode = (p: any) => { const c = p && p.code ? String(p.code) : ''; if (c) return c.toUpperCase(); const nm = String((p && (p.name_ar || p.name)) || '').trim(); if (/^[A-Z0-9]{3,6}$/.test(nm)) return nm; const m = nm.match(/\(([A-Z]{3,6})\)/); return m ? m[1] : ''; };
const peerVal = (p: any, m: 'pb' | 'pe') => (p && typeof (m === 'pe' ? p.pe : p.pb) === 'number' ? Number(m === 'pe' ? p.pe : p.pb) : null);
const peerMetricOf = (peers: any): 'pb' | 'pe' => { const a = Array.isArray(peers) ? peers : []; const hb = a.some((p: any) => p && typeof p.pb === 'number'); const he = a.some((p: any) => p && typeof p.pe === 'number'); return !hb && he ? 'pe' : 'pb'; };
const loadNames = () => ld['company_names'] || (ld['company_names'] = fetch('company_names.json', { cache: 'no-store' }).then(function (r) { return r.ok ? r.json() : {}; }).catch(function () { return {}; }));
function useNameMap(): any { const [m, setM] = React.useState<any>(null); React.useEffect(function () { let on = true; loadNames().then(function (x: any) { if (on) setM(x || {}); }); return function () { on = false; }; }, []); return m; }
// one peer list for every card: the summary counts exactly the rows it prints, names come from the one canonical map, and the label is the metric the card studies
function PeerList({ peers, metric }: { peers: any; metric: 'pb' | 'pe' }) {
  const map = useNameMap();
  if (!map) return null;
  const rows = (Array.isArray(peers) ? peers : []).filter(function (p: any) { return p && p.applied !== false && peerVal(p, metric) != null && !!(map[peerCode(p)] || peerCode(p) || p.name_ar || p.name); });
  if (!rows.length) return null;
  const nm = function (p: any) { return map[peerCode(p)] || p.name_ar || p.name || peerCode(p); };
  const anyTicker = rows.some(function (p: any) { return !map[peerCode(p)] && !p.name_ar && !p.name; });
  return <details className="dc-det" open><summary>الشركات المقارنة ({rows.length})</summary><ul>{rows.map(function (p: any, i: number) { return <li key={i}>{nm(p)}: {peerLabel(metric)} <N v={peerVal(p, metric) as number} /> مرة{(() => { const dd = p.date ? dateAr(String(p.date)).split(' ').slice(1).join(' ') : ''; return dd ? ' (' + dd + ')' : ''; })()}{p.used_in_range === false ? '، مستبعدة من النطاق' : ''}{p.weak_comparable === true ? '، مقارنة ضعيفة' : ''}</li>; })}</ul>{anyTicker ? <p className="pd" style={{ margin: '6px 0 0' }}>الشركات اللي ملهاش اسم عربي في الجدول بتظهر بكودها.</p> : null}</details>;
}

const LEVEL: Record<string, string> = { industry: 'من نفس النشاط', sector: 'من قطاع أوسع مش نفس النشاط', industry_small: 'من نفس النشاط، وعددهم قليل', sector_small: 'من قطاع أوسع مش نفس النشاط، وعددهم قليل' };
const NOR = (st: string, ms: string) => (st === 'non_egp' ? 'النطاق بالجنيه بس، والسهم ده بيتداول بالدولار.'
  : st === 'no_feed' ? 'السهم مش موجود في بيانات السوق اللي بنقارن بيها.'
  : st === 'no_group' ? 'تصنيف نشاط السهم في بيانات السوق، فمنعرفش نقارنه بمين.'
  : /book value/.test(ms) ? 'القيمة الدفترية للسهم. مفيش قوائم مالية ولا رقم ليها في بيانات السوق، فمقدرناش نحسب نطاق.'
  : /peers/.test(ms) ? 'شركات مقارنة. أقل من شركتين في نفس القطاع عندهم P/B، فمفيش نطاق نحسبه.'
  : 'سبب النقص مش متسجل، فمفيش نطاق نحسبه.');

// numbers with a percent sign stay left-to-right inside Arabic text
const T = (t: any) => String(t == null ? '' : t).split(/(\d[\d.,]*%)/).map((x, i) => (i % 2 ? <bdi key={i} dir="ltr">{x}</bdi> : x));
// the six individually studied stocks (file carries its own Arabic lines); the card only lays them out
function LegacyFinal6({ d, price, pdt, prev, style, head, foot, stl, stlTr, nt, src }: { d: any; price: number | null; pdt: string; prev?: number; style: any; head: any; foot: any; stl?: string; stlTr?: boolean; nt?: boolean; src?: string }) {
  const cw = useCur(String(d.code || '')).word || 'جنيه';
  const [slimR, setSlimR] = useState<any>(null); useEffect(() => { let on = true; Promise.resolve(loadSlim()).then((x: any) => on && setSlimR(x)).catch(() => {}); return () => { on = false; }; }, []);
  const prov = provisionalView(slimOf(slimR, String(d.code || ''))); // data flags price_provisional / direction_withheld, null on old data
  const lq = useLiveQ(isLiveCode(String(d.code || '')) ? String(d.code) : ''); const liveOn = !!lq && !lq.stale && !lq.over; // live block above: this card speaks of the close, so 'السعر' never carries two numbers
  const rg = d.range && typeof d.range.low === 'number' && typeof d.range.high === 'number' ? d.range : null;
  const today = new Date().toLocaleDateString('en-CA', { timeZone: 'Africa/Cairo' });
  const bonus = d.pending_bonus_shares && d.pending_bonus_shares.tag === 'pending_bonus_shares' ? d.pending_bonus_shares : null;
  const rightsRaw = d.pending_rights_issue && typeof d.pending_rights_issue === 'object' && (!d.pending_rights_issue.tag || d.pending_rights_issue.tag === 'pending_rights_issue') ? d.pending_rights_issue : null;
  const rights = rightsRaw ? { ...rightsRaw, pre_bonus_line_ar: rightsRaw.pre_bonus_line_ar || rightsRaw.note_ar || '' } : null;
  const corpRaw = d.pending_corporate_action && d.pending_corporate_action.type === 'combination_new_shares' ? d.pending_corporate_action : null;
  const corp = corpRaw ? { ...corpRaw, pre_bonus_line_ar: corpRaw.pre_bonus_line_ar || corpRaw.line_ar || corpRaw.note_ar || '' } : null;
  const pb = bonus || rights || corp;
  const exHide = !!pb && typeof pb.ex_date === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(pb.ex_date) && pb.hide_range_from_ex_date !== false && today >= pb.ex_date;
  const same = price != null && typeof d.price === 'number' && Math.abs(price - d.price) < 0.005;
  const dropPct = pb && price != null && typeof prev === 'number' && prev > 0 && price <= prev * 0.6 ? Math.round((1 - price / prev) * 100) : null;
  const holdFl = d.hold_flagged === true; // store marks the close as under review (flagged): the card is withheld until the close is confirmed
  // One page, held on purpose: SEIG prints a range its own block disowns (the book value in the market data has no date,
  // the share count is 2.5m against 5m, and the same block says there is no comparison), so that page prints no range
  // anywhere: no study-card range, no price-inside-range line, and the reason below instead of them. The ledger entry
  // keeps its date, its status and its 20-session scoring. This is not a class rule.
  const HELD_RANGE_WHY: Record<string, string> = { SEIG: 'النطاق مش معروض للسهم ده: القيمة الدفترية اللي في بيانات السوق من غير تاريخ، وعدد الأسهم فيها 2.5 مليون بدل 5 ملايين، فالنطاق مش موثوق، ومفيش مقارنة بالشركات اللي زيه.' };
  const holdWhy = HELD_RANGE_WHY[String(d.code || '').toUpperCase()] || '';
  const holdNo = d.hold_no_headline === true || holdFl || !!holdWhy; // more than 100% over the range and no market-vs-peers headline possible: no range text, no bar
  const hid = dropPct != null || exHide || holdNo;
  const show = !!rg && !hid;
  const pos = show && price != null ? (price > rg.high ? 'فوق' : price < rg.low ? 'تحت' : 'جوه') : '';
  // band-edge / flat cards: the card's own headline and band_edge_ar speak; the page never computes its own above/below box for them
  const edgeTxt = !stl && typeof d.band_edge_ar === 'string' ? d.band_edge_ar.trim() : '';
  const gapOut = show && price != null ? (price > rg.high ? price - rg.high : price < rg.low ? rg.low - price : 0) : 0;
  const nearIn = show && gapOut > 0 && d.price_marker === 'inside' && gapOut < 0.2 * (rg.high - rg.low);
  const flatBand = !!rg && rg.low === rg.high;
  const cardSays = show && !!String(d.headline_ar || '').trim() && (!!edgeTxt || nearIn || flatBand);
  const pm = stl ? null : price != null && show ? (cardSays ? Math.min(rg.high, Math.max(rg.low, price)) : price) : price;
  const lo = show ? Math.min(rg.low, pm != null ? pm : rg.low) * 0.94 : 0, hi = show ? Math.max(rg.high, pm != null ? pm : rg.high) * 1.04 : 1;
  const X = (v: number) => (hi > lo ? ((v - lo) / (hi - lo)) * 100 : 50);
  const tag = String(d.confidence_ar || '').split(':')[0] || 'ثقة منخفضة';
  const elsewhere = !rg && typeof d.range_elsewhere_ar === 'string' ? d.range_elsewhere_ar.trim() : ''; // data flag: the range is on another tab (bank pages), so this card says where instead of 'no range'
  const head1 = holdWhy ? holdWhy : holdFl ? 'إقفال سهم ' + String(d.name_ar || d.code || '') + ' محتاج تأكيد قبل ما نعرض نطاقه، فالنطاق مش معروض دلوقتي.' : holdNo ? 'السعر بعيد عن النطاق المحسوب بأكتر من 100%، فالنطاق مش بنعرضه لسهم ' + String(d.name_ar || d.code || '') + '، ومفيش مقارنة بالشركات المشابهة نقدر نعرضها.' : exHide ? 'النطاق القديم اتشال من تاريخ استحقاق ' + (rights && pb === rights ? 'زيادة رأس المال' : corp && pb === corp ? 'تغيير عدد الأسهم' : 'الأسهم المجانية') + '، بنحدّث الأرقام.' : dropPct != null ? 'السعر نزل حوالي ' + dropPct + '% في جلسة واحدة، فبنخفي النطاق القديم لحد ما نحدّث الأرقام.'
    : stl ? (stlTr ? 'آخر تداول كان يوم ' + dateAr(stl) : 'آخر إقفال عندنا كان ' + dateAr(stl).split(' ').slice(1).join(' ')) + ' فمش بنقارن.'
    : elsewhere ? elsewhere
    : same || price == null || cardSays ? String(d.headline_ar || '')
    : !rg ? 'مفيش نطاق لسهم ' + String(d.name_ar || '') + '.'
    : null;
  const pd = d.pending_dividend && d.pending_dividend.tag === 'cash_dividend_in_price' ? d.pending_dividend : null;
  const pdAlive = !!pd && (!pd.last_day_with_right || String(pd.last_day_with_right) >= today);
  const pdIdx = pd && Number.isInteger(pd.line_index_in_lines_ar) ? pd.line_index_in_lines_ar : -1;
  const pdLine = pdAlive && pdIdx >= 0 && Array.isArray(d.lines_ar) ? String(d.lines_ar[pdIdx] || '') || null : null;
  const mlab = d.multiples && typeof d.multiples === 'object' ? d.multiples : null;
  const ofr0 = d.reference_only && d.reference_only.offer && d.reference_only.offer.line_ar ? d.reference_only.offer : null;
  const ofr = ofr0 && String(ofr0.show_until || ofr0.fra_deadline || '9999') >= today ? ofr0 : null;
  const isOfrLine = (t: string) => !!ofr0 && typeof ofr0.low === 'number' && typeof ofr0.high === 'number' && t.indexOf(String(ofr0.low)) >= 0 && t.indexOf(String(ofr0.high)) >= 0;
  const lines: string[] = hid ? [] : (Array.isArray(d.lines_ar) ? d.lines_ar : []).map(String).filter((t: string, i: number) => !(pb && t === pb.pre_bonus_line_ar) && !(rights && pb === rights && (t.indexOf('النطاق قبل زيادة رأس المال') === 0 || t.indexOf('زيادة رأس مال مؤكدة المواعيد') === 0)) && !(pd && i === pdIdx) && !isOfrLine(t));
  const rs = d.second_line && d.second_line.range ? d.second_line : null;
  const pending = pb ? <div className="dc-v" data-tag={rights && pb === rights ? 'pending_rights_issue' : corp && pb === corp ? 'pending_corporate_action' : 'pending_bonus_shares'}>{T(pb.pre_bonus_line_ar)}{rights && pb === rights || corp && pb === corp ? null : <span>أسهم مجانية معلنة وتاريخها لسه ماتأكدش.</span>}</div> : null;
  return <section className="dc" aria-label="ملخص القرار">{style}{head}
    <div className="dc-top" style={{ marginTop: 8 }}><span className="dc-pbt">{rg && !holdNo ? 'نطاق تقريبي' : elsewhere ? 'النطاق في الخلاصة' : 'مفيش نطاق'}</span>{elsewhere ? null : <span className="dc-pbt w">{tag}</span>}</div>
    {holdNo ? null : <p className="dc-ft" style={{ marginTop: 8 }}>{T(d.method_ar)}</p>}{!holdNo && show && mlab && mlab.show_high_label === true && mlab.low_label ? <p className="dc-ft">الحد الأدنى: {T(mlab.low_label)}</p> : null}{!holdNo && show && mlab && mlab.show_high_label === true && mlab.high_label ? <p className="dc-ft">الحد الأعلى: {T(mlab.high_label)}</p> : null}
    {price != null && pdt ? <div className="dc-px"><N v={price} /><small>{cw}{nt ? '، آخر إقفال عندنا ' + dateAr(pdt).split(' ').slice(1).join(' ') + (src ? ' حسب ' + src : '') + '، وتاريخ آخر تداول مش معروف' : '، ' + (prov && !holdFl ? prov.label : 'إقفال ' + dateAr(pdt))}{holdFl ? ' (قيد التأكيد)' : ''}</small></div> : null}
    {show ? <div className="dc-rg">نطاق تقريبي: من <b><N v={rg.low} /></b> لـ <b><N v={rg.high} /></b> {cw}.</div> : null}
    {show ? <div className="dc-ft">مقارنة بأقران، مش قيمة عادلة للسهم.</div> : null}
    {show && rg.low !== rg.high ? <><div className="dc-bar" role="img" aria-label="السعر مقابل النطاق">
      <div className="dc-ov" style={{ left: X(rg.low) + '%', width: Math.max(1, X(rg.high) - X(rg.low)) + '%' }} />
      {pm != null && price != null && <><div className="dc-pt" style={{ left: X(pm) + '%' }} /><div className="dc-pl" style={{ left: Math.min(88, Math.max(12, X(pm))) + '%' }}><bdi dir="ltr">{f2(price)}</bdi></div></>}
    </div>
    <div className="dc-ax" style={{ position: 'relative', height: 20, display: 'block' }}>{X(rg.high) - X(rg.low) < 24 ? <span style={{ position: 'absolute', left: Math.min(90, Math.max(10, (X(rg.low) + X(rg.high)) / 2)) + '%', transform: 'translateX(-50%)' }}>{f2(rg.low)} إلى {f2(rg.high)}</span> : <><span style={{ position: 'absolute', left: Math.min(94, Math.max(6, X(rg.low))) + '%', transform: 'translateX(-50%)' }}>{f2(rg.low)}</span><span style={{ position: 'absolute', left: Math.min(94, Math.max(6, X(rg.high))) + '%', transform: 'translateX(-50%)' }}>{f2(rg.high)}</span></>}</div></> : null}
    {prov && prov.withheld && show && !stl ? <div className="dc-v">{prov.line}</div> : head1 != null ? <div className="dc-v">{T(liveOn ? String(head1).replace(/^السعر /, 'الإقفال ') : head1)}</div> : <div className="dc-v">{liveOn ? 'الإقفال' : 'السعر'} {pos} النطاق التقريبي ({f2(rg.low)} إلى {f2(rg.high)}).<span>ده وصف للأرقام الحالية، مش حكم.</span></div>}
    {cardSays && edgeTxt ? <div className="dc-v" data-tag="band_edge">{T(edgeTxt)}</div> : null}
    {!holdNo && !same && price != null && typeof d.price === 'number' ? <p className="dc-ft">الأرقام والسطور تحت محسوبة على سعر {f2(d.price)} يوم {dateAr(String(d.price_date || d.as_of || '')).split(' ').slice(1).join(' ')}{pdt ? <>، والسعر المعروض فوق <bdi dir="ltr">{f2(price)}</bdi> بتاريخ {dateAr(pdt).split(' ').slice(1).join(' ')}</> : null}.</p> : null}
    {show ? pending : null}
    {pdLine ? <div className="dc-v" data-tag="cash_dividend_in_price">{T(pdLine)}<span>{liveOn ? 'الإقفال' : 'السعر'} ده قبل التوزيع.</span></div> : null}
    {ofr ? <div className="dc-v" data-tag="offer_band_reference">{T(ofr.line_ar)}</div> : null}
    {!hid && rs ? <div className="dc-v">{T(rs.label_ar)}: من <N v={rs.range.low} /> لـ <N v={rs.range.high} /> جنيه.</div> : null}
    {holdNo ? null : <ol>
      {lines.filter((t: string) => !(rs && t === rs.line_ar)).map((t: string, i: number) => <li key={'l' + i}>{T((liveOn ? t.replace(/^السعر /, 'الإقفال ') : t) + (stl && t.indexOf('مرة') >= 0 && d.price != null && new RegExp('(^|[^0-9.])' + String(d.price).replace(/\./g, '\\.') + '(?![0-9])').test(t) ? ' (سعر ' + dateAr(price != null && Math.abs(price - d.price) < 0.005 ? stl : String(d.price_date || d.as_of || '')).split(' ').slice(1).join(' ') + ')' : ''))}</li>)}
      <li>{T(d.confidence_ar)}</li>
    </ol>}
    {!holdNo && <PeerList peers={d.peers} metric={peerMetricOf(d.peers)} />}
    {holdNo || (price != null && stl && !show) ? null : price != null && stl ? <p className="dc-ft">النطاق محسوب على أرقام {dateAr(String(d.price_date || d.as_of || '')).split(' ').slice(1).join(' ')}، والسعر اللي فوق من {dateAr(stl).split(' ').slice(1).join(' ')}.</p> : price != null ? <p className="dc-ft">أرقام الإقفال بتاريخ {dateAr(String(d.price_date || d.as_of || '')).split(' ').slice(1).join(' ')}.</p> : <p className="dc-ft">لسه مفيش سعر تداول للسهم ده، فمفيش علامة سعر على النطاق ولا نسبة.</p>}
    {foot}
  </section>;
}

function PBCard({ code, close, date: dt, prev }: { code: string; close?: number; date?: string; prev?: number }) {
  const [d0, setD] = useState<any>(undefined); const [rt, setRt] = useState(0);
  const d = d0 && typeof d0.price === 'string' && d0.price.trim() !== '' && isFinite(Number(d0.price)) ? { ...d0, price: Number(d0.price) } : d0;
  const stx = useStatus(code);
  // status stocks: price is the last real close with its own date (none for stocks that never traded)
  const sp = stx && stx.status !== 'not_trading_yet' && typeof stx.last_close === 'number' && stx.last_close > 0 && (stx.last_close_as_of || stx.last_traded) ? stx : null;
  const spd = sp ? String(sp.last_close_as_of || sp.last_traded) : '';
  useEffect(() => { let on = true; setD(undefined); pload(code).then(j => on && setD(j)); return () => { on = false; }; }, [code, rt]);
  const style = <style>{CSS + PBCSS}</style>; const foot0 = <p className="dc-ft">دي قراءة تحليلية مش توصية بشراء أو بيع، والقرار النهائي قرارك ومسؤوليتك.</p>;
  const sess = '2026-11-26';
  const ddiff = (a: string, b: string) => Math.round((Date.parse(b + 'T00:00:00Z') - Date.parse(a + 'T00:00:00Z')) / 864e5);
  const stale = !!sp && ['halted', 'dormant', 'thin'].includes(stx.status) && ddiff(spd, sess) > 14;
  const date = dt ? String(dt).slice(0, 10) : '';
  if (d === undefined) return <section className="dc" aria-label="ملخص القرار">{style}{<div className="dc-top"><span className="dc-t">ملخص القرار</span><span className="dc-tag">تجريبي</span></div>}<p className="dc-ft">بيتحمّل النطاق...</p></section>;
  if (d === FAILED) return <section className="dc" aria-label="ملخص القرار">{style}{<div className="dc-top"><span className="dc-t">ملخص القرار</span><span className="dc-tag">تجريبي</span></div>}<div className="dc-v">مقدرتش أحمّل النطاق دلوقتي. ده مش معناه إن مفيش نطاق للسهم.</div><button type="button" className="eg-chip" style={{ minHeight: 44, marginTop: 8 }} onClick={() => setRt(x => x + 1)}>جرب تاني</button>{foot0}</section>;
  if (d && d.headline_ar && Array.isArray(d.lines_ar) && (typeof d.price === 'number' || d.price === null)) {
    const live = typeof close === 'number' && close > 0 && date;
    // no confirmed trading (status file): never the par or feed price; only the dated last confirmed close when the status file has one
    const blk0 = !!stx && ['not_trading_yet', 'no_trades_in_data', 'temporary_listing_sme', 'halted'].includes(stx.status);
    const fst = sp && (blk0 || ['dormant', 'thin'].includes(stx.status)) && ddiff(spd, sess) > 14 ? spd : '';
    const blk = blk0 || !!fst;
    const bpx = blk ? (sp ? sp.last_close : null) : live ? close! : d.price; const bdt = blk ? (sp ? spd : '') : live ? date : String(d.price_date || d.as_of || '');
    return <Final6 d={d} price={bpx} pdt={bdt} prev={blk ? undefined : prev} stl={fst} stlTr={!!(sp && sp.last_traded)} nt={!!(blk && sp && !sp.last_traded)} src={stx && typeof stx.status_ar === 'string' && stx.status_ar.indexOf('African Markets') >= 0 && sp && !sp.last_traded ? 'African Markets' : ''} style={style} head={<div className="dc-top"><span className="dc-t">ملخص القرار</span><span className="dc-tag">تجريبي</span></div>} foot={<p className="dc-ft">دي قراءة تحليلية مش توصية بشراء أو بيع، والقرار النهائي قرارك ومسؤوليتك.</p>} />;
  }
  const method = d && d.method ? String(d.method) : 'pb_peers';
  const hist = method === 'price_history_52w', usd = !!d && (d.currency === 'USD' || method === 'usd_pb_peers');
  const unit = usd ? 'دولار' : 'جنيه';
  // USD stocks: no currency conversion, compare in USD only, with the file's own price
  // pages that pass no live close (status pages): use the file price with the file's own date
  const fpx = !stx && !usd && !(typeof close === 'number' && close > 0) && d && typeof d.price === 'number' && d.price > 0 ? d.price : null;
  const eff = date || (fpx != null ? String(d.price_date || d.as_of || '') : '');
  const price = sp ? sp.last_close : stx ? null : fpx != null ? fpx : usd ? (d && typeof d.price === 'number' ? d.price : null) : (typeof close === 'number' && close > 0 ? close : null);
  const pdt = sp ? spd : usd ? String(d && d.as_of || '') : eff;
  const head = <div className="dc-top"><span className="dc-t">ملخص القرار</span><span className="dc-tag">تجريبي</span></div>;
  const foot = <p className="dc-ft">دي قراءة تحليلية مش توصية بشراء أو بيع، والقرار النهائي قرارك ومسؤوليتك.</p>;
  const placeholder = (!stx || stx.status === 'no_trades_in_data') && !!d && d.method === 'none' && (Array.isArray(d.review_flags) ? d.review_flags : []).some((f: any) => /52-week low = high = last price/.test(String(f)));
  const newl = !!d && !!d.single_source && d.single_source.is_single_source === true;
  const sinceFirst = !!d && d.range_label === 'since_first_trade';
  const px = !placeholder && price != null && pdt ? <div className="dc-px"><N v={price} /><small>{unit}، {usd ? 'سعر ' : 'إقفال '}{dateAr(pdt)}</small>{newl || (sp && stx && stx.status === 'new_listing') ? <p className="dc-ft">السعر من مصدر واحد.</p> : null}</div> : null;
  const rg = d && d.range && typeof d.range.low === 'number' && typeof d.range.high === 'number' ? d.range : null;
  const neg = !!d && !!rg && !hist && (rg.low <= 0 || (typeof d.own_bvps === 'number' && d.own_bvps <= 0));
  if (!d || !rg || neg) {
    const line = neg ? 'القيمة الدفترية للسهم تحت الصفر، فمفيش نطاق P/B ليه معنى.' : !d ? 'مفيش نطاق سعر تقديري للسهم ده.' : d.method === 'none' && d.confidence_ar ? String(d.confidence_ar) : 'مفيش نطاق: ' + (d.missing_ar ? String(d.missing_ar).replace(/[.،]$/, '') : NOR(String(d.status || ''), String(d.missing || ''))) + '.';
    return <section className="dc" aria-label="ملخص القرار">{style}{head}{px}{placeholder ? <div className="dc-ft">مفيش تداول في بياناتنا.</div> : null}<div className="dc-v">{line}</div>{d && d.profile && d.profile.last_updated ? <p className="dc-ft">ملف الشركة على موقع arabfinance.com آخر تحديث له: <bdi dir="ltr">{String(d.profile.last_updated)}</bdi>.</p> : null}{foot}</section>;
  }
  const mm = d.multiples || {};
  const tag = String(d.confidence_ar || '').split(':')[0] || 'ثقة منخفضة';
  const lvl = String(d.confidence_level || ''), noConf = lvl === 'none';
  const weak = d.tier === 3 || /ضعيفة/.test(tag) || lvl === 'very_weak' || noConf;
  const same = price != null && !!pdt && (!!sp || usd || (d.price_date || d.as_of) === eff || (hist && String(d.as_of) === eff));
  const flat = rg.low === rg.high;
  const W52 = sinceFirst || (stx && stx.status === 'new_listing') ? 'من أول تداول' : 'في آخر 52 أسبوع';
  const hiPb = typeof d.own_pb_at_price === 'number' && d.own_pb_at_price >= 20;
  const far = same && !stale && price != null && price > 0 && rg.low > 0 && rg.high > 0 ? (price * 2.5 <= rg.low ? { dir: 'تحته', x: rg.low / price } : price >= rg.high * 2.5 ? { dir: 'فوقه', x: price / rg.high } : null) : null;
  const noRg = !hist && !flat && (weak || !!far || hiPb);
  const lo = Math.min(rg.low, price != null ? price : rg.low) * 0.94, hi = Math.max(rg.high, price != null ? price : rg.high) * 1.04, X = (v: number) => (hi > lo ? ((v - lo) / (hi - lo)) * 100 : 50);
  const pos = same ? (price! > rg.high ? 'فوق' : price! < rg.low ? 'تحت' : 'جوه') : '';
  const bvDate = /[\u0600-\u06FF]|^\d/.test(String(d.own_bvps_date || '')) ? String(d.own_bvps_date) : 'آخر ربع في بيانات السوق، تاريخه مش معروف';
  const conv = /USD/.test(String(d.own_bvps_source || ''));
  const bvSrc = conv ? 'محوّلة من قوائم مالية بالدولار' : d.own_bvps_source === 'reviewed statements' ? 'من القوائم المالية' : 'من بيانات السوق';
  const flags: React.ReactNode[] = [];
  (Array.isArray(d.review_flags) ? d.review_flags : []).forEach((f: any, i: number) => {
    const t = String(f);
    if (/spread very wide/.test(t) && typeof mm.min === 'number' && typeof mm.max === 'number') flags.push(<li key={'f' + i}>مدى P/B بين الشركات المقارنة واسع جدا: من <N v={mm.min} /> لـ <N v={mm.max} /> مرة.</li>);
    else if (/raises the top of the range/.test(t)) { const m = /\(([\d.]+) vs ([\d.]+) without it\)/.exec(t); if (m) flags.push(<li key={'f' + i}>شركة مقارنة واحدة (جديدة في البورصة وخسرانة) رفعت أعلى النطاق: الحد الأعلى <N v={+m[1]} /> بيها و<N v={+m[2]} /> من غيرها.</li>); }
    else if (/^feed drift/.test(t)) {
      const o = /own P\/B moved ([\d.]+) \((\d+:\d+) file\) -> ([\d.]+) \((\d+) Nov pull\)/.exec(t), q = /peer P\/B changed vs (\d+:\d+) file: ([A-Z0-9,]+)/.exec(t);
      if (o) flags.push(<li key={'fo' + i}>P/B بتاع السهم نفسه اتحرك في بيانات السوق: من <N v={+o[1]} /> (ملف الساعة <bdi dir="ltr">{o[2]}</bdi>) لـ <N v={+o[3]} /> (سحبة {o[4]} نوفمبر).</li>);
      if (q) flags.push(<li key={'fq' + i}>P/B شركات مقارنة (<bdi dir="ltr">{q[2].split(',').join(' ، ')}</bdi>) اتغير عن ملف الساعة <bdi dir="ltr">{q[1]}</bdi>، فالنطاق ممكن يتحرك.</li>);
    }
    else if (/differs from feed/.test(t)) flags.push(<li key={'f' + i}>القيمة الدفترية للسهم في القوائم مختلفة عن اللي بتطلع من بيانات السوق، فالنطاق ممكن يتحرك.</li>);
    else if (/USD peers/.test(t)) flags.push(<li key={'f' + i}>الشركات المقارنة المسعّرة بالدولار قليلة ومن قطاعات مختلطة، فالنطاق واسع جدا وللاستدلال بس.</li>);
  });
  const peers: any[] = Array.isArray(d.peers) ? d.peers : [];
  const rs = /pulled (\d+) Nov (\d{4})/.exec(String(d.range_source || ''));
  const pdate = d.peer_data_date_ar ? String(d.peer_data_date_ar)
    : hist ? (W52 === 'من أول تداول' ? 'مدى السعر من أول تداول من بيانات السوق' : 'مدى الـ52 أسبوع من بيانات السوق') + (rs ? ' (سحبة ' + rs[1] + ' نوفمبر ' + rs[2] + ')' : '') + (price != null && pdt && !placeholder ? '، وسعر الإقفال ' + dateAr(pdt).split(' ').slice(1).join(' ') + '.' : '.')
    : 'بيانات الشركات المقارنة بتاريخ ' + dateAr(String(d.as_of || '')).split(' ').slice(1).join(' ') + '.';
  const mline = d.method_ar ? String(d.method_ar) : 'نطاق من مقارنة السعر بالقيمة الدفترية (P/B) للشركات المشابهة';
  return <section className="dc" aria-label="ملخص القرار">{style}
    {head}
    <div className="dc-top" style={{ marginTop: 8 }}><span className="dc-pbt">{hist ? 'مدى سعر تاريخي' : usd ? 'P/B بالدولار' : 'مقارنة P/B بس، مش زي بطاقة الطريقتين'}</span><span className={'dc-pbt' + (weak ? ' w' : '')}>{tag}</span></div>
    <p className="dc-ft" style={{ marginTop: 8 }}>الطريقة: {mline}</p>
    {px}
    {hist ? (flat ? <div className="dc-rg">أدنى وأعلى سعر {W52} متساويين: <b><N v={rg.low} /></b> {unit}، يعني مفيش مدى.</div> : <div className="dc-rg">أدنى وأعلى سعر {W52}: من <b><N v={rg.low} /></b> لـ <b><N v={rg.high} /></b> {unit}.</div>)
      : noRg ? null : <div className="dc-rg">نطاق تقديري {usd ? 'بالدولار ' : ''}من مقارنة السعر بالقيمة الدفترية (P/B) بس: من <b><N v={rg.low} /></b> لـ <b><N v={rg.high} /></b> {unit}.</div>}
    {!hist && !flat && !noRg ? <div className="dc-ft">مقارنة بأقران، مش قيمة عادلة للسهم.</div> : null}
    {!flat && !noRg && <><div className="dc-bar" role="img" aria-label="السعر مقابل النطاق">
      <div className="dc-ov" style={{ left: X(rg.low) + '%', width: Math.max(1, X(rg.high) - X(rg.low)) + '%' }} />
      {price != null && same && !stale && <><div className="dc-pt" style={{ left: X(price) + '%' }} /><div className="dc-pl" style={{ left: Math.min(88, Math.max(12, X(price))) + '%' }}><bdi dir="ltr">{f2(price)}</bdi></div></>}
    </div>
    <div className="dc-ax"><span>{f2(lo)}</span><span>{f2(hi)}</span></div></>}
    {hist ? <div className="dc-v">{same && !flat ? 'السعر ' + pos + (W52 === 'من أول تداول' ? ' مدى سعر من أول تداول.' : ' مدى آخر 52 أسبوع.') : (W52 === 'من أول تداول' ? 'ده مدى سعر من أول تداول.' : 'ده مدى سعر آخر 52 أسبوع.')}<span>ده مدى سعر حصل فعلا، مش تقدير للسعر العادل ولا حكم.</span></div>
      : stale ? <div className="dc-v">آخر تداول كان يوم {dateAr(spd)}، فمش بنقارن السعر القديم بالنطاق.<span>النطاق ده من أرقام 2026، والسعر مش من نفس الفترة.</span></div>
      : weak ? <div className="dc-v">{noConf ? 'مفيش ثقة كفاية' : 'ثقة ضعيفة جدا'}، فمش بنعرض نطاق سعر.<span>الأرقام تحت للاطلاع بس، ومنقارنش بيها السعر ولا بنقول حكم.</span></div>
      : far ? <div className="dc-v">السعر بعيد جدا عن نطاق المقارنة، فمش بنعرض النطاق.<span>الأرقام تحت للاطلاع بس، ومفيش حكم.</span></div>
      : hiPb ? <div className="dc-v">السعر بيساوي <N v={d.own_pb_at_price} /> مرة القيمة الدفترية للسهم، ودي نسبة عالية جدا، فمش بنعرض نطاق.<span>الشركة ما وضحتش سبب النسبة دي، ومفيش حكم.</span></div>
      : same ? <div className="dc-v">السعر {pos} النطاق ده.<span>ده وصف للأرقام الحالية، مش حكم.</span></div>
      : stx && price == null ? <div className="dc-v">مفيش مقارنة للسعر بالنطاق.<span>{stx.status === 'not_trading_yet' ? 'السهم لسه ماتداولش، فمفيش سعر تداول نقارن بيه.' : stx.status === 'new_listing' ? 'السهم إدراج جديد ومفيش سعر مؤكد من مصدر بياناتنا.' : stx.status === 'temporary_listing_sme' ? 'السهم مقيد مؤقتا ومفيش تداول حديث نقارن بيه.' : 'مفيش سعر تداول حديث نقارن بيه.'}</span></div>
      : <div className="dc-v">مفيش مقارنة للسعر بالنطاق.<span>تاريخ إقفال الصفحة غير تاريخ بيانات النطاق.</span></div>}
    <ol>
      {typeof d.own_bvps === 'number' && d.own_bvps <= 0 && <li>القيمة الدفترية للسهم تحت الصفر (<N v={d.own_bvps} /> جنيه للسهم، {bvSrc})، فمقارنة P/B ملهاش معنى.</li>}
      {!stale && d.own_pb_at_price != null && typeof d.own_bvps === 'number' && d.own_bvps > 0 && <li>السعر بيساوي <N v={d.own_pb_at_price} /> مرة القيمة الدفترية للسهم (<N v={d.own_bvps} /> جنيه للسهم، {bvSrc}{conv ? ' ' : '، '}{bvDate}).</li>}
      {typeof mm.low === 'number' && typeof mm.high === 'number' && <li>{d.n_peers} شركة {LEVEL[d.peer_level] || (usd ? 'مسعّرة بالدولار' : 'مشابهة')} بتتداول على P/B من <N v={mm.low} /> لـ <N v={mm.high} /> مرة{typeof mm.median === 'number' ? <>، والوسيط <N v={mm.median} /></> : null}. بنضرب ده في القيمة الدفترية للسهم.</li>}
      <li>{d.confidence_ar}</li>
      {far && <li>السعر الحالي بعيد جدا عن {noRg ? 'نطاق المقارنة' : 'النطاق'} ({far.dir} بحوالي <bdi dir="ltr">{far.x.toFixed(1)}</bdi> مرات)، فالقراءة دي للاستدلال بس.</li>}
      {conv && <li>النطاق بيتحرك مع سعر صرف الدولار.</li>}
      {flags}
    </ol>
    {!(stale && stx.status === 'thin') && <PeerList peers={peers} metric="pb" />}
    <p className="dc-ft">{pdate}</p>
    {foot}
  </section>;
}

// batches switched on (B1 = portfolio, B2 = rest of EGX30, B3 = 65 EGX70/others); each batch passes the gate before it is added
const B2 = ["EMFD", "ETEL", "ISPH", "MCQE", "MFPC", "PHDC", "RAYA", "EFIH", "GBCO", "RMDA", "TMGH", "CLHO", "EFID", "ORAS", "SKPC", "BTFH", "EAST", "ABUK", "CCAP", "JUFO", "VLMRA", "AMOC", "EGAL", "FWRY", "HELI", "ADIB", "ALCN"];
const B3 = ["UEGC", "ASCM", "LCSW", "CSAG", "OFH", "ARAB", "COSG", "POUL", "PRCL", "DSCW", "MPRC", "ETRS", "EHDR", "ELSH", "EXPA", "ISMQ", "MCRO", "MEPA", "ATQA", "MTIE", "OCDI", "ZMID", "EGTS", "ISMA", "ENGC", "TAQA", "AMER", "IEEC", "SVCE", "AMIA", "SCEM", "ICFC", "KABO", "MPCO", "SWDY", "ACTF", "AIH", "MPCI", "ASPI", "OBRI", "CNFN", "HDBK", "ATLC", "IDRE", "DAPH", "CIEB", "ZEOT", "SIPC", "MOED", "GPIM", "SDTI", "VALU", "NCCW", "NIPH", "AIFI", "ARCC", "ELEC", "ORWE", "OIH", "ELKA", "GDWA", "GOUR", "MBSC", "EGCH", "PRDC"];
const B4 = ["AALR", "ACAMD", "ACAP", "ACFR", "ACGC", "ADCI", "ADPC", "ADRI", "AFDI", "AFMC", "AIDC", "AJWA", "ALUM", "AMES", "AMII", "AMPI", "APSW", "AREH", "AXPH", "BIDI", "BIGP", "BINV", "BIOC", "BQDC", "CAED", "CANA", "CCRS", "CEFM", "CERA", "CFGH", "CICH", "CIRA", "COPR", "CPCI", "CPME", "CRST", "DEIN", "DGTZ", "DOMT", "DTPP", "EALR", "EASB", "EBSC", "ECAP", "EDFM", "EEII", "EFIC", "EGAS", "EGBE", "EGOTH", "EGREF", "EGSA", "ELNA", "ELWA", "EOSB", "EPCO", "FAIT", "FAITA", "FCMD", "FERC", "FIRE", "FNAR", "FTNS", "GGCC", "GGRN", "GIHD", "GMCI", "GRCA", "GSSC", "GTEX", "GTWL"];
const B5 = ["MASR", "BONY", "HRHO", "UNIP", "PHAR", "ORHD", "HALN", "HBCO", "IBCT", "ICID", "ICLE", "IFAP", "INEG", "INFI", "IRON", "KORA", "KRDI", "KWIN", "KZPC", "LUTS", "MAAL", "MBEG", "MEGM", "MENA", "MFSC", "MHOT", "MICH", "MILS", "MIPH", "MISR", "MITR", "MMAT", "MMHC", "MOIL", "MOIN", "MOSC", "NAHO", "NAPR", "NARE", "NBCC", "NEDA", "NFCI", "NHPS", "NINH", "NMIN", "OCPH", "ODIN", "OLFI", "PHGC", "PHTV", "POCO", "PRMH", "QNBE", "RACC", "RAKT", "RKAZ", "ROTO", "RREI", "RTVC", "RUBX", "SAUD", "SCFM", "SCTS", "SEIG", "SIEG", "SMFR", "SNFC", "SPIN", "SPMD", "SUGR", "TALM", "TANM", "TRTO", "TWSA", "TYCN", "UBEE", "UEFM", "UNIT", "UPMS", "UTOP", "VERT", "WCDF", "WKOL"];
export const CARD_ON = new Set<string>([...B2, ...B3, ...B4, ...B5]);
export function DecisionCard({ code, close, date, prev }: { code: string; close?: number; date?: string; prev?: number }) {
  return guarded(code)?<ClosedValuation code={code}/>:<PBCard code={code} close={close} date={date} prev={prev} />;
}

export function Final6(props:any){return guarded(props.d?.code)?<ClosedValuation code={props.d.code}/>:<LegacyFinal6 {...props}/>;}
