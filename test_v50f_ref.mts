// Fails when the day-change base is not filled for every store code. MOCK rows stand in for index v4 (prev_close, prev_date). Run: tsx test_v50f_ref.mts
(globalThis as any).window = {};
const { refFromStoreIndex } = await import('./storeindex.ts');
let bad = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) bad++; };
const si = { schema: 3, rows: {
  A: { status: 'normal', close: 10, date: '2026-11-30', prev_close: 9.5, prev_date: '2026-11-29' },
  B: { status: 'flagged', close: 20, date: '2026-11-26' },
  C: { status: 'normal', close: 30, date: '2026-11-30' },
  D: { status: 'normal', close: 5, date: '2026-11-30', prev_close: 5, prev_date: '2026-11-30' },
  E: { status: 'nodata', close: 7, date: '2026-11-26' } } };
const r = refFromStoreIndex(si, '2026-11-30');
t('A today: base is prev_close', r.A && r.A[0] === 9.5 && r.A[1] === '2026-11-29', r.A);
t('B older close: base is the close itself (flagged too)', r.B && r.B[0] === 20 && r.B[1] === '2026-11-26', r.B);
t('C today without prev: no base, no guess', !r.C, r.C);
t('D prev_date not before date: rejected', !r.D, r.D);
t('E bad status: no base', !r.E, r.E);
t('null index gives nothing', Object.keys(refFromStoreIndex(null, '2026-11-30')).length === 0);
const r2 = refFromStoreIndex(si, '2026-12-01'); t('A on a later day uses the close itself', r2.A && r2.A[0] === 10, r2.A);
import fs from 'fs';
(globalThis as any).fetch = async (u: string) => ({ ok: true, json: async () => JSON.parse(fs.readFileSync(String(u).split('?')[0], 'utf8')) });
const { loadStoreIndex } = await import('./storeindex.ts');
const real = await loadStoreIndex(); t('R1 real index v4 (schema 3) is accepted', !!real && real.schema === 3);
const rr = real ? refFromStoreIndex(real, '2026-11-30') : {}; const n = real ? Object.keys(real.rows).filter(k => ['normal', 'short', 'flagged'].includes(real.rows[k].status)).length : 0;
t('R2 every usable store code gets a base', Object.keys(rr).length === n && n > 100, [Object.keys(rr).length, n]);
t('R3 ACAP and ARAB have a base', !!rr.ACAP && !!rr.ARAB, [rr.ACAP, rr.ARAB]);
t('R4 base date is before the close date when the close is today', Object.keys(rr).every(k => real.rows[k].date < '2026-11-30' ? rr[k][1] === real.rows[k].date : rr[k][1] < real.rows[k].date));
process.exit(bad ? 1 : 0);
