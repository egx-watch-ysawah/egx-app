// Gold tab Fed-odds: no hardcoded number. Without the macro file the card says there is no figure; with it, the file's own number shows. Run from the repo root: tsx test_v97_goldodds.mts
import fs from 'fs';
(globalThis as any).window = {}; (globalThis as any).localStorage = { getItem: () => null, setItem() {} }; (globalThis as any).fetch = async () => ({ ok: false, json: async () => null });
const React = (await import('react')).default; const { renderToStaticMarkup } = await import('react-dom/server');
const G = await import('./ui2026/GoldForecast.tsx');
let bad = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) bad++; };
const src = fs.readFileSync('ui2026/GoldForecast.tsx', 'utf8');
t('G1 source has no hardcoded Fed-odds literal (~98%, width 98%)', !/~98%/.test(src) && !/width:\s*'98%'/.test(src));
const h = renderToStaticMarkup(React.createElement(G.VerdictVisual));
t('G2 macro file not loaded: no percentage figure and no bar on the Fed card, the "no figure now" line shows', !/~\d+%/.test(h) && !h.includes('gf-bf') && h.includes('مفيش نسبة دلوقتي'), h.slice(h.indexOf('قرار الفيدرالي'), h.indexOf('قرار الفيدرالي') + 400));
t('G3 the "from the macro file" branch still prints the file number (source check)', src.includes("'~' + fw.hikeProb + '%'") && src.includes("width: fw.hikeProb + '%'"));
// The dollar/gold panel's current reading (24 December 2026): both legs on ONE window, and an absence when the dollar
// leg is older than the gold by more than the H.10 weekly lag.
const scn = JSON.parse(fs.readFileSync('gold/scenario.json', 'utf8'));
t('G4 the current reading puts gold and the dollar on one window by construction', /^\d{4}-\d{2}-\d{2}$/.test(scn.windowFrom) && scn.windowTo === scn.dollarThrough && scn.windowTo === scn.goldThrough && typeof scn.goldMove20d === 'number' && scn.windowFrom < scn.windowTo, [scn.windowFrom, scn.windowTo, scn.goldThrough, scn.goldMove20d]);
t('G5 the scores are the same-window intersection\'s, untouched', scn.dollarUp.upOf10 === 3.3 && scn.dollarDown.upOf10 === 8.2, [scn.dollarUp.upOf10, scn.dollarDown.upOf10]);
const v = (G as any).scnView(scn);
t('G6 the live file reads ok, and its lag is the weekly lag, not a mismatch', v.state === 'ok' && v.lagDays >= 0 && v.lagDays <= 7, v);
// G7'S FIXTURE WAS A TYPED DATE (29 December 2026). It set goldLiveThrough to a literal 2026-12-30 and asserted a lag of
// 12, which was true only while the scenario file's window ended on 2026-12-18. The window moved to 2026-12-24 and the
// same literal became a 6-day lag - state ok - so the suite went red on the absence rule without the rule changing.
// The override is now derived from the file's own window, so the lag is 12 by construction and what this asserts is
// that a dollar leg more than a week behind prints an ABSENCE rather than a number.
const d12 = new Date(Date.parse(scn.windowTo) + 12 * 86400000).toISOString().slice(0, 10);
const behind = (G as any).scnView({ ...scn, goldLiveThrough: d12 });
t('G7 a dollar leg more than a week older than the gold prints an ABSENCE, not the number', behind.state === 'behind' && /مش متاح/.test(behind.why) && behind.lagDays === 12, behind);
const nofile = (G as any).scnView(null);
t('G8 no file at all prints an absence and no number', nofile.state === 'none' && !/\d/.test(nofile.why.replace(/[^0-9]/g, '') || ''), nofile);
t('G9 one label for one series, in the tile above and in the panel', src.includes("'Fed H.10 (DTWEXBGS)'") && src.includes('دولار: Fed H.10 (DTWEXBGS)') && !src.includes("دولار: FRED لحد"));
process.exit(bad ? 1 : 0);
