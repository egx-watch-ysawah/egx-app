// The three one-line answers for a figure that carries none of its own.
//
// The rule (docs/CONVERSION_RULES.md, rule 2, agreed 27-28 December 2026): every number has an arrow beside it that
// opens three one-line answers - what it means, what it affects, what it is compared with - one line each, never a
// paragraph, so the page stays short and the explanation is there for whoever wants it.
//
// The financial tab's figures are stored in the page JSON and get their tap_ar from scripts/apply_fin_arrows.py. The
// technical tab's figures are computed at render (techItems in guide.tsx) and are stored nowhere, so the same cut runs
// here. Nothing in this file invents a fact: every line is cut from the item's own `mean` and `effect` text, and a
// figure whose text states no comparison gets the one-line absence line rather than a manufactured comparison.
//
// One deliberate difference from the Python pass: the comparison is read from a sentence of `mean` or `effect` only,
// never from the ` · ` tail of `value`. On the technical items that tail is the second window of the same reading
// (آخر 20 جلسة / آخر 60 جلسة on التغير), not something the figure is compared with, and the renderer keeps it under
// the value when cmp_src is neither 'value' nor 'value_detail'.

export type Tap = { mean_ar: string; effect_ar: string; cmp_ar: string; cmp_src?: string };

// One line. Past this a sentence is a paragraph, and a paragraph behind a tap is the paragraph moved, not removed.
const CAP = 120;
const MIN_LINE = 35; // "تخيل عربية." or "نزل" alone is not an answer, so a very short sentence borrows the next one
const MIN_CUT = 60; // a comma earlier than this is not a clause boundary worth cutting at

const NO_CMP = 'مفيش رقم مقارنة منشور للبند ده.';
const NO_MEAN = 'مفيش شرح منشور للبند ده.';
const NO_EFFECT = 'مفيش تفصيل منشور للبند ده.';
const NO_EFFECT_MORE = 'مفيش تفصيل تاني منشور للبند ده.';

// A period named in words, or the word that makes a sentence a comparison. A figure alone is not a comparison.
const PERIODS = [
  'السنة اللي فاتت', 'السنة الماضية', 'العام الماضي', 'الفترة اللي قبلها', 'الفترة المقابلة', 'الفترة المماثلة',
  'نفس الفترة', 'عن نفس الفترة', 'الفترة اللي فاتت', 'مقابل', 'مقارنة', 'بالمقارنة', 'مقارنة بـ',
  // The technical items state their baseline in words rather than as a printed comparison figure: the price against
  // its own average ("أقل من متوسط آخر 200 يوم", "أقل من معتاده الأخير") and the support and resistance against the
  // price ("بتبعد +15.0% عن السعر"). Those three phrases are comparisons and are named as such; "أسرع من المعتاد" on
  // the momentum item is not, so it is left alone and that figure carries the absence line.
  'من متوسط', 'من معتاده', 'عن السعر',
];
const MONTHS = /(يناير|فبراير|مارس|أبريل|مايو|يونيو|يوليو|أغسطس|سبتمبر|أكتوبر|نوفمبر|ديسمبر)/;
const DIGIT = /\d/;
const YEAR = /20\d\d/;
const TERMINAL = ['.', '!', '؟', '…'];

/** Split prose into sentences. A decimal point (3.3%) is not a sentence end. */
export function sentences(text: string): string[] {
  const t = (text || '').trim();
  if (!t) return [];
  return t
    .split(/(?<!\d)\.\s+|(?<=[؟!])\s+/)
    .map(s => s.trim())
    .filter(Boolean);
}

/** A line keeps its sentence's own final stop; a line cut short ends with an ellipsis. */
function finish(s: string): string {
  const t = s.trim().replace(/،$/, '').trim();
  if (!t) return t;
  return TERMINAL.some(x => t.endsWith(x)) ? t : t + '.';
}

/** The first sentence, cut at a clause boundary when it runs past one line. */
function oneLine(text: string): string {
  const ss = sentences(text);
  if (!ss.length) return '';
  const s = ss[0];
  if (s.length <= CAP) return finish(s);
  return finish(cutAt(s));
}

/** Cut a long sentence at the last comma (then space) inside one line, so the cut lands on a clause and not mid-word. */
function cutAt(s: string): string {
  const comma = s.lastIndexOf('،', CAP);
  if (comma >= MIN_CUT) return s.slice(0, comma).replace(/[ ،]+$/, '') + '…';
  const space = s.lastIndexOf(' ', CAP);
  return (space >= 40 ? s.slice(0, space) : s.slice(0, CAP)).replace(/[ ،]+$/, '') + '…';
}

/** A line built from consecutive sentences: a first sentence too short to answer borrows the next one. */
function lineFrom(ss: string[], start: number, skip: number): string {
  if (start >= ss.length) return '';
  let line = ss[start];
  let j = start;
  while (line.length < MIN_LINE && j + 1 < ss.length && j + 1 !== skip) {
    j += 1;
    line = line.replace(/،$/, '') + '. ' + ss[j];
  }
  if (line.length <= CAP) return finish(line);
  return finish(cutAt(line));
}

/** A comparison: a figure plus a period named (or the word that makes it one). */
function isCmp(s: string): boolean {
  if (!DIGIT.test(s)) return false;
  return PERIODS.some(p => s.indexOf(p) >= 0) || YEAR.test(s) || MONTHS.test(s);
}

/** The three one-line answers for one figure, cut from the figure's own text. */
export function cutTap(it: { value?: string; mean?: string; effect?: string }): Tap {
  const meanS = sentences(it.mean || '');
  const effS = sentences(it.effect || '');

  // 1. what it is compared with: the first sentence that states a comparison, and which text it came from.
  //    The meaning sentence itself is never used: on "حجم التداول" the first meaning sentence IS the comparison
  //    ("عدد الأسهم ... مقارنة بمتوسط 20 جلسة قبلها"), and taking it would leave the meaning line starting at
  //    "100% يعني زي المعتاد" with no idea what 100% is of.
  let cmp = '';
  let cmpSrc = 'none';
  let cmpIdx = -1;
  for (let i = 0; i < effS.length; i++) {
    if (isCmp(effS[i])) { cmp = effS[i]; cmpSrc = 'effect'; cmpIdx = i; break; }
  }
  if (!cmp) {
    for (let i = 1; i < meanS.length; i++) {
      if (isCmp(meanS[i])) { cmp = meanS[i]; cmpSrc = 'mean'; cmpIdx = i; break; }
    }
  }

  // 2. what it means: the first meaning sentence that is not the comparison sentence
  let meanLine = '';
  for (let i = 0; i < meanS.length; i++) {
    if (cmpSrc === 'mean' && i === cmpIdx) continue;
    meanLine = lineFrom(meanS, i, cmpSrc === 'mean' ? cmpIdx : -1);
    break;
  }
  if (!meanLine) meanLine = NO_MEAN;

  // 3. what it affects: the first effect sentence that is not the comparison sentence
  let effLine = '';
  for (let i = 0; i < effS.length; i++) {
    if (cmpSrc === 'effect' && i === cmpIdx) continue;
    effLine = lineFrom(effS, i, cmpSrc === 'effect' ? cmpIdx : -1);
    break;
  }
  if (!effLine) effLine = cmpSrc === 'effect' && effS.length ? NO_EFFECT_MORE : NO_EFFECT;

  return {
    mean_ar: meanLine,
    effect_ar: effLine,
    cmp_ar: cmp ? oneLine(cmp) : NO_CMP,
    cmp_src: cmpSrc,
  };
}

/** An item that already carries its own three answers keeps them; one that does not gets them cut from its own text. */
export function withTap<T extends { mean?: string; effect?: string; value?: string; tap_ar?: Tap }>(it: T): T {
  if (it.tap_ar && it.tap_ar.mean_ar && it.tap_ar.effect_ar && it.tap_ar.cmp_ar) return it;
  return { ...it, tap_ar: cutTap(it) };
}
