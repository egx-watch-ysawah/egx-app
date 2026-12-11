// Card templates: the session date next to a price slot is a {price_date:0} slot and prints the store date. Run from repo root: tsx test_v85_datedslot.mts
import fs from 'fs';
// Session-independent since 11 Dec 2026. This suite used to be pinned to the 2 Dec 2026 build: on any other session it
// printed one SKIP line and exited 0 with no assertion at all, so it could not fail. The pin is gone and no assertion here
// names a date or a price of its own: each one is read from the store row the card is filled with, and the slot is proved
// by filling the same template at a different date and watching the printed date follow.
(globalThis as any).window = {};
const M = await import('./multiples.ts');
let f = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) f++; };
const J = (p: string) => JSON.parse(fs.readFileSync(p, 'utf8'));
const MON = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر'];
const dAr = (iso: string) => { const mm = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(iso || '')); return mm ? Number(mm[3]) + ' ' + MON[Number(mm[2]) - 1] + ' ' + mm[1] : ''; };
const tp = J('fairvalue/card_templates.json'), inp = J('fairvalue/ui_inputs.json'), si = J('store/index.json');
const dir = 'studies_rest/studies_rest/pb/'; const CODES = ['CCAP', 'CRST', 'DTPP', 'FIRE', 'GRCA', 'GTWL', 'MEPA', 'PRCL', 'UNIP'];
const raw = JSON.stringify(CODES.map(c => tp.rows[c].fields));
t('S1 no price-session date is hardcoded in the nine templates (the old phrases are gone)', !/لجلسة 26 نوفمبر 2026|بتاريخ 26 نوفمبر 2026، وحجم|\(30 نوفمبر 2026\)|من جلسة 26 نوفمبر 2026|سوق 26 نوفمبر 2026|مرة منها \(26 نوفمبر\)|على إغلاق 26 نوفمبر 2026/.test(raw));
t('S2 the slot is documented and used by every one of the nine templates', !!tp.slots.price_date && raw.split('{price_date:0}').length - 1 >= CODES.length, raw.split('{price_date:0}').length - 1);
const fill = (c: string, row: any) => { const d = J(dir + c + '.json'); const r: any = M.fillTemplatePb(d, tp.rows[c], row, inp.rows[c], tp.near_pct, (tp.uncovered_codes || []).includes(c), tp.edge_pct); return r.status === 'none' ? '' : JSON.stringify(r.card); };
const out: Record<string, string> = {}; for (const c of CODES) out[c] = fill(c, si.rows[c]);
const withPrice = CODES.filter(c => out[c].includes('السعر'));
t('S3 every rendered price line names the row\'s own date (' + withPrice.join(' ') + ') and carries no unfilled slot', withPrice.length > 0 && withPrice.every(c => out[c].includes(dAr(si.rows[c].date)) && !out[c].includes('{price_date')), withPrice.filter(c => !out[c].includes(dAr(si.rows[c].date))));
t('S3b no rendered card of the nine carries an unrendered slot', CODES.every(c => !out[c].includes('{price_date')));
// The slot follows the row it is filled with, not a constant: the same template at a shifted row date prints that date.
{ const shifted = '2026-11-26'; const bad = withPrice.filter(c => !fill(c, { ...si.rows[c], date: shifted }).includes(dAr(shifted)));
  t('S4 filled at a 26 Nov row, every price line prints 26 نوفمبر 2026 instead of the store date (' + withPrice.join(' ') + ')', withPrice.length > 0 && bad.length === 0, bad); }
{ const d = J(dir + 'FIRE.json'); const r: any = M.fillTemplatePb(d, tp.rows.FIRE, { ...si.rows.FIRE, date: '2026-11-26' }, inp.rows.FIRE, tp.near_pct, false, tp.edge_pct);
  t('S5 the FIRE line reads "السعر المسجل <close> في 26 نوفمبر 2026" when its row says 26 Nov', String(JSON.stringify(r.card)).includes('في 26 نوفمبر 2026') && !String(JSON.stringify(r.card)).includes(dAr(si.rows.FIRE.date)), JSON.stringify(r.card).slice(0, 200)); }
console.log(f ? 'FAILED ' + f : 'ALL PASS'); process.exit(f ? 1 : 0);
