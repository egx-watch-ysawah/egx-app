import React from 'react';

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

const one = (v: number) => (v > 0 ? '+' : '') + v.toFixed(1) + '%';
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

export function periodEnd(period?: string): string {
  const s = String(period || '');
  const m = s.match(/(\d{1,2})\s+([A-Za-z]{3,9})\s+(\d{4})/);
  if (!m) return s;
  const ar = AR_MON[m[2].slice(0, 3).toLowerCase()];
  return ar ? m[1] + ' ' + ar + ' ' + m[3] : m[0];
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
// A REFUSAL ABOUT THE UNIT IS A DIFFERENT REFUSAL from one about a missing line (main, 28 December 2026), and the
// chip says which: a record marks it with unit_refused, or its reason names the unit.
const UNIT_REFUSED_AR = 'الوحدة في القوائم مش مقروءة';
function Refusal({ reason, limb, unitRefused }: { reason?: string; limb: 'roce' | 'fcf'; unitRefused?: boolean }) {
  const ar = arOnly(reason);
  const generic = unitRefused || /وحدة/.test(ar) ? UNIT_REFUSED_AR : MISSING_AR[limb];
  return <span className="cr-refused" data-refused="1" data-unit-refused={unitRefused ? '1' : undefined}>{ar || generic}</span>;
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

function FcfBar({ value, ocf, capex }: { value: number; ocf?: number | null; capex?: number | null }) {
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
      {segs.length ? <div className="cr-seg-nums">{segs.map(p => (
        <small key={p.k} dir="ltr" style={{ flex: '0 0 ' + (p.v / gross * 100).toFixed(2) + '%' }}>{num(p.raw)}</small>
      ))}</div> : null}
      <span className={'cr-zero-lab ' + (neg ? 'cr-zr' : 'cr-zl')}>صفر</span>
    </div>
  );
}


// THE ARROW IS A CONTROL, NOT A DECORATION (Youssef, 28 December 2026): the number shows alone on the face, the arrow
// sits beside it, and pressing it opens that number's three one-line answers - what it means, what it affects, what it
// is compared with. Collapsed by default, nothing else open, and never a paragraph: a paragraph behind a tap is still a
// paragraph. The three lines come from the record's own drawer_notes, tagged per number, so the component invents no
// wording and a number with no notes gets no arrow rather than an empty one.
const LIMB_TAG: Record<string, string> = { roce: 'العائد', roe: 'العائد', fcf: 'التدفق الحر' };
const LINE_PREFIX: [string, string][] = [['معناها', 'means'], ['بتأثر', 'affects'], ['مقارنة', 'compared']];

function threeLines(rec: CapRec, limb: 'roce' | 'roe' | 'fcf'): string[] {
  const raw = (Array.isArray((rec as any).drawer_notes) ? (rec as any).drawer_notes : []).map((x: unknown) => arOnly(x)).filter((x: string) => !!x);
  const tag = LIMB_TAG[limb];
  const mine = raw.filter((n: string) => n.indexOf('(' + tag + ')') >= 0 || (limb === 'fcf' && n.indexOf('(' + tag + ')') >= 0));
  const out: string[] = [];
  for (const [prefix] of LINE_PREFIX) {
    const hit = mine.find((n: string) => n.trim().startsWith(prefix)) || (limb === 'roe' ? raw.find((n: string) => n.trim().startsWith(prefix)) : undefined);
    if (hit) out.push(hit.trim());
  }
  return out.length === 3 ? out : [];
}

// THE THREE ANSWERS ARE ONE LINE EACH (Youssef, 28 December 2026, relayed by main: "three one-line answers", and a
// drawer whose lines run to four is a paragraph he had to tap for). The record can carry drawer_notes_short beside
// drawer_notes: the short set is what the drawer shows, one line each, and the full notes sit behind a second level
// inside it. The component still invents no wording - a stock with no short set shows its full notes as before, which
// is the old behaviour rather than a broken one. On a phone the line has to survive at 12.5px, so the short set is
// written to about fifty characters.
function shortLines(rec: CapRec, limb: 'roce' | 'roe' | 'fcf'): string[] {
  const raw = (Array.isArray((rec as any).drawer_notes_short) ? (rec as any).drawer_notes_short : []).map((x: unknown) => arOnly(x)).filter((x: string) => !!x);
  const tag = LIMB_TAG[limb];
  const mine = raw.filter((n: string) => n.indexOf('(' + tag + ')') >= 0);
  const out: string[] = [];
  for (const [prefix] of LINE_PREFIX) {
    const hit = mine.find((n: string) => n.trim().startsWith(prefix));
    if (hit) out.push(hit.trim());
  }
  return out.length === 3 ? out : [];
}

function Arrow({ rec, limb }: { rec: CapRec; limb: 'roce' | 'roe' | 'fcf' }) {
  const full = threeLines(rec, limb);
  const short = shortLines(rec, limb);
  const lines = short.length === 3 ? short : full;
  if (lines.length !== 3) return null;
  const detail = short.length === 3 && full.length === 3 ? full : [];
  return (
    <details className="cr-arrow" data-arrow={limb}>
      <summary aria-label="اشرحلي"><i className="cr-chev" aria-hidden="true" /></summary>
      <div className="cr-arrow-b">
        {lines.map((l, i) => <p key={i} className="cr-arrow-l">{l}</p>)}
        {detail.length ? (
          <details className="cr-arrow cr-arrow2" data-arrow-detail={limb}>
            <summary aria-label="التفصيل"><span className="cr-arrow2-l">التفصيل</span><i className="cr-chev" aria-hidden="true" /></summary>
            <div className="cr-arrow-b">
              {detail.map((l, i) => <p key={i} className="cr-arrow-l">{l}</p>)}
            </div>
          </details>
        ) : null}
      </div>
    </details>
  );
}


// THE VERDICT: exactly one of three words, always visible, and nothing under it. The record carries the word and the
// reason; the two booleans it may also carry (good / recommend) are how it reached the decision, not what a reader is
// shown - two refusals side by side is not a verdict. (Youssef, 25 December 2026: ادخل / استنى / متدخلش)
// NO PARAGRAPH ON THE FACE (Youssef, 28 December 2026, relayed by main: "nothing else open; no paragraph anywhere").
// The why_ar line under the chip was a paragraph, and it said in one breath what the ROCE arrow says in its three
// lines: the same content, one tap away, where every other number keeps its reasoning. So the chip is the word alone
// and the reason rides on it as a tooltip and an aria-label - present for a reader who wants it, not a paragraph on
// the card. The face keeps one decision per stock, which is what he asked the tab to hold.
const DECISIONS: Record<string, string> = { 'ادخل': 'v-in', 'استنى': 'v-wait', 'متدخلش': 'v-out' };

function VerdictChip({ rec }: { rec: CapRec }) {
  const v: any = (rec as any).verdict || {};
  const word = String(v.decision || '').trim();
  const why = arOnly(v.why_ar);
  if (!DECISIONS[word]) return null;
  return (
    <div className="cr-verdict-wrap" data-verdict={word}>
      <span className={'cr-verdict ' + DECISIONS[word]} title={why || undefined} aria-label={why ? word + ' - ' + why : word}>{word}</span>
    </div>
  );
}

// «إزاي تستفيد»: three parts, and each part prints the file's own words. A part the file does not carry is not
// rendered - the drawer does not fill itself with prose this component made up.
function Why({ rec, period, srcName, barNote }: { rec: CapRec; period: string; srcName: string; barNote: string }) {
  const notes = (Array.isArray((rec as any).drawer_notes_ar) ? (rec as any).drawer_notes_ar : Array.isArray(rec.drawer_notes) ? rec.drawer_notes : [])
    .map((x: unknown) => arOnly(x)).filter((x: string) => !!x);
  const meaning = arOnly(rec.roce?.line) || arOnly((rec.roce as any)?.line_ar) || arOnly(rec.roce?.note);
  const effect = arOnly(rec.fcf?.note) || arOnly((rec.fcf as any)?.note_ar);
  if (!meaning && !effect && !notes.length && !period) return null;
  return (
    <details className="cr-why" data-why="1">
      <summary>إزاي تستفيد</summary>
      <div className="cr-why-b">
        {meaning ? <p><b>معناها:</b> {meaning}</p> : null}
        {barNote ? <p><b>الشريط:</b> {barNote}</p> : null}
        {effect ? <p><b>التدفق:</b> {effect}</p> : null}
        {arOnly((rec.roce as any)?.reason_ar) ? <p><b>سبب رفض العائد:</b> {arOnly((rec.roce as any)?.reason_ar)}</p> : null}
        {arOnly((rec.fcf as any)?.reason_ar) ? <p><b>سبب رفض التدفق:</b> {arOnly((rec.fcf as any)?.reason_ar)}</p> : null}
        {notes.map((n, i) => <p key={i}>{n}</p>)}
        {period ? <p><b>الفترة:</b> منتهية {period}{rec.basis ? ' · ' + rec.basis : ''}</p> : null}
        {unitLabel(rec.unit) ? <p><b>الوحدة:</b> {unitLabel(rec.unit)} في القوائم{srcName ? ' · من ' + srcName : ''}</p> : null}
      </div>
    </details>
  );
}

// The reader's file, once per page load. A missing file, a missing code or a failed read renders nothing: the card
// must not show a field it has no record for.
let _cache: Promise<Record<string, CapRec>> | null = null;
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
  if (!rec || (!rec.roce && !rec.fcf)) return null;
  const unit = typeof rec.unit === 'string' ? rec.unit : '';
  // the captions name the period end date; the header carries the whole period, in Arabic
  const pend = periodEnd(rec.period);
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
  const roceRepro = (r: any): boolean => !!r && typeof r.value === 'number'
    && typeof r.operating_profit === 'number' && typeof r.capital_employed === 'number' && r.capital_employed !== 0
    && Math.abs((r.operating_profit / r.capital_employed) * 100 - r.value) <= 0.06;
  const fcfRepro = (f: any): boolean => !!f && typeof f.value === 'number'
    && typeof f.ocf === 'number' && typeof f.capex === 'number'
    && Math.abs(f.ocf - f.capex - f.value) <= Math.max(0.11, Math.abs(f.value) * 1e-6);
  const NO_WORK_ROCE = 'الرقم ده مش مطبوع: مدخلات حسابه (أرباح التشغيل ورأس المال المستخدم) مش مسجلة في السجل، فمش نقدر نوريه بيتحسب من إيه.';
  const NO_WORK_FCF = 'الرقم ده مش مطبوع: مدخلات حسابه (كاش التشغيل والإنفاق الرأسمالي) مش مسجلة في السجل، فمش نقدر نوريه بيتحسب من إيه.';
  const roceRefused = !!capital && (capital.refused === true || capital.value == null || !roceRepro(capital));
  const roceReason = arOnly((capital as any)?.reason_ar) || arOnly(capital?.reason)
    || (!!capital && capital.refused !== true && capital.value != null && !roceRepro(capital) ? NO_WORK_ROCE : '');
  const fcfReason = arOnly((fcf as any)?.reason_ar) || arOnly((fcf as any)?.reason);
  const fcfRefused = !!fcf && (fcf.refused === true || (typeof fcf.value === 'number' && !fcfRepro(fcf)));
  const fcfPending = !!fcf && (fcf.pending === true || (!fcfRefused && fcf.value == null && !!fcfReason));
  const fcfValue = fcf && !fcfRefused && !fcfPending && typeof fcf.value === 'number' && Number.isFinite(fcf.value) ? fcf.value : null;
  return (
    <section className="cr" data-capital-returns={code} aria-label="العائد على رأس المال المستخدم والتدفق النقدي الحر">
      <VerdictChip rec={rec} />
      {arOnly((rec as any).warning_ar) ? <div className="cr-warn" data-warning="1"><b>تحفظ المراجع:</b> {arOnly((rec as any).warning_ar)}</div> : null}
      {capital ? (
        <div className="cr-row" data-row={capitalLimb}>
          <div className="cr-val">
            {roceRefused ? <Refusal reason={roceReason} limb={capitalLimb} /> : (
              <>
                <Chip bad={typeof capital.value === 'number' && capital.value < 0}><Num>{one(capital.value as number)}</Num></Chip>
                {typeof capital.prior === 'number' && Number.isFinite(capital.prior) ? <Chip muted>قبل <Num>{one(capital.prior)}</Num></Chip> : null}
                {pend ? <small className="cr-cap">الفترة المقارنة: {pend}.</small> : null}
              </>
            )}
            <Arrow rec={rec} limb={capitalLimb} />
          </div>
          <div className="cr-lab">{capitalLabel}</div>
        </div>
      ) : null}
      {fcf ? (
        <div className="cr-row" data-row="fcf">
          <div className="cr-val">
            {fcfRefused ? <Refusal reason={fcfReason} limb="fcf" unitRefused={(fcf as any).unit_refused === true} /> : fcfPending ? <Pending reason={fcfReason} /> : (
              <>
                <Chip bad={fcfValue != null && fcfValue < 0}>
                  <Num>{fcfValue != null ? num(fcfValue) : ''}{unitAr(unit) ? ' ' + unitAr(unit) : ''}</Num>
                </Chip>
                {pend ? <small className="cr-cap">منتهية {pend}.</small> : null}
                <FcfBar value={fcfValue as number} ocf={fcf.ocf} capex={fcf.capex} />
              </>
            )}
            <Arrow rec={rec} limb="fcf" />
          </div>
          <div className="cr-lab">التدفق النقدي الحر</div>
        </div>
      ) : null}
      {/* THE PROSE DRAWER IS GONE (28 December 2026). It was one arrow over a block of paragraphs: the number repeated
          inside its own explanation, the period and the unit as sentences. What replaces it is one arrow per number,
          three one-line answers each, and the number written once on the face. */}
    </section>
  );
}
