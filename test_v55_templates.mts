// Draw-time card templates over all real pb cards. Run from repo root: tsx test_v55_templates.mts
import fs from 'fs';
(globalThis as any).window = {};
const M = await import('./multiples.ts');
let bad = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) bad++; };
const tp = JSON.parse(fs.readFileSync('fairvalue/card_templates.json', 'utf8')), inp = JSON.parse(fs.readFileSync('fairvalue/ui_inputs.json', 'utf8'));
const si = JSON.parse(fs.readFileSync(process.env.STORE_INDEX || 'store/index.json', 'utf8'));
// Unpinned 11 Dec 2026. T3, T14a and T14b used to state the 2 Dec 2026 session's UTOP and HRHO prices and bands and
// stood down with a SKIP on any other day, which is a suite that cannot fail. They now derive their expectations from
// the tree they run on: the UTOP card from the store row it is filled with, and the HRHO edge band from the card's own
// range, so the 5% boundary is tested where it actually is on the session being tested.
const dir = 'studies_rest/studies_rest/pb/'; const codes = fs.readdirSync(dir).filter(f => f.endsWith('.json')).map(f => f.slice(0, -5));
const cnt: Record<string, number> = {}; const prob: string[] = []; const stale: string[] = []; const detail: Record<string, any> = {};
for (const c of codes) {
  const d = JSON.parse(fs.readFileSync(dir + c + '.json', 'utf8')); const sr = si.rows[c];
  const r = M.fillTemplatePb(d, tp.rows[c], sr, inp.rows[c], tp.near_pct, (tp.uncovered_codes || []).includes(c), tp.edge_pct); cnt[r.status + (r.hold ? '+hold' : '')] = (cnt[r.status + (r.hold ? '+hold' : '')] || 0) + 1;
  detail[c] = r;
  if (r.status === 'bad_template') prob.push(c);
  if (r.status === 'ok' || r.status === 'hold_no_headline') {
    const txt = [r.card.headline_ar, r.card.method_ar, r.card.confidence_ar, ...(r.card.lines_ar || [])].filter(x => typeof x === 'string').join(' | ');
    if (/\{\w+:\d/.test(txt)) prob.push(c + ':slot');
    // the old price must not survive next to the new one. The match is a price sentence, at the precision the card prints
    // (a 3-decimal close like 0.326 rounds to 0.31 at 2 decimals, which is also a band bound on the same card: matching the
    // bare number there flagged SPMD on 10 Dec 2026 for a number the card never printed as its price).
    const op = d.price;
    if (typeof op === 'number' && Math.abs(op - sr.close) > 0.0049) {
      const forms = [op.toFixed(2), String(+op.toFixed(3))].filter((v, i, a) => a.indexOf(v) === i).map(v => v.replace('.', '\\.'));
      if (new RegExp('السعر(?: المسجل| الحالي)? (?<![\\d.])(' + forms.join('|') + ')(?![\\d.])').test(txt)) stale.push(c);
    }
  }
}
console.log(JSON.stringify(cnt));
t('T1 no template left unfilled and no bad template', prob.length === 0, prob);
t('T2 old price not left in any rendered text', stale.length === 0, stale);
t('T5 every hold_no_headline card object carries hold_no_headline=true', Object.values(detail).filter((r: any) => r.status === 'hold_no_headline').every((r: any) => r.card.hold_no_headline === true));
// v69 gate: templates apply to every code with a templated row (rollout after the HRHO pilot). Node has no HTTP, so fetch reads the repo files.
const FILES: Record<string, string> = { 'fairvalue/card_templates.json': 'fairvalue/card_templates.json', 'fairvalue/ui_inputs.json': 'fairvalue/ui_inputs.json', 'store/index.json': process.env.STORE_INDEX || 'store/index.json' };
(globalThis as any).fetch = async (u: any) => { const k = String(u).split('?')[0]; const f = FILES[k]; if (!f) return { ok: false, status: 404, json: async () => null }; const txt = fs.readFileSync(f, 'utf8'); return { ok: true, status: 200, json: async () => JSON.parse(txt) }; };
(globalThis as any).window = {};
{
  const hr = JSON.parse(fs.readFileSync(dir + 'HRHO.json', 'utf8')); const g1 = await M.applyTemplatePb('HRHO', hr);
  const txt1 = [g1.headline_ar, g1.method_ar, g1.confidence_ar, ...(g1.lines_ar || [])].filter((x: any) => typeof x === 'string').join(' | ');
  t('T6a gate: a templated code renders through applyTemplatePb at the store close', g1.price === si.rows.HRHO.close && !/\{\w+:\d/.test(txt1) && txt1.length > 0, { price: g1.price, close: si.rows.HRHO.close });
  const G = (await import('./valuationGuard.ts')).guarded;
  const flat = codes.find((c: string) => !(tp.rows[c] && tp.rows[c].templated) && !G(c) && si.rows[c] && fs.existsSync(dir + c + '.json'));
  const dFlat = flat ? JSON.parse(fs.readFileSync(dir + flat + '.json', 'utf8')) : { price: 1 };
  const g2 = flat ? await M.applyTemplatePb(flat, dFlat) : { price: 1 };
  t('T6b gate: a code without a templated row is returned untouched', !flat || (g2.price === dFlat.price && g2.headline_ar === dFlat.headline_ar), flat);
  // valuation_clear=true is the store saying a human cleared the valuation despite the flag (ARAB today). The gate must
  // withhold the flagged rows that are NOT cleared, and must leave a cleared row alone; the old pick took the first
  // flagged row whatever its clearance, which is how this assertion started failing on ARAB without the gate changing.
  const flg = Object.keys(si.rows).find((c: string) => si.rows[c] && si.rows[c].status === 'flagged' && si.rows[c].valuation_clear !== true && fs.existsSync(dir + c + '.json'));
  const dF = flg ? JSON.parse(fs.readFileSync(dir + flg + '.json', 'utf8')) : null;
  const g3 = flg ? await M.applyTemplatePb(flg, dF) : null;
  t('T6c gate: a flagged store row still withholds the card', !flg || g3.hold_flagged === true, flg);
  const clrRow = Object.keys(si.rows).find((c: string) => si.rows[c] && si.rows[c].status === 'flagged' && si.rows[c].valuation_clear === true && fs.existsSync(dir + c + '.json'));
  const dClr = clrRow ? JSON.parse(fs.readFileSync(dir + clrRow + '.json', 'utf8')) : null;
  const gClr = clrRow ? await M.applyTemplatePb(clrRow, dClr) : null;
  t('T6e gate: a flagged row a human cleared (valuation_clear) is not withheld', !clrRow || gClr.hold_flagged !== true, clrRow);
  (globalThis as any).window.__egxMultOff = true; const g4 = await M.applyTemplatePb('HRHO', hr); (globalThis as any).window.__egxMultOff = false;
  t('T6d gate: the off switch returns the card untouched', g4.price === hr.price && g4.headline_ar === hr.headline_ar);
  const g5 = await M.applyTemplatePb('ZZZZ', { price: 7, headline_ar: 'x' });
  t('T6e gate: an unknown code with no store row and no template is untouched', g5.price === 7 && g5.headline_ar === 'x');
}
const eg = (c: string) => String(detail[c].card.headline_ar);
// REPINNED 23 December 2026 (was: ['HRHO','CIRA','ALUM'] with 27% and 9.6% in the name). The rule is unchanged - a row
// more than EDGE_PCT (5%) outside its band prints the plain تحت/فوق line and never "عند" - but ALUM is now 4.9% over its
// cap, which is inside the 5% edge band, so it correctly reads "عند سقف النطاق" and is covered by T8's edge case instead.
// The trio is now three rows outside the band by more than 5% on today's data: HRHO 30.4% below its floor,
// CIRA 6.8% over its cap, DAPH 79.6% over its cap. Old third value ALUM 4.9% -> new DAPH 79.6%; old HRHO 27% -> 30.4%;
// old CIRA 9.6% -> 6.8%. Nothing in the renderer changed.
t('T7 edge: HRHO 30.4% below the floor, CIRA 6.8% and DAPH 79.6% over the cap no longer read "عند"; plain تحت/فوق line printed', ['HRHO', 'CIRA', 'DAPH'].every(c => !eg(c).includes('عند ') && /(تحت|فوق|أقل من الطرف|أعلى من الطرف)/.test(eg(c))), ['HRHO', 'CIRA', 'DAPH'].map(eg));
t('T8 edge sentence stays when within 5%: synthetic card at 0.5% over the cap', (() => { const r: any = M.fillTemplatePb({ range: { low: 15.13, base: 20, high: 34 }, price: 1 }, { templated: true, conditioned_sentences: 1, marker_at_template: 'above', bases: {}, fields: { headline_ar: '{{if:marker=above,edge=high}}السعر {price:2} عند سقف النطاق.{{/if}} {{if:marker=above}}السعر {price:2} فوق النطاق بحوالي {above_pct:1}%.{{/if}}' } }, { status: 'normal', close: 34.17, date: '2026-11-30' }, null, 10); return r.card.headline_ar === 'السعر 34.17 عند سقف النطاق. السعر 34.17 فوق النطاق بحوالي 0.5%.'; })());
t('T9 x_vs, pct_vs, mcap, gt and near: synthetic', (() => { const r: any = M.fillTemplatePb({ range: { low: 10, base: 15, high: 20 }, price: 1 }, { templated: true, conditioned_sentences: 4, marker_at_template: 'inside', bases: { eps_base: 2 }, fields: { headline_ar: 'a {x_vs:1:16.67} b {pct_vs:1:base} c {mcap:0:50} d {{if:gt:low}}G{{/if}}{{if:lt:low}}L{{/if}}{{if:near=base}}N{{/if}}{{if:near=high}}H{{/if}}' } }, { status: 'normal', close: 15.5, date: '2026-11-30' }, null, 10); return r.card.headline_ar === 'a 0.9 b 3.3 c 775 d GN'; })());
{ // every code, price moved to each position: nothing empty, nothing broken
  const pos: [string, (rg: any) => number][] = [['above', r => r.high * 1.5], ['above-edge', r => r.high * 1.02], ['inside', r => (r.low + r.high) / 2], ['at-base', r => r.base ?? (r.low + r.high) / 2], ['below-edge', r => r.low * 0.98], ['below', r => r.low * 0.5]];
  const probs: string[] = []; let n = 0;
  for (const c of codes) { const d = JSON.parse(fs.readFileSync(dir + c + '.json', 'utf8')); if (!tp.rows[c] || !tp.rows[c].templated || !d.range || !(d.range.low > 0)) continue;
    for (const [pn, f] of pos) { n++; const close = +f(d.range).toFixed(4); const r: any = M.fillTemplatePb(d, tp.rows[c], { status: 'normal', close, date: '2026-11-30' }, inp.rows[c], tp.near_pct, (tp.uncovered_codes || []).includes(c), tp.edge_pct);
      if (r.status === 'bad_template' || r.status === 'none') { probs.push(c + ':' + pn + ':' + r.status); continue; }
      { const hn = r.card.hold_no_headline === true; const over = d.range.high > 0 && close / d.range.high - 1 > 1; if (hn !== (over && r.status === 'hold_no_headline')) probs.push(c + ':' + pn + ':hold flag mismatch'); if (hn && r.card.price_marker !== 'above') probs.push(c + ':' + pn + ':hold flag on a non-above marker'); }
      const k = r.card; if (!String(k.headline_ar || '').trim()) probs.push(c + ':' + pn + ':empty headline');
      if ((k.lines_ar || []).some((l: any) => typeof l === 'string' && !l.trim())) probs.push(c + ':' + pn + ':empty line');
      // CCRS carries card_text_notes: the repair that replaced a typed 11.6 with a computed slot keeps a record of what
      // it replaced, and that record's "kept" string is BY DESIGN the pre-fill text - it holds the slot itself. Nothing
      // renders it (asserted by T10guard below), so the note is excluded here rather than the sweep being narrowed to
      // the four printed fields: every other key of the card is still swept. If a surface ever starts reading the note,
      // T10guard fails and this exclusion has to be revisited.
      const swept: any = { ...k }; delete swept.card_text_notes;
      if (/\{\{|\{\w+:\d|undefined|NaN/.test(JSON.stringify(swept))) probs.push(c + ':' + pn + ':leftover');
    }
  }
  { // the exclusion above is only honest while nothing reads the note
    const walk = (d: string): string[] => fs.readdirSync(d, { withFileTypes: true }).flatMap(e => e.isDirectory() ? (e.name === 'node_modules' || e.name === 'dist' ? [] : walk(d + '/' + e.name)) : /\.(tsx?|mts|jsx?|mjs)$/.test(e.name) ? [d + '/' + e.name] : []);
    const readers = walk('.').filter(f => !f.endsWith('test_v55_templates.mts') && fs.readFileSync(f, 'utf8').includes('card_text_notes'));
    t('T10guard: card_text_notes is excluded from the leftover sweep because no surface reads it', readers.length === 0, readers.slice(0, 5));
  }
  t('T10 all codes x 6 live positions (' + n + ' renders): no empty headline, no empty line, no leftover slot', probs.length === 0, probs.slice(0, 12).concat([String(probs.length)])); }
{ const syn = (close: number) => (M.fillTemplatePb({ range: { low: 10, base: 15, high: 20 }, price: 1, lines_ar: [] }, { templated: true, conditioned_sentences: 2, marker_at_template: 'above', bases: {}, fields: { headline_ar: '{{if:marker=above}}h{{/if}}', lines_ar: ['{{if:marker=above}}x{{/if}}', 'وعلى y', '{{if:marker=above}}وعلى z{{/if}} rest', 'keep و line'] } }, { status: 'normal', close, date: '2026-11-30' }, null, 10).card as any);
  const a = syn(25), b = syn(15);
  t('T11 leading و: dropped line before it or hidden first clause strips it; shown clause at line start strips it; later lines kept', JSON.stringify(b.lines_ar) === JSON.stringify(['على y', 'rest', 'keep و line']) && a.lines_ar[0] === 'x' && a.lines_ar[1] === 'وعلى y' && a.lines_ar[2] === 'على z rest', [a.lines_ar, b.lines_ar]); }
{ const lo: any = detail; let below = 0, flagged = 0; for (const c of codes) { const d = JSON.parse(fs.readFileSync(dir + c + '.json', 'utf8')); if (!tp.rows[c] || !tp.rows[c].templated || !d.range || !(d.range.low > 0)) continue; const r: any = M.fillTemplatePb(d, tp.rows[c], { status: 'normal', close: d.range.low * 0.3, date: '2026-11-30' }, inp.rows[c], tp.near_pct, false, tp.edge_pct); if (r.card.hold_no_headline) below++; const r2: any = M.fillTemplatePb(d, tp.rows[c], { status: 'normal', close: (d.range.low + d.range.high) / 2, date: '2026-11-30' }, inp.rows[c], tp.near_pct, false, tp.edge_pct); if (r2.card.hold_no_headline) flagged++; }
  t('T12 hold_no_headline is never set below or inside the range (all codes, price at 0.3 x low and at mid-range)', below === 0 && flagged === 0, [below, flagged]); }
{ const bad13: string[] = []; for (const c of ['CSAG', 'MCQE']) { const d = JSON.parse(fs.readFileSync(dir + c + '.json', 'utf8')); const r: any = detail[c]; const i0 = d.pending_dividend.line_index_in_lines_ar; const i1 = r.card.pending_dividend && r.card.pending_dividend.line_index_in_lines_ar; const a = String(d.lines_ar[i0]).replace(/\d+(\.\d+)?/g, '#').slice(0, 25), b = String((r.card.lines_ar || [])[i1] || '').replace(/\d+(\.\d+)?/g, '#').slice(0, 25); if (r.status === 'none' || !Number.isInteger(i0)) continue; if (a !== b) bad13.push(c + ' ' + i0 + '->' + i1 + ' [' + a + '] vs [' + b + ']'); }
  t('T13 pending_dividend line index still points at the same line after the index_map and empties', bad13.length === 0, bad13); }

// T14 F18 (reviewer case, real files): HRHO's conditioned "at the low" headline. Edge band is 5%.
// Last true price 35.05 (gap 4.99%, prints 5.0%); first vanishing price 35.04; study price 26.98 (26.9% below).
{
  const dH = JSON.parse(fs.readFileSync(dir + 'HRHO.json', 'utf8'));
  const at = (close: number) => M.fillTemplatePb(dH, tp.rows.HRHO, { close, date: '2026-11-30', status: 'normal', source: 'TradingView' }, inp.rows.HRHO, tp.near_pct, false, tp.edge_pct).card;
  const txt = (c: any) => [c.headline_ar, c.method_ar, c.confidence_ar, ...(c.lines_ar || [])].filter((x: any) => typeof x === 'string').join(' | ');
  // The band is 5% of the low, so the boundary is derived from the card's own range instead of from one session's numbers:
  // inside it the "at the low" sentence shows, outside it the generic sentence does.
  // THE TWO PROBES MUST NOT COLLAPSE INTO ONE (main, 30 December 2026). They used to be lo*0.9501 and lo*0.9499 rounded
  // to two decimals; at lo = 36.62 both round to 34.79, which is 4.9973% below the low - inside the band - so "a hair
  // inside" and "a hair outside" were the same price and T14b contradicted T14a. It passed for months on the arithmetic
  // of one band (at 37.15 the same formula gave 35.29, 5.005% out). Each probe now sits a whole 1% of the low clear of
  // the boundary, and the control below fails loudly if rounding ever puts them on the same side again.
  const lo = dH.range.low, hi = dH.range.high;
  const gapPct = (p: number) => 1 - p / lo;
  const inEdge = +(lo * 0.96).toFixed(2), outEdge = +(lo * 0.94).toFixed(2), far = +(lo * 0.73).toFixed(2);
  t('T14control: the two probes are distinct and on opposite sides of the 5% boundary (lo ' + lo + '; inside ' + inEdge + ' = ' + (gapPct(inEdge) * 100).toFixed(2) + '%, outside ' + outEdge + ' = ' + (gapPct(outEdge) * 100).toFixed(2) + '%)',
    inEdge !== outEdge && gapPct(inEdge) <= 0.05 && gapPct(outEdge) > 0.05, [inEdge, outEdge, gapPct(inEdge), gapPct(outEdge)]);
  const a = at(inEdge);
  t('T14a F18: HRHO a hair inside the 5% band below the floor (' + inEdge + ') shows the conditioned "at the low" headline, naming the card\'s own range', /عند قاع النطاق التقريبي/.test(a.headline_ar) && a.headline_ar.includes(lo.toFixed(2)) && a.headline_ar.includes(hi.toFixed(2)) && a.headline_ar.includes(String(inEdge)), a.headline_ar);
  const b = at(outEdge), e = at(far);
  t('T14b F18: HRHO a hair outside it (' + outEdge + ') and far below it (' + far + ') shows the generic headline, no "at the low" claim anywhere', !/عند قاع/.test(txt(b)) && !/عند قاع/.test(txt(e)) && b.headline_ar.includes('أقل من الطرف الأدنى') && e.headline_ar.includes('أقل من الطرف الأدنى'), [b.headline_ar, e.headline_ar]);
  // the sentence now prints the book multiple as a percentage of book value (card_templates 1c32db2, verifier patch), so
  // 26.98 on a 26.16 book reads 103.13% of book. Same number as the old "1.03 مرة الدفترية"; the wording moved, the test did not.
  { // the book multiple is the price over the card's book value: read the book value off one render, then hold the other
    // render to it, so the line is proved to move with the price instead of being pinned to one session's 26.16.
    const pctAt = (c: any) => { const l = (c.lines_ar || []).find((x: string) => typeof x === 'string' && /% من الدفترية/.test(x)); return l ? +(/السعر [\d.]+ يعني ([\d.]+)% من الدفترية/.exec(l) || [])[1] : NaN; };
    const bv = inEdge / (pctAt(a) / 100);
    t('T14c F18: the book multiple follows the price (' + far + ' is ' + (far / bv * 100).toFixed(2) + '% of book)', Math.abs(pctAt(e) - far / bv * 100) <= 0.01, [pctAt(a), pctAt(e), bv]); }
  t('T14d F18: confidence clause uses the 10% near band: present at ' + inEdge + ', gone at ' + far + ' (' + (gapPct(far) * 100).toFixed(1) + '% away)', String(a.confidence_ar).includes('والسهم قريب من الطرف الأدنى للنطاق.') && !String(e.confidence_ar).includes('والسهم قريب من الطرف الأدنى للنطاق.'), [a.confidence_ar, e.confidence_ar]);
}{ const nr = (close: number, c: string) => (M.fillTemplatePb({ range: { low: 10, base: 15, high: 20 }, price: 1 }, { templated: true, conditioned_sentences: 1, marker_at_template: 'inside', bases: {}, fields: { headline_ar: 'x{{if:' + c + '}}Y{{/if}}' } }, { status: 'normal', close, date: '2026-11-30' }, null, 10, false, 5).card as any).headline_ar;
  t('T9b near is price-relative (near_pct 10): range 10 to 20, 19.2 is near=high, 17.9 is not (10.5% away); tie guard: 15.4 near=base only', nr(19.2, 'near=high') === 'xY' && nr(18.5, 'near=high') === 'xY' && nr(17.9, 'near=high') === 'x' && nr(15.4, 'near=base') === 'xY' && nr(15.4, 'near=high') === 'x' && nr(10.8, 'near=low') === 'xY' && nr(10.8, 'near=base') === 'x', [nr(19.2, 'near=high'), nr(17.9, 'near=high'), nr(15.4, 'near=base'), nr(10.8, 'near=low')]);
  t('T9d near:NUM (v15): near:24.244 is true at close 25 (3.1%) and false at 28 (15.5%); no tie guard (24.244 near low 15 or high 34 either way)', nr(25, 'near:24.244') === 'xY' && nr(28, 'near:24.244') === 'x' && nr(19.2, 'near:20') === 'xY' && nr(17.9, 'near:20') === 'x', [nr(25, 'near:24.244'), nr(28, 'near:24.244')]);
  t('T9c edge is abs(close/limit - 1) <= 5% both sides of the limit: 34.9 vs 34 is edge=high (2.6%), 36 is not (5.9%)', (() => { const e = (c: number) => (M.fillTemplatePb({ range: { low: 15, base: 25, high: 34 }, price: 1 }, { templated: true, conditioned_sentences: 1, marker_at_template: 'above', bases: {}, fields: { headline_ar: 'x{{if:edge=high}}E{{/if}}' } }, { status: 'normal', close: c, date: '2026-11-30' }, null, 10, false, 5).card as any).headline_ar; return e(34.9) === 'xE' && e(33.5) === 'xE' && e(36) === 'x'; })()); }
{ // UTOP is the pilot card: its headline and range line are derived from the store row it is filled with, so this states
  // the same rule on any session (the multiple at the store close, the ratio to the peer median, the gap over the high).
  const u: any = detail['UTOP']; const srU = si.rows.UTOP; const mU = M.multipleOf(inp.rows.UTOP, srU);
  const f2 = (v: number) => (v >= 1 ? v.toFixed(2) : v.toFixed(3));
  const dU = JSON.parse(fs.readFileSync(dir + 'UTOP.json', 'utf8'));
  const mv = mU ? mU.close / mU.base : 0; const pctU = +((srU.close / dU.range.high - 1) * 100).toFixed(1);
  const pbase = dU.multiples && (dU.multiples.base || dU.multiples.median);
  t('T3 UTOP: the card is at the store close, the hold headline carries the multiple at that close (' + mv.toFixed(1) + ' مرة, ' + (pbase ? (mv / pbase).toFixed(2) : '?') + ' x median) and the range line its gap (' + pctU.toFixed(1) + '%)',
    u.status === 'ok' && u.hold === true && u.card.price === srU.close && u.card.headline_ar.includes(f2(srU.close)) && u.card.headline_ar.includes(mv.toFixed(1) + ' مرة') && !!pbase && u.card.headline_ar.includes((mv / pbase).toFixed(2)) && (u.card.lines_ar || []).some((x: string) => String(x).includes('والسعر ' + f2(srU.close) + ' فوق الطرف الأعلى بحوالي ' + pctU.toFixed(1) + '%')), u.card.headline_ar); }
const lt = Object.values(detail).filter((r: any) => r.status === 'ok' && !r.hold && r.card.price_marker === 'above' && r.card.above_range_pct > 100); t('T4 nothing above 100% without a headline gate stays "ok"', lt.length === 0, lt.length);
for (const c of (process.env.SHOW || 'UTOP,HRHO,MASR,CIRA,ALUM,CCRS,EFIC,GIHD,INFI,KZPC').split(',')) { const r: any = detail[c]; if (r) console.log(c, 'close', si.rows[c] && si.rows[c].close, 'old', JSON.parse(fs.readFileSync(dir + c + '.json', 'utf8')).price, r.status, r.hold ? 'HOLD' : '', 'hidden', r.hidden || 0, '|', String(r.card.headline_ar).slice(0, 150)); }
if (process.env.COMPARE_OUT) { const lines = Object.keys(detail).sort().map(c => { const r: any = detail[c]; const o = JSON.parse(fs.readFileSync(dir + c + '.json', 'utf8')); return [c, 'close', si.rows[c] ? si.rows[c].close : '-', 'old', o.price, r.status + (r.hold ? '+hold' : ''), 'hidden', r.hidden || 0, '|', String(r.card.headline_ar).slice(0, 140)].join(' '); }); fs.writeFileSync(process.env.COMPARE_OUT, lines.join('\n') + '\n'); }
if (process.env.EDGE_COUNT) { let n = 0; for (const c of codes) { const r: any = detail[c]; if (r.hidden) n++; } console.log('cards with hidden sentences', n); }

// T15 band_edge_ar: the second price line on the card (ALUM CIRA MICH PHTV) must fill from the same slots as the headline.
{ const d0 = JSON.parse(fs.readFileSync(dir + 'CIRA.json', 'utf8')); const sr = { status: 'normal', close: 38.37, date: '2026-11-30' };
  const row: any = JSON.parse(JSON.stringify(tp.rows.CIRA)); row.fields.band_edge_ar = 'السعر {price:2} خارج الطرف الأعلى بنسبة {above_pct:1}%، والفرق أصغر من عرض النطاق.';
  const a: any = M.fillTemplatePb(d0, row, sr, inp.rows.CIRA, tp.near_pct, false, tp.edge_pct);
  t('T15a band_edge_ar fills with the store close and the gap (38.37, 12.9%)', a.status === 'ok' && String(a.card.band_edge_ar).includes('38.37') && String(a.card.band_edge_ar).includes('12.9%') && !/\{\w+:\d/.test(String(a.card.band_edge_ar)), a.card.band_edge_ar);
  t('T15b the old band-edge price 37.25 is gone from the card text', ![a.card.headline_ar, a.card.band_edge_ar, ...(a.card.lines_ar || [])].join(' ').includes('37.25'));
  const row2: any = JSON.parse(JSON.stringify(row)); row2.fields.band_edge_ar = '{{if:marker=below}}السعر {price:2} خارج الطرف الأدنى.{{/if}}';
  const b: any = M.fillTemplatePb(d0, row2, sr, inp.rows.CIRA, tp.near_pct, false, tp.edge_pct);
  t('T15c a hidden band_edge_ar comes back empty, not a stray sentence or braces', b.status === 'ok' && b.card.band_edge_ar === '', JSON.stringify(b.card.band_edge_ar));
  const rowNB: any = JSON.parse(JSON.stringify(tp.rows.CIRA)); delete rowNB.fields.band_edge_ar;
  const c: any = M.fillTemplatePb(d0, rowNB, sr, inp.rows.CIRA, tp.near_pct, false, tp.edge_pct);
  t('T15d a row without band_edge_ar leaves the card line untouched (37.25 stays as written today)', c.status === 'ok' && c.card.band_edge_ar === d0.band_edge_ar, c.card.band_edge_ar);
  const row3: any = JSON.parse(JSON.stringify(row)); row3.fields.band_edge_ar = 'عرض النطاق {width_pct:1}%.';
  const e: any = M.fillTemplatePb(d0, row3, sr, inp.rows.CIRA, tp.near_pct, false, tp.edge_pct);
  t('T15e an unknown slot in band_edge_ar is a bad template: the card is untouched, no braces leak', e.status === 'bad_template' && e.card === d0); }

// T16 price slots (reviewer ruling): never fewer than 2 decimals, and a whole-number close prints with 2 decimals too (330.00, same as the top card; the older 330 form was dropped 2 Dec 2026 on the live check of ICFC).
{ const fill = (close: number, dec: string, lo: number, hi: number) => M.fillTemplatePb({ code: 'ZZZZ', range: { low: lo, base: (lo + hi) / 2, high: hi }, price: 1, headline_ar: '' },
    { templated: true, conditioned_sentences: 1, marker_at_template: 'inside', bases: {}, fields: { headline_ar: 'السعر {price:' + dec + '}.' } },
    { status: 'normal', close, date: '2026-11-30' }, {}, 10, false, 5).card.headline_ar;
  t('T16a a 0-decimal price slot still prints 3.39, not 3', fill(3.39, '0', 2, 6) === 'السعر 3.39.');
  t('T16b a whole-number close prints 330.00', fill(330, '2', 100, 1000) === 'السعر 330.00.');
  t('T16c two decimals are kept when they carry a value (34.30) and sub-1 prices keep three (0.543)', fill(34.3, '1', 20, 60) === 'السعر 34.30.' && fill(0.543, '2', 0.3, 1.2) === 'السعر 0.543.');
  t('T16d grouping is opt-in per slot: {price:2} prints 1234.00, {price:2c} prints 1,234.00', fill(1234, '2', 500, 3000) === 'السعر 1234.00.' && (M.fillTemplatePb({ code: 'ZZZZ', range: { low: 500, base: 1500, high: 3000 }, price: 1 }, { templated: true, conditioned_sentences: 1, marker_at_template: 'inside', bases: {}, fields: { headline_ar: 'السعر {price:2c}.' } }, { status: 'normal', close: 1234, date: '2026-11-30' }, {}, 10, false, 5).card.headline_ar) === 'السعر 1,234.00.'); }

// T17 near= takes an explicit threshold (ruling): gt:high,near=high,20 shows at 1.15x the high and hides at 1.25x; mirrored on the low side.
{ const d0 = JSON.parse(fs.readFileSync(dir + 'CIRA.json', 'utf8')); const hi = d0.range.high, lo = d0.range.low;
  const show = (cond: string, close: number) => { const row: any = JSON.parse(JSON.stringify(tp.rows.CIRA)); row.fields.band_edge_ar = '{{if:' + cond + '}}LINE{{/if}}';
    const r: any = M.fillTemplatePb(d0, row, { status: 'normal', close, date: '2026-11-30' }, inp.rows.CIRA, tp.near_pct, false, tp.edge_pct); return r.card.band_edge_ar === 'LINE'; };
  const p119 = +(hi * 1.19).toFixed(2), p121 = +(hi * 1.21).toFixed(2), m81 = +(lo * 0.81).toFixed(2), m79 = +(lo * 0.79).toFixed(2);
  t('T17a high side: gt:high,near=high,20 shows at 1.19x the high (' + p119 + ', 19%) and hides at 1.21x (' + p121 + ', 21%)', show('gt:high,near=high,20', p119) === true && show('gt:high,near=high,20', p121) === false);
  t('T17b low side: lt:low,near=low,20 shows at 0.81x the low (' + m81 + ', 19%) and hides at 0.79x (' + m79 + ', 21%)', show('lt:low,near=low,20', m81) === true && show('lt:low,near=low,20', m79) === false);
  t('T17c without the explicit threshold near= keeps the global 10%: 1.19x the high is outside it', show('gt:high,near=high', p119) === false && show('gt:high,near=high', +(hi * 1.05).toFixed(2)) === true);
  // the gate and the printed percentage share one denominator: the edge. 18.20 against a high of 17.49 prints 4.1% and the gate reads the same 4.1%
  { const dd = JSON.parse(fs.readFileSync(dir + 'CIRA.json', 'utf8')); dd.range = { low: 10, base: 14, high: 17.49 };
    const row: any = JSON.parse(JSON.stringify(tp.rows.CIRA)); row.fields.band_edge_ar = '{{if:gt:high,near=high,20}}{price:2}|{above_pct:1}{{/if}}';
    const f = (close: number) => { const r: any = M.fillTemplatePb(dd, row, { status: 'normal', close, date: '2026-11-30' }, inp.rows.CIRA, tp.near_pct, false, tp.edge_pct); return r.card.band_edge_ar; };
    t('T17e edge denominator: 18.20 vs a 17.49 high prints 4.1% and the gate agrees; 21.20 (21.2%) hides', f(18.20) === '18.20|4.1' && f(21.20) === ''); }
  t('T17d the shipped CIRA price 38.23 (12.4% past the high) shows under the 20 gate, and near:20 still means within 10% of the price 20', show('gt:high,near=high,20', 38.23) === true && show('gt:high,near:20', 38.23) === false && show('gt:high,near:19', 19) === false); }

{ // T18 far= / noedge= (data engineer definition: beyond the limit AND more than edge_pct away from it, against the limit itself)
  const mk = (cond: string, close: number) => { const r: any = M.fillTemplatePb({ range: { low: 10, base: 15, high: 20 }, price: 1 }, { templated: true, conditioned_sentences: 1, marker_at_template: 'inside', bases: {}, fields: { headline_ar: '{{if:' + cond + '}}Y{{/if}}' } }, { status: 'normal', close, date: '2026-11-30' }, null, 10); return r.status === 'bad_template' ? 'BAD' : r.card.headline_ar; };
  const mk2 = (cond: string, close: number, w?: number) => { const dd0: any = { range: { low: 10, base: 15, high: 20 }, price: 1 }; if (w !== undefined) dd0.width_pct = w; const r: any = M.fillTemplatePb(dd0, { templated: true, conditioned_sentences: 1, marker_at_template: 'inside', bases: {}, fields: { headline_ar: '{{if:' + cond + '}}Y{{/if}}' } }, { status: 'normal', close, date: '2026-11-30' }, null, 10); return r.status === 'bad_template' ? 'BAD' : r.card.headline_ar === 'Y' ? 'Y' : '-'; };
  // synthetic band 10..20: width 100 (high/low - 1); edge <= 5, mid 5 < gap <= width, far gap > width
  t('T18a high side bands: 20.99 edge only, 21.01 mid only, 39.99 mid, 40.01 far only, 19 none', (() => { const f = (x: number) => ['edge=high', 'mid=high', 'far=high'].map(c => mk2(c, x)).join(''); return f(20.99) === 'Y--' && f(21.01) === '-Y-' && f(39.99) === '-Y-' && f(40.01) === '--Y' && f(19) === '---'; })(), [20.99, 21.01, 39.99, 40.01, 19].map(x => ['edge=high', 'mid=high', 'far=high'].map(c => mk2(c, x)).join('')));
  t('T18a2 boundary: gap exactly equal to the width is far, not mid (band 10..20 width 100, close 40 is gap 100)', mk2('far=high', 40) === 'Y' && mk2('mid=high', 40) === '-' && mk2('far=high', 39.99) === '-' && mk2('mid=high', 39.99) === 'Y' && mk2('far=high', 31, 55) === 'Y' && mk2('mid=high', 31, 55) === '-');
  t('T18b low side: 9.51 edge only, 9.49 mid only, 0.5 mid (gap 95%), far=low never fires below 100%, 11 none', (() => { const f = (x: number) => ['edge=low', 'mid=low', 'far=low'].map(c => mk2(c, x)).join(''); return f(9.51) === 'Y--' && f(9.49) === '-Y-' && f(0.5) === '-Y-' && f(0.01) === '-Y-' && f(11) === '---'; })());
  t('T18c noedge mirror: inside and within 5% print, past by more than 5% hides', mk2('noedge=high', 15) === 'Y' && mk2('noedge=high', 20.9) === 'Y' && mk2('noedge=high', 21.01) === '-' && mk2('noedge=low', 15) === 'Y' && mk2('noedge=low', 9.6) === 'Y' && mk2('noedge=low', 9.49) === '-');
  t('T18d the card own width_pct decides: width 50 puts 31 (55%) in far and 29 (45%) in mid; unknown tokens are still bad_template', mk2('far=high', 31, 50) === 'Y' && mk2('mid=high', 31, 50) === '-' && mk2('mid=high', 29, 50) === 'Y' && mk2('far=mid', 25) === 'BAD' && mk2('mid=x', 25) === 'BAD' && mk2('noedge=x', 25) === 'BAD');
  const dd: any = JSON.parse(fs.readFileSync(dir + 'CIRA.json', 'utf8'));
  const cr = (close: number) => (M.fillTemplatePb(JSON.parse(JSON.stringify(dd)), tp.rows.CIRA, { status: 'normal', close, date: '2026-11-30' }, inp.rows.CIRA, tp.near_pct, false, tp.edge_pct) as any);
  // The price line now prints the price date from the row it is filled with, so the expected sentence is built from the
  // card's own high and width and from the date this test passes in, instead of from the 30 Nov 2026 string it printed then.
  const midSent = (close: number) => 'السعر ' + close.toFixed(2) + ' (30 نوفمبر 2026) أعلى من الطرف الأعلى (' + dd.range.high.toFixed(2) + ') بحوالي ' + ((close / dd.range.high - 1) * 100).toFixed(1) + '%، والفرق أصغر من عرض النطاق ' + dd.width_pct.toFixed(1) + '% فمش اتجاه.';
  const farSent = (close: number) => 'السعر ' + close.toFixed(2) + ' (30 نوفمبر 2026) أعلى من الطرف الأعلى (' + dd.range.high.toFixed(2) + ') بحوالي ' + ((close / dd.range.high - 1) * 100).toFixed(1) + '%.';
  t('T18e CIRA mid row: 38.23 (12.4%) prints the mid sentence with the width, and no other band sentence', cr(38.23).status === 'ok' && cr(38.23).card.headline_ar === midSent(38.23), cr(38.23).card.headline_ar);
  t('T18e2 CIRA far row: 77 (126%) prints the plain sentence with no width claim; 76.3 (124.4%) is still mid', cr(77).card.headline_ar === farSent(77) && /فمش اتجاه/.test(cr(76.3).card.headline_ar), [cr(77).card.headline_ar, cr(76.3).card.headline_ar]);
  t('T18f CIRA 34.9 (2.6% past) prints the edge sentence, not the mid or far one', /عند سقف/.test(cr(34.9).card.headline_ar) && !/أعلى من الطرف الأعلى/.test(cr(34.9).card.headline_ar), cr(34.9).card.headline_ar);
  const all = ['ACGC', 'CIRA', 'DTPP', 'GGCC', 'HRHO', 'KRDI', 'MPCO', 'ISMA'];
  const bad8 = all.filter(c => { const d: any = JSON.parse(fs.readFileSync(dir + c + '.json', 'utf8')); return (M.fillTemplatePb(d, tp.rows[c], si.rows[c], inp.rows[c], tp.near_pct, (tp.uncovered_codes || []).includes(c), tp.edge_pct) as any).status === 'bad_template'; });
  t('T18g the eight rows that use far=/noedge= (ACGC CIRA DTPP GGCC HRHO KRDI MPCO ISMA) are none bad_template', bad8.length === 0, bad8);
}

process.exit(bad ? 1 : 0);
