// The catalogue pins: every shape this app rewrites carries its ratio at the store close and its percentage computed in
// one step. Run from the repo root: npx tsx test_v103_catalogue.mts
// A shape that is removed from the catalogue stops being rewritten, so its assertion below fails on the untouched text.
// The scenario guard is pinned twice: a sentence whose printed percentage is the double-rounded value of its own price
// (the DTPP 287 that its pair gives 286) must still be repaired, and one whose percentage disagrees by more must be left
// exactly as it is.
import fs from 'fs';
(globalThis as any).window = {};
(globalThis as any).fetch = async (u: string) => { const p = String(u).split('?')[0]; return fs.existsSync(p) ? { ok: true, json: async () => JSON.parse(fs.readFileSync(p, 'utf8')) } : { ok: false }; };
const M = await import('./multiples.ts');
let bad = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : JSON.stringify(x)); if (!c) bad++; };
const EPS = 7.2388, BV = 13.48, CLOSE = 52.88, DATE = '2026-12-24', SRC = 'TradingView';
const r1 = (b: number) => (Math.round(CLOSE / b * 10) / 10).toFixed(1);
const p0 = (b: number) => String(Math.round(Math.abs(100 * (CLOSE / b - 1))));
const B = { eps: EPS, bvps: BV };
const rw = (s: string) => M.rewriteSentenceAt(s, B, CLOSE, DATE, SRC, [57.32, 52.1]).text;
const m: any = { method: 'pe', value: CLOSE / EPS, base: EPS, baseDate: '2026-11-26', close: CLOSE, closeDate: DATE, src: SRC };
const text = (s: string) => M.rewriteText(s, m, BV);

// 1. the legacy shapes, each carrying its own base
{
  const a = text('السعر 57.32 مقابل ربح سنة محسوب 7.2388 (النسبة 7.9)');
  t('S1 «مقابل ربح سنة محسوب … (النسبة N)» prints close/EPS at the close', a.includes('السعر ' + CLOSE.toFixed(2)) && a.endsWith('(النسبة ' + r1(EPS) + ')'), a);
  const b = text('السعر 57.32 مقابل قيمة دفترية 13.48 (النسبة 4.3)');
  t('S2 «مقابل قيمة دفترية … (النسبة N)» prints close/BV at the close', b.endsWith('(النسبة ' + r1(BV) + ')'), b);
  const c = text('(7.2388 جنيه للسهم) بيمثل حوالي 12.6% من السعر');
  t('S3 the earnings share of price is base/close in one step', c.includes('حوالي ' + (100 * EPS / CLOSE).toFixed(1) + '% من السعر'), c);
  const d = text('القيمة السوقية للشركة عند السعر ده حوالي 1284.0 مليون جنيه (57.32 على 22,400,000 سهم المطبوعين)');
  t('S4 the market cap is close x shares', d.includes('حوالي ' + (CLOSE * 22400000 / 1e6).toFixed(1) + ' مليون') && d.includes(CLOSE.toFixed(2) + ' على 22,400,000'), d);
}
// 2. the three shapes that carried the frozen numbers, with the base printed in the sentence
{
  const a = rw('السعر حوالي 4.3 مرة القيمة الدفترية 13.48.');
  t('S5 «حوالي N مرة القيمة الدفترية B» = round(close/B, 1)', a.includes('حوالي ' + r1(BV) + ' مرة القيمة الدفترية 13.48') && !a.includes('4.3 مرة'), a);
  const b = rw('السعر حوالي 4.3 على القيمة الدفترية 13.48.');
  t('S6 «حوالي N على القيمة الدفترية B» = round(close/B, 1)', b.includes('حوالي ' + r1(BV) + ' على القيمة الدفترية 13.48'), b);
  const c = rw('السعر حوالي 7.9 مرة ربح السنة المحسوب 7.24.');
  t('S7 «حوالي N مرة ربح السنة المحسوب B» = round(close/EPS, 1)', c.includes('حوالي ' + r1(EPS) + ' مرة ربح السنة المحسوب 7.24'), c);
  const d = rw('السعر حوالي 7.9 مرة ربح السنة (7.24).');
  t('S8 the same shape with the base in parentheses', d.includes('حوالي ' + r1(EPS) + ' مرة ربح السنة (7.24)'), d);
}
// 3. the card line that printed 7.4 and 4.0 at 52.10, frozen at a third price
{
  const s = 'السعر 52.10 (10 ديسمبر 2026) يعني حوالي 7.4 على الربح المحوّل لسنة، وحوالي 4.0 على القيمة الدفترية 13.48.';
  const a = rw(s);
  t('S9 the card line prints close/EPS and close/BV, and the close with its own date',
    a.includes('السعر ' + CLOSE.toFixed(2) + ' (24 ديسمبر 2026)') && a.includes('حوالي ' + r1(EPS) + ' على الربح المحوّل لسنة') && a.includes('حوالي ' + r1(BV) + ' على القيمة الدفترية 13.48'), a);
  t('S9b the card line is repaired although its ratios do not reproduce at its printed price (they agree with each other)', a !== s && !a.includes('7.4'), a);
}
// 4. the scenario guard: a drifted percentage is repaired, a disagreeing one is left alone
{
  const s = 'السعر 52.10 أقل من الحالة الأساسية (58.34) بحوالي -11%، وأعلى من الحالة الأصعب (44.51) بحوالي 17%، وأقل من الحالة الأحسن (77.42) بحوالي 33%، وأعلى من حالة مستوى ربح 2025 (19.21) بحوالي 171%، وأعلى من القيمة الدفترية (13.48) بحوالي 287%.';
  const a = rw(s);
  const want = (base: number) => 'حوالي ' + p0(base) + '%';
  t('S10 every scenario percentage is one step from the close (' + [58.34, 44.51, 77.42, 19.21, 13.48].map(b => p0(b)).join(', ') + ')',
    a.includes('السعر ' + CLOSE.toFixed(2)) && [58.34, 44.51, 77.42, 19.21, 13.48].every(b => a.includes(want(b))), a);
  t('S10b the printed 287 was the double-rounded value of 286 at the printed price, and the sentence is repaired rather than skipped', a !== s && !a.includes('287%'), a);
  t('S10c the direction words follow the close (52.88 is above the low case and below the high case)',
    a.includes('أقل من الحالة الأساسية (58.34)') && a.includes('أعلى من الحالة الأصعب (44.51)') && a.includes('أقل من الحالة الأحسن (77.42)') && !a.includes('-11%') && a.includes('السعر 52.88'), a);
  const wrong = 'السعر 81.70 أعلى من الحالة الأساسية (24.52) بحوالي 99%، وأعلى من حالة x (10.05، للمقارنة بس) بحوالي 713%، وأعلى من القيمة الدفترية (16.67) بحوالي 390%.';
  t('S11 a percentage that disagrees with its own price leaves the sentence exactly as it is', M.rewriteSentenceAt(wrong, B, CLOSE, DATE, SRC, [57.32, 52.1]).text === wrong);
}
// 5. nothing is touched when the base in the sentence is not the stored base
{
  const s = 'السعر حوالي 4.3 مرة القيمة الدفترية 21.24.';
  t('S12 a sentence whose printed base is a different book value is not relabelled', rw(s) === s, rw(s));
}
// 5b. the shape that names its base before the ratio, and the model clause beside it that must not move
{
  const a = M.rewriteSentenceAt('سعر السهم على القيمة الدفترية (15.43): السعر حوالي 0.92 مرة الدفترية، وحسابنا الأساسي حوالي 0.35 مرة.', B, CLOSE, DATE, SRC, [14.2]).text;
  t('S13 the base-before shape prints close/printed-base at the printed precision, and the model clause beside it is untouched', a.includes('حوالي ' + (Math.round(CLOSE / 15.43 * 100) / 100).toFixed(2) + ' مرة الدفترية') && a.includes('وحسابنا الأساسي حوالي 0.35 مرة'), a);
  const b = M.rewriteSentenceAt('سعر السهم على القيمة الدفترية 7.20 حوالي 0.57 مرة.', B, CLOSE, DATE, SRC, [4.1]).text;
  t('S14 the same shape with the base outside parentheses and no noun after مرة', b.includes('حوالي ' + (Math.round(CLOSE / 7.2 * 100) / 100).toFixed(2) + ' مرة'), b);
  const c = M.rewriteSentenceAt('سعر السهم على القيمة الدفترية (26.16) حوالي 1.03 مرة.', B, CLOSE, DATE, SRC, [1.0]).text;
  t('S15 a ratio with no price and no named price to check it against is left alone', c === 'سعر السهم على القيمة الدفترية (26.16) حوالي 1.03 مرة.', c);
}

// 5c. the parse itself, exposed for the batch tests and used inside the card guard
{
  const f = M.ratioFigures('السعر 52.10 (10 ديسمبر 2026) يعني حوالي 7.4 على الربح المحوّل لسنة، وحوالي 4.0 على القيمة الدفترية 13.48.', B);
  t('S16 ratioFigures parses the card line into two ratios on the two stored bases', f.length === 2 && f[0].base === EPS && f[0].earn === true && f[1].base === BV && f[1].earn === false, f);
}

// 6. the whole card through the path the page uses
{
  const pb = JSON.parse(fs.readFileSync('studies_rest/studies_rest/pb/DTPP.json', 'utf8'));
  const si = JSON.parse(fs.readFileSync('store/index.json', 'utf8')).rows.DTPP;
  const inp = JSON.parse(fs.readFileSync('fairvalue/ui_inputs.json', 'utf8')).rows.DTPP;
  const mm = M.multipleOf(inp, si);
  const out = M.repricePb(pb, mm, null);
  const all = [out.card.headline_ar, ...(out.card.lines_ar || [])].join(' | ');
  t('C1 the pilot card reprices at the store close and nothing is left unreconciled', out.status === 'ok' && out.left.length === 0 && out.card.price === si.close && out.card.price_date === si.date, [out.status, out.left]);
  // 31 December 2026: C2 and C3 were pinned to the 10 December close - C2 demanded the ratio at 52.10 and C3
  // FORBADE «7.4 على», which is the CORRECT ratio at today's 53.53. A test that forbids correctness is red on every
  // day the price moves. Both now assert the relationship, so they are true at every price and fail only when a
  // sentence disagrees with its own numbers.
  const p1 = (x: number) => Math.round(x * 10) / 10;
  const printedPrices = [...all.matchAll(/\u0627\u0644\u0633\u0639\u0631\s+([\d.,]+)/g)].map(m => Number(m[1].replace(/,/g, '')));
  const mEarn = all.match(/\u062d\u0648\u0627\u0644\u064a\s+([\d.]+)\s+\u0639\u0644\u0649\s+\u0627\u0644\u0631\u0628\u062d\s+\u0627\u0644\u0645\u062d\u0648\u0651\u0644\s+\u0644\u0633\u0646\u0629/);
  const mBook = all.match(/\u062d\u0648\u0627\u0644\u064a\s+([\d.]+)\s+\u0639\u0644\u0649\s+\u0627\u0644\u0642\u064a\u0645\u0629\s+\u0627\u0644\u062f\u0641\u062a\u0631\u064a(?:ة|ه)\s+([\d,]+(?:\.\d+)?)/);
  t('C2 the multiple a card prints is its own printed price over its own printed base',
    printedPrices.length > 0 && !!mEarn && !!mBook
      && printedPrices[0] === Number(si.close.toFixed(2))
      && Number(mEarn[1]) === p1(printedPrices[0] / inp.eps_base)
      && Number(mBook[1]) === p1(printedPrices[0] / Number(mBook[2].replace(/,/g, ''))),
    all);
  t('C3 no sentence in the card prints a price other than the price its own sentence prints first',
    printedPrices.length > 0 && printedPrices.every(x => x === printedPrices[0]), all);
}
// A whole-number close must not double the decimals of the price the card already prints: with the bare integer ahead of
// the two-decimal form in the price alternation, AMOC's own card came out «السعر 11.00.00» (also ARCC and TANM). Pinned on
// the real card, because the pilot's own close (52.88) cannot show it.
{
  const pb = JSON.parse(fs.readFileSync('studies_rest/studies_rest/pb/AMOC.json', 'utf8'));
  const si = JSON.parse(fs.readFileSync('store/index.json', 'utf8')).rows.AMOC;
  const inp = JSON.parse(fs.readFileSync('fairvalue/ui_inputs.json', 'utf8')).rows.AMOC;
  const out = M.repricePb(pb, M.multipleOf(inp, si), inp && inp.bvps_base != null ? inp.bvps_base : null);
  const all = [out.card.headline_ar, ...(out.card.lines_ar || [])].join(' | ');
  t('D1 a whole-number close keeps the printed price at its own precision, never 11.00.00', !/(\d+\.\d+)\.\d+/.test(all), all.slice(0, 300));
}
// The two shapes whose base the sentence names itself. GSSC's sentence is already true at tonight's close and must be
// left exactly as it is, and must move when the close moves; SCFM's names its base and prints no price, so the old ratio
// is the only thing that can be checked, and it is repaired at the close against that named base.
{
  const B: any = { eps: 20.51, bvps: 51 };
  const g = 'يعني القيمة الدفترية للسهم حوالي 51 جنيه والسعر أعلى منها بحوالي 4.4 مرة.';
  const same = M.rewriteSentenceAt(g, B, 226.21, '2026-12-24', 'TradingView');
  const up = M.rewriteSentenceAt(g, B, 250, '2026-12-24', 'TradingView');
  t('D2 GSSC: a true ratio is left alone, and recomputed at a moved close', !same.changed && up.changed && up.text.includes('4.9 مرة'), [same, up.text]);
  const s2 = 'مكرر الربح على ربح سنة 2025 (6.071 مليون، ربح سهم 1.012) يبقى 206.6 مرة، وده مش داخل في المقارنة.';
  const r2 = M.rewriteSentenceAt(s2, { eps: 18.305, bvps: null } as any, 183.7, '2026-12-24', 'TradingView');
  t('D3 SCFM: a ratio with its base named and no price of its own is recomputed at the close', r2.changed && r2.text.includes('يبقى 181.5 مرة') && !r2.text.includes('206.6'), r2.text);
  const pb = JSON.parse(fs.readFileSync('studies_rest/studies_rest/pb/SCFM.json', 'utf8'));
  const si = JSON.parse(fs.readFileSync('store/index.json', 'utf8')).rows.SCFM;
  const inp = JSON.parse(fs.readFileSync('fairvalue/ui_inputs.json', 'utf8')).rows.SCFM;
  const out = M.repricePb(pb, M.multipleOf(inp, si), inp && inp.bvps_base != null ? inp.bvps_base : null);
  const all = [out.card.headline_ar, ...(out.card.lines_ar || [])].join(' | ');
  t('D4 SCFM card: repaired whole, nothing left unreconciled, no 206.6 anywhere on it', out.status === 'ok' && out.left.length === 0 && !all.includes('206.6'), [out.status, out.left]);
}
// R2: a sentence that prints the close it was computed at must move that close AND its date with the ratio. The test
// moves the close and asserts all three follow - a pattern that matches is not the same as a pair that cannot separate.
{
  const B: any = { eps: 18.305, bvps: null };
  const sen = 'مكرر الربح على ربح سنة 2025 (6.071 مليون، ربح سهم 1.012) على إقفال 183.70 جنيه في 24 ديسمبر 2026 يبقى 181.5 مرة، وده مش داخل في المقارنة.';
  const same = M.rewriteSentenceAt(sen, B, 183.7, '2026-12-24', 'TradingView');
  const moved = M.rewriteSentenceAt(sen, B, 200, '2026-12-28', 'TradingView');
  t('D5 R2: the price, its date and the ratio move together and none stays behind',
    !same.changed && moved.changed && moved.text.includes('إقفال 200.00 جنيه') && moved.text.includes('28 ديسمبر 2026') && moved.text.includes('يبقى 197.6 مرة') && !moved.text.includes('183.70') && !moved.text.includes('181.5'),
    [same.changed, moved.text]);
}
// The date beside a price is written either «(24 ديسمبر 2026)» or «(إقفال 24 ديسمبر 2026)». A pattern that knew only the
// first appended its own tag to the second and printed two dates in one sentence, and the first version of this fix then
// stripped the word «إقفال» instead. Both are pinned here on GRCA's real sentence.
{
  const B: any = { eps: null, bvps: 7.74 };
  const sen = 'السعر 30.43 (إقفال 24 ديسمبر 2026) بيساوي حوالي 3.93 مرة القيمة الدفترية 7.74.';
  const same = M.rewriteSentenceAt(sen, B, 30.43, '2026-12-24', 'TradingView');
  const moved = M.rewriteSentenceAt(sen, B, 32, '2026-12-28', 'TradingView');
  t('D6 a date that already carries «إقفال» is refreshed in place, never duplicated and never stripped',
    !same.changed && moved.changed && moved.text.includes('(إقفال 28 ديسمبر 2026)') && moved.text.includes('32.00') && moved.text.includes('4.13 مرة') && (moved.text.match(/ديسمبر/g) || []).length === 1,
    [same.changed, moved.text]);
}
process.exit(bad ? 1 : 0);
