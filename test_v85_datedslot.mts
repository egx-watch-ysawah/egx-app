// Card templates: the session date next to a price slot is a {price_date:0} slot and prints the store date. Run from repo root: tsx test_v85_datedslot.mts
import fs from 'fs';
// Pinned to the 2 Dec 2026 build: these assertions state that day's facts. On any other session they would fail for the wrong reason, so they stand down and say so;
// the session-parametrised checks (close_build_check.py, test_close_build.py) cover each new day.
{ const PIN = '2026-12-02', LIVE = JSON.parse(fs.readFileSync('store/index.json', 'utf8')).as_of_max; if (LIVE !== PIN) { console.log('SKIP pinned to ' + PIN + ', store session is ' + LIVE); process.exit(0); } }
(globalThis as any).window = {};
const M = await import('./multiples.ts');
let f = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) f++; };
const tp = JSON.parse(fs.readFileSync('fairvalue/card_templates.json', 'utf8')), inp = JSON.parse(fs.readFileSync('fairvalue/ui_inputs.json', 'utf8')), si = JSON.parse(fs.readFileSync('store/index.json', 'utf8'));
const dir = 'studies_rest/studies_rest/pb/'; const CODES = ['CCAP', 'CRST', 'DTPP', 'FIRE', 'GRCA', 'GTWL', 'MEPA', 'PRCL', 'UNIP'];
const raw = JSON.stringify(CODES.map(c => tp.rows[c].fields));
t('S1 no price-session date is hardcoded in the nine templates (the old phrases are gone)', !/لجلسة 26 نوفمبر 2026|بتاريخ 26 نوفمبر 2026، وحجم|\(30 نوفمبر 2026\)|من جلسة 26 نوفمبر 2026|سوق 26 نوفمبر 2026|مرة منها \(26 نوفمبر\)|على إغلاق 26 نوفمبر 2026/.test(raw));
t('S2 the slot is documented and used', !!tp.slots.price_date && raw.split('{price_date:0}').length - 1 === 14, raw.split('{price_date:0}').length - 1);
const out: Record<string, string> = {};
for (const c of CODES) { const d = JSON.parse(fs.readFileSync(dir + c + '.json', 'utf8')); const sr = si.rows[c]; const r: any = M.fillTemplatePb(d, tp.rows[c], sr, inp.rows[c], tp.near_pct, (tp.uncovered_codes || []).includes(c), tp.edge_pct); out[c] = r.status === 'none' ? '' : JSON.stringify(r.card); }
const REQ = ['CCAP', 'FIRE', 'GTWL', 'MEPA', 'PRCL'];   // rendered pages whose line is visible at today's marker; CRST GRCA DTPP are store-flagged (scope text, no price line), UNIP's line is hidden by its marker condition
t('S3 rendered pages (' + REQ.join(' ') + ') show 2 ديسمبر 2026, no unrendered slot, no 26 نوفمبر 2026 beside the price', REQ.every(c => si.rows[c].date === '2026-12-02' && out[c].includes('2 ديسمبر 2026') && !out[c].includes('{price_date')), REQ.filter(c => !out[c].includes('2 ديسمبر 2026')));
t('S3b no rendered card of the nine carries an unrendered slot', CODES.every(c => !out[c].includes('{price_date')));
t('S4 FIRE page: price 4.43 with 2 ديسمبر 2026, no 26 نوفمبر', out.FIRE.includes('السعر المسجل 4.43 في 2 ديسمبر 2026') && !out.FIRE.includes('26 نوفمبر 2026'), out.FIRE.slice(0, 200));
// the same card at a store row dated 26 Nov prints 26 نوفمبر 2026 (the slot follows the date, it is not a new constant)
const d = JSON.parse(fs.readFileSync(dir + 'FIRE.json', 'utf8')); const r2: any = M.fillTemplatePb(d, tp.rows.FIRE, { ...si.rows.FIRE, date: '2026-11-26' }, inp.rows.FIRE, tp.near_pct, false, tp.edge_pct);
t('S5 slot follows the store date: a 26 Nov row prints 26 نوفمبر 2026', JSON.stringify(r2.card).includes('26 نوفمبر 2026'));
console.log(f ? 'FAILED ' + f : 'ALL PASS'); process.exit(f ? 1 : 0);
