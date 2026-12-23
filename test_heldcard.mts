// A held card is withheld on its page because fairvalue/card_status.json says so, not because the price rule happened to
// fire. These checks pin the two facts that fix rests on: the withheld set comes from the file, and one sentence serves
// both the list badge and the page banner. Run from repo root: tsx test_heldcard.mts
import fs from 'fs';
let f = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) f++; };
const { heldStateOf, isHeld, heldText, heldCause } = await import('./heldcard.ts');
const J = JSON.parse(fs.readFileSync('fairvalue/card_status.json', 'utf8'));
const H = heldStateOf(J);
// NO SESSION DATE IN THE SENTENCE (main, 23 December 2026). The badge used to append the file's as_of, so a band
// withdrawn on 14 December read as withdrawn on the session's date. The date now lives inside the reason's own
// sentence, written from the withdrawal log, and a state with no date in the log prints none.
const withhold = Object.keys(J.rows).filter(k => J.rows[k] && J.rows[k].status === 'withhold');
t('H1 the held set is exactly the file rows whose status is withhold (' + withhold.length + ' codes)', withhold.length > 0 && withhold.every(c => isHeld(H, c)) && H.codes.size === withhold.length, [...H.codes]);
t('H2 a code the price rule would not stop is in the set: at least one withheld row has in_window false and valuation_hold clear', withhold.some(c => J.rows[c].in_window === false && J.rows[c].valuation_hold === 'clear'), withhold.filter(c => J.rows[c].in_window === false && J.rows[c].valuation_hold === 'clear'));
t('H3 the sentence carries no date of its own', heldText('س') === 'التقييم موقوف — س', heldText('س'));
t('H4 a cause that already opens with the state word is the sentence, verbatim', heldText(heldCause('CRST')) === heldCause('CRST'), heldText(heldCause('CRST')));
t('H5 any other cause follows the state word after a dash', heldText(heldCause('OCPH')) === 'التقييم موقوف — ' + heldCause('OCPH'), heldText(heldCause('OCPH')));
t('H6 a code with no Arabic cause prints the state word alone', heldCause('EALR') === undefined && heldText(heldCause('EALR')) === 'التقييم موقوف', heldText(heldCause('EALR')));
t('H7 the withdrawal date rides inside why_ar, not beside it', withhold.some(c => /اتشال في \d+ \S+ \d{4}/.test(String((J.rows[c].condition || {}).why_ar || ''))), withhold.filter(c => J.rows[c].condition && J.rows[c].condition.why_ar));
t('H7b nothing appends the file as_of to a held sentence', !/asOf/.test(fs.readFileSync('heldcard.ts', 'utf8').split('export const heldText')[1].split('export const heldStateOf')[0]), 'heldcard.ts');
const g = fs.readFileSync('guide.tsx', 'utf8');
t('H8 the page reads the file and ORs it into the substitution, so a clean series cannot print a valuation', g.includes('const wh = isHeld(hs, k); const gd = guarded(k) || wh;'));
t('H9 the technical, comparison and summary branches use that combined flag', (g.match(/gd\?<ClosedValuation|gd && tab === 'v'|gd && tab === 'd'/g) || []).length === 3, (g.match(/guarded\(k\)/g) || []).length);
t('H10 no branch still tests the static list alone', !/guarded\(k\) && tab|guarded\(k\)\?<Closed/.test(g));
const x = fs.readFileSync('idx.tsx', 'utf8');
t('H11 the banner is page-level and dated, printed from the same sentence helper', x.includes('{isWh ? <p className="gd-sum" data-held={code}>{heldLine(hsHeld, code)}</p> : null}'));
const u = fs.readFileSync('unavail.tsx', 'utf8');
t('H12 the list badge prints the row\'s own sentence, the same one the page banner prints', u.includes('heldText(st.heldWhy[code] || heldCause(code))'));
console.log(f ? 'FAILED ' + f : 'ALL PASS'); process.exit(f ? 1 : 0);
