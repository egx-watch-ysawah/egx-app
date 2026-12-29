// Every card page must attribute the CLOSE to the source the store row says the close came from, and must not hand the
// close to a label that describes the history. Run from repo root: tsx test_provenance_source.mts
//
// WHY THIS EXISTS (main, 29 December 2026). On 29 December the IDRE card printed, two lines apart, «إقفال 28/12 · من
// TradingView» and «الإقفال والتاريخ من مصدر تاريخي لحد 26 نوفمبر 2026» about the same close: one page attributing one
// number to two sources. The cause was a display function that collapsed the combined source string "Starta Markets +
// TradingView" into a single dated label, so the close was handed to the old feed. 95 store rows carry that combined
// string and 92 of them end on 2026-12-28, so the same wrong clause was on 92 pages.
//
// The invariant, in the general form: after the word الإقفال, the first source label printed is the source the row names
// for its close. A row whose source is the combined string carries a TradingView bar appended after the old feed's last
// bar, so its close is TradingView; a row that names one source has that source for its close. This does not test the
// wording, only which source the sentence hands the close to, so a reworded line still has to pass it.
import fs from 'fs';
(globalThis as any).window = {};
const React: any = await import('react');
const R: any = await import('react-dom/server');
const S: any = await import('./srcline.tsx');

const TV = 'TradingView';
const HIST = 'مصدر تاريخي';
const COMBINED = /Starta Markets \+ TradingView/;

const ix = JSON.parse(fs.readFileSync('store/index.json', 'utf8'));
const rows: [string, any][] = Object.entries(ix.rows || {});

let bad = 0, checked = 0, combined = 0, unread = 0;
const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) bad++; };

const closeSourceOf = (source: any): string => {
  const s = String(source == null ? '' : source);
  if (COMBINED.test(s)) return TV;      // the appended bar is a TradingView bar
  if (/Starta/.test(s)) return HIST;    // a bar from the old feed
  return TV;                            // a TradingView row
};

const offenders: string[] = [];
const missingHistory: string[] = [];
for (const [code, row] of rows) {
  const source = row && row.source;
  if (!source) { unread++; continue; }
  checked++;
  const isCombined = COMBINED.test(String(source));
  if (isCombined) combined++;
  const text: string = R.renderToStaticMarkup(React.createElement(S.SrcClause, {
    source: 'https://example.invalid/source', sourceName: source, tvr: false, nohist: false,
  })).replace(/<[^>]+>/g, '');
  const i = text.indexOf('الإقفال');
  if (i < 0) { unread++; continue; }    // a page that prints no close clause at all is not a source claim
  const rest = text.slice(i);
  const pTv = rest.indexOf(TV), pHist = rest.indexOf(HIST);
  const first = pTv >= 0 && (pHist < 0 || pTv < pHist) ? TV : pHist >= 0 ? HIST : '';
  const want = closeSourceOf(source);
  if (first !== want) offenders.push(code + ' (' + (first || 'no label') + ' vs ' + want + ')');
  // a combined row must state the history's coverage as its own clause, not lose it
  if (isCombined && pHist < 0) missingHistory.push(code);
}

t('P1 every card page hands the close to the source the row names for the close', offenders.length === 0,
  offenders.length + ' of ' + checked + ' row(s) hand the close elsewhere: ' + offenders.slice(0, 12).join(', ') + (offenders.length > 12 ? ' …' : ''));
t('P2 a row whose source is the combined string still states the history coverage as its own clause', missingHistory.length === 0,
  missingHistory.length + ' row(s) drop the history label: ' + missingHistory.slice(0, 12).join(', '));
const ss = fs.readFileSync('screen_stock.tsx', 'utf8');
t('P3 the older stock screen hands its close to the same function, not to the history label',
  ss.includes('srcCloseAr(') && !/من <a href=\{s\.source\}[^]*?srcAr\(s\.sourceName\)/.test(ss));

console.log('cards checked ' + checked + ', combined source ' + combined + ', unread ' + unread + ', failing ' + (offenders.length + missingHistory.length));
process.exit(bad ? 1 : 0);
