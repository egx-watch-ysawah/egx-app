import { build } from 'esbuild';
import fs from 'fs';
import { gunzipSync } from 'node:zlib';
import snapshot from './snapshot.mjs';
if (!fs.existsSync('data.json')) fs.writeFileSync('data.json', gunzipSync(Buffer.from(snapshot, 'base64')));
const freshData=JSON.parse(fs.readFileSync('data.json','utf8'));const fallbackData=JSON.parse(gunzipSync(Buffer.from(snapshot,'base64')).toString());if(!freshData.stocks.BONY?.partial&&!freshData.stocks.BONY?.ok){freshData.stocks.BONY=fallbackData.stocks.BONY;fs.writeFileSync('data.json',JSON.stringify(freshData));}
fs.mkdirSync('dist', { recursive: true });
fs.writeFileSync('data.ts', 'export const DATA: any = ' + fs.readFileSync('data.json', 'utf8') + ';\n');
await build({ entryPoints: ['main.tsx'], bundle: true, minify: true, outfile: 'dist/app.js', loader: { '.css': 'css' }, define: { 'process.env.NODE_ENV': '"production"' }, target: 'es2019' });
const stamp = Date.now().toString(36);
for (const f of ['index.html', 'manifest.webmanifest', 'icon-192.png', 'icon-512.png', 'icon-maskable-512.png']) fs.copyFileSync(f, 'dist/' + f);
if(fs.existsSync('idx'))fs.cpSync('idx','dist/idx',{recursive:true}); if(fs.existsSync('store'))fs.cpSync('store','dist/store',{recursive:true}); if(fs.existsSync('fundamentals.json'))fs.copyFileSync('fundamentals.json','dist/fundamentals.json'); if(fs.existsSync('news.json'))fs.copyFileSync('news.json','dist/news.json'); if(fs.existsSync('fundamentals_rest.json'))fs.copyFileSync('fundamentals_rest.json','dist/fundamentals_rest.json'); if(fs.existsSync('studies_rest'))fs.cpSync('studies_rest','dist/studies_rest',{recursive:true});

// card_codes.json: codes whose pb file is in the card format (headline_ar + lines_ar + numeric price). Derived at build time so the /all list label follows the page card.
try { const pbd = 'studies_rest/studies_rest/pb'; const cc = []; if (fs.existsSync(pbd)) for (const f of fs.readdirSync(pbd)) { if (!f.endsWith('.json')) continue; try { const j = JSON.parse(fs.readFileSync(pbd + '/' + f, 'utf8')); const pr = j && j.price; if (j && j.headline_ar && Array.isArray(j.lines_ar) && (pr === null || (typeof pr === 'number' && isFinite(pr)) || (typeof pr === 'string' && pr.trim() !== '' && isFinite(Number(pr))))) cc.push(f.slice(0, -5).toUpperCase()); } catch (e) {} } fs.mkdirSync('dist/studies_rest/studies_rest', { recursive: true }); fs.writeFileSync('dist/studies_rest/studies_rest/card_codes.json', JSON.stringify({ codes: cc.sort() })); } catch (e) {}
for (const f of ['last_close.json', 'last_close_fallback.json']) if (fs.existsSync(f)) fs.copyFileSync(f, 'dist/' + f);
fs.writeFileSync('dist/index.html',fs.readFileSync('dist/index.html','utf8').replace('src="app.js"','src="app.js?v='+stamp+'"').replace('href="app.css"','href="app.css?v='+stamp+'"'));
fs.writeFileSync('dist/sw.js', fs.readFileSync('sw.js', 'utf8').replace('__V__', stamp));
console.log('built', stamp);

for (const f of ['stock_status.json', 'stock_currency.json', 'flow_signal.json', 'flow_stats.json', 'peer_compare.json', 'universe.json', 'result_card.json', 'signals_live_ledger.json', 'signals_tab.json', 'tv_close_rows.json', 'prelim_bars.json', 'signals_provisional.json', 'range_score_ledger.json', 'egx_holidays.json', ...fs.readdirSync('.').filter(f => /^flow_combo_[A-Z0-9]+\.json$/.test(f))]) if (fs.existsSync(f)) fs.copyFileSync(f, 'dist/' + f);
if(fs.existsSync('gold/scenario.json')){fs.mkdirSync('dist/gold',{recursive:true});fs.copyFileSync('gold/scenario.json','dist/gold/scenario.json');}
if(fs.existsSync('gold/history.jsonl')){fs.mkdirSync('dist/gold',{recursive:true});fs.copyFileSync('gold/history.jsonl','dist/gold/history.jsonl');}
if(fs.existsSync('gold/macro.json')){fs.mkdirSync('dist/gold',{recursive:true});fs.copyFileSync('gold/macro.json','dist/gold/macro.json');}
if(fs.existsSync('gold/news.json')){fs.mkdirSync('dist/gold',{recursive:true});fs.copyFileSync('gold/news.json','dist/gold/news.json');}
// Per-stock files that exist, so the app does not request ones that would 404.
{ const ls = (d, re) => (fs.existsSync(d) ? fs.readdirSync(d).map(f => (re.exec(f) || [])[1]).filter(Boolean) : []); fs.writeFileSync('dist/files_index.json', JSON.stringify({ idx: ls('idx', /^([A-Z0-9]+)\.json$/).filter(c => c !== 'INDEX'), studies: ls('studies_rest/studies_rest', /^([A-Z0-9]+)\.json$/), combo: ls('.', /^flow_combo_([A-Z0-9]+)\.json$/), store: ls('store', /^([A-Z0-9]+)\.json$/).filter(c => c !== 'MANIFEST') })); }
