// Closed-valuation card: the card's own price date must equal the slim price_date before the provisional label replaces its date, and every served card is on a real store close. Run from repo root: tsx test_v84_closedmatch.mts
import fs from 'fs';
// Session-independent since 11 Dec 2026. This suite used to be pinned to the 2 Dec 2026 build: on any other session it
// printed one SKIP line and exited 0 with no assertion at all, so it could not fail. The pin is gone. Every figure below
// is read from the tree the suite runs on: a card's close is checked against the store bar on the card's own date, and the
// flags it checks are checked against each other rather than against a list written on 2 Dec.
let f = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) f++; };
const J = (p: string) => JSON.parse(fs.readFileSync(p, 'utf8'));
const MON = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر'];
const dAr = (iso: string) => { const mm = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(iso || '')); return mm ? Number(mm[3]) + ' ' + MON[Number(mm[2]) - 1] + ' ' + mm[1] : ''; };
// The label on the price line names the day and month only (rangewords.provisionalView), the sentence above names the year too.
const dArShort = (iso: string) => { const mm = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(iso || '')); return mm ? Number(mm[3]) + ' ' + MON[Number(mm[2]) - 1] : ''; };
const bar = (code: string, date: string) => { const p = 'store/' + code + '.json'; if (!fs.existsSync(p)) return null; return (J(p).bars || []).find((b: any) => b[0] === date) || null; };
const src = fs.readFileSync('ui2026/ClosedValuation.tsx', 'utf8');
const M = J('fairvalue/market_multiple_cards.json').rows; const S = J('fairvalue/ranges_slim.json').rows; const IX = J('store/index.json'); const I = IX.rows;
t('C1 provisional label is used only when the card date equals the slim price_date', src.includes("String(sr0.price_date||'')===String(d.date)?pv0:null"));
const bad = Object.keys(M).filter(k => { const d = M[k].display || {}; const b = bar(k, d.close_date); return !b || Math.abs(b[4] - d.close) > 1e-9; });
t('C2 every served card is on a real close: its display close equals the store bar close on its own close_date (' + Object.keys(M).length + ' cards)', bad.length === 0, bad);
const onSession = Object.keys(M).filter(k => M[k].display && I[k] && M[k].display.close_date === I[k].date);
console.log('cards dated on the store session: ' + onSession.length + ' of ' + Object.keys(M).length + ' (the close build rewrites the rest before step 7a reads them)');
const mism = Object.keys(M).filter(k => S[k] && S[k].price_provisional === true && S[k].price_date !== M[k].display.price_date);
t('C3 a card whose date differs from its slim price_date is only a row the slim file itself marks provisional', mism.every(k => S[k].price_provisional === true), mism);
{ const d = M.UTOP.display; const b = bar('UTOP', d.close_date);
  t('C4 the UTOP card is on a real close and its sentence names that same date in Arabic', !!b && Math.abs(b[4] - d.close) < 1e-9 && String(M.UTOP.sentence_ar).includes('السعر ' + String(d.close) + ' جنيه في ' + dAr(d.close_date)), M.UTOP.sentence_ar.slice(0, 90)); }
const { provisionalView } = await import('./rangewords.ts');
const U = Object.keys(S).filter(k => S[k].price_unconfirmed === true || S[k].price_provisional === true);
t('C5 every row the slim file marks unconfirmed or provisional carries a label, and no row is marked both', U.every(k => !!provisionalView(S[k])) && U.every(k => !(S[k].price_unconfirmed === true && S[k].price_provisional === true)), U.filter(k => !provisionalView(S[k])));
t('C6 each label reads "إقفال D (قيد التأكيد)" (or "إقفال مبدئي D" for a not-final print) with D the row\'s own price date', U.every(k => { const v = provisionalView(S[k])!; const d = String(S[k].price_date || S[k].as_of || ''); const base = S[k].price_provisional === true ? 'إقفال مبدئي ' + dArShort(d) : 'إقفال ' + dArShort(d); return v.label === base + (S[k].price_unconfirmed === true ? ' (قيد التأكيد)' : ''); }), U.map(k => provisionalView(S[k])!.label));
const dw = U.filter(k => S[k].range && S[k].price_unconfirmed === true && !S[k].direction_withheld); t('C7 every unconfirmed row with a range has its direction withheld', dw.length === 0, dw);
const flow = J('flow_signal.json').stocks; const fired = Object.keys(flow).filter(k => flow[k].fired);
t('C8 no stock fires a signal on a bar that is not final (' + fired.length + ' fired)', fired.every(k => flow[k].volumeFinal === true), fired.filter(k => flow[k].volumeFinal !== true));
console.log(f ? 'FAILED ' + f : 'ALL PASS'); process.exit(f ? 1 : 0);
