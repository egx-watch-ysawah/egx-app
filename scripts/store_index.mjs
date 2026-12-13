// store_index.mjs: store/index.json, the one list/signal/home index, built from store/CODE.json with the APP'S OWN engine (storestock.ts storeToStock, which runs
// clientidx.ts buildStock). No second engine: a list row and the stock page get their numbers from the same function, so they cannot differ.
// Offline, no network. Run from the repo root after scripts/store_build.py: node scripts/store_index.mjs [--root .] [--out store/index.json]
// Inputs read only: store/manifest.json, store/CODE.json (216), universe.json, data.json (the six: legacy signal fields copied unchanged).
// Determinism: no run clock in the file. The engine reads the clock to decide whether today's bar is final, so the clock is frozen at noon Cairo of the day AFTER the newest
// as_of (every stored bar is then a closed session).
import { build } from 'esbuild';
import fs from 'fs'; import path from 'path'; import os from 'os'; import { pathToFileURL } from 'url';
const arg = (k, d) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : d; };
const ROOT = path.resolve(arg('--root', '.')); const OUT = path.resolve(arg('--out', path.join(ROOT, 'store', 'index.json')));
const J = p => JSON.parse(fs.readFileSync(path.join(ROOT, p), 'utf8'));
const man = J('store/manifest.json');
const csRows = J('fairvalue/card_status.json').rows || {}; // valuation_clear is derived here, never hand-written: card_status stays the source of truth
const stampRows = J('store/price_stamps.json').rows || {}; // press-confirmed closes are derived here, never hand-written: price_stamps.json stays the source of truth
const csReleased = c => { const r = csRows[c]; return !!(r && (r.card_release === 'released' || r.status === 'release')); };
const maxAsOf = man.rows.filter(r => r.status !== 'none').map(r => r.as_of).sort().pop();
const next = new Date(maxAsOf + 'T00:00:00Z'); next.setUTCDate(next.getUTCDate() + 1); const FIX = new Date(next.toISOString().slice(0, 10) + 'T10:00:00Z').getTime(); // 12:00 Cairo
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'sidx-'));
fs.writeFileSync(path.join(tmp, 'entry.ts'), "export { storeToStock } from '" + path.join(ROOT, 'storestock.ts') + "';\n");
await build({ entryPoints: [path.join(tmp, 'entry.ts')], bundle: true, platform: 'node', format: 'esm', outfile: path.join(tmp, 'entry.mjs'), logLevel: 'error', nodePaths: [path.join(ROOT, 'node_modules')], absWorkingDir: ROOT,
  banner: { js: "import { createRequire as __cr } from 'module'; const require = __cr(import.meta.url);" } });
const RD = Date; globalThis.Date = class extends RD { constructor(...a) { if (a.length) super(...a); else super(FIX); } static now() { return FIX; } };
globalThis.window = globalThis.window || { addEventListener() {}, removeEventListener() {}, dispatchEvent() {}, location: { hash: '' } };
globalThis.localStorage = globalThis.localStorage || { getItem() { return null; }, setItem() {} };
const { storeToStock } = await import(pathToFileURL(path.join(tmp, 'entry.mjs')).href);
const U = J('universe.json'); const data = J('data.json'); const SIX = Object.keys(data.stocks);
const rows = {}, none = {};
for (const r of man.rows) {
  if (r.status === 'none') { none[r.code] = r.reason; continue; }
  const f = J('store/' + r.code + '.json'); const s = storeToStock(r.code, f.name || r.code, f);
  if (!s) throw new Error(r.code + ': store file refused by storeToStock');
  const b = f.bars; const n = b.length; const last = b[n - 1], prev = b[n - 2];
  const row = { code: r.code, name: f.name || r.code, status: f.status, source: f.source, as_of: f.as_of, date: s.date, close: s.close, prev_date: prev[0], prev_close: prev[4], chg: Math.round((last[4] / prev[4] - 1) * 1e4) / 100, vol: last[5], val: Math.round(last[4] * last[5] * 10) / 10,
    limits: f.limits || [], notes: f.notes || [], historyCount: f.historyCount, bars_count: n, jump: !!s.jump, short: !!s.short, indicators: null,
    // The series' price basis, carried from the store file: 'splits' on 121 of 216 series. It is not decoration - a reader counting
    // adjustments from the index finds zero when the field is missing and concludes the series are unadjusted, which is wrong. Keep it.
    adjustment: f.adjustment ?? null,
    spark: { d: b[Math.max(0, n - 30)][0], c: b.slice(-30).map(x => x[4]) } };
  if (f.status !== 'flagged') {
    row.indicators = { chg5: s.chg5, chg20: s.chg20, chg60: s.chg60, rsi: s.rsi, votes: s.votes, strength: s.plan.strength, strength_partial: !!s.strengthPartial, fire: s.fire, volx: s.volx, hi52: s.hi52, lo52: s.lo52, atr_pct: s.plan.atrpct, vol_not_measured: !!s.storeTvVolNotMeasured };
  } else row.jumps = f.jumps;
  if (csReleased(r.code)) row.valuation_clear = true; // a released code's valuation gates open even while its series stays flagged (chart/indicators unchanged)
  const st = stampRows[r.code];
  if (st && last[0] < st.date) { // the store predates the confirmed stamp: re-stamp so a regeneration never silently reverts the price
    row.close = st.close; row.date = st.date; row.as_of = st.date; row.prev_date = st.prev_date; row.prev_close = st.prev_close;
    row.chg = Math.round((st.close / st.prev_close - 1) * 1e4) / 100;
    if (!row.notes.includes(st.note)) row.notes = row.notes.concat([st.note]);
  } else if (st) { // the store holds the stamp date: it must confirm the stamp, never contradict it
    const sb = b.filter(x => x[0] === st.date)[0];
    if (sb && Math.abs(sb[4] - st.close) > 1e-9) throw new Error(r.code + ': stored close ' + sb[4] + ' on ' + st.date + ' contradicts the confirmed stamp ' + st.close + ' - reconcile the record, no silent revert');
  }
  if (SIX.includes(r.code)) { const d = data.stocks[r.code]; const bb = d.historyCount, sb = n; // the sessions data.json's signal was computed on, and what the store keeps
    const gap = bb !== sb; // say the session-count gap only when there is one (BONY: 333 in data.json, 333 in the store)
    row.six_signal = { score: d.score, base: d.base, bt: d.bt, buckets: d.buckets, date: d.date, label: 'إشارة قديمة', label_en: 'old signal',
      basis: gap ? 'الإشارة دي محسوبة على ' + bb + ' جلسة في data.json، والـ store فيه ' + sb + ' جلسة. عشان كده مش بنحسبها من الـ store.' : 'الإشارة دي محسوبة على ' + bb + ' جلسة في data.json، والـ store فيه نفس الـ ' + sb + ' جلسة. مصدرها لسه data.json.',
      basis_en: gap ? 'Computed on ' + bb + ' sessions in data.json; the store keeps ' + sb + '. It is not recomputed from the store.' : 'Computed on ' + bb + ' sessions in data.json; the store holds the same ' + sb + '. It still comes from data.json.',
      basis_bars: bb, store_bars: sb,
      retire: gap ? 'تتشال لما تاريخ السهم الكامل يبقى في الـ store وتتحسب الإشارة من نفس المصدر.' : 'تتشال لما تتحسب الإشارة من الـ store بدل data.json.',
      retire_en: gap ? 'Remove when the full history is in the store and the signal is computed from the same source.' : 'Remove when the signal is computed from the store instead of data.json.',
      source: 'data.json (mkdata.py), copied unchanged' }; }
  rows[r.code] = row;
}
const lists = {}; for (const k of ['egx30', 'egx70', 'others']) lists[k] = (U[k] || []).map(c => c.toUpperCase());
const out = { schema: 3, contract: 'store/index.json: one row per store code with bars, built from store/CODE.json by the app engine (storestock.ts storeToStock / clientidx.ts buildStock). indicators null for flagged. votes, strength and strength_partial are exactly what storeToStock returns (it drops the trend vote when the file limits say trend_vote_absent, and drops the volume vote on a non-final TradingView volume under 150% of the 20-bar average). six_signal is the old data.json signal, labelled as such. prev_date and prev_close are the store bar before the last one, the same pair chg is computed from, so a live snapshot can show the change of every store code.', as_of_max: maxAsOf, universe: man.universe, with_bars: Object.keys(rows).length,
  lists, none, rows };
fs.writeFileSync(OUT, JSON.stringify(out));
fs.rmSync(tmp, { recursive: true, force: true });
console.log(JSON.stringify({ rows: out.with_bars, none: Object.keys(none).length, as_of_max: maxAsOf, bytes: fs.statSync(OUT).size }));
