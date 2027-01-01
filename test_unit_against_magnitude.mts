// A UNIT AGAINST ITS OWN MAGNITUDE, AND AGAINST ITS OWN TRACE (main, 2 January 2027).
// Seven records were labelled "millions EGP" while carrying pound-scale figures. MASR's ROCE numerator is
// 2,460,455,237 and its free cash flow 946,140,061: in millions those are 2.4 quadrillion and 946 trillion pounds,
// which is not a number any Egyptian company prints. The figures are pounds and the label was the thing that was
// wrong - found without opening a document, by putting the unit beside the numbers under it.
//
// Two arms, because a label can be contradicted two ways:
//   (a) MAGNITUDE - a record labelled millions carrying a figure of a thousand million or more.
//   (b) TRACE - a record labelled millions whose own unit_source says the statement header is in pounds, with no
//       statement that the figures were divided. AIFI's said "read from the statement header (جنيه مصرى); served in
//       millions of EGP": the trace was read correctly and then a claim was appended to it.
// Neither arm proves what the unit IS. Both prove the record contradicts itself, which is enough to stop it printing.
import { readFileSync } from 'node:fs';
const cr = JSON.parse(readFileSync(new URL('./fairvalue/capital_returns.json', import.meta.url), 'utf8'));
let fails = 0;
const t = (n: string, ok: any, d?: any) => { if (ok) console.log('PASS ' + n); else { fails++; console.log('FAIL ' + n + (d !== undefined ? ' :: ' + JSON.stringify(d).slice(0, 400) : '')); } };

const MILLION = 1e9;                       // a thousand million: at this size "millions" means a trillion pounds
const num = (x: any) => typeof x === 'number' && isFinite(x);
const biggest = (rec: any) => {
  const out: [string, number][] = [];
  const walk = (o: any, p: string) => {
    if (!o || typeof o !== 'object') return;
    for (const [k, v] of Object.entries(o)) {
      // figures_not_to_be_used_as_numerator is a note ABOUT a printed figure, not a value the card serves - BONY
      // carries 1,808,283,518 there under an explicit "do not use this" and its record is off limits by standing
      // instruction. A magnitude test reads served values, so it does not walk into that object.
      if (/figures_not_to_be_used/.test(p + k)) continue;
      if (num(v) && /value|ocf|capex|numerator|base|operating_profit|capital_employed|prior/.test(k)) out.push([p + k, v as number]);
      else if (v && typeof v === 'object') walk(v, p + k + '.');
    }
  };
  walk(rec, '');
  return out.sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]))[0];
};

const magnitude: any[] = [], trace: any[] = [];
let labelled = 0;
for (const [code, rec] of Object.entries(cr)) {
  if (!rec || typeof rec !== 'object') continue;
  const r: any = rec;
  const unit = String(r.unit || '');
  if (!/million/i.test(unit)) continue;
  labelled++;
  const top = biggest(r);
  if (top && Math.abs(top[1]) >= MILLION) magnitude.push({ code, unit, field: top[0], value: top[1] });
  // (b) only bites when the record also carries a figure too big to be in millions: a trace that names a pounds
  // header is weak evidence on its own (seventeen records carry that sentence as boilerplate), but a trace that
  // names pounds AND a figure of a million or more is a record that cannot be in millions whichever half you read.
  const src = String(r.unit_source || '');
  const namesPounds = /جنيه مصرى|جنيه مصري|\bEGP\b/.test(src);
  const saysDivided = /divided|قسمت|مقسوم|بالقسمة/.test(src);
  const tooBigForMillions = top && Math.abs(top[1]) >= 1e6;
  if (namesPounds && !saysDivided && tooBigForMillions) trace.push({ code, unit, field: top[0], value: top[1], unit_source: src.slice(0, 100) });
}

t('records labelled in millions are judged', labelled > 0, labelled);
t('no record labelled millions carries a figure of a thousand million or more', magnitude.length === 0, magnitude);
t('no record labelled millions names a pounds header without saying the figures were divided', trace.length === 0, trace);
console.log('labelled millions: ' + labelled + ', magnitude contradictions: ' + magnitude.length + ', trace contradictions: ' + trace.length);
console.log(fails ? 'FAILURES: ' + fails : 'ALL PASS');
process.exit(fails ? 1 : 0);
