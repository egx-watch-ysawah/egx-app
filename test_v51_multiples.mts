// Draw-time multiples: store close / base from ui_inputs. Real UTOP page, real store index and real ui_inputs. Run from the repo root: tsx test_v51_multiples.mts
import fs from 'fs';
// Pinned to the 2 Dec 2026 build: these assertions state that day's facts. On any other session they would fail for the wrong reason, so they stand down and say so;
// the session-parametrised checks (close_build_check.py, test_close_build.py) cover each new day.
{ const PIN = '2026-12-02', LIVE = JSON.parse(fs.readFileSync('store/index.json', 'utf8')).as_of_max; if (LIVE !== PIN) { console.log('SKIP pinned to ' + PIN + ', store session is ' + LIVE); process.exit(0); } }
(globalThis as any).window = {}; (globalThis as any).fetch = async (u: string) => { const p = String(u).split('?')[0]; return fs.existsSync(p) ? { ok: true, json: async () => JSON.parse(fs.readFileSync(p, 'utf8')) } : { ok: false }; };
const M = await import('./multiples.ts');
let bad = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) bad++; };
const inp = JSON.parse(fs.readFileSync('fairvalue/ui_inputs.json', 'utf8')); const si = JSON.parse(fs.readFileSync('store/index.json', 'utf8'));
const page = JSON.parse(fs.readFileSync('studies_rest/studies_rest/pages/UTOP.json', 'utf8')).stocks.UTOP;
const m = M.multipleOf(inp.rows.UTOP, si.rows.UTOP);
// Re-pinned to the source-derived value. UTOP filing: nine-month profit 8,679,131 over weighted-average shares of 3,000,000, annualised x 4/3 = 3.857391555... Displayed as 3.8574. Multiple stays 21.0634, i.e. 21.06. Old pin 3.8578 was a rounded stale figure, not the filing value.
t('P1 UTOP multiple = 80.5 / 3.8574 = 20.87', !!m && m.close === 80.5 && Math.abs(m.base - 3.857391555555555) < 1e-9 && Number(m.base.toFixed(4)) === 3.8574 && m.value.toFixed(2) === '20.87', m);
t('P2 no inputs row: nothing', M.multipleOf(undefined, si.rows.UTOP) === null && M.multipleOf(inp.rows.UTOP, undefined) === null);
t('P3 flagged store row: nothing', M.multipleOf(inp.rows.UTOP, { ...si.rows.UTOP, status: 'flagged' }) === null);
t('P4 base zero or missing: nothing', M.multipleOf({ method: 'pe', eps_base: 0 }, si.rows.UTOP) === null && M.multipleOf({ method: 'pb' }, si.rows.UTOP) === null);
const out = await M.applyMultipleFor('UTOP', page); const all = JSON.stringify(out);
t('P5 old ratio 21.2 and old price text gone, new ratio 20.9 present', !all.includes('(النسبة 21.2)') && all.includes('(النسبة 20.9)') && all.includes('السعر 80.50 (إقفال 02/12 من TradingView) مقابل ربح سنة محسوب 3.86'), all.match(/السعر 81[^"]{0,120}/g));
t('P6 P/B sentence moved to the store close with its own BVPS 16.67 (80.5/16.67 = 4.8)', all.includes('السعر 80.50 (إقفال 02/12 من TradingView) مقابل قيمة دفترية 16.67 (النسبة 4.8)'));
t('P7 earnings share of price = 3.86/80.5 = 4.8% (kept at the new price)', all.includes('بيمثل حوالي 4.8% من السعر'), all.match(/بيمثل حوالي[^"]{0,40}/g));
t('P8 market price on the page is the store close with date and source', out.market_price.value === 80.5 && out.market_price.as_of_ar === 'إقفال 02/12 من TradingView' && out.market_assumption.value === 80.5);
t('P9 no 81.7 or 81.70 left anywhere on the page', !/81\.7(0)?\b/.test(all), all.match(/.{30}81\.7.{20}/g));
t('P10 liveMultiple carries 20.87, base, dates, source', out.liveMultiple && out.liveMultiple.value === 20.87 && out.liveMultiple.close_date === '2026-12-02' && out.liveMultiple.src === 'TradingView');
const other = await M.applyMultipleFor('ZZZZ', page); t('P11 a code with no row keeps the page unchanged', JSON.stringify(other) === JSON.stringify(page));
const wrongBase = M.rewriteText('السعر 81.70 مقابل ربح سنة محسوب 5.00 (النسبة 16.3)', m!, null); t('P12 a sentence with a different EPS is not touched', wrongBase === 'السعر 81.70 مقابل ربح سنة محسوب 5.00 (النسبة 16.3)');
t('P13 price vs scenarios recomputed at 80.5: 24.52 -> 228%, 10.05 -> 701%, 16.67 -> 383%', all.includes('بحوالي 228%') && all.includes('بحوالي 701%') && all.includes('بحوالي 383%') && !all.includes('بحوالي 233%'), all.match(/السعر 81.25[^"]{0,260}/g));
t('P14 market cap = 80.5 x 3,000,000 = 241.5 million', all.includes('حوالي 241.5 مليون جنيه (80.50 على 3,000,000 سهم'), all.match(/القيمة السوقية[^"]{0,90}/g));
const keep = M.rewriteText('السعر 81.70 أعلى من الحالة الأساسية (24.52) بحوالي 99%، وأعلى من حالة x (10.05، للمقارنة بس) بحوالي 713%، وأعلى من القيمة الدفترية (16.67) بحوالي 390%', m!, null); t('P15 a printed percent that does not match its price is left alone', keep.includes('99%') && keep.includes('81.70'));
const pb = JSON.parse(fs.readFileSync('studies_rest/studies_rest/pb/UTOP.json', 'utf8')); const rp = M.repricePb(pb, m, null);
const txt = JSON.stringify([rp.card.headline_ar, rp.card.lines_ar]);
t('Q1 pb card reprices: status ok, nothing left at 81.7', rp.status === 'ok' && rp.left.length === 0, rp);
t('Q2 hold rule: headline is market vs peers, 20.9 times vs 8.34 to 10.36, median 10.01, 2.08 times the median', rp.hold === true && rp.card.headline_ar === 'السعر 80.50 (إقفال 02/12 من TradingView) يعني 20.9 مرة الربح المحوّل لسنة، والشركات المقارنة: الربع الأول 8.34 والوسيط 10.01 والربع الأعلى 10.36 مرة. السعر حوالي 2.08 مرة الوسيط.', rp.card.headline_ar);
t('Q2b range stays as the secondary line (lines_ar) at 101.4%', rp.card.lines_ar[5] === 'النطاق 32.17 لـ 39.97، والسعر 80.50 فوق الطرف الأعلى بحوالي 101.4%.', rp.card.lines_ar[5]);
t('Q3 line: 20.9 times earnings and 4.8 times book at 80.5', txt.includes('السعر 80.50 يعني حوالي 20.9 مرة الربح المحوّل لسنة، وحوالي 4.8 مرة القيمة الدفترية 16.67'), rp.card.lines_ar[3]);
t('Q4 structured fields: price, date, above pct, flag, marker', rp.card.price === 80.5 && rp.card.price_date === '2026-12-02' && rp.card.above_range_pct === 101.4 && rp.card.above_range_flag === true && rp.card.price_marker === 'above', [rp.card.price, rp.card.above_range_pct]);
t('Q5 range numbers untouched (32.17, 38.62, 39.97)', JSON.stringify(rp.card.range) === JSON.stringify(pb.range) && txt.includes('32.17') && txt.includes('39.97'));
const edge = M.repricePb(pb, { ...m!, close: 30 }, null); t('Q6 a price that falls inside the range changes the sentence type: card left as is (status edge)', edge.status === 'edge' && edge.card === pb);
const same = M.repricePb({ ...pb, price: 80.5 }, m, null); t('Q7 card already at the store close still gets the market-vs-peers headline', same.status === 'ok' && same.hold === true && same.card.headline_ar.includes('2.08 مرة الوسيط'));
const odd = M.repricePb({ ...pb, price: 81.7, lines_ar: ['السعر 81.70 يعني حوالي 17.3 مرة الربح'] }, m, null); t('Q8 a multiple that is not the old price multiple: whole card unchanged, status unreconciled, disclosure kept', odd.status === 'hold_no_headline' && odd.hold === true && odd.card.price === 81.7 && odd.card.lines_ar[0] === 'السعر 81.70 يعني حوالي 17.3 مرة الربح' && odd.left.length === 1, odd);
{ const ix = JSON.parse(fs.readFileSync('store/index.json', 'utf8')); const row = (ix.rows || ix)['UTOP']; const sf = JSON.parse(fs.readFileSync('store/UTOP.json', 'utf8')); const bars = sf.bars || []; const bar = bars.find((b: any) => b[0] === pb.price_date);
  t('Q12 the UTOP study price equals the store close on the study\'s own price_date (' + pb.price_date + ')', !!row && !!bar && pb.price_date === row.date && pb.price === row.close && pb.price === bar[4], [pb.price, pb.price_date, row && row.close, bar]); }
const odd2 = M.repricePb({ ...pb, price: 81.7, lines_ar: ['السعر 81.70 و44% من الربح'] }, m, null); t('Q9 a stray percent in a sentence with the price: unreconciled too', odd2.status === 'hold_no_headline' && odd2.left.length === 1 && odd2.card.price === 81.7);
const nohold = M.repricePb({ ...pb, price: 40.5, above_range_pct: 8.6, headline_ar: 'السعر 40.50 فوق النطاق بحوالي 8.6%.', lines_ar: [] }, { ...m!, close: 41 }, null); t('Q10 under 100% above: the range headline stays, no hold', nohold.hold === false && nohold.card.headline_ar.includes('41.00'), nohold.card.headline_ar);
(globalThis as any).window = (globalThis as any).window || {}; const pg0 = { market_price: { value: 26.3 } }; const pgR = await M.applyMultipleFor('HRHO', pg0); const pbR = await M.applyMultiplePb('CIRA', pb);
t('Q11 allowlist: a code outside the pilot (HRHO page, CIRA card) is returned untouched, no fetch', pgR === pg0 && pbR === pb && M.MULT_PILOT.join() === 'UTOP');
const mmC = M.repricePb({ ...pb, peer_stats: { ...pb.peer_stats, quartile_method: 'min/median/max (n<4)' } }, m, null); const cvC = M.repricePb({ ...pb, peer_stats: { ...pb.peer_stats, quartile_method: 'coverage set (fixed multiples 8.9 / 13.7 / 20.0)' } }, m, null);
t('Q12 min/median/max card says "من ... لـ ..."; coverage-set card gets no hold headline', mmC.card.headline_ar.includes('والشركات المقارنة من 8.34 لـ 10.36 مرة والوسيط 10.01 مرة.') && cvC.hold === true && cvC.status === 'hold_no_headline', [mmC.card.headline_ar, cvC.card.headline_ar]);
const few = M.repricePb({ ...pb, peer_stats: { ...pb.peer_stats, n: 2 } }, m, null); const lab = M.repricePb({ ...pb, multiples: { ...pb.multiples, labels: 'مجموعة التغطية بتاعتنا (8.9 / 13.7 / 20.0 مرة)' } }, m, null); const edge100 = M.repricePb({ ...pb, price: 74, above_range_pct: 98.5, headline_ar: 'السعر 74.00 فوق النطاق بحوالي 98.5%.', lines_ar: [] }, { ...m!, close: 74.5 }, null);
t('Q13 n<3 and coverage-set label: hold_no_headline; UTOP itself stays ok; 100% or less keeps range headline (74.5/37.27 = 99.9%)', few.status === 'hold_no_headline' && lab.status === 'hold_no_headline' && rp.status === 'ok' && rp.hold === true && edge100.status === 'ok' && !edge100.hold && edge100.card.headline_ar.includes('74.50'), [few.status, lab.status, edge100.status, edge100.card.headline_ar]);
t('Q14 hold_no_headline card object carries hold_no_headline=true; headline card does not', few.card.hold_no_headline === true && lab.card.hold_no_headline === true && !rp.card.hold_no_headline, [few.card.hold_no_headline, rp.card.hold_no_headline]);
process.exit(bad ? 1 : 0);
