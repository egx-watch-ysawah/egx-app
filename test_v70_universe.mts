// Count and rows must agree with the site after removals: a removed code never renders as a row, the total is the sum of the rows, and the EGX30/EGX70 rows follow membership. Run from repo root: tsx test_v70_universe.mts
import fs from 'fs';
(globalThis as any).window = {}; (globalThis as any).localStorage = { getItem: () => null, setItem() {} }; (globalThis as any).fetch = async () => ({ ok: false, json: async () => null });
const U = await import('./ui2026/Universe.tsx');
const R = await import('./removedCodes.ts');
let bad = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) bad++; };
const raw = JSON.parse(fs.readFileSync('universe.json', 'utf8'));
const uni: any = U.buildUni(raw);
const removed: string[] = [...R.REMOVED_CODES];
const inRows = (u: any, c: string) => u.s30.has(c) || u.s70.has(c) || u.sO.has(c);
const listedRaw = [...raw.egx30, ...raw.egx70, ...raw.others].map((c: string) => c.toUpperCase());
const stillListed = removed.filter(c => listedRaw.includes(c));
t('T1 no removed code is a row, even though universe.json still lists ' + stillListed.length + ' of them', uni.ok === true && !removed.some(c => inRows(uni, c)), removed.filter(c => inRows(uni, c)));
t('T2 the total is the sum of the rows: ' + uni.total + ' = ' + uni.n30 + ' + ' + uni.n70 + ' + ' + uni.nO, uni.ok === true && uni.total === uni.n30 + uni.n70 + uni.nO && uni.total === 228, uni.total);
t('T3 EGX30 and EGX70 rows follow membership (30 and 69 today, no removed code inside them)', uni.n30 === 30 && uni.n70 === 69 && !removed.some(c => uni.s30.has(c) || uni.s70.has(c)));
{ const j = JSON.parse(JSON.stringify(raw)); j.egx30 = [...j.egx30, 'ALXD']; j.total = j.total + 1; const u2: any = U.buildUni(j);
  t('T4 a removed code added to EGX30 drops out of the rows and the count stays the sum', u2.ok === true && !u2.s30.has('ALXD') && u2.n30 === 30 && u2.total === 228, [u2.ok, u2.n30, u2.total]); }
{ const j = JSON.parse(JSON.stringify(raw)); j.total = 999; const u3: any = U.buildUni(j);
  t('T5 a total that is neither the sum nor the sum plus the removed rows shows no number', u3.ok === false && u3.total === 228, [u3.ok, u3.total]); }
{ const j = JSON.parse(JSON.stringify(raw)); j.others = [...j.others, 'ALXD']; j.total = j.total + 1; const u4: any = U.buildUni(j);
  t('T6 a removed code that is still listed does not break the number (the file total counting it is accepted)', u4.ok === true && u4.total === 228 && !u4.sO.has('ALXD'), [u4.ok, u4.total]); }
process.exit(bad ? 1 : 0);
