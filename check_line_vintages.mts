// Sweep: does any card line print two multiples where one reproduces at the store close and the other does not?
// That is ABUK's shape - «يعني السعر حوالي 7.5 مرة الربح. من غير الشيل الرقم 11.66 جنيه والسعر حوالي 5.9 مرة» where
// 70.15 / 9.35 = 7.50 is current and 70.15 / 11.66 = 6.02 while 5.9 is the 23 December close. The release gate
// checks one figure per sentence (the MEPA rule), so a second multiple on the same line is not read by anything.
// Read-only. Run: npx tsx check_line_vintages.mts [CODES...]
import fs from 'fs';
(globalThis as any).window = {};
const M: any = await import('./multiples.ts');
const J = (p: string) => JSON.parse(fs.readFileSync(p, 'utf8'));
const si = J('store/index.json').rows, inp = J('fairvalue/ui_inputs.json').rows;
const cards = fs.readdirSync('studies_rest/studies_rest/pb').filter(f => f.endsWith('.json')).map(f => f.slice(0, -5));
const only = process.argv.slice(2).filter(a => !a.startsWith('--'));
let lines = 0, multi = 0, mixed = 0;
for (const code of cards) {
  if (only.length && !only.includes(code)) continue;
  const close = si[code] && si[code].close;
  if (!(close > 0)) continue;
  const row = inp[code] || {};
  const bases = { eps: row.eps_base ?? null, bvps: row.bvps_base ?? null };
  const pb = J('studies_rest/studies_rest/pb/' + code + '.json');
  // THE LINE IS THE UNIT, not the sentence: ABUK prints «… حوالي 7.5 مرة الربح. من غير الشيل … حوالي 5.9 مرة» as two
  // sentences of one line, and a reader sees them as one claim about one card.
  for (const t of [String(pb.headline_ar || ''), ...(pb.lines_ar || [])]) {
    {
      const s = String(t);
      let figs: any[] = []; try { figs = M.ratioFigures(s, bases); } catch (e) { continue; }
      const seen = new Set<string>(); const uniq: any[] = [];
      for (const g of figs) { const k = g.val + '@' + g.base; if (!seen.has(k)) { seen.add(k); uniq.push(g); } }
      if (!uniq.length) continue;
      lines++;
      if (uniq.length < 2) continue;
      multi++;
      const res = uniq.filter(g => g.val > 0 && g.base > 0).map(g => {
        const dec = (String(g.val).split('.')[1] || '').length;
        const exp = +(close / g.base).toFixed(dec);
        return { val: g.val, base: g.base, exp, ok: exp === +g.val };
      });
      if (res.length > 1 && res.some(r => r.ok) && res.some(r => !r.ok)) {
        mixed++;
        console.log('MIXED ' + code + ' ' + res.map(r => r.val + ' (close gives ' + r.exp + (r.ok ? ' ok' : ' STALE') + ')').join(' , ') + ' :: ' + s.slice(0, 150));
      }
    }
  }
}
console.log('SUMMARY ratio lines=' + lines + ' with two or more figures=' + multi + ' mixed vintage=' + mixed);
