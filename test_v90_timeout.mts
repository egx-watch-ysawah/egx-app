// A hung request gets one timeout and one retry, and the page says so instead of loading forever. Run from repo root: tsx test_v90_timeout.mts
import fs from 'fs';
let bad = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) bad++; };
const N = await import('./net.ts');
const { fetchT, retryOnce, miss, TMO_MS } = N as any;

t('T0 the timeout is 15 s', TMO_MS === 15000);

let aborted = 0; let sawSignal = false;
(globalThis as any).fetch = (u: any, o: any) => { sawSignal = !!(o && o.signal); return new Promise((_, rej) => { if (o && o.signal) o.signal.addEventListener('abort', () => { aborted++; const e: any = new Error('aborted'); e.name = 'AbortError'; rej(e); }); }); };
const t0 = Date.now();
let abortedErr: any = null;
const race = await Promise.race([fetchT('x.json', 40).then(() => 'resolved', (e: any) => { abortedErr = e; return 'rejected'; }), new Promise(r => setTimeout(() => r('hung'), 1000))]);
const ms = Date.now() - t0;
t('T1 a hung request is aborted at the timeout, not left open', race === 'rejected' && aborted === 1 && ms >= 30 && ms < 400, { race, aborted, ms, err: String(abortedErr) });
t('T2 the request carries an abort signal', sawSignal);

let calls = 0;
(globalThis as any).fetch = async () => { calls++; throw new Error('network'); };
let e1: any = null; try { await retryOnce(() => fetchT('y.json', 50)); } catch (e) { e1 = e; }
t('T3 a network error is retried exactly once (two calls)', calls === 2 && !!e1, calls);
calls = 0;
(globalThis as any).fetch = async () => { calls++; throw miss('z.json'); };
let e2: any = null; try { await retryOnce(() => fetchT('z.json', 50)); } catch (e) { e2 = e; }
t('T4 a missing file is not retried (one call) and stays marked a miss', calls === 1 && !!(e2 && e2.miss), calls);
calls = 0;
(globalThis as any).fetch = async () => { calls++; if (calls === 1) throw new Error('network'); return { ok: true, json: async () => ({ rows: [] }) }; };
const ok = await retryOnce(() => fetchT('w.json', 50));
t('T5 a request that fails once and then answers recovers with data', calls === 2 && !!ok && ok.ok, calls);

const idx = fs.readFileSync('idx.tsx', 'utf8');
t('W1 the stock file read uses the timeout and the retry, and clears a failed read', idx.includes('return fetchT(p);') && idx.includes("cache[p] = retryOnce(() => oneJson(p)).catch(e => { delete cache[p]; throw e; })"));
t('W2 a missing idx file is a miss, so it is not retried', idx.includes("if (!h) throw miss(p);") && idx.includes("if (!r.ok) throw miss(p);"));
// W3 follows the hook's contract, not one line of it: the retry button added a settled-attempt counter (22 December
// 2026, 660ec2a), and the counter is what lets the button stop saying it is retrying. Slow, network-vs-miss and the
// counter are asserted together, so dropping any one of the three goes red.
t('W3 useJson reports slow and network-failure separately, and counts a settled attempt', idx.includes('return [d, e, sl, nt, sq] as const') && idx.includes('setNt(!(err && err.miss))') && idx.includes('setSq(x => x + 1)'));
t('W4 the stock page says it is retrying, then says it failed', idx.includes('slow1 || stS.slow ? SLOW_AR : hardFail ? NETFAIL_AR') && idx.includes('if (err && !hardFail)'));
t('W5 the list page says it is retrying', idx.includes('slowL ? SLOW_AR') && !idx.includes('SLOW_LIST_AR'));
const ss = fs.readFileSync('storestock.ts', 'utf8');
t('W6 the store file read uses the timeout and the retry', ss.includes("retryOnce(() => fetchT('store/' + code + '.json'))") && ss.includes('TMO_MS'));
t('W7 a store 404 is not a failure, only a read that could not happen', ss.includes('fail: r.status !== 404'));
t('W8 the store hook reports slow and fail', ss.includes('slow: !!enabled && !done && sl') && ss.includes('fail: !!(enabled && f && f.code === code && f.fail)'));
t('W9 the shared index and the file index use the same timeout', fs.readFileSync('sharedidx.ts', 'utf8').includes("retryOnce(() => fetchT('idx/index.json'))") && fs.readFileSync('ui2026/FileIndex.ts', 'utf8').includes('fetchT(') && fs.readFileSync('storeindex.ts', 'utf8').includes("fetchT('store/index.json?t='"));
t('W10 no bare fetch left on these four reads', !/cache\[p\] = .*[^T]fetch\(p, \{ cache: 'no-store' \}\)/.test(idx) && !/fetch\('store\/' \+ code/.test(ss));
console.log(bad ? 'FAILED ' + bad : 'ALL PASS'); process.exit(bad ? 1 : 0);
