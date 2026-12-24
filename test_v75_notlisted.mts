// Any /s/CODE outside universe.json shows the single not-found message; real stocks open. Run from repo root: tsx test_v75_notlisted.mts
import fs from 'fs';
(globalThis as any).window = {}; (globalThis as any).fetch = async () => ({ ok: false, json: async () => null });
const U = await import('./ui2026/Universe.tsx'); const R = await import('./removedCodes.ts');
let bad = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) bad++; };
const uni: any = U.buildUni(JSON.parse(fs.readFileSync('universe.json', 'utf8')));
const gone = 'DEIN GTEX MITR POCO ACFR EGOTH ICLE MMHC NFCI RTVC SIEG BIDI MISR NMIN NBCC'.split(' ').concat([...R.REMOVED_CODES].slice(0, 5));
const live = ['COMI', 'ORHD', 'HRHO'];
t('N1 the 20 deleted codes (15 named + 5 removed) all give not-found', gone.length === 20 && gone.every(c => U.notListed(uni, c) === true), gone.filter(c => !U.notListed(uni, c)));
t('N2 the 3 live codes still open', live.every(c => U.notListed(uni, c) === false), live.filter(c => U.notListed(uni, c)));
t('N3 lower case and an alias resolve like the code (comi opens, AIHC opens as AIH)', U.notListed(uni, 'comi') === false && U.notListed(uni, 'AIHC') === false);
t('N4 every one of the 228 listed codes opens', [...uni.s30, ...uni.s70, ...uni.sO].every((c: string) => !U.notListed(uni, c)));
t('N5 while universe.json is loading or missing nothing is hidden by this rule', U.notListed(undefined, 'DEIN') === false && U.notListed(null as any, 'DEIN') === false);
const I = fs.readFileSync('idx.tsx', 'utf8');
// THE RULE GAINED AN EXCEPTION, NOT A WEAKER PLACE (24 December 2026): a code with a published page opens even when it is
// not in the market universe - IRON is under liquidation and has no store row - so the branch is a block that also asks
// READY(). What the assertion is for is unchanged: the rule runs before the page renders, and the page waits for the
// universe rather than guessing that a code is unknown while it is still loading.
t('N6 IdxStock uses the rule before the page, lets a published page through, and waits for the universe',
  I.includes('if (notListed(UL, kc) && !READY().includes(kc)) {') && I.includes('UL === undefined) return')
  && I.indexOf('notListed(UL, kc)') < I.indexOf('<IdxStockInner'), I.slice(I.indexOf('notListed(UL, kc)') - 60, I.indexOf('notListed(UL, kc)') + 90));
process.exit(bad ? 1 : 0);
