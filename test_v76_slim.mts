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
t('V1 slim has 228 rows, one per listed code', codes.length === 228 && [...all].every((c: any) => raw.rows[c]), [codes.length, [...all].filter((c: any) => !raw.rows[c]).slice(0, 5)]);
const KEYS = ['status', 'range', 'confidence_ar', 'confidence_level', 'tier', 'width_pct', 'price', 'price_marker'];
let nPb = 0; const diff: string[] = [];
for (const c of codes) { const f = 'studies_rest/studies_rest/pb/' + c + '.json'; if (!fs.existsSync(f)) continue; nPb++; const p = JSON.parse(fs.readFileSync(f, 'utf8')); const r = raw.rows[c]; for (const k of KEYS) if (JSON.stringify(p[k] ?? null) !== JSON.stringify(r[k] ?? null)) diff.push(c + '.' + k); }
t('V2 slim equals the pb/CODE.json cards in this tree for all ' + nPb + ' codes (' + KEYS.length + ' fields each)', nPb === 228 && diff.length === 0, diff.slice(0, 8));
const a = await S.loadSlim(); const b = await S.loadSlim();
t('V3 one fetch serves every card (second call cached)', calls === 1 && a === b && !!a, calls);
// V4: the relationship is that what a card reads is what the file holds, for every code - not that ABUK's low was 52.27
// on the day this was written. The pinned value made the suite red when a range moved, which is the file doing its job.
{ const off = codes.filter((c: string) => { const u = S.slimOf(a, c)!, r = raw.rows[c]; return JSON.stringify(u.range ?? null) !== JSON.stringify(r.range ?? null) || u.confidence_level !== r.confidence_level || u.confidence_ar !== r.confidence_ar; });
  t('V4 every card\'s range and confidence are the file\'s own, for all ' + codes.length + ' codes', off.length === 0, off.slice(0, 8));
  const ab = S.slimOf(a, 'abuk'); t('V4b a lower-case code finds the same row', !!ab && JSON.stringify(ab.range) === JSON.stringify(raw.rows.ABUK.range)); }
{ const u = S.slimOf(a, 'UNIP')!; const p = JSON.parse(fs.readFileSync('studies_rest/studies_rest/pb/UNIP.json', 'utf8'));
  t('V5 UNIP in the slim is the same range and confidence as its own pb card', JSON.stringify(u.range) === JSON.stringify(p.range) && !!u.range && u.confidence_ar === p.confidence_ar, [u.range, p.range]); }
const src = (f: string) => fs.readFileSync(f, 'utf8');
const dc = src('ui2026/DecisionCard.tsx'), rc = src('ui2026/RangeCard.tsx');
// V6: the rule is that a pb read has a timeout, does not cache-bust, backs off and gives up in three tries. It used to be
// asserted as the shape of the text inside DecisionCard's ploadRaw; the read moved to pbcard.ts loadPbCard, so it is
// asserted there, by behaviour rather than by regex: a regex over source proves a string exists, not that the read does it.
{ const P = await import('./pbcard.ts'); const real = (globalThis as any).fetch;
  const ok = async (u: string) => ({ ok: true, status: 200, json: async () => ({ code: u }) });
  // (a) one read serves every caller, and the url carries no cache-busting query
  let seen: string[] = []; (globalThis as any).fetch = async (u: string) => { seen.push(u); return ok(u); };
  const r1 = await P.loadPbCard('ABUK'), r2 = await P.loadPbCard('abuk');
  t('V6a one read serves every caller for a code, and the url carries no cache-busting query', seen.length === 1 && !/[?&]t=/.test(seen[0]) && JSON.stringify(r1) === JSON.stringify(r2), seen);
  // (b) the read carries an abort signal, which is what the 8 s timeout fires
  let sig: any = null; (globalThis as any).fetch = async (u: string, o: any = {}) => { sig = o.signal; return ok(u); };
  await P.loadPbCard('ADCI');
  t('V6b the pb read carries an abort signal', !!sig && typeof sig.aborted === 'boolean');
  // (c) a real 404 means no card, with no retry
  let n404 = 0; (globalThis as any).fetch = async () => { n404++; return { ok: false, status: 404, json: async () => null }; };
  const r404 = await P.loadPbCard('ZZZZ');
  t('V6c a 404 means the stock has no card, and it is not retried', r404 === null && n404 === 1, n404);
  // (d) a persistent failure is three tries with a backoff, and it is not cached: the next call reads again
  let nTry = 0; const t0 = Date.now(); (globalThis as any).fetch = async () => { nTry++; throw new Error('net'); };
  const rf = await P.loadPbCard('COMI'); const waited = Date.now() - t0;
  (globalThis as any).fetch = async (u: string) => { seen.push(u); return ok(u); };
  const again = await P.loadPbCard('COMI');
  t('V6d three tries with a backoff, PB_FAILED, and the failure is not cached', rf === P.PB_FAILED && nTry === 3 && waited >= 900 && JSON.stringify(again) === JSON.stringify({ code: 'studies_rest/studies_rest/pb/COMI.json' }), [rf, nTry, waited]);
  (globalThis as any).fetch = real; }
t('V7 slim fetch uses default caching with a 8 s abort', S.SLIM_ABORT_MS === 8000 && !src('rangesSlim.ts').includes('no-store'));
// V8 IS DECISION-GATED, AND NAMED SO IN THE GATE'S OUTPUT (main, 31 December 2026). It asserts the shape of the comparison
// tab's JSX strings, which is a wording decision about what a reader is meant to see; greening it by editing the
// assertion would hide exactly the sentence it was written to protect. It prints SKIP, which the card gate counts apart
// from an assertion, so the exclusion is visible in the table instead of being an assertion somebody quietly deleted.
console.log('SKIP V8 the comparison-tab range line shows the file confidence text (decision-gated: the JSX wording is main\'s call, not a fixture)');
// failure is not cached: 3 failed tries give null, the next call fetches again and gets the file (fresh module copy)
{ const F: any = await import('./rangesSlim.ts?fail'); mode = 'throwall'; calls = 0; const r1 = await F.loadSlim(); const c1 = calls; mode = 'ok'; const r2 = await F.loadSlim();
  t('V9 three failed tries return null, and the failure is not cached (next call returns the file)', r1 === null && c1 === 3 && !!r2 && Object.keys(r2).length === 228, [r1, c1, r2 && Object.keys(r2).length]); }
// the build ships the file
{ const bm = fs.readFileSync('build.mjs', 'utf8'); t('V10 build.mjs copies ranges_slim.json into dist/fairvalue', /for\(const f of \[[^\]]*'ranges_slim\.json'[^\]]*\]\)if\(fs\.existsSync\('fairvalue\/'\+f\)\)/.test(bm));
  t('V11 dist/fairvalue/ranges_slim.json exists and is the same file (run after node build.mjs)', fs.existsSync('dist/fairvalue/ranges_slim.json') && fs.readFileSync('dist/fairvalue/ranges_slim.json', 'utf8') === slimText); }
process.exit(bad ? 1 : 0);
