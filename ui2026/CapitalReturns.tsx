import React from 'react';
import { Arrow } from './Why';

// العائد على رأس المال المستخدم and التدفق النقدي الحر, drawn from the record the reader's data file carries for one code.
//
// Three rules this file must not soften (main, 28 December 2026):
//   1. a refusal is a decision, not a blank: a dashed chip carrying the reason in words, never a dash and never a zero;
//   2. no unit conversion and no annualising - thousands stay thousands, and the one dollar code says dollars;
//   3. the unit renders on the face, not only in the drawer, and the period end date sits beside both fields,
//      because the periods differ across the list (31 May, 30 June, 30 September).
// A record that carries none of these is not drawn at all: this component never invents a number, a unit or a sentence.
//
// The ROCE row has no bar on purpose: -33.4 against -33.7 is three tenths of a point, and a bar cannot show that.
// The FCF bar's full length is the chip's number, zero is marked at the right edge, and the bar grows leftwards from
// it; each segment carries its own number underneath.

export type RoceRec = {
  value?: number | null;
  prior?: number | null;
  refused?: boolean;
  reason?: string;
  operating_profit?: number | null;
  capital_employed?: number | null;
  line?: string;
  note?: string;
};
export type FcfRec = {
  value?: number | null;
  prior?: number | null;
  ocf?: number | null;
  capex?: number | null;
  refused?: boolean;
  pending?: boolean;
  reason?: string;
  note?: string;
  alt_fcf?: number | null;
  alt_note?: string;
};
export type CapRec = {
  code?: string;
  name?: string;
  roce?: RoceRec;
  fcf?: FcfRec;
  unit?: string;
  period?: string;
  basis?: string;
  language?: string;
  warning?: string;
  note?: string;
  drawer_notes?: string[] | null;
};

// ROCE AND FREE CASH FLOW PILOT (main, 1 January 2027, from Youssef's own question). Two codes and no others: COMI
// carries the free-cash-flow half and its ROCE refusal - a bank, where the ratio is 45%, 37% or 31% by definition, so the
// record refuses a number and the card says why rather than showing a dash - and ACAP carries the ROCE half with a number,
// its period and its basis. Nothing here ranks, percentiles or compares across periods: this population is not on one
// period length, and a position computed across nine-month and three-month records would be a number with no meaning.
export const ROCE_PILOT: Set<string> = new Set(['COMI', 'ACAP']);
// FOUR STATES, EACH SAYING ONE THING (main, 1 January 2027). «مجمع» and «مستقل» are the two bases; «مختلف» is a record
// whose own figures mix them - GRCA averages a consolidated audited opening with a standalone closing, so its return is
// on neither basis; and «مش مسجل» is a record that carries no basis at all. The third state is a correction rather than an
// addition: GRCA's record knew the basis was mixed while this line told the reader it was not recorded, which is the card
// stating something untrue. The words are the ones already on that card - its refusal sentence opens «الأساس مختلف بين
// طرفي المتوسط» - so the line catches up to the vocabulary rather than inventing one.
export const SINGLE_SET_AR = 'قوائم واحدة';
export const SINGLE_SET_NOTE = 'الملف فيه مجموعة واحدة من القوائم، ومفيش عليها وصف في أي مكان: مش مكتوب «مجمعة» ولا «مستقلة» لا على الغلاف، ولا على قائمة المركز المالي، ولا على قائمة التدفقات النقدية، ولا في تقرير المراجع. يعني المستند نفسه ما حددش أساس، وده وصف للمستند مش نقص في سجلنا.';
export function basisAr(b?: string): string {
  const s = String(b || '').trim().toLowerCase();
  if (s === 'consolidated') return 'مجمع';
  if (s === 'standalone') return 'مستقل';
  if (s === 'mixed') return 'مختلف';
  // A SINGLE SET IS ITS OWN STATE (main, 1 January 2027): EHDR and five others file one set of statements and the document
  // never prints المجمعة or المستقلة anywhere - cover, balance sheet, cash flow, auditor's report. The card cannot call that
  // consolidated or standalone, and it is not an absence either: the document is complete and simply makes no distinction.
  if (s === 'single set') return 'قوائم واحدة';
  return '';                                    // an unstated basis prints nothing rather than a guess
}
// An empty note renders as NOTHING - no line, no dash, no sentence that only restates the figure. That is the case that
// will be true for most of the population for weeks, so it is the one the pilot has to get right.
export function pilotNote(s?: string): string { return String(s || '').trim(); }
const txt = (v: unknown): string => (typeof v === 'string' ? v.trim() : '');

let _cache: Promise<Record<string, CapRec>> | null = null;
// A HALF IS ROUNDED AS A DECIMAL, NOT AS A BINARY FLOAT (main, 1 January 2027). 20.15 is stored as 20.149999999999999 and
// (20.15).toFixed(1) prints 20.1, so a value ending in 5 printed one lower than any reader rounding by hand would: MTIE's
// ROCE read 20.1 on the served card while its record says 20.15. The number is rounded from the decimal a reader would
// write, half away from zero, so 20.15 -> 20.2, 0.125 -> 0.13 and -8.795 -> -8.80.
const decRound = (v: number, dp: number) => {
  const p = Math.pow(10, dp);
  const x = Number(v.toFixed(10));
  const r = (x < 0 ? -1 : 1) * Math.round(Math.abs(x) * p + 1e-9) / p;
  return r.toFixed(dp);
};
const one = (v: number) => (v > 0 ? '+' : '') + decRound(v, 1) + '%';
// ONE NUMBER, ONE STRING (main, 28 December 2026): the face and the card's own drawer printed 13.1 beside ١٣٫٠٧,
// two strings for one figure, and the reader was left to do the rounding. A record that says how many decimals its
// ratios carry gets them on the face; every other card keeps the single decimal until the shape is agreed and this
// goes across all of them. The precision rule was already in this file - it just sat on the other formatter.
// the figure keeps the precision the record carries: 91.1 US$ million is not 91
const num = (v: number) => v.toLocaleString('en-US', { maximumFractionDigits: 2 });

// the period end date, from the period string the file carries: «9M to 30 Sep 2026 (FY ends 30 June)» -> 30 Sep 2026
const AR_MON: Record<string, string> = { jan: 'يناير', feb: 'فبراير', mar: 'مارس', apr: 'أبريل', may: 'مايو', jun: 'يونيو', jul: 'يوليو', aug: 'أغسطس', sep: 'سبتمبر', oct: 'أكتوبر', nov: 'نوفمبر', dec: 'ديسمبر' };
const AR_MONTH_FULL: Array<[RegExp, string]> = [
  [/\b(jan|january)\b/gi, 'يناير'], [/\b(feb|february)\b/gi, 'فبراير'], [/\b(mar|march)\b/gi, 'مارس'],
  [/\b(apr|april)\b/gi, 'أبريل'], [/\b(may)\b/gi, 'مايو'], [/\b(jun|june)\b/gi, 'يونيو'],
  [/\b(jul|july)\b/gi, 'يوليو'], [/\b(aug|august)\b/gi, 'أغسطس'], [/\b(sep|sept|september)\b/gi, 'سبتمبر'],
  [/\b(oct|october)\b/gi, 'أكتوبر'], [/\b(nov|november)\b/gi, 'نوفمبر'], [/\b(dec|december)\b/gi, 'ديسمبر'],
];
// The card is Arabic, header included (main, 28 December 2026). period_ar when the record carries it; otherwise the
// record's own period string is read into Arabic - the months by name, «9M»/«12M» as months, and the fiscal-year
// clause - so nothing English is left on the face. An unrecognised shape is returned as it came, not guessed at.
export function periodAr(period?: string, periodArText?: string): string {
  const ar = arOnly(periodArText);
  if (ar) return ar;
  let s = String(period || '').trim();
  if (!s) return '';
  s = s.replace(/^(\d{1,2})\s*M\b/i, (_m, n) => n + ' شهور');
  s = s.replace(/\bFY\s+ends?\b/i, 'السنة المالية تنتهي');
  s = s.replace(/\bto\b/i, 'منتهية');
  for (const [re, name] of AR_MONTH_FULL) s = s.replace(re, name);
  s = s.replace(/\(\s*/g, '(').replace(/\s*\)/g, ')');
  return s.trim();
}

const AR_MONTHS_ORDER = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر'];
// THE END DATE, AND NOTHING WHEN THERE IS NO DATE. It used to return the string it was given when it found no date, so
// an ISO period (2026-09-30) reached the card and printed raw: that is the silent ISO fallback main named on
// 2 January 2027. A bare ISO date is now written out, and a string with no date returns '' so a caller can tell
// "no date" from "a date it could not read".
function endDate(period?: string): string {
  const s = String(period || '').trim();
  const iso = s.match(/^(\d{4})-(\d{2})-(\d{2})$/);
  if (iso) {
    const mon = AR_MONTHS_ORDER[+iso[2] - 1];
    return mon ? String(+iso[3]) + ' ' + mon + ' ' + iso[1] : '';
  }
  const m = s.match(/(\d{1,2})\s+([A-Za-z]{3,9})\s+(\d{4})/);
  if (!m) return '';
  const ar = AR_MON[m[2].slice(0, 3).toLowerCase()];
  return ar ? m[1] + ' ' + ar + ' ' + m[3] : '';
}
export function periodEnd(period?: string): string {
  const s = String(period || '');
  return endDate(s) || s;
}

// THE PERIOD SENTENCE IS BUILT FROM THE RECORD'S FIELDS, NEVER FROM ITS PROSE (main, 2 January 2027). A record that
// holds period_ar must print WHICH period the figure is for, not only the date it ended: «30 سبتمبر 2026» reads as a
// quarter or a half to a reader, and «9 شهور منتهية 30 سبتمبر 2026» does not. The length comes from period_months, else
// from the length token the period string starts with, else the same token on period_ar - never from the sentence a
// reader wrote around it, because a paragraph carries the judgement and its counter-example alike (the lesson of
// basis_of_base, same day). THE DIGITS ARE THE APP'S, NOT THE RECORD'S (main, 2 January 2027): an English period_ar still
// supplies the length and the end date, but every card prints Arabic-Indic figures, because GTWL's «6 شهور» beside
// MFPC's «٩ شهور» reads as a bug and a reader comparing two cards should be comparing periods, not typography.
const MONTH_WORDS: Record<string, number> = { three: 3, six: 6, nine: 9, twelve: 12 };
export function periodMonths(period?: string, months?: unknown, periodArText?: string): number | null {
  if (typeof months === 'number' && months > 0 && months <= 12) return months;
  const head = (x?: string) => String(x || '').trim().toLowerCase().split(/[,;(]/)[0].trim();
  for (const cand of [head(period), head(periodArText)]) {
    if (!cand) continue;
    let m = cand.match(/^(\d{1,2})\s*m\b/);
    if (m) { const n = +m[1]; if (n > 0 && n <= 12) return n; }
    m = cand.match(/^(three|six|nine|twelve)\s+months?\b/);
    if (m) return MONTH_WORDS[m[1]];
    if (/^h[12]\b/.test(cand)) return 6;
    // «financial year ended 30 June 2026» is a full year stated in words, and ACAMD carries exactly that: no length
    // token, so the sentence would have been refused for a record whose period is a year long and says so.
    if (/^(financial|full|whole)\s+year\b/.test(cand) || /^(annual|year)\b/.test(cand)) return 12;
    if (/^q[1-4]\b/.test(cand)) return 3;
    if (/^fy\b/.test(cand)) return 12;
  }
  return null;
}
const AR_DIGITS = '٠١٢٣٤٥٦٧٨٩';
const toArDigits = (s: string) => s.replace(/[0-9]/g, d => AR_DIGITS[+d]);
export function periodSentence(rec: any): string {
  const period = typeof rec?.period === 'string' ? rec.period : '';
  const pa = typeof rec?.period_ar === 'string' ? rec.period_ar : '';
  const months = periodMonths(period, rec?.period_months, pa);
  const end = endDate(period) || endDate(pa);
  if (!months || !end) return '';
  return toArDigits(String(months)) + ' شهور منتهية ' + toArDigits(end);
}

// The digits are an isolated left-to-right run inside an Arabic line: without the isolate, «+9.3%» printed as
// «9.3+ %» on the prior chip (main, 28 December 2026, seen in the ADCI render), and every negative and every
// percentage in the app is one Arabic word away from the same fault.
function Num({ children }: { children: React.ReactNode }) {
  return <bdi dir="ltr" style={{ unicodeBidi: 'isolate' }}>{children}</bdi>;
}

function Chip({ children, muted, bad }: { children: React.ReactNode; muted?: boolean; bad?: boolean }) {
  return <span className={'cr-chip' + (muted ? ' cr-muted' : '') + (bad ? ' cr-bad' : '')}>{children}</span>;
}

// THE CARD IS ARABIC. A field renders only when its text is Arabic; an English reason or note is not printed on an
// Arabic card, and nothing is machine-translated here (main, 28 December 2026). The reader adds the *_ar fields.
const ARABIC = /[\u0600-\u06FF]/;
const arOnly = (v: unknown): string => (typeof v === 'string' && ARABIC.test(v) ? v : '');

// A refusal prints the reason it was refused. A refusal with no reason still says it is a refusal: it never falls
// back to a number and it never renders as a dash.
// A REFUSED LIMB IS NEVER NOTHING (main, 28 December 2026): a card with a field missing and no explanation is the
// fault the standing rule names. The record's Arabic reason when it has one; otherwise the sentence that says what is
// missing, in Arabic, on the face. The specific reason, when it is Arabic, also goes in the drawer.
const MISSING_AR: Record<'roce' | 'fcf', string> = {
  roce: 'القوائم مش بتطبع سطر ربح التشغيل',
  fcf: 'صفحة التدفق النقدي مش مقروءة',
};
// TWO DIFFERENT STATES PRINTED THE SAME SENTENCE (main, 1 January 2027). fcfRepro refuses a figure that does not
// reproduce from its own components - the right test, it is what stops a figure being carried without the arithmetic
// behind it - but a record with the figure and no ocf/capex printed «صفحة التدفق النقدي مش مقروءة», which says the page
// was never read when the page was read and the two lines the figure is built from were not recorded. Seven records
// carried that false sentence: AXPH, BIOC, CAED, CCRS, CFGH, ELEC, ETEL. A failed reproduction now says what happened.
const FCF_UNVERIFIED_AR = 'التدفق النقدي الحر محسوب في السجل، بس السطرين اللي بيتبنى منهم — التشغيل والاستثمار — مش مسجلين، فمش بنعرضه.';
// A REFUSAL ABOUT THE UNIT IS A DIFFERENT REFUSAL from one about a missing line (main, 28 December 2026), and the
// chip says which: a record marks it with unit_refused, or its reason names the unit.
const UNIT_REFUSED_AR = 'الوحدة في القوائم مش مقروءة';
// A CASH AMOUNT WITHOUT ITS SCALE IS A LIE TOLD WITH FULL CONFIDENCE (main, 1 January 2027). Nine records carry no unit
// at all, three of them with a free-cash-flow figure, and unitAr returns '' for those, so the number printed bare: AMES
// at -669,945 reads the same as a code whose statement is in thousands. The scale is not inferable from the size of the
// figure - that inference is the thousand-fold error - so a record whose scale was never established prints this
// instead of the number, until the read that establishes it lands.
const SCALE_UNSET_AR = 'المقياس غير مثبت';
function Refusal({ reason, limb, unitRefused }: { reason?: string; limb: 'roce' | 'fcf'; unitRefused?: boolean }) {
  const ar = arOnly(reason);
  const generic = unitRefused || /وحدة/.test(ar) ? UNIT_REFUSED_AR : MISSING_AR[limb];
  return <span className="cr-refused" data-refused="1" data-refused-limb={limb} data-unit-refused={unitRefused ? '1' : undefined}>{ar || generic}</span>;
}

// «thousands EGP» and «US$ million» are not pounds and must be on the face; plain EGP is not, so the card stays quiet.
export function unitLabel(unit?: string): string {
  const u = String(unit || '').trim();
  if (!u) return '';
  // A BARE EGP IS POUNDS AND MUST SHOW (main, 28 December 2026). It used to print nothing, on the reasoning that
  // pounds are the default; the effect was ADCI's free cash flow reading «-91,813,773» with no unit and no scale on a
  // card whose own band line underneath says «جنيه (EGP)». A nine-digit number with no unit is worse than no number.
  if (/^egp$/i.test(u)) return 'جنيه';
  return u;
}
// THE FACE IS ARABIC, THE UNIT INCLUDED (main, 28 December 2026): «US$ million» and «thousands EGP» are Latin strings on
// an Arabic card. The drawer keeps the statement's own wording, because that is what a reader checking the PDF needs.
export function unitAr(unit?: string): string {
  const u = unitLabel(unit);
  if (!u) return '';
  if (/^us\$?\s*millions?$/i.test(u) || /^usd\s*millions?$/i.test(u)) return 'مليون دولار';
  if (/^thousands?\s*egp$/i.test(u)) return 'بالآلاف جنيه';
  if (/^millions?\s*egp$/i.test(u)) return 'بالملايين جنيه';
  if (/^us\$?$|^usd$/i.test(u)) return 'دولار';
  return u;                                   // an unmapped unit is printed as it came rather than guessed at
}

// A NULL WITH A REASON AND NO FLAG IS PENDING, NOT A BLANK (main, 28 December 2026). ETRS and EGSA both arrived as
// {value: null, reason_ar: '...'} with neither `refused` nor `pending` set, and the chip printed an empty string: the
// reason sat in the drawer and the face showed a gap where a figure belongs. Pending is what a null means here - the
// limb is not computed yet - while a refusal stays what the file says it is, because that is a reader withdrawing a
// figure it had. The reason, when the record carries one, is what the face prints.
function Pending({ reason }: { reason?: string }) {
  return <span className="cr-refused" data-pending="1">لسه مقروءش: {reason || 'السطور اللي بيحتاجها مش متقروءة من القوائم'}</span>;
}

function FcfBar({ value, ocf, capex, unit }: { value: number; ocf?: number | null; capex?: number | null; unit?: string }) {
  const hasOcf = typeof ocf === 'number' && Number.isFinite(ocf);
  const hasCapex = typeof capex === 'number' && Number.isFinite(capex);
  const gross = (hasOcf ? Math.abs(Number(ocf)) : 0) + (hasCapex ? Math.abs(Number(capex)) : 0);
  if (!(gross > 0)) return null;
  // ONE MEANING (main, 28 December 2026): the bar is the two limbs laid end to end from zero, so its full length is
  // their sum - the gross - and the caption says so. Zero sits at the end the net grows away from: on the right when
  // the free cash flow is negative (every limb an outflow, the AMPI case), on the left when it is positive (the ORAS
  // case, where operating cash comes in and capital spending goes out). The net is stated in the caption, not drawn
  // as the length, because the length is the composition.
  const neg = value < 0;
  // v is the length, raw is the figure as the record carries it: the operating line keeps its sign, capital spending is
  // printed as the positive amount it is spent in.
  const parts: Array<{ k: string; v: number; raw: number }> = [];
  if (hasOcf) parts.push({ k: 'ocf', v: Math.abs(Number(ocf)), raw: Number(ocf) });
  if (hasCapex) parts.push({ k: 'capex', v: Math.abs(Number(capex)), raw: Math.abs(Number(capex)) });
  const segs = neg ? parts : parts.slice().reverse();
  return (
    <div className="cr-bar" data-fcf-bar="1" data-zero={neg ? 'right' : 'left'}>
      <div className={'cr-track' + (neg ? ' cr-neg' : ' cr-pos')}>
        {segs.map(p => (
          <span key={p.k} className={'cr-seg cr-seg-' + p.k} style={{ flex: '0 0 ' + (p.v / gross * 100).toFixed(2) + '%' }} data-seg={p.k} />
        ))}
        <span className="cr-zero" aria-hidden="true" />
      </div>
      {/* NO FIGURE WITHOUT THE WORD THAT SAYS WHAT IT IS (main, 31 December 2026). The bar printed the record's own
          fcf.ocf and fcf.capex figures under it - ADCI's read 35,230,607 and -56,583,215 when this was written, and
          they move with the record - with nothing naming them, so a reader who is not a specialist could not tell the
          operating flow from the capital spending - which is the whole point of drawing the two limbs separately. The
          words are the ones the bar's own caption already uses, so nothing new enters the card's vocabulary. */}
      {segs.length ? <div className="cr-seg-nums">{segs.map(p => (
        <small key={p.k} dir="ltr" style={{ flex: '0 0 ' + (p.v / gross * 100).toFixed(2) + '%' }}>
          <i className="cr-seg-lab" style={{ display: 'block', fontStyle: 'normal', direction: 'rtl', color: '#b4bac4', fontSize: 11 }}>{p.k === 'ocf' ? 'التشغيل' : 'الصرف الرأسمالي'}</i>
          {num(p.raw)}{unitAr(unit) ? ' ' + unitAr(unit) : ''}
        </small>
      ))}</div> : null}
      <span className={'cr-zero-lab ' + (neg ? 'cr-zr' : 'cr-zl')}>صفر</span>
    </div>
  );
}


// The arrow lives in ui2026/Why.tsx now: one implementation, every card mounts it.

// THE VERDICT: exactly one of three words, always visible, and nothing under it. The record carries the word and the
// reason; the two booleans it may also carry (good / recommend) are how it reached the decision, not what a reader is
// shown - two refusals side by side is not a verdict. (Youssef, 25 December 2026: ادخل / استنى / متدخلش)
// NO PARAGRAPH ON THE FACE (Youssef, 28 December 2026, relayed by main: "nothing else open; no paragraph anywhere").
// The why_ar line under the chip was a paragraph, and it said in one breath what the ROCE arrow says in its three
// lines: the same content, one tap away, where every other number keeps its reasoning. So the chip is the word alone
// and the reason rides on it as a tooltip and an aria-label - present for a reader who wants it, not a paragraph on
// the card. The face keeps one decision per stock, which is what he asked the tab to hold.
const DECISIONS: Record<string, string> = { 'ادخل': 'v-in', 'استنى': 'v-wait', 'متدخلش': 'v-out' };

// THE WORD IS DERIVED, NOT TYPED (main, 31 December 2026). The rule was already in the record, verbatim in
// verdict_rule_ar on three of them, and nobody had run it - a rule a face obeys only when someone remembers to. So the
// chip reads fairvalue/verdicts.json, which scripts/verdict_rule.py writes by applying that rule to every record, and
// falls back to a word stored on the record only where the record marks it typed (`verdict.typed`), because replacing a
// judgement with a refusal would be one unbacked claim swapped for another. A record whose stored word the rule does not
// produce, and which is not marked typed, fails scripts/verdict_rule.py --check rather than publishing.
let _vcache: Promise<any> | null = null;
function loadVerdicts(): Promise<any> {
  if (!_vcache) _vcache = fetch('fairvalue/verdicts.json', { cache: 'no-store' }).then(r => (r.ok ? r.json() : null)).catch(() => null);
  return _vcache;
}
function useVerdicts(): any {
  const [d, setD] = React.useState<any>(null);
  React.useEffect(() => { let on = true; loadVerdicts().then(x => { if (on) setD(x); }).catch(() => {}); return () => { on = false; }; }, []);
  return d;
}

function VerdictChip({ rec, code }: { rec: CapRec; code?: string }) {
  const d = useVerdicts();
  // ONE SOURCE OF TRUTH FOR THE WORD (main, 1 January 2027). The chip used to fall back to rec.verdict, the record's own
  // block, which is written once by hand and never regenerated: TALM's block still says the quality passed at a
  // nine-month bar of 11.25% while verdicts.json, which the gate reads, says 14.47 against 15.00. A chip whose title
  // contradicts the file the gate reads is the same fault as a gate that reads a different file from the chip. The word
  // and its reason now come from verdicts.json alone; the record's block is not read here at all.
  // A CHIP THAT IS ABSENT FOR A MOMENT IS NOT A CHIP THAT IS WRONG (main, 1 January 2027): until verdicts.json has loaded
  // this renders nothing, and that is the trade. If it ever stops being brief the fix is a loading state, never a
  // fallback to the record's block - a fallback is what put the second source of truth here in the first place.
  const derived = code && d && d.words ? String(d.words[code] || '') : '';
  const word = derived;
  const why = derived && d && d.why_ar ? arOnly(d.why_ar[code as string]) : '';
  if (!DECISIONS[word]) return null;
  return (
    <div className="cr-verdict-wrap" data-verdict={word} data-derived={derived ? '1' : '0'}>
      <span className={'cr-verdict ' + DECISIONS[word]} title={why || undefined} aria-label={why ? word + ' - ' + why : word}>{word}</span>
    </div>
  );
}

// «إزاي تستفيد»: three parts, and each part prints the file's own words. A part the file does not carry is not
// rendered - the drawer does not fill itself with prose this component made up.
// The local Why() that held the unit line and the bar explanation is deleted (1 January 2027): nothing rendered it
// after the arrow moved to ui2026/Why.tsx, so its two lines moved there rather than staying here unread.
// THE LOADER THE DRAWER CALLS, RESTORED (1 January 2027, live outage). This was deleted as a "dead local Why()" in
// dd32da648 and it was not dead: useCapitalReturns calls it on every card mount, and without it every stock page threw
// ReferenceError: loadAll is not defined inside a React render, so the tree was torn down and the page came up blank on
// the live site. Deleting a function and leaving its caller is a build that succeeds and a page that does not render.
function loadAll(): Promise<Record<string, CapRec>> {
  if (!_cache) {
    _cache = fetch('fairvalue/capital_returns.json', { cache: 'no-store' })
      .then(r => (r.ok ? r.json() : {}))
      .then((j: any) => (j && typeof j === 'object' && j.rows && typeof j.rows === 'object' ? j.rows : (j || {})))
      .catch(() => ({}));
  }
  return _cache;
}
export function useCapitalReturns(code: string): CapRec | null {
  const [rec, setRec] = React.useState<CapRec | null>(null);
  React.useEffect(() => {
    let on = true;
    if (!code) return;
    loadAll().then(all => { if (on) setRec((all && all[code]) || null); }).catch(() => {});
    return () => { on = false; };
  }, [code]);
  return rec;
}

export function CapitalReturns({ code, rec }: { code: string; rec: CapRec | null | undefined }) {
  // THE MOUNT READ TWO OF THE THREE LIMBS (29 December 2026). A record whose capital return is `roe` - the banks - and
  // which carries no `fcf` satisfied neither test, so the whole card vanished: SAUD printed nothing on the live site
  // while its record held 17.91 on average equity with the statement named. The guard now asks for any of the three.
  if (!rec || (!rec.roce && !(rec as any).roe && !rec.fcf)) return null;
  const unit = typeof rec.unit === 'string' ? rec.unit : '';
  // the captions name the period end date; the header carries the whole period, in Arabic
  const pend = periodEnd(rec.period);
  // the whole period in Arabic where the record can produce it; the end date alone where it cannot (and the gate's
  // test_period_sentence makes that a red rather than something a reader has to notice)
  const pSentence = periodSentence(rec);
  // the bar's explanation lives in the drawer, not on the face: the drawing carries the numbers, the zero end says
  // where zero is, and the sentence that used to sit under it is here (main, 28 December 2026)
  const barNote = (() => {
    const f = rec.fcf;
    if (!f || typeof f.value !== 'number' || typeof f.ocf !== 'number' || typeof f.capex !== 'number') return '';
    const neg = f.value < 0;
    return 'الشريط بيحط التشغيل والصرف الرأسمالي جنب بعض من الصفر، فطوله كله مجموعهما، والصافي هو اللي في الشريحة فوقه. الصفر على ' + (neg ? 'اليمين' : 'الشمال') + ' لأن الصافي ' + (neg ? 'سالب' : 'موجب') + '.';
  })();
  const srcName = (() => { const p = String((rec as any).source || ''); const b = p.split('/').filter(Boolean).pop() || ''; return b; })();
  const roce = rec.roce;
  // THE LABEL FOLLOWS THE RECORD, NOT THE OTHER WAY ROUND: a record carrying `roe` is a company whose capital return is
  // measured on equity, and it must never print an ROE number under a ROCE label. (main, 28 December 2026)
  const roe = (rec as any).roe;
  const capital = roe && typeof roe.value === 'number' ? roe : roce;
  const capitalLimb: 'roce' | 'roe' = roe && typeof roe.value === 'number' ? 'roe' : 'roce';
  const capitalLabel = capitalLimb === 'roe' ? 'العائد على حقوق الملكية' : 'العائد على رأس المال المستخدم';
  const fcf = rec.fcf;
  // PUBLISH ONLY WHAT REPRODUCES (main, 28 December 2026). A value whose own arithmetic is not in the record does
  // not print as a figure: it prints the refusal chip with the reason, because a number nobody can show the working
  // for is the thing this page is not allowed to say. The tolerance is rounding, not slack: a tenth of a point for
  // the ratio, and the unit's own precision for the difference.
  // THE NUMERATOR HAS TWO NAMES. The card's contract called it operating_profit; the records pod10 writes call it
  // numerator and say what it is in numerator_ar. Reading only the old name refused a record that carried the number.
  const roceNum = (r: any): number | null => typeof r?.operating_profit === 'number' ? r.operating_profit
    : typeof r?.numerator === 'number' ? r.numerator : null;
  const priorOffFace = (rec as any).prior_off_face === true;
  // A PRIOR CHIP IS ONLY A COMPARISON IF THERE IS A PRIOR FIGURE TO PUT IN IT
  const priorShown = !priorOffFace && typeof (capital as any)?.prior === 'number' && Number.isFinite((capital as any)?.prior);
  // A RATIO THAT PRINTS AS ZERO WHILE IT IS NOT ZERO IS A DISPLAY THAT LIES BY ROUNDING (main, 1 January 2027). The default was
  // one decimal, so a ROCE of 0.04% printed «+0.0%» on a card whose whole job is to say whether a company earns anything on its
  // capital - and nobody checks a zero. The default is now two decimals for the ratio: a record may raise it, and a record that
  // states nothing gets the precision that cannot print a real value as nothing. The face and the drawer read the same field.
  const dp = Math.max(2, Number((rec as any).ratio_precision) || 0);
  const pct = (v: number) => (v > 0 ? '+' : '') + decRound(v, dp) + '%';
  // THE DENOMINATOR HAS THREE NAMES, and the record is the authority on which one it used: capital_employed on the old
  // records, base on the reader's batches, average_equity where the return is measured on the average of the opening and
  // closing equity. Reading only the first name refused 31 records that carry the number and its work under a name this
  // file did not know. Nothing is estimated: a record with none of the three still refuses.
  const roceBase = (r: any): number | null =>
    typeof r?.base === 'number' && r.base !== 0 ? r.base
    : typeof r?.capital_employed === 'number' && r.capital_employed !== 0 ? r.capital_employed
    : typeof r?.average_equity === 'number' && r.average_equity !== 0 ? r.average_equity
    : null;
  const roceRepro = (r: any): boolean => { const n = roceNum(r); const d = roceBase(r); return !!r && typeof r.value === 'number'
    && n !== null && d !== null
    && Math.abs((n / d) * 100 - r.value) <= 0.06; };
  // CAPEX HAS TWO SIGNS IN THE RECORDS (29 December 2026). The old records carry it as the positive amount spent and
  // the value is ocf - capex; pod10's batches carry it negative, as the cash that left, and the value is ocf + capex.
  // Reading only the first convention refused ADCI's free cash flow on the live site - the figure was right and the
  // arithmetic that proves it was the other one. Both are accepted, and only the one that reproduces the value passes.
  // THE FIGURE HAS TWO SHAPES AND THE ROW READ ONE (1 January 2027). Most records carry fcf.value as the number; ABUK's
  // carries an object holding ocf, capex and the figure under .value. The row required a number, so ABUK printed «جنيه»
  // with nothing beside it - a currency label on a card with no amount, which reads as a broken row rather than as a
  // missing figure. A unit is only ever printed beside a figure; no figure means a named absence.
  const fcfFig = (f: any): number | null => {
    if (!f) return null;
    if (typeof f.value === 'number' && Number.isFinite(f.value)) return f.value;
    const v = f.value;
    if (v && typeof v === 'object' && typeof v.value === 'number' && Number.isFinite(v.value)) return v.value;
    return null;
  };
  const fcfPart = (f: any, k: 'ocf' | 'capex'): number | null => {
    if (!f) return null;
    if (typeof f[k] === 'number') return f[k];
    const v = f.value;
    return v && typeof v === 'object' && typeof v[k] === 'number' ? v[k] : null;
  };
  const fcfRepro = (f: any): boolean => { const fig = fcfFig(f), o = fcfPart(f, 'ocf'), c = fcfPart(f, 'capex');
    return !!f && fig !== null && o !== null && c !== null
      && (Math.abs(o - c - fig) <= Math.max(0.11, Math.abs(fig) * 1e-6)
          || Math.abs(o + c - fig) <= Math.max(0.11, Math.abs(fig) * 1e-6)); };
  const NO_WORK_ROCE = 'الرقم ده مش مطبوع: مدخلات حسابه (أرباح التشغيل ورأس المال المستخدم) مش مسجلة في السجل، فمش نقدر نوريه بيتحسب من إيه.';
  const NO_WORK_FCF = 'الرقم ده مش مطبوع: مدخلات حسابه (كاش التشغيل والإنفاق الرأسمالي) مش مسجلة في السجل، فمش نقدر نوريه بيتحسب من إيه.';
  // HELD IS A STATE OF THE RECORD, NOT A VALUE (main, 28 December 2026): QNBE's ROE is sound but the assets read beside
  // it cannot be defended, so its card must not print. The status travels with the record; the card reads it.
  const heldStatus = String((rec as any).status || '') === 'held_assets_unverified';
  const roceRefused = heldStatus || (!!capital && (capital.refused === true || capital.value == null || !roceRepro(capital)));
  const roceReason = heldStatus ? (arOnly((rec as any).hold_ar) || 'الأرقام محجوزة لحد ما الفرق يتفسّر على الصفحة')
    : arOnly((capital as any)?.reason_ar) || arOnly(capital?.reason)
    || (!!capital && capital.refused !== true && capital.value != null && !roceRepro(capital) ? NO_WORK_ROCE : '');
  const fcfReason = arOnly((fcf as any)?.reason_ar) || arOnly((fcf as any)?.reason);
  const fcfRefused = !!fcf && (fcf.refused === true || (fcfFig(fcf) !== null && !fcfRepro(fcf)));
  // NO FIGURE IN EITHER SHAPE IS A NAMED ABSENCE, NOT A BARE UNIT: the row prints which answer is missing, in the same
  // voice as the arrows, rather than a currency label with nothing beside it.
  const FCF_NO_FIGURE = 'السجل مابيحملش رقم التدفق الحر، فمفيش رقم يتحط جنب الوحدة';
  const fcfAbsent = !!fcf && !fcfRefused && fcf.pending !== true && fcfFig(fcf) === null && !fcfReason;
  const fcfPending = !!fcf && (fcf.pending === true || (!fcfRefused && fcfFig(fcf) === null && !!fcfReason));
  const fcfValue = fcf && !fcfRefused && !fcfPending && !fcfAbsent ? fcfFig(fcf) : null;
  return (
    <section className="cr" data-capital-returns={code} aria-label="العائد على رأس المال المستخدم والتدفق النقدي الحر">
      <VerdictChip rec={rec} code={code} />
      {arOnly((rec as any).warning_ar) ? <div className="cr-warn" data-warning="1"><b>تحفظ المراجع:</b> {arOnly((rec as any).warning_ar)}</div> : null}
      {capital ? (
        <div className={'cr-row' + (roceRefused ? ' cr-refused-row' : '')} data-row={capitalLimb}>
          {/* THE FACE IS THE SAME ON EVERY CARD (Youssef, 28 December 2026, through main: «ماشي طبق ع الباقي»). Label
              first, its figure after it, the arrow on the same line in a fixed last column so the arrows line up. No
              words and no numbers change here: a card that carries a prior keeps its prior chip, and only a record that
              says prior_off_face renders without it (ADCI, on his word). */}
          <div className="cr-lab">{capitalLabel}</div>
          <div className="cr-val">
            {roceRefused ? <Refusal reason={roceReason} limb={capitalLimb} /> : (
              <>
                <Chip bad={typeof capital.value === 'number' && capital.value < 0}><Num>{pct(capital.value as number)}</Num></Chip>
                {priorShown ? <Chip muted>قبل <Num>{pct((capital as any).prior as number)}</Num></Chip> : null}
                {/* ONE WORD BESIDE THE RATIO, BECAUSE TWO RATIOS ON DIFFERENT BASES ARE NOT COMPARABLE (main, 2 January
                    2027): a record whose capital employed is the average of the opening and the closing and one whose
                    base is the closing alone print the same way, and a reader comparing 53.1 with 22.51 has no way to
                    know. The rule for which is mechanical - average where the comparative column is the period's
                    opening, closing where it is not - and the word is the whole of what a reader needs. No word when the
                    record names no basis: an invented label is worse than the silence it replaces. */}
                {(() => {
                  const b = String(((rec as any).roce || {}).basis_of_base || '').toLowerCase();
                  const w = /average|متوسط/.test(b) ? 'متوسط' : /closing|ختام/.test(b) ? 'ختامي' : '';
                  return w ? <span className="cr-chip cr-muted" data-basis-of-base={w}>{w}</span> : null;
                })()}
              </>
            )}
          </div>
          {/* The arrow is a child of the ROW so an open drawer takes a full line and pushes the page down. */}
          {roceRefused ? null : <Arrow rec={rec} limb={capitalLimb} code={code} />}
          {/* A SENTENCE THAT ASSERTS A COMPARISON (main, 29 December 2026, from a pixel read of ADCI). This printed
              «الفترة المقارنة: 30 سبتمبر 2026» whenever a period existed, so on a record whose prior is null it named the
              current period as its own comparison and a reader saw a comparison that does not exist. It states the period
              now, and then the absence itself - «مفيش رقم قبل معروض، فمفيش مقارنة» - because a reader does not know what a
              record is and the phrase made a plain absence sound like an internal excuse (main, 29 December 2026). */}
          {!roceRefused && (pSentence || pend) ? <small className="cr-cap" data-period-line={pSentence ? 'sentence' : 'end'}>الفترة: {pSentence || pend}.{priorShown ? ''
            : priorOffFace ? ' مفيش رقم قبل معروض، فمفيش مقارنة.' : ' مفيش رقم قبل مسجل، فمفيش مقارنة.'}</small> : null}
          {ROCE_PILOT.has(String(code || '')) && pilotNote((rec as any).roce_note) ? <small className="cr-cap" data-pilot-note="roce">{pilotNote((rec as any).roce_note)}</small> : null}
          {/* THE BASIS LINE IS ON EVERY CARD (main, 1 January 2027): 100 records carry a basis and 56 do not, and a card
              whose record carries none says so in the same place and the same voice rather than going quiet. A reader
              comparing two cards has to be able to tell «standalone» from «we do not know» without opening anything -
              the same rule as the missing-inputs sentence on the free-cash-flow row, one field over.
              A READER IS NEVER SENT TO A RECORD THEY CANNOT OPEN (main, 1 January 2027): the absence sentence says
              the basis is not recorded, not where it is not recorded. «الأساس مش مسجل.» is the third member of the
              family beside «الأساس: مجمع.» and «الأساس: مستقل.», and it is why the line does not name the register. */}
          <small className="cr-cap" data-basis={basisAr((rec as any).basis) ? 'stated' : 'not-recorded'}>
            {basisAr((rec as any).basis) ? 'الأساس: ' + basisAr((rec as any).basis) + '.' : 'الأساس مش مسجل.'}
          </small>
          {/* THE CHIP IS SHORT BECAUSE A CHIP HAS TO BE, SO ITS EXPANSION CARRIES THE FACT (main, 1 January 2027).
              «قوائم واحدة» cannot fit the reason, and every shorter word either collides with the unrecorded state or
              reads as one statement rather than one set. A reader who opens this must come away knowing the filing does
              not say - not that we could not find out - so the sentence names the four places it was looked for and ends
              by saying this is a property of the document. It opens the way the card's other explanations open: the same
              details/summary with the same chevron, in the drawer body, not a title attribute, because he reads on a phone. */}
          {basisAr((rec as any).basis) === SINGLE_SET_AR ? (
            <details className="cr-arrow" data-arrow="basis" data-drawer-basis-state="single set">
              <summary aria-label="اشرحلي"><i className="cr-chev" aria-hidden="true" /></summary>
              <div className="cr-arrow-b">
                <p data-drawer-basis="1">{SINGLE_SET_NOTE}</p>
              </div>
            </details>
          ) : null}
        </div>
      ) : null}
      {fcf ? (
        <div className={'cr-row' + (fcfRefused || fcfPending || fcfAbsent ? ' cr-refused-row' : '')} data-row="fcf">
          <div className="cr-lab">التدفق النقدي الحر</div>
          <div className="cr-val">
            {fcfRefused ? <Refusal reason={fcfReason || (fcfFig(fcf) !== null && !fcfRepro(fcf) ? FCF_UNVERIFIED_AR : '')} limb="fcf" unitRefused={(fcf as any).unit_refused === true} /> : fcfAbsent ? <Pending reason={FCF_NO_FIGURE} /> : fcfPending ? <Pending reason={fcfReason} /> : (
              unitAr(unit) ? (
                <Chip bad={fcfValue != null && fcfValue < 0}>
                  <Num>{fcfValue != null ? num(fcfValue) : ''} {unitAr(unit)}</Num>
                </Chip>
              ) : (
                <span className="cr-refused" data-unit-unset="1">{SCALE_UNSET_AR}</span>
              )
            )}
          </div>
          {fcfRefused || fcfPending || fcfAbsent ? null : <Arrow rec={rec} limb="fcf" barNote={barNote} code={code} />}
          {fcfRefused || fcfPending ? null : (pend ? <small className="cr-cap">منتهية {pend}.</small> : null)}
          {ROCE_PILOT.has(String(code || '')) && pilotNote((rec as any).fcf_note) ? <small className="cr-cap" data-pilot-note="fcf">{pilotNote((rec as any).fcf_note)}</small> : null}
          {fcfRefused || fcfPending || fcfAbsent || !unitAr(unit) ? null : <FcfBar value={fcfValue as number} ocf={fcfPart(fcf,'ocf') as number} capex={fcfPart(fcf,'capex') as number} unit={unit} />}
        </div>
      ) : null}
      {/* THE PROSE DRAWER IS GONE (28 December 2026). It was one arrow over a block of paragraphs: the number repeated
          inside its own explanation, the period and the unit as sentences. What replaces it is one arrow per number,
          three one-line answers each, and the number written once on the face. */}
    </section>
  );
}
