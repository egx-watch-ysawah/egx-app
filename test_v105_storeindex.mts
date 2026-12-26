// One minute, one fetch of store/index.json. Written 26 December 2026: loadStoreIndex shared only among callers that
// overlapped in time, so a second component mounting after the first resolved downloaded the file again - and 11 files
// call it. The URL already carries a minute bucket, so the answer cannot change inside a minute.
import fs from 'fs';
(globalThis as any).window = {};
let fetches = 0;
(globalThis as any).fetch = async (u: string) => { fetches++; return { ok: true, json: async () => ({ schema: 3, rows: { X: { status: 'normal', close: 1, date: '2026-12-24', chg: 0 } } }) }; };
const realNow = Date.now; let fake = Date.parse('2026-12-26T12:00:10+02:00'); (Date as any).now = () => fake;
const S: any = await import('./storeindex.ts');
let bad = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) bad++; };

const a = await S.loadStoreIndex(); const after1 = fetches;
const b = await S.loadStoreIndex(); const after2 = fetches;
t('S1 two calls in one minute, one fetch', after1 === 1 && after2 === 1, [after1, after2]);
t('S2 and both get the same answer', a === b && !!a, [a === b]);

fake += 60 * 1000;                                  // the next minute bucket
const c = await S.loadStoreIndex(); const after3 = fetches;
t('S3 the next minute fetches again', after3 === 2, after3);
t('S4 and it is a different promise', c !== a);

// A failure inside the minute is not cached as success: loadStoreIndex0 returns null on error and the minute keeps it,
// which is the same one-minute answer the URL promises. The next minute tries again.
t('S5 the memo is keyed on the minute, not on the promise', fs.readFileSync('storeindex.ts', 'utf8').indexOf('if (siP && siMinute === m) return siP;') > 0);
// S5b. NO CALLER READS THE FILE BEHIND THE MEMO (main, 26 December 2026). prelim.tsx fetched store/index.json itself with
// no minute bucket and FairSix went through lj(), which appends Date.now() - two callers the memo did not cover, and the
// day the memo's answer changes they would be the pages showing the old one with nobody knowing why. A caller either uses
// loadStoreIndex or it is a defect; this fails if one comes back.
const direct = ['prelim.tsx', 'ui2026/FairSix.tsx', 'ui2026/Lists.tsx', 'others.tsx', 'idx.tsx', 'homeboard.tsx', 'livestore.ts', 'ui2026/Signals.tsx']
  .filter(f => { try { const t0 = fs.readFileSync(f, 'utf8'); return t0.indexOf("fetch('store/index.json'") >= 0 || t0.indexOf("lj('store/index.json'") >= 0; } catch { return false; } });
t('S5b no caller fetches store/index.json outside the memo', direct.length === 0, direct);
t('S6 the URL still carries the minute bucket, so the cache cannot outlive the file', fs.readFileSync('storeindex.ts', 'utf8').indexOf("Math.floor(Date.now() / 60000)") > 0);
(Date as any).now = realNow;
process.exit(bad ? 1 : 0);
