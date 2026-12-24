// The promise this suite enforces: when the store's index data is blocked and no live prices are showing, the note tells the
// reader three things and nothing else - the numbers on screen are from a named date, they are the last we hold, and a newer
// close has not arrived. It never names the vendor, never implies a correction is coming for a session that has closed, and
// never prints a date it does not have. Assertions state that promise, not a sentence shape or a date by name.
// The list stops mentioning Starta and the old 26/11 when live TradingView prices are current. Run from repo root: tsx test_v74_nostarta.mts
import fs from 'fs';
const P = fs.readFileSync('prelim.tsx', 'utf8'), I = fs.readFileSync('idx.tsx', 'utf8');
// THE WINDOW IS THE FUNCTION, NOT 1600 CHARACTERS (24 December 2026). A fixed slice ends wherever it happens to, so a
// comment added to the function pushed the return statement out of the window and two assertions failed on a change
// that altered no behaviour. The slice now runs to the next top-level export, which is what these assertions mean.
const _b0 = P.indexOf('export function IdxBlockedNote');
const _b1 = P.indexOf('\nexport function', _b0 + 10);
const blk = P.slice(_b0, _b1 > 0 ? _b1 : P.length);
let bad = 0; const t = (n: string, c: boolean) => { console.log((c ? 'PASS ' : 'FAIL ') + n); if (!c) bad++; };
t('S1 IdxBlockedNote renders nothing when live prices are shown', /j\.status !== 'blocked' \|\| live\) return null/.test(blk));
t('S2 the list passes live plus the current store date and stale count', I.includes('<IdxBlockedNote live={nShown > 0} cur={LD || undefined} stale={LD ? rows.filter'));
// S6's property: when the store's close is ahead of the index file, the note names the STORE's close date and counts only the
// withheld codes, instead of calling the whole list older. The counting lives in staleTail(), so 'ما عدا' is checked there.
t('S6 when the store is ahead the note names the store close and counts only the withheld codes',
  blk.includes('cur && stale && cur > rawD') && blk.includes('staleTail(stale)') && /arD\(cur\)/.test(blk) && /ما عدا/.test(P));
t('S3 no Starta word is left in the blocked note texts', !/ستارتا/.test(blk.slice(0, blk.indexOf('</p>'))));
// S4's property: an older close is named with its own date and the missing update is stated, in whatever words. No vendor, and
// nothing that suggests a correction is coming for a session that has already closed.
t('S4 an older close is named with its date and the missing update is stated',
  /arD\(ownD\)/.test(blk) && /لسه ما وصلش|لسه ما نزلش عندنا/.test(blk) && !/ستارتا|Starta/.test(blk) && !/مبدئي|أولية/.test(blk));
// S5's property: the stamp the list shows is the snapshot's own read time; the shipped index asof is only the fallback, because
// it froze on 26/11 when the daily source stopped (idx.tsx says so itself).
t('S5 the list stamp is the snapshot own time, with the shipped index date only as a fallback',
  I.includes('d.snap && d.asof ? d.asof') && I.includes('ownAtIso') && I.indexOf('ownAtIso') < I.indexOf('fileAt ||'));
process.exit(bad ? 1 : 0);
