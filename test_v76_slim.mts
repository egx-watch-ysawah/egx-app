// Slim ranges file wiring: one cached fetch, quick retry, same numbers as pb/CODE.json, confidence shown in the comparison tab line. Run from repo root: tsx test_v76_slim.mts
import fs from 'fs';
const realFetch = (globalThis as any).fetch;
(globalThis as any).window = {};
let calls = 0, mode = 'ok'; const slimText = fs.readFileSync('fairvalue/ranges_slim.json', 'utf8');
(globalThis as any).fetch = async (u: string, o: any = {}) => { calls++; if (mode === 'throw1' && calls === 1) throw new Error('net'); if (mode === 'throwall') throw new Error('net'); if (mode === '404') return { ok: false, status: 404, json: async () => null }; return { ok: true, status: 200, json: async () => JSON.parse(slimText) }; };
const S = await import('./rangesSlim.ts');
let bad = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) bad++; };
const raw = JSON.parse(slimText); const codes = Object.keys(raw.rows);
const uni = JSON.parse(fs.readFileSync('universe.json', 'utf8')); const all = new Set([...uni.egx30, ...uni.egx70, ...uni.others]);
t('V1 slim has 232 rows, one per listed code', codes.length === 232 && [...all].every((c: any) => raw.rows[c]), [codes.length, [...all].filter((c: any) => !raw.rows[c]).slice(0, 5)]);
const KEYS = ['status', 'range', 'confidence_ar', 'confidence_level', 'tier', 'width_pct', 'price', 'price_marker'];
let nPb = 0; const stale = new Set<string>();
for (const c of codes) { const f = 'studies_rest/studies_rest/pb/' + c + '.json'; if (!fs.existsSync(f)) continue; nPb++; const p = JSON.parse(fs.readFileSync(f, 'utf8')); const r = raw.rows[c]; if (KEYS.some(k => JSON.stringify(p[k] ?? null) !== JSON.stringify(r[k] ?? null))) stale.add(c); }
// the local pb copies of a few codes are older than the published ones: those are compared with the published pb file instead
const liveBad: string[] = [];
for (const c of stale) { try { const p = await (await realFetch('https://egx-watch-ysawah.github.io/egx-app/studies_rest/studies_rest/pb/' + c + '.json')).json(); if (KEYS.some(k => JSON.stringify(p[k] ?? null) !== JSON.stringify(raw.rows[c][k] ?? null))) liveBad.push(c); } catch { liveBad.push(c + '(no network)'); } }
t('V2 slim equals pb/CODE.json for all ' + nPb + ' codes (' + stale.size + ' checked against the published pb: ' + [...stale].join(' ') + ')', liveBad.length === 0, liveBad);
const a = await S.loadSlim(); const b = await S.loadSlim();
t('V3 one fetch serves every card (second call cached)', calls === 1 && a === b && !!a, calls);
t('V4 ABUK range and confidence come from the file', S.slimOf(a, 'ABUK')!.range!.low === 47.43 && S.slimOf(a, 'abuk')!.confidence_level === 'medium' && /^ثقة متوسطة/.test(S.slimOf(a, 'ABUK')!.confidence_ar!));
t('V5 UNIP has no range and says so', S.slimOf(a, 'UNIP')!.range == null && S.slimOf(a, 'UNIP')!.confidence_level === 'none');
const src = (f: string) => fs.readFileSync(f, 'utf8');
const dc = src('ui2026/DecisionCard.tsx'), rc = src('ui2026/RangeCard.tsx');
const pbFetch = dc.slice(dc.indexOf("const ploadRaw"), dc.indexOf("const pload ="));
t('V6 pb fetch: 4 s abort, no no-store, quick retry', /ac\.abort\(\), 4000\)/.test(pbFetch) && !pbFetch.includes('12000') && !pbFetch.includes('no-store') && pbFetch.includes('sleep(300 * (i + 1))'), pbFetch.slice(0, 80));
t('V7 slim fetch uses default caching with a 4 s abort', S.SLIM_ABORT_MS === 4000 && !src('rangesSlim.ts').includes('no-store'));
t('V8 the comparison-tab range line shows the file confidence text', rc.includes('{confTxt ? <p data-range-conf="1"') && rc.includes('slimOf(slim, code)') && rc.includes('conf.confidence_ar'));
// failure is not cached: 3 failed tries give null, the next call fetches again and gets the file (fresh module copy)
{ const F: any = await import('./rangesSlim.ts?fail'); mode = 'throwall'; calls = 0; const r1 = await F.loadSlim(); const c1 = calls; mode = 'ok'; const r2 = await F.loadSlim();
  t('V9 three failed tries return null, and the failure is not cached (next call returns the file)', r1 === null && c1 === 3 && !!r2 && Object.keys(r2).length === 232, [r1, c1, r2 && Object.keys(r2).length]); }
// the build ships the file
{ const bm = fs.readFileSync('build.mjs', 'utf8'); t('V10 build.mjs copies ranges_slim.json into dist/fairvalue', /for\(const f of \[[^\]]*'ranges_slim\.json'[^\]]*\]\)if\(fs\.existsSync\('fairvalue\/'\+f\)\)/.test(bm));
  t('V11 dist/fairvalue/ranges_slim.json exists and is the same file (run after node build.mjs)', fs.existsSync('dist/fairvalue/ranges_slim.json') && fs.readFileSync('dist/fairvalue/ranges_slim.json', 'utf8') === slimText); }
process.exit(bad ? 1 : 0);
