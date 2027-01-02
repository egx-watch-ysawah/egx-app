// A PERIOD AGAINST ITS OWN MONTHS (main, 2 January 2027). Two instruments, because there are two populations.
//
// 1. THE GATE: where a record carries both a period string and period_months, they must agree. A record that says
//    "six months" and carries 9 is not a disagreement to read - it is two statements about the same thing, and one
//    of them is wrong whatever the document says.
// 2. THE COUNTER: how many records name a span in period and carry no period_months at all. That is not a failure -
//    it is a population the gate cannot read, printed with its total so it cannot be mistaken for a pass. CEFM is
//    one. A number invented to make the first instrument pass is the fault we spent a night removing.
import { readFileSync } from 'node:fs';
const cr = JSON.parse(readFileSync(new URL('./fairvalue/capital_returns.json', import.meta.url), 'utf8'));

const WORDS: Record<string, number> = { three: 3, six: 6, nine: 9, twelve: 12 };
export function spanOf(period: string): number | null {
  const p = String(period || '');
  const digits = /\b(\d{1,2})\s*(?:M\b|months?\b|شهور|أشهر)/i.exec(p);
  if (digits) return Number(digits[1]);
  const word = /\b(three|six|nine|twelve)\s+months?\b/i.exec(p);
  if (word) return WORDS[word[1].toLowerCase()];
  if (/\bH1\b|\bhalf[- ]?year\b|نصف سن/i.test(p)) return 6;
  if (/\bQ[1-4]\b|ربع/i.test(p)) return 3;
  if (/\bFY\b|financial year|سنة مالية/i.test(p)) return 12;
  return null;
}

let fails = 0;
const t = (n: string, ok: any, d?: any) => { if (ok) console.log('PASS ' + n); else { fails++; console.log('FAIL ' + n + (d !== undefined ? ' :: ' + JSON.stringify(d).slice(0, 400) : '')); } };

const withBoth: string[] = [], disagree: any[] = [], spanNoMonths: string[] = [], unreadable: string[] = [];
let total = 0;
for (const [code, rec] of Object.entries(cr)) {
  if (!rec || typeof rec !== 'object') continue;
  const r: any = rec;
  const period = r.period;
  if (typeof period !== 'string' || !period) continue;
  total++;
  const span = spanOf(period);
  const pm = r.period_months;
  if (pm != null) {
    withBoth.push(code);
    if (span == null) unreadable.push(code);
    else if (Number(pm) !== span) disagree.push({ code, period: period.slice(0, 48), period_months: pm, span });
  } else if (span != null) spanNoMonths.push(code);
  else unreadable.push(code);
}

t('a record that carries both a period and period_months agrees with itself', disagree.length === 0, disagree);
t('the check has records it can actually read', withBoth.length > 0, withBoth.length);

console.log('period strings: ' + total);
console.log('  with both halves: ' + withBoth.length + ' (disagreements: ' + disagree.length + ')');
console.log('  naming a span but carrying no period_months: ' + spanNoMonths.length +
            (spanNoMonths.length ? ' - ' + spanNoMonths.slice(0, 12).join(' ') + (spanNoMonths.length > 12 ? ' ...' : '') : ''));
console.log('  with a period the parser cannot read: ' + unreadable.length + (unreadable.length ? ' - ' + unreadable.slice(0, 12).join(' ') : ''));
console.log('THE COUNTER IS NOT A PASS: ' + spanNoMonths.length + ' of ' + total +
            ' records name a span the gate cannot check because they carry no period_months, and ' +
            unreadable.length + ' more cannot be parsed at all.');
// A DERIVED MONTHS IS MARKED AS DERIVED (main, 2 January 2027). 64 records gained a period_months parsed out of their
// own period or period_ar string, and a derivation is not the same evidence as a document read: if a later read
// disagrees, the record has to say which value came from where. So every period_months carries a source, and a derived
// one must still be reproducible from the field it was derived from - a marker that no longer describes the value is
// worse than no marker.
{
  const sourced: any[] = [], unsourced: string[] = [], stale: any[] = [];
  for (const [code, rec] of Object.entries<any>(cr)) {
    if (!rec || typeof rec !== 'object') continue;
    if (rec.period_months == null) continue;
    const src = String(rec.period_months_source || '');
    if (!src) { unsourced.push(code); continue; }
    sourced.push([code, src]);
    if (/derived from the period string/i.test(src)) {
      const m = spanOf(rec.period);
      if (m !== rec.period_months) stale.push([code, rec.period, rec.period_months, m]);
    } else if (/derived from period_ar/i.test(src)) {
      const m = spanOf(rec.period_ar);
      if (m !== rec.period_months) stale.push([code, rec.period_ar, rec.period_months, m]);
    }
  }
  const unrecorded = sourced.filter(([, s]) => /^unrecorded$/i.test(String(s))).map(([c]) => c);
  t('every period_months says where it came from (' + unsourced.length + ' with no source field at all)', unsourced.length === 0, unsourced);
  console.log('period_months with an unrecorded source: ' + unrecorded.length + ' (a value that predates the provenance field; a document read replaces it)');
  t('a derived period_months still reproduces from the field it was derived from (' + sourced.length + ' marked)', stale.length === 0, stale);
  console.log('period_months sources: ' + JSON.stringify(sourced.reduce((a: any, [, s]) => (a[s] = (a[s] || 0) + 1, a), {})));
}
console.log(fails ? 'FAILURES: ' + fails : 'ALL PASS');
process.exit(fails ? 1 : 0);
