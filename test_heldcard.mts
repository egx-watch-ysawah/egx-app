// A held card is withheld on its page because fairvalue/card_status.json says so, not because the price rule happened to
// fire. These checks pin the two facts that fix rests on: the withheld set comes from the file, and one sentence serves
// both the list badge and the page banner. Run from repo root: tsx test_heldcard.mts
import fs from 'fs';
let f = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) f++; };
const { heldStateOf, isHeld, heldText, heldCause } = await import('./heldcard.ts');
const J = JSON.parse(fs.readFileSync('fairvalue/card_status.json', 'utf8'));
const H = heldStateOf(J);
// The date the sentence carries is the file's as_of, so these assertions read it from the file. Pinning «30/11» here
// made H4, H5 and H6 fail from the day the file moved to 10/12; moving the literal would only move the expiry to
// the next session. A test that asserts a date must read the date.
const DM = String(J.as_of).slice(8, 10) + '/' + String(J.as_of).slice(5, 7);
const withhold = Object.keys(J.rows).filter(k => J.rows[k] && J.rows[k].status === 'withhold');
t('H1 the held set is exactly the file rows whose status is withhold (' + withhold.length + ' codes)', withhold.length > 0 && withhold.every(c => isHeld(H, c)) && H.codes.size === withhold.length, [...H.codes]);
t('H2 a code the price rule would not stop is in the set: at least one withheld row has in_window false and valuation_hold clear', withhold.some(c => J.rows[c].in_window === false && J.rows[c].valuation_hold === 'clear'), withhold.filter(c => J.rows[c].in_window === false && J.rows[c].valuation_hold === 'clear'));
t('H3 the date is the file as_of, as D/M', H.asOf === String(J.as_of) && heldText('س', '2026-11-30').endsWith(' · 30/11'), H.asOf);
t('H4 a cause that already opens with the state word is the sentence, verbatim, then the date', heldText(heldCause('CRST'), H.asOf) === heldCause('CRST') + ' · ' + DM, heldText(heldCause('CRST'), H.asOf));
t('H5 any other cause follows the state word after a dash', heldText(heldCause('OCPH'), H.asOf) === 'التقييم موقوف — ' + heldCause('OCPH') + ' · ' + DM, heldText(heldCause('OCPH'), H.asOf));
t('H6 a code with no Arabic cause prints the state word alone, and still dated', heldCause('EALR') === undefined && heldText(heldCause('EALR'), H.asOf) === 'التقييم موقوف · ' + DM, heldText(heldCause('EALR'), H.asOf));
t('H7 a missing as_of drops the date instead of printing a wrong one', heldText(undefined, '') === 'التقييم موقوف');
const g = fs.readFileSync('guide.tsx', 'utf8');
t('H8 the page reads the file and ORs it into the substitution, so a clean series cannot print a valuation', g.includes('const wh = isHeld(hs, k); const gd = guarded(k) || wh;'));
t('H9 the technical, comparison and summary branches use that combined flag', (g.match(/gd\?<ClosedValuation|gd && tab === 'v'|gd && tab === 'd'/g) || []).length === 3, (g.match(/guarded\(k\)/g) || []).length);
t('H10 no branch still tests the static list alone', !/guarded\(k\) && tab|guarded\(k\)\?<Closed/.test(g));
const x = fs.readFileSync('idx.tsx', 'utf8');
t('H11 the banner is page-level and dated, printed from the same sentence helper', x.includes('{isWh ? <p className="gd-sum" data-held={code}>{heldLine(hsHeld, code)}</p> : null}'));
const u = fs.readFileSync('unavail.tsx', 'utf8');
t('H12 the list badge prints the same sentence as the page banner', u.includes('heldText(heldCause(code), st.heldAsOf)'));
console.log(f ? 'FAILED ' + f : 'ALL PASS'); process.exit(f ? 1 : 0);
