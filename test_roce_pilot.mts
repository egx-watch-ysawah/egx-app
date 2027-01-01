// The ROCE and free-cash-flow pilot (main, 1 January 2027): two codes, no ranking, and the two failure modes proved here
// rather than on a page - an empty note must render as nothing, and a three-month period must read as three months.
import fs from 'fs';
import { ROCE_PILOT, basisAr, pilotNote } from './ui2026/CapitalReturns';
const t = (n: string, ok: boolean, d = '') => console.log((ok ? 'PASS ' : 'FAIL ') + n + (ok ? '' : ' :: ' + d));
const CR = JSON.parse(fs.readFileSync('fairvalue/capital_returns.json', 'utf8'));
const raw = fs.readFileSync('ui2026/CapitalReturns.tsx', 'utf8');
// comments are not rendering: the pilot's own note says what it does not do, and a check that reads comments would fail on
// the sentence that states the rule.
const src = raw.split('\n').map(l => l.replace(/\/\/.*$/, '')).join('\n');

t('the pilot is exactly two codes: ' + [...ROCE_PILOT].join(', '), ROCE_PILOT.size === 2 && ROCE_PILOT.has('COMI') && ROCE_PILOT.has('ACAP'));
t('the pilot does not include the arrow pilot ABUK', !ROCE_PILOT.has('ABUK'));

// basis: stated prints, unstated prints nothing
t('basisAr: consolidated -> مجمع', basisAr('consolidated') === 'مجمع', basisAr('consolidated'));
t('basisAr: standalone -> مستقل', basisAr('standalone') === 'مستقل', basisAr('standalone'));
t('basisAr: an unstated basis prints nothing', basisAr(undefined) === '' && basisAr('') === '', JSON.stringify(basisAr(undefined)));

// THE EMPTY NOTE RENDERS AS NOTHING
t('pilotNote: empty, whitespace and absent all render nothing',
  pilotNote('') === '' && pilotNote('   ') === '' && pilotNote(undefined) === '', JSON.stringify([pilotNote(''), pilotNote('   ')]));
t('the note is rendered only inside a truthiness guard (no empty line, no dash)',
  /pilotNote\(\(rec as any\)\.roce_note\) \?/.test(src) && /pilotNote\(\(rec as any\)\.fcf_note\) \?/.test(src));

// COMI: the FCF half and the ROCE refusal
const comi = CR['COMI'];
t('COMI: ROCE is refused by the record', comi?.roce?.refused === true, JSON.stringify(comi?.roce?.value));
t('COMI: the refusal says the definition changes the answer, in the record\'s own words',
  /حسب التعريف/.test(String(comi?.roce?.reason_ar || '')), String(comi?.roce?.reason_ar || '').slice(0, 60));
t('COMI: free cash flow is a number with a unit and a printable period',
  typeof comi?.fcf?.value === 'number' && !!comi?.unit && !!comi?.period_ar, JSON.stringify([comi?.fcf?.value, comi?.unit]));
t('COMI: basis is stated', basisAr(comi?.basis) !== '', String(comi?.basis));

// ACAP: the ROCE-with-a-number half
const acap = CR['ACAP'];
t('ACAP: carries a numeric ROCE', typeof acap?.roce?.value === 'number', JSON.stringify(acap?.roce));
t('ACAP: carries a period that prints as written', pilotNote(acap?.period_ar) !== '', String(acap?.period_ar));
t('ACAP: carries a stated basis', basisAr(acap?.basis) !== '', String(acap?.basis));

// THREE MONTHS MUST READ AS THREE MONTHS (the break case, in the test rather than on the page)
const adci = CR['ADCI'], mhot = CR['MHOT'];
t('ADCI: a three-month period says three months and never nine',
  /٣ شهور/.test(String(adci?.period_ar)) && !/٩ شهور/.test(String(adci?.period_ar)), String(adci?.period_ar));
t('MHOT: its period string says it is a three-month interim, not a nine-month one',
  /three-month interim/.test(String(mhot?.period)), String(mhot?.period).slice(0, 60));
t('MHOT: its period_ar is untranslated, which is a separate gap and not a pilot failure',
  /three-month/.test(String(mhot?.period_ar)), String(mhot?.period_ar).slice(0, 40));

// NO RANKING OR CROSS-PERIOD POSITION
t('the card renders no percentile, rank or peers position',
  !/percentile|مئوي|ترتيب|rank\s*\(|vs peers/i.test(src));
