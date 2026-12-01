// Draw-time card templates over all real pb cards. Run from repo root: tsx test_v55_templates.mts
import fs from 'fs';
(globalThis as any).window = {};
const M = await import('./multiples.ts');
let bad = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) bad++; };
const tp = JSON.parse(fs.readFileSync('fairvalue/card_templates.json', 'utf8')), inp = JSON.parse(fs.readFileSync('fairvalue/ui_inputs.json', 'utf8'));
const si = JSON.parse(fs.readFileSync(process.env.STORE_INDEX || 'store/index.json', 'utf8'));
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
    // the old price must not survive next to the new one
    const op = d.price; if (typeof op === 'number' && Math.abs(op - sr.close) > 0.0049) { const re = new RegExp('(?<![\\d.])' + op.toFixed(2).replace('.', '\\.') + '(?!\\d)'); if (re.test(txt) && !re.test(String(sr.close.toFixed(2)))) stale.push(c); }
  }
}
console.log(JSON.stringify(cnt));
t('T1 no template left unfilled and no bad template', prob.length === 0, prob);
t('T2 old price not left in any rendered text', stale.length === 0, stale);
t('T5 every hold_no_headline card object carries hold_no_headline=true', Object.values(detail).filter((r: any) => r.status === 'hold_no_headline').every((r: any) => r.card.hold_no_headline === true));
(globalThis as any).window = {}; { const ga = await M.applyTemplatePb('HRHO', { price: 1 }); t('T6 allowlist: a code outside UTOP is returned untouched', ga && ga.price === 1); }
const eg = (c: string) => String(detail[c].card.headline_ar);
t('T7 edge: HRHO 27% below the floor and CIRA 9.6% over the cap no longer read "عند"; plain تحت/فوق line printed', ['HRHO', 'CIRA', 'ALUM'].every(c => !eg(c).includes('عند ') && /(تحت|فوق) النطاق/.test(eg(c))), ['HRHO', 'CIRA', 'ALUM'].map(eg));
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
      if (/\{\{|\{\w+:\d|undefined|NaN/.test(JSON.stringify(k))) probs.push(c + ':' + pn + ':leftover');
    }
  }
  t('T10 all codes x 6 live positions (' + n + ' renders): no empty headline, no empty line, no leftover slot', probs.length === 0, probs.slice(0, 12).concat([String(probs.length)])); }
{ const syn = (close: number) => (M.fillTemplatePb({ range: { low: 10, base: 15, high: 20 }, price: 1, lines_ar: [] }, { templated: true, conditioned_sentences: 2, marker_at_template: 'above', bases: {}, fields: { headline_ar: '{{if:marker=above}}h{{/if}}', lines_ar: ['{{if:marker=above}}x{{/if}}', 'وعلى y', '{{if:marker=above}}وعلى z{{/if}} rest', 'keep و line'] } }, { status: 'normal', close, date: '2026-11-30' }, null, 10).card as any);
  const a = syn(25), b = syn(15);
  t('T11 leading و: dropped line before it or hidden first clause strips it; shown clause at line start strips it; later lines kept', JSON.stringify(b.lines_ar) === JSON.stringify(['على y', 'rest', 'keep و line']) && a.lines_ar[0] === 'x' && a.lines_ar[1] === 'وعلى y' && a.lines_ar[2] === 'على z rest', [a.lines_ar, b.lines_ar]); }
{ const lo: any = detail; let below = 0, flagged = 0; for (const c of codes) { const d = JSON.parse(fs.readFileSync(dir + c + '.json', 'utf8')); if (!tp.rows[c] || !tp.rows[c].templated || !d.range || !(d.range.low > 0)) continue; const r: any = M.fillTemplatePb(d, tp.rows[c], { status: 'normal', close: d.range.low * 0.3, date: '2026-11-30' }, inp.rows[c], tp.near_pct, false, tp.edge_pct); if (r.card.hold_no_headline) below++; const r2: any = M.fillTemplatePb(d, tp.rows[c], { status: 'normal', close: (d.range.low + d.range.high) / 2, date: '2026-11-30' }, inp.rows[c], tp.near_pct, false, tp.edge_pct); if (r2.card.hold_no_headline) flagged++; }
  t('T12 hold_no_headline is never set below or inside the range (all codes, price at 0.3 x low and at mid-range)', below === 0 && flagged === 0, [below, flagged]); }
{ const bad13: string[] = []; for (const c of ['CSAG', 'MCQE']) { const d = JSON.parse(fs.readFileSync(dir + c + '.json', 'utf8')); const r: any = detail[c]; const i0 = d.pending_dividend.line_index_in_lines_ar; const i1 = r.card.pending_dividend && r.card.pending_dividend.line_index_in_lines_ar; const a = String(d.lines_ar[i0]).replace(/\d+(\.\d+)?/g, '#').slice(0, 25), b = String((r.card.lines_ar || [])[i1] || '').replace(/\d+(\.\d+)?/g, '#').slice(0, 25); if (r.status === 'none' || !Number.isInteger(i0)) continue; if (a !== b) bad13.push(c + ' ' + i0 + '->' + i1 + ' [' + a + '] vs [' + b + ']'); }
  t('T13 pending_dividend line index still points at the same line after the index_map and empties', bad13.length === 0, bad13); }
{ const nr = (close: number, c: string) => (M.fillTemplatePb({ range: { low: 10, base: 15, high: 20 }, price: 1 }, { templated: true, conditioned_sentences: 1, marker_at_template: 'inside', bases: {}, fields: { headline_ar: 'x{{if:' + c + '}}Y{{/if}}' } }, { status: 'normal', close, date: '2026-11-30' }, null, 10, false, 5).card as any).headline_ar;
  t('T9b near is price-relative (near_pct 10): range 10 to 20, 19.2 is near=high, 17.9 is not (10.5% away); tie guard: 15.4 near=base only', nr(19.2, 'near=high') === 'xY' && nr(18.5, 'near=high') === 'xY' && nr(17.9, 'near=high') === 'x' && nr(15.4, 'near=base') === 'xY' && nr(15.4, 'near=high') === 'x' && nr(10.8, 'near=low') === 'xY' && nr(10.8, 'near=base') === 'x', [nr(19.2, 'near=high'), nr(17.9, 'near=high'), nr(15.4, 'near=base'), nr(10.8, 'near=low')]);
  t('T9d near:NUM (v15): near:24.244 is true at close 25 (3.1%) and false at 28 (15.5%); no tie guard (24.244 near low 15 or high 34 either way)', nr(25, 'near:24.244') === 'xY' && nr(28, 'near:24.244') === 'x' && nr(19.2, 'near:20') === 'xY' && nr(17.9, 'near:20') === 'x', [nr(25, 'near:24.244'), nr(28, 'near:24.244')]);
  t('T9c edge is abs(close/limit - 1) <= 5% both sides of the limit: 34.9 vs 34 is edge=high (2.6%), 36 is not (5.9%)', (() => { const e = (c: number) => (M.fillTemplatePb({ range: { low: 15, base: 25, high: 34 }, price: 1 }, { templated: true, conditioned_sentences: 1, marker_at_template: 'above', bases: {}, fields: { headline_ar: 'x{{if:edge=high}}E{{/if}}' } }, { status: 'normal', close: c, date: '2026-11-30' }, null, 10, false, 5).card as any).headline_ar; return e(34.9) === 'xE' && e(33.5) === 'xE' && e(36) === 'x'; })()); }
const u = detail['UTOP']; t('T3 UTOP: hold headline with 21.1 and 2.31, price 81.25, range line 117.9%', u.status === 'ok' && u.hold && u.card.headline_ar.includes('81.25') && u.card.headline_ar.includes('21.1 مرة') && u.card.headline_ar.includes('2.31') && u.card.lines_ar[5].includes('117.9%'), u.card.headline_ar);
const lt = Object.values(detail).filter((r: any) => r.status === 'ok' && !r.hold && r.card.price_marker === 'above' && r.card.above_range_pct > 100); t('T4 nothing above 100% without a headline gate stays "ok"', lt.length === 0, lt.length);
for (const c of (process.env.SHOW || 'UTOP,HRHO,MASR,CIRA,ALUM,CCRS,EFIC,GIHD,INFI,KZPC').split(',')) { const r: any = detail[c]; if (r) console.log(c, 'close', si.rows[c] && si.rows[c].close, 'old', JSON.parse(fs.readFileSync(dir + c + '.json', 'utf8')).price, r.status, r.hold ? 'HOLD' : '', 'hidden', r.hidden || 0, '|', String(r.card.headline_ar).slice(0, 150)); }
if (process.env.COMPARE_OUT) { const lines = Object.keys(detail).sort().map(c => { const r: any = detail[c]; const o = JSON.parse(fs.readFileSync(dir + c + '.json', 'utf8')); return [c, 'close', si.rows[c] ? si.rows[c].close : '-', 'old', o.price, r.status + (r.hold ? '+hold' : ''), 'hidden', r.hidden || 0, '|', String(r.card.headline_ar).slice(0, 140)].join(' '); }); fs.writeFileSync(process.env.COMPARE_OUT, lines.join('\n') + '\n'); }
if (process.env.EDGE_COUNT) { let n = 0; for (const c of codes) { const r: any = detail[c]; if (r.hidden) n++; } console.log('cards with hidden sentences', n); }
process.exit(bad ? 1 : 0);
