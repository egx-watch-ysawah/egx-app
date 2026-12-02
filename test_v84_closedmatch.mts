// Closed-valuation card: the card's own price date must equal the slim price_date before the provisional label replaces its date, and every served card is on the store close. Run from repo root: tsx test_v84_closedmatch.mts
import fs from 'fs';
let f = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) f++; };
const src = fs.readFileSync('ui2026/ClosedValuation.tsx', 'utf8');
const M = JSON.parse(fs.readFileSync('fairvalue/market_multiple_cards.json', 'utf8')).rows; const S = JSON.parse(fs.readFileSync('fairvalue/ranges_slim.json', 'utf8')).rows; const I = JSON.parse(fs.readFileSync('store/index.json', 'utf8')).rows;
t('C1 provisional label is used only when the card date equals the slim price_date', src.includes("String(sr0.price_date||'')===String(d.date)?pv0:null"));
const bad = Object.keys(M).filter(k => !I[k] || M[k].display.close !== I[k].close || M[k].display.close_date !== I[k].date);
t('C2 every served card carries its store close and date (' + Object.keys(M).length + ' cards)', bad.length === 0, bad);
const mism = Object.keys(M).filter(k => S[k] && S[k].price_provisional && S[k].price_date !== M[k].display.price_date);
t('C3 only AFMC (withheld, dated 30 نوفمبر in its own text) shows a store close that differs from its slim date', mism.length === 0 || (mism.length === 1 && mism[0] === 'AFMC'), mism);
t('C4 UTOP card is 80.6 on 2026-12-01 and its sentence says 1 ديسمبر', M.UTOP.display.close === 80.6 && M.UTOP.display.close_date === '2026-12-01' && M.UTOP.sentence_ar.includes('السعر 80.6 جنيه في 1 ديسمبر 2026'), M.UTOP.sentence_ar.slice(0, 60));
const { provisionalView } = await import('./rangewords.ts');
const U = ['CRST', 'HBCO', 'KABO', 'SCTS', 'IBCT']; // DGTZ released 2 Dec 2026 (independent close 2.00, owner-approved source rule)
t('C5 the five unconfirmed codes (move of 9.5% or more, or two readings) carry price_unconfirmed in slim', U.every(k => S[k] && S[k].price_unconfirmed === true && S[k].price_provisional !== true), U.filter(k => !(S[k] && S[k].price_unconfirmed === true)));
t('C6 their label reads "إقفال 1 ديسمبر (قيد التأكيد)" (the close is final, only the number is doubtful); a final row such as UTOP has no label', U.every(k => provisionalView(S[k])!.label === 'إقفال 1 ديسمبر (قيد التأكيد)') && provisionalView(S.UTOP) === null, U.map(k => provisionalView(S[k])!.label));
const dw = U.filter(k => S[k].range && !S[k].direction_withheld); t('C7 every unconfirmed row with a range has its direction withheld', dw.length === 0, dw);
const flow = JSON.parse(fs.readFileSync('flow_signal.json', 'utf8')).stocks; t('C8 AIFI and CSAG fire on 2026-12-01 with volumeFinal true (TradingView close after 15:30 Cairo is final; the UI tag reads volumeFinal === false, so it no longer shows)', ['AIFI', 'CSAG'].every(k => flow[k].fired && flow[k].date === '2026-12-01' && flow[k].volumeFinal === true));
console.log(f ? 'FAILED ' + f : 'ALL PASS'); process.exit(f ? 1 : 0);
