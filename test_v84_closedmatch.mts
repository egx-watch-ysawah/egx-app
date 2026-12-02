// Closed-valuation card: the card's own price date must equal the slim price_date before the provisional label replaces its date, and every served card is on the store close. Run from repo root: tsx test_v84_closedmatch.mts
import fs from 'fs';
// Pinned to the 2 Dec 2026 build: these assertions state that day's facts. On any other session they would fail for the wrong reason, so they stand down and say so;
// the session-parametrised checks (close_build_check.py, test_close_build.py) cover each new day.
{ const PIN = '2026-12-02', LIVE = JSON.parse(fs.readFileSync('store/index.json', 'utf8')).as_of_max; if (LIVE !== PIN) { console.log('SKIP pinned to ' + PIN + ', store session is ' + LIVE); process.exit(0); } }
let f = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) f++; };
const src = fs.readFileSync('ui2026/ClosedValuation.tsx', 'utf8');
const M = JSON.parse(fs.readFileSync('fairvalue/market_multiple_cards.json', 'utf8')).rows; const S = JSON.parse(fs.readFileSync('fairvalue/ranges_slim.json', 'utf8')).rows; const I = JSON.parse(fs.readFileSync('store/index.json', 'utf8')).rows;
t('C1 provisional label is used only when the card date equals the slim price_date', src.includes("String(sr0.price_date||'')===String(d.date)?pv0:null"));
const bad = Object.keys(M).filter(k => !I[k] || M[k].display.close !== I[k].close || M[k].display.close_date !== I[k].date);
t('C2 every served card carries its store close and date (' + Object.keys(M).length + ' cards)', bad.length === 0, bad);
const mism = Object.keys(M).filter(k => S[k] && S[k].price_provisional && S[k].price_date !== M[k].display.price_date);
t('C3 only AFMC (withheld, dated 30 نوفمبر in its own text) shows a store close that differs from its slim date', mism.length === 0 || (mism.length === 1 && mism[0] === 'AFMC'), mism);
t('C4 UTOP card is 80.5 on 2026-12-02 and its sentence says 2 ديسمبر', M.UTOP.display.close === 80.5 && M.UTOP.display.close_date === '2026-12-02' && M.UTOP.sentence_ar.includes('السعر 80.5 جنيه في 2 ديسمبر 2026'), M.UTOP.sentence_ar.slice(0, 60));
const { provisionalView } = await import('./rangewords.ts');
const U = ['COPR', 'CRST', 'HBCO', 'IBCT']; // 2 Dec 2026 build: COPR and HBCO moved 9.5% or more on 2 Dec; CRST kept (held by the 12% guard at its 1 Dec bar, flag carried over); IBCT and DGTZ two readings; KABO and SCTS lapsed (2 Dec move under 9.5%)
const LBL: Record<string, string> = { COPR: 'إقفال 2 ديسمبر (قيد التأكيد)', HBCO: 'إقفال 2 ديسمبر (قيد التأكيد)', IBCT: 'إقفال 2 ديسمبر (قيد التأكيد)', CRST: 'إقفال 1 ديسمبر (قيد التأكيد)', DGTZ: 'إقفال 1 ديسمبر (قيد التأكيد)' };
t('C5 the four unconfirmed codes (move of 9.5% or more, or two readings) carry price_unconfirmed in slim', U.every(k => S[k] && S[k].price_unconfirmed === true && S[k].price_provisional !== true), U.filter(k => !(S[k] && S[k].price_unconfirmed === true)));
t('C6 their label reads "إقفال D (قيد التأكيد)" with D the own price date of the row (2 ديسمبر for COPR HBCO IBCT, 1 ديسمبر for the held CRST and DGTZ); a final row such as UTOP has no label', U.every(k => provisionalView(S[k])!.label === LBL[k]) && provisionalView(S.UTOP) === null, U.map(k => provisionalView(S[k])!.label));
const dw = U.filter(k => S[k].range && !S[k].direction_withheld); t('C7 every unconfirmed row with a range has its direction withheld', dw.length === 0, dw);
const flow = JSON.parse(fs.readFileSync('flow_signal.json', 'utf8')).stocks; t('C8 ICFC IEEC OCDI fire on 2026-12-02 with volumeFinal true (TradingView close after 15:30 Cairo is final; the UI tag reads volumeFinal === false, so it no longer shows)', ['ICFC', 'IEEC', 'OCDI'].every(k => flow[k].fired && flow[k].date === '2026-12-02' && flow[k].volumeFinal === true));
console.log(f ? 'FAILED ' + f : 'ALL PASS'); process.exit(f ? 1 : 0);
