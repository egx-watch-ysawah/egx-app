// THE THREE ANSWERS, BUILT FROM THE RECORD RATHER THAN AUTHORED PER CARD (main, 1 January 2027).
//
// THE MEASUREMENT THIS ANSWERS. On the served build at 02:18 EET on 1 January 2027, 1 of 226 ready codes carried a
// `why` object (ADCI) and 225 were NOT_OPTED. The arrow is not miswired: ui2026/Why.tsx reads rec.why and mounts when
// it is there. What was missing was the words, and 225 sets of them is not a sweep anybody finishes.
//
// THE SHAPE OF THE JOB. The arrow asks three questions of every number: what it means, what moved it, what it is
// compared to. Two of those are facts the record already carries - the period and the figure, and the threshold or the
// prior - and the first is a definition of the metric, which is the same sentence for every card that prints it. So
// the answer is a template over the record, not 225 hand-written sets: this file is that template.
//
// A MISSING ANSWER IS NAMED, NEVER BORROWED (main, 1 January 2027). Where the record cannot supply an answer, the line
// says which answer is missing and why. A blank arrow hides a gap; a sentence borrowed from another number is a gap
// wearing a sentence, which is worse. So every limb this file builds has exactly three lines, and a line that cannot be
// built is a named absence rather than an omission.
//
// THE WORDS. The definition of each metric is written once, here, and every figure in the other two answers comes from
// the record's own fields. No sentence in this file names a stock, a date or a number that the record does not carry.

export type WhyLines = { short: string[]; full: string[] };

const ar = (v: unknown): string => (typeof v === 'string' && /[\u0600-\u06FF]/.test(v) ? v : '');

// Arabic-Indic digits are what the rest of the card prints; a Latin figure here would be the only one on the page.
const num = (n: unknown, dp = 0): string => {
  const v = typeof n === 'number' && isFinite(n) ? n : null;
  return v === null ? '' : v.toLocaleString('ar-EG', { minimumFractionDigits: dp, maximumFractionDigits: dp });
};
const mln = (n: unknown): string => {
  const v = typeof n === 'number' && isFinite(n) ? n : null;
  return v === null ? '' : (v / 1e6).toLocaleString('ar-EG', { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + ' مليون';
};

// THE THREE DEFINITIONS, WRITTEN ONCE. Each is the answer to «معناها» for that metric, and it is the same sentence on
// every card that prints the metric: that is what makes it a definition rather than a description of one stock.
export const DEFINITION: Record<string, string> = {
  roce: 'الربح التشغيلي على الأصول ناقص الالتزامات المتداولة',
  fcf: 'التدفق التشغيلي ناقص الإنفاق الرأسمالي',
  price: 'سعر الإقفال مقابل النطاق المبني على مضاعفات الأقران',
};

const missing = (limb: string, answer: string, why: string): string =>
  answer + ' (' + limb + '): ' + why;

function roceLines(rec: any): WhyLines {
  const r = rec && rec.roce;
  const val = r && typeof r.value === 'number' ? r.value : null;
  const period = ar(rec && rec.period_ar) || ar(rec && rec.period) || '';
  const thr = ar(rec && rec.verdict && rec.verdict.bar_ar) || '';
  const prior = r && r.prior && typeof r.prior.value === 'number' ? r.prior.value : null;
  const short = [
    'معناها (العائد): ' + DEFINITION.roce,
    val === null ? missing('العائد', 'بتأثر', 'السجل مابيحملش رقم العائد') : 'بتأثر (العائد): ' + num(val, 2) + '٪ في ' + (period || 'فترة مش مذكورة'),
    thr ? 'مقارنة (العائد): ' + thr : (prior !== null ? 'مقارنة (العائد): الفترة السابقة ' + num(prior, 2) + '٪' : missing('العائد', 'مقارنة', 'مفيش عتبة ولا فترة سابقة في السجل')),
  ];
  return { short, full: short.slice() };
}

function fcfLines(rec: any): WhyLines {
  const f = rec && rec.fcf;
  const val = f && typeof f.value === 'number' ? f.value : null;
  const ocf = f && typeof f.ocf === 'number' ? f.ocf : null;
  const capex = f && typeof f.capex === 'number' ? f.capex : null;
  const period = ar(rec && rec.period_ar) || ar(rec && rec.period) || '';
  const prior = f && f.prior && typeof f.prior.value === 'number' ? f.prior.value : null;
  const short = [
    'معناها (التدفق الحر): ' + DEFINITION.fcf,
    val === null ? missing('التدفق الحر', 'بتأثر', 'السجل مابيحملش رقم التدفق الحر') : 'بتأثر (التدفق الحر): ' + (val < 0 ? 'سالب ' : 'موجب ') + mln(Math.abs(val)) + (period ? ' في ' + period : ''),
    prior !== null ? 'مقارنة (التدفق الحر): الفترة السابقة ' + (prior < 0 ? 'سالب ' : 'موجب ') + mln(Math.abs(prior)) : missing('التدفق الحر', 'مقارنة', 'مفيش رقم مقارنة في السجل'),
  ];
  const full = short.slice();
  if (ocf !== null && capex !== null) full[0] = 'معناها (التدفق الحر): التشغيل ' + mln(ocf) + ' ناقص الرأسمالي ' + mln(Math.abs(capex));
  return { short, full };
}

function priceLines(rec: any, price?: { close?: number; date?: string; band?: [number, number, number] } | null): WhyLines {
  const p = price || {};
  const close = typeof p.close === 'number' && p.close > 0 ? p.close : null;
  const date = ar(p.date) || '';
  const band = Array.isArray(p.band) && p.band.length === 3 && p.band.every((x: any) => typeof x === 'number' && x > 0) ? p.band : null;
  const short = [
    'معناها (السعر): ' + DEFINITION.price,
    close === null ? missing('السعر', 'بتأثر', 'السجل مابيحملش سعر الإقفال') : 'بتأثر (السعر): ' + num(close, 2) + (date ? ' إقفال ' + date : ''),
    band ? 'مقارنة (السعر): النطاق ' + band.map((x: number) => num(x, 2)).join(' / ') : missing('السعر', 'مقارنة', 'مفيش نطاق محسوب في السجل'),
  ];
  return { short, full: short.slice() };
}

// The record's own `why` always wins: it was written for that card by someone who read the statement. This is the
// fallback for the 225 records that carry none, and it never overwrites a word the record already has.
export function whyFromRecord(rec: any, price?: { close?: number; date?: string; band?: [number, number, number] } | null): Record<string, WhyLines> {
  if (!rec || typeof rec !== 'object') return {};
  return { roce: roceLines(rec), fcf: fcfLines(rec), price: priceLines(rec, price) };
}
