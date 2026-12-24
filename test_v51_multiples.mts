// Draw-time multiples: store close / base from ui_inputs. Real UTOP page, real store index and real ui_inputs. Run from the repo root: tsx test_v51_multiples.mts
import fs from 'fs';
// Session-independent since 11 Dec 2026. This suite used to be pinned to the 2 Dec 2026 build: on any other session it
// printed one SKIP line and exited 0 with no assertion at all, so it could not fail. The pin is gone and every figure it
// asserts is now read from the tree it runs on (the store index row, the store's own bars, ui_inputs and the card), so it
// asserts the same invariants on any session. The filing facts it does state (the EPS base, the sentence shapes) do not
// depend on a session and stay literal.
(globalThis as any).window = {}; (globalThis as any).fetch = async (u: string) => { const p = String(u).split('?')[0]; return fs.existsSync(p) ? { ok: true, json: async () => JSON.parse(fs.readFileSync(p, 'utf8')) } : { ok: false }; };
const M = await import('./multiples.ts');
let bad = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) bad++; };
const J = (p: string) => JSON.parse(fs.readFileSync(p, 'utf8'));
const inp = J('fairvalue/ui_inputs.json'); const si = J('store/index.json');
const page = J('studies_rest/studies_rest/pages/UTOP.json').stocks.UTOP;
const sr = si.rows.UTOP, irow = inp.rows.UTOP;
const m = M.multipleOf(irow, sr);
const dm = (iso: string) => iso.slice(8, 10) + '/' + iso.slice(5, 7);
const f2 = (v: number) => (v >= 1 ? v.toFixed(2) : v.toFixed(3));
const tag = m ? ' (إقفال ' + dm(m.closeDate) + (m.src ? ' من ' + m.src : '') + ')' : '';
const bar = (code: string, date: string) => { const f = 'store/' + code + '.json'; if (!fs.existsSync(f)) return null; return (J(f).bars || []).find((b: any) => b[0] === date) || null; };

t('P1 the UTOP multiple is the store close over the filing EPS base, and the base is the filing value (3.8574)', !!m && m.close === sr.close && m.closeDate === sr.date && m.src === 'TradingView' && Math.abs(m.base - irow.eps_base) < 1e-12 && Math.abs(m.value - sr.close / irow.eps_base) < 1e-12 && Number(m.base.toFixed(4)) === 3.8574, m);
t('P2 no inputs row: nothing', M.multipleOf(undefined, sr) === null && M.multipleOf(irow, undefined) === null);
t('P3 flagged store row: nothing', M.multipleOf(irow, { ...sr, status: 'flagged' }) === null);
t('P4 base zero or missing: nothing', M.multipleOf({ method: 'pe', eps_base: 0 }, sr) === null && M.multipleOf({ method: 'pb' }, sr) === null);
const multErrs: string[] = []; const origErr = console.error;
console.error = (...a: any[]) => { multErrs.push(a.map(x => String(x)).join(' ')); };
const out = await M.applyMultipleFor('UTOP', page); const all = JSON.stringify(out);
console.error = origErr;
{
  const pe = all.match(/السعر [^"|]{0,60}?مقابل ربح سنة محسوب (\d+(?:\.\d+)?) \(النسبة (\d+(?:\.\d+)?)\)/g) || [];
  t('P5 every "مقابل ربح سنة محسوب" sentence is at the store close with its date tag and the ratio at that close (' + pe.length + ')', pe.length > 0 && pe.every(s => s.includes('السعر ' + f2(m!.close) + tag) && s.endsWith('(النسبة ' + m!.value.toFixed(1) + ')')), pe.slice(0, 3));
}
{
  const bv = page.book_value && page.book_value.value;
  const pbSent = all.match(/السعر [^"|]{0,60}?مقابل قيمة دفترية (\d+(?:\.\d+)?) \(النسبة (\d+(?:\.\d+)?)\)/g) || [];
  t('P6 every "مقابل قيمة دفترية" sentence is at the store close with the ratio at that close (' + pbSent.length + ')', !!bv && pbSent.length > 0 && pbSent.every(s => s.includes('السعر ' + f2(m!.close) + tag) && s.endsWith('(النسبة ' + (m!.close / bv).toFixed(1) + ')')), pbSent.slice(0, 3));
}
{
  const share = all.match(/بيمثل حوالي (\d+(?:\.\d+)?)% من السعر/g) || [];
  t('P7 the earnings share of price is recomputed at the store close (' + (100 * m!.base / m!.close).toFixed(1) + '%)', share.length > 0 && share.every(s => s === 'بيمثل حوالي ' + (100 * m!.base / m!.close).toFixed(1) + '% من السعر'), share);
}
t('P8 market price and market assumption are the store close, tagged with its date and source', out.market_price.value === m!.close && out.market_price.as_of_ar === 'إقفال ' + dm(m!.closeDate) + ' من ' + m!.src && out.market_assumption.value === m!.close, [out.market_price, out.market_assumption]);
{ const cur = out.market_price && out.market_price.value; const printed = [...all.matchAll(/السعر (\d+(?:\.\d+)?)/g)].map(x => +x[1]); t('P9 every price printed in the page text is the current price, the one the rewrite set (' + printed.length + ' printed, current ' + cur + ')', printed.length > 0 && printed.every(v => v === cur) && cur === m!.close, printed); }
t('P9b the draw-time rewrite did not report a failure (' + multErrs.length + ' console writes)', multErrs.filter(e => e.includes('[multiples]')).length === 0, multErrs.slice(0, 3));
t('P10 liveMultiple carries the value, the filing base, the dates and the source', out.liveMultiple && out.liveMultiple.value === +m!.value.toFixed(2) && out.liveMultiple.base === irow.eps_base && out.liveMultiple.close_date === sr.date && out.liveMultiple.base_date === irow.base_date && out.liveMultiple.src === 'TradingView', out.liveMultiple);
const other = await M.applyMultipleFor('ZZZZ', page); t('P11 a code with no row keeps the page unchanged', JSON.stringify(other) === JSON.stringify(page));
const wrongBase = M.rewriteText('السعر 81.70 مقابل ربح سنة محسوب 5.00 (النسبة 16.3)', m!, null); t('P12 a sentence with a different EPS is not touched', wrongBase === 'السعر 81.70 مقابل ربح سنة محسوب 5.00 (النسبة 16.3)');
{
  const sc = all.match(/السعر [^"|]{0,60}?أعلى من الحالة الأساسية \((\d+(?:\.\d+)?)\) بحوالي (\d+)%، وأعلى من [^"|]{1,90}? \((\d+(?:\.\d+)?)، للمقارنة بس\) بحوالي (\d+)%، وأعلى من القيمة الدفترية \((\d+(?:\.\d+)?)\) بحوالي (\d+)%/g) || [];
  const pct = (x: string) => String(Math.round(100 * (m!.close / +x - 1)));
  t('P13 every scenario percent is recomputed at the store close (' + sc.length + ' sentence)', sc.length > 0 && sc.every(s => { const g = /\((\d+(?:\.\d+)?)\) بحوالي (\d+)%، وأعلى من [^"|]{1,90}? \((\d+(?:\.\d+)?)، للمقارنة بس\) بحوالي (\d+)%، وأعلى من القيمة الدفترية \((\d+(?:\.\d+)?)\) بحوالي (\d+)%/.exec(s)!; return g[2] === pct(g[1]) && g[4] === pct(g[3]) && g[6] === pct(g[5]); }), sc.slice(0, 2));
}
{
  const cap = all.match(/حوالي (\d+(?:\.\d+)?) مليون جنيه \((\d+(?:\.\d+)?) على ([\d,]+) سهم المطبوعين\)/g) || [];
  t('P14 the market cap is the store close times the shares (' + cap.length + ' sentence)', cap.length > 0 && cap.every(s => { const g = /حوالي (\d+(?:\.\d+)?) مليون جنيه \((\d+(?:\.\d+)?) على ([\d,]+) سهم المطبوعين\)/.exec(s)!; return g[2] === f2(m!.close) && Math.abs(+g[1] - m!.close * +g[3].replace(/,/g, '') / 1e6) <= 0.06; }), cap);
}
const keep = M.rewriteText('السعر 81.70 أعلى من الحالة الأساسية (24.52) بحوالي 99%، وأعلى من حالة x (10.05، للمقارنة بس) بحوالي 713%، وأعلى من القيمة الدفترية (16.67) بحوالي 390%', m!, null); t('P15 a printed percent that does not match its price is left alone', keep.includes('99%') && keep.includes('81.70'));
const pb = J('studies_rest/studies_rest/pb/UTOP.json'); const rp = M.repricePb(pb, m, null);
const txt = JSON.stringify([rp.card.headline_ar, rp.card.lines_ar]);
t('Q1 the pb card reprices at the store close: status ok, nothing left unreconciled', rp.status === 'ok' && rp.left.length === 0, rp);
{
  // The market-vs-peers headline is asserted against the one the card's own peer figures produce, so the wording is pinned
  // without pinning a session's numbers. Below 100% over the high the card keeps its range headline instead; both shapes
  // are asserted here so the suite says something true on any session.
  const rg = pb.range, mp = pb.multiples, ps = pb.peer_stats || {};
  const mv = m!.close / m!.base, r1 = (x: number) => (+x.toFixed(2)).toString();
  const qkind = /^min\/median\/max/.test(String(ps.quartile_method || '')) ? 'mm' : /^(interpolated|strict interpolation)/.test(String(ps.quartile_method || '')) ? 'q' : '';
  const over = m!.close / rg.high - 1;
  const pct = +((m!.close / rg.high - 1) * 100).toFixed(1);
  const wantHold = !!qkind && (ps.n || 0) >= 3 && !/مجموعة التغطية/.test(String(mp.labels || '')) && over > 1 && !!mp.labels;
  if (wantHold) {
    const md = typeof mp.median === 'number' ? mp.median : mp.base;
    const peers = qkind === 'q' ? ': الربع الأول ' + r1(mp.q1) + ' والوسيط ' + r1(md) + ' والربع الأعلى ' + r1(mp.q3) + ' مرة' : ' من ' + r1(mp.low) + ' لـ ' + r1(mp.high) + ' مرة والوسيط ' + r1(md) + ' مرة';
    const want = 'السعر ' + f2(m!.close) + ' (إقفال ' + dm(m!.closeDate) + ' من ' + (m!.src || 'TradingView') + ') يعني ' + mv.toFixed(1) + ' مرة الربح المحوّل لسنة، والشركات المقارنة' + peers + '. السعر حوالي ' + (mv / md).toFixed(2) + ' مرة الوسيط.';
    t('Q2 more than 100% over the high: the market-vs-peers headline, word for word, at the store close', rp.hold === true && rp.card.headline_ar === want, rp.card.headline_ar);
    const rl = (rp.card.lines_ar || []).find((x: string) => /^النطاق /.test(String(x))) || '';
    t('Q2b the range stays as the secondary line at the store close and the gap over the high (' + pct + '%)', rl.includes('والسعر ' + f2(m!.close) + ' فوق الطرف الأعلى بحوالي ' + pct + '%'), rl);
  } else {
    t('Q2 not more than 100% over the high: the card keeps its range headline at the store close', rp.status === 'ok' && String(rp.card.headline_ar).includes('السعر ' + f2(m!.close)) && !rp.hold, rp.card.headline_ar);
    t('Q2b and its range line still carries the store close', (rp.card.lines_ar || []).some((x: string) => String(x).includes(f2(m!.close))), rp.card.lines_ar);
  }
}
{
  const bv = (pb.lines_ar || []).join(' ').match(/القيمة الدفترية (\d+(?:\.\d+)?)/);
  const bvN = bv ? +bv[1] : null;
  const mv = m!.close / m!.base;
  t('Q3 the card line carries the multiple at the store close' + (bvN ? ' and the book multiple at ' + bvN : ''), txt.includes(mv.toFixed(1) + ' مرة الربح المحوّل لسنة') && (!bvN || txt.includes((m!.close / bvN).toFixed(1) + ' مرة القيمة الدفترية ' + bvN)), rp.card.lines_ar[3]);
}
{
  const pct = +((m!.close / pb.range.high - 1) * 100).toFixed(1);
  const above = m!.close > pb.range.high;
  t('Q4 structured fields follow the store close: price, date, the gap over the high, the flag and the marker', rp.card.price === m!.close && rp.card.price_date === m!.closeDate && rp.card.above_range_pct === (above ? pct : pb.above_range_pct) && rp.card.above_range_flag === above && rp.card.price_marker === (above ? 'above' : pb.price_marker), [rp.card.price, rp.card.price_date, rp.card.above_range_pct, rp.card.above_range_flag]);
}
t('Q5 the range numbers themselves are untouched', JSON.stringify(rp.card.range) === JSON.stringify(pb.range) && JSON.stringify(rp.card.range) === JSON.stringify(pb.range));
const edge = M.repricePb(pb, { ...m!, close: (pb.range.low + pb.range.high) / 2 }, null); t('Q6 a price that falls inside the range changes the sentence type: card left as is (status edge)', edge.status === 'edge' && edge.card === pb);
const same = M.repricePb({ ...pb, price: m!.close, price_date: m!.closeDate }, m, null); t('Q7 a card already at the store close still gets the market-vs-peers headline', same.status === 'ok' && same.card.price === m!.close);
const odd = M.repricePb({ ...pb, price: 81.7, lines_ar: ['السعر 81.70 يعني حوالي 17.3 مرة الربح'] }, m, null); t('Q8 a multiple that is not the old price multiple: whole card unchanged, status unreconciled, disclosure kept', odd.status === 'hold_no_headline' && odd.hold === true && odd.card.price === 81.7 && odd.card.lines_ar[0] === 'السعر 81.70 يعني حوالي 17.3 مرة الربح' && odd.left.length === 1, odd);
{ const row = (J('store/index.json').rows || {})['UTOP']; const b = bar('UTOP', pb.price_date);
  t('Q12 the UTOP study price equals the store bar close on the study\'s own price_date (' + pb.price_date + ')', !!row && !!b && pb.price === b[4], [pb.price, pb.price_date, b && b[4]]); }
const odd2 = M.repricePb({ ...pb, price: 81.7, lines_ar: ['السعر 81.70 و44% من الربح'] }, m, null); t('Q9 a stray percent in a sentence with the price: unreconciled too', odd2.status === 'hold_no_headline' && odd2.left.length === 1 && odd2.card.price === 81.7);
const nohold = M.repricePb({ ...pb, price: 40.5, above_range_pct: 8.6, headline_ar: 'السعر 40.50 فوق النطاق بحوالي 8.6%.', lines_ar: [] }, { ...m!, close: 41 }, null); t('Q10 under 100% above: the range headline stays, no hold', nohold.hold === false && nohold.card.headline_ar.includes('41.00'), nohold.card.headline_ar);
(globalThis as any).window = (globalThis as any).window || {}; const pg0 = { market_price: { value: 26.3 } }; const pgR = await M.applyMultipleFor('HRHO', pg0); const pbR = await M.applyMultiplePb('CIRA', pb);
t('Q11 allowlist: a code outside the pilot (HRHO page, CIRA card) is returned untouched, no fetch', pgR === pg0 && pbR === pb && M.MULT_PILOT.indexOf('HRHO') < 0 && M.MULT_PILOT.indexOf('CIRA') < 0);
const mmC = M.repricePb({ ...pb, peer_stats: { ...pb.peer_stats, quartile_method: 'min/median/max (n<4)' } }, m, null); const cvC = M.repricePb({ ...pb, peer_stats: { ...pb.peer_stats, quartile_method: 'coverage set (fixed multiples 8.9 / 13.7 / 20.0)' } }, m, null);
t('Q12b min/median/max card says "من ... لـ ..."; coverage-set card gets no hold headline', /والشركات المقارنة من \d+(\.\d+)? لـ \d+(\.\d+)? مرة والوسيط \d+(\.\d+)? مرة\./.test(mmC.card.headline_ar) && cvC.hold === true && cvC.status === 'hold_no_headline', [mmC.card.headline_ar, cvC.card.headline_ar]);
const few = M.repricePb({ ...pb, peer_stats: { ...pb.peer_stats, n: 2 } }, m, null); const lab = M.repricePb({ ...pb, multiples: { ...pb.multiples, labels: 'مجموعة التغطية بتاعتنا (8.9 / 13.7 / 20.0 مرة)' } }, m, null); const edge100 = M.repricePb({ ...pb, price: 74, above_range_pct: 98.5, headline_ar: 'السعر 74.00 فوق النطاق بحوالي 98.5%.', lines_ar: [] }, { ...m!, close: 74.5 }, null);
t('Q13 n<3 and coverage-set label: hold_no_headline; 100% or less keeps the range headline (74.5/37.27 = 99.9%)', few.status === 'hold_no_headline' && lab.status === 'hold_no_headline' && edge100.status === 'ok' && !edge100.hold && edge100.card.headline_ar.includes('74.50'), [few.status, lab.status, edge100.status, edge100.card.headline_ar]);
t('Q14 hold_no_headline card object carries hold_no_headline=true; headline card does not', few.card.hold_no_headline === true && lab.card.hold_no_headline === true && !rp.card.hold_no_headline, [few.card.hold_no_headline, lab.card.hold_no_headline]);
process.exit(bad ? 1 : 0);
