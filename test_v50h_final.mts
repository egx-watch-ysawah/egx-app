// Fails when a TradingView price taken at or after 15:30 Cairo (Youssef's 1 Dec correction of his 30 Nov 3:00 value) is labelled a
// snapshot, or one taken before it is labelled the source's final close. The word «إقفال» comes from the clock (14:25); this cutoff
// gates only the «من TradingView» final-claim suffix. Run: tsx test_v50h_final.mts
import fs from 'fs';
(globalThis as any).window = {};
const { tvFinalDm, tvFinalWord, tvAllFinalWord } = await import('./tvclose.tsx');
let bad = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) bad++; };
t('H1 15:34 Cairo Monday is final', tvFinalDm('2026-11-30T13:34:00Z') === '30/11', tvFinalDm('2026-11-30T13:34:00Z'));
t('H1b 15:04 Cairo is not final: his corrected cutoff is 15:30, not the 15:00 he set on 30 Nov', tvFinalDm('2026-11-30T13:04:00Z') === '', tvFinalDm('2026-11-30T13:04:00Z'));
t('H1c 15:15 Cairo, the window that used to claim the final close, is not final', tvFinalDm('2026-11-30T13:15:00Z') === '', tvFinalDm('2026-11-30T13:15:00Z'));
t('H2 14:59 Cairo is not final', tvFinalDm('2026-11-30T12:59:00Z') === '');
t('H3 12:00 Cairo is not final', tvFinalDm('2026-11-30T10:00:00Z') === '');
t('H4 Friday is not final', tvFinalDm('2026-11-27T13:00:00Z') === '');
t('H5 word names the source, middle dot like the header', tvFinalWord('2026-11-30T13:34:00Z') === 'إقفال 30/11 · من TradingView');
t('H6 junk is empty', tvFinalDm('x') === '' && tvFinalDm(null) === '');
const s = fs.readFileSync('ui2026/LivePrice.tsx', 'utf8');
t('H7 header says إقفال dd/mm · من TradingView for final snap', s.includes("'إقفال ' + tvFinalDm(q.at) + ' · من TradingView'"));
const p = fs.readFileSync('ui2026/Peers.tsx', 'utf8');
t('H8 compare snapshot label only in session and only without a final stamp', /const isSnap = \(iso: string, tvD = ''\) => [^;]*&& inSessionNow\(\) && !tvD;/.test(p));
// 2026-10-06 is NOT a holiday: egx_holidays.json does not carry it and the store has bars for COMI and AIH on
// that date, so the market traded. The test asserted a false premise and would have had a real session treated as
// a holiday. It now uses a date the list actually carries (2026-01-07), and keeps the rule: a weekday holiday
// must not stamp a final close, while a weekday session at 16:04 Cairo must.
// The assertion reads the list the code reads, not a string that happens to appear in the file: the date it uses
// must be in egx_holidays.json's dates array, and that is checked here rather than assumed (main, 28 Dec 2026).
const HOL_DATES: string[] = (JSON.parse(fs.readFileSync('egx_holidays.json', 'utf8')).dates || []);
t('H9a the holiday date the rule is tested on is in the dates list', HOL_DATES.includes('2026-01-07'), HOL_DATES.slice(0, 4));
t('H9 a weekday holiday in the list (2026-01-07) is not final', tvFinalDm('2026-01-07T13:04:00Z') === '');
t('H9c a date that is not in the list is not treated as a holiday', !HOL_DATES.includes('2026-10-06') && tvFinalDm('2026-10-06T13:04:00Z') === '06/10');
t('H9b a weekday session at 16:04 Cairo is final', tvFinalDm('2026-10-06T13:04:00Z') === '06/10');
const R = (src: string, ts: string) => ({ snap: true, ssrc: src, sts: ts });
t('H10 all TV rows with final stamps give the whole-line word', tvAllFinalWord([R('TradingView', '2026-11-30T13:34:00Z'), R('TradingView', '2026-11-30T13:35:00Z')], '2026-11-30T13:35:00Z') === 'إقفال 30/11 · من TradingView');
t('H11 one Starta row makes it mixed: no whole-line word', tvAllFinalWord([R('TradingView', '2026-11-30T13:04:00Z'), R('Starta Markets', '2026-11-30T13:04:00Z')], '2026-11-30T13:04:00Z') === '');
t('H12 one TV row stamped before 15:30 makes it mixed', tvAllFinalWord([R('TradingView', '2026-11-30T13:04:00Z'), R('TradingView', '2026-11-30T12:40:00Z')], '2026-11-30T12:40:00Z') === '');
t('H13 no snapshot rows gives nothing', tvAllFinalWord([{}], '2026-11-30T13:04:00Z') === '');
const ix = fs.readFileSync('idx.tsx', 'utf8');
// H14 asserts the PROPERTY, not the shape: the change-base clause is concatenated once, OUTSIDE the either/or group, so both
// branches of the header carry it. It was written on 12 Dec in the same commit as the code it tests and never passed, because it
// pinned a parenthesis shape that commit never had; the suite is not in the card gate, so nothing noticed. Loosening the pattern
// would make it decorative again, so this checks where the clause sits instead of what the group contains.
const hl = (ix.match(/الأسعار: \{!inSessionNow\(\) && d\.snap && snapD \? ([^]*?) : stampNote/) || [])[1] || '';
// H14 WAS PINNING A SHAPE AGAIN (24 December 2026). It searched for ` + '، والتغيّر من إقفال '` - the clause concatenated
// directly after a string literal - and the clause is now written `(bdL ? '، والتغيّر من إقفال ' + bdL : '')`, guarded on the
// base actually existing, because the no-fallback rule says a card with no resolved base prints no date at all. The
// property H14 exists for is unchanged and is what it now asserts: the clause is written ONCE, after the either/or group
// closes, so both branches of the header carry it, and it is guarded rather than assumed.
const cut = hl.indexOf('، والتغيّر من إقفال');
const head = cut > 0 ? hl.slice(0, cut) : '';
const guardAt = head.lastIndexOf('(bdL ?');
const beforeGuard = guardAt > 0 ? head.slice(0, guardAt) : '';
t('H14 the change-base clause is appended once, outside the either/or group, so both branches carry it',
  cut > 0 && hl.indexOf('||') > 0 && hl.indexOf('||') < cut && guardAt > 0
  && beforeGuard.replace(/[\s+]+$/, '').endsWith(')')
  && hl.split('، والتغيّر من إقفال').length === 2,
  [cut, guardAt, beforeGuard.slice(-40)]);
t('J1 header: all three conditions use the stamp rule without q.snap', (s.match(/src === 'TradingView' && tvFinalDm\(q\.at\)/g) || []).length === 3 && !/q\.snap && src === 'TradingView' && tvFinalDm/.test(s));
t('J2 stale Peers comment removed', !p.includes('delayed snapshot, never a close'));
t('K1 14:44 Cairo (last live_prices stamp of the day) is a snapshot', tvFinalDm('2026-11-30T12:44:00Z') === '');
t('K2 15:00 Cairo sharp is NOT final any more: that was the 30 Nov value', tvFinalDm('2026-11-30T13:00:00Z') === '');
t('K3 15:29 Cairo is still not final', tvFinalDm('2026-11-30T13:29:00Z') === '');
t('K4 15:30 Cairo sharp is final', tvFinalDm('2026-11-30T13:30:00Z') === '30/11');
// The word and the source claim are two different things: at 15:15 the price is the day (the clock settled at 14:25) but TradingView
// has not delivered its final stamp, so the header must name the close with no «من TradingView» suffix.
const lp = fs.readFileSync('ui2026/LivePrice.tsx', 'utf8');
t('K5 a 15:15 snapshot is named a close by its own date, with no source-final suffix', tvFinalDm('2026-11-30T13:15:00Z') === '' && lp.includes("q.snap ? 'إقفال ' + snapDm(q.at)") && !lp.includes(": q.snap ? 'لقطة"));
t('K3 no 14:30 constant left in tvclose', !/14 \* 60 \+ 30/.test(fs.readFileSync('tvclose.tsx', 'utf8')));
process.exit(bad ? 1 : 0);
