// The re-read list must be countable, and it must not drift from the data.
// A list that names a code the data no longer has, or whose fraction does not
// reproduce the percentage it sits beside, has stopped describing the world.
import { readFileSync } from 'node:fs';
const rd = (p: string) => JSON.parse(readFileSync(new URL('./' + p, import.meta.url), 'utf8'));
const lst = rd('fairvalue/roce_reread_list.json');
const cr = rd('fairvalue/capital_returns.json');
const rows: any[] = lst.entries;
let fails = 0;
const t = (n: string, ok: any, d?: any) => { if (ok) console.log('PASS ' + n); else { fails++; console.log('FAIL ' + n + (d !== undefined ? ' :: ' + JSON.stringify(d).slice(0, 300) : '')); } };

t('the list carries entries', rows.length > 0, rows.length);
t('the count it states is the count it holds', lst.counts.listed === rows.length, { stated: lst.counts.listed, held: rows.length });
t('the unconfirmed count is counted, not assumed', lst.counts.unconfirmed === rows.filter(r => !r.confirmed_by_second_pass).length);
t('every listed code still exists in the record file', rows.every(r => r.code in cr), rows.filter(r => !(r.code in cr)).map(r => r.code));
for (const r of rows) {
  t(r.code + ' carries a document and its date', !!r.document_url && !!r.statement_date, { u: r.document_url, d: r.statement_date });
  const calc = 100 * r.reader_numerator / r.reader_denominator;
  t(r.code + ' carries a fraction that divides to its own percentage', Math.abs(calc - r.reader_pct) < 0.01, { calc, pct: r.reader_pct });
  t(r.code + ' states its state', !!r.state, r.state);
  t(r.code + ' is not silently marked confirmed', r.confirmed_by_second_pass === false, r.confirmed_by_second_pass);
}
const disputed = rows.filter(r => String(r.state).startsWith('disputed'));
t('the disputed code is listed but not as a fill', disputed.length === 1 && !String(disputed[0].state).startsWith('ready_to_fill'), disputed.map(r => r.code));
console.log(fails ? 'FAILURES: ' + fails : 'ALL PASS');
process.exit(fails ? 1 : 0);
