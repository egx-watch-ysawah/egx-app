// A stock route in any case opens the capital-code page (#/s/comi is #/s/COMI). Run from repo root: tsx test_v89_routecase.mts
import fs from 'fs';
(globalThis as any).window = {}; (globalThis as any).location = { hash: '' };
(globalThis as any).fetch = async () => ({ ok: false, json: async () => null });
const P = await import('./page.ts');
let bad = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) bad++; };
const rc = (P as any).routeCode as (c: any) => string;
t('R0 routeCode is exported', typeof rc === 'function');
const tbl: [any, string][] = [['comi', 'COMI'], ['Comi', 'COMI'], ['COMI', 'COMI'], [' cOmI ', 'COMI'], ['egs370o1c013', 'EGS370O1C013'], ['VLMRA', 'VLMRA'], ['', ''], [null, ''], [undefined, '']];
t('R1 any case maps to the capital code', tbl.every(([a, b]) => rc(a) === b), tbl.filter(([a, b]) => rc(a) !== b));
t('R2 a capital code is unchanged', ['COMI', 'ORHD', 'HRHO', 'VLMRA'].every(c => rc(c) === c));
const I = fs.readFileSync('idx.tsx', 'utf8');
const stock = I.slice(I.indexOf('export function IdxStock()'), I.indexOf('export function PageSwitch'));
const inner = I.slice(I.indexOf('function IdxStockInner('), I.indexOf('function IdxStockInner(') + 900);
t('R3 the /s/:code route uppercases its param before the page gate and the data fetch', /const kc = routeCode\(kc0\)/.test(stock) && /usePageGate\(kc\)/.test(stock) && !/usePageGate\(kc0\)/.test(stock), stock.slice(0, 300));
t('R4 the inner stock page uppercases the param it reads itself', /const code0 = routeCode\(codeP \|\| prm\.code \|\| ''\)/.test(inner), inner.slice(0, 300));
t('R5 both /s/ and /o/ routes go through IdxStock', /path="\/s\/:code" element=\{<IdxStock\/>\}/.test(fs.readFileSync('App.tsx', 'utf8')) && /path="\/o\/:code" element=\{<IdxStock\/>\}/.test(fs.readFileSync('App.tsx', 'utf8')));
t('R6 no direct prm.code reaches the fetches', !/useJson\('idx\/' \+ (prm\.code|kc0)/.test(I));
console.log(bad ? 'FAILED ' + bad : 'ALL PASS'); process.exit(bad ? 1 : 0);
