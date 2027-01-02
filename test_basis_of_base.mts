// THE BASE OF THE BASE (main, 2 January 2027). A ratio on average capital employed and a ratio on closing capital
// employed print identically, so the card names the basis in one word. This suite makes the word checkable:
//
//   average  -> the record must carry comparative_date, and it must be the date the period opened: the day before the
//               period's start, or the start itself. An average across two dates that are not the period's ends is an
//               invented denominator, and that is the one case in this rule that is a fault rather than a choice.
//   closing  -> comparative_date must be ABSENT. A closing base has no second date to average, and a record carrying
//               one is describing a basis it did not use.
//
// A record that names no basis is not judged here: silence is honest, an invented label is not.
import { readFileSync } from 'node:fs';
const cr = JSON.parse(readFileSync(new URL('./fairvalue/capital_returns.json', import.meta.url), 'utf8'));
let fails = 0;
const t = (n: string, ok: any, d?: any) => { if (ok) console.log('PASS ' + n); else { fails++; console.log('FAIL ' + n + (d !== undefined ? ' :: ' + JSON.stringify(d).slice(0, 400) : '')); } };

const ISO = /\b(\d{4})-(\d{2})-(\d{2})\b/;
const MONTHS: Record<string, number> = { jan: 1, feb: 2, mar: 3, apr: 4, may: 5, jun: 6, jul: 7, aug: 8, sep: 9, oct: 10, nov: 11, dec: 12 };
function endOf(period: string): string | null {
  const iso = ISO.exec(period); if (iso) return iso[0];
  const m = /\b(\d{1,2})\s*(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+(\d{4})\b/i.exec(period);
  if (m) return m[3] + '-' + String(MONTHS[m[2].toLowerCase()]).padStart(2, '0') + '-' + m[1].padStart(2, '0');
  return null;
}
function opening(end: string, months: number): string[] {
  const d = new Date(end + 'T00:00:00Z');
  d.setUTCMonth(d.getUTCMonth() - months);
  d.setUTCDate(d.getUTCDate() + 1);                 // the period starts the day after the comparative column's date
  const start = d.toISOString().slice(0, 10);
  const prev = new Date(start + 'T00:00:00Z'); prev.setUTCDate(prev.getUTCDate() - 1);
  return [start, prev.toISOString().slice(0, 10)];
}

const named: any[] = [], bad: any[] = [], closingBad: any[] = [], unreadable: string[] = [];
let total = 0;
for (const [code, rec] of Object.entries(cr)) {
  if (!rec || typeof rec !== 'object') continue;
  const r: any = rec; const ro = r.roce || {};
  // the FIELD IS THE WORD, and the sentence that explains it lives beside it. Matching a word anywhere in a paragraph
  // put MFPC in the closing branch because its average note explains what the closing figure would have given.
  const word = String(ro.basis_of_base || '').trim().toLowerCase();
  const isAvg = word === 'average' || word === 'متوسط', isClose = word === 'closing' || word === 'ختامي';
  if (ro.basis_of_base && !isAvg && !isClose) { fails++; console.log('FAIL basis_of_base must be average or closing :: ' + code + ' :: ' + word); }
  if (!isAvg && !isClose) continue;
  total++; named.push({ code, basis: isAvg ? 'average' : 'closing', comparative_date: ro.comparative_date || null });
  if (isClose) { if (ro.comparative_date) closingBad.push({ code, comparative_date: ro.comparative_date }); continue; }
  const end = endOf(String(r.period || '')); const months = Number(r.period_months);
  if (!end || !isFinite(months) || months <= 0) { unreadable.push(code); continue; }
  const [start, prev] = opening(end, months);
  if (ro.comparative_date !== start && ro.comparative_date !== prev) bad.push({ code, comparative_date: ro.comparative_date || null, period: r.period, period_months: months, allowed: [start, prev] });
}

t('an average base names a comparative date that is the period opening', bad.length === 0, bad);
t('a closing base carries no comparative date', closingBad.length === 0, closingBad);
t('the check has records it can judge', total > 0, total);
console.log('records naming a basis of the base: ' + total +
            ' | average: ' + named.filter(x => x.basis === 'average').length +
            ' | closing: ' + named.filter(x => x.basis === 'closing').length +
            ' | unreadable period: ' + (unreadable.length ? unreadable.join(' ') : 'none'));
console.log(fails ? 'FAILURES: ' + fails : 'ALL PASS');
process.exit(fails ? 1 : 0);
