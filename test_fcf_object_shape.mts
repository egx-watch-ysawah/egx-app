// The free-cash-flow row prints a figure or a named absence, never a currency label with nothing beside it.
//
// THE DEFECT THIS PINS (1 January 2027). ABUK's record carries fcf.value as an OBJECT - ocf, capex, build_note and the
// figure under .value - and the row required a number, so the live card printed «التدفق النقدي الحر جنيه» with no amount
// beside it. A unit is only printed beside a figure. Three cases: the object shape with a usable figure prints it; the
// object shape with no usable figure prints the named absence; and the plain number shape is unchanged.
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { CapitalReturns } from './ui2026/CapitalReturns';

let fails = 0;
const t = (name: string, ok: any, detail?: any) => { if (ok) console.log('PASS ' + name); else { fails++; console.log('FAIL ' + name + (detail !== undefined ? ' :: ' + JSON.stringify(detail).slice(0, 300) : '')); } };
const html = (rec: any) => renderToStaticMarkup(React.createElement(CapitalReturns, { code: rec.code, rec }));
// the closing pattern the row helper looked for does not exist on the absence case, whose row ends in a span rather
// than a chip: a helper that returned '' there made a passing row look like a missing one.
const row = (h: string) => { const i = h.indexOf('data-row="fcf"'); if (i < 0) return '';
  const j = h.indexOf('</div></div>', i); return h.slice(i, j < 0 ? Math.min(h.length, i + 700) : j + 12); };

// 1. the object shape, the one ABUK carries: ocf - capex = value, with capex negative (the cash that left)
const obj = { code: 'ABUK', period: '9M to 30 Sep 2026', unit: 'EGP',
  roce: { value: 37.64, operating_profit: 1, capital_employed: 1 },
  fcf: { value: { build_note: 'x', ocf: 8585937227, capex: -688664248, value: 7897272979 } } };
const h1 = html(obj); const r1 = row(h1);
t('an object-shaped fcf prints its figure', r1.indexOf('7,897,272,979') >= 0, r1.slice(0, 200));
t('and the unit sits beside the figure, not alone', /7,897,272,979\s*جنيه/.test(r1), r1.slice(0, 200));
t('the object-shaped figure is not refused', r1.indexOf('cr-refused-row') < 0, r1.slice(0, 120));

// 2. the object shape with no usable figure: a named absence, never a bare unit
const hollow = { code: 'X', period: '9M to 30 Sep 2026', unit: 'EGP',
  roce: { value: 1, operating_profit: 1, capital_employed: 1 },
  fcf: { value: { build_note: 'the page was unreadable' } } };
const h2 = html(hollow); const r2 = row(h2);
t('an object with no figure prints a named absence', r2.indexOf('السجل مابيحملش رقم التدفق الحر') >= 0, r2.slice(0, 240));
t('and prints no unit at all, bare or otherwise', r2.indexOf('جنيه') < 0, r2.slice(0, 240));

// 3. the plain number shape is unchanged
const plain = { code: 'ADCI', period: '9M to 30 Sep 2026', unit: 'EGP',
  roce: { value: 9.0, operating_profit: 86060838, capital_employed: 951769280 },
  fcf: { value: -91813773, ocf: -56583215, capex: 35230607 } };
const r3 = row(html(plain));
t('a numeric fcf still prints its figure', r3.indexOf('91,813,773') >= 0, r3.slice(0, 200));

console.log(fails ? '\n' + fails + ' FAILED' : '\nALL PASS');
process.exit(fails ? 1 : 0);
