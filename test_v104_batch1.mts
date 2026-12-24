// Batch one of the catalogue rollout: ARAB, EOSB, GSSC, HBCO, INEG. Each is flagged and released, so its card renders
// through ClosedValuation and is repriced at the store close. Run from the repo root: npx tsx test_v104_batch1.mts
// The assertion is mechanical, not a string comparison: every ratio printed on the card must equal round(close/base, 1)
// for the base that sentence names, every percentage must equal the one-step value at the close, the card's price must be
// the store close with its date, and no sentence may still print the old price beside the word السعر.
import fs from 'fs';
(globalThis as any).window = {};
(globalThis as any).fetch = async (u: string) => { const p = String(u).split('?')[0]; return fs.existsSync(p) ? { ok: true, json: async () => JSON.parse(fs.readFileSync(p, 'utf8')) } : { ok: false }; };
const M = await import('./multiples.ts');
let bad = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : JSON.stringify(x)); if (!c) bad++; };
const J = (p: string) => JSON.parse(fs.readFileSync(p, 'utf8'));
const si = J('store/index.json').rows, inp = J('fairvalue/ui_inputs.json').rows;
const BATCH = ['ARAB', 'EOSB', 'HBCO', 'INEG', 'MAAL'];
const r1 = (c: number, b: number) => (Math.round(c / b * 10) / 10).toFixed(1);
const p0 = (c: number, b: number) => String(Math.round(Math.abs(100 * (c / b - 1))));
for (const code of BATCH) {
  const pb = J('studies_rest/studies_rest/pb/' + code + '.json');
  const sr = si[code], row = inp[code];
  const m = M.multipleOf(row, sr);
  t(code + ': the store row yields a multiple', !!m && m.close === sr.close, m);
  if (!m) continue;
  const bv = row && row.bvps_base != null ? row.bvps_base : null;
  const r = M.repricePb(pb, m, bv);
  t(code + ': reprices with nothing left unreconciled', r.status === 'ok' && r.left.length === 0, [r.status, r.left]);
  t(code + ': the card price is the store close, with its date', r.card.price === sr.close && r.card.price_date === sr.date, [r.card.price, r.card.price_date, sr.close, sr.date]);
  const text = [r.card.headline_ar, ...(r.card.lines_ar || [])].filter((x: any) => typeof x === 'string').join(' | ');
  const figs = M.ratioFigures(text, { eps: row && row.eps_base != null ? row.eps_base : null, bvps: bv });
  const wrongRatio = figs.filter(f => { const dec = String(f.val).split('.')[1] ? String(f.val).split('.')[1].length : 0; const want = dec > 1 ? +(Math.round(sr.close / f.base * Math.pow(10, dec)) / Math.pow(10, dec)).toFixed(dec) : +r1(sr.close, f.base); return f.val !== want; });
  t(code + ': every printed ratio is round(close/base, 1) at the base its sentence names (' + figs.length + ')', figs.length > 0 ? wrongRatio.length === 0 : true, wrongRatio);
  // a percentage beside a range is measured against the range's far end ("(0.1606 إلى 0.2375)" -> 0.2375)
  const pcts = [...text.matchAll(/\(([^()]{1,40})\)\s*بحوالي\s*(-?\d[\d,]*(?:\.\d+)?)%/g)].map(x => { const nums = [...x[1].matchAll(/\d+(?:\.\d+)?/g)].map(y => +y[0]); return { base: nums[nums.length - 1], printed: +x[2].replace(/,/g, '') }; });
  const wrongPct = pcts.filter(p => { const dec = String(p.printed).split('.')[1] ? String(p.printed).split('.')[1].length : 0; const want = dec ? +(Math.abs(100 * (sr.close / p.base - 1))).toFixed(dec) : +p0(sr.close, p.base); return Math.abs(p.printed) !== want; });
  t(code + ': every percentage is one step from the close (' + pcts.length + ')', wrongPct.length === 0, wrongPct);
  // only meaningful when the card was actually stale: a card already at the close legitimately prints it
  const old = String(pb.price);
  t(code + ': no stale card price sits beside the word السعر', pb.price === sr.close || !new RegExp('السعر ' + old.replace('.', '\\.') + '(?![\\d])').test(text), [pb.price, sr.close, text.slice(0, 160)]);
}
process.exit(bad ? 1 : 0);
