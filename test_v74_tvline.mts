// The stock-page TV close line says plainly that the row is delayed and its volume is not final. Run from repo root: tsx test_v74_tvline.mts
import fs from 'fs';
(globalThis as any).window = {};
const T: any = await import('./tvclose.tsx'); const R: any = await import('react-dom/server'); const React: any = await import('react');
let bad = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) bad++; };
const h: string = R.renderToStaticMarkup(React.createElement(T.TvLine, { tv: { session_date: '2026-11-30', close: 124.5 } }));
const txt = h.replace(/<[^>]+>/g, '');
t('L1 TvLine reads: آخر إقفال 30/11: 124.50 من TradingView، متأخر وحجمه مش نهائي', txt === 'آخر إقفال 30/11: 124.50 من TradingView، متأخر وحجمه مش نهائي', txt);
t('L2 old "· من TradingView" settled wording is gone', !txt.includes('· من TradingView'));
const lp = fs.readFileSync('ui2026/LivePrice.tsx', 'utf8');
t('L3 the change-from-close line carries the same wording', lp.includes('آخر إقفال {d(tv.session_date)} من TradingView، متأخر وحجمه مش نهائي{ch !== null && base') && !lp.includes('>إقفال {d(tv.session_date)} · من TradingView'));
process.exit(bad ? 1 : 0);
