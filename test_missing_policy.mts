// A policy is not a missing item. The missing list on the summary tab says what we do not
// have; on 21 pages it also said what we choose not to do («ما بننقلش أرقام جهات تانية في
// الصفحة»), which reads as a gap in the stock rather than a decision of ours. That sentence
// belongs in external_coverage_line_ar, where the coverage card reads it.
//
// The check is a fixed list of the phrasings we have actually pasted into missing_ar, not a
// rule about sentences whose subject is what we do: a linguistic heuristic will one day fire
// on a real absence, someone will switch it off to get a build out, and the guard is gone.
// The list grows when a new phrasing is found, and every entry is a sentence that cannot be
// an absence because it describes our own behaviour.
import fs from 'fs';

const PHRASINGS = [
  'ما بننقلش أرقام جهات تانية في الصفحة',
];
const norm = (s) => String(s || '').replace(/[\u064B-\u0652]/g, '').replace(/\s+/g, ' ').trim();
let bad = 0, n = 0;
const t = (m, c) => { n++; console.log((c ? 'PASS ' : 'FAIL ') + m); if (!c) bad++; };

const dir = 'studies_rest/studies_rest/pages';
const files = fs.readdirSync(dir).filter(f => f.endsWith('.json') && f !== 'index.json');
const hits = [];
let checked = 0;
for (const f of files) {
  let page;
  try { page = JSON.parse(fs.readFileSync(dir + '/' + f, 'utf8')); } catch { continue; }
  const stocks = (page && page.stocks) || {};
  for (const code of Object.keys(stocks)) {
    const miss = norm(stocks[code] && stocks[code].missing_ar);
    if (!miss) continue;
    checked++;
    const found = PHRASINGS.filter(p => miss.indexOf(norm(p)) >= 0);
    if (found.length) hits.push(code + ' (' + found.join(' / ') + ')');
  }
}
t('no missing list states a policy instead of an absence (' + hits.length + ': ' + hits.slice(0, 6).join(', ') + ')', hits.length === 0);
console.log('note: missing lists read: ' + checked + ' of ' + files.length + ' page files');
console.log(bad ? 'FAILED ' + bad + ' of ' + n : 'OK ' + n + ' checks');
process.exit(bad ? 1 : 0);
