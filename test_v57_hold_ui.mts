// A card with hold_no_headline is withheld in the UI: no range text, no bar, no peers-less headline; a normal card still shows its range. Run from the repo root: tsx test_v57_hold_ui.mts
import fs from 'fs';
(globalThis as any).window = {}; (globalThis as any).localStorage = { getItem: () => null, setItem() {} }; (globalThis as any).fetch = async () => ({ ok: false, json: async () => null });
const React = (await import('react')).default; const { renderToStaticMarkup } = await import('react-dom/server');
const D = await import('./ui2026/DecisionCard.tsx'); const M = await import('./multiples.ts');
let bad = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) bad++; };
const tp = JSON.parse(fs.readFileSync('fairvalue/card_templates.json', 'utf8')), inp = JSON.parse(fs.readFileSync('fairvalue/ui_inputs.json', 'utf8')), si = JSON.parse(fs.readFileSync('store/index.json', 'utf8'));
const get = (c: string) => { const d = JSON.parse(fs.readFileSync('studies_rest/studies_rest/pb/' + c + '.json', 'utf8')); return M.fillTemplatePb(d, tp.rows[c], si.rows[c], inp.rows[c], tp.near_pct, (tp.uncovered_codes || []).includes(c), tp.edge_pct); };
const html = (card: any) => renderToStaticMarkup(React.createElement(D.Final6, { d: card, price: card.price, pdt: card.price_date, style: null, head: null, foot: null, stl: '', stlTr: false, nt: false, src: '' } as any));
for (const c of ['LUTS', 'VERT']) { const r: any = get(c); const h = html(r.card); const rg = r.card.range;
  t(c + ' status hold_no_headline, flag on the card', r.status === 'hold_no_headline' && r.card.hold_no_headline === true, r.status);
  t(c + ' UI: no peer list, no method line with peer multiples, no confidence sentence, no second "بعيد عن النطاق"', !h.includes('dc-det') && !h.includes('الشركات المقارنة') && !h.includes(String(r.card.method_ar).slice(0, 25)) && !h.includes(String(r.card.confidence_ar).slice(0, 20)) && (h.match(/بعيد عن النطاق/g) || []).length === 1, h.slice(0, 800));
  t(c + ' UI: no range numbers, no bar, no "نطاق تقريبي: من", withheld line shown', !h.includes('dc-bar') && !h.includes('dc-rg') && !h.includes('نطاق تقريبي: من') && h.includes('فالنطاق مش بنعرضه') && !h.includes('>' + rg.low) , h.slice(0, 600)); }
const ok: any = get('KZPC'); const h2 = html(ok.card);
t('KZPC (not held): UI still shows the range and bar', !ok.card.hold_no_headline && h2.includes('dc-rg') && h2.includes('dc-bar'), h2.slice(0, 300));
const u: any = get('UTOP'); const h3 = html(u.card); t('UTOP: market-vs-peers headline shown, range line is second, bar kept', h3.includes('2.31') && h3.includes('dc-rg'), h3.slice(0, 200));
const lu: any = get('LUTS'); const hz = html({ ...lu.card, hold_no_headline: false }); t('control: the same LUTS card without the flag prints the range (the test can fail)', hz.includes('dc-rg') && hz.includes('dc-bar'));
const inf: any = get('INFI'); const hi = html(inf.card); t('INFI (QA case): hold card, no peer list, price and footer kept', inf.card.hold_no_headline === true && !hi.includes('dc-det') && hi.includes('dc-px'), hi.slice(0, 500));
const hk = html(ok.card); t('KZPC: peer list and method line still render on a normal card', hk.includes(String(ok.card.method_ar).slice(0, 25)), '');
for (const c of 'ARAB CRST DTPP EALR EASB EOSB GRCA GSSC HBCO KWIN MAAL MOIN NARE NIPH OCPH SCFM'.split(',').join(' ').split(' ')) { const d0 = JSON.parse(fs.readFileSync('studies_rest/studies_rest/pb/' + c + '.json', 'utf8')); const fc = M.flaggedCard(d0, si.rows[c]); const hf = html(fc);
  t(c + ' flagged: card withheld (no range, no bar, no peers, no method, no old price line), wording says the close needs confirming', fc.hold_flagged === true && !hf.includes('dc-rg') && !hf.includes('dc-bar') && !hf.includes('dc-det') && !hf.includes(String(d0.method_ar).slice(0, 25)) && hf.includes('محتاج تأكيد') && !hf.includes('محسوبة على سعر') && !hf.includes('أرقام الإقفال بتاريخ') && !/غير متوفر|بيتأكد|مش متاح/.test(hf), hf.slice(0, 400)); }
t('flaggedCard leaves normal and short rows untouched', M.flaggedCard(ok.card, { status: 'normal' }) === ok.card && M.flaggedCard(ok.card, { status: 'short' }) === ok.card && M.flaggedCard(ok.card, null) === ok.card);
const noFlag = html({ ...JSON.parse(fs.readFileSync('studies_rest/studies_rest/pb/MAAL.json', 'utf8')), hold_flagged: false }); t('control: the same flagged-code card without the flag prints its range', noFlag.includes('dc-rg'));
{ const d = JSON.parse(fs.readFileSync('studies_rest/studies_rest/pb/LUTS.json', 'utf8')); const lab = { ...d, multiples: { ...(d.multiples || {}), show_high_label: true, low_label: 'LOWLBL', high_label: 'HIGHLBL' } };
  const hn = html({ ...lab, hold_no_headline: true }), nm = html({ ...lab, hold_no_headline: false }), hf2 = html({ ...lab, hold_flagged: true });
  t('V1 held cards (no-headline and flagged) never print the range-edge labels; the same card not held does', !hn.includes('LOWLBL') && !hn.includes('HIGHLBL') && !hf2.includes('LOWLBL') && !hf2.includes('HIGHLBL') && nm.includes('LOWLBL') && nm.includes('HIGHLBL'), [hn.includes('LOWLBL'), nm.includes('LOWLBL')]); }
{ const c = 'MAAL'; const d0 = JSON.parse(fs.readFileSync('studies_rest/studies_rest/pb/' + c + '.json', 'utf8')); const f1 = M.flaggedCard(d0, { status: 'flagged' }), f2 = M.flaggedCard(f1, { status: 'normal' }), f3 = M.flaggedCard(d0, { status: 'normal' });
  const hf = html(f1), hn2 = html(d0);
  t('V2 flagged card: price labelled "(قيد التأكيد)" next to the number; the plain card is not', hf.includes('قيد التأكيد') && !hn2.includes('قيد التأكيد'), hf.slice(0, 300));
  t('V3 the flag clears when the store row returns to normal: a fresh card from the file has no flag, flaggedCard is not sticky, and it renders the range again', !f3.hold_flagged && !d0.hold_flagged && html(f3).includes('dc-rg') && !html(f3).includes('قيد التأكيد'), f3.hold_flagged);
  // the loader re-reads the study file and the store index on each load: check the source
  const src = fs.readFileSync('multiples.ts', 'utf8'); t('V3b loader derives the flag from the live store row on each call (no cache of the flag)', /sr0 && sr0\.status === 'flagged'\) return flaggedCard\(d, sr0\)/.test(src) && !/hold_flagged/.test(src.replace(/return \{ \.\.\.d, hold_flagged: true \};/, '')) ); }
{ const raw = JSON.parse(fs.readFileSync('studies_rest/studies_rest/pb/UTOP.json', 'utf8')); const snap = JSON.stringify(raw); const deepFreeze = (o: any): any => { if (o && typeof o === 'object' && !Object.isFrozen(o)) { Object.freeze(o); Object.values(o).forEach(deepFreeze); } return o; }; deepFreeze(raw);
  let err = ''; let a: any, b: any, c2: any;
  try { a = M.fillTemplatePb(raw, tp.rows.UTOP, { status: 'normal', close: 81.25, date: '2026-11-30' }, inp.rows.UTOP, tp.near_pct, false, tp.edge_pct); b = M.fillTemplatePb(raw, tp.rows.UTOP, { status: 'normal', close: 90, date: '2026-12-01' }, inp.rows.UTOP, tp.near_pct, false, tp.edge_pct); c2 = M.flaggedCard(raw, { status: 'flagged' }); } catch (e: any) { err = String(e); }
  t('M1 UTOP: fill on a deep-frozen cached object does not mutate it (no throw, JSON identical)', err === '' && JSON.stringify(raw) === snap, err);
  const tx = (r: any) => JSON.stringify([r.card.headline_ar, r.card.lines_ar]);
  t('M2 the second render at close 90 is clean: 90.00 and its own multiple (23.3 = 90/3.8578), nothing left from the 81.25 render', !!b && b.card.price === 90 && tx(b).includes('90.00') && !tx(b).includes('81.25') && tx(b).includes('23.3 مرة') && b.card.price_date === '2026-12-01' && a.card.price === 81.25 && !tx(a).includes('90.00'), b && tx(b).slice(0, 300));
  t('M3 flaggedCard returns a new object and leaves the raw one flag-free', !!c2 && c2 !== raw && c2.hold_flagged === true && !('hold_flagged' in raw)); }
{ const hn = html({ ...JSON.parse(fs.readFileSync('studies_rest/studies_rest/pb/LUTS.json', 'utf8')), hold_no_headline: true }), pl = html(JSON.parse(fs.readFileSync('studies_rest/studies_rest/pb/KZPC.json', 'utf8')));
  t('D1 held cards do not print the "أرقام الإقفال بتاريخ ..." date line; a normal card still does', !hn.includes('أرقام الإقفال بتاريخ') && pl.includes('أرقام الإقفال بتاريخ'), [hn.includes('أرقام الإقفال'), pl.includes('أرقام الإقفال')]); }
process.exit(bad ? 1 : 0);
