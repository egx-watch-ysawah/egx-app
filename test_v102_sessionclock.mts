// The session clock has three ends and one data window, and no screen may call the closing auction "open". The word «إقفال»
// follows the clock (from 14:25 the price is the day's); the source's own final claim waits for its 15:30 stamp.
// Run from the repo root: tsx test_v102_sessionclock.mts
import fs from 'fs';
(globalThis as any).window = { addEventListener() {}, removeEventListener() {}, matchMedia: () => ({ matches: false, addEventListener() {}, removeEventListener() {} }), location: { href: 'http://localhost/' } };
(globalThis as any).document = { visibilityState: 'visible', addEventListener() {}, removeEventListener() {}, querySelector: () => null, querySelectorAll: () => [], documentElement: { dataset: {} } };
const F: any = await import('./feed.ts');
let bad = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) bad++; };

// 1. The four numbers, each named for what it actually is.
t('S1 continuous trading ends at 14:15', F.CONTINUOUS_END === 14 * 60 + 15, F.CONTINUOUS_END);
t('S2 the day settles at 14:25 (the closing auction stops by then)', F.CLOSE_SETTLED === 14 * 60 + 25, F.CLOSE_SETTLED);
t('S3 the trading day ends at 14:30 (trade at the closing price)', F.DAY_END === 14 * 60 + 30, F.DAY_END);
t('S4 the 14:50 window is the data window, not a session fact', F.DATA_END === 14 * 60 + 50, F.DATA_END);

// 2. The phase, so a label can say what is happening instead of calling every minute to 14:30 "open".
t('S5 14:10 is continuous trading', F.sessionPhase(14 * 60 + 10) === 'continuous');
t('S6 14:20 is the closing auction, not continuous trading', F.sessionPhase(14 * 60 + 20) === 'auction', F.sessionPhase(14 * 60 + 20));
t('S7 14:25 is trade at the closing price', F.sessionPhase(14 * 60 + 25) === 'tradeAtClose', F.sessionPhase(14 * 60 + 25));
t('S8 14:31 is after the trading day', F.sessionPhase(14 * 60 + 31) === 'after', F.sessionPhase(14 * 60 + 31));
t('S9 the auction and trade-at-close have their own Arabic names', F.phaseAr('auction') === 'مزاد الإغلاق' && F.phaseAr('tradeAtClose') === 'التداول بسعر الإقفال', [F.phaseAr('auction'), F.phaseAr('tradeAtClose')]);
t('S10 continuous trading still has one', F.phaseAr('continuous') === 'التداول المستمر');

// 3. The one rule, three-sided, on the same function every surface uses.
t('S11 14:05 and 14:20 predate the day settling, 14:27 does not',
  F.predatesClose('2026-12-13T12:05:00Z') === true && F.predatesClose('2026-12-13T12:20:00Z') === true && F.predatesClose('2026-12-13T12:27:00Z') === false);

// 4. No surface keeps its own session-close cutoff, and the auction is never sold as live trading.
const FILES = ['feed.ts', 'livestore.ts', 'others.tsx', 'idx.tsx', 'homeboard.tsx', 'refresh.tsx',
  'ui2026/LivePrice.tsx', 'ui2026/HomePanel.tsx', 'ui2026/MarketClock.tsx', 'scripts/live_common.py'];
const src = (f: string) => fs.readFileSync(f, 'utf8');
const bare = FILES.filter(f => /SESSION_CLOSE|SNAPSHOT_END/.test(src(f)));
t('S12 no file reads a bare SESSION_CLOSE or SNAPSHOT_END', bare.length === 0, bare);
t('S13 the list calls the auction the auction, not a live price', src('idx.tsx').includes("marketPhaseNow() === 'auction' ? 'آخر سعر في مزاد الإغلاق"));
const clock = src('ui2026/MarketClock.tsx');
t('S14 the clock names the auction instead of calling the market open', clock.includes("s.st === 'auction'") && !/st === 'open'/.test(clock));
t('S15 the clock reads the shared constants, and agrees with the session hours on More.tsx',
  clock.includes('CONTINUOUS_END') && clock.includes('CLOSE_SETTLED') && /10:00 – 14:15/.test(src('ui2026/More.tsx')));

// 5. The word follows the clock; the «من TradingView» final claim is the source's, and waits for its own stamp.
const lp = src('ui2026/LivePrice.tsx');
t('S16 a snapshot that does not predate the close is named إقفال', lp.includes("q.snap ? 'إقفال ' + snapDm(q.at)") && !lp.includes(": q.snap ? 'لقطة"));
t('S17 the «من TradingView» final claim is still gated by tvFinalDm, not by the clock', lp.includes("src === 'TradingView' && tvFinalDm(q.at) ? 'إقفال ' + tvFinalDm(q.at) + ' · من TradingView'"));

console.log(bad ? 'FAILED ' + bad : 'ALL PASS'); process.exit(bad ? 1 : 0);
