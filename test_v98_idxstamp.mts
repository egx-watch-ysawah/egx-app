// EGX30/EGX70: the list stamp must be the live price file's own read time (the shipped index file's asof froze on 26/11 when Starta stopped), the change must be measured from the previous session, and the counts must add up to the universe the ranking line names.
// Run from repo root: tsx test_v98_idxstamp.mts
import fs from 'fs';
import { prevTradingDay } from './feed';
let bad = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) bad++; };
const IDX = fs.readFileSync('idx.tsx', 'utf8');
const GUIDE = fs.readFileSync('guide.tsx', 'utf8');

// A. The session before a date, on the app's own trading-day rule (Sunday to Thursday, holidays out).
t('A1 Thursday 3 Dec has Wednesday 2 Dec before it', prevTradingDay('2026-12-03') === '2026-12-02', prevTradingDay('2026-12-03'));
t('A2 Sunday 6 Dec skips the weekend back to Thursday 3 Dec', prevTradingDay('2026-12-06') === '2026-12-03', prevTradingDay('2026-12-06'));
t('A3 a holiday is skipped: 8 Jan falls back past 7 Jan to 6 Jan', prevTradingDay('2026-01-08') === '2026-01-06', prevTradingDay('2026-01-08'));
t('A4 a bad date gives nothing rather than a wrong date', prevTradingDay('bad') === '' && prevTradingDay('') === '', prevTradingDay('bad'));

// B. The stamp is the live file's read time, not the frozen index asof.
t('B1 the list stamp comes from the live price file', IDX.includes("const fileAt = lpf && typeof (lpf as any).fetched_at_utc === 'string'"));
t('B2 the bar gets that stamp, not d.asof', IDX.includes('at={nShown ? atIso : undefined}') && !IDX.includes('at={nShown ? d.asof'));
t('B3 the note chip gets that stamp', IDX.includes('date={nShown > 0 && atDm ? atDm') && !IDX.includes('hmCd(d.asof)'));
t('B4 the list footer keeps its note and no longer repeats the stamp', !IDX.includes('آخر تحديث للقايمة:') && IDX.includes('الأسهم اللي فيها تاريخ ناقص بتظهر بالسعر بس.'));

// C. The change is measured from the previous session, not from the session of the price itself.
t('C1 the base date is the session before the list close', IDX.includes('const PD = prevTradingDay(LD) || LD;'));
t('C2 the bar and the note use that base date', IDX.includes('closeDate={PD ? dmC(PD) : undefined}') && IDX.includes("' وتغيّر من إقفال ' + bd"));

// D. The counts add up to the universe the ranking line above names.
t('D1 the note counts against the universe total', IDX.includes("const TOT = U && U.ok && (U as any).total > 0 ? (U as any).total : rows.length;"));
t('D2 the note opens with that total', IDX.includes("' من ' + TOT + ' سهم عليهم '"));
t('D3 the counts come off the rows the list draws, and the ones it does not draw get their own clause', IDX.includes('const nX = Math.max(0, TOT - allRows.length);') && IDX.includes('const nMiss = allRows.filter((r: any) => !wl(r) && r.price == null).length;') && IDX.includes("' سهم مفيش سعر لقطة ليهم في القايمة دي'") && IDX.includes("' سهم في الكون مش في القايمة دي'"));
// E. The header study line says what the page actually shows.
t('E1 the range is read from every source the page can render one from', IDX.includes('const hasFairRange = !!((pbCard && pbCard.range') && IDX.includes('study.fair_value.range') && IDX.includes('f.fair_value.low_base_high'));
t('E2 the three outcomes exist and none names a section that does not exist', IDX.includes('ومفيش فيها سعر تقريبي ولا نطاق لأن مفيش بيانات كافية.') && IDX.includes('والسعر التقريبي فيها محسوب من القوائم ومكررات شركات شبهه.') && IDX.includes('ومفيش فيها سعر تقريبي مبني على تاريخ أسعار لأن مفيش تاريخ أسعار.') && !IDX.includes('السعر العادل والخلاصة'));
// F. A reason line never points at a banner that may not be on the page.
t('F1 no line points at a jump banner', !IDX.includes('التنبيه فوق') && !GUIDE.includes('التنبيه فوق'));
t('F2 the jump dates are named from the store file', IDX.includes('const jumpWhen') && IDX.includes('storeJumps') && GUIDE.includes('jumpWhen(s)'));
// G. The page header resolves the Arabic name for every stock, not only the guarded ones.
t('G1 the header keeps the page name and uses the table only when the name is the ticker', IDX.includes('{hdrNameOf(code,(unr && unr.name_ar') && IDX.includes('const hdrNameOf') && !IDX.includes('guarded(code)?nameOf(code'));
t('G2 the jump dates read as a sample, not the full list', IDX.includes("'، منها '") && IDX.includes("' في '"));
t('G3 VLMRA keeps its own reason', GUIDE.includes('!nop && !s.nohist && s.noind'));
t('G4 a light page never renders the decision card on the summary tab', GUIDE.includes("tab === 'd' ? (light ? null :"));
console.log(bad ? 'FAILED ' + bad : 'ALL PASS');
process.exit(bad ? 1 : 0);
