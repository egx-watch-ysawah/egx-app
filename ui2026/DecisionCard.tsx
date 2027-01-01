import { fixBookRatio } from '../cardtext';
import {guarded} from '../valuationGuard';
import {ClosedValuation} from './ClosedValuation';
import React, { useEffect, useState } from 'react';
import { applyTemplatePb } from '../multiples';
import { useStatus, useCur, useUnit } from './StockStatus';
import { useLiveQ, contOf, useCont, lastCloseDate } from './LivePrice';
import { loadSlim, slimOf } from '../rangesSlim';
import { provisionalView, DIRECTION_WITHHELD_LINE } from '../rangewords';
import { isLiveCode } from '../livepx';
import { inSessionNow } from '../feed';
import { loadPbCard, PB_FAILED } from '../pbcard';
import { CapitalReturns, useCapitalReturns } from './CapitalReturns';
import { CardFace } from './CardFace';
import { faceOf } from '../face/faces';
// A price dated today while the session is open can only be a live price (a stored close never carries today's date before the close), so it is not called a close.
const priceWord = (pdt: any): string => (inSessionNow() && String(pdt || '').slice(0, 10) === new Date().toLocaleDateString('en-CA', { timeZone: 'Africa/Cairo' }) ? 'آخر سعر ' : 'إقفال ');
// A price handed to the card can be a snapshot taken before the session close (a delayed feed's last trade, or a price-only
// stock built from the live file). The card can only say what it was handed, so what the price is gets carried with it:
// Snap.at is the price's own time and Snap.preClose says it predates the close. One function decides the sentence, and
// both card layouts read it, so a snapshot can never be printed as a close and a real close is never demoted to a snapshot.
export type Snap = { at?: string; preClose?: boolean };
const snapDmHm = (iso?: string): string => { const d = iso ? new Date(iso) : null; return d && !isNaN(+d) ? d.toLocaleDateString('en-GB', { timeZone: 'Africa/Cairo', day: '2-digit', month: '2-digit' }) + ' ' + d.toLocaleTimeString('en-GB', { timeZone: 'Africa/Cairo', hour: '2-digit', minute: '2-digit', hour12: false }) : ''; };
export function priceLine(pdt: string, snap?: Snap): { word: string; date: string } {
  if (snap && snap.preClose === true) return { word: 'لقطة ', date: snapDmHm(snap.at) }; // a price taken before the close, with its own time
  return { word: priceWord(pdt), date: dateAr(pdt) }; // a close, named by its date
}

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
// The 8 s abort covers the whole read, the body included: a response that sends its headers and then stalls mid-body used to leave the card on 'بيتحمّل النطاق...' with no error and no retry, so the timer is cleared only after r.json() has resolved.
const FAILED = PB_FAILED;
// The pb read itself lives in pbcard.ts so the fair blocks in idx.tsx and this card share one request for one file.
const ploadRaw = (c: string): Promise<any> => loadPbCard(c);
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
// A ROW THE CARD HOLDS AND CANNOT DRAW IS SAID OUT LOUD (main, 30 December 2026). Twelve cards carried peer rows with a
// number in a field the table does not read, so the table silently dropped them and the card looked like a card with no
// comparison. The count is printed under the list: how many rows the record holds, and how many of them the card can
// draw. A card with rows it cannot draw now says so instead of looking empty, and a card whose rows are all drawable
// says that too, which is the line that makes the other one mean something.
const peerCountAr = (n: number): string => (n === 0 ? 'ولا واحد' : n === 1 ? 'صف واحد' : n === 2 ? 'صفين' : n <= 10 ? n + ' صفوف' : n + ' صف');
function PeerList({ peers, metric }: { peers: any; metric: 'pb' | 'pe' }) {
  const map = useNameMap();
  if (!map) return null;
  const all = (Array.isArray(peers) ? peers : []).filter(function (p: any) { return p && typeof p === 'object'; });
  if (!all.length) return null;
  const held = all.filter(function (p: any) { return p.applied !== false; }).length;
  const rows = all.filter(function (p: any) { return p.applied !== false && peerVal(p, metric) != null && !!(map[peerCode(p)] || peerCode(p) || p.name_ar || p.name); });
  const nm = function (p: any) { return map[peerCode(p)] || p.name_ar || p.name || peerCode(p); };
  const anyTicker = rows.some(function (p: any) { return !map[peerCode(p)] && !p.name_ar && !p.name; });
  return <details className="dc-det" open><summary>الشركات المقارنة ({rows.length})</summary><ul>{rows.map(function (p: any, i: number) { return <li key={i}>{nm(p)}: {peerLabel(metric)} <N v={peerVal(p, metric) as number} /> مرة{(() => { const dd = p.date ? dateAr(String(p.date)).split(' ').slice(1).join(' ') : ''; return dd ? ' (' + dd + ')' : ''; })()}{p.used_in_range === false ? '، مستبعدة من النطاق' : ''}{p.weak_comparable === true ? '، مقارنة ضعيفة' : ''}</li>; })}</ul>{anyTicker ? <p className="pd" style={{ margin: '6px 0 0' }}>الشركات اللي ملهاش اسم عربي في الجدول بتظهر بكودها.</p> : null}<p className="pd" data-peer-count="1" style={{ margin: '6px 0 0' }}>الكارت شايل {peerCountAr(held)} مقارنة، وبيرسم {peerCountAr(rows.length)} منهم.</p></details>;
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
const U = (w: string) => (w ? ' ' + w : ''); // a currency word only when a data source states it, so no stray space when there is none
// the six individually studied stocks (file carries its own Arabic lines); the card only lays them out
function LegacyFinal6({ d, price, pdt, prev, style, head, foot, stl, stlTr, nt, src, snap, capRec }: { d: any; price: number | null; pdt: string; prev?: number; style: any; head: any; foot: any; stl?: string; stlTr?: boolean; nt?: boolean; src?: string; snap?: Snap }) {
  const pl = priceLine(pdt, snap);
  const cw = useUnit(String(d.code || '')).txt; // unit and its ISO code, from the one unit function // no currency word when the status file has none for this code; never a default of جنيه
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
  // This map is a hard-coded UI constant, not a condition on the data: a code listed here prints its sentence and no
  // range whatever ranges.json and the card record carry. Regenerating the data or the templates cannot lift it, since
  // nothing in the build reads this map. Removing the entry is the only thing that brings a range back, so read the
  // entry before regenerating anything for a listed code, otherwise the regeneration looks like it failed when the page
  // still shows no range.
  // ELEVEN CAME OFF ON 29 DECEMBER 2026, AND SEIG KEPT ITS REASON WITH A DATE ON IT.
  // The eleven all carried the same sentence - «بنعيد بناء صفوف القوائم على الصفحة دي، والنطاق هيرجع بعد ما تتحدث
  // المكررات والربعيات في نفس التحديث» - which is a claim that work is in progress. Nobody is rebuilding those
  // rows. Each of the eleven has a stored range in ranges_slim.json AND a card that is itself on range AND a live
  // close, so there was never a disagreement between their records to key on, and the sentence had no date and no
  // condition that could ever end it. A hidden block with a reason can stay hidden; a hidden block whose reason is
  // an apology is a page lying politely. They render from the card now.
  // SEIG stays, and it is the only entry here, because its reason is about the code and is still true in its own
  // record: own_bvps_source is 'market data price_book_fq (implied)' with own_bvps_date «آخر ربع في بيانات السوق،
  // تاريخه مش معروف», its open_caveats still say the market share count is 2.5m against 5m, and the peer set is
  // three. Checked against studies_rest/studies_rest/pb/SEIG.json on 29 December 2026, which is the date the
  // sentence now carries - so the reason can expire instead of becoming furniture.
  const HELD_RANGE_WHY: Record<string, string> = {
    SEIG: 'النطاق مش معروض للسهم ده: القيمة الدفترية اللي في بيانات السوق من غير تاريخ، وعدد الأسهم فيها 2.5 مليون بدل 5 ملايين، فالنطاق مش موثوق، ومفيش مقارنة بالشركات اللي زيه. السبب ده لسه قايم في سجل السهم، وآخر فحص ليه 29 ديسمبر 2026.',
  };
  const holdWhy = HELD_RANGE_WHY[String(d.code || '').toUpperCase()] || '';
  const holdNo = d.hold_no_headline === true || holdFl || !!holdWhy; // more than 100% over the range and no market-vs-peers headline possible: no range text, no bar
  // A CARD THAT IS FAR FROM ITS BAND KEEPS ITS EXPLANATION (main, 1 January 2027). holdNo used to empty the lines AND
  // remove the detail block, so the card furthest from its own band - the one a reader most needs explained - was the
  // only one that explained nothing. ADRI (10.15 against a band high of 3.89, 2.61x) and MOED (0.473 against 0.1684,
  // 2.81x) were the two cards in that state. The face has done it the other way since 31 December: CardFace prints the
  // reason in data-face-held and keeps its detail block, so the two surfaces disagreed on the same card. holdNo now
  // withholds the range and says why - the reason is already in the headline - and leaves the lines to be read.
  const hid = dropPct != null || exHide;
  // guard: a card whose range was withdrawn never prints a range sentence, whatever the record still carries
  // PILOT, one code only (14 Dec 2026, HDBK): a stored headline carries the price it was written at. HDBK's was
  // written at the 10 December close, so the card printed "السعر 99.24 فوق أعلى النطاق (62.8) بحوالي 58.0%" under a
  // price line reading 95.06 at 14/12. For this code the stored sentence is dropped and the distance is computed from
  // the price on screen, so the number and the price above it cannot disagree. Scoped to HDBK by name on purpose:
  // no other card changes until this one is reviewed on the live page.
  const pilotBandGap = String(d.code || '').toUpperCase() === 'HDBK';
  const dHlRaw = !pilotBandGap && d && typeof d.headline_ar === 'string' ? d.headline_ar.trim() : '';
  const dHlClaim = /(فوق|تحت|جوه|عند سقف|أعلى من|أقل من)\s*النطاق|النطاق التقريبي|نطاق عريض/.test(dHlRaw);
  // A COMPARISON NEEDS TWO LIVE INPUTS (main, 17 December): where the series behind the band has stopped, the card keeps
  // both figures visible and withholds the relationship between them. A percentage that compares a stale close to a
  // price nobody is trading is a conclusion about the market drawn from two dead numbers.
  // `code` WAS NEVER IN THIS COMPONENT'S SCOPE (1 January 2027, found by the first type check this repo has ever run).
  // LegacyFinal6 destructures d, price, pdt, prev, style, head, foot, stl, stlTr, nt, src, snap, capRec - not code. So
  // `String(d.code || code || '')` threw ReferenceError the moment this line ran, and the card would have gone blank
  // exactly the way every stock page did this morning. The record's own code is what was meant.
  const cs = useCont(String(d.code || '').toUpperCase()); const cont = cs.cont;
  const suspended = cs.suspended; const contUnknown = !cs.known; // unknown is not trading: it withholds too
  const withholdBand = suspended || contUnknown;
  const contDateAr = withholdBand ? (() => { const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(cs.as_of || '')); return m ? (+m[3]) + '/' + (+m[2]) : String(cs.as_of || ''); })() : '';
  const bandLine = suspended
    ? 'النطاق ده اتحسب على شموع واقفة عند ' + contDateAr + '، والسعر اللي بنقارن بيه مش سعر تداول، فمفيش مقارنة بينهم.'
    : 'مش متأكدين إن شموع السهم ده واصلة لآخر جلسة، فمفيش مقارنة بين النطاق والسعر دلوقتي.';
  const hlSafe = d && dHlClaim && (String((d as any).status || '') === 'no_range' || !rg) ? (rg ? '' : 'مفيش نطاق لسهم ' + String(d.code || '') + '.') : withholdBand ? '' : dHlRaw;
  // guard: a no_range card never prints a range-method line; only the plain no-method statements (مفيش / من غير نطاق) stay.
  // THE GATE IS THE BAND, NOT THE PRICE (24 December 2026). holdNo and farBelow used to suppress the method line as
  // well, so a card with a computed band printed a reason for hiding the band and no statement of how the band was
  // computed - AMII, UTOP, ZEOT over-range and SCFM far-below on the served page. A reader who is told why a band is
  // not shown is owed the method of the band that was computed; a price doing something strange is a fact about the
  // price, not about the method.
  // THE WITHDRAWAL TEST IS ABOUT THE METHOD, NOT ABOUT THE RANGE (main, 1 January 2027). This line hid the method sentence
  // whenever the card carried no range - (status === 'no_range' || !rg) - so a card whose template row has no range lost a
  // method it had written. FAIT was measured on the served page: its template row carries «الطريقة: نموذج العائد المطلوب
  // للبنوك...» and its pb card carries the same sentence, and the served card printed neither, because FAIT has no range.
  // 176 of the 228 template rows carry a written method and no range, so 176 cards were silent where they could explain
  // themselves. A card with no method still prints nothing, and a method that says there is none is still withheld.
  const methodText = String(d.method_ar || '').trim();
  const methodWithdrawn = !methodText || /^(الطريقة: )?(مفيش|من غير نطاق)/.test(methodText);
  // Two guards, two different measures, and they are not symmetric on purpose. A price ABOVE the range is
  // expensive, and the percentage guard below withholds it. A price BELOW the range is the whole reason a range
  // exists, so it is not withheld for being below; it is withheld only when the near bound sits so far above the
  // market price that the number cannot describe the stock. Nothing can be more than 100% below a bound, so the
  // below-side measure has to be a ratio, not a percentage: at 3x the low bound is three times the market price.
  // Do not "fix" the asymmetry by putting both sides on one measure; they answer different questions.
  // The chip and the method line follow the same rule. A card that says its range is not shown does not wear the
  // range chip over it, and does not print the method of a range it declines to show: BONY's withdrawn card is the
  // anatomy (chip "مفيش نطاق", no method line, the reason in words, the price), and a second vocabulary for the same
  // state is how the card came to announce a status its own body denies.
  const BELOW_RATIO_GUARD = 3;
  const farBelow = !!rg && !hid && price != null && price > 0 && rg.low > 0 && rg.low / price >= BELOW_RATIO_GUARD;
  const show = !!rg && !hid && !farBelow;
  const pos = show && price != null ? (price > rg.high ? 'فوق' : price < rg.low ? 'تحت' : 'جوه') : '';
  // band-edge / flat cards: the card's own headline and band_edge_ar speak; the page never computes its own above/below box for them
  const edgeTxt = !stl && typeof d.band_edge_ar === 'string' ? d.band_edge_ar.trim() : '';
  const gapOut = show && price != null ? (price > rg.high ? price - rg.high : price < rg.low ? rg.low - price : 0) : 0;
  const nearIn = show && gapOut > 0 && d.price_marker === 'inside' && gapOut < 0.2 * (rg.high - rg.low);
  const flatBand = !!rg && rg.low === rg.high;
  const cardSays = show && !!hlSafe && (!!edgeTxt || nearIn || flatBand);
  const pm = stl ? null : price != null && show ? (cardSays ? Math.min(rg.high, Math.max(rg.low, price)) : price) : price;
  const lo = show ? Math.min(rg.low, pm != null ? pm : rg.low) * 0.94 : 0, hi = show ? Math.max(rg.high, pm != null ? pm : rg.high) * 1.04 : 1;
  const X = (v: number) => (hi > lo ? ((v - lo) / (hi - lo)) * 100 : 50);
  const tag = String(d.confidence_ar || '').split(':')[0].trim(); // no chip when the card carries no confidence: 'ثقة منخفضة' would be a claim the data never made
  const elsewhere = !rg && typeof d.range_elsewhere_ar === 'string' ? d.range_elsewhere_ar.trim() : ''; // data flag: the range is on another tab (bank pages), so this card says where instead of 'no range'
  // Withheld is not absent, and it is the card's own field, not a phrase read back out of prose: the chip, the
  // confidence line and the date line all read it here so one fact cannot get two spellings (main, 17 December).
  // Two kinds exist in the data today - the calculation is unusable, or the comparison it rests on is - and the
  // reader is told which by the card's own reason sentence, not by the chip.
  const withheld = /^withheld_/.test(String((d as any).range_state || '').trim());
  // The reason is the guard's own trigger, the distance, and nothing else. "The multiple rests on unsettled inputs"
  // was a second reason in the same box and it is not true for all of them: GDWA's books are clean and its peer set
  // is the problem, ELKA's book value is a stated valuation method. Each stock's own reason is already on the card as
  // its confidence line, so the shared sentence does not borrow it.
  const head1 = farBelow ? 'النطاق المحسوب مش معروض: الحد الأدنى بتاعه كان حوالي ' + f2(rg.low / price) + ' مرة سعر السوق (' + f2(rg.low) + ' جنيه مقابل ' + f2(price) + ')، ومقارنة بعيدة كده مش بتوصف السهم.' : holdWhy ? holdWhy : holdFl ? 'إقفال سهم ' + String(d.name_ar || d.code || '') + ' محتاج تأكيد قبل ما نعرض نطاقه، فالنطاق مش معروض دلوقتي.' : holdNo ? 'السعر بعيد عن النطاق المحسوب بأكتر من 100%، فالنطاق مش بنعرضه لسهم ' + String(d.name_ar || d.code || '') + '، ومفيش مقارنة بالشركات المشابهة نقدر نعرضها.' : exHide ? 'النطاق القديم اتشال من تاريخ استحقاق ' + (rights && pb === rights ? 'زيادة رأس المال' : corp && pb === corp ? 'تغيير عدد الأسهم' : 'الأسهم المجانية') + '، بنحدّث الأرقام.' : dropPct != null ? 'السعر نزل حوالي ' + dropPct + '% في جلسة واحدة، فبنخفي النطاق القديم لحد ما نحدّث الأرقام.'
    : stl ? (stlTr ? 'آخر تداول كان يوم ' + dateAr(stl) : 'آخر إقفال عندنا كان ' + dateAr(stl).split(' ').slice(1).join(' ')) + ' فمش بنقارن.'
    : elsewhere ? elsewhere
    : hlSafe || price == null || cardSays ? hlSafe
    : !rg ? 'مفيش نطاق لسهم ' + String(d.name_ar || '') + '.'
    : null;
  // SEVENTH PATH, AND THE ONE MOST CARDS TAKE (main, 28 December 2026, from EALR and BONY pixels). On a no_range card the
  // record's own account is often its headline as well as its no_range_reason_ar, and the headline is what head1 becomes
  // and what the card prints in a dc-v. BONY's headline_ar is byte-identical to its reason, so every fix aimed at the
  // reason left this line untouched. When head1 is that account it is a chip with its reason behind the chip's arrow,
  // like every other path; when it is a real headline it stays a headline.
  const head1Withheld = !!head1 && (/^فيه نطاق محسوب/.test(String(head1)) || String(head1) === String((d as any).no_range_reason_ar || '').trim());
  const pd = d.pending_dividend && d.pending_dividend.tag === 'cash_dividend_in_price' ? d.pending_dividend : null;
  const pdAlive = !!pd && (!pd.last_day_with_right || String(pd.last_day_with_right) >= today);
  const pdIdx = pd && Number.isInteger(pd.line_index_in_lines_ar) ? pd.line_index_in_lines_ar : -1;
  const pdLine = pdAlive && pdIdx >= 0 && Array.isArray(d.lines_ar) ? String(d.lines_ar[pdIdx] || '') || null : null;
  const mlab = d.multiples && typeof d.multiples === 'object' ? d.multiples : null;
  const ofr0 = d.reference_only && d.reference_only.offer && d.reference_only.offer.line_ar ? d.reference_only.offer : null;
  const ofr = ofr0 && String(ofr0.show_until || ofr0.fra_deadline || '9999') >= today ? ofr0 : null;
  const isOfrLine = (t: string) => !!ofr0 && typeof ofr0.low === 'number' && typeof ofr0.high === 'number' && t.indexOf(String(ofr0.low)) >= 0 && t.indexOf(String(ofr0.high)) >= 0;
  // suspended: the line that says the price is above/below the band is the relationship between the two figures, and
  // with a series that has stopped there is no relationship to state. The figures stay; the verdict goes.
  // A WITHDRAWN RANGE IS NOT A REASON TO WITHDRAW THE EXPLANATION (main, 1 January 2027, from ADRI). hid emptied the lines for a
  // corporate action whose ex-date has passed, and 0039 then made the detail block draw on lines.length - so the block stopped
  // drawing at all and the card lost its explanation rather than showing an empty one. The band sentences are already filtered by
  // withholdBand below, so a card whose range moved keeps the lines that are about the company and loses only the ones about the
  // band it no longer shows.
  const lines: string[] = (Array.isArray(d.lines_ar) ? d.lines_ar : []).filter((t: any) => !(withholdBand || hid) || !/النطاق التقريبي|فوق النطاق|تحت النطاق|جوه النطاق/.test(String(t))).map(String).map(fixBookRatio).filter((t: string, i: number) => !(pb && t === pb.pre_bonus_line_ar) && !(rights && pb === rights && (t.indexOf('النطاق قبل زيادة رأس المال') === 0 || t.indexOf('زيادة رأس مال مؤكدة المواعيد') === 0)) && !(pd && i === pdIdx) && !isOfrLine(t));
  const nrTxt = typeof d.no_range_reason_ar === 'string' ? String(d.no_range_reason_ar).trim() : '';
  // the reason is printed once: when the headline already carries it (a card withheld for sitting three times away
  // from its own low bound says so at the top), the list does not say it again under the caveats
  const nrShown = nrTxt && nrTxt !== String((d as any).headline_ar || '').trim() && !lines.some((l: string) => l.trim() === nrTxt || l.indexOf(nrTxt) >= 0) ? nrTxt : '';
  const rs = d.second_line && d.second_line.range ? d.second_line : null;
  const pending = pb ? <div className="dc-v" data-tag={rights && pb === rights ? 'pending_rights_issue' : corp && pb === corp ? 'pending_corporate_action' : 'pending_bonus_shares'}>{T(pb.pre_bonus_line_ar)}{rights && pb === rights || corp && pb === corp ? null : <span>أسهم مجانية معلنة وتاريخها لسه ماتأكدش.</span>}</div> : null;
  return <section className="dc" aria-label="ملخص القرار">{style}{head}
    <div className="dc-top" style={{ marginTop: 8 }}><span className="dc-pbt">{rg && !holdNo && !farBelow ? 'نطاق تقريبي' : elsewhere ? 'النطاق في الخلاصة' : withheld ? 'نطاق محتجز' : 'مفيش نطاق'}</span>{elsewhere || !tag ? null : <span className="dc-pbt w">{tag}</span>}</div>
    {methodWithdrawn ? null : <p className="dc-ft" style={{ marginTop: 8 }}>{T(d.method_ar)}</p>}{!holdNo && show && mlab && mlab.show_high_label === true && mlab.low_label ? <p className="dc-ft">الحد الأدنى: {T(mlab.low_label)}</p> : null}{!holdNo && show && mlab && mlab.show_high_label === true && mlab.high_label ? <p className="dc-ft">الحد الأعلى: {T(mlab.high_label)}</p> : null}
    {price != null && pdt ? <div className="dc-px"><N v={price} /><small>{cw}{nt ? '، آخر إقفال عندنا ' + dateAr(pdt).split(' ').slice(1).join(' ') + (src ? ' حسب ' + src : '') + '، وتاريخ آخر تداول مش معروف' : '، ' + (prov && !holdFl ? prov.label : pl.word + pl.date)}{holdFl ? ' (قيد التأكيد)' : ''}</small>{d && typeof (d as any).feed_status_ar === 'string' && String((d as any).feed_status_ar).trim() ? <p className="dc-ft" style={{ color: '#f0b429' }}>{String((d as any).feed_status_ar)}</p> : null}</div> : null}
    <CapitalReturns code={String(d && d.code || '')} rec={capRec} />
    {show ? <div className="dc-rg">نطاق تقريبي: من <b><N v={rg.low} /></b> لـ <b><N v={rg.high} /></b>{U(cw)}.</div> : null}
    {pilotBandGap && show && price != null && pos ? <div className="dc-v" data-tag="band_gap" style={{ fontWeight: 600 }}>{pos === 'فوق' ? 'السعر أعلى من أعلى النطاق بحوالي ' + Math.round((price / rg.high - 1) * 100) + '%.' : pos === 'تحت' ? 'السعر أقل من أدنى النطاق بحوالي ' + Math.round((1 - price / rg.low) * 100) + '%.' : 'السعر جوه النطاق.'}</div> : null}
    {show ? <div className="dc-ft">مقارنة بأقران، مش قيمة عادلة للسهم.</div> : null}
    {show && rg.low !== rg.high ? <><div className="dc-bar" role="img" aria-label="السعر مقابل النطاق">
      <div className="dc-ov" style={{ left: X(rg.low) + '%', width: Math.max(1, X(rg.high) - X(rg.low)) + '%' }} />
      {pm != null && price != null && <><div className="dc-pt" style={{ left: X(pm) + '%' }} /><div className="dc-pl" style={{ left: Math.min(88, Math.max(12, X(pm))) + '%' }}><bdi dir="ltr">{f2(price)}</bdi></div></>}
    </div>
    <div className="dc-ax" style={{ position: 'relative', height: 20, display: 'block' }}>{X(rg.high) - X(rg.low) < 24 ? <span style={{ position: 'absolute', left: Math.min(90, Math.max(10, (X(rg.low) + X(rg.high)) / 2)) + '%', transform: 'translateX(-50%)' }}>{f2(rg.low)} إلى {f2(rg.high)}</span> : <><span style={{ position: 'absolute', left: Math.min(94, Math.max(6, X(rg.low))) + '%', transform: 'translateX(-50%)' }}>{f2(rg.low)}</span><span style={{ position: 'absolute', left: Math.min(94, Math.max(6, X(rg.high))) + '%', transform: 'translateX(-50%)' }}>{f2(rg.high)}</span></>}</div></> : null}
    {withholdBand ? <div className="dc-v" data-continuity-band="1" style={{ color: '#f0c46b' }}>{bandLine}</div> : null}
    {prov && prov.withheld && show && !stl ? <div className="dc-wd" data-withheld-reason="1"><span className="dc-pbt w">النطاق مسحوب</span><details className="cr-arrow" data-arrow="withheld"><summary aria-label="اشرحلي"><i className="cr-chev" aria-hidden="true"/></summary><div className="cr-arrow-b"><p className="cr-arrow-l">{prov.line}</p></div></details></div> : head1 != null ? (head1Withheld ? <div className="dc-wd" data-withheld-reason="1"><span className="dc-pbt w">النطاق مسحوب</span><details className="cr-arrow" data-arrow="withheld"><summary aria-label="اشرحلي"><i className="cr-chev" aria-hidden="true"/></summary><div className="cr-arrow-b"><p className="cr-arrow-l">{T(String(head1))}</p></div></details></div> : <div className="dc-v">{T(liveOn ? String(head1).replace(/^السعر /, 'الإقفال ') : head1)}</div>) : (pilotBandGap || withholdBand) ? null : <div className="dc-v">{liveOn ? 'الإقفال' : 'السعر'} {pos} النطاق التقريبي ({f2(rg.low)} إلى {f2(rg.high)}).<span>ده وصف للأرقام الحالية، مش حكم.</span></div>}
    {cardSays && edgeTxt ? <div className="dc-v" data-tag="band_edge">{T(edgeTxt)}</div> : null}
    {!holdNo && !same && price != null && typeof d.price === 'number' ? <p className="dc-ft">الأرقام والسطور تحت محسوبة على سعر {f2(d.price)} يوم {dateAr(String(d.price_date || d.as_of || '')).split(' ').slice(1).join(' ')}{pdt ? <>، والسعر المعروض فوق <bdi dir="ltr">{f2(price)}</bdi> بتاريخ {dateAr(pdt).split(' ').slice(1).join(' ')}</> : null}.</p> : null}
    {show ? pending : null}
    {pdLine ? <div className="dc-v" data-tag="cash_dividend_in_price">{T(pdLine)}<span>{liveOn ? 'الإقفال' : 'السعر'} ده قبل التوزيع.</span></div> : null}
    {ofr ? <div className="dc-v" data-tag="offer_band_reference">{T(ofr.line_ar)}</div> : null}
    {!hid && rs ? <div className="dc-v">{T(rs.label_ar)}: من <N v={rs.range.low} /> لـ <N v={rs.range.high} />{U(cw)}.</div> : null}
    {/* THE NUMBERED BLOCK IS NOT THE FACE (main, 28 December 2026, from the closed BONY card). The book-value
        line, the developer peer list and the caveat were an <ol> printed under the price: prose in list clothing,
        and a reader scrolling BONY met a paragraph, a footnote and eleven codes before anything he could act on. The
        list is a second level now, one tap, labelled التفصيل like the other second level on this card. The withheld
        chip stays on the face, because a chip is a chip and it is the one thing in that block that is a state. */}
{nrShown && <li className="dc-wd" data-withheld-reason="1"><span className="dc-pbt w">النطاق مسحوب</span><details className="cr-arrow" data-arrow="withheld"><summary aria-label="اشرحلي"><i className="cr-chev" aria-hidden="true"/></summary><div className="cr-arrow-b"><p className="cr-arrow-l">{nrShown}</p></div></details></li>}
    {lines.length ? <details className="cr-arrow cr-arrow2" data-arrow="lines"><summary aria-label="التفصيل"><span className="cr-arrow2-l">التفصيل</span><i className="cr-chev" aria-hidden="true"/></summary><div className="cr-arrow-b"><ol>
      {/* A LINE THAT RENDERED TO NOTHING IS NOT A LINE (main, 1 January 2027). A template line wrapped in {{if:...}} renders to
          an empty string when its condition does not hold, and the <li> stayed: QA measured fourteen blank lines across
          thirteen cards - EALR[5], EDFM[2], ICID[4] and the rest - every one a sentence that was emptied rather than
          dropped. The fix is here and not in the templates: the conditional is doing its job, and what was missing is that
          an empty result should not take up a row. */}
      {lines.filter((t: string) => !(rs && t === rs.line_ar) && String(t || '').trim().length > 0).map((t: string, i: number) => <li key={'l' + i}>{T((liveOn ? t.replace(/^السعر /, 'الإقفال ') : t) + (stl && t.indexOf('مرة') >= 0 && d.price != null && new RegExp('(^|[^0-9.])' + String(d.price).replace(/\./g, '\\.') + '(?![0-9])').test(t) ? ' (سعر ' + dateAr(price != null && Math.abs(price - d.price) < 0.005 ? stl : String(d.price_date || d.as_of || '')).split(' ').slice(1).join(' ') + ')' : ''))}</li>)}
      <li>{T(d.confidence_ar)}</li>
      {/* A WITHHELD RANGE IS A CHIP, NOT A PARAGRAPH (main, 28 December 2026, after Youssef read the card). This <li>
          was where BONY's four-line «فيه نطاق محسوب للسهم ده ... بس مش بنعرضه» actually rendered - not the two elements
          in ClosedValuation that carry the same field name. The chip is the face; the reason the record already
          carried sits behind the chip's own arrow, one tap, because it is longer than a line. */}
      
    </ol></div></details> : null}
    {!holdNo && <PeerList peers={d.peers} metric={peerMetricOf(d.peers)} />}
    {holdNo || (price != null && stl && !show) ? null : price != null && stl ? <p className="dc-ft">النطاق محسوب على أرقام {dateAr(String(d.as_of || d.price_date || '')).split(' ').slice(1).join(' ')}، والسعر اللي فوق من {dateAr(stl).split(' ').slice(1).join(' ')}.</p> : price != null ? (function () { const cut = (x: any) => dateAr(String(x || '')).split(' ').slice(1).join(' '); const pick = (...xs: any[]) => { for (const x of xs) { const v = cut(x); if (v) return v; } return ''; }; const pD = pick(d.price_date, d.as_of); const mD = pick(d.mult_date, d.as_of, d.price_date); const bD = pick(d.base_date, d.mult_date, d.as_of, d.price_date); // Comparison-only multiples (the yield-model bank cards): the peer table is not an input to the range, so the range's date is the model's own base date and the peer table's date is named as the comparison it is. Never print 'النطاق على مضاعفات' on these cards.
     const cmpOnly = !!(mlab && /مش داخلة في النطاق/.test(String((mlab as any).labels || ''))); const pds = Array.from(new Set((Array.isArray(d.peers) ? d.peers : []).map((p: any) => cut(p && p.date)).filter(Boolean))); const peerD = pds.length === 1 ? String(pds[0]) : ''; const cD = pick(d.curve_date); if (cmpOnly) return <p className="dc-ft">السعر على إقفال {pD}، والنطاق على أساس {bD}{cD && cD !== bD ? '، ومنحنى الأذون على أرقام ' + cD : ''}{peerD && peerD !== bD ? '، وجدول الأقران للمقارنة على أرقام ' + peerD : ''}.</p>; if (!mD || mD === pD) return bD && bD !== pD ? <p className="dc-ft">الأرقام على إقفال {pD}، والحساب (الأرباح والقيمة الدفترية) بتاريخ {bD}.</p> : <p className="dc-ft">الأرقام محسوبة على إقفال {pD || mD}.</p>; if (!rg) return <p className="dc-ft">السعر على إقفال {pD}، {withheld ? 'والنطاق محتجز' : 'ومفيش نطاق'}.</p>; if (bD && bD !== mD) return <p className="dc-ft">السعر على إقفال {pD}، والنطاق على مضاعفات {mD}، والحساب (الأرباح والقيمة الدفترية) بتاريخ {bD}.</p>; return <p className="dc-ft">السعر على إقفال {pD}، والنطاق على أرقام {mD}.</p>; })() : <p className="dc-ft">لسه مفيش سعر تداول للسهم ده، فمفيش علامة سعر على النطاق ولا نسبة.</p>}
    {foot}
  </section>;
}

function PBCard({ code, close, date: dt, prev, snap }: { code: string; close?: number; date?: string; prev?: number; snap?: Snap }) {
  const [d0, setD] = useState<any>(undefined); const [rt, setRt] = useState(0);
  const d = d0 && typeof d0.price === 'string' && d0.price.trim() !== '' && isFinite(Number(d0.price)) ? { ...d0, price: Number(d0.price) } : d0;
  const stx = useStatus(code); const uu = useUnit(code);
  // `withholdBand` WAS NOT IN THIS COMPONENT'S SCOPE EITHER (1 January 2027, same first type check). It is computed in
  // LegacyFinal6 at line 181 from the continuity hook, and PBCard's range branch at line 436 read it as though it were
  // local - which would have thrown ReferenceError the moment a P/B card reached that branch. The rule is the same one,
  // so the value is computed the same way here rather than shared through a prop: a comparison needs two live inputs,
  // and a card whose series has stopped withholds the relationship between the two figures, not the figures.
  const csPB = useCont(String(code || '').toUpperCase()); const withholdBand = csPB.suspended || !csPB.known;
  // status stocks: price is the last real close with its own date (none for stocks that never traded)
  const sp = stx && stx.status !== 'not_trading_yet' && typeof stx.last_close === 'number' && stx.last_close > 0 && (stx.last_close_as_of || stx.last_traded) ? stx : null;
  const spd = sp ? String(sp.last_close_as_of || sp.last_traded) : '';
  useEffect(() => { let on = true; setD(undefined); pload(code).then(j => on && setD(j)); return () => { on = false; }; }, [code, rt]);
  // A wait the reader cannot act on is not a state: after 12 s with no data the card says so in words and offers the retry, and the load keeps running underneath. 12 s sits past the first 8 s abort (so one slow attempt has already failed and a retry is in flight) and well inside the ~25 s worst case of the three tries.
  const [slow, setSlow] = useState(false);
  useEffect(() => { setSlow(false); if (d !== undefined) return; const t = setTimeout(() => setSlow(true), 12000); return () => clearTimeout(t); }, [d, code, rt]);
  const style = <style>{CSS + PBCSS}</style>; const foot0 = <p className="dc-ft">دي قراءة تحليلية مش توصية بشراء أو بيع، والقرار النهائي قرارك ومسؤوليتك.</p>;
  // THE ANCHOR IS THE APP'S LAST CONFIRMED CLOSE, NOT A TYPED DATE (main, 30 December 2026). This was '2026-11-26',
  // so after 10 December every halted, dormant or thin name failed the 14-day test for ever whatever its own last close
  // said - a card that could not stop calling a suspended stock stale. lastCloseDate is the newest shipped bar date.
  const sess = lastCloseDate || '';
  const ddiff = (a: string, b: string) => Math.round((Date.parse(b + 'T00:00:00Z') - Date.parse(a + 'T00:00:00Z')) / 864e5);
  const stale = !!sp && ['halted', 'dormant', 'thin'].includes(stx.status) && ddiff(spd, sess) > 14;
  // THE YEAR IN THE STALE SENTENCE IS THE RANGE'S OWN, NOT A TYPED ONE (main, 1 January 2027). That sentence ended
  // «النطاق ده من أرقام 2026» - a year someone typed - so the first card carrying a 2027 period would have named the
  // wrong year on the one line whose job is to say the price and the range are not from the same period. The year is
  // now taken from the date the range is computed on, the same basis date the footer below names, and when the record
  // carries none the sentence says «قديمة» rather than inventing a year.
  const rgYear = String(String((d && ((d as any).base_date || (d as any).mult_date || (d as any).as_of || (d as any).price_date)) || '').slice(0, 4)).replace(/[^0-9]/g, '');
  const date = dt ? String(dt).slice(0, 10) : '';
  // THE HOOK IS CALLED HERE, ABOVE THE EARLY RETURN, BECAUSE HOOKS CANNOT BE CONDITIONAL AND EVERY CARD WITH A
  // HEADLINE LEAVES THIS FUNCTION AT THE FINAL6 RETURN BELOW (main, 28 December 2026). It sat after that return, so it
  // never ran on any card that has a record: all 60 codes with a capital-returns record rendered nothing.
  const capRec = useCapitalReturns(String((d && (d as any).code) || ''));
  if (d === undefined) return <section className="dc" aria-label="ملخص القرار">{style}{<div className="dc-top"><span className="dc-t">ملخص القرار</span><span className="dc-tag">تجريبي</span></div>}{slow ? <div className="dc-v">مقدرتش أحمّل النطاق في الوقت المتوقع. ده مش معناه إن مفيش نطاق للسهم.<button type="button" className="eg-chip" style={{ minHeight: 44, marginTop: 8 }} onClick={() => setRt(x => x + 1)}>جرب تاني</button></div> : <p className="dc-ft">بيتحمّل النطاق...</p>}</section>;
  if (d === FAILED) return <section className="dc" aria-label="ملخص القرار">{style}{<div className="dc-top"><span className="dc-t">ملخص القرار</span><span className="dc-tag">تجريبي</span></div>}<div className="dc-v">مقدرتش أحمّل النطاق دلوقتي. ده مش معناه إن مفيش نطاق للسهم.</div><button type="button" className="eg-chip" style={{ minHeight: 44, marginTop: 8 }} onClick={() => setRt(x => x + 1)}>جرب تاني</button>{foot0}</section>;
  if (d && d.headline_ar && Array.isArray(d.lines_ar) && (typeof d.price === 'number' || d.price === null)) {
    const live = typeof close === 'number' && close > 0 && date;
    // no confirmed trading (status file): never the par or feed price; only the dated last confirmed close when the status file has one
    const blk0 = !!stx && ['not_trading_yet', 'no_trades_in_data', 'temporary_listing_sme', 'halted'].includes(stx.status);
    const fst = sp && (blk0 || ['dormant', 'thin'].includes(stx.status)) && ddiff(spd, sess) > 14 ? spd : '';
    const blk = blk0 || !!fst;
    const bpx = blk ? (sp ? sp.last_close : null) : live ? close! : d.price;
    // THE PRICE LINE NAMES THE DATE OF THE NUMBER IT PRINTS, AND TWO EQUAL NUMBERS ARE ONE NUMBER. Nine cards on
    // 22 December printed the live session on the price line and the card's own session in the footer directly
    // beneath it - «إقفال 21 ديسمبر 2026» above «السعر على إقفال 20 ديسمبر 2026، ومفيش نطاق» - because the price line
    // took the live date whenever a live close existed, and the price happened to be unchanged so the two numbers
    // were the same number with two dates. An unchanged price is not evidence that a card is current. Cards that
    // carry a range are left alone: their footer names the price date and the range date separately and reads
    // consistently. A card whose price moved is left alone too: there the two lines name two different numbers.
    const _ownD = String(d.price_date || d.as_of || '').slice(0, 10), _sessD = String(date || '').slice(0, 10);
    const _cardRange = !!(d.range && typeof d.range.low === 'number' && typeof d.range.high === 'number');
    const _flatLag = !!_ownD && !!_sessD && _ownD !== _sessD && !_cardRange && typeof close === 'number' && typeof d.price === 'number' && Math.abs(close - d.price) < 0.005;
    const bdt = blk ? (sp ? spd : '') : _flatLag ? _ownD : live ? date : String(d.price_date || d.as_of || '');
    return <Final6 d={d} price={bpx} pdt={bdt} snap={snap} prev={blk ? undefined : prev} stl={fst} stlTr={!!(sp && sp.last_traded)} nt={!!(blk && sp && !sp.last_traded)} src={stx && typeof stx.status_ar === 'string' && stx.status_ar.indexOf('African Markets') >= 0 && sp && !sp.last_traded ? 'African Markets' : ''} capRec={capRec} style={style} head={<div className="dc-top"><span className="dc-t">ملخص القرار</span><span className="dc-tag">تجريبي</span></div>} foot={<p className="dc-ft">دي قراءة تحليلية مش توصية بشراء أو بيع، والقرار النهائي قرارك ومسؤوليتك.</p>} />;
  }
  const method = d && d.method ? String(d.method) : 'pb_peers';
  const hist = method === 'price_history_52w';
  // The unit and its code come from the currency map, never from the card's own data: ranges_slim carries no currency
  // field at all, so the old line returned '' on most cards and the price printed bare (main, 19 Dec 2026).
  const unit = uu.ready ? uu.txt : '';
  const usd = uu.ready ? (uu.verified && uu.usd) : !!d && (d.currency === 'USD' || method === 'usd_pb_peers');
  // USD stocks: no currency conversion, compare in USD only, with the file's own price
  // pages that pass no live close (status pages): use the file price with the file's own date
  const fpx = !stx && !usd && !(typeof close === 'number' && close > 0) && d && typeof d.price === 'number' && d.price > 0 ? d.price : null;
  const eff = date || (fpx != null ? String(d.price_date || d.as_of || '') : '');
  const price = sp ? sp.last_close : stx ? null : fpx != null ? fpx : usd ? (d && typeof d.price === 'number' ? d.price : null) : (typeof close === 'number' && close > 0 ? close : null);
  const pdt = sp ? spd : usd ? String(d && d.as_of || '') : eff;
  const pl = priceLine(pdt, snap); // what the price on this card is: a close, or a snapshot with its own time
  const head = <div className="dc-top"><span className="dc-t">ملخص القرار</span><span className="dc-tag">تجريبي</span></div>;
  const foot = <p className="dc-ft">دي قراءة تحليلية مش توصية بشراء أو بيع، والقرار النهائي قرارك ومسؤوليتك.</p>;
  const placeholder = (!stx || stx.status === 'no_trades_in_data') && !!d && d.method === 'none' && (Array.isArray(d.review_flags) ? d.review_flags : []).some((f: any) => /52-week low = high = last price/.test(String(f)));
  const newl = !!d && !!d.single_source && d.single_source.is_single_source === true;
  const sinceFirst = !!d && d.range_label === 'since_first_trade';
  const px = !placeholder && price != null && pdt ? <div className="dc-px"><N v={price} /><small>{U(unit)}، {usd ? 'سعر ' : pl.word}{pl.date}</small>{newl || (sp && stx && stx.status === 'new_listing') ? <p className="dc-ft">السعر من مصدر واحد.</p> : null}{d && typeof (d as any).feed_status_ar === 'string' && String((d as any).feed_status_ar).trim() ? <p className="dc-ft" style={{ color: '#f0b429' }}>{String((d as any).feed_status_ar)}</p> : null}</div> : null;
  const rg = d && d.range && typeof d.range.low === 'number' && typeof d.range.high === 'number' ? d.range : null;
  const neg = !!d && !!rg && !hist && (rg.low <= 0 || (typeof d.own_bvps === 'number' && d.own_bvps <= 0));
  if (!d || !rg || neg) {
    const own = d && typeof d.no_range_reason_ar === 'string' && d.no_range_reason_ar.trim() ? String(d.no_range_reason_ar).trim() : '';
    // A recorded_point card has no band either: its range carries three nulls, so it lands here with no reason field.
    // Its own headline is the account of why there is no band (FIRE restating its accounts, PRCL negative equity,
    // RAKT in liquidation), and it is what the reader should get rather than a generic line or nothing at all.
    const ownHead = d && typeof (d as any).headline_ar === 'string' ? String((d as any).headline_ar).trim() : '';
    const line = neg ? 'القيمة الدفترية للسهم تحت الصفر، فمفيش نطاق P/B ليه معنى.' : !d ? 'مفيش نطاق سعر تقديري للسهم ده.' : d.method === 'none' && d.confidence_ar ? String(d.confidence_ar) : own ? own : ownHead ? ownHead : 'مفيش نطاق: ' + (d.missing_ar ? String(d.missing_ar).replace(/[.،]$/, '') : NOR(String(d.status || ''), String(d.missing || ''))) + '.';
    // A WITHHELD RANGE IS A CHIP, NOT A PARAGRAPH (main, 28 December 2026, twice). This branch is the second render path
    // for no_range_reason_ar and the one most cards take: 63 of the 65 no_range records carry a reason longer than 90
    // characters, and each of those was printing the record's own four-line account on the face. BONY and EALR are the
    // same fault on the same line of this file, which is why the first fix looked like it worked and did not. The chip
    // is the face and the reason goes behind the chip's own arrow; a short line stays a line.
    const lineLong = line.length > 90;
    return <section className="dc" aria-label="ملخص القرار">{style}{head}{(d && ['no_range', 'recorded_point'].indexOf(String((d as any).status || '')) >= 0) || lineLong ? <div className="dc-top" style={{ marginTop: 8 }}><span className="dc-pbt">{lineLong ? 'النطاق مسحوب' : 'مفيش نطاق'}</span>{lineLong ? <details className="cr-arrow" data-arrow="withheld"><summary aria-label="اشرحلي"><i className="cr-chev" aria-hidden="true"/></summary><div className="cr-arrow-b"><p className="cr-arrow-l">{line}</p></div></details> : null}</div> : null}{px}{placeholder ? <div className="dc-ft">مفيش تداول في بياناتنا.</div> : null}{lineLong ? null : <div className="dc-v">{line}</div>}{d && d.profile && d.profile.last_updated ? <p className="dc-ft">ملف الشركة على موقع arabfinance.com آخر تحديث له: <bdi dir="ltr">{String(d.profile.last_updated)}</bdi>.</p> : null}{foot}</section>;
  }
  const mm = d.multiples || {};
  const tag = String(d.confidence_ar || '').split(':')[0].trim(); // no chip when the card carries no confidence: 'ثقة منخفضة' would be a claim the data never made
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
  const mline = d.method_ar ? String(d.method_ar).trim() : ''; // no method line when the card does not carry one: the P/B sentence is not this card's method
  return <section className="dc" aria-label="ملخص القرار">{style}
    {head}
    <div className="dc-top" style={{ marginTop: 8 }}><span className="dc-pbt">{hist ? 'مدى سعر تاريخي' : usd ? 'P/B بالدولار' : 'مقارنة P/B بس، مش زي بطاقة الطريقتين'}</span>{tag ? <span className={'dc-pbt' + (weak ? ' w' : '')}>{tag}</span> : null}</div>
    {mline ? <p className="dc-ft" style={{ marginTop: 8 }}>الطريقة: {mline}</p> : null}
    {px}
    {/* العائد على رأس المال المستخدم والتدفق النقدي الحر: drawn only when the reader's file carries a record for this
        code, and the component draws nothing when it does not (main, 28 December 2026). */}
    <CapitalReturns code={String(d && (d as any).code || '')} rec={capRec} />
    {hist ? (flat ? <div className="dc-rg">أدنى وأعلى سعر {W52} متساويين: <b><N v={rg.low} /></b>{U(unit)}، يعني مفيش مدى.</div> : <div className="dc-rg">أدنى وأعلى سعر {W52}: من <b><N v={rg.low} /></b> لـ <b><N v={rg.high} /></b>{U(unit)}.</div>)
      : noRg ? null : <div className="dc-rg">نطاق تقديري {usd ? 'بالدولار ' : ''}من مقارنة السعر بالقيمة الدفترية (P/B) بس: من <b><N v={rg.low} /></b> لـ <b><N v={rg.high} /></b>{U(unit)}.</div>}
    {!hist && !flat && !noRg ? <div className="dc-ft">مقارنة بأقران، مش قيمة عادلة للسهم.</div> : null}
    {!flat && !noRg && <><div className="dc-bar" role="img" aria-label="السعر مقابل النطاق">
      <div className="dc-ov" style={{ left: X(rg.low) + '%', width: Math.max(1, X(rg.high) - X(rg.low)) + '%' }} />
      {price != null && same && !stale && <><div className="dc-pt" style={{ left: X(price) + '%' }} /><div className="dc-pl" style={{ left: Math.min(88, Math.max(12, X(price))) + '%' }}><bdi dir="ltr">{f2(price)}</bdi></div></>}
    </div>
    <div className="dc-ax"><span>{f2(lo)}</span><span>{f2(hi)}</span></div></>}
    {withholdBand ? null : hist ? <div className="dc-v">{same && !flat ? 'السعر ' + pos + (W52 === 'من أول تداول' ? ' مدى سعر من أول تداول.' : ' مدى آخر 52 أسبوع.') : (W52 === 'من أول تداول' ? 'ده مدى سعر من أول تداول.' : 'ده مدى سعر آخر 52 أسبوع.')}<span>ده مدى سعر حصل فعلا، مش تقدير للسعر العادل ولا حكم.</span></div>
      : stale ? <div className="dc-v">آخر تداول كان يوم {dateAr(spd)}، فمش بنقارن السعر القديم بالنطاق.<span>النطاق ده من أرقام {rgYear || 'قديمة'}، والسعر مش من نفس الفترة.</span></div>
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
const B5 = ["BONY", "COMI", "HALN", "HBCO", "HRHO", "IBCT", "ICID", "ICLE", "IFAP", "INEG", "INFI", "IRON", "KORA", "KRDI", "KWIN", "KZPC", "LUTS", "MAAL", "MASR", "MBEG", "MEGM", "MENA", "MFSC", "MHOT", "MICH", "MILS", "MIPH", "MISR", "MITR", "MLIC", "MMAT", "MMHC", "MOIL", "MOIN", "MOSC", "NAHO", "NAPR", "NARE", "NBCC", "NEDA", "NFCI", "NHPS", "NINH", "NMIN", "OCPH", "ODIN", "OLFI", "ORHD", "PHAR", "PHGC", "PHTV", "POCO", "PRMH", "QNBE", "RACC", "RAKT", "RKAZ", "ROTO", "RREI", "RTVC", "RUBX", "SAUD", "SCFM", "SCTS", "SEIG", "SIEG", "SMFR", "SNFC", "SPIN", "SPMD", "SUGR", "TALM", "TANM", "TRTO", "TWSA", "TYCN", "UBEE", "UEFM", "UNIP", "UNIT", "UPMS", "UTOP", "VERT", "WCDF", "WKOL"];
export const CARD_ON = new Set<string>([...B2, ...B3, ...B4, ...B5]);
export function DecisionCard({ code, close, date, prev, snap }: { code: string; close?: number; date?: string; prev?: number; snap?: Snap }) {
  return guarded(code)?<ClosedValuation code={code}/>:<PBCard code={code} close={close} date={date} prev={prev} snap={snap} />;
}

// A CONVERTED FACE IS ONE STOCK'S SHAPE, NOT A NEW CARD TYPE (30 December 2026, pilot ADCI). The entry is looked up in
// face/faces.ts by code, so a stock with no entry renders through LegacyFinal6 exactly as it did and nothing about this
// branch can reach it. The old card still draws every state the face does not model - a stale or suspended close, a
// withheld band, a price the card does not have - because those are answered by the card's own rules, not by a layout.
export function Final6(props:any){
  if(guarded(props.d?.code))return <ClosedValuation code={props.d.code}/>;
  const fc=faceOf(props.d&&props.d.code);
  if(fc&&typeof props.price==='number'&&props.price>0&&props.pdt&&!props.stl&&!props.nt&&!props.src)
    return <CardFace f={fc} d={props.d} price={props.price} pdt={props.pdt} capRec={props.capRec} head={props.head} foot={props.foot} />;
  return <LegacyFinal6 {...props}/>;
}
