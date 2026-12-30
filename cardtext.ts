// A MULTIPLE PRINTED BESIDE ITS OWN OPERANDS IS COMPUTED FROM THEM, NOT TYPED (main, 28 December 2026).
// GRCA's card read «السعر 30.43 ... بيساوي حوالي 3.97 مرة القيمة الدفترية 7.74» after its base moved from 7.665
// to 7.74: the base was corrected, the ratio was not, and the sentence then disproved itself (30.43 / 7.74 =
// 3.93). A hardcoded ratio in a sentence about two numbers it also prints is the same fault as a freshness string
// typed by hand - a value that describes a computation without being one. Where a line prints the price, the
// multiple and the book, the multiple is recomputed here at render, so it cannot disagree with the words beside it.
const NUM = '([\\d.,]+)';
const RE = new RegExp(
  '(السعر\\s+)' + NUM + '([^.]{0,80}?)(بيساوي|يعني|يساوي)(\\s*حوالي\\s*)?' + NUM +
  '(\\s*مرة\\s*)(القيمة\\s+الدفترية|قيمته\\s+الدفترية|قيمتها\\s+الدفترية|الدفترية)(\\s+(?:على\\s+)?(?:دفترية\\s+)?)' + NUM
);
const num = (x: string): number => { const v = parseFloat(String(x).replace(/,/g, '').replace(/\.$/, '')); return Number.isFinite(v) ? v : NaN; };
const dp = (x: string): number => { const m = /\.(\d+)/.exec(String(x)); return m ? m[1].length : 0; };

export function fixBookRatio(line: string): string {
  const s = String(line || '');
  const m = RE.exec(s);
  if (!m) return s;
  const price = num(m[2]), ratio = num(m[6]), book = num(m[10]);
  if (!(price > 0) || !(book > 0) || !Number.isFinite(ratio)) return s;
  // the printed precision of the multiple is what the line already claims; never invent more
  const places = Math.max(dp(m[6]), 2);
  const calc = Number((price / book).toFixed(places));
  if (!Number.isFinite(calc) || Math.abs(calc - ratio) < Math.pow(10, -places) / 2) return s;
  return s.slice(0, m.index) + m[1] + m[2] + m[3] + m[4] + (m[5] || '') + String(calc.toFixed(places)) +
    m[7] + m[8] + m[9] + m[10] + s.slice(m.index + m[0].length);
}
