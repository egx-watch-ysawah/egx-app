// The capital-returns face must not assert a comparison it does not have, and its bar must show where one segment ends.
// Run from repo root: tsx test_capital_returns_face.mts
//
// WHY (main, 29 December 2026, from a pixel read of the live site). ADCI's ROCE row printed «الفترة المقارنة: 30 سبتمبر
// 2026» with prior null: the sentence said a comparison existed and then named the current period as its own comparison.
// A reader has no way to tell it is absent. Separately the bar drew two segments in two shades of the same red (#7c2f2b
// against #c0392f) and they read as one block, so the two numbers underneath had nothing to attach to.
import fs from 'fs';
(globalThis as any).window = {};
const React: any = await import('react');
const R: any = await import('react-dom/server');
const C: any = await import('./ui2026/CapitalReturns.tsx');

let bad = 0;
const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) bad++; };
const text = (rec: any) => R.renderToStaticMarkup(React.createElement(C.CapitalReturns, { code: 'TEST', rec })).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');

// a record whose own arithmetic reproduces, so the figures print rather than refuse
const base = { name: 'TEST', period: '9M to 30 Sep 2026', unit: 'EGP', verdict: 'متدخلش',
  roce: { value: 5.88, prior: null, numerator: 5880000, base: 100000000 },
  fcf: { value: -91813822, ocf: -56583215, capex: 35230607 } };

const adci = text({ ...base, prior_off_face: true });
t('C1 a record with no prior and prior_off_face states the absence itself',
  adci.includes('مفيش رقم قبل معروض، فمفيش مقارنة'), adci.slice(0, 240));
t('C2 and never calls the current period a comparison', !adci.includes('الفترة المقارنة'), adci.slice(0, 240));
// C3 CHANGED ON PURPOSE (main, 2 January 2027): the caption prints the whole period where the record can build it,
// so a reader knows a three-month figure from a nine-month one. This fixture's period is «9M to 30 Sep 2026», and the
// end date alone read as any length at all. (ADCI on the live site is a three-month interim and prints «٣ شهور».)
t('C3 it still states the period the figure is for, and now says which period', adci.includes('الفترة: 9 شهور منتهية 30 سبتمبر 2026'), adci.slice(0, 200));

const noprior = text({ ...base });
t('C4 a record with no prior at all says there is no prior recorded, and no comparison',
  noprior.includes('مفيش رقم قبل مسجل، فمفيش مقارنة') && !noprior.includes('الفترة المقارنة'), noprior.slice(0, 240));
t('C7 neither sentence explains itself with a source the reader cannot see', !adci.includes('بحسب السجل') && !noprior.includes('في السجل'));

// THE CHIP IS SHORT BECAUSE A CHIP HAS TO BE, AND THE DRAWER CARRIES THE FACT (main, 1 January 2027): «قوائم واحدة» says
// the state and cannot say why, so a reader who opens it must learn that the filing names no perimeter anywhere - cover,
// balance sheet, cash flow, auditor's report - and that this is a property of the document, not a gap in our record.
const single = text({ ...base, basis: 'single set' });
t('S1 a single-set record opens a drawer under the basis line',
  single.includes('الملف فيه مجموعة واحدة من القوائم') && single.includes('مش نقص في سجلنا'), single.slice(0, 200));
t('S2 and the chip itself stays the short word', single.includes('الأساس: قوائم واحدة.'), single.slice(0, 200));
t('S3 a consolidated record does not open that drawer',
  !text({ ...base, basis: 'consolidated' }).includes('الملف فيه مجموعة واحدة من القوائم'));
t('S4 and neither does a record with no basis',
  !text({ ...base }).includes('الملف فيه مجموعة واحدة من القوائم'));
const htmlSingle = R.renderToStaticMarkup(React.createElement(C.CapitalReturns, { code: 'TEST', rec: { ...base, basis: 'single set' } }));
t('S5 the drawer is the same details/summary the card already uses, with its own data marker',
  /<details[^>]*data-arrow="basis"/.test(htmlSingle) && /data-drawer-basis="1"/.test(htmlSingle), htmlSingle.slice(-400));

const withprior = text({ ...base, roce: { value: 5.88, prior: 4.2, numerator: 5880000, base: 100000000 } });
t('C5 a record that carries a prior prints the prior chip', withprior.includes('قبل') && withprior.includes('4.20%'), withprior.slice(0, 200));
t('C6 and does not print a comparison sentence beside it either', !withprior.includes('الفترة المقارنة'));

// the bar: two segments, each with its own number, and a visible boundary between them
const html = R.renderToStaticMarkup(React.createElement(C.CapitalReturns, { code: 'TEST', rec: base }));
t('B1 the bar draws two segments', (html.match(/data-seg=/g) || []).length === 2, (html.match(/data-seg="\w+"/g) || []).join(','));
t('B2 each segment keeps its own number underneath', (html.match(/class="cr-seg-nums"/g) || []).length === 1 && html.includes('56,583,215') && html.includes('35,230,607'));
t('B3 zero is marked at the end the net grows away from', html.includes('data-zero="right"') && html.includes('صفر'));
const css = fs.readFileSync('style.css', 'utf8');
t('B4 the boundary between two segments is drawn, so the numbers have something to attach to',
  /\.cr-seg \+ \.cr-seg\s*\{[^}]*box-shadow/.test(css));
t('B5 and it is drawn without changing what either colour means',
  /\.cr-seg-capex\s*\{[^}]*#7c2f2b/.test(css) && /\.cr-seg-ocf\s*\{[^}]*#c0392f/.test(css));

console.log('capital returns face: ' + (bad ? bad + ' assertion(s) failed' : 'all assertions pass'));
process.exit(bad ? 1 : 0);
