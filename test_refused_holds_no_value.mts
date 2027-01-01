// A RECORD THAT IS REFUSED MUST NOT CARRY A NUMBER (main, 1 January 2027).
// Four records held a numeric value under status "refused" - AIH, AMPI, ALUM, ARCC - and none of them at limb level, so
// a check on the limbs would have missed all four. A value under a refusal is a number waiting to print with nothing
// behind it: the card refuses it, so no reader sees it, and the moment the refusal is lifted it prints.
// The status is the thing to test, not the limb.
import { readFileSync } from 'node:fs';
const cr = JSON.parse(readFileSync(new URL('./fairvalue/capital_returns.json', import.meta.url), 'utf8'));
let fails = 0;
const t = (n: string, ok: any, d?: any) => { if (ok) console.log('PASS ' + n); else { fails++; console.log('FAIL ' + n + (d !== undefined ? ' :: ' + JSON.stringify(d).slice(0, 400) : '')); } };

const refused = Object.entries(cr).filter(([, r]: any) => r && typeof r === 'object' && String(r.status || '').toLowerCase() === 'refused');
const num = (x: any) => typeof x === 'number' && isFinite(x);
const holders = refused.filter(([, r]: any) => num(r?.roce?.value) || num(r?.fcf?.value))
  .map(([c, r]: any) => ({ code: c, roce: r?.roce?.value ?? null, fcf: r?.fcf?.value ?? null }));

t('the record file has refused records to judge', refused.length > 0, refused.length);
t('no refused record carries a numeric roce or fcf value', holders.length === 0, holders);
console.log('refused records: ' + refused.length + ', holding a value: ' + holders.length);
console.log(fails ? 'FAILURES: ' + fails : 'ALL PASS');
process.exit(fails ? 1 : 0);
