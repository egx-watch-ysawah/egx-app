import {guarded} from '../valuationGuard';
import {isRemoved} from '../removedCodes';
import {ClosedValuation} from './ClosedValuation';
import React, { useEffect, useState } from 'react';
import { useStatus, arD } from './StockStatus';
import { loadSlim, slimOf } from '../rangesSlim';

// Home "نتيجتنا" box for the range scorecard (pilot). Reads range_score_ledger.json only; nothing is invented.
// Rule (spec section 3/6): under min_sample resolved outcomes it shows counts only, never a percentage or a verdict.
type En = { code: string; name_ar?: string; published_at: string; range: { q1: number; median: number; q3: number }; price_at_publish: number; price_date?: string; marker_at_publish: string | null; status: string; count_from?: string; outcome20?: { sessions: number | null; direction_correct: boolean | null; in_band?: boolean | null; date?: string } };
type BaseRef = { rate_pct?: number; rows?: number; from?: string; to?: string; horizon_sessions?: number };
type Ledger = { started_at?: string; note?: string; counters?: { tracked: number; resolved20: number; min_sample: number }; entries?: En[]; baseline_direction_pct?: number; baseline_containment_pct?: number };
let P: Promise<Ledger | null> | null = null;
const load = (): Promise<Ledger | null> => P || (P = fetch('range_score_ledger.json?t=' + Date.now(), { cache: 'no-store' }).then(r => (r.ok ? r.json() : null)).catch(() => null));
// THE BASE RATE IS ITS OWN FILE, WRITTEN BY scripts/signals_base_rate.py (main, 1 January 2027). It is the same test over
// every stock-session the store holds, so the card can print our rate BESIDE something instead of alone. A missing file
// means no reference, and no reference means no percentage: the counts stay and the rate does not print.
let PR: Promise<BaseRef | null> | null = null;
const loadRef = (): Promise<BaseRef | null> => PR || (PR = fetch('fairvalue/signals_reference.json?t=' + Date.now(), { cache: 'no-store' }).then(r => (r.ok ? r.json() : null)).catch(() => null));
const useReference = () => { const [f, setF] = useState<BaseRef | null | undefined>(undefined); useEffect(() => { let on = true; loadRef().then(x => on && setF(x)); return () => { on = false; }; }, []); return f; };
const useLedger = () => { const [f, setF] = useState<Ledger | null | undefined>(undefined); useEffect(() => { let on = true; load().then(x => on && setF(x)); return () => { on = false; }; }, []); return f; };
// Signals group of the same card: the شرارة ledger, written every close. Same rule as the range group: counts until
// enough outcomes resolve, never a percentage on a handful. Nothing here is derived from the range ledger.
type SigEntry = { code?: string; status?: string; signal_ar?: string };
type SigLedger = { launched_at?: string; updated_at?: string; counters?: { discovered_stocks?: number; worked?: number; failed?: number; pending?: number }; entries?: SigEntry[]; rules?: { outcome?: string } };
let PS: Promise<SigLedger | null> | null = null;
const loadSignals = (): Promise<SigLedger | null> => PS || (PS = fetch('signals_live_ledger.json?t=' + Date.now(), { cache: 'no-store' }).then(r => (r.ok ? r.json() : null)).catch(() => null));
const useSignals = () => { const [f, setF] = useState<SigLedger | null | undefined>(undefined); useEffect(() => { let on = true; loadSignals().then(x => on && setF(x)); return () => { on = false; }; }, []); return f; };
// The result card (result_card.json) is the only file that knows how many signals have matured and how many of those were right.
// The home card reads its numbers from here, so the number a reader sees and the number in the file cannot differ. If the file is
// missing or carries no counts, the signal line is not shown at all rather than falling back to a second, hand-kept count.
type ResultCard = { as_of?: string; session_date?: string; scored_through?: string; total_matured?: number; total_hits?: number; total_pending?: number; total_unverified?: number; min_for_verdict?: number; state?: string; method_note_ar?: string; unverified_note_ar?: string };
let PC: Promise<ResultCard | null> | null = null;
const loadCard = (): Promise<ResultCard | null> => PC || (PC = fetch('result_card.json?t=' + Date.now(), { cache: 'no-store' }).then(r => (r.ok ? r.json() : null)).catch(() => null));
const useCard = () => { const [f, setF] = useState<ResultCard | null | undefined>(undefined); useEffect(() => { let on = true; loadCard().then(x => on && setF(x)); return () => { on = false; }; }, []); return f; };
const isN = (v: any): v is number => typeof v === 'number' && isFinite(v);
// Removed codes (removedCodes.ts) never count in the box: the code is gone from the app, so its ledger rows would otherwise keep an invisible stock in the totals. Same list the universe builders filter with.
export const countedEntries = (L: any) => (L && Array.isArray(L.entries) ? L.entries : []).filter((e: any) => e && e.code && !isRemoved(e.code));
export const dmy = (iso?: string) => { const a = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso || ''); if (a) return +a[3] + '/' + +a[2] + '/' + a[1]; const b = /^(\d{1,2})[-/](\d{1,2})[-/](\d{4})/.exec(iso || ''); return b ? +b[1] + '/' + +b[2] + '/' + b[3] : ''; };
const fx = (n: number) => n.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
// sub-1 values print at 3 decimals, 1 or more at 2 (reviewer ruling relayed 2 Dec 2026)
const fxr = (n: number) => n.toLocaleString('en-US', { minimumFractionDigits: n >= 1 ? 2 : 3, maximumFractionDigits: n >= 1 ? 2 : 3 });
const fx3 = (n: number) => n.toLocaleString('en-US', { minimumFractionDigits: 3, maximumFractionDigits: 3 });
const MON = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر'];
const dlong = (iso?: string) => { const a = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso || ''); return a ? +a[3] + ' ' + MON[+a[2] - 1] + ' ' + a[1] : ''; };
// Facts the ledger does not carry as fields, taken from the ledger commit (1 Dec 2026 13:08 EET, before the 14:30 close). Only this entry.
// THE COUNT START COMES FROM THE LEDGER, NOT FROM A MAP IN THIS FILE (main, 1 January 2027). This was
// PLACED_BEFORE_CLOSE, one hand-typed date for MEPA@2026-12-01-v2, because the ledger carried no publication time to
// derive the count's start from and somebody had recorded that one. A map with one row in it is a literal someone
// typed, and it can only ever be right for the row it names: scripts/range_score_resolve.py now writes count_from on
// every row it touches - the first session counted, the session after the close the range was measured against - and
// for MEPA@2026-12-01-v2 it produces 2026-12-01, the same date this map held. The map is gone rather than kept as a
// fallback, because a fallback that agrees today is the thing that silently disagrees later. A row without count_from
// says the start is not recorded, which is still the truth for every row the writer has not reached.
const POS: Record<string, string> = { inside: 'جوه النطاق', above: 'فوق النطاق', below: 'تحت النطاق' };
const card: React.CSSProperties = { background: '#111822', color: '#e6e9ee', border: '1px solid #1e252f', borderRadius: 14, padding: 14, margin: '12px 0' };
const box: React.CSSProperties = { flex: 1, color: '#e6e9ee', background: '#0b0f12', border: '1px solid #1e252f', borderRadius: 10, padding: 10, textAlign: 'center' };
const big: React.CSSProperties = { display: 'block', fontSize: 22, fontWeight: 700, color: '#e6e9ee' };
const sm: React.CSSProperties = { fontSize: 12, color: '#a5aab2' };
const note: React.CSSProperties = { fontSize: 12, color: '#a5aab2', lineHeight: 1.7, margin: '6px 0 0' };
const T = (n: number) => <bdi dir="ltr">{n.toLocaleString('en-US')}</bdi>;
const sig = (n: number) => (n === 1 ? 'إشارة واحدة' : n === 2 ? 'إشارتين' : n >= 3 && n <= 10 ? 'إشارات' : 'إشارة');

export function RangeCard({ initialOpen }: { initialOpen?: boolean } = {}) {
  const f = useLedger(); const RC = useCard(); const REF = useReference(); const [info, setInfo] = useState(false); const [open, setOpen] = useState(!!initialOpen);
  if (f === undefined) return null;
  const allEn = countedEntries(f);
  const en = allEn.filter(e => e.status !== 'excluded_event');
  const nExcl = allEn.length - en.length;
  const head = <><div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8 }}><h3 style={{ margin: 0, fontSize: 17, color: '#e6e9ee' }}>نتيجتنا</h3><button type="button" aria-expanded={info} onClick={() => setInfo(v => !v)} style={{ minHeight: 44, padding: '0 12px', borderRadius: 10, border: '1px solid #2b323c', background: 'transparent', color: '#25b896', font: 'inherit', fontSize: 13, cursor: 'pointer' }}>إيه هو النطاق؟</button></div>{info ? <p style={{ margin: '4px 0 8px', fontSize: 13, lineHeight: 1.8, color: '#e6e9ee', background: '#0b0f12', border: '1px solid #1e252f', borderRadius: 10, padding: '8px 10px' }}>النطاق: حد أدنى وحد أعلى لسعر السهم، بنحسبهم من مقارنة السهم بشركات شبهه، أو من أرقامه هو لو مفيش شركات شبهه. مش سعر هيحصل أكيد ومش توصية.</p> : null}</>;
  // The ledger's counters leave out fires whose close is still قيد التأكيد (price_unconfirmed); the rows include them.
  // One number per reader: the counters, and the excluded fires are named rather than dropped.
  // A count with no date reads as current, and this card carried one for five days: 5 من 22 with nothing saying the
  // figures were from 12 December. So the date is part of the count, not an extra: no as_of, no count, and the card says
  // why instead of printing an undated number. Same form as فرص بعد الإقفال, which dates its own line.
  const rcHasCounts = !!(RC && isN(RC.total_matured) && isN(RC.total_hits) && RC.total_hits <= RC.total_matured);
  const rcAsOf = RC ? arD(RC.as_of || '') : '';
  // TWO DATES, NAMED SEPARATELY (main, 28 December 2026). This line read scored_through || session_date, so the last
  // session SCORED (21 December) printed under the label آخر جلسة تداول while the real session (27 December) never
  // appeared anywhere on the card: it looked current on prices and said nothing about the scorecard being six sessions
  // behind. Each date now says what it measures, and the two are never one standing in for the other. A scored date
  // LATER than the session is a contradiction - scoring cannot run ahead of the session it scores - so that clause is
  // refused rather than printed.
  const rcSession = RC ? arD(RC.session_date || '') : '';
  const rcScored = RC && RC.scored_through && RC.session_date && String(RC.scored_through) !== String(RC.session_date) && String(RC.scored_through) < String(RC.session_date) ? arD(RC.scored_through) : '';
  const rcOk = rcHasCounts && !!rcAsOf;
  const sigCounted = rcOk ? (RC!.total_matured as number) : 0;
  const sigResolved = rcOk ? (RC!.total_hits as number) : 0;
  const sigWorked = sigResolved;
  const sigFailed = Math.max(0, sigCounted - sigResolved);
  const sigPending = RC && isN(RC.total_pending) ? (RC.total_pending as number) : 0;
  const sigMin = RC && isN(RC.min_for_verdict) && (RC.min_for_verdict as number) > 0 ? (RC.min_for_verdict as number) : 30;
  const sigMethod = RC && typeof RC.method_note_ar === 'string' && RC.method_note_ar.trim() ? RC.method_note_ar : null;
  // A COUNTED ROW NOBODY COULD RE-CHECK IS SAID OUT LOUD (main, 30 December 2026): rule 15 keeps the row in the count and
  // reports it as unverified, and a report the reader cannot see is not a report.
  const sigUnverified = RC && isN(RC.total_unverified) && (RC.total_unverified as number) > 0 && typeof RC.unverified_note_ar === 'string' && RC.unverified_note_ar.trim() ? RC.unverified_note_ar : null;
  // THE LINE STATES A RESULT, NOT PROGRESS (24 December 2026). «7 من 33 إشارة اتقيّمت» reads as "7 of 33 have been
  // evaluated" - a fifth of the way through - when the truth is that all 33 are scored and 7 of them were right. The one
  // number that is bad news was the one the wording buried, so the sentence now leads with how many were scored and
  // states the hit rate, and the percentage is computed from the same two counts rather than read from a third field.
  // NO PERCENTAGE BEFORE THE GATE (main, 30 December 2026). The card printed a rate and then, in the same block, said a
  // rate needs thirty resolved signals - on a card holding fewer. Below the gate the count is the only number the card
  // has a right to print, so the rate is not computed and the sentence drops the parenthetical instead of leaving "()".
  // A HIT RATE WITH NO REFERENCE RATE IS NOT A MEASUREMENT, IT IS A VERDICT (main, 1 January 2027). This block printed
  // 27% - 10 of 37 - with nothing beside it, and the test is strict: the stock must rise AND beat EGX30 over 5 sessions,
  // so the base rate is the whole question. A reader takes 27% as "wrong three times in four"; the honest comparison is
  // how often that test clears for anything. The reference needs an EGX30 session history, which the tree does not hold
  // (egx30_level.json is a single snapshot), so the percentage comes off and the counts, the test sentence and the
  // footnote stay. When the index history lands, this flag turns on and the card prints both numbers.
  const refOk = !!REF && typeof REF.rate_pct === 'number' && typeof REF.rows === 'number' && REF.rows > 0;
  const sigRate = refOk && sigCounted > 0 && sigCounted >= sigMin ? Math.round((sigResolved / sigCounted) * 1000) / 10 : null;
  const sigRateTxt = sigRate == null ? '' : String(sigRate).replace(/\.0$/, '') + '%';
  const sigBlock = RC === undefined ? null : !rcHasCounts
    ? <p style={{ fontSize: 13, color: '#b4bac4', margin: '12px 0 0', borderTop: '1px solid #1e252f', paddingTop: 10 }}>إشارات شرارة: لسه مفيش إشارات مسجلة.</p>
    : !rcOk
    ? <p style={{ fontSize: 13, color: '#b4bac4', margin: '12px 0 0', borderTop: '1px solid #1e252f', paddingTop: 10 }}>إشارات شرارة: الأرقام موجودة بس من غير تاريخ، فمش بنعرضها. رقم من غير تاريخ بيتقري كأنه النهارده.</p>
    : <div style={{ margin: '12px 0 0', borderTop: '1px solid #1e252f', paddingTop: 10 }}>
        <p style={{ fontSize: 13, color: '#e6e9ee', margin: '0 0 2px' }}>إشارات شرارة: اتقيّمنا <bdi dir="ltr">{T(sigCounted)}</bdi> إشارة، <bdi dir="ltr">{T(sigResolved)}</bdi> منهم طلعت صح{sigRateTxt ? <> (<bdi dir="ltr">{sigRateTxt}</bdi>)</> : null}</p>
        <div style={{ ...sm, marginBottom: 6 }}>آخر تحديث للنتيجة {rcAsOf}{rcSession ? <> · آخر جلسة تداول {rcSession}</> : null}{rcScored ? <> · آخر جلسة اتقيمت {rcScored}</> : null}</div>
        <div style={{ display: 'flex', gap: 8 }}>
          <div style={box}><b style={{ ...big, color: '#25b896' }}>{T(sigWorked)}</b><span style={sm}>طلعت صح</span></div>
          <div style={box}><b style={{ ...big, color: '#de575b' }}>{T(sigFailed)}</b><span style={sm}>طلعت غلط</span></div>
          <div style={box}><b style={big}>{T(sigPending)}</b><span style={sm}>لسه في المدة</span></div>
        </div>
        <div style={sm}>{sigCounted < sigMin ? <>لسه بدري نحكم: محتاجين حوالي <bdi dir="ltr">{T(sigMin)}</bdi> إشارة خلص وقتها قبل ما نعرض نسبة.</> : null}</div>
        {sigUnverified ? <div style={{ ...sm, marginTop: 4 }}>{sigUnverified}</div> : null}
        {refOk ? <div style={{ ...sm, marginTop: 6, lineHeight: 1.8 }}>مقابل <bdi dir="ltr">{String(REF!.rate_pct).replace(/\.0$/, '')}%</bdi> لأي سهم في أي جلسة بنفس الاختبار ونفس المدة (<bdi dir="ltr">{T(REF!.rows!)}</bdi> صف من <bdi dir="ltr">{dmy(REF!.from)}</bdi> لـ <bdi dir="ltr">{dmy(REF!.to)}</bdi>). المدة دي هي عمق المخزن عندنا، مش تاريخ المؤشر. وبـ<bdi dir="ltr">{T(sigCounted)}</bdi> إشارة بس، الفرق ده ممكن يكون صدفة.</div> : null}
        {sigMethod ? <div style={{ ...sm, marginTop: 4 }}>{sigMethod}</div> : null}
      </div>;
  if (!f || !en.length) return <section style={card} aria-label="نتيجتنا">{head}<p style={{ ...note, fontSize: 13, margin: 0 }}>لسه مفيش نطاقات متسجلة للقياس.</p>{sigBlock}<p style={note}>مش توصية بشراء أو بيع.</p></section>;
  const tracked = new Set(en.map(e => e.code)).size;
  const isRes = (e: En) => e.status === 'resolved20' || e.status === 'resolved60' || !!(e.outcome20 && isN(e.outcome20.sessions));
  const res = en.filter(isRes);
  const min = f.counters && isN(f.counters.min_sample) && f.counters.min_sample > 0 ? f.counters.min_sample : 30;
  const pos = (k: string) => en.filter(e => e.marker_at_publish === k).length;
  const nopos = en.filter(e => !e.marker_at_publish).length;
  // direction group: out of the range at publish; containment group: inside the range at publish (spec: each group needs its own 30)
  const outR = res.filter(e => e.marker_at_publish === 'above' || e.marker_at_publish === 'below');
  const inR = res.filter(e => e.marker_at_publish === 'inside');
  const nOut = pos('above') + pos('below'), nIn = pos('inside');
  const foot = <><p style={{ ...note, borderTop: '1px solid #1e252f', paddingTop: 8, marginTop: 10 }}>العدّ بيبدأ من {dmy(f.started_at)} ومفيش تاريخ قبله. الأسعار متجمدة على إقفال {dmy(en[0].price_date)}. كل سهم له سطر واحد لكل نطاق، والرقم المنشور هو اللي بيتقاس.</p><p style={note}>سعر النطاق من <a href="https://www.tradingview.com/" target="_blank" rel="noopener noreferrer" style={{ color: '#25b896' }}>TradingView</a>، إقفال {dmy(en[0].price_date)}.</p><p style={note}>مش توصية بشراء أو بيع.</p></>;
  const boxes = <div style={{ display: 'flex', gap: 8 }}><div style={box}><b style={big}>{T(tracked)}</b><span style={sm}>سهم نطاقه اتسجل</span></div><div style={box}><b style={big}>{T(res.length)}</b><span style={sm}>سهم عدّى عليه 20 جلسة واتحسم</span></div></div>;
  const where = <div style={{ ...sm, margin: '10px 0 0', lineHeight: 1.8 }}>توزيع الـ{T(en.length)} وقت التسجيل: <b style={{ color: '#e6e9ee' }}>{T(pos('above'))}</b> فوق النطاق، <b style={{ color: '#e6e9ee' }}>{T(pos('inside'))}</b> جوّه، <b style={{ color: '#e6e9ee' }}>{T(pos('below'))}</b> تحت{nopos ? <>{'، و'}<b style={{ color: '#e6e9ee' }}>{T(nopos)}</b> من غير علامة</> : null}.</div>;
  const exclNote = nExcl > 0 ? <div style={{ ...sm, margin: '4px 0 0', lineHeight: 1.8 }}>وفيه <bdi dir="ltr">{nExcl}</bdi> أسهم مش داخلة العدّ خالص لأنها لسه ماتداولتش، وسعرها الاسمي المكتوب على السهم مش سعر سوق.</div> : null;
  const para: React.CSSProperties = { fontSize: 13, color: '#b4bac4', lineHeight: 1.7, margin: '8px 0 0' };
  const track = (n: number) => <div style={{ height: 10, background: 'transparent', border: '1px solid #2b323c', borderRadius: 5, margin: '6px 0 4px', overflow: 'hidden' }}>{n > 0 ? <i style={{ display: 'block', height: '100%', width: Math.min(100, (n / min) * 100) + '%', background: '#a5aab2' }} /> : null}</div>;
  // THE DIRECTION RATE DOES NOT PRINT, AND THE NUMBER THAT SETTLED IT IS IN THIS COMMENT (main, 1 January 2027). The
  // group is measurable - 124 rows resolved at the 20th session - but there is no like-for-like reference for it, and a
  // rate printed without one invites exactly the wrong conclusion. This card compared it with baseline_direction_pct
  // (50.3): a 24-year average over the 96-stock Starta history for days more than 10% off the stock's own 60-session
  // median. Our rows are ONE 20-session window (26 November to 24 December 2026) over a different population. Measured
  // against a reference built the same way on the same window - every code in the store that was more than 10% off its
  // own 60-session median on 26 November, and lower by 24 December - the naive rate is 40.6%, and our 43.5% is 2.9
  // points ABOVE it. "We are below chance" was an artefact of comparing a window with a lifetime. So the rate waits
  // for a reference computed on the same terms; the counts stay, because they are the part that is true.
  const DIRECTION_REFERENCE_READY = false;
  const dirOk = DIRECTION_REFERENCE_READY && outR.length >= min; const hit = outR.filter(e => e.outcome20 && e.outcome20.direction_correct === true).length;
  const dirKnown = outR.filter(e => e.outcome20 && typeof e.outcome20.direction_correct === 'boolean');
  const dh = dirKnown.filter(e => e.outcome20!.direction_correct).length; const y = dirKnown.length ? Math.round((dh / dirKnown.length) * 1000) / 10 : null; const z = f.baseline_direction_pct;
  // containment group
  const inOk = inR.length >= min; const inKnown = inR.filter(e => e.outcome20 && typeof e.outcome20.in_band === 'boolean');
  const ih = inKnown.filter(e => e.outcome20!.in_band).length; const iy = inKnown.length ? Math.round((ih / inKnown.length) * 1000) / 10 : null;
  void hit; void z;
  const dirBlock = dirOk && y !== null
    ? <p style={para}>من الـ{T(nOut)} اللي كانوا بره النطاق ({T(pos('above'))} فوق و{T(pos('below'))} تحت)، {T(dirKnown.length)} عدّت 20 جلسة، و{T(dh)} منهم (<bdi dir="ltr">{y}%</bdi>) اتجاههم كان صح: اللي كان فوق نزل واللي كان تحت طلع.</p>
    : outR.length === 0
    ? <div style={para}>اللي كان بره النطاق ({T(nOut)} سهم): اتحسم {T(outR.length)} من {T(min)}، لسه بدري على الحكم.{track(0)}</div>
    : <div style={para}>اللي كان بره النطاق ({T(nOut)} سهم): اتحسم {T(outR.length)} منهم بعد 20 جلسة، ومش بنعرض نسبة اتجاه. مفيش عندنا مرجع اتحسب بنفس الطريقة على نفس الفترة، والرقم من غير مرجع بيتقري غلط.{track(outR.length)}</div>;
  // CONTAINMENT IS PRINTED AS A MEASUREMENT OF THE BANDS WE PUBLISH, WITH ITS OWN SCOPE (main, 1 January 2027). It used
  // to be set against baseline_containment_pct (94.8%) and to say a band of this width contains the price about that
  // often "by default". That figure comes from a band of median(60 closes)/1.5 to median*1.5 - a band CENTRED on the
  // stock's own median - and we publish valuation bands that can sit near an edge or far from the price. So the clause
  // described a band we do not publish. What is left is what we actually measured: how many published bands still held
  // their price after 20 sessions, on how many rows, over which sessions. Nothing about what a band "should" do.
  const inFrom = Array.from(new Set(inKnown.map(e => String(e.price_date || '')).filter(Boolean))).sort();
  const inTo = Array.from(new Set(inKnown.map(e => String(e.outcome20?.date || '')).filter(Boolean))).sort();
  const inScope = inFrom.length === 1 && inTo.length === 1
    ? <> 20 جلسة من إقفال <bdi dir="ltr">{dmy(inFrom[0])}</bdi> لإقفال <bdi dir="ltr">{dmy(inTo[0])}</bdi>.</>
    : <> من إقفال <bdi dir="ltr">{dmy(inFrom[0])}</bdi> لإقفال <bdi dir="ltr">{dmy(inTo[inTo.length - 1])}</bdi>.</>;
  const inBlock = inOk && iy !== null
    ? <p style={para}>من الـ{T(nIn)} اللي كانوا جواه النطاق، {T(inKnown.length)} عدّت 20 جلسة، و{T(ih)} منهم (<bdi dir="ltr">{iy}%</bdi>) سعرهم لسه جوّه النطاق. الرقم ده على النطاقات اللي بننشرها زي ما هي، على {T(inKnown.length)} نطاق.{inScope}</p>
    : <div style={para}>اللي كان جواه ({T(nIn)} سهم): اتحسم {T(inR.length)} من {T(min)}، لسه بدري على الحكم.{track(inR.length)}</div>;
  // ---- signals group (same card, its own measurement) ----
  const none = !outR.length && !inR.length;
  const nT = en.length, nR = res.length;
  const seg = (n: number, c: string) => n > 0 ? <i style={{ display: 'block', height: '100%', width: (n / Math.max(1, nT)) * 100 + '%', background: c }} /> : null;
  const lg = (c: string): React.CSSProperties => ({ display: 'inline-block', width: 10, height: 10, borderRadius: 3, background: c, marginInlineEnd: 6, verticalAlign: 'middle' });
  const visual = <div style={{ margin: '10px 0 0' }}>
    <div style={{ display: 'flex', alignItems: 'baseline', gap: 8 }}><b style={{ fontSize: 30, color: '#e6e9ee', lineHeight: 1 }}><bdi dir="ltr">{nT}</bdi></b><span style={{ fontSize: 13, color: '#b4bac4' }}>سهم نطاقه اتسجل</span></div>
    <div role="img" aria-label={nOut + ' بره النطاق و' + nIn + ' جوّه' + (nopos ? ' و' + nopos + ' من غير علامة' : '')} style={{ display: 'flex', height: 12, borderRadius: 6, overflow: 'hidden', background: '#1e252f', margin: '8px 0 6px', gap: 2 }}>{seg(nOut, '#b4bac4')}{seg(nIn, '#3b4654')}{seg(nopos, '#2b323c')}</div>
    <div style={{ ...sm, lineHeight: 1.9 }}><span style={lg('#b4bac4')} />بره النطاق <b style={{ color: '#e6e9ee' }}>{T(nOut)}</b> <span style={{ margin: '0 6px' }} /><span style={lg('#3b4654')} />جوّه النطاق <b style={{ color: '#e6e9ee' }}>{T(nIn)}</b>{nopos ? <><span style={{ margin: '0 6px' }} /><span style={lg('#2b323c')} />من غير علامة <b style={{ color: '#e6e9ee' }}>{T(nopos)}</b></> : null}</div>
    <div role="img" aria-label={'اتحسم ' + nR + ' من ' + nT} style={{ height: 8, border: '1px solid #2b323c', borderRadius: 4, margin: '10px 0 4px', overflow: 'hidden', direction: 'ltr' }}>{nR > 0 ? <i style={{ display: 'block', height: '100%', width: Math.min(100, (nR / Math.max(1, nT)) * 100) + '%', background: '#25b896' }} /> : null}</div>
    <div style={sm}>{nR === 0 ? <>لسه ولا نتيجة: <bdi dir="ltr">0</bdi> من <bdi dir="ltr">{nT}</bdi> سهم عدّى عليه 20 جلسة</> : <>اتحسم <bdi dir="ltr">{nR}</bdi> من <bdi dir="ltr">{nT}</bdi> بعد 20 جلسة</>} <span style={{ display: 'inline-block', background: '#1e252f', color: '#b4bac4', borderRadius: 8, padding: '2px 8px', fontSize: 12, marginInlineStart: 6 }}>{dirOk || inOk ? 'نتيجة أولية' : 'لسه بدري نحكم'}</span></div>
  </div>;
  const startLine = <p style={{ ...note, borderTop: '1px solid #1e252f', paddingTop: 8, marginTop: 10 }}>بدأنا نسجّل النطاقات يوم {dmy(f.started_at)}، والأسعار إقفال {dmy(en[0].price_date)}. مفيش تاريخ قبل كده. كل سهم له سطر واحد لكل نطاق، والرقم المنشور هو اللي بيتقاس.</p>;
  const foot2 = <>{startLine}<p style={note}>سعر النطاق من <a href="https://www.tradingview.com/" target="_blank" rel="noopener noreferrer" style={{ color: '#25b896' }}>TradingView</a>، إقفال {dmy(en[0].price_date)}.</p><p style={note}>مش توصية بشراء أو بيع.</p></>;
  const oneLine = <button type="button" aria-expanded={open} onClick={() => setOpen(v => !v)} style={{ width: '100%', minHeight: 48, display: 'flex', alignItems: 'center', gap: 10, background: 'transparent', border: 0, padding: 0, color: '#e6e9ee', font: 'inherit', cursor: 'pointer', textAlign: 'start' }}>
    <b style={{ fontSize: 17 }}>نتيجتنا</b>
    <span style={{ flex: 1, fontSize: 13, color: '#b4bac4' }}><bdi dir="ltr">{nT}</bdi> سهم نطاقه اتسجل، {nR === 0 ? 'ولسه مفيش ولا سهم منهم عدّى عليه 20 جلسة' : <>واتحسم <bdi dir="ltr">{nR}</bdi> منهم بعد 20 جلسة</>}{rcOk ? <> · إشارات شرارة: اتقيّمنا <bdi dir="ltr">{T(sigCounted)}</bdi> إشارة، <bdi dir="ltr">{T(sigResolved)}</bdi> منهم طلعت صح{sigRateTxt ? <> (<bdi dir="ltr">{sigRateTxt}</bdi>)</> : null} <span style={{ color: '#a5aab2', whiteSpace: 'nowrap' }}>({rcSession ? 'آخر جلسة ' + rcSession + ' · ' : ''}آخر تحديث {rcAsOf})</span></> : null}</span>
    <span aria-hidden="true" style={{ color: '#25b896', fontSize: 16 }}>{open ? '⌃' : '⌄'}</span></button>;
  return <section style={{ ...card, padding: open ? card.padding : '4px 14px' }} aria-label="نتيجتنا">
    {!open ? oneLine : <>
      {oneLine}
      <div style={{ display: 'flex', justifyContent: 'flex-end' }}><button type="button" aria-expanded={info} onClick={() => setInfo(v => !v)} style={{ minHeight: 44, padding: '0 12px', borderRadius: 10, border: '1px solid #2b323c', background: 'transparent', color: '#25b896', font: 'inherit', fontSize: 13, cursor: 'pointer' }}>إيه هو النطاق؟</button></div>
      {info ? <div style={{ margin: '4px 0 10px', fontSize: 13, lineHeight: 1.8, color: '#e6e9ee', background: '#0b0f12', border: '1px solid #1e252f', borderRadius: 10, padding: '10px 12px' }}>
        <p style={{ margin: 0 }}>النطاق: حد أدنى وحد أعلى لسعر السهم، بنحسبهم من مقارنة السهم بشركات شبهه، أو من أرقامه هو لو مفيش شركات شبهه. مش سعر هيحصل أكيد ومش توصية.</p>
        <p style={{ margin: '8px 0 0' }}>بنسجّل كل نطاق بننشره بسعر يوم النشر، ونشوف بعد 20 جلسة السعر راح فين.</p>
        {where}{exclNote}
        {none ? <p style={{ margin: '8px 0 0' }}>لسه في البداية: ولا سهم عدّى عليه 20 جلسة.</p> : null}
        {dirBlock}{inBlock}
        <p style={{ margin: '8px 0 0', color: '#a5aab2' }}>الـ<bdi dir="ltr">{min}</bdi> دي الحد اللي بنحكم عنده في كل مجموعة، عشان الرقم يبقى له معنى.</p>
        <p style={{ margin: '8px 0 0', color: '#a5aab2' }}>الحكم على الإشارة بيتحسب من الإقفال: صح لو السعر قفل على +5% أو أكتر قبل -5%، وغلط لو العكس، خلال 20 جلسة من ظهورها.</p>
        {foot2}
        <p style={{ margin: '4px 0 0', color: '#a5aab2' }}>آخر تحديث للنتيجة: {rcAsOf}{rcSession ? <> · آخر جلسة تداول: {rcSession}</> : null}{rcScored ? <> · آخر جلسة اتقيمت: {rcScored}</> : null}</p>
      </div> : null}
      <p style={{ fontSize: 13, color: '#e6e9ee', margin: '12px 0 0', borderTop: '1px solid #1e252f', paddingTop: 10 }}>النطاقات: <bdi dir="ltr">{T(nR)}</bdi> من <bdi dir="ltr">{T(nT)}</bdi> نطاق اتقيّم</p>
      {visual}
      {/* ONE SENTENCE FOR TWO GROUPS, AND IT WAS TRUE ONLY WHILE NOTHING HAD RESOLVED (main, 1 January 2027). It said
          «both are still early» over two counts that can now be well past the gate. Each group already says where it
          stands above; this line prints only while neither has resolved, which is the state it was written for. */}
      {nR === 0 ? <div style={sm}>الاتنين لسه بدري: اللي كان بره النطاق اتحسم <bdi dir="ltr">{T(outR.length)}</bdi> من <bdi dir="ltr">{T(min)}</bdi>، واللي كان جواه اتحسم <bdi dir="ltr">{T(inR.length)}</bdi> من <bdi dir="ltr">{T(min)}</bdi>.</div> : null}
      {sigBlock}
      <p style={note}>مش توصية بشراء أو بيع.</p></>}
  </section>;
}

// One line on a stock page: where the range was set, the price then, and the price now (last confirmed close).
function LegacyRangeLine({ code, nowDate }: { code: string; now?: number; nowDate?: string }) {
  const f = useLedger(); const stx = useStatus(code);
  const [slim, setSlim] = useState<any>(null); useEffect(() => { let on = true; loadSlim().then(x => on && setSlim(x)); return () => { on = false; }; }, []);
  // THE CARD'S OWN RECORD, READ HERE BECAUSE THE DECISION BELONGS TO THIS BLOCK (main, 30 December 2026).
  // undefined while it is being read, null when it could not be read, an object when it arrived. The two are not the
  // same thing and the block below treats them differently.
  const [pb, setPb] = useState<any>(undefined);
  useEffect(() => { let on = true; setPb(undefined);
    fetch('studies_rest/studies_rest/pb/' + code + '.json?t=' + Date.now(), { cache: 'no-store' })
      .then(r => (r.ok ? r.json() : Promise.reject(new Error('HTTP ' + r.status))))
      .then(j => { if (on) setPb(j && typeof j === 'object' ? j : null); })
      .catch(() => { if (on) setPb(null); });
    return () => { on = false; }; }, [code]);
  const conf = slimOf(slim, code); const confRaw = conf && typeof conf.confidence_ar === 'string' ? conf.confidence_ar.trim() : '';
  // A served slim can be a session behind the page (a derived file held back by the data commit). This patch touches
  // ONE thing: a stale or undated row no longer prints a confidence claim. The withholding decision below (noRangeNow)
  // is deliberately unchanged, because relaxing a hold on a missing or different date is the unsafe direction; using a
  // verified current range to release it is a separate change with its own approval (18 Dec 2026).
  const confDate = conf ? String((conf as any).price_date || (conf as any).as_of || '') : '';
  const confFresh = !!(confDate && nowDate && confDate === String(nowDate));
  // Suppressed, not dated: a stale or undated row may not put a confidence claim in front of a reader. Three call
  // sites pass no date at all, and an unknown date is treated as unverified rather than as today's.
  const confTxt = confFresh ? confRaw : '';
  if (!f || !Array.isArray(f.entries)) return null;
  const es = f.entries.filter(e => e && e.code === code).sort((a, b) => (a.published_at < b.published_at ? 1 : -1));
  const e = es[0]; if (!e || e.status === 'excluded_event' || !e.range || !isN(e.price_at_publish)) return null;
  // A superseded entry keeps its date and its numbers (the record of what was published) but never a live verdict and
  // never a 20-session promise: the basis it was computed on no longer holds (GTWL, 10 Dec 2026: the post-rights share
  // count is not registered, and the price series was restated by 0.34519 on 6 Dec 2026).
  const supAt = typeof (e as any).superseded_at === 'string' ? String((e as any).superseded_at) : '';
  const supWhy = typeof (e as any).superseded_reason_ar === 'string' ? String((e as any).superseded_reason_ar).trim() : '';
  // blocked status, or the last dated close is over 14 days before the range date: no comparison, no above/below verdict, no 20-session tracker line
  const sd = stx ? String(stx.last_close_as_of || stx.last_traded || '') : '';
  const gap = sd && e.price_date ? Math.round((Date.parse(String(e.price_date).slice(0, 10) + 'T00:00:00Z') - Date.parse(sd.slice(0, 10) + 'T00:00:00Z')) / 864e5) : 0;
  if (stx && (['not_trading_yet', 'no_trades_in_data', 'temporary_listing_sme', 'halted'].includes(stx.status) || (['dormant', 'thin'].includes(stx.status) && !sd) || gap > 14)) {
    if (!(typeof stx.last_close === 'number' && stx.last_close > 0 && sd)) return null;
    return <div className="rl-line" style={{ background: '#111822', border: '1px solid #1e252f', borderRadius: 12, padding: '10px 12px', margin: '8px 0', fontSize: 13, lineHeight: 1.8, color: '#b4bac4' }}><p style={{ margin: 0 }}>السعر اللي عندنا <bdi dir="ltr">{fx(stx.last_close)}</bdi> من {arD(sd)}، فمش بنقارنه بالنطاق.</p></div>;
  }
  // THE TWO WAYS THIS BLOCK GOES AWAY WITHOUT PRINTING THE PUBLISHED RANGE, each saying which one it is. Withheld and
  // silent was the state this line was in for AJWA and it is the state being left.
  if (pb === undefined) return null;   // not read yet: decide nothing, and print nothing rather than the old range first
  const recDate = dmy(e.price_date);
  const cardDate = pb ? dmy(String(pb.price_date || pb.as_of || '')) : '';
  const unreadLine = <div className="rl-line" style={{ background: '#111822', border: '1px solid #1e252f', borderRadius: 12, padding: '10px 12px', margin: '8px 0', fontSize: 13, lineHeight: 1.8, color: '#b4bac4' }}><p style={{ margin: 0 }}>السجل المنشور مش معروض هنا: مقدرناش نقرا كارت السهم نفسه دلوقتي، ومش بنعرض نطاق قديم قبل ما نتأكد إن الكارت لسه عليه.</p></div>;
  const noRangeLine = <div className="rl-line" style={{ background: '#111822', border: '1px solid #1e252f', borderRadius: 12, padding: '10px 12px', margin: '8px 0', fontSize: 13, lineHeight: 1.8, color: '#b4bac4' }}><p style={{ margin: 0 }}>السجل المنشور مش معروض هنا: كارت السهم بقى على «مفيش نطاق»{cardDate ? <> على إقفال <bdi dir="ltr">{cardDate}</bdi></> : null}، والسجل اللي اتنشر نطاقه على إقفال <bdi dir="ltr">{recDate}</bdi>. السجل لسه محسوب في نتيجتنا.</p></div>;
  if (pb === null) return unreadLine;
  const pbNoRange = String(pb.status || '') === 'no_range' && !String((pb as any).range_state || '').trim();
  if (pbNoRange) return noRangeLine;
  // A range that is not published now takes its verdict with it: the dated record stays (it is honest history), but
  // nothing on this page may tell a reader the price was above or below a range that is not published.
  const noRangeNow = !!conf && (conf.status === 'no_range' || !conf.range);
  const pzFull = !supAt && !noRangeNow && e.marker_at_publish ? String(POS[e.marker_at_publish]).trim() : '';
  const pz = pzFull;
  const lo = e.range.q1, hi = e.range.q3, px0 = isN(e.price_at_publish) ? e.price_at_publish : null;
  const pts = [lo, hi, px0].filter((x: any) => typeof x === 'number') as number[];
  const mn = Math.min(...pts), mx = Math.max(...pts), sp = (mx - mn) || 1;
  const P = (x: number) => Math.min(100, Math.max(0, ((x - mn) / sp) * 100));
  // THE COUNT START IS STATED, OR SAID TO BE UNRECORDED (main, 31 December 2026; the map that stood here replaced,
  // 1 January 2027). Nothing in this tree computed outcome20 - it appeared only as a type here and as data in
  // range_score_ledger.json - so nothing told a reader where the twenty sessions start, and the ledger carries no
  // publication time to derive it from: every one of its 230 rows has published_at later than price_date, and
  // publication on a trading session holds for all of them, so the dates alone cannot separate a card planned before
  // its session's close from one planned after. A one-row map held the single date somebody had recorded. The writer
  // (scripts/range_score_resolve.py) now records count_from on every row it reaches - the session after the close the
  // range was measured against - so this line reads the file and a row without it still says the start is not
  // recorded, rather than leaving the reader to assume the count began at the close it names.
  const bpc = typeof (e as any).count_from === 'string' ? String((e as any).count_from) : '';
  // The card band and the published band are two records, and the page printed both under one word. When they
  // disagree the block says which is which in one line, rather than leaving two numbers for the reader to pick from.
  const cardR = conf && (conf as any).range && typeof (conf as any).range.low === 'number' && typeof (conf as any).range.high === 'number' ? (conf as any).range : null;
  const sameBand = cardR ? Math.abs(cardR.low - e.range.q1) < 0.005 && Math.abs(cardR.high - e.range.q3) < 0.005 : true;
  const bandDiff = cardR && !sameBand ? { nums: fxr(cardR.low) + ' – ' + fxr(cardR.high), date: confDate ? dmy(confDate) : '' } : null;
  const pxPos = px0 != null ? P(px0) : 50;
  const anchor = pxPos < 18 ? 'left' : pxPos > 82 ? 'right' : 'center';
  const endStyle = (x: number): React.CSSProperties => ({ left: x + '%', transform: x < 8 ? 'none' : x > 92 ? 'translateX(-100%)' : 'translateX(-50%)' });
  const tip = <details className="sm-tip sm-tipd"><summary>إزاي تستفيد</summary><div className="rl-tp">
      <span><b>معناها</b>النطاق اللي قيّمنا عليه السهم يوم ما نزل، من <bdi dir="ltr">{fxr(lo)}</bdi> لـ <bdi dir="ltr">{fxr(hi)}</bdi></span>
      <span><b>بتأثر على</b>إن السعر طلع فوق النطاق ولا نزل تحته، والتقييم بعد 20 جلسة</span>
      <span><b>مقارنة بـ</b>إقفال <bdi dir="ltr">{dmy(e.price_date)}</bdi>{bpc && e.status === 'open' ? '، والعد من جلسة ' + dlong(bpc) : e.status === 'open' ? '، وبداية العد مش مسجّلة عندنا' : ''}</span>
      {confTxt && !supAt && confTxt.indexOf(':') > 0 ? <span><b>السبب</b>{confTxt.slice(confTxt.indexOf(':') + 1).trim()}</span> : null}
    </div></details>;
  return <div className="rl-line" style={{ background: '#111822', border: '1px solid #1e252f', borderRadius: 12, padding: '10px 12px', margin: '8px 0', fontSize: 13, lineHeight: 1.8, color: '#b4bac4' }}>
    <style>{RL_CSS}</style>
    <div className="rl-k">
      {/* A PUBLISHED RECORD, NOT THE CURRENT PRICE (main, 28 December 2026). This block reads range_score_ledger.json,
          whose entries are frozen at the 2026-11-26 close, and it can print a scroll away from a card showing today's
          price and today's band. Both were labelled correctly and the page still read as a contradiction, because
          nothing said which of the two was the record. The chip says it, and the price says whose price it is. */}
      <span className="rl-c gr">سجل منشور</span>
      <span className="rl-c">اتحط <bdi dir="ltr">{dmy(e.published_at)}</bdi></span>
      {supAt ? <span className="rl-c n">متجاوَز من <bdi dir="ltr">{dmy(supAt)}</bdi></span> : <span className="rl-c">على إقفال <bdi dir="ltr">{dmy(e.price_date)}</bdi></span>}
      {!supAt && e.status === 'open' ? <span className="rl-c g">هنقيّمه بعد 20 جلسة</span> : null}
      {pz ? <span className="rl-c g">{pz}</span> : null}
      {confTxt && !supAt ? <span className="rl-c gr">{confTxt.split('،')[0].split(':')[0]}</span> : null}
    </div>
    <div className="rl-b" dir="ltr">
      <i className="rl-rg" style={{ left: P(lo) + '%', width: Math.max(1, P(hi) - P(lo)) + '%' }} />
      {px0 != null ? <i className="rl-px" style={{ left: P(px0) + '%' }}><s style={anchor === 'left' ? { left: 0, transform: 'none' } : anchor === 'right' ? { left: 'auto', right: 0, transform: 'none' } : undefined}>سعر وقت النشر <bdi dir="ltr">{fxr(px0)}</bdi></s></i> : null}
    </div>
    <div className="rl-ends" dir="ltr"><span style={endStyle(P(lo))}>{fxr(lo)}</span><span style={endStyle(P(hi))}>{fxr(hi)}</span></div>
    {bandDiff ? <p className="rl-w">الكارت دلوقتي على <bdi dir="ltr">{bandDiff.nums}</bdi> (إقفال <bdi dir="ltr">{bandDiff.date}</bdi>)، والمنشور فوق هو اللي بيتقيّم.</p> : null}
    {supWhy ? <p className="rl-w">متجاوَز: {supWhy}</p> : null}
    {tip}
    <p className="rl-s">سعر النطاق من <a href={'https://www.tradingview.com/symbols/EGX-' + code + '/'} target="_blank" rel="noopener noreferrer" style={{ color: '#25b896' }}>TradingView</a>، إقفال {dmy(e.price_date)}.</p>
  </div>;
}

const RL_CSS = `.rl-k{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 8px}.rl-c{display:inline-flex;align-items:baseline;gap:4px;padding:4px 9px;border-radius:10px;background:#0b0f12;font-size:12px;line-height:1.4;color:#b4bac4}.rl-c b{color:#edeef0}.rl-c.g{color:#25b896;background:#25b8961f}.rl-c.n{color:#de575b;background:#de575b1f}.rl-c.gr{color:#a5aab2}.rl-b{position:relative;height:16px;border-radius:8px;background:#1e252f;margin:10px 0 30px}.rl-b .rl-rg{position:absolute;top:2px;height:12px;border-radius:6px;background:rgba(37,184,150,.45)}.rl-b .rl-px{position:absolute;top:-5px;width:2px;height:26px;background:#edeef0}.rl-b .rl-px s{position:absolute;top:20px;left:50%;transform:translateX(-50%);font-size:12px;font-weight:700;color:#edeef0;text-decoration:none;white-space:nowrap;background:#25b89626;border:1px solid #25b89666;border-radius:8px;padding:2px 7px}.rl-ends{position:relative;height:18px;font-size:13px;color:#25b896;font-variant-numeric:tabular-nums}.rl-ends span{position:absolute;top:0;white-space:nowrap}.rl-ends{margin-top:4px}.rl-w{margin:8px 0 0;font-size:12.5px;color:#f0b429;line-height:1.7}.rl-line details{margin:6px 0 0;padding:0;border:0;background:none}.rl-line summary{cursor:pointer;color:#25b896;font-size:12.5px;font-weight:600;padding:4px 0;list-style:none}.rl-line summary::-webkit-details-marker{display:none}.rl-line summary::before{content:'›';display:inline-block;margin-inline-end:4px}.rl-tp{display:grid;gap:6px;font-size:12.5px;line-height:1.7;color:#b4bac4}.rl-tp b{color:#25b896;display:inline-block;min-width:66px}.rl-tp bdi{color:#edeef0}.rl-s{margin:8px 0 0;font-size:12px;color:#a5aab2}`;

// A PUBLISHED RANGE IS WITHHELD BY THE CONDITION, NOT BY A NAME (main, 30 December 2026).
// AJWA was held by an array with one name in it. The array was a stand-in for the condition it was written from, and a
// name in an array holds exactly one stock: the fifteen that came off the list on 29 December came off by deleting
// fourteen names, and the next code whose records disagree would print a stale range beside a fresher line saying there
// is no range with nothing to catch it. The condition reads the card's own record (studies_rest/studies_rest/pb/<CODE>.json,
// the same file the card above this line already loads):
//   WITHHOLD when the record's status is no_range and it carries no range_state - the card says there is no range, and a
//            range published on an earlier close cannot both be true on one page.
//   KEEP when the record carries a range_state - the band exists and is held back for a stated reason, and the card
//            already says «النطاق مسحوب» with that reason behind its arrow. A record published on 26 November beside a
//            card saying the band is withheld now is not a contradiction: both statements are true at once, and hiding
//            the record would delete published history to fix nothing.
//   WITHHOLD when the record cannot be read at all, and say that is why. A failed fetch and a record that says "no
//            range" look the same to this code and opposite to a reader, so the failed one must not fall through to
//            printing the old range.
// Measured on the 30 December 2026 tree: of the codes that have a page and carry a published range, 27 carry the
// contradiction and 25 carry a withheld band. The fourteen that render keep rendering: their records are on range.
//
// THE COUNTS, EACH WITH ITS FILTER NAMED, so the next person does not have to re-derive them. RangeLine
// returns null on three filters: guarded(code) (valuationGuard.ts GUARDED_CODES), isRemoved(code), and the two
// conditions above. A page renders a block only when its fairvalue/ranges_slim.json row carries status
// "range" AND it passes those AND it has a studies_rest/studies_rest/pages/<CODE>.json page. Of the
// 228 rows, 160 carry status "range". Before / after the fourteen came off the name list:
//   122 / 136   guard filter and page filter        <- what a reader can actually reach
//   124 / 138   guard filter, no page filter        (2 higher: AFDI and BQDC carry a range and have no page)
//   144 / 158   page filter, no guard filter        (22 higher: the guarded codes whose row still says "range")
//   146 / 160   neither filter                      (the raw status-"range" population)
// The 22 the guard filter removes, named once so they stop being an anonymous difference: AALR ADRI AMII
// ARAB CPME CRST DOMT DTPP EOSB GRCA GSSC HBCO ICID INEG KWIN MMAT MOED MOIN NARE NIPH SCFM UTOP.

export function RangeLine(props:any){return guarded(props.code)||isRemoved(props.code)?null:<LegacyRangeLine {...props}/>;}
