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
process.exit(bad ? 1 : 0);
