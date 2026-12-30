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
// L3 IS A PROPERTY, NOT A SENTENCE (main, 30 December 2026). The old assertion pinned a component's literal text and went
// red the moment that sentence was improved, which is a test of a string rather than of what the page promises. The
// promise is: the delay a reader sees is computed from the read age, the line that prints it calls the one label, and no
// surface types a delay number of its own. These three assertions state that, so a rewording cannot make them red while
// a typed number would.
const tvBodyRaw = (lp.split('function TvPriceBlock')[1] || '').split(/\n(?:function |export )/)[0];
// comments stripped: a comment may quote the old literal while explaining why it went, and a test that reads comments
// tests the prose rather than the code.
const tvBody = tvBodyRaw.replace(/\/\/[^\n]*/g, '').replace(/\/\*[\s\S]*?\*\//g, '');
t('L3a the delay is computed from a read age, not typed', /const readAge[^;]*ageMin\(/.test(lp) && /const delayMin = readAge === null \? null : 15 \+ Math\.round\(readAge\)/.test(lp), 'no readAge -> delayMin computation in ui2026/LivePrice.tsx');
t('L3b the TradingView close line prints the computed label and carries no delay number of its own', tvBody.length > 0 && /(delayLabel\(delayMin\)|<DelayNote)/.test(tvBody) && !/متأخر\s*\d+\s*دقيقة/.test(tvBody), tvBody.slice(0, 160));
t('L3c the label has both branches: a number when the age is known, "at least 15" when it is not', lp.includes("'متأخر حوالي ' + delayMin + ' دقيقة'") && lp.includes("'متأخر 15 دقيقة على الأقل'"), 'delayLabel lost a branch');
process.exit(bad ? 1 : 0);
