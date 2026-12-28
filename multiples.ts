import {guarded,safeLegacy} from './valuationGuard';
// One multiple per company: market multiple = store close / base (EPS or BVPS) from fairvalue/inputs.json, computed at draw time. The page text keeps its own wording; only the price, the date tag and the numbers that depend on the price are rewritten.
import { loadStoreIndex } from './storeindex';
const fin = (v: any) => typeof v === 'number' && Number.isFinite(v);
let cache: Promise<any | null> | null = null;
export const loadInputs = (): Promise<any | null> => cache || (cache = fetch('fairvalue/ui_inputs.json', { cache: 'no-store' }).then(r => (r.ok ? r.json() : null)).then(j => (j && j.schema === 1 && j.rows && typeof j.rows === 'object' ? j : null)).catch(() => null).then(j => { if (!j) cache = null; return j; }));
export type Mult = { method: 'pe' | 'pb'; value: number; base: number; baseDate: string; close: number; closeDate: string; src: string };
// Pure: the multiple of one code from its ui_inputs row and its store/index.json row. null when either is missing or unusable (no guess, nothing shown).
export function multipleOf(row: any, sr: any): Mult | null {
  if (!row || !sr || !['pe', 'pb'].includes(row.method)) return null;
  const base = row.method === 'pe' ? row.eps_base : row.bvps_base; if (!fin(base) || !(base > 0)) return null;
  const usable = ['normal', 'short'].includes(sr.status) || (sr.status === 'flagged' && sr.valuation_clear === true);
  if (!usable || !fin(sr.close) || !(sr.close > 0) || typeof sr.date !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(sr.date)) return null;
  const src = sr.source === 'TradingView' ? 'TradingView' : typeof sr.source === 'string' ? sr.source : '';
  return { method: row.method, value: sr.close / base, base, baseDate: String(row.base_date || ''), close: sr.close, closeDate: sr.date, src };
}
const dm = (iso: string) => iso.slice(8, 10) + '/' + iso.slice(5, 7);
const f2 = (v: number) => (v >= 1 ? v.toFixed(2) : v.toFixed(3));
// A range bound or a peer multiple is printed from the card's own data, never from a literal inside the sentence
// (QA 7 Dec 2026). A range bound prints exactly the decimals its slot declares ({low:2} -> 0.54 for 0.5441, {low:3} -> 0.112);
// a peer multiple keeps the value's own decimals with a floor of 1.
const rfmt = (v: number, floor: number) => { const nat = (String(+v.toFixed(6)).split('.')[1] || '').length; const d = Math.max(floor, nat); return v.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d, useGrouping: false }); };
// Rewrites the price-dependent sentences of one study page. Each rule fires only when the sentence's own printed base equals the stored base to 2 decimals, so a different base is never relabelled.
// ---- price-derived figures: one catalogue, checked against the sentence's own numbers -------------------------
// A figure this module rewrites is a ratio or a percentage the sentence attributes to the price. The sentence is
// rewritten whole or not at all: if one figure in it cannot be tied to the sentence's own price and base, the sentence
// keeps its text and says so, because a half-repaired sentence (a new price beside an old ratio) is worse than a frozen
// one. That is the fault that let 4.3 and 7.9 survive on DTPP while the price under them moved.
export type Bases = { eps: number | null; bvps: number | null };
const pos = (v: any): v is number => typeof v === 'number' && Number.isFinite(v) && v > 0;
export const ratio1 = (close: number, base: number) => (Math.round(close / base * 10) / 10).toFixed(1);
// the same ratio at the precision the sentence printed it with: a card that says 3.04 keeps two decimals, one that says
// 7.3 keeps one. Printing every ratio at one decimal turned ARAB's 3.04 into 3.0, a number that says less than it did.
const ratioAt = (close: number, base: number, dec: number) => dec > 1 ? (Math.round(close / base * Math.pow(10, dec)) / Math.pow(10, dec)).toFixed(dec) : ratio1(close, base);
export const pctOne = (close: number, base: number) => Math.round(Math.abs(100 * (close / base - 1)));
// the same figure at the precision the sentence printed it with (19.1% stays one decimal, 292% stays whole)
const pctAt = (close: number, base: number, dec: number) => dec > 0 ? +(Math.abs(100 * (close / base - 1))).toFixed(dec) : pctOne(close, base);
const pctTwo = (close: number, base: number) => Math.round(Math.abs(Math.round(100 * (close / base - 1) * 10) / 10));
// A printed percentage agrees when it is what its own price gives in one step, or what a double rounding made of that
// value (the writer rounded 286.4985 to 286.5 and then to 287 on DTPP). Nothing else is accepted, and the sign is not
// compared: the house prints the magnitude with either sign (NARE 31 after "أقل من", DTPP -11 after the same words).
export const pctAgrees = (printed: number, price: number, base: number, dec: number = 0) => { const mag = Math.abs(printed); return mag === pctAt(price, base, dec) || mag === pctTwo(price, base); };
const AR_MON = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر'];
const arDate = (iso: string) => { const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso); return m ? Number(m[3]) + ' ' + AR_MON[Number(m[2]) - 1] + ' ' + m[1] : ''; };
const RATIO = /(\d+(?:\.\d+)?) (مرة|على) (القيمة الدفترية|الدفترية|الدفاتر|ربح السنة المحسوب|ربح السنة|الربح المحوّل لسنة|الربح)(?:\s*\(?(?:على\s+)?(\d+(?:\.\d+)?)\)?)?/g;
const SCEN = /(أعلى من|أقل من|فوق|تحت)(\s+[^()،]{1,40}?)\s*\((\d+(?:\.\d+)?)[^()]{0,40}\)\s*بحوالي\s*(-?\d[\d,]*(?:\.\d+)?)%/g;
// The base named before the ratio: «سعر السهم على القيمة الدفترية (1.23 جنيه): السعر حوالي 13.5 مرة الدفترية», and the
// same sentence with no noun after «مرة» («... 7.20 حوالي 0.57 مرة.»). A fifth of the claims in the tree are this shape,
// and until it was catalogued they were counted and unreachable.
const BEFORE = /(?:سعر السهم|السعر)\s+على\s+(القيمة الدفترية|الدفترية|ربح السنة(?:\s+بحسابنا)?)(?:\s*\(?\s*(\d+(?:\.\d+)?)[^)]{0,20}?\)?)?\s*[::]?\s*(?:السعر\s+)?(?:حوالي\s+)?(\d+(?:\.\d+)?)\s+مرة/g;
const PRICE = /(السعر|والسعر) (\d+(?:\.\d+)?)/;
// The date beside a price is written either «(24 ديسمبر 2026)» or «(إقفال 24 ديسمبر 2026)». Both are the same field, and a
// pattern that knew only the first appended its own tag to the second, printing two dates in one sentence (GRCA).
const PRICE_DATE = /\((?:إقفال\s+)?(\d{1,2}) (يناير|فبراير|مارس|أبريل|مايو|يونيو|يوليو|أغسطس|سبتمبر|أكتوبر|نوفمبر|ديسمبر) (\d{4})\)/;
type Fig = { a: number; b: number; kind: 'ratio' | 'pct'; base: number; dec: number; word?: string; wA?: number; wB?: number; val: number; own?: boolean };
// One sentence at the store close. named: prices the page itself declares (its market price and market assumption),
// used only to recognise a sentence whose ratios were computed at a price the sentence does not print.
export function rewriteSentenceAt(sen: string, b: Bases, close: number, closeDate: string, src: string, named: number[] = []): { text: string; changed: boolean; refused?: string; seen?: number } {
  const figs: Fig[] = []; let m: RegExpExecArray | null; let seen = 0;
  const br = new RegExp(BEFORE.source, 'g');
  while ((m = br.exec(sen))) {
    const earn = m[1].indexOf('ربح السنة') === 0;
    const printed = m[2] ? +m[2] : null;
    const stored = earn ? b.eps : b.bvps;
    const base = printed !== null ? printed : stored;
    if (!pos(base)) continue;
    const a = m.index + m[0].lastIndexOf(m[3]);
    figs.push({ a, b: a + m[3].length, kind: 'ratio', base, dec: (m[3].split('.')[1] || '').length, val: +m[3] });
  }
  const taken = (a: number, z: number) => figs.some(f => a < f.b && z > f.a);
  const rr = new RegExp(RATIO.source, 'g');
  while ((m = rr.exec(sen))) {
    if (taken(m.index, m.index + m[1].length)) continue;
    const val = +m[1], noun = m[3];
    const earn = noun === 'الربح المحوّل لسنة' || noun.indexOf('ربح السنة') === 0 || noun === 'الربح';
    const stored = earn ? b.eps : b.bvps;
    // "(73.49 على 21.24)" prints the price and the base inside one parenthesis: the base is the second number, and reading
    // the first would divide the close by the price. ABUK's book multiple is 71.01/21.24 = 3.3, not 71.01/73.49.
    // what follows the number decides what the number is: "(24.61 على 2.75)" prints the price and the base, and
    // "(26 نوفمبر 2026)" is a date, not a base at all. Reading a date as a book value is how a stale-price count
    // grows a tail of numbers no sentence ever claimed.
    const after = m[4] ? sen.slice(m.index + m[0].length) : '';
    const pair = /^\s*\)?\s*على\s+(\d+(?:\.\d+)?)\)/.exec(after);
    // a date, a profit in millions, a ratio of periods: none of them is a per-share base
    const isDate = /^\s*\)?\s*(يناير|فبراير|مارس|أبريل|مايو|يونيو|يوليو|أغسطس|سبتمبر|أكتوبر|نوفمبر|ديسمبر|مليون|مليار)/.test(after) || /^[^)]{0,40}(في \d| = |مليون|مليار)/.test(after);
    const printed = m[4] && !isDate ? (pair ? +pair[1] : +m[4]) : null;
    let base: number | null = stored;
    if (printed !== null) { if (pos(stored)) { if (Math.abs(printed - stored) > 0.005) continue; base = stored; } else base = printed; }
    if (!pos(base)) continue;
    figs.push({ a: m.index, b: m.index + m[1].length, kind: 'ratio', base, dec: (m[1].split('.')[1] || '').length, val });
  }
  const sr = new RegExp(SCEN.source, 'g');
  while ((m = sr.exec(sen))) {
    // a parenthesised range ("28.58 إلى 38.91") is not a single base: the percentage beside it belongs to the range, and
    // another rule owns that shape. Reading 28.58 as the base here would refuse every card whose price is over its band.
    // "28.58 إلى 38.91" and "7.66 لـ 27.65" are both a range, not a single base: the percentage beside a range is
    // measured against its far end, and another rule owns that shape.
    if (/إلى|لـ/.test(m[0].slice(0, m[0].length - m[4].length - 1))) continue;
    const printed = +m[4].replace(/,/g, '');
    const pB = m.index + m[0].length - 1, pA = pB - m[4].length;   // the number itself, not the whole clause
    figs.push({ a: pA, b: pB, kind: 'pct', base: +m[3], dec: (m[4].split('.')[1] || '').length, val: printed, word: m[1], wA: m.index, wB: m.index + m[1].length });
  }
  // A ratio whose base the sentence names itself, in an earlier clause and with no price of its own:
  // «القيمة الدفترية للسهم حوالي 51 جنيه والسعر أعلى منها بحوالي 4.4 مرة» (GSSC) and
  // «(6.071 مليون، ربح سهم 1.012) يبقى 206.6 مرة» (SCFM). The base printed in the sentence wins over the stored one.
  // There is no price in the clause to reconcile the ratio against, so the ratio is recomputed at the close on that base
  // and nothing else in the sentence moves. Both shapes were counted and unreachable before this.
  const OWN: RegExp[] = [
    /القيمة الدفترية للسهم حوالي (\d+(?:\.\d+)?)[^.]{0,60}?(?:أعلى|فوق) منها بحوالي (\d+(?:\.\d+)?) مرة/g,
    /ربح سهم (\d+(?:\.\d+)?)\)?\s*(?:على إقفال \d+(?:\.\d+)? جنيه(?:\s*(?:في|يوم)\s*\d{1,2}\s+[^\s،.]+\s+\d{4})?\s*)?(?:المكرر\s*)?يبقى (\d+(?:\.\d+)?) مرة/g,
  ];
  for (const re0 of OWN) {
    const g = new RegExp(re0.source, 'g');
    while ((m = g.exec(sen))) {
      const base = +m[1], val = +m[2];
      if (!pos(base) || !pos(val)) continue;
      const bAt = m.index + m[0].length - 4, aAt = bAt - m[2].length;
      if (aAt < 0 || sen.slice(aAt, bAt) !== m[2]) continue;
      if (figs.some(f => aAt >= f.a - 1 && aAt <= f.b)) continue;
      seen++;
      // a figure that already agrees with the close is not a figure to repair: collecting it would make the clause
      // "changed: false" and the card would be reported unreconciled for being right (GSSC tonight, 4.4 at 226.21/51).
      if (ratioAt(close, base, (m[2].split('.')[1] || '').length) === m[2]) continue;
      figs.push({ a: aAt, b: bAt, kind: 'ratio', base, dec: (m[2].split('.')[1] || '').length, val, own: true });
    }
  }
  seen += figs.length;
  if (!figs.length) return { text: sen, changed: false, seen };
  const pm = PRICE.exec(sen); const P = pm ? +pm[2] : null;
  const near = (val: number, price: number, base: number, dec: number) => Math.abs(val - price / base) <= 0.5 * Math.pow(10, -dec) + 1e-9;
  // the price this sentence's ratios were computed at, when it does not print one: every ratio must imply the same price
  const implied = figs.filter(f => f.kind === 'ratio').map(f => f.val * f.base);
  const coherent = implied.length >= 2 && implied.every(x => Math.abs(x - implied[0]) / implied[0] <= 0.01);
  for (const f of figs) {
    if (f.kind === 'ratio') {
      if (f.own) continue;   // the sentence names its own base and prints no price for it
      const atPrice = P !== null && near(f.val, P, f.base, f.dec);
      const atNamed = named.some(n => pos(n) && near(f.val, n, f.base, f.dec));
      if (!atPrice && !atNamed && !coherent) return { text: sen, changed: false, refused: 'ratio ' + f.val + ' x ' + f.base + ' is not this sentence\'s price' };
      if (!atPrice && P === null && !atNamed && !coherent) return { text: sen, changed: false, refused: 'no price to check ratio ' + f.val };
    } else {
      if (P === null) return { text: sen, changed: false, refused: 'percentage with no price in its sentence' };
      if (!pctAgrees(f.val, P, f.base, f.dec)) return { text: sen, changed: false, refused: 'percentage ' + f.val + ' disagrees with price ' + P };
    }
  }
  // rewrite: figures first (back to front, so earlier offsets stay valid), then the price and its date
  let out = sen;
  const sorted = figs.slice().sort((x, y) => y.a - x.a);
  for (const f of sorted) {
    if (f.kind === 'ratio') out = out.slice(0, f.a) + ratioAt(close, f.base, f.dec) + out.slice(f.b);
    else {
      const mag = pctAt(close, f.base, f.dec);
      const dir = close > f.base ? 'أعلى من' : close < f.base ? 'أقل من' : null;
      const word = dir || (f.word === 'فوق' ? 'فوق' : f.word === 'تحت' ? 'تحت' : f.word!);
      out = out.slice(0, f.wA!) + word + out.slice(f.wB!) ;
      const shift = word.length - (f.wB! - f.wA!);
      const a2 = f.a + shift, b2 = f.b + shift;
      out = out.slice(0, a2) + String(mag) + out.slice(b2);
    }
  }
  const pm2 = PRICE.exec(out);
  if (pm2) {
    const at = pm2.index + pm2[1].length + 1, endAt = at + pm2[2].length;
    // the close prints at the decimals the sentence used for its price (INEG's 0.33 stays two, not 0.330)
    const pdec = (pm2[2].split('.')[1] || '').length;
    const priceTxt = pdec >= 2 ? (Math.round(close * Math.pow(10, pdec)) / Math.pow(10, pdec)).toFixed(pdec) : f2(close);
    const tag = ' (إقفال ' + dm(closeDate) + (src ? ' من ' + src : '') + ')';
    let rest = out.slice(endAt);
    const d = PRICE_DATE.exec(rest.replace(/^\s+/, ''));
    if (d && d.index === 0) rest = ' (' + (/^\(\s*إقفال/.test(d[0]) ? 'إقفال ' : '') + arDate(closeDate) + ')' + rest.replace(/^\s+/, '').slice(d[0].length);
    else if (!/^ \(إقفال \d\d\/\d\d/.test(rest)) rest = tag + rest;
    out = out.slice(0, at) + priceTxt + rest;
  }
  // The second price form, the one R2 needs: «على إقفال 183.70 جنيه في 24 ديسمبر 2026 يبقى 181.5 مرة». A sentence that
  // names the close its multiple was computed at must move that close AND its date with the ratio, or it would wear a
  // fresh date over a stale price - worse than naming none. Both move here, in one place, so they cannot separate.
  const pdm = /(إقفال\s+)(\d+(?:\.\d+)?)(\s*جنيه)(\s*(?:في|يوم)\s+)(\d{1,2})(\s+)([^\s،.]+)(\s+)(\d{4})/.exec(out);
  const pOnly = pdm || /(إقفال\s+)(\d+(?:\.\d+)?)(\s*جنيه)/.exec(out);
  if (pOnly) {
    const dec = Math.max((pOnly[2].split('.')[1] || '').length, 2);
    const priceTxt = (Math.round(close * Math.pow(10, dec)) / Math.pow(10, dec)).toFixed(dec);
    if (pdm) {
      const dateTxt = arDate(closeDate);
      const head = out.slice(0, pdm.index) + pdm[1] + priceTxt + pdm[3] + pdm[4] + dateTxt;
      out = head + out.slice(pdm.index + pdm[0].length);
    } else {
      out = out.slice(0, pOnly.index + pOnly[1].length) + priceTxt + out.slice(pOnly.index + pOnly[1].length + pOnly[2].length);
    }
  }
  return { text: out, changed: out !== sen, seen };
}
// The shapes written before the catalogue: each carries its own base inside the match and recomputes its own ratio, so it
// is repaired whole. They run only on a sentence the catalogue above refused, and never on one it repaired.
function legacySentence(s: string, m: Mult, bvps: number | null): string {
  const tag = ' (إقفال ' + dm(m.closeDate) + (m.src ? ' من ' + m.src : '') + ')';
  let o = s;
  if (m.method === 'pe') {
    o = o.replace(/السعر (\d+(?:\.\d+)?) مقابل ربح سنة محسوب (\d+(?:\.\d+)?) \(النسبة (\d+(?:\.\d+)?)\)/g, (a, p, e) => Math.abs(+e - m.base) <= 0.005 ? 'السعر ' + f2(m.close) + tag + ' مقابل ربح سنة محسوب ' + e + ' (النسبة ' + m.value.toFixed(1) + ')' : a);
    o = o.replace(/\((\d+(?:\.\d+)?) جنيه للسهم\) بيمثل حوالي (\d+(?:\.\d+)?)% من السعر/g, (a, e) => Math.abs(+e - m.base) <= 0.005 ? '(' + e + ' جنيه للسهم) بيمثل حوالي ' + (100 * m.base / m.close).toFixed(1) + '% من السعر' : a);
  }
  if (bvps && bvps > 0) o = o.replace(/السعر (\d+(?:\.\d+)?) مقابل قيمة دفترية (\d+(?:\.\d+)?) \(النسبة (\d+(?:\.\d+)?)\)/g, (a, p, b) => Math.abs(+b - bvps) <= 0.005 ? 'السعر ' + f2(m.close) + tag + ' مقابل قيمة دفترية ' + b + ' (النسبة ' + (m.close / bvps).toFixed(1) + ')' : a);
  o = o.replace(/القيمة السوقية للشركة عند السعر ده حوالي (\d+(?:\.\d+)?) مليون جنيه \((\d+(?:\.\d+)?) على ([\d,]+) سهم المطبوعين\)/g, (a, cap, P, sh) => { const n = +sh.replace(/,/g, ''); return Math.abs(+P * n / 1e6 - +cap) <= 0.06 ? 'القيمة السوقية للشركة عند السعر ده حوالي ' + (m.close * n / 1e6).toFixed(1) + ' مليون جنيه (' + f2(m.close) + ' على ' + sh + ' سهم المطبوعين)' : a; });
  return o;
}
// The same parse, exposed for measurement: every ratio in a sentence with the base it is on (the one printed in the
// sentence when it prints one, the stored base otherwise). A counting script that re-implements this regex is how the
// population got 128 "at neither" of which a tail was its own mis-reads.
export type RatioFig = { val: number; base: number; printedBase: number | null; noun: string; earn: boolean };
export function ratioFigures(sen: string, b: Bases): RatioFig[] {
  const out: RatioFig[] = []; const rr = new RegExp(RATIO.source, 'g'); let m: RegExpExecArray | null;
  const br = new RegExp(BEFORE.source, 'g');
  const spans: [number, number][] = [];
  while ((m = br.exec(String(sen || '')))) {
    const earn = m[1].indexOf('ربح السنة') === 0;
    const printedBase = m[2] ? +m[2] : null;
    const base = printedBase !== null ? printedBase : (earn ? b.eps : b.bvps);
    if (!pos(base)) continue;
    const a = m.index + m[0].lastIndexOf(m[3]);
    spans.push([a, a + m[3].length]);
    out.push({ val: +m[3], base, printedBase, noun: m[1], earn });
  }
  // the two shapes whose base the sentence names itself: «القيمة الدفترية للسهم حوالي 51 جنيه والسعر أعلى منها بحوالي
  // 4.4 مرة» (GSSC) and «(6.071 مليون، ربح سهم 1.012) يبقى 206.6 مرة» (SCFM). The parser has to see them or the card
  // path holds the whole card as unreachable, which is exactly what it did to GSSC while they were uncatalogued.
  const OWN2: Array<[RegExp, boolean]> = [
    [/القيمة الدفترية للسهم حوالي (\d+(?:\.\d+)?)[^.]{0,60}?(?:أعلى|فوق) منها بحوالي (\d+(?:\.\d+)?) مرة/g, false],
    [/ربح سهم (\d+(?:\.\d+)?)\)?\s*(?:على إقفال \d+(?:\.\d+)? جنيه(?:\s*(?:في|يوم)\s*\d{1,2}\s+[^\s،.]+\s+\d{4})?\s*)?(?:المكرر\s*)?يبقى (\d+(?:\.\d+)?) مرة/g, true],
  ];
  for (const [re, earn] of OWN2) {
    const g = new RegExp(re.source, 'g');
    while ((m = g.exec(String(sen || '')))) {
      const base = +m[1], val = +m[2];
      if (!pos(base) || !pos(val)) continue;
      const z = m.index + m[0].length - 4, a = z - m[2].length;
      if (a < 0 || String(sen).slice(a, z) !== m[2]) continue;
      spans.push([a, z]);
      out.push({ val, base, printedBase: base, noun: earn ? 'ربح السنة' : 'القيمة الدفترية', earn });
    }
  }
  // the same ratio must not be counted twice: the base-before shape and the noun-after shape overlap on the number
  const takenB = (a: number, z: number) => spans.some(([x, y]) => a < y && z > x);
  while ((m = rr.exec(String(sen || '')))) {
    if (takenB(m.index, m.index + m[1].length)) continue;
    const val = +m[1], noun = m[3];
    const earn = noun === 'الربح المحوّل لسنة' || noun.indexOf('ربح السنة') === 0 || noun === 'الربح';
    const stored = earn ? b.eps : b.bvps;
    const after = m[4] ? String(sen).slice(m.index + m[0].length) : '';
    const pair = /^\s*\)?\s*على\s+(\d+(?:\.\d+)?)\)/.exec(after);
    // a date, a profit in millions, a ratio of periods: none of them is a per-share base
    const isDate = /^\s*\)?\s*(يناير|فبراير|مارس|أبريل|مايو|يونيو|يوليو|أغسطس|سبتمبر|أكتوبر|نوفمبر|ديسمبر|مليون|مليار)/.test(after) || /^[^)]{0,40}(في \d| = |مليون|مليار)/.test(after);
    const printedBase = m[4] && !isDate ? (pair ? +pair[1] : +m[4]) : null;
    const base = printedBase !== null ? printedBase : stored;
    if (!pos(base)) continue;
    out.push({ val, base, printedBase, noun, earn });
  }
  return out;
}
// One field of a page or a card: sentence by sentence, so a sentence the catalogue cannot read keeps its text and its
// neighbours are still repaired.
export function rewriteTextAt(s: string, b: Bases, close: number, closeDate: string, src: string, named: number[] = [], legacy?: Mult, legacyBv?: number | null): { text: string; refused: string[]; seen: number } {
  const refused: string[] = []; let seen = 0;
  const parts = String(s || '').split(/(?<=\.)\s+/);
  const out = parts.map(p => { const r = rewriteSentenceAt(p, b, close, closeDate, src, named); seen += r.seen || 0; if (!r.changed && legacy) { const L = legacySentence(p, legacy, legacyBv ?? null); if (L !== p) return L; } if (r.refused) refused.push(r.refused + ' | ' + p.slice(0, 80)); return r.text; });
  return { text: out.join(' '), refused, seen };
}
export function rewriteText(s: string, m: Mult, bvps: number | null): string {
  const b: Bases = { eps: m.method === 'pe' ? m.base : null, bvps };
  const r = rewriteTextAt(s, b, m.close, m.closeDate, m.src, [], m, bvps);
  return r.text;
}
const walk = (o: any, m: Mult, bv: number | null): any => typeof o === 'string' ? rewriteText(o, m, bv) : Array.isArray(o) ? o.map(x => walk(x, m, bv)) : o && typeof o === 'object' ? Object.fromEntries(Object.keys(o).map(k => [k, walk(o[k], m, bv)])) : o;
// Applies to a loaded study page (a copy). The price shown on the page becomes the store close, with its date and source named.
export function applyMultiple(page: any, m: Mult | null): any {
  if (!page || !m) return page;
  const bv = page.book_value && fin(page.book_value.value) ? page.book_value.value : null;
  let p = walk(page, m, bv);
  const lab = 'إقفال ' + dm(m.closeDate) + (m.src ? ' من ' + m.src : '');
  ['market_price', 'market_assumption'].forEach(k => { if (p[k] && fin(p[k].value)) p[k] = { ...p[k], value: m.close, as_of_ar: lab }; });
  p = { ...p, liveMultiple: { method: m.method, value: +m.value.toFixed(2), base: m.base, base_date: m.baseDate, close: m.close, close_date: m.closeDate, src: m.src } };
  return p;
}
// Pilot allowlist: only these codes are redrawn until the string slots are templated for every code (one price per page, no string surgery on the rest).
export const MULT_PILOT = ['UTOP', 'DTPP', 'ARAB', 'EOSB', 'HBCO', 'INEG', 'MAAL', 'SCFM', 'GSSC'];
const piloted = (code: string) => MULT_PILOT.indexOf(code) >= 0 && !(window as any).__egxMultOff;
export async function applyMultipleFor(code: string, page: any): Promise<any> {
  try { if (!piloted(code)) return page; const [inp, si] = await Promise.all([loadInputs(), loadStoreIndex()]); const m = multipleOf(inp && inp.rows && inp.rows[code], si && si.rows && si.rows[code]); return applyMultiple(page, m);
  } catch (e) { console.error('[multiples] draw-time rewrite failed for ' + code + ' - the page is returned unchanged and its stored price is still printed: ', e); return page; }
}

// A multiple is a price divided by a base, and both have a date. Dividing TODAY'S price by a multiple computed at ANOTHER
// day's price manufactures a base figure that never existed: GRCA's card carried «السعر 30.43 على مضاعف 4.346», where 4.346
// was the brokers' P/B struck at 34.33 (4.346 x 7.90), and 30.43 / 4.346 = 7.0016 was read as a book value for weeks.
// A card that prints a multiple must print the base it used and the date of both inputs, or it can only be checked by
// arithmetic that is wrong for exactly this reason.
// P/B card (studies_rest/pb/<CODE>.json): the card is frozen at its own price. Here its price, its position against the range and the numbers printed next to the price are redone at the store close.
// Safe by construction: a sentence is touched only if it holds the old price, and a multiple or percent is replaced only if it equals the value the old price gives. If the price moves across a range edge (the card's sentence would be a different sentence) nothing is changed and the caller keeps the card's own disclosure line.
const pdl = (x: number) => String(+x.toFixed(2));
function repricePb0(d: any, m: Mult | null, bvps: number | null): { card: any; status: 'ok' | 'none' | 'edge' | 'unreconciled'; left: string[]; hold?: boolean } {
  if (!d || !m || !fin(d.price) || !(d.price > 0)) return { card: d, status: 'none', left: [] };
  const oP = d.price, nP = m.close;
  const rg = d.range && fin(d.range.low) && fin(d.range.high) ? d.range : null;
  const mk = rg ? (nP > rg.high ? 'above' : nP < rg.low ? 'below' : 'inside') : null;
  if (rg && mk !== d.price_marker) return { card: d, status: 'edge', left: [] };
  const pct = (v: number) => +v.toFixed(1);
  const oPct = [d.above_range_pct, d.below_range_pct].filter(fin) as number[];
  const nPct = rg ? (mk === 'above' ? pct(100 * (nP / rg.high - 1)) : mk === 'below' ? pct(100 * (nP / rg.low - 1)) : null) : null;
  // the price as the card prints it, at every precision it prints it at: a sub-1 close keeps three decimals (INEG 0.308),
  // and a pattern built only from toFixed(2) cannot see it, so the headline kept its old price while the card said ok.
  // Longest form first. With the bare integer ahead of the two-decimal form, the pattern matched "11" inside the card's
  // own "11.00" and left the ".00" behind, so the rewritten sentence printed «السعر 11.00.00» - a wrong price on the face
  // of a card, on every code whose close is a whole number. Sorting by length makes the exact form win.
  const priceRe = new RegExp('(?<![\\d.])(' + [String(oP), oP.toFixed(2), pdl(oP)].filter((v, i, a) => a.indexOf(v) === i).sort((a, b) => b.length - a.length).map(v => v.replace('.', '\\.')).join('|') + ')(?![\\d])', 'g');
  const unrec: string[] = [];
  const dd = (x: string) => x.split('.')[1] ? x.split('.')[1].length : 0;
  // The catalogue runs first on each clause: a ratio the sentence attributes to the price is recomputed at the close with
  // the price and its date, so a clause that drifted at a third price is repaired instead of skipped. A clause the
  // catalogue refuses is left whole and marks the card unreconciled, never half-repaired.
  const bases: Bases = { eps: m.method === 'pe' ? m.base : null, bvps: bvps && bvps > 0 ? bvps : (d && d.book_value && fin(d.book_value.value) ? d.book_value.value : null) };
  const fixS = (s: string): string => {
    const whole = rewriteTextAt(s, bases, nP, m.closeDate, m.src, [oP]);
    if (whole.refused.length) { unrec.push(whole.refused[0].slice(0, 120)); return s; }
    if (whole.text !== s) return whole.text;
    // the catalogue parsed this sentence and found every figure already true: it is right as it stands, so it is not
    // handed to the legacy fallback for a second opinion (that is what reported GSSC's correct 4.4 as unreconciled).
    if (whole.seen) return s;
    const parts = s.split(/(?<=[.،])\s+/);
    return parts.map(p => {
      if (!priceRe.test(p)) { priceRe.lastIndex = 0; return p; } priceRe.lastIndex = 0;
      const bv = (/القيمة الدفترية(?:\s+للسهم)?(?:\s+حوالي)?\s+(\d+(?:\.\d+)?)/.exec(p) || [])[1]; const bvN = bv ? +bv : bvps;
      const mults: [number, number][] = []; if (m.method === 'pe') mults.push([oP / m.base, nP / m.base]); if (bvN && bvN > 0) mults.push([oP / bvN, nP / bvN]);
      const toks = [...p.matchAll(/(\d+(?:\.\d+)?) مرة/g)].map(x => x[1]), pts = [...p.matchAll(/(\d+(?:\.\d+)?)%/g)].map(x => x[1]);
      // every multiple and percent in the sentence must be exactly the old price's own value at the printed decimals, else the whole sentence stays as it is
      const okM = toks.every(n => mults.some(([o]) => o.toFixed(dd(n)) === n));
      const okP = pts.every(n => oPct.some(o => Math.abs(o).toFixed(dd(n)) === n) && nPct !== null);
      if (!okM || !okP) { unrec.push(p.slice(0, 90)); return p; }
      // the date written beside the price moves with it, or the card would print the new close under the old day
      const dated = new RegExp('(' + priceRe.source + ')\\s*\\((\\d{1,2}) (' + AR_MON.join('|') + ') (\\d{4})\\)');
      const pfmt = (t: string) => (t.indexOf('.') >= 0 ? nP.toFixed(t.split('.')[1].length) : f2(nP));
      let q = p.replace(dated, (_a: string, t: string) => pfmt(t) + ' (' + arDate(m.closeDate) + ')');
      if (q === p) q = p.replace(priceRe, pfmt);
      q = q.replace(/(\d+(?:\.\d+)?) مرة/g, (_a, n) => { const hit = mults.find(([o]) => o.toFixed(dd(n)) === n)!; return hit[1].toFixed(dd(n)) + ' مرة'; });
      q = q.replace(/(\d+(?:\.\d+)?)%/g, (_a, n) => String(Math.abs(nPct as number)) + '%');
      return q;
    }).join(' ');
  };
  const card: any = { ...d, price: nP, price_date: m.closeDate, headline_ar: typeof d.headline_ar === 'string' ? fixS(d.headline_ar) : d.headline_ar, lines_ar: Array.isArray(d.lines_ar) ? d.lines_ar.map((x: any) => typeof x === 'string' ? fixS(x) : x) : d.lines_ar };
  if (rg) { card.above_range_pct = mk === 'above' ? nPct : d.above_range_pct && mk !== 'above' ? null : d.above_range_pct; if ('below_range_pct' in d) card.below_range_pct = mk === 'below' ? nPct : null; card.above_range_flag = mk === 'above'; }
  const mp = d.multiples && fin(d.multiples.low) && fin(d.multiples.high) ? d.multiples : null;
  const pbase = mp && fin(mp.base) ? mp.base : mp && fin(mp.median) ? mp.median : null;
  const qm = String((d.peer_stats && d.peer_stats.quartile_method) || (d.multiples && d.multiples.quartile_method) || ''); const qkind = /^min\/median\/max/.test(qm) ? 'mm' : /^(interpolated|strict interpolation)/.test(qm) ? 'q' : '';
  const mv = nP / m.base; const psn = d.peer_stats && fin(d.peer_stats.n) ? d.peer_stats.n : 0; const covSet = !!(d.peer_stats && d.peer_stats.set) || /مجموعة التغطية/.test(String((d.multiples && d.multiples.labels) || '') + String(qm)) || /coverage|none/.test(qm);
  const hold = !!qkind && psn >= 3 && !covSet && !!rg && mk === 'above' && nPct !== null && nPct > 100 && !!mp && !!pbase && pbase > 0 && !!d.multiples.labels;
  if (hold) {
    // hold proposal: when the price is more than 100% over the range, the headline is market multiple against peer multiples, and the range is the second line
    const what = m.method === 'pe' ? 'الربح المحوّل لسنة' : 'القيمة الدفترية';
    const r1 = (x: number) => (+x.toFixed(2)).toString();
    const q1 = fin(mp.q1) ? mp.q1 : mp.low, q3 = fin(mp.q3) ? mp.q3 : mp.high, md = fin(mp.median) ? mp.median : pbase;
    const peers = qkind === 'q' ? ': الربع الأول ' + r1(q1) + ' والوسيط ' + r1(md) + ' والربع الأعلى ' + r1(q3) + ' مرة' : ' من ' + r1(mp.low) + ' لـ ' + r1(mp.high) + ' مرة والوسيط ' + r1(md) + ' مرة';
    card.headline_ar = 'السعر ' + f2(nP) + ' (إقفال ' + m.closeDate.slice(8, 10) + '/' + m.closeDate.slice(5, 7) + ' من ' + (m.src || 'TradingView') + ') يعني ' + mv.toFixed(1) + ' مرة ' + what + '، والشركات المقارنة' + peers + '. السعر حوالي ' + (mv / pbase).toFixed(2) + ' مرة الوسيط.';
    card.hold_headline = 'market_vs_peers';
  }
  // A card is repriced whole or not at all. A clause that names the price beside a multiple this catalogue cannot read
  // (GSSC: «والسعر أعلى منها بحوالي 4.5 مرة» with the book value named earlier in the sentence) would otherwise keep its
  // old ratio under a new price - the half-repair this whole change exists to prevent. Counted per clause and the card is
  // held: a peer band («الشركات المقارنة من 1.57 لـ2.36 مرة») and a coverage set are not the stock's own multiple.
  const unreachable = (txt: string): string[] => {
    const out: string[] = [];
    for (const cl of String(txt || '').split(/(?<=[.،])\s+/)) {   // a decimal point inside 4.5 is not a clause break
      if (!/السعر|بيساوي/.test(cl)) continue;
      const words = (cl.match(/مرة/g) || []).length;
      if (!words) continue;
      if (ratioFigures(cl, bases).length < words) out.push(cl.trim().slice(0, 100));
    }
    return out;
  };
  // the source text, not the card built above: the hold headline is composed here and is correct by construction, and a
  // clause the catalogue did repair parses the same before and after, so this catches only what it cannot read.
  for (const txt of [d.headline_ar, ...(Array.isArray(d.lines_ar) ? d.lines_ar : [])]) {
    if (typeof txt !== 'string') continue;
    unrec.push(...unreachable(txt));
  }
  // a sentence that cannot be reconciled keeps the whole card as it is: old price, old sentences and the card's own 'calculated at' line stay together
  if (unrec.length) return { card: d, status: 'unreconciled', left: unrec, hold: false };
  return { card, status: 'ok', left: [], hold };
}
export async function applyMultiplePb(code: string, d: any): Promise<any> {
 // A code outside the pilot keeps the card it was served, unchanged - NOT safeLegacy. ClosedValuation calls this to
 // render a card the release path has already published (flagged + valuation_clear), so blanking it here withheld nine
 // released valuations on the live site the moment the pilot shipped. The guard's job is to stop the draw-time
 // computation, not to withdraw a published card; the template path keeps its own safeLegacy for the other surface.
 if(guarded(code)&&!piloted(code))return d;
  try { if (!d || typeof d !== 'object' || !piloted(code)) return d; const [inp, si] = await Promise.all([loadInputs(), loadStoreIndex()]); const row = inp && inp.rows && inp.rows[code]; const m = multipleOf(row, si && si.rows && si.rows[code]); if (!m) return d; const bv = row && fin(row.bvps_base) ? row.bvps_base : null; return repricePb(d, m, bv).card;
  } catch (e) { console.error('[multiples] pb reprice failed for ' + code + ' - the card is returned unchanged: ', e); return d; }
}

// Review proposal: a card more than 100% over its high (unrounded close/high) that cannot carry the market-vs-peers headline (n<3, coverage set, hand band, no labels) is never left on the range headline: hold:true and status 'hold_no_headline' keep it off the publish list. 100% or less may keep the range headline.
// A REFUSAL IS COUNTED, NOT ONLY NAMED (main, 28 December 2026). repricePb marks a card 'unreconciled' and records
// why, so nothing is silent - but nothing totalled it either, and a number nobody adds up is a note rather than a
// check. Every refusal is kept here by code and reason, the card carries its own count as reprice_refusals, and the
// session prints one line: 'reprice refusals: N on M cards'. The total is readable at runtime as
// window.__repriceRefusals for a served-page check.
const REFUSED: { code: string; reason: string }[] = [];
export const repriceRefusals = () => REFUSED.slice();
export const repriceRefusalTotal = () => REFUSED.length;
function noteRefusal(code: string, left: string[]) {
  const c = String(code || '?');
  const reason = String((left && left[0]) || 'unreconciled').slice(0, 160);
  if (REFUSED.some(r => r.code === c && r.reason === reason)) return;
  REFUSED.push({ code: c, reason });
  try {
    const g: any = typeof window !== 'undefined' ? window : null;
    if (g) g.__repriceRefusals = { total: REFUSED.length, cards: Array.from(new Set(REFUSED.map(r => r.code))).length, rows: REFUSED };
  } catch (e) { /* a counter must never break a render */ }
}

export function repricePb(d: any, m: Mult | null, bvps: number | null): { card: any; status: 'ok' | 'none' | 'edge' | 'unreconciled' | 'hold_no_headline'; left: string[]; hold?: boolean } {
  if(guarded(d?.code)&&!piloted(d?.code))return {card:safeLegacy(d),status:'ok',left:[]};
  const r = repricePb0(d, m, bvps);
  if (r.status === 'unreconciled') { noteRefusal(d && d.code, r.left); (r.card as any).reprice_refusals = (r.card && (r.card as any).reprice_refusals ? (r.card as any).reprice_refusals : 0) + 1; }
  const rg = d && d.range && fin(d.range.low) && fin(d.range.high) ? d.range : null;
  const px = m && fin(m.close) ? m.close : d && fin(d.price) ? d.price : null;
  if (rg && px !== null && rg.high > 0 && px / rg.high - 1 > 1 && !(r.hold && r.status === 'ok')) return { ...r, card: { ...r.card, hold_no_headline: true }, status: 'hold_no_headline', hold: true };
  return r;
}

// Market-vs-peers headline (review proposal). null when the card cannot carry it: unknown or coverage-set peers, n < 3, no multiple row, or not above the high.
function holdHeadline(d: any, m: Mult | null, nP: number, mk: string | null, nPct: number | null): string | null {
  const rg = d && d.range && fin(d.range.low) && fin(d.range.high) ? d.range : null;
  const mp = d && d.multiples && fin(d.multiples.low) && fin(d.multiples.high) ? d.multiples : null;
  const pbase = mp && fin(mp.base) ? mp.base : mp && fin(mp.median) ? mp.median : null;
  const qm = String((d.peer_stats && d.peer_stats.quartile_method) || (d.multiples && d.multiples.quartile_method) || '');
  const qkind = /^min\/median\/max/.test(qm) ? 'mm' : /^(interpolated|strict interpolation)/.test(qm) ? 'q' : '';
  const psn = d.peer_stats && fin(d.peer_stats.n) ? d.peer_stats.n : 0;
  const covSet = !!(d.peer_stats && d.peer_stats.set) || /مجموعة التغطية/.test(String((d.multiples && d.multiples.labels) || '') + qm) || /coverage|none/.test(qm);
  if (!m || !qkind || psn < 3 || covSet || !rg || mk !== 'above' || nPct === null || !(nPct > 100) || !mp || !pbase || !(pbase > 0) || !d.multiples.labels) return null;
  const mv = nP / m.base, what = m.method === 'pe' ? 'الربح المحوّل لسنة' : 'القيمة الدفترية';
  const r1 = (x: number) => (+x.toFixed(2)).toString();
  const q1 = fin(mp.q1) ? mp.q1 : mp.low, q3 = fin(mp.q3) ? mp.q3 : mp.high, md = fin(mp.median) ? mp.median : pbase;
  const peers = qkind === 'q' ? ': الربع الأول ' + r1(q1) + ' والوسيط ' + r1(md) + ' والربع الأعلى ' + r1(q3) + ' مرة' : ' من ' + r1(mp.low) + ' لـ ' + r1(mp.high) + ' مرة والوسيط ' + r1(md) + ' مرة';
  return 'السعر ' + f2(nP) + ' (إقفال ' + m.closeDate.slice(8, 10) + '/' + m.closeDate.slice(5, 7) + ' من ' + (m.src || 'TradingView') + ') يعني ' + mv.toFixed(1) + ' مرة ' + what + '، والشركات المقارنة' + peers + '. السعر حوالي ' + (mv / pbase).toFixed(2) + ' مرة الوسيط.';
}

// ---- draw-time filler for the data engineer's card templates (fairvalue/card_templates.json, schema 1) ----
// Slots {price:D}, {pe:D}, {pb:D}, {above_pct:D}, {below_pct:D}, {pe_pct:D}, {pb_pct:D}, optional "c" for thousands commas. price is always printed with at least 2 decimals, from the store close.
// "Edge" is defined once here (EDGE_PCT, review proposal): the live price is within EDGE_PCT percent of the range limit it sits just outside. The engineer's own text for edge was gap < range width; that is NOT used (HRHO would read "at the floor" 27% below it).
export const EDGE_PCT = 5;
// Every card this renderer serves from its stored sentence instead of rendering it, with the template key and the token
// that caused it. A silent fallback is how notnear= survived a day looking like a rendered card: the throw was caught,
// the stored sentence printed, and nothing said so. Counted, never fatal - a data refresh that brings an unknown token
// must not cost the build - and printed by test_notnear.mts, which puts the count in the run summary (11 Dec 2026).
const BAD_TEMPLATES: { code: string; key: string; token: string }[] = [];
function noteBadTemplate(code: any, key: string, token: string) { BAD_TEMPLATES.push({ code: String(code || '?'), key: String(key || '?'), token: String(token) }); }
export function badTemplates(): { code: string; key: string; token: string }[] { return BAD_TEMPLATES.slice(); }
export function clearBadTemplates(): void { BAD_TEMPLATES.length = 0; }
// The peers' own date on a card. mult_date is the only source (fairvalue/ui_inputs.json, carried through from
// fairvalue/inputs.json): never the price date, never ranges_slim.as_of, never a default. When the card has no
// date, the sentence says so in exactly the words the sentence path in scripts/market_multiple_card.py uses.
export const PEER_DATE_NULL_AR = 'تاريخ مضاعفات الأقران مش مسجل عندنا.';
// ---- a printed figure must be carried by the card --------------------------
// MPRC printed a book value per share of 21.75 that the card carried nowhere: no field, no basis string, nothing a
// reader or a script could check it against, and the number implied a share count that exists in no filing (15 Dec
// 2026). The rule this enforces is main's: a figure printed in a rendered sentence is either a slot or a value the
// card carries, and a sentence that fails falls back to the card's last published sentence for THAT sentence only and
// is reported through badTemplates(). Per sentence, never per card: the app does not freeze a stock to protect a check.
const AR_MONTHS = ['يناير', 'فبراير', 'مارس', 'أبريل', 'ابريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'اغسطس', 'سبتمبر', 'أكتوبر', 'اكتوبر', 'نوفمبر', 'ديسمبر'];
const FIG_NUM = /\d[\d,]*(?:\.\d+)?/g;
const FIG_UNIT = /^(مليون|مليار|ألف|الف|جنيه|ريال|دولار|%|٪|مرة|سهم|أسهم|اسهم)/;
function carriedNumbers(...objs: any[]): number[] {
  const out: number[] = [];
  const walk = (o: any): void => {
    if (o === null || o === undefined) return;
    if (Array.isArray(o)) { o.forEach(walk); return; }
    if (typeof o === 'object') { Object.keys(o).forEach(k => walk(o[k])); return; }
    if (typeof o === 'number') { if (isFinite(o)) out.push(o); return; }
    if (typeof o === 'string') { const m = o.match(FIG_NUM); if (m) for (const t of m) { const v = parseFloat(t.replace(/,/g, '')); if (isFinite(v)) out.push(v); } }
  };
  objs.forEach(walk);
  return out;
}
// Figures with a unit are the ones a reader takes as fact: money, a percentage, a multiple, a share count. Slots are
// blanked first, so a value the renderer computed is never checked here - only a number typed into the sentence.
export function unbackedFigures(sentence: string, carried: number[]): string[] {
  const text = String(sentence || '').replace(/https?:\/\/\S+/g, ' ').replace(/\{[^{}]*\}/g, ' ');
  const bad: string[] = [];
  const re = new RegExp(FIG_NUM.source, 'g');
  let m: RegExpExecArray | null;
  while ((m = re.exec(text))) {
    const tok = m[0];
    const value = parseFloat(tok.replace(/,/g, ''));
    if (!isFinite(value)) continue;
    const after = text.slice(m.index + tok.length, m.index + tok.length + 14).replace(/^\s+/, '');
    if (AR_MONTHS.some(mo => after.startsWith(mo))) continue;                      // a day of a month
    if (value >= 1900 && value <= 2100 && tok.indexOf('.') < 0 && tok.indexOf(',') < 0) continue;   // a year
    if (!FIG_UNIT.test(after)) continue;                                            // not a figure with a unit
    const ndp = tok.indexOf('.') >= 0 ? tok.split('.')[1].length : 0;
    const f = Math.pow(10, ndp);
    // A carried 15.481901 supports a printed 15.482 (rounded) and a printed 15.481 (truncated): the same figure shown
    // shorter. Truncation is allowed only across DECIMAL places, with the integer part identical, so a carried
    // 12,970,000,000 printed as 12,970 is a mismatch by three orders of magnitude and not a shorter rendering of the
    // same number. Rounded matching has no such allowance: it has to agree at the printed precision.
    const same = (c: number) => Math.round(c * f) / f === value || (ndp > 0 && Math.trunc(c) === Math.trunc(value) && Math.trunc(c * f + 1e-9) / f === value);
    if (!carried.some(same)) bad.push(tok);
  }
  return bad;
}
const SLOT = /\{(\w+):(\d)(c?)(?::([\w.]+))?(?::([\w.]+))?\}/g;
const IFB = /\{\{if:([^}]*)\}\}([\s\S]*?)\{\{\/if\}\}/g;
let _tpl: Promise<any> | null = null;
let _tplI: Promise<any> | null = null;
const _tplR: Record<string, Promise<any>> = {};
const loadTplIndex = () => _tplI || (_tplI = fetch('fairvalue/card_templates/index.json', { cache: 'no-store' }).then(r => (r.ok ? r.json() : null)).catch(() => null).then(j => (j && (j.schema === 1 || j.schema === 2) && j.slots ? j : null)));
const loadTplRow = (code: string) => _tplR[code] || (_tplR[code] = fetch('fairvalue/card_templates/rows/' + encodeURIComponent(code) + '.json', { cache: 'no-store' }).then(r => (r.ok ? r.json() : null)).catch(() => null));
const loadMonolith = () => {
  if (!_tpl) _tpl = (async () => { try { const r = await fetch('fairvalue/card_templates.json', { cache: 'no-store' }); if (!r.ok) return null; const j = await r.json(); return j && (j.schema === 1 || j.schema === 2) && j.rows ? j : null; } catch { return null; } })();
  return _tpl;
};
// The card needs its own sentence, not the whole market's: index.json carries the shared grammar, slots and
// conditions (about 1 KB) and rows/<CODE>.json carries that code's row. A build without the split, or a code
// with no row file, falls back to the monolith so nothing degrades.
export function loadTemplates(code?: string): Promise<any> {
  if (!code) return loadMonolith();
  return Promise.all([loadTplIndex(), loadTplRow(code)]).then(([ix, row]) => (ix && row) ? { ...ix, rows: { [code]: row } } : loadMonolith());
}
// Schema 2 grammar: {price|pe|pb|above_pct|below_pct|pe_pct|pb_pct:D[c][:BASE]} (pe_pct/pb_pct = close/base x 100, the multiple read as a percentage; BASE is a book value or EPS written in the sentence, used when the live data has no base), {x_vs:D:REF} = close/REF, {pct_vs:D:REF} = |close/REF - 1| x 100, {mcap:D:SHARES_M} = close x shares in millions,
// {band:D:BASE:LEG} = BASE (a number written in the sentence, or a REF) x the card's multiples[LEG] - a band drawn on an alternative book value.
// REF = low|base|high (card range), eps|bvps (bases) or a number. Conditions {{if:C1,C2}}text{{/if}}: marker=above|below|inside, gt:REF, lt:REF, edge=high|low (abs(close/limit - 1) x 100 <= edge_pct), mid=high|low (edge_pct < gap < card width_pct), far=high|low (gap >= width_pct), noedge=high|low (not past the limit by more than edge_pct), near:NUM (abs(close/NUM - 1) x 100 <= near_pct), near=high|low|base (abs(close/ref - 1) x 100 <= near_pct and that ref is the nearest of low, base, high). Unknown tokens fail closed (bad_template).
export function fillTemplatePb(d: any, trow: any, sr: any, irow: any, nearPct: number = 10, uncovered: boolean = false, edgePct: number = EDGE_PCT): { card: any; status: 'ok' | 'none' | 'hold_no_headline' | 'bad_template'; hold?: boolean; hidden?: number } {
  if(guarded(d?.code)&&!piloted(d?.code))return {card:safeLegacy(d),status:'ok'};
  if (!d || !trow || !trow.templated || !trow.fields || !sr) return { card: d, status: 'none' };
  // A held card is not templated. The template's method, confidence and band-edge sentences are built
  // from a trailing figure and a range the card has just disowned, so filling them prints a computed
  // multiple on the face of a card whose own sentence says there is no reliable figure to compute
  // from. One condition on the card's own status: no code list, and it covers every templated field
  // at once, so a field added later cannot quietly reintroduce this. It runs before the no-headline
  // guard below and leaves a card that guard would have kept exactly as that guard leaves it.
  if (String(d?.status || '') === 'no_range') return { card: d, status: 'none' };
  // A held card is not templated. The template's method, confidence and band-edge sentences are built
  // from a trailing figure and a range the card has just disowned, so filling them prints a computed
  // multiple on the face of a card whose own sentence says there is no reliable figure to compute
  // from. One condition on the card's own status: no code list, and it covers every templated field
  // at once, so a field added later cannot quietly reintroduce this. It does not replace the
  // no-headline guard below; it runs before it and leaves a card the narrow guard would have kept
  // exactly as that guard leaves it.
  if (String(d?.status || '') === 'no_range') return { card: d, status: 'none' };
  if (!['normal', 'short'].includes(sr.status) || !fin(sr.close) || !(sr.close > 0) || typeof sr.date !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(sr.date)) return { card: d, status: 'none' };
  const nP = sr.close, rg = d.range && fin(d.range.low) && fin(d.range.high) ? d.range : null;
  const mk = rg ? (nP > rg.high ? 'above' : nP < rg.low ? 'below' : 'inside') : null;
  const b = trow.bases || {};
  const v: Record<string, number | null> = { price: nP, pe: fin(b.eps_base) && b.eps_base > 0 ? nP / b.eps_base : null, pb: fin(b.bvps_base) && b.bvps_base > 0 ? nP / b.bvps_base : null, above_pct: rg && nP > rg.high ? 100 * (nP / rg.high - 1) : null, below_pct: rg && nP < rg.low ? 100 * (1 - nP / rg.low) : null, width: rg ? 100 * (rg.high / rg.low - 1) : null };
  const ref = (r: string): number => {
    const x = r === 'low' ? rg && rg.low : r === 'high' ? rg && rg.high : r === 'base' ? rg && d.range.base : r === 'eps' ? b.eps_base : r === 'bvps' ? b.bvps_base : /^\d+(\.\d+)?$/.test(r) ? +r : null;
    if (typeof x !== 'number' || !fin(x) || !(x > 0)) throw new Error('ref ' + r); return x;
  };
  const num = (x: number | null | undefined, k: string, dec: number, c: string) => { if (x === null || x === undefined || !fin(x)) throw new Error('slot ' + k); return x.toLocaleString('en-US', { minimumFractionDigits: dec, maximumFractionDigits: dec, useGrouping: !!c }); };
  const slot = (k: string, dec: string, c: string, r?: string, leg?: string): string => {
    if (k === 'price') {
      // price slots: 2 decimals for 1 or more; below 1 the real tick decimals (2 to 4), same as card_templates.price_decimals
      const real = (() => { const t = String(+nP.toFixed(4)); return t.includes('.') ? t.split('.')[1].length : 0; })();
      const sp = num(nP, k, nP >= 1 ? 2 : Math.max(2, Math.min(real, 4)), c);
      return sp;   // a whole-number close prints 27.00, same as the top card
    }
    if (k === 'price_date') { const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(sr.date)); if (!m) throw new Error('slot ' + k); return Number(m[3]) + ' ' + ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر'][Number(m[2]) - 1] + ' ' + m[1]; }
    if (k === 'x_vs') return num(nP / ref(r || ''), k, +dec, c);
    if (k === 'pct_vs') return num(100 * Math.abs(nP / ref(r || '') - 1), k, +dec, c);
    if (k === 'mcap') return num(nP * ref(r || ''), k, +dec, c);
    if (k === 'pb_pct' || k === 'pe_pct') { const bs = r ? ref(r) : (k === 'pb_pct' ? b.bvps_base : b.eps_base); if (!fin(bs) || !(bs > 0)) throw new Error('slot ' + k); return num(100 * nP / bs, k, +dec, c); }
    if (k === 'band') { const mp = (d && d.multiples) || {}; const m_ = mp[leg || '']; if (!fin(m_)) throw new Error('slot ' + k); return num(ref(r || '') * m_, k, +dec, c); }
    if (k === 'low' || k === 'high' || k === 'base') return num(ref(k), k, +dec, c);
    if (k === 'mlow' || k === 'mhigh' || k === 'mbase') { const mp = (d && d.multiples) || {}; const m_ = mp[k.slice(1)]; if (!fin(m_)) throw new Error('slot ' + k); return num(m_, k, +dec, c); }
    if (k === 'peer_date') {
      // a whole sentence, not a bare date: the card reads the same whether the date exists or not
      const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String((irow && irow.mult_date) || ''));
      return m ? ('بيانات الأقران بتاريخ ' + m[3] + '/' + m[2] + '/' + m[1] + '.') : PEER_DATE_NULL_AR;
    }
    if (k in v) return num(v[k], k, +dec, c);
    throw new Error('slot ' + k);
  };
  const cond = (c: string): boolean => {
    const toks = c.split(',').map(t => t.trim());
    for (let i = 0; i < toks.length; i++) {
      const tok = toks[i]; let m: RegExpExecArray | null;
      if ((m = /^marker=(above|below|inside)$/.exec(tok))) { if (mk !== m[1]) return false; continue; }
      if ((m = /^gt:([\w.]+)$/.exec(tok))) { if (!(nP > ref(m[1]))) return false; continue; }
      if ((m = /^lt:([\w.]+)$/.exec(tok))) { if (!(nP < ref(m[1]))) return false; continue; }
      if ((m = /^edge=(high|low)$/.exec(tok))) { if (!rg || !(100 * Math.abs(nP / (m[1] === 'high' ? rg.high : rg.low) - 1) <= edgePct)) return false; continue; }
      // far=high|low: the complement of edge. The price is more than EDGE_PCT percent away from that limit (edge-denominated), so the plain above/below sentence prints exactly when the "at the cap/floor" sentence does not. Definition inferred from the data file (every far= sentence is the plain sentence paired with an edge= sentence); awaiting the data engineer's confirmation.
      // Three bands past a limit, gap = abs(close/limit - 1) x 100 (data engineer v4, 1 Dec 2026): edge gap <= edge_pct (5); mid edge_pct < gap < width_pct; far gap >= width_pct (strict, so "smaller than the band width" is always true on a mid line). width_pct is the card's own (d.width_pct, else high/low - 1). The three never fire together and each needs the close beyond that limit.
      // noedge=high|low is "not far in the old 5% sense": the close is on the other side of the limit, or beyond it but within edge_pct.
      // far=low cannot fire on today's rows (below the low the gap is under 100 and every width is over 124); it is kept so the grammar is complete.
      // notedge=high|low: the close is NOT within edge_pct of that limit, either side. Used on the inside sentence so it never prints beside the "close to the cap" sentence.
      if ((m = /^notedge=(high|low)$/.exec(tok))) { if (!rg) return false; if (100 * Math.abs(nP / (m[1] === 'high' ? rg.high : rg.low) - 1) <= edgePct) return false; continue; }
      if ((m = /^(far|mid|noedge)=(high|low)$/.exec(tok))) {
        if (!rg) return false;
        const hi = m[2] === 'high'; const lim = hi ? rg.high : rg.low;
        const gap = hi ? (nP > lim ? 100 * (nP / lim - 1) : -1) : (nP < lim ? 100 * (1 - nP / lim) : -1);
        const w = fin(d.width_pct) && d.width_pct > 0 ? d.width_pct : 100 * (rg.high / rg.low - 1);
        const hit = m[1] === 'far' ? gap >= w : m[1] === 'mid' ? gap > edgePct && gap < w : !(gap > edgePct);
        if (!hit) return false; continue;
      }
      if ((m = /^near:(\d+(?:\.\d+)?)$/.exec(tok))) { if (!(100 * Math.abs(nP / +m[1] - 1) <= nearPct)) return false; continue; }
      if ((m = /^near=(high|low|base)$/.exec(tok))) {
        // near= takes an optional explicit threshold as the next token: near=high,20 means within 20% of the high (otherwise the global near_pct).
        // The percentage is edge-denominated, the same denominator as the sentence's own {above_pct}/{below_pct}, so gate and sentence cannot disagree.
        // 20 is safe only while the guarded field sits on bands wider than 20% in price terms: the narrowest of the four (CIRA) is 124.7%, so every line
        // that prints is a true sentence. On a band narrower than 20% the threshold has to come down to that width (TAQA is 8.7% wide).
        const thr = /^\d+(?:\.\d+)?$/.test(toks[i + 1] || '') ? +toks[++i] : nearPct;
        if (!rg) return false; const r = ref(m[1]); if (100 * Math.abs(nP / r - 1) > thr) return false;
        // tie guard: near a limit only when that limit is the nearest of low, base and high (same for base)
        const dist = Math.abs(nP - r), others = [rg.low, rg.high, ...(fin(d.range.base) ? [d.range.base] : [])].filter(x => x !== r);
        if (!others.every(o => dist < Math.abs(nP - o))) return false; continue;
      }
      if ((m = /^notnear=(high|low|base)$/.exec(tok))) {
        // The exact complement of near=: same ref set, same threshold (near_pct, or the next numeric token as near= takes),
        // same tie guard, inverted - so the near branch and the notnear branch can never both print and never both stay
        // silent. The build has written notnear= since e1e7faf (10 Dec 2026) on four cards (ARCC, AREH, FWRY, JUFO) and
        // this renderer threw on the token, caught its own throw as bad_template and served the stored sentence.
        if (!rg) return false;
        const thrN = /^\d+(?:\.\d+)?$/.test(toks[i + 1] || '') ? +toks[++i] : nearPct;
        const rN = ref(m[1]);
        const withinN = 100 * Math.abs(nP / rN - 1) <= thrN;
        const distN = Math.abs(nP - rN), othersN = [rg.low, rg.high, ...(fin(d.range.base) ? [d.range.base] : [])].filter(x => x !== rN);
        const nearestN = othersN.every(o => distN < Math.abs(nP - o));
        if (withinN && nearestN) return false; continue;
      }
      throw new Error('cond ' + tok);
    }
    return true;
  };
  // schema 1 or a code the engineer lists as uncovered: static direction sentences are hidden when the marker moved since the template
  const legacy = !('conditioned_sentences' in trow) || uncovered;
  const mismatch = legacy && !!rg && !!trow.marker_at_template && trow.marker_at_template !== mk;
  const generic = rg ? 'السعر ' + slot('price', '2', '') + ' ' + (mk === 'above' ? 'فوق' : mk === 'below' ? 'تحت' : 'جوه') + ' النطاق التقريبي (' + f2(rg.low) + ' إلى ' + f2(rg.high) + ').' : '';
  const dirRe = /\{(above_pct|below_pct):\d\}/;
  let hidden = 0;
  // numbers the card carries, plus every value the renderer itself computes into a slot: a computed number is not a
  // typed one, and only a typed number can be unsupported. A numeric REF written inside a slot ({x_vs:2:21.75}) is a
  // typed number too, so it is checked here before it is formatted away.
  const carried = carriedNumbers(d, trow.bases, irow, sr);
  const typedBase: string[] = [];
  const one = (s: string): string => {
    let x = s.replace(IFB, (_m, c, body) => { const ok = cond(c); if (!ok) hidden++; return ok ? body : ''; });
    if (mismatch) { const parts = x.split(/(?<=\.)\s+/); const keep = parts.filter(p => !dirRe.test(p)); hidden += parts.length - keep.length; x = keep.join(' '); }
    x = x.replace(SLOT, (_m, k, dec, c, r, leg) => {
      if (typeof r === 'string' && /^\d+(\.\d+)?$/.test(r)) {
        const rv = parseFloat(r); const ndp = r.indexOf('.') >= 0 ? r.split('.')[1].length : 0;
        if (!carried.some(v => Number(v.toFixed(ndp)) === rv)) typedBase.push(r);
      }
      const got = slot(k, dec, c, r, leg);
      const v = parseFloat(String(got).replace(/,/g, '')); if (isFinite(v)) carried.push(v);
      return got;
    }).replace(/\s{2,}/g, ' ').trim();
    // a clause that starts with the conjunction "و" and became the first sentence of its line: the "و" goes
    if (/^\s*\{\{if:/.test(s) && /^و[\u0621-\u064A]/.test(x)) x = x.slice(1);
    return x;
  };
  const F = trow.fields; const card: any = { ...d, price: nP, price_date: sr.date };
  let curKey = '';   // the field being rendered when a token threw, so the record names the key, not just the card
  try {
    for (const k of ['headline_ar', 'method_ar', 'confidence_ar', 'no_range_reason_ar', 'band_edge_ar']) if (typeof F[k] === 'string') { curKey = k; card[k] = one(F[k]); }
    if (Array.isArray(F.lines_ar)) {
      const keepIdx: number[] = []; const out: string[] = [];
      F.lines_ar.forEach((x: any, i: number) => { if (typeof x !== 'string') { out.push(x); keepIdx.push(i); return; } curKey = 'lines_ar[' + i + ']'; let y = one(x); if (y && i > 0 && !keepIdx.includes(i - 1) && /^و[\u0621-\u064A]/.test(y)) y = y.slice(1); if (y) { out.push(y); keepIdx.push(i); } });
      card.lines_ar = out;
      const pd = d.pending_dividend; if (pd && Number.isInteger(pd.line_index_in_lines_ar)) { const im = trow.index_map && Array.isArray(trow.index_map.lines_ar) ? trow.index_map.lines_ar[pd.line_index_in_lines_ar] : pd.line_index_in_lines_ar; const ni = Number.isInteger(im) ? keepIdx.indexOf(im) : -1; card.pending_dividend = { ...pd, line_index_in_lines_ar: ni }; }
    }
  } catch (e) { noteBadTemplate(d && d.code, curKey, String((e && (e as any).message) || e)); return { card: d, status: 'bad_template' }; }
  // a rendered sentence that prints a figure the card does not carry falls back to that sentence's last published text
  const fellBack: string[] = [];
  if (typedBase.length) noteBadTemplate(d && d.code, 'slot-base', typedBase[0]);
  for (const k of ['headline_ar', 'method_ar', 'confidence_ar', 'band_edge_ar', 'no_range_reason_ar']) {
    const s = card[k]; if (typeof s !== 'string' || !s) continue;
    const bad = unbackedFigures(s, carried); if (!bad.length) continue;
    noteBadTemplate(d && d.code, k, bad[0]); fellBack.push(k);
    if (typeof d[k] === 'string' && String(d[k]).trim()) card[k] = d[k]; else delete card[k];
  }
  if (Array.isArray(card.lines_ar)) {
    card.lines_ar = card.lines_ar.map((s: any, i: number) => {
      if (typeof s !== 'string' || !s) return s;
      const bad = unbackedFigures(s, carried); if (!bad.length) return s;
      noteBadTemplate(d && d.code, 'lines_ar[' + i + ']', bad[0]); fellBack.push('lines_ar[' + i + ']');
      const prev = Array.isArray(d.lines_ar) ? d.lines_ar[i] : undefined;
      return typeof prev === 'string' && prev.trim() ? prev : null;
    }).filter((s: any) => s !== null);
  }
  if (fellBack.length) card.basis_fallback = fellBack;
  if ([card.headline_ar, card.method_ar, card.confidence_ar, card.band_edge_ar, ...(card.lines_ar || [])].some((s: any) => typeof s === 'string' && /\{\{|\{\w+:\d/.test(s))) { noteBadTemplate(d && d.code, 'rendered-text', 'unfilled placeholder'); return { card: d, status: 'bad_template' }; }
  // a template that resolves to no headline cannot speak for this card: keep the card's own headline and lines.
  // without this the template's static lines overwrite a held card's own sentences and the headline empties out,
  // which is how ROTO printed "reason not recorded" over a file that carried the reason.
  if (!String(card.headline_ar || '').trim() && typeof d.headline_ar === 'string' && d.headline_ar.trim()) {
    card.headline_ar = d.headline_ar;
    if (Array.isArray(d.lines_ar)) card.lines_ar = d.lines_ar;
    // the method line belongs to the same card: a template that cannot headline it cannot describe its method either
    if (typeof d.method_ar === 'string' && d.method_ar.trim()) card.method_ar = d.method_ar;
  }
  if (rg && typeof F.headline_ar === 'string' && !String(card.headline_ar || '').trim()) card.headline_ar = generic;
  else if (mismatch && typeof card.headline_ar === 'string' && hidden && !card.headline_ar.includes(generic) && !/\d/.test(card.headline_ar.replace(/\([^)]*\)/g, ''))) card.headline_ar = generic;
  const nPct = mk === 'above' ? +(100 * (nP / rg!.high - 1)).toFixed(1) : mk === 'below' ? +(100 * (1 - nP / rg!.low)).toFixed(1) : null;
  if (rg) { card.price_marker = mk; card.above_range_flag = mk === 'above'; card.above_range_pct = mk === 'above' ? nPct : null; if ('below_range_pct' in d) card.below_range_pct = mk === 'below' ? nPct : null; }
  const m = multipleOf(irow, sr);
  const hh = holdHeadline(card, m, nP, mk, mk === 'above' && rg ? 100 * (nP / rg.high - 1) : null);
  if (hh) { card.headline_ar = hh; card.hold_headline = 'market_vs_peers'; return { card, status: 'ok', hold: true, hidden }; }
  if (rg && nP / rg.high - 1 > 1) { card.hold_no_headline = true; return { card, status: 'hold_no_headline', hold: true, hidden }; }
  return { card, status: 'ok', hold: false, hidden };
}
export async function applyTemplatePb(code: string, d: any): Promise<any> {
 if(guarded(code)&&!piloted(code)){const si=await loadStoreIndex().catch(()=>null);const rw0=si&&si.rows&&si.rows[code];const f=rw0&&rw0.status==='flagged'&&rw0.valuation_clear!==true;return {...safeLegacy({...d,code}),...(f?{hold_flagged:true}:{})};}
  try {
    if (!d || typeof d !== 'object') return d;
    const si0 = await loadStoreIndex(); const sr0 = si0 && si0.rows && si0.rows[code]; if (sr0 && sr0.status === 'flagged' && sr0.valuation_clear !== true) return flaggedCard(d, sr0);
    // v69: templates apply to every code that has a templated row, not only the pilot. A code without one,
    // or a build where the template file is missing, keeps today's card (fillTemplatePb returns status 'none').
    if ((window as any).__egxMultOff) return d;
    const [tp, inp, si] = await Promise.all([loadTemplates(code), loadInputs(), loadStoreIndex()]);
    const r = fillTemplatePb(d, tp && tp.rows && tp.rows[code], si && si.rows && si.rows[code], inp && inp.rows && inp.rows[code], tp && fin(tp.near_pct) ? tp.near_pct : 10, !!(tp && Array.isArray(tp.uncovered_codes) && tp.uncovered_codes.indexOf(code) >= 0), tp && fin(tp.edge_pct) ? tp.edge_pct : EDGE_PCT);
    return r.card;
  } catch { return d; }
}

// Flagged stock (store status): the close itself is under review, so the decision card is withheld until it is confirmed. Applies to every code, not only the pilot.
export function flaggedCard(d: any, sr: any): any {
  if (!d || typeof d !== 'object' || !sr || sr.status !== 'flagged' || !d.range || !fin(d.range.low) || !fin(d.range.high)) return d;
  return { ...d, hold_flagged: true };
        }
