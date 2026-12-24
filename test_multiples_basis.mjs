// A rendered sentence that prints a figure the card does not carry falls back to that sentence's last published
// text, and says so. The case is MPRC's 21.75: printed twice inside one line, carried nowhere on the card.
import { build } from 'esbuild';
import { writeFileSync, mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import assert from 'node:assert';

const dir = mkdtempSync(join(tmpdir(), 'multbasis-'));
const out = join(dir, 'multiples.mjs');
await build({ entryPoints: ['multiples.ts'], bundle: true, format: 'esm', platform: 'node', outfile: out, logLevel: 'silent' });
const M = await import('file://' + out);

const sr = { status: 'normal', close: 38.05, date: '2026-12-10' };
const irow = { mult_date: null };
const base = {
  code: 'ZZTEST',
  status: 'range',
  range: { low: 32.0, base: 49.2, high: 71.9 },
  multiples: { low: 8.9, base: 13.7, high: 20.0 },
  price: 38.05,
  price_date: '2026-12-10',
  headline_ar: 'السعر 38.05 جوه النطاق.',
  method_ar: 'الطريقة القديمة.',
  confidence_ar: 'ثقة قديمة.',
  lines_ar: ['السطر القديم الأول.', 'السطر القديم التاني.'],
};

function row(lines, bases = {}) {
  return { templated: true, fields: { headline_ar: 'السعر {price:2} جوه النطاق.', method_ar: 'الطريقة الجديدة.', confidence_ar: 'ثقة جديدة.', lines_ar: lines }, bases };
}

// 1. an unbacked figure in a line: that line keeps its last published text, the rest of the card renders
M.clearBadTemplates();
{
  const d = JSON.parse(JSON.stringify(base));
  const r = M.fillTemplatePb(d, row(['السطر الجديد الأول.', 'السعر حوالي 1.79 مرة القيمة الدفترية للسهم 21.75.']), sr, irow);
  assert.equal(r.status, 'ok', 'the card still renders');
  assert.equal(r.card.lines_ar[0], 'السطر الجديد الأول.', 'the clean line renders fresh');
  assert.equal(r.card.lines_ar[1], 'السطر القديم التاني.', 'the failing line falls back to its last published text');
  assert.deepEqual(r.card.basis_fallback, ['lines_ar[1]']);
  const bad = M.badTemplates();
  assert.equal(bad.length, 1, JSON.stringify(bad));
  assert.equal(bad[0].token, '1.79');
  assert.equal(bad[0].key, 'lines_ar[1]');
}

// 2. the same sentence with the figure carried by the card renders as written
M.clearBadTemplates();
{
  const d = JSON.parse(JSON.stringify(base));
  const r = M.fillTemplatePb(d, row(['القيمة الدفترية للسهم 21.75 جنيه حسب القوائم.'], { bvps_base: 21.75 }), sr, irow);
  assert.equal(r.card.lines_ar[0], 'القيمة الدفترية للسهم 21.75 جنيه حسب القوائم.');
  assert.equal(M.badTemplates().length, 0);
}

// 3. a slot-only sentence is never checked: the renderer computed the number, nobody typed it
M.clearBadTemplates();
{
  const d = JSON.parse(JSON.stringify(base));
  const r = M.fillTemplatePb(d, row(['السعر حوالي {x_vs:2:high} مرة القيمة الدفترية.']), sr, irow);
  assert.equal(M.badTemplates().length, 0, JSON.stringify(M.badTemplates()));
  assert.ok(r.card.lines_ar[0].includes('0.53'), r.card.lines_ar[0]);
}

// 4. a year and a day of a month are not figures
M.clearBadTemplates();
{
  const d = JSON.parse(JSON.stringify(base));
  const r = M.fillTemplatePb(d, row(['القوائم في 30 سبتمبر 2026، والفحص اتعمل.']), sr, irow);
  assert.equal(M.badTemplates().length, 0, JSON.stringify(M.badTemplates()));
}

// 5. a scale change is not truncation: a carried 12,970,000,000 printed as 12,970 falls back
M.clearBadTemplates();
{
  const d = JSON.parse(JSON.stringify(base));
  d.lines_ar = ['السطر القديم.'];
  const r = M.fillTemplatePb(d, { templated: true, fields: { headline_ar: 'السعر {price:2} جوه النطاق.', lines_ar: ['الأرباح 12,970 مليون جنيه.'] }, bases: { profit: 12970000000 } }, sr, irow);
  assert.equal(r.card.lines_ar[0], 'السطر القديم.', 'a figure three orders of magnitude smaller than the carried one falls back');
  assert.equal(M.badTemplates().length, 1, JSON.stringify(M.badTemplates()));
}

// 6. the same figure truncated across decimals still renders
M.clearBadTemplates();
{
  const d = JSON.parse(JSON.stringify(base));
  const r = M.fillTemplatePb(d, { templated: true, fields: { headline_ar: 'السعر {price:2} جوه النطاق.', lines_ar: ['صافي الربح 15.481 مليون جنيه.'] }, bases: { profit_m: 15.481901 } }, sr, irow);
  assert.equal(r.card.lines_ar[0], 'صافي الربح 15.481 مليون جنيه.');
  assert.equal(M.badTemplates().length, 0, JSON.stringify(M.badTemplates()));
}

// The gate counts a suite by its PASS lines: reaching this line means every assert above held, so it is the verdict
// stated in the form the gate can read (24 December 2026, the day a green-by-hand suite outside the list proved nothing).
console.log('PASS multiples basis guard: 6 cases, every assert held');
