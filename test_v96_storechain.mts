// The stock page's store file: asked for at boot, in parallel with files_index.json, never behind it. Run from repo root: tsx test_v96_storechain.mts
import fs from 'fs';
let bad = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) bad++; };
const SRC = fs.readFileSync('storestock.ts', 'utf8');
const MAIN = fs.readFileSync('main.tsx', 'utf8');
t('F1 the store file is requested directly, not after files_index.json', !/hasFile\('store'/.test(SRC) && /fetchT\('store\/' \+ code \+ '\.json'\)/.test(SRC));
t('F2 a 404 is a real answer and a 5xx is a failure', /r\.status !== 404/.test(SRC));
t('F3 the route store file starts at boot, before the app mounts', MAIN.indexOf('loadStoreFileX(c0)') > 0 && MAIN.indexOf('loadStoreFileX(c0)') < MAIN.indexOf('createRoot('));
// behaviour, with a stubbed fetch
const calls: string[] = [];
let mode: 'ok' | '404' | '500' | 'throw' = 'ok';
(globalThis as any).fetch = (url: string) => {
  calls.push(url);
  if (mode === 'throw') return Promise.reject(new Error('network'));
  const status = mode === 'ok' ? 200 : mode === '404' ? 404 : 500;
  return Promise.resolve({ ok: status === 200, status, json: () => Promise.resolve({ code: 'TEST', status: 'normal', as_of: '2026-12-02', bars: [], segments: [] }) });
};
const S = await import('./storestock.ts');
const load = (S as any).loadStoreFileX as (c: string) => Promise<{ j: any; fail: boolean }>;
mode = '404'; calls.length = 0;
let r = await load('AAA');
t('F4 a 404 gives no file, no failure and no retry', r.j === null && r.fail === false && calls.length === 1, { r, calls });
mode = '500'; calls.length = 0;
r = await load('BBB');
t('F5 a 500 is a failure, asked once (an HTTP error is not a network error)', r.fail === true && calls.length === 1, { r, calls });
mode = 'throw'; calls.length = 0;
r = await load('DDD');
t('F5b a network error is retried once, then reported as a failure', r.fail === true && calls.length === 2, { r, calls });
mode = 'ok'; calls.length = 0;
r = await load('CCC');
t('F6 a good file is returned', !!r.j && r.fail === false, { r, calls });
const before = calls.length;
await load('CCC');
t('F7 the file is asked for once per code, the boot request and the page share it', calls.length === before, { before, after: calls.length });
console.log(bad ? 'FAILED ' + bad : 'ALL PASS');
process.exit(bad ? 1 : 0);
