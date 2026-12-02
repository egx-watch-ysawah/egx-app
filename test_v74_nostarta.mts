// The list stops mentioning Starta and the old 26/11 when live TradingView prices are current. Run from repo root: tsx test_v74_nostarta.mts
import fs from 'fs';
const P = fs.readFileSync('prelim.tsx', 'utf8'), I = fs.readFileSync('idx.tsx', 'utf8');
const blk = P.slice(P.indexOf('export function IdxBlockedNote'), P.indexOf('export function IdxBlockedNote') + 1600);
let bad = 0; const t = (n: string, c: boolean) => { console.log((c ? 'PASS ' : 'FAIL ') + n); if (!c) bad++; };
t('S1 IdxBlockedNote renders nothing when live prices are shown', /j\.status !== 'blocked' \|\| live\) return null/.test(blk));
t('S2 the list passes live plus the current store date and stale count', I.includes('<IdxBlockedNote live={nShown > 0} cur={LD || undefined} stale={LD ? rows.filter'));
t('S6 the blocked note restricts the wording to the withheld codes when the store is ahead (QA ruling 2 Dec 2026)', blk.includes('ما عدا') && blk.includes('واقفة عند إقفالات أقدم') && blk.includes('cur > rawD'));
t('S3 no Starta word is left in the blocked note texts', !/ستارتا/.test(blk.slice(0, blk.indexOf('</p>'))));
t('S4 honest older-close wording kept', blk.includes('أسعار إقفال القايمة لحد') && blk.includes('لسه ما وصلش'));
t('S5 list badge uses the snapshot date when live rows exist', I.includes('nShown > 0 && d.asof ? hmCd(d.asof)'));
process.exit(bad ? 1 : 0);
