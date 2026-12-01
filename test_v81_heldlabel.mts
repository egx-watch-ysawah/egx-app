import fs from 'fs';
const s = fs.readFileSync(new URL('./ui2026/HomeSignals.tsx', import.meta.url), 'utf8');
let f = 0; const t = (n: string, c: boolean) => { console.log((c ? 'PASS ' : 'FAIL ') + n); if (!c) f++; };
const i = s.indexOf('const hbT = hbl.map'); const L = s.slice(i, i + 400);
t('H1 held_back label_ar is shown as the file wrote it, before the generic lines', /if \(typeof o\.label_ar === 'string' && o\.label_ar\.trim\(\)\) return o\.label_ar\.trim\(\);/.test(L) && L.indexOf('label_ar') < s.indexOf('heldEqualLine(', i));
t('H2 the old lines stay as fallback when there is no label_ar', s.includes("' محتجزة لحد ما بياناتها تكمل'") && s.includes('heldEqualLine(String(o.date'));
console.log(f ? 'FAILED ' + f : 'ALL PASS'); process.exit(f ? 1 : 0);
