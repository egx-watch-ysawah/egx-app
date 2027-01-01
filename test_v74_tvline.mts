// The stock-page TV close line says plainly that the row is delayed and its volume is not final. Run from repo root: tsx test_v74_tvline.mts
import fs from 'fs';
(globalThis as any).window = {};
const T: any = await import('./tvclose.tsx'); const R: any = await import('react-dom/server'); const React: any = await import('react');
let bad = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) bad++; };
// L1 IS TWO CASES, NOT ONE SENTENCE (main, 1 January 2027). The line now carries the delay number and the read stamp
// when it has a read, and the honest sentence when it does not - so the pin is the pair, and a case that silently stopped
// being rendered would fail here rather than pass on the other one.
const row = { session_date: '2026-11-30', close: 124.5 };
const h: string = R.renderToStaticMarkup(React.createElement(T.TvLine, { tv: row, at: '' }));
const txt = h.replace(/<[^>]+>/g, '');
t('L1a with no read stamp the line reads: آخر إقفال 30/11: 124.50 من TradingView، متأخر 15 دقيقة على الأقل · وحجمه مش نهائي', txt === 'آخر إقفال 30/11: 124.50 من TradingView، متأخر 15 دقيقة على الأقل · وحجمه مش نهائي', txt);
const READ = new Date(Date.now() - 20 * 60000).toISOString();
const txt2 = R.renderToStaticMarkup(React.createElement(T.TvLine, { tv: row, at: READ })).replace(/<[^>]+>/g, '');
t('L1b with a read the line states the number and the read stamp', /متأخر حوالي (34|35|36) دقيقة/.test(txt2) && txt2.includes('قراءة'), txt2);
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
// L3c FOLLOWS THE LABEL, NOT THE FILE IT USED TO LIVE IN (main, 1 January 2027). delayLabel moved to delaytext.ts so the
// close line can print it without importing a page; the assertion is about the two branches existing, so it reads the
// module that owns them and separately holds the re-export that keeps every existing importer working.
const dt = fs.readFileSync('delaytext.ts', 'utf8');
t('L3c the label has both branches: a number when the age is known, "at least 15" when it is not', dt.includes("'متأخر حوالي ' + delayMin + ' دقيقة'") && dt.includes("'متأخر 15 دقيقة على الأقل'"), 'delayLabel lost a branch');
t('L3d delayLabel is still exported from ui2026/LivePrice.tsx, where its importers look for it', /export \{ delayLabel[^}]*\} from '\.\.\/delaytext'/.test(lp), 'the re-export that keeps the old import path working is gone');
process.exit(bad ? 1 : 0);
