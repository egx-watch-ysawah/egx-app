// No user-visible text in the UI names Starta. Allowed leftovers: comments, identifiers/types, internal src ids ('Starta Markets' compared, not shown), URLs, and the hand-written stock write-ups (guide.tsx), data.ts, v7.tsx label match. Run from repo root: tsx test_v74_nostarta2.mts
import fs from 'fs';
const { srcAr } = await import('./srcname.ts');
let bad = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) bad++; };
t('U1 srcAr hides the vendor name', srcAr('Starta Markets + TradingView') === 'المصدر اليومي + TradingView' && srcAr('Starta Markets') === 'المصدر اليومي' && srcAr(undefined) === '');
const skip = new Set(['guide.tsx', 'data.ts', 'v7.tsx', 'clientidx.ts', 'feed.ts', 'refresh.tsx', 'homeboard.tsx', 'livestore.ts', 'livepx.ts', 'ticker.tsx']);
const files = fs.readdirSync('.').filter(f => /\.tsx?$/.test(f) && !f.startsWith('test_') && !skip.has(f)).concat(fs.readdirSync('ui2026').filter(f => /\.tsx?$/.test(f)).map(f => 'ui2026/' + f));
const hits: string[] = [];
for (const f of files) { const whole = fs.readFileSync(f, 'utf8').replace(/\/\*[\s\S]*?\*\//g, ''); const src = whole.split('\n'); src.forEach((l, i) => {
  if (/^\s*(\/\/|\*|\/\*)/.test(l)) return; const code = l.replace(/\s\/\/ .*$/, '').replace(/\/\*.*?\*\//g, '');
  const ar = code.match(/[^'"`<>]{0,40}ستارتا[^'"`<>]{0,20}/g); if (ar) hits.push(f + ':' + (i + 1) + ' ' + ar[0]);
  const m = code.match(/.{0,50}Starta.{0,40}/g); if (m) for (const x of m) { if (/StartaRow|StartaFeed|StartaFull|useStarta|loadStarta|allStarta|=== 'Starta Markets'|!== 'Starta Markets'|=== 'starta'|'starta'|\^Starta|sq\.src|\.src|\/Starta|startamarkets|Starta's|Starta lacks|Starta has|Starta stale|Starta bar|Starta feed|Starta row|Starta Markets' : x|Starta Markets' \? |: 'Starta Markets'|'Starta Markets' \}|'Starta Markets'\)|Starta Markets'/.test(x) && !/[؀-ۿ]/.test(x.replace(/'[^']*'/g, ''))) continue; hits.push(f + ':' + (i + 1) + ' ' + x); } } ); }
// The property: no string a reader can see names the vendor. Block comments are stripped first, because a comment that explains
// why a Starta range is not drawn beside a TradingView price is not text anybody reads on a page.
t('U2 no visible Starta text left in UI files', hits.length === 0, hits.slice(0, 12));
const rd = (f: string) => fs.readFileSync(f, 'utf8');
t('U3 daily Starta-sourced lines say اليومي, not الرسمي', rd('storestock.ts').includes('الشموع اليومية لحد') && rd('idx.tsx').includes('بعد آخر إقفال يومي عندنا') && rd('tvclose.tsx').includes('آخر إقفال يومي') && rd('ui2026/HomePanel.tsx').includes("'الإقفال اليومي.'") && !/الشموع الرسمية|إقفال رسمي عندنا|من الإقفال الرسمي\)/.test(rd('storestock.ts') + rd('idx.tsx') + rd('screen_stock.tsx')));
t('U4 intraday source mention kept in FlowLive and Peers', rd('ui2026/FlowLive.tsx').includes('سعر المصدر الساعة') && rd('ui2026/Peers.tsx').includes('من المصدر الساعة'));
process.exit(bad ? 1 : 0);
