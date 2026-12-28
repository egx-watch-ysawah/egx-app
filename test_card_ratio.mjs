// node --experimental-vm-modules is not needed: build the module first.
//   ./node_modules/.bin/esbuild cardtext.ts --format=esm --outfile=.tmp_cardtext.mjs && node test_card_ratio.mjs
import { fixBookRatio } from './.tmp_cardtext.mjs';  // built by the run line in the header
import fs from 'fs';
let pass = 0, fail = 0;
const eq = (name, got, want) => { if (got === want) { pass++; } else { fail++; console.log('FAIL', name, '\n  got :', got, '\n  want:', want); } };

// 1. the case that started it: a multiple that disagrees with the price and book printed beside it
eq('GRCA stale-ratio input is recomputed',
  fixBookRatio('السعر 30.43 (إقفال 24 ديسمبر 2026) بيساوي حوالي 3.93 مرة القيمة الدفترية 7.74.'),
  'السعر 30.43 (إقفال 24 ديسمبر 2026) بيساوي حوالي 3.93 مرة القيمة الدفترية 7.74.');
eq('a wrong multiple is corrected to price/book',
  fixBookRatio('السعر 30.73 (إقفال 27 ديسمبر 2026) بيساوي حوالي 3.93 مرة القيمة الدفترية 7.74.'),
  'السعر 30.73 (إقفال 27 ديسمبر 2026) بيساوي حوالي 3.97 مرة القيمة الدفترية 7.74.');
// 2. the possessive shape and the "على دفترية" shape
eq('possessive shape corrected',
  fixBookRatio('السعر 34.32 بيساوي حوالي 1.2 مرة قيمته الدفترية 22.95.'),
  'السعر 34.32 بيساوي حوالي 1.50 مرة قيمته الدفترية 22.95.');
eq('DAPH shape corrected',
  fixBookRatio('السعر 77.78 يعني حوالي 2.82 مرة الدفترية على دفترية 24.0 جنيه، والمقارنة بـ 12 شركة'),
  'السعر 77.78 يعني حوالي 3.24 مرة الدفترية على دفترية 24.0 جنيه، والمقارنة بـ 12 شركة');
// 3. no book printed on the line: nothing to compute from, so the line is left alone
const noBook = 'السعر 12.88 يعني حوالي 0.69 مرة القيمة الدفترية، وحوالي 13.3 مرة الربح المحوّل لسنة';
eq('a line with no book printed is untouched', fixBookRatio(noBook), noBook);
// 4. a peer table naming other companies is untouched
const peers = 'المقارنة بـ 12 شركة: من 1.37 مرة (الربع الأول) لـ 1.783 مرة';
eq('a peer line is untouched', fixBookRatio(peers), peers);
// 5. a line that is already right is not rewritten
const right = 'السعر 34.32 بيساوي حوالي 1.5 مرة قيمته الدفترية 22.95.';
eq('a correct line is returned unchanged', fixBookRatio(right), right);

// WIRING: the fixer must be applied where each path draws a card's lines. A function that is right and called
// nowhere is the fault this file exists to prevent.
const paths = {
  'fv6.tsx': /fixBookRatio\(tidy\(l\)\)/,
  'ui2026/ClosedValuation.tsx': /fixBookRatio\(l\)/,
  'ui2026/DecisionCard.tsx': /\.map\(String\)\.map\(fixBookRatio\)/,
};
for (const [f, re] of Object.entries(paths)) {
  const s = fs.readFileSync(f, 'utf8');
  eq('wired in ' + f, re.test(s) && /import \{ fixBookRatio \}/.test(s), true);
}
console.log(`\n${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
