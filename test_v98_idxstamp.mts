// EGX30/EGX70: the list stamp must be the live price file's own read time (the shipped index file's asof froze on 26/11 when Starta stopped), the change must be measured from the previous session, and the counts must add up to the universe the ranking line names.
// Run from repo root: tsx test_v98_idxstamp.mts
import fs from 'fs';
import { prevTradingDay, lastPricedDate, changeBase } from './feed';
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
t('C1 the base is the session before the session of the price on screen, with no fallback to the mode', IDX.includes('const prevLD = changeBase(priceSess)') && !IDX.includes('prevTradingDay(LD) || LD'));
// C2 used to assert that the bar names the LIST close, and on 24 December 2026 the page proved that wrong: in the
// shipped-close state the list sentence printed 23/12 and the bar printed 24/12, because the bar was handed LD while the
// sentence was handed the base resolved from the session of the price. The assertion pinned the defect, so it now
// asserts the rule - every place that prints a base prints the same one.
t('C2 the sentence, the note and the bar all name the resolved base', IDX.includes("' وتغيّر من إقفال ' + bdL") && IDX.includes("'، والتغيّر من إقفال ' + bdL") && IDX.includes('closeDate={dmC(prevLD)}') && !IDX.includes('closeDate={dmC(LD)}'));
t('C3 the list close is the newest priced row date, not the date most rows carry', IDX.includes('const LD = lastPricedDate(') && !IDX.includes('const LD = baseCloseDate('));
t('C4 a base the calendar cannot resolve prints the price source and no date', IDX.includes("(bdL ? ' وتغيّر من إقفال ' + bdL : '')") && IDX.includes("+ (bdL ? ' وتغيّر إقفال ' + bdL : '')"));
t('C5 the price session is the snapshot when one is shown, the list close otherwise', IDX.includes("(!inSessionNow() && d.snap && d.asof ? String(d.asof).slice(0, 10) : '') || LD") && !IDX.includes('prevTradingDay(LD)'));

// D. The counts add up to the universe the ranking line above names.
t('D1 the note counts against the universe total', IDX.includes("const TOT = U && U.ok && (U as any).total > 0 ? (U as any).total : rows.length;"));
t('D2 the note counts its own rows and names the universe it is out of', IDX.includes("' من ' + allRows.length + ' سهم في القايمة عليهم '") && IDX.includes("' سهم من ' + TOT + ' مش في القايمة دي'"));
t('D3 the counts come off the rows the list draws, and the ones it does not draw get their own clause', IDX.includes('const nX = Math.max(0, TOT - allRows.length);') && IDX.includes('const nMiss = allRows.filter((r: any) => !wl(r) && r.price == null).length;') && IDX.includes("' سهم مفيش سعر لقطة ليهم في القايمة دي'") && IDX.includes("' سهم من ' + TOT + ' مش في القايمة دي'"));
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
// H. The close date a set of rows supports: the newest priced date, and the mode is never the answer.
t('H1 the close is the newest date among rows that carry a price', lastPricedDate([{ date: '2026-12-22', price: 10 }, { date: '2026-12-23', price: 11 }, { date: '2026-12-21', price: 9 }]) === '2026-12-23', lastPricedDate([{ date: '2026-12-22', price: 10 }, { date: '2026-12-23', price: 11 }]));
t('H2 a row with no price cannot pull the close forward', lastPricedDate([{ date: '2026-12-22', price: 10 }, { date: '2026-12-30', price: 0 }]) === '2026-12-22');
t('H3 a stale unpriced row cannot drag the close back', lastPricedDate([{ date: '2026-11-26', price: null }, { date: '2026-12-22', price: 10 }]) === '2026-12-22');
t('H4 no priced row gives nothing rather than a guessed date', lastPricedDate([]) === '' && lastPricedDate([{ date: '2026-12-22' }]) === '');
t('H5 three stale rows do not outvote the newest priced one', lastPricedDate([{ date: '2026-12-21', price: 1 }, { date: '2026-12-21', price: 2 }, { date: '2026-12-21', price: 3 }, { date: '2026-12-23', price: 4 }]) === '2026-12-23');
// I. The base of a change, in both directions: the session before the session of the price displayed.
t('I1 a snapshot on 24 Dec is measured from the 23 Dec close, not from the 22 Dec one', changeBase('2026-12-24') === '2026-12-23', changeBase('2026-12-24'));
t('I2 the list own closes on 23 Dec are measured from the 22 Dec session', changeBase('2026-12-23') === '2026-12-22', changeBase('2026-12-23'));
t('I3 a session the calendar cannot resolve gives no base, not a guessed one', changeBase('') === '' && changeBase('bad') === '');
// J. Every site that prints a base takes the one resolved from the session of the price. A third caller that resolves
// its own base is how the refresh bar printed 24/12 above a list sentence that printed 23/12 on 24 December 2026.
const SRC = ['idx.tsx', 'refresh.tsx', 'others.tsx', 'guide.tsx', 'screen_stock.tsx', 'extras.tsx', 'App.tsx', 'home.tsx', 'ui2026/DecisionCard.tsx']
  .filter(f => { try { fs.statSync(f); return true; } catch { return false; } })
  .map(f => [f, fs.readFileSync(f, 'utf8')] as [string, string]);
const noComments = (src: string) => src.replace(/\/\*[\s\S]*?\*\//g, ' ').replace(/(^|[^:])\/\/[^\n]*/g, '$1 ');
const resolvesItsOwn = SRC.filter(([f, src]) => /\bprevTradingDay\s*\(/.test(noComments(src)) || /\bbaseCloseDate\s*\(/.test(noComments(src))).map(([f]) => f);
t('J1 the refresh bar prints the resolved base, not the list close', IDX.includes('closeDate={dmC(prevLD)}') && !IDX.includes('closeDate={dmC(LD)}'));
t('J2 no file resolves a base of its own outside feed.ts', resolvesItsOwn.length === 0, resolvesItsOwn);
t('J3 the page resolves the base in one place', (IDX.match(/\bchangeBase\s*\(/g) || []).length === 1, (IDX.match(/\bchangeBase\s*\(/g) || []).length);
console.log(bad ? 'FAILED ' + bad : 'ALL PASS');
process.exit(bad ? 1 : 0);
