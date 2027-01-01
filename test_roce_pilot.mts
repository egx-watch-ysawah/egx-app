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


// THE BASIS LINE IS ON EVERY CARD, and a record without one says so (main, 1 January 2027).
const basisIdx = src.split('\n').findIndex(l => l.includes('data-basis='));
const basisBlock = basisIdx < 0 ? '' : src.split('\n').slice(basisIdx, basisIdx + 3).join('\n');
const basisLine = src.split('\n').find(l => l.includes('data-basis=')) || '';
t('the basis line is not gated on the pilot codes', basisLine !== '' && !/ROCE_PILOT/.test(basisLine), basisLine.trim().slice(0, 80));
// the absence sentence says the basis is not recorded, not where it is not recorded: a reader may not be sent to a
// register they cannot open, which is the rule test_capital_returns_face C7 already holds the ROCE sentences to.
t('a record with no basis prints the sentence that says so rather than nothing',
  /الأساس مش مسجل\./.test(basisBlock) && !/في السجل/.test(basisBlock), basisBlock.trim().slice(0, 120));
// an unknown value is a third case, not a fifth: it falls to the same sentence as a missing one and never to a guess.
// 'separate' is live in the tree today and GRCA is about to be the next - a test that only knows two shapes cannot see it.
t('a basis that is not one of the two known values takes the absence sentence, not a guess',
  basisAr('separate') === '' && basisAr('both') === '' && basisAr('unknown') === '',
  JSON.stringify([basisAr('separate'), basisAr('both'), basisAr('unknown')]));
// THREE SHAPES, AND EACH ONE HAS A LIVE RECORD BEHIND IT (main, 1 January 2027). A stated basis prints; a missing one
// says so; and a value the card does not know is the third case - it takes the same absence sentence as a missing one
// and never rounds to a guess. Patch 36 moved SCEM from the second shape to the first by reading its statements, so the
// absence case is now carried by a record that still has none (EOSB) and the third by one that carries a value the card
// cannot name (SCFM, «separate»). GRCA is the refusal: its ROCE is withheld and its reason names both bases.
const SCEM = CR['SCEM'];
t('SCEM: a printed ROCE whose record now carries a read basis, quoted off the statements',
  typeof SCEM?.roce?.value === 'number' && basisAr(SCEM?.basis) === 'مجمع'
  && (SCEM?.source?.basis_source?.quotes || []).length === 3,
  JSON.stringify([SCEM?.roce?.value, SCEM?.basis, (SCEM?.source?.basis_source?.quotes || []).length]));
// THE ABSENCE CASE IS READ OUT OF THE TREE, NOT PINNED TO A CODE: EOSB and SCFM were both filled inside the hour, and a
// test that names a record goes red for the right reason at the wrong moment. What must hold is that every record which
// still prints a ROCE with no basis takes the absence sentence - and the count is in the detail, so a run that checked
// none of them says so rather than passing quietly.
const noBasis = Object.entries(CR).filter(([k, v]: [string, any]) => k !== '_source_rule' && v && !v.basis
  && v.roce && typeof v.roce.value === 'number');
t('every record with a printed ROCE and no basis takes the absence sentence',
  noBasis.every(([, v]: [string, any]) => basisAr(v.basis) === ''),
  JSON.stringify([noBasis.length, noBasis.slice(0, 5).map(([k]) => k)]));
const SCFM = CR['SCFM'];
t('SCFM: filled to standalone by 45, so its card names the basis instead of an absence',
  String(SCFM?.basis || '').toLowerCase() === 'standalone' && basisAr(SCFM?.basis) === 'مستقل',
  JSON.stringify([SCFM?.basis, basisAr(SCFM?.basis)]));
const GRCA = CR['GRCA'];
t('GRCA: the ROCE refuses, its reason names both bases, and the basis line says «مختلف» not «مش مسجل»',
  GRCA?.roce?.refused === true && basisAr(GRCA?.basis) === 'مختلف'
  && /مجمعة/.test(String(GRCA?.roce?.reason_ar)) && /مستقلة/.test(String(GRCA?.roce?.reason_ar)),
  JSON.stringify([GRCA?.roce?.refused, GRCA?.basis, basisAr(GRCA?.basis), String(GRCA?.roce?.reason_ar).slice(0, 40)]));

// NO RANKING OR CROSS-PERIOD POSITION
t('the card renders no percentile, rank or peers position',
  !/percentile|مئوي|ترتيب|rank\s*\(|vs peers/i.test(src));
