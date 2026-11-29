import React, { useEffect, useState } from 'react';
import { useStatus } from './StockStatus';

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
const load = (f: string) => ld[f] || (ld[f] = fetch('studies_rest/studies_rest/' + f, { cache: 'no-store' }).then(r => (r.ok ? r.json() : null)).catch(() => null));
const FILE = (c: string) => (c === 'COMI' || c === 'TMGH' ? 'fair_value_wide.json' : 'fair_value_sourced_six.json');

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

function TwoCard({ code, close, date: dt }: { code: string; close?: number; date?: string }) {
  const [fin, setFin] = useState<any>(null);
  useEffect(() => { load(FILE(code)).then(j => setFin(j && j.stocks && j.stocks[code] ? j.stocks[code] : null)); }, [code]);
  const price = typeof close === 'number' && close > 0 ? close : null;
  const date = dt ? String(dt).slice(0, 10) : '';
  const norm = (m: any) => { const v = m && m.values ? m.values : m; return v && typeof v.conservative === 'number' && typeof v.optimistic === 'number' ? { values: { conservative: v.conservative, optimistic: v.optimistic } } : null; };
  const ms = fin && Array.isArray(fin.methods) ? fin.methods.map(norm).filter((m: any) => m) : [];
  const style = <style>{CSS}</style>;
  if (price == null || !date) return <section className="dc" aria-label="ملخص القرار">{style}<div className="dc-t">ملخص القرار</div><p className="dc-ft">مفيش سعر إقفال للسهم ده دلوقتي.</p></section>;
  const fresh = <div className="dc-fresh">أسعار إقفال يوم {dateAr(date)}</div>;
  if (ms.length < 1) return <section className="dc" aria-label="ملخص القرار">{style}<div className="dc-top"><span className="dc-t">ملخص القرار</span><span className="dc-tag">تجريبي</span></div>{fresh}<div className="dc-px"><N v={price} /><small>جنيه</small></div><div className="dc-v">مفيش نطاق سعر عادل تقديري للسهم ده.</div></section>;
  const los = ms.map((m: any) => m.values.conservative as number), his = ms.map((m: any) => m.values.optimistic as number);
  const minLo = Math.min(...los), maxHi = Math.max(...his), maxLo = Math.max(...los), minHi = Math.min(...his);
  const allOverlap = maxLo <= minHi;
  const spread = (maxHi / minLo - 1) * 100;
  const agg = fin && fin.aggregate && typeof fin.aggregate.conservative === 'number' && typeof fin.aggregate.optimistic === 'number' ? fin.aggregate : null;
  // one range only: the shared band of all methods, else the two-of-three band the fair-value tab already shows
  let bl: number | null = null, bh: number | null = null, bnote = '';
  if (ms.length >= 2 && allOverlap) { bl = maxLo; bh = minHi; bnote = ms.length === 2 ? 'الطريقتين' : 'الطرق كلها'; }
  else {
    let best: [number, number, number] | null = null;
    for (let i = 0; i < ms.length; i++) for (let j = i + 1; j < ms.length; j++) { const lo = Math.max(los[i], los[j]), hi = Math.min(his[i], his[j]); if (lo <= hi && (!best || hi - lo < best[1] - best[0])) best = [lo, hi, 2]; }
    if (best) { bl = best[0]; bh = best[1]; bnote = 'طريقتين من ' + ms.length; }
  }
  const single = ms.length === 1;
  if (single) { bl = null; bh = null; }
  const disagree = single || !allOverlap || spread > 100;
  const lo = Math.min(minLo, price) * 0.94, hi = Math.max(maxHi, price) * 1.04, X = (v: number) => ((v - lo) / (hi - lo)) * 100;
  const pos = bl != null && bh != null ? (price > bh ? 'فوق' : price < bl ? 'تحت' : 'جوه') : '';
  const conf = fin && fin.confidence && fin.confidence.level_ar ? fin.confidence.level_ar : 'منخفضة';
  const reasons: React.ReactNode[] = [];
  reasons.push(single ? <li key="1">{fin && fin.aggregate && fin.aggregate.reason_ar ? String(fin.aggregate.reason_ar).replace(/\.$/, '') : 'طريقة واحدة بس عندها رقم'}.</li>
    : !allOverlap ? <li key="1">الطرق مش متفقة: أقل رقم <N v={minLo} /> وأعلى رقم <N v={maxHi} /> جنيه.</li>
    : disagree ? <li key="1">الطريقتين بيتقاطعوا، بس المدى واسع: من <N v={minLo} /> لـ <N v={maxHi} /> جنيه.</li>
    : <li key="1">{ms.length === 2 ? 'الطريقتين' : 'الطرق'} بيتقاطعوا، ومدى كل الطرق من <N v={minLo} /> لـ <N v={maxHi} /> جنيه.</li>);
  if (bl != null && bh != null) reasons.push(<li key="2">إقفال <N v={price} /> {pos} النطاق اللي {bnote} متفقين عليه (<N v={bl} /> لـ <N v={bh} />).</li>);
  else if (single) reasons.push(<li key="2">إقفال <N v={price} /> {price > maxHi ? 'فوق' : price < minLo ? 'تحت' : 'جوه'} مدى الطريقة دي (<N v={minLo} /> لـ <N v={maxHi} />)، ودي قراءة طريقة واحدة بس.</li>);
  else reasons.push(<li key="2">مفيش نطاق مشترك بين الطرق، فمفيش رقم نقارن بيه السعر.</li>);
  const nt: string[] = [];
  if (fin && fin.aggregate && fin.aggregate.noncore_warning_ar) nt.push(String(fin.aggregate.noncore_warning_ar));
  if (fin && fin.aggregate && /متحفظ/.test(String(fin.aggregate.reason_ar || ''))) nt.push('الأرقام مبنية على أموال مساهمين وربح مراجع الحسابات متحفظ عليهم.');
  reasons.push(<li key="3">الثقة {conf}: {fin && fin.confidence && fin.confidence.reason_ar ? String(fin.confidence.reason_ar).split('. ')[0].replace(/\.$/, '').replace(/ \([^)]*\)/, '') : 'الأرقام من مصدر مجاني ومش متراجعة على كل القوائم'}.</li>);
  return <section className="dc" aria-label="ملخص القرار">{style}
    <div className="dc-top"><span className="dc-t">ملخص القرار</span><span className="dc-tag">تجريبي</span></div>
    {fresh}
    <div className="dc-px"><N v={price} /><small>جنيه، إقفال {dateAr(date)}</small></div>
    {single ? <div className="dc-rg">نطاق طريقة واحدة بس: من <b><N v={minLo} /></b> لـ <b><N v={maxHi} /></b> جنيه، من غير طريقة تانية تأكده.</div> : bl != null && bh != null ? <div className="dc-rg">نطاق السعر العادل التقديري: من <b><N v={bl} /></b> لـ <b><N v={bh} /></b> جنيه ({allOverlap ? bnote + ' متفقين' : bnote}).</div> : <div className="dc-rg">نطاق السعر العادل التقديري: مفيش، لأن الطرق مالهاش نطاق مشترك.</div>}
    <div className="dc-bar" role="img" aria-label="السعر مقابل نطاق السعر العادل التقديري">
      <div className="dc-span" style={{ left: X(minLo) + '%', width: (X(maxHi) - X(minLo)) + '%' }} />
      {bl != null && bh != null && <div className="dc-ov" style={{ left: X(bl) + '%', width: Math.max(1, X(bh) - X(bl)) + '%' }} />}
      <div className="dc-pt" style={{ left: X(price) + '%' }} /><div className="dc-pl" style={{ left: Math.min(88, Math.max(12, X(price))) + '%' }}><bdi dir="ltr">{f2(price)}</bdi></div>
    </div>
    <div className="dc-ax"><span>{f2(minLo)}</span><span>{f2(maxHi)}</span></div>
    <div className="dc-leg">{bl != null && <span><i style={{ background: '#6a717c' }} />النطاق المشترك</span>}<span><i style={{ background: '#2b323c' }} />{single ? 'مدى الطريقة الوحيدة' : 'مدى كل الطرق'}</span><span><i style={{ background: '#fff', width: 3 }} />إقفال {dateAr(date).split(' ').slice(1, 3).join(' ')}</span></div>
    {disagree ? <div className="dc-v">مفيش حكم واحد نقدر نقوله دلوقتي.<span>{single ? 'فيه طريقة واحدة بس عندها رقم، فمنقولش السعر أعلى ولا أقل من النطاق.' : (allOverlap ? 'المدى بين الطرق واسع جدا، فمنقولش السعر أعلى ولا أقل من النطاق.' : 'الطرق مش متفقة على نطاق واحد، فمنقولش السعر أعلى ولا أقل من النطاق.')}</span></div>
      : <div className="dc-v">السعر {pos} النطاق المشترك.<span>ده وصف للأرقام الحالية، مش حكم.</span></div>}
    <ol>{reasons}</ol>
    <p className="dc-ft">{fin && fin.peer_data_date_ar ? fin.peer_data_date_ar : 'تاريخ بيانات الشركات المقارنة مش مسجل.'}</p>
    {nt.map((x, i) => <p key={i} className="dc-ft">ملاحظة: {x}</p>)}
    <p className="dc-ft">دي قراءة تحليلية مش توصية بشراء أو بيع، والقرار النهائي قرارك ومسؤوليتك.</p>
  </section>;
}

// P/B-only card (one comparison, weaker than the two-method cards). Reads studies_rest/pb/<CODE>.json.
const TWO = ['COMI', 'TMGH', 'MASR', 'BONY', 'HRHO', 'UNIP', 'PHAR', 'ORHD'];
const PBCSS = `
.dc-pbt{font-size:12px;border:1px solid #454950;color:#b4bac4;border-radius:10px;padding:2px 8px;white-space:nowrap}
.dc-pbt.w{border-color:#de575b;color:#e8898c}
.dc-det{margin:10px 0 0}.dc-det summary{min-height:44px;display:flex;align-items:center;font-size:13px;color:#b4bac4;cursor:pointer}
.dc-det ul{margin:0;padding-inline-start:20px;font-size:12.5px;line-height:1.9;color:#b4bac4}
`;
const pload = (c: string) => load('pb/' + c + '.json');
const nameOf = (p: any) => (p && p.name_ar ? p.name_ar : <bdi dir="ltr">{p && p.code}</bdi>);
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
function Final6({ d, price, pdt, prev, style, head, foot }: { d: any; price: number | null; pdt: string; prev?: number; style: any; head: any; foot: any }) {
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
  const hid = dropPct != null || exHide;
  const show = !!rg && !hid;
  const pos = show && price != null ? (price > rg.high ? 'فوق' : price < rg.low ? 'تحت' : 'جوه') : '';
  // band-edge / flat cards: the card's own headline and band_edge_ar speak; the page never computes its own above/below box for them
  const edgeTxt = typeof d.band_edge_ar === 'string' ? d.band_edge_ar.trim() : '';
  const gapOut = show && price != null ? (price > rg.high ? price - rg.high : price < rg.low ? rg.low - price : 0) : 0;
  const nearIn = show && gapOut > 0 && d.price_marker === 'inside' && gapOut < 0.2 * (rg.high - rg.low);
  const flatBand = !!rg && rg.low === rg.high;
  const cardSays = show && !!String(d.headline_ar || '').trim() && (!!edgeTxt || nearIn || flatBand);
  const pm = price != null && show ? (cardSays ? Math.min(rg.high, Math.max(rg.low, price)) : price) : price;
  const lo = show ? Math.min(rg.low, pm != null ? pm : rg.low) * 0.94 : 0, hi = show ? Math.max(rg.high, pm != null ? pm : rg.high) * 1.04 : 1;
  const X = (v: number) => (hi > lo ? ((v - lo) / (hi - lo)) * 100 : 50);
  const tag = String(d.confidence_ar || '').split(':')[0] || 'ثقة منخفضة';
  const head1 = exHide ? 'النطاق القديم اتشال من تاريخ استحقاق ' + (rights && pb === rights ? 'زيادة رأس المال' : corp && pb === corp ? 'تغيير عدد الأسهم' : 'الأسهم المجانية') + '، بنحدّث الأرقام.' : dropPct != null ? 'السعر نزل حوالي ' + dropPct + '% في جلسة واحدة، فبنخفي النطاق القديم لحد ما نحدّث الأرقام.'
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
    <div className="dc-top" style={{ marginTop: 8 }}><span className="dc-pbt">{rg ? 'نطاق تقريبي' : 'نقطة مسجلة بس'}</span><span className="dc-pbt w">{tag}</span></div>
    <p className="dc-ft" style={{ marginTop: 8 }}>{T(d.method_ar)}</p>{show && mlab && mlab.show_high_label === true && mlab.low_label ? <p className="dc-ft">الحد الأدنى: {T(mlab.low_label)}</p> : null}{show && mlab && mlab.show_high_label === true && mlab.high_label ? <p className="dc-ft">الحد الأعلى: {T(mlab.high_label)}</p> : null}
    {price != null && pdt ? <div className="dc-px"><N v={price} /><small>جنيه، إقفال {dateAr(pdt)}</small></div> : null}
    {show ? <div className="dc-rg">نطاق تقريبي: من <b><N v={rg.low} /></b> لـ <b><N v={rg.high} /></b> جنيه.</div> : null}
    {show && rg.low !== rg.high ? <><div className="dc-bar" role="img" aria-label="السعر مقابل النطاق">
      <div className="dc-ov" style={{ left: X(rg.low) + '%', width: Math.max(1, X(rg.high) - X(rg.low)) + '%' }} />
      {pm != null && price != null && <><div className="dc-pt" style={{ left: X(pm) + '%' }} /><div className="dc-pl" style={{ left: Math.min(88, Math.max(12, X(pm))) + '%' }}><bdi dir="ltr">{f2(price)}</bdi></div></>}
    </div>
    <div className="dc-ax"><span>{f2(lo)}</span><span>{f2(hi)}</span></div></> : null}
    {head1 != null ? <div className="dc-v">{T(head1)}</div> : <div className="dc-v">السعر {pos} النطاق التقريبي ({f2(rg.low)} إلى {f2(rg.high)}).<span>ده وصف للأرقام الحالية، مش حكم.</span></div>}
    {cardSays && edgeTxt ? <div className="dc-v" data-tag="band_edge">{T(edgeTxt)}</div> : null}
    {!same && price != null && typeof d.price === 'number' ? <p className="dc-ft">الأرقام والسطور تحت محسوبة على سعر {f2(d.price)} يوم {dateAr(String(d.price_date || d.as_of || '')).split(' ').slice(1).join(' ')}.</p> : null}
    {show ? pending : null}
    {pdLine ? <div className="dc-v" data-tag="cash_dividend_in_price">{T(pdLine)}<span>السعر ده قبل التوزيع.</span></div> : null}
    {ofr ? <div className="dc-v" data-tag="offer_band_reference">{T(ofr.line_ar)}</div> : null}
    {!hid && rs ? <div className="dc-v">{T(rs.label_ar)}: من <N v={rs.range.low} /> لـ <N v={rs.range.high} /> جنيه.</div> : null}
    <ol>
      {lines.filter((t: string) => !(rs && t === rs.line_ar)).map((t: string, i: number) => <li key={'l' + i}>{T(t)}</li>)}
      <li>{T(d.confidence_ar)}</li>
    </ol>
    {Array.isArray(d.peers) && d.peers.length > 0 && <details className="dc-det"><summary>الشركات المقارنة ({d.peers.length})</summary><ul>{d.peers.filter((p: any) => p && p.name && typeof p.pe === 'number').map((p: any, i: number) => <li key={i}>{p.name}: مكرر الربحية <N v={p.pe} /> مرة{(() => { const dd = p.date ? dateAr(String(p.date)).split(' ').slice(1).join(' ') : ''; return dd ? ' (' + dd + ')' : ''; })()}{p.used_in_range === false ? '، مستبعدة من النطاق' : ''}{p.weak_comparable === true ? '، مقارنة ضعيفة' : ''}</li>)}</ul></details>}
    {price != null ? <p className="dc-ft">أرقام الإقفال بتاريخ {dateAr(String(d.price_date || d.as_of || '')).split(' ').slice(1).join(' ')}.</p> : <p className="dc-ft">لسه مفيش سعر تداول للسهم ده، فمفيش علامة سعر على النطاق ولا نسبة.</p>}
    {foot}
  </section>;
}

function PBCard({ code, close, date: dt, prev }: { code: string; close?: number; date?: string; prev?: number }) {
  const [d0, setD] = useState<any>(undefined);
  const d = d0 && typeof d0.price === 'string' && d0.price.trim() !== '' && isFinite(Number(d0.price)) ? { ...d0, price: Number(d0.price) } : d0;
  const stx = useStatus(code);
  // status stocks: price is the last real close with its own date (none for stocks that never traded)
  const sp = stx && !['not_trading_yet', 'temporary_listing_sme'].includes(stx.status) && typeof stx.last_close === 'number' && stx.last_close > 0 && stx.last_traded ? stx : null;
  useEffect(() => { let on = true; pload(code).then(j => on && setD(j)); return () => { on = false; }; }, [code]);
  const style = <style>{CSS + PBCSS}</style>;
  const sess = '2026-11-26';
  const ddiff = (a: string, b: string) => Math.round((Date.parse(b + 'T00:00:00Z') - Date.parse(a + 'T00:00:00Z')) / 864e5);
  const stale = !!sp && ['halted', 'dormant', 'thin'].includes(stx.status) && ddiff(String(sp.last_traded), sess) > 14;
  const date = dt ? String(dt).slice(0, 10) : '';
  if (d === undefined) return null;
  if (d && d.headline_ar && Array.isArray(d.lines_ar) && (typeof d.price === 'number' || d.price === null)) {
    const live = typeof close === 'number' && close > 0 && date;
    return <Final6 d={d} price={live ? close! : d.price} pdt={live ? date : String(d.price_date || d.as_of || '')} prev={prev} style={style} head={<div className="dc-top"><span className="dc-t">ملخص القرار</span><span className="dc-tag">تجريبي</span></div>} foot={<p className="dc-ft">دي قراءة تحليلية مش توصية بشراء أو بيع، والقرار النهائي قرارك ومسؤوليتك.</p>} />;
  }
  const method = d && d.method ? String(d.method) : 'pb_peers';
  const hist = method === 'price_history_52w', usd = !!d && (d.currency === 'USD' || method === 'usd_pb_peers');
  const unit = usd ? 'دولار' : 'جنيه';
  // USD stocks: no currency conversion, compare in USD only, with the file's own price
  // pages that pass no live close (status pages): use the file price with the file's own date
  const fpx = !stx && !usd && !(typeof close === 'number' && close > 0) && d && typeof d.price === 'number' && d.price > 0 ? d.price : null;
  const eff = date || (fpx != null ? String(d.price_date || d.as_of || '') : '');
  const price = sp ? sp.last_close : stx ? null : fpx != null ? fpx : usd ? (d && typeof d.price === 'number' ? d.price : null) : (typeof close === 'number' && close > 0 ? close : null);
  const pdt = sp ? String(sp.last_traded) : usd ? String(d && d.as_of || '') : eff;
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
  const weak = d.tier === 3 || /ضعيفة/.test(tag);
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
    {!flat && !noRg && <><div className="dc-bar" role="img" aria-label="السعر مقابل النطاق">
      <div className="dc-ov" style={{ left: X(rg.low) + '%', width: Math.max(1, X(rg.high) - X(rg.low)) + '%' }} />
      {price != null && same && !stale && <><div className="dc-pt" style={{ left: X(price) + '%' }} /><div className="dc-pl" style={{ left: Math.min(88, Math.max(12, X(price))) + '%' }}><bdi dir="ltr">{f2(price)}</bdi></div></>}
    </div>
    <div className="dc-ax"><span>{f2(lo)}</span><span>{f2(hi)}</span></div></>}
    {hist ? <div className="dc-v">{same && !flat ? 'السعر ' + pos + (W52 === 'من أول تداول' ? ' مدى سعر من أول تداول.' : ' مدى آخر 52 أسبوع.') : (W52 === 'من أول تداول' ? 'ده مدى سعر من أول تداول.' : 'ده مدى سعر آخر 52 أسبوع.')}<span>ده مدى سعر حصل فعلا، مش تقدير للسعر العادل ولا حكم.</span></div>
      : stale ? <div className="dc-v">آخر تداول كان يوم {dateAr(String(sp.last_traded))}، فمش بنقارن السعر القديم بالنطاق.<span>النطاق ده من أرقام 2026، والسعر مش من نفس الفترة.</span></div>
      : weak ? <div className="dc-v">ثقة ضعيفة جدا، فمش بنعرض نطاق سعر.<span>الأرقام تحت للاطلاع بس، ومنقارنش بيها السعر ولا بنقول حكم.</span></div>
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
    {peers.length > 0 && !(stale && stx.status === 'thin') && <details className="dc-det"><summary>الشركات المقارنة ({peers.length})</summary><ul>{peers.map((p: any, i: number) => <li key={i}>{nameOf(p)}: P/B <N v={+p.pb} /></li>)}</ul></details>}
    <p className="dc-ft">{pdate}</p>
    {foot}
  </section>;
}

// batches switched on (B1 = portfolio, B2 = rest of EGX30, B3 = 65 EGX70/others); each batch passes the gate before it is added
const B2 = ["EMFD", "ETEL", "ISPH", "MCQE", "MFPC", "PHDC", "RAYA", "EFIH", "GBCO", "RMDA", "TMGH", "CLHO", "EFID", "ORAS", "SKPC", "BTFH", "EAST", "ABUK", "CCAP", "JUFO", "VLMRA", "AMOC", "EGAL", "FWRY", "HELI", "ADIB", "ALCN"];
const B3 = ["UEGC", "ASCM", "LCSW", "CSAG", "OFH", "ARAB", "COSG", "POUL", "PRCL", "DSCW", "MPRC", "ETRS", "EHDR", "ELSH", "EXPA", "ISMQ", "MCRO", "MEPA", "ATQA", "MTIE", "OCDI", "ZMID", "EGTS", "ISMA", "ENGC", "TAQA", "AMER", "IEEC", "SVCE", "AMIA", "SCEM", "ICFC", "KABO", "MPCO", "SWDY", "ACTF", "AIH", "MPCI", "ASPI", "OBRI", "CNFN", "HDBK", "ATLC", "IDRE", "DAPH", "CIEB", "ZEOT", "SIPC", "MOED", "GPIM", "SDTI", "VALU", "NCCW", "NIPH", "AIFI", "ARCC", "ELEC", "ORWE", "OIH", "ELKA", "GDWA", "GOUR", "MBSC", "EGCH", "PRDC"];
const B4 = ["AALR", "ACAMD", "ACAP", "ACFR", "ACGC", "ADCI", "ADPC", "ADRI", "AFDI", "AFMC", "AIDC", "AJWA", "ALUM", "ALXD", "AMES", "AMII", "AMPI", "ANCC", "APSW", "AREH", "AXPH", "BIDI", "BIGP", "BINV", "BIOC", "BQDC", "CAED", "CANA", "CCRS", "CEFM", "CERA", "CFGH", "CICH", "CID", "CIRA", "COPR", "CPCI", "CPME", "CRST", "DCCC", "DEIN", "DGTZ", "DOMT", "DTPP", "EALR", "EASB", "EBSC", "ECAP", "EDFM", "EEII", "EEP", "EFAC", "EFIC", "EGAS", "EGBE", "EGOTH", "EGREF", "EGS65101C015", "EGS65621C012", "EGS65861C014", "EGS72L31C011", "EGS73M81C012", "EGSA", "EGWA", "ELAB", "ELNA", "ELWA", "ENPI", "EOSB", "EPCO", "EPPK", "FAIT", "FAITA", "FCMD", "FERC", "FIRE", "FNAR", "FTNS", "GEOS", "GGCC", "GGRN", "GIHD", "GMCI", "GPPL", "GRCA", "GROV", "GSSC", "GTEX", "GTWL"];
const B5 = ["HALN", "HBCO", "HDST", "IBCT", "ICID", "ICLE", "IFAP", "INEG", "INFI", "IRON", "KNGC", "KORA", "KRDI", "KWIN", "KZPC", "LUTS", "MAAL", "MBEG", "MEGM", "MENA", "MFSC", "MHOT", "MICH", "MILS", "MIPH", "MISR", "MITR", "MLIC", "MMAT", "MMHC", "MOIL", "MOIN", "MOSC", "NAHO", "NAPR", "NARE", "NBCC", "NDRL", "NEDA", "NFCI", "NHPS", "NINH", "NMIN", "OCAP", "OCPH", "ODIN", "OLFI", "PHGC", "PHTV", "PMSC", "POCO", "PRMH", "QNBE", "RACC", "RAKT", "RKAZ", "ROTO", "RREI", "RTVC", "RUBX", "SAIB", "SAUD", "SCFM", "SCTS", "SEIG", "SEIGA", "SIEG", "SINA", "SMFR", "SNFC", "SPHT", "SPIN", "SPMD", "SUGR", "TALM", "TANM", "TOUR", "TRTO", "TWSA", "TYCN", "UBEE", "UEFM", "UNIT", "UPMS", "UTOP", "VERT", "WCDF", "WKOL", "YAYT"];
export const CARD_ON = new Set<string>([...TWO, ...B2, ...B3, ...B4, ...B5]);
export function DecisionCard({ code, close, date, prev }: { code: string; close?: number; date?: string; prev?: number }) {
  return TWO.includes(code) ? <TwoCard code={code} close={close} date={date} /> : <PBCard code={code} close={close} date={date} prev={prev} />;
}
