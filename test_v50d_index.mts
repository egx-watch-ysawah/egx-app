// Fails when the store index is rejected or does not drive the list rows. Run from the repo root: tsx test_v50d_index.mts
import fs from 'fs';
const store = JSON.parse(fs.readFileSync('store/index.json', 'utf8')); const old = JSON.parse(fs.readFileSync('idx/index.json', 'utf8'));
(globalThis as any).window = {};
(globalThis as any).fetch = async (u: string) => ({ ok: true, json: async () => JSON.parse(fs.readFileSync(String(u).split('?')[0], 'utf8')) });
const { loadStoreIndex, overlayStoreIndex, overlaySpark } = await import('./storeindex.ts');
let bad = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) bad++; };
const si = await loadStoreIndex(); t('T1 index of schema ' + store.schema + ' is accepted', !!si);
const o = overlayStoreIndex(old, si); const nRows = old.rows.filter((r: any) => si && si.rows[r.code] && ['normal', 'short', 'flagged'].includes(si.rows[r.code].status)).length;
t('T2 every old row with a store row comes from the store', o.storeRows === nRows && nRows > 80, [o.storeRows, nRows]);
const bad2 = o.rows.filter((r: any) => { const s = si.rows[r.code]; return s && ['normal', 'short', 'flagged'].includes(s.status) && (r.close !== s.close || r.date !== s.date || r.chg !== s.chg); }).map((r: any) => r.code); t('T3 close, date and change equal the store row', !bad2.length, bad2);
const arab = o.rows.find((r: any) => r.code === 'ARAB'); t('T4 ARAB shows the store close and date, no votes (flagged)', arab && arab.close === si.rows.ARAB.close && arab.date === si.rows.ARAB.date && !arab.votes, arab && [arab.close, arab.date]);
t('T5 names and list membership stay from idx/index.json', o.rows.every((r: any, i: number) => r.name === old.rows[i].name && JSON.stringify(r.lists) === JSON.stringify(old.rows[i].lists)));
// T6 MOVES TO THE NEXT MINUTE FIRST (26 December 2026). loadStoreIndex now keeps the minute's answer - one minute, one
// fetch - so a test that swaps fetch inside the same minute gets the cached file and never exercises the rejection. The
// memo is the contract, so the test asks for a fresh minute rather than the memo being loosened to suit it.
t('T6 unknown schema is rejected', !(await (async () => { const f = (globalThis as any).fetch; const rn = Date.now; const base = rn(); (Date as any).now = () => base + 61000; (globalThis as any).fetch = async () => ({ ok: true, json: async () => ({ schema: 9, rows: {} }) }); const r = await loadStoreIndex(); (globalThis as any).fetch = f; (Date as any).now = rn; return r; })()));
t('T7 no store index leaves the old index', overlayStoreIndex(old, null) === old);
const sp = overlaySpark(JSON.parse(fs.readFileSync('idx/spark.json', 'utf8')), si); const sb = Object.keys(si.rows).filter(k => si.rows[k].spark && JSON.stringify(sp[k].c) !== JSON.stringify(si.rows[k].spark.c)); t('T8 spark lines equal the store index spark', !sb.length, sb);
process.exit(bad ? 1 : 0);
