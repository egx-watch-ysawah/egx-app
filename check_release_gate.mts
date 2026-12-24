// Release gate: before a code is released, its card must carry no catalogued ratio that is stale at the store close (R1),
// and (R2) every sentence that prints a multiple must also print the price it was computed at. Run from the repo root:
//   npx tsx check_release_gate.mts ARAB DGTZ ...      exit 1 if any code fails, quoting the sentence.
import fs from 'fs';
(globalThis as any).window = {};
const M: any = await import('./multiples.ts');
const J = (p: string) => JSON.parse(fs.readFileSync(p, 'utf8'));
const si = J('store/index.json').rows, inp = J('fairvalue/ui_inputs.json').rows;
const codes = process.argv.slice(2);
let bad = 0;
for (const code of codes) {
  const f = 'studies_rest/studies_rest/pb/' + code + '.json';
  if (!fs.existsSync(f)) { console.log('SKIP ' + code + ' no card'); continue; }
  const stored = J(f); const sr = si[code]; const row = inp[code];
  const close = sr && sr.close;
  // the card a reader gets: repriced where the code is piloted, the stored file everywhere else
  const m = M.multipleOf(row, sr);
  let pb = stored;
  if (m && (M.MULT_PILOT as string[]).includes(code)) { try { pb = M.repricePb(stored, m, row && row.bvps_base != null ? row.bvps_base : null).card; } catch (e) {} }
  const bases = { eps: row && row.eps_base != null ? row.eps_base : null, bvps: row && row.bvps_base != null ? row.bvps_base : null };
  let stale = 0, noPrice = 0, unread = 0;
  for (const t of [String(pb.headline_ar || ''), ...(pb.lines_ar || [])]) {
    for (const s of String(t).split(/(?<=\.)\s+/)) {
      let figs: any[] = []; try { figs = M.ratioFigures(s, bases); } catch (e) {}
      if (!figs.length) {
        // R3: a sentence that prints a multiple the catalogue cannot parse is not a pass, it is unread. GRCA's
        // «السعر 30.43 بيساوي حوالي 3.97 مرة قيمته الدفترية» passes R1 today only because nothing parses it.
        if (/\d+(\.\d+)? مرة/.test(s) && /السعر\s+\d|قيمته الدفترية|الدفترية للسهم|ربح السنة|ربح سهم/.test(s)) { unread++; console.log('  R3 ' + code + ' prints a multiple the catalogue cannot parse: ' + s.slice(0, 115)); }
        continue;
      }
      if (!/السعر\s+\d|إقفال\s+\d/.test(s)) { noPrice++; console.log('  R2 ' + code + ' prints a multiple without the price: ' + s.slice(0, 120)); }
      for (const g of figs) {
        if (!(g.val > 0) || !(g.base > 0) || !(close > 0)) continue;
        const dec = (String(g.val).split('.')[1] || '').length;
        const exp = +(close / g.base).toFixed(dec);
        if (exp !== +g.val) { stale++; console.log('  R1 ' + code + ' prints ' + g.val + ' where the close gives ' + exp + ': ' + s.slice(0, 120)); }
      }
    }
  }
  if (stale || noPrice || unread) { bad++; console.log('FAIL ' + code + ' stale=' + stale + ' noPrice=' + noPrice + ' unread=' + unread); }
  else console.log('PASS ' + code);
}
process.exit(bad ? 1 : 0);
