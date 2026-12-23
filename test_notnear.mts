// notnear= : the app renderer must understand every token the build writes. Run from the repo root: tsx test_notnear.mts
// The build (scripts/card_templates.py) learned notnear= in e1e7faf (10 Dec 2026). multiples.ts never did: the unknown
// token threw, the throw was caught and swallowed as bad_template, and the reader was served the stored sentence with
// nothing said. This suite fails on that shape, and it prints every card that still falls back so the count is visible
// in the build log and the run summary (11 Dec 2026).
import fs from 'fs';
(globalThis as any).window = {};
(globalThis as any).fetch = async (u: string) => { const p = String(u).split('?')[0]; return fs.existsSync(p) ? { ok: true, json: async () => JSON.parse(fs.readFileSync(p, 'utf8')) } : { ok: false }; };
const M = await import('./multiples.ts');
let bad = 0;
const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : JSON.stringify(x)); if (!c) bad++; };
const J = (p: string) => JSON.parse(fs.readFileSync(p, 'utf8'));
const tpl = (J('fairvalue/card_templates.json').rows || {});
const inp = J('fairvalue/ui_inputs.json');
const sr4 = (close: number) => ({ status: 'normal', close, date: '2026-12-10' });
const cardOf = (code: string) => { const f = 'studies_rest/studies_rest/pb/' + code + '.json'; return fs.existsSync(f) ? J(f) : null; };
const h = (r: any) => String((r && r.card && r.card.headline_ar) || '');

// 1. The token itself, in the build's own grammar. notnear=REF is the exact complement of near=REF: same ref set, same
//    near_pct threshold, same tie guard, inverted - so the two branches can never both print and never both stay silent.
const T = { templated: true, conditioned_sentences: 1, marker_at_template: 'inside', bases: {},
  fields: { headline_ar: '{{if:near=low,marker=inside}}NEAR{{/if}}{{if:marker=inside,notnear=low}}NOTNEAR{{/if}}{{if:marker=above}}ABOVE{{/if}}' } };
const dT = { code: 'TESTX', status: 'range', range: { low: 10, base: 15, high: 20 }, width_pct: 100 };
const run = (close: number) => M.fillTemplatePb(dT, T, sr4(close), {}, 10, false, 5);
{
  const r = run(15);
  t('N1 inside and not near the low: the notnear branch renders (status ok, not bad_template)', r.status === 'ok' && h(r) === 'NOTNEAR', [r.status, h(r)]);
  const r2 = run(10.5);
  t('N2 inside and near the low: the near branch renders and notnear stays silent', r2.status === 'ok' && h(r2) === 'NEAR', [r2.status, h(r2)]);
  const r3 = run(25);
  t('N3 above the band: renders, and the token cannot throw where its branch is not reached', r3.status === 'ok' && h(r3) === 'ABOVE', [r3.status, h(r3)]);
  t('N4 the two conditions are exact complements either side of the 10% threshold (12 is not near, 10.5 is)', h(run(12)) === 'NOTNEAR' && h(run(10.5)) === 'NEAR', [h(run(12)), h(run(10.5))]);
  const r5 = M.fillTemplatePb({ ...dT, code: 'TESTY' }, { ...T, fields: { headline_ar: '{{if:marker=inside,notnere=low}}X{{/if}}' } }, sr4(15), {}, 10, false, 5);
  t('N5 a genuinely unknown token still fails closed: stored card, status bad_template', r5.status === 'bad_template' && r5.card.code === 'TESTY', [r5.status]);
}

// 2. The four cards that carry the token must render off the price instead of serving the stored sentence.
const FOUR = ['ARCC', 'AREH', 'FWRY', 'JUFO'];
for (const code of FOUR) {
  const d = cardOf(code), tr = tpl[code];
  if (!d || !tr) { t('N6 ' + code + ': card and template row both exist', false, [!!d, !!tr]); continue; }
  const mid = d.range && typeof d.range.low === 'number' && typeof d.range.high === 'number' ? (d.range.low + d.range.high) / 2 : 0;
  const r = M.fillTemplatePb(d, tr, sr4(mid), (inp.rows || {})[code] || {}, 10, false, 5);
  t('N6 ' + code + ' inside its band renders from the price, not the stored sentence', r.status === 'ok' && h(r).length > 0 && h(r) !== String(d.headline_ar || ''), [r.status, h(r), String(d.headline_ar || '')]);
}

// 3. Nothing swallowed in silence: render every templated card and print each fallback with its code, template key and
//    the token that caused it, then one line with the count. This does not fail the suite - a data refresh that brings
//    an unknown token must not cost the build - but it is the line an alarm reads.
const seen: any[] = [];
if (typeof (M as any).clearBadTemplates === 'function') (M as any).clearBadTemplates();
for (const code of Object.keys(tpl)) {
  const d = cardOf(code); if (!d || !d.range) continue;
  const px = typeof d.price === 'number' && d.price > 0 ? d.price : (typeof d.range.low === 'number' && typeof d.range.high === 'number' ? (d.range.low + d.range.high) / 2 : 0);
  if (!(px > 0)) continue;
  const r = M.fillTemplatePb(d, tpl[code], sr4(px), (inp.rows || {})[code] || {}, 10, false, 5);
  if (r.status === 'bad_template') seen.push(code);
}
const recorded: any[] = typeof (M as any).badTemplates === 'function' ? (M as any).badTemplates() : [];
for (const b of recorded) console.log('BAD_TEMPLATE code=' + b.code + ' key=' + b.key + ' token=' + b.token);
console.log('STORED_SENTENCES_SERVED=' + seen.length + (typeof (M as any).badTemplates === 'function' ? '' : ' (badTemplates() missing: the fallback is not recorded)'));
t('N7 the four token cards are not among the cards served from storage (' + seen.length + ' total)', FOUR.every(c => seen.indexOf(c) < 0), seen.filter((c: string) => FOUR.indexOf(c) >= 0));
// REPINNED 23 December 2026. The record stopped being only "a token threw": noteBadTemplate is now also called for a
// typed base (key 'slot-base') and for a sentence that printed a figure the card does not carry (key = the field). So
// recorded.length === seen.length compared two different populations and read 3 against 0 (BINV, DAPH, NINH, all
// slot-base). Old: counts equal. New: the property the suite is named for - every card served from a bad template is in
// the record, and every record names its code, key and token. Nothing was loosened about the fallback itself.
const n8ok = typeof (M as any).badTemplates === 'function'
  && seen.every((c: string) => recorded.some((b: any) => b.code === c))
  && recorded.every((b: any) => b && b.code && b.key && b.token);
t('N8 every fallback is recorded with its code, key and token', n8ok, [recorded.length, seen.length, recorded.slice(0, 3)]);

console.log(bad ? ('FAILED ' + bad + ' assertion(s)') : 'all ' + 5 + ' + ' + (FOUR.length + 2) + ' assertions passed');
process.exit(bad ? 1 : 0);
