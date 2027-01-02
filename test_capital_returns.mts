// The ROCE and FCF renderer, asserted on the markup it produces. Not a pixel check: this proves the numbers, the
// words, the units and the refusals reach the page, and that a refusal never becomes a dash or a zero.
//
// Run: npx tsx test_capital_returns.mts
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { CapitalReturns, periodEnd, periodAr, unitLabel, unitAr } from './ui2026/CapitalReturns';
import { PILOT_RECORDS } from './ui2026/Why';
// THE PILOT LIST IS A DECISION, NOT A FIXTURE (1 January 2027). This suite tests the drawer's mechanics, so its fixtures
// stand on the list while they run; the gate itself is asserted on its own, with a code that is not on it.
for (const c of ['ADCI', 'AMPI', 'ALCN', 'X', 'Z']) if (!PILOT_RECORDS.includes(c)) PILOT_RECORDS.push(c);

let fails = 0;
const t = (name: string, ok: any, detail?: any) => { if (ok) console.log('PASS ' + name); else { fails++; console.log('FAIL ' + name + (detail !== undefined ? ' :: ' + JSON.stringify(detail).slice(0, 300) : '')); } };

// the records are the reader's own, from batch2_data: ADCI has both limbs, AMPI is the negative case with the
// going-concern line, APSW is the refusal, and ORAS is the one code whose statements are in dollars.
const ADCI = {
  code: 'ADCI', basis: 'standalone', period: '9M to 30 Sep 2026 (FY ends 30 June)', unit: 'EGP',
  roce: { value: 9.0, prior: 9.3, operating_profit: 86060838, capital_employed: 951769280 },
  fcf: { value: -91813773, ocf: -56583215, capex: 35230607, prior: -401000 },
};
const AMPI = {
  code: 'AMPI', basis: 'standalone', period: '9M to 30 Sep 2026', unit: 'EGP', source: 'batch2_data/AMPI.json',
  // THE DRAWER MOUNTS ON THREE ANSWERS PER NUMBER (the arrow's own contract), and these two assertions are about the
  // drawer, so the fixture carries them: they were red on HEAD because the component they described was rendered by
  // nothing at all.
  why: { roce: { short: ['معناها (العائد): خسارة تشغيل على رأس مال مستخدم.', 'بتأثر (العائد): مفيش إيرادات.', 'مقارنة (العائد): -33.7٪ قبل.'] },
         fcf: { short: ['معناها (التدفق الحر): كاش التشغيل سالب.', 'بتأثر (التدفق الحر): إنفاق رأسمالي 1.99 مليون.', 'مقارنة (التدفق الحر): -2.47 مليون صافي.'] } },
  roce: { value: -33.4, prior: -33.7, operating_profit: -3877675, capital_employed: 11617440, line: '(خسائر) النشاط' },
  fcf: { value: -2471693, ocf: -477965, capex: 1993728, note: 'capital spending is 360,900 of property, plant and equipment plus 1,632,828 of intangibles' },
  warning: 'auditor\'s report carries a going-concern qualification: accumulated losses of 27,022,165 exceed half of share capital',
  warning_ar: 'تحفظ على استمرارية الشركة كمنشأة عاملة: خسائر متراكمة 27,022,165 جنيه تعدّت نصف رأس المال',
};
const APSW = {
  code: 'APSW', basis: 'standalone', period: '9M to 30 Sep 2026',
  roce: { refused: true, reason: 'the income statement prints no operating-profit line: sales, cost, gross loss, then investment and other income' },
  fcf: { pending: true },
};
// the same record with an Arabic reason, which is what the reader is adding: the refusal must print then
const APSW_AR = { ...APSW, roce: { ...APSW.roce, reason_ar: 'قائمة الدخل مش بنت طبع سطر ربح التشغيل: مبيعات، تكلفة، خسارة إجمالية، وبعدها إيراد استثمارات وإيرادات تانية' } };
const ORAS = {
  code: 'ORAS', basis: 'standalone', period: '9M to 30 Sep 2026', unit: 'US$ million', language: 'en',
  roce: { value: 12.5, prior: 11.9 },
  fcf: { value: 140.0, ocf: 320.0, capex: 180.0 },
};

const html = (rec: any) => renderToStaticMarkup(React.createElement(CapitalReturns, { code: rec.code, rec }));
// THE FIGURE'S OWN RUN, NOT THE WHOLE DOCUMENT (1 January 2027). The drawer now carries the statement's Latin wording of
// the unit - that is its job, it is what a reader checking the PDF needs - so an assertion that says "never as EGP"
// about the whole document is asserting the absence of a fact the card is right to print. The face's Arabic unit is
// asserted on the figure's own bdi.
const fcfFigure = (h: string) => {
  const row = h.split('data-row="fcf"')[1] || '';
  const m = row.match(/<bdi[^>]*>([^<]*)<\/bdi>/);
  return m ? m[1] : '';
};

// 1. a code with both limbs: the numbers, the prior chip, the period end date, the unit rule
const a = html(ADCI);
t('ADCI ROCE chip prints two decimals', a.includes('+9.00%'), a.slice(0, 200));
t('ADCI prior chip is the prior value', a.includes('قبل ') && a.includes('+9.30%'), a.slice(0, 200));
// the bidi defect seen on 28 December: the sign and the percent must stay on the digits inside an Arabic line
const mPrior = a.match(/قبل <bdi dir="ltr"[^>]*>([^<]+)<\/bdi>/);
t('the prior number is an isolated LTR run beside the Arabic word', !!mPrior && mPrior[1] === '+9.30%', a.match(/قبل.{0,120}/)?.[0]);
t('ADCI period end date on the face, in Arabic', a.includes('30 سبتمبر 2026'), a.slice(0, 400));
t('ADCI FCF chip prints the total', a.includes('-91,813,773'), a.slice(0, 400));
t('ADCI bar carries both segments', a.includes('data-seg="capex"') && a.includes('data-seg="ocf"'), a.slice(0, 600));
t('ADCI bar caption states the full length', a.includes('91,813,773'), a.slice(0, 600));
// A bare EGP is pounds and prints as جنيه (main, 28 December 2026): the chip used to read «-91,813,773» with no unit.
t('ADCI\'s chip carries its unit, in Arabic, never as EGP on the figure', fcfFigure(a).includes('جنيه') && !fcfFigure(a).includes('EGP'), fcfFigure(a));

// 2. the negative case: the bar reads correctly when the total is negative, zero at the right edge, capex left of ocf
const m = html(AMPI);
t('AMPI ROCE prints -33.40%', m.includes('-33.40%'), m.slice(0, 200));
t('AMPI ROCE is drawn as a chip and not as a bar', !m.includes('data-row="roce" data-bar'), '');
const segs = [...m.matchAll(/<span[^>]*data-seg="(capex|ocf)"[^>]*>/g)].map(x => [x[1], +(x[0].match(/flex:\s*0\s+0\s+([\d.]+)%/) || [0, '0'])[1]]);
t('AMPI segments are the operating outflow against zero, then capex, and they sum to 100', segs.length === 2 && segs[0][0] === 'ocf' && segs[1][0] === 'capex' && Math.abs(segs[0][1] + segs[1][1] - 100) < 0.02, segs);
// THE WIDTHS THE TRACK ACTUALLY DRAWS, not only the percentages computed in code: the two bases must cover the track
// exactly, so no segment can be drawn at a share its own figure does not give (main, 28 December 2026). The pixel
// measurement is scripts/measure_bar.py, run against the same markup in Chrome.
t('AMPI the two rendered widths cover the whole track', Math.abs(segs.reduce((a, x) => a + x[1], 0) - 100) < 0.02, segs);
t('AMPI capex is 80.66 percent of the bar and the operating outflow 19.34, within a rounding of the printed figures', segs.length === 2 && Math.abs(segs[1][1] - 80.66) < 0.05 && Math.abs(segs[0][1] - 19.34) < 0.05, segs);
// ADCI is the case with the smaller segment first, and the case whose record rounds by 49
const adciSegs = [...html(ADCI).matchAll(/<span[^>]*data-seg="(capex|ocf)"[^>]*>/g)].map(x => [x[1], +(x[0].match(/flex:\s*0\s+0\s+([\d.]+)%/) || [0, '0'])[1]]);
t('ADCI the operating segment is 61.63 percent against zero and capex 38.37', adciSegs.length === 2 && adciSegs[0][0] === 'ocf' && Math.abs(adciSegs[0][1] - 61.63) < 0.05 && Math.abs(adciSegs[1][1] - 38.37) < 0.05, adciSegs);
t('ADCI the two rendered widths cover the whole track', Math.abs(adciSegs.reduce((a, x) => a + x[1], 0) - 100) < 0.02, adciSegs);
// the zero end flips with the sign, and the face carries no sentence about the bar
t('zero sits on the left when the free cash flow is positive', html(ORAS).includes('data-zero="left"'), '');
t('zero sits on the right when it is negative', m.includes('data-zero="right"'), '');
const face = m.split('<details')[0];   // everything above the drawer is the face
t('the face carries no caption sentence about the bar', !face.includes('والطول كله') && !face.includes('والصافي') && !face.includes('التشغيل + الرأسمالي'), face.match(/cr-cap[^<]*/)?.[0]);
t('the face carries three captions - the period, the basis and the period end - and none of them is about the bar', (m.match(/cr-cap/g) || []).length === 3 && !m.includes('التشغيل + الرأسمالي'), (m.match(/cr-cap[^<]*/g) || []).slice(0, 3));
t('the explanation is in the drawer instead', m.includes('الشريط:') && m.includes('الشريط بيحط التشغيل'), m.slice(-500));
t('the zero end carries a short marker on the face', m.includes('cr-zero-lab') && m.includes('صفر'), '');
t('AMPI each segment carries its own number', m.includes('1,993,728') && m.includes('-477,965'), m.slice(0, 900));
t('AMPI the total is on the chip and in the caption', m.includes('-2,471,693') && m.includes('2,471,693'), '');
t('AMPI the going-concern line is on the card, in Arabic', m.includes('data-warning="1"') && m.includes('تحفظ على استمرارية'), m.slice(0, 300));
t('AMPI the English warning is not printed on the Arabic card', !m.includes('auditor&#x27;s report carries'), m.slice(0, 300));

// 3. a refusal is a decision: the reason in words, no number, no dash, no zero
const p = html(APSW);
t('an English-only reason renders nothing on the Arabic card', !p.includes('prints no operating-profit line'), p.slice(0, 300));
// main, 28 December 2026: a refused limb is never nothing. With no Arabic reason the face carries the sentence that
// says what is missing, and the English is still not printed.
t('a refusal with no Arabic reason still renders, with the sentence naming what is missing', p.includes('data-refused="1"') && p.includes('القوائم مش بتطبع سطر ربح التشغيل'), p.slice(0, 400));
const apswFcf = renderToStaticMarkup(React.createElement(CapitalReturns, { code: 'X', rec: { code: 'X', period: '9M to 30 Sep 2026', fcf: { refused: true, reason: 'cash-flow page not readable' } } }));
t('a refused FCF with no Arabic reason names the unread page', apswFcf.includes('صفحة التدفق النقدي مش مقروءة') && !apswFcf.includes('not readable'), apswFcf.slice(0, 300));
const par = html(APSW_AR);
t('an Arabic reason prints as a dashed refusal chip', par.includes('data-refused="1"') && par.includes('مش بنت طبع سطر ربح التشغيل'), par.slice(0, 300));
t('APSW prints no dash and no zero for the refused limb', !/\b0\b|—|-–/.test(p.replace(/[^\d\s.,%-]/g, ' ')) || !p.includes('cr-chip'), p.slice(0, 400));
t('APSW pending FCF says it is not read yet, and is not a zero', p.includes('data-pending="1"') && !p.includes('cr-chip'), p.slice(0, 400));

// 4. no unit conversion and no annualising: the dollar code says dollars, and 140.0 stays 140.0
const o = html(ORAS);
t('ORAS prints its unit on the face in Arabic', /<bdi dir="ltr"[^>]*>140 مليون دولار<\/bdi>/.test(o) || o.includes('مليون دولار'), o.slice(0, 400));
t('ORAS prints the value as the file carries it', o.includes('140'), o.slice(0, 300));
t('ORAS is not converted to pounds', !o.includes('EGP') && !o.includes('جنيه'), o.slice(0, 300));

// 4b. the unit is on the face whenever it is not plain pounds, and plain pounds stay unlabelled
const ALCN = { code: 'ALCN', period: '9M to 30 Sep 2026', unit: 'thousands EGP', roce: { value: 12.8, prior: 12.9 }, fcf: { value: 4306381, ocf: 5000000, capex: 693619 },
  source: 'batch2_data/ALCN.json',
  why: { roce: { short: ['معناها (العائد): ١٢٫٨٪.', 'بتأثر (العائد): ربح تشغيل.', 'مقارنة (العائد): ١٢٫٩٪ قبل.'] },
         fcf: { short: ['معناها (التدفق الحر): ٤٫٣ مليون.', 'بتأثر (التدفق الحر): صرف ٠٫٧ مليون.', 'مقارنة (التدفق الحر): ٥٫٠ مليون تشغيل.'] } } };
const al = html(ALCN);
t('a unit that is not plain pounds is printed beside the figure, in Arabic', al.includes('بالآلاف جنيه'), al.slice(0, 400));
t('the unit is inside the same isolated numeric run as the figure', /<bdi dir="ltr"[^>]*>4,306,381 بالآلاف جنيه<\/bdi>/.test(al), al.match(/<bdi[^>]*>4,306,381[^<]*/)?.[0]);
t('the drawer keeps the statement\'s own wording of the unit', al.includes('thousands EGP في القوائم'), al.slice(0, 600));
t('the Latin unit is not printed on the face', !/<bdi dir="ltr"[^>]*>[^<]*thousands EGP/.test(al), al.match(/<bdi[^>]*>[^<]*thousands[^<]*/)?.[0]);
// THE GATE ITSELF: a code that is not on the pilot list mounts nothing, even with three answers on its record.
const OFF_PILOT = { code: 'NOTONLIST', period: '9M to 30 Sep 2026', unit: 'EGP',
  why: { roce: { short: ['معناها (العائد): ١٢٪.', 'بتأثر (العائد): ربح.', 'مقارنة (العائد): ١١٪.'] } },
  roce: { value: 12, operating_profit: 12, capital_employed: 100 } };
t('a code off the pilot list mounts no arrow at all', !html(OFF_PILOT).includes('data-arrow'), html(OFF_PILOT).slice(0, 300));
// and the mount the unit line needs: a pilot card with a unit and no answers still opens a drawer.
const PILOT_NO_WHY = { code: 'ABUK', period: '9M to 30 Sep 2026', unit: 'thousands EGP', fcf: { value: 4306381, ocf: 5000000, capex: 693619 } };
t('a pilot card with no authored answers still opens a drawer carrying its unit', html(PILOT_NO_WHY).includes('thousands EGP في القوائم'), html(PILOT_NO_WHY).slice(0, 400));

t('unitAr writes the units in Arabic, a bare EGP included', unitAr('US$ million') === 'مليون دولار' && unitAr('thousands EGP') === 'بالآلاف جنيه' && unitAr('EGP') === 'جنيه' && unitAr('thousand EGP') === 'بالآلاف جنيه', [unitAr('US$ million'), unitAr('thousands EGP'), unitAr('EGP')]);
const EGP_ONLY = { code: 'X', period: '9M to 30 Sep 2026', unit: 'EGP', roce: { value: 5.0 }, fcf: { value: 1000, ocf: 1500, capex: 500 } };
t('plain EGP prints as جنيه on the figure, never as EGP there', fcfFigure(html(EGP_ONLY)).includes('جنيه') && !fcfFigure(html(EGP_ONLY)).includes('EGP'), fcfFigure(html(EGP_ONLY)));
t('a refusal about the unit says so, which is not the same refusal as a missing line', html({ code: 'X', period: '9M to 30 Sep 2026', fcf: { refused: true, unit_refused: true } }).includes('الوحدة في القوائم مش مقروءة'), '');
t('unitLabel reads plain EGP as جنيه and keeps everything else', unitLabel('EGP') === 'جنيه' && unitLabel('egp') === 'جنيه' && unitLabel('thousands EGP') === 'thousands EGP' && unitLabel(undefined) === '', [unitLabel('EGP'), unitLabel('thousands EGP')]);

// 4c. A NULL WITH A REASON AND NO FLAG IS PENDING (main, 28 December 2026). ETRS and EGSA both arrived from the
// reader as {value: null, reason_ar: '...'} with neither `refused` nor `pending` set. The chip printed an empty
// string, so the face showed a gap where a figure belongs and the reason was one click away in the drawer. Pending
// is what a null means here; a refusal stays a refusal, because that is the reader withdrawing a figure it had.
const rowOf = (h: string, k: string) => { const i = h.indexOf('data-row="' + k + '"'); return i < 0 ? '' : h.slice(i, i + 900); };
const ETRS = { code: 'ETRS', period: '9M to 30 Sep 2026', unit: 'EGP',
  roce: { value: 13.0, prior: null, operating_profit: 130, capital_employed: 1000, reason_ar: 'مفيش مقارنة لأن رأس المال المستخدم في ١ يناير ٢٠٢٥ مش موجود في القوائم' },
  fcf: { value: null, reason_ar: 'التدفق الحر لسه مش محسوب: صفحة التدفقات النقدية محتاجة قراءة بدقة أعلى' } };
const et = html(ETRS);
t('a null FCF with a reason and no flag draws pending', rowOf(et, 'fcf').includes('data-pending="1"'), rowOf(et, 'fcf'));
t('the pending row prints no number chip and no zero', !rowOf(et, 'fcf').includes('cr-chip') && !rowOf(et, 'fcf').includes('>0<'), rowOf(et, 'fcf'));
t('the pending face carries the record\'s own reason', rowOf(et, 'fcf').includes('محتاجة قراءة بدقة أعلى'), rowOf(et, 'fcf'));
t('a null with a reason is not drawn as a refusal', !rowOf(et, 'fcf').includes('data-refused="1"'), rowOf(et, 'fcf'));
t('the ROCE limb beside it still draws its chip', et.includes('+13.00%'), et.slice(0, 300));
// PUBLISH ONLY WHAT REPRODUCES (main, 28 December 2026): a value whose own inputs are not in the record is not a
// figure this page may print. The chip becomes a refusal carrying the reason, and the number appears nowhere.
const noWork = html({ code: 'X', period: '9M to 30 Sep 2026', unit: 'EGP', roce: { value: 12.8 }, fcf: { value: -91813773 } });
t('a ROCE value with no recorded inputs draws a refusal, not a chip', rowOf(noWork, 'roce').includes('data-refused="1"') && !rowOf(noWork, 'roce').includes('+12.80%'), rowOf(noWork, 'roce'));
t('the refusal names what is missing', rowOf(noWork, 'roce').includes('مدخلات حسابه'), rowOf(noWork, 'roce'));
t('an FCF value with no recorded inputs draws a refusal, not a chip', rowOf(noWork, 'fcf').includes('data-refused="1"') && !rowOf(noWork, 'fcf').includes('-91'), rowOf(noWork, 'fcf'));
const badWork = html({ code: 'Y', period: '9M to 30 Sep 2026', unit: 'EGP', roce: { value: 12.8, operating_profit: 100, capital_employed: 1000 }, fcf: { value: 500, ocf: 900, capex: 100 } });
t('a value whose inputs do not reproduce is refused too', rowOf(badWork, 'roce').includes('data-refused="1"') && rowOf(badWork, 'fcf').includes('data-refused="1"'), rowOf(badWork, 'roce'));
const goodWork = html({ code: 'Z', period: '9M to 30 Sep 2026', unit: 'EGP', roce: { value: 12.8, operating_profit: 128, capital_employed: 1000 }, fcf: { value: 800, ocf: 900, capex: 100 } });
t('a value whose inputs reproduce still draws its chip', goodWork.includes('+12.80%') && rowOf(goodWork, 'roce').includes('cr-chip'), rowOf(goodWork, 'roce'));
t('an explicit refusal still draws the refusal, with its reason', rowOf(apswFcf, 'fcf').includes('data-refused="1"') && !rowOf(apswFcf, 'fcf').includes('data-pending="1"'), rowOf(apswFcf, 'fcf'));
t('an explicit pending flag still draws pending', rowOf(p, 'fcf').includes('data-pending="1"'), rowOf(p, 'fcf'));
t('a numeric FCF still draws its chip', rowOf(a, 'fcf').includes('cr-chip') && !rowOf(a, 'fcf').includes('data-pending="1"'), rowOf(a, 'fcf'));

// 5. nothing to draw means nothing drawn
t('an empty record draws nothing', renderToStaticMarkup(React.createElement(CapitalReturns, { code: 'X', rec: null })) === '', '');
t('a record with no limbs draws nothing', renderToStaticMarkup(React.createElement(CapitalReturns, { code: 'X', rec: { unit: 'EGP' } })) === '', '');

// 6. the period end date is read out of the period string, not guessed
t('periodEnd reads the date out of the period string and writes it in Arabic', periodEnd('9M to 30 Sep 2026 (FY ends 30 June)') === '30 سبتمبر 2026', periodEnd('9M to 30 Sep 2026 (FY ends 30 June)'));
// the header is Arabic too: the period string is read into Arabic, and period_ar wins when the reader supplies it
t('periodAr turns the record period into Arabic, with no English left', periodAr('9M to 30 Sep 2026 (FY ends 30 June)') === '9 شهور منتهية 30 سبتمبر 2026 (السنة المالية تنتهي 30 يونيو)', periodAr('9M to 30 Sep 2026 (FY ends 30 June)'));
t('periodAr prefers the record\'s own Arabic period', periodAr('9M to 30 Sep 2026', '9 شهور منتهية 30 سبتمبر 2026') === '9 شهور منتهية 30 سبتمبر 2026', periodAr('9M to 30 Sep 2026', '9 شهور منتهية 30 سبتمبر 2026'));
t('the rendered card carries no English month or period token', !/\b(Sep|June|FY|9M)\b/.test(a) && !/\b(Sep|June|FY|9M)\b/.test(m), (a + m).match(/\b(Sep|June|FY|9M)\b/)?.[0]);

// THE CARD MUST CALL IT, NOT JUST THE COMPONENT (main, 28 December 2026). Every case above mounts CapitalReturns
// directly, and that is exactly why 60 of 60 records rendered nothing on the served page: PBCard returns Final6 early
// for every card that carries a headline, and the hook sat below that return. These cases render the CARD.
const { Final6 } = await import('./ui2026/DecisionCard');
const fs = await import('node:fs');
const CARD_ADCI = { code: 'ADCI', headline_ar: 'السعر 209.30 جنيه، والقيمة الدفترية 75.1 جنيه', lines_ar: ['سطر أول'],
  price: 209.3, price_date: '2026-12-27', as_of: '2026-12-27', confidence_ar: 'ثقة ضعيفة', method_ar: 'مكرر الربحية',
  range: { low: 180, base: 209, high: 240 }, peers: [] };
const REC_ADCI = { code: 'ADCI', unit: 'EGP', period: '9M to 30 Sep 2026', basis: 'standalone',
  roce: { value: 9.0, prior: 9.3 }, fcf: { value: -91813773, ocf: -56583215, capex: 35230607 } };
const _card = (rec: any) => renderToStaticMarkup(React.createElement(Final6 as any,
  { d: CARD_ADCI, price: 209.3, pdt: '2026-12-27', capRec: rec, style: null, head: null, foot: null }));
const _with = _card(REC_ADCI), _without = _card(null);
const REC_ETRS = { code: 'ETRS', unit: 'EGP', period: '9M to 30 Sep 2026',
  roce: { value: 13.0, prior: null }, fcf: { value: null, reason_ar: 'التدفق الحر لسه مش محسوب' } };
const _etrsCard = _card(REC_ETRS);
t('the card renders a null-with-a-reason FCF as pending, not as a blank', rowOf(_etrsCard, 'fcf').includes('data-pending="1"') && !rowOf(_etrsCard, 'fcf').includes('cr-chip'), rowOf(_etrsCard, 'fcf'));
t('a card carrying a record renders the capital block', _with.includes('data-capital-returns') && _with.includes('cr-chip'), _with.slice(0, 300));
// THE HEADLINE IS NOT WHAT THE CASE ABOVE VARIES (main, 2 January 2027). Publisher 4 emptied CARD_ADCI.headline_ar and
// the suite stayed green, so that case discriminates on the record, not on the headline - its old name claimed a
// comparison it never made, which is the same fault as a commit title that does not match its code. This pair varies the
// headline and nothing else, and states the answer rather than assuming it: the block renders either way, because a
// block that vanished with a field a card may not carry would be a block drawn by luck.
const CARD_NO_HEAD = { ...CARD_ADCI, headline_ar: '' };
const _noHead = renderToStaticMarkup(React.createElement(Final6 as any,
  { d: CARD_NO_HEAD, price: 209.3, pdt: '2026-12-27', capRec: REC_ADCI, style: null, head: null, foot: null }));
t('the capital block renders whether or not the card carries a headline',
  _with.includes('data-capital-returns') && _noHead.includes('data-capital-returns'),
  { withHeadline: _with.includes('data-capital-returns'), withoutHeadline: _noHead.includes('data-capital-returns') });
t('a card with no record still draws nothing - no element, no empty chip', !_without.includes('data-capital-returns') && !_without.includes('cr-chip'));
// THE REFACTOR GUARD: the hook has to stay above every early return in PBCard, or the block disappears again and every
// other case in this file still passes.
const _src = fs.readFileSync('ui2026/DecisionCard.tsx', 'utf8');
const _pb = _src.slice(_src.indexOf('function PBCard('));
const _hook = _pb.indexOf('useCapitalReturns(');
const _ret = _pb.search(/\n\s*(if \([^\n]*\) )?return /);
t('the hook is called before the first return in PBCard', _hook > 0 && (_ret < 0 || _hook < _ret), { hook: _hook, firstReturn: _ret });

// THE CAPTION'S PLACEMENT, NOT ONLY ITS TEXT (1 January 2027). The three-caption check above reads the words and
// says green while the caption sits at the wrong edge of every card in the app: .cr-cap carried text-align: left
// inside an rtl page, so the sentence started at the far left under a row label pinned to the far right. A check
// that confirms a thing's content and not its placement leaves the placement unguarded. This reads the rule and
// asserts it agrees with the direction rather than naming an edge - the same answer the paragraphs around it give.
{
  const css = fs.readFileSync('style.css', 'utf8');
  const body = (sel: string) => { const i = css.indexOf(sel + ' {'); if (i < 0) return null; const j = css.indexOf('}', i); return j < 0 ? null : css.slice(i, j); };
  const align = (sel: string) => { const b = body(sel); const m = b && b.match(/text-align\s*:\s*([a-z-]+)/); return m ? m[1] : null; };
  const capAlign = align('.cr-cap');
  t('the caption rule states an alignment at all', capAlign !== null, { capAlign });
  t('the caption aligns to the direction, not to a physical edge', capAlign === 'start' || capAlign === 'end', { capAlign });
  t('the caption does not name an edge inside an rtl page', capAlign !== 'left' && capAlign !== 'right', { capAlign });
  const refusedAlign = align('.cr-refused');
  t('the caption and the refusal paragraph agree about which edge', (refusedAlign === null || refusedAlign === 'start') && capAlign === 'start', { capAlign, refusedAlign });
  const html = fs.readFileSync('index.html', 'utf8');
  t('the page is rtl, so start means the right edge', /<html[^>]*dir="rtl"/.test(html), html.slice(0, 60));
}

// ONE WORD BESIDE THE RATIO (main, 2 January 2027). A ratio on average capital employed and a ratio on closing capital
// employed print identically, so a reader comparing two cards compares bases without knowing. The card names the basis
// in one word when the record states it, and stays silent when it does not - an invented label is worse than silence.
{
  const withAvg = { ...ADCI, roce: { ...ADCI.roce, basis_of_base: 'average capital employed: comparative is the opening' } };
  const withClose = { ...ADCI, roce: { ...ADCI.roce, basis_of_base: 'closing capital employed as printed' } };
  const none = { ...ADCI, roce: { ...ADCI.roce } };
  const m = (r: any) => renderToStaticMarkup(React.createElement(CapitalReturns, { rec: r, code: 'ADCI' } as any));
  t('a record on an average base says متوسط beside the ratio', m(withAvg).includes('data-basis-of-base="متوسط"'), m(withAvg).match(/data-basis-of-base="[^"]*"/g));
  t('a record on a closing base says ختامي', m(withClose).includes('data-basis-of-base="ختامي"'), m(withClose).match(/data-basis-of-base="[^"]*"/g));
  t('a record that names no basis prints no word at all', !m(none).includes('data-basis-of-base'), m(none).match(/data-basis-of-base="[^"]*"/g));
}

// A NUMBER IN THE LABEL'S FIELD IS NOT A NUMBER (2 January 2027). ALCN carried base: "total assets less current
// liabilities" - words where the denominator belongs - while the figure sat in capital_employed, and nothing noticed
// because a limb with a numerator and a string base satisfies every check that asks whether the working is there. The
// check asks for the shape: a limb that carries its working carries it as numbers.
{
  const cr2 = JSON.parse(fs.readFileSync('fairvalue/capital_returns.json', 'utf8'));
  const wrong = Object.entries<any>(cr2).filter(([, r]) => {
    if (!r || typeof r !== 'object') return false;
    return ['roce', 'roe'].some(k => { const L = r[k]; return L && typeof L === 'object' && typeof L.numerator === 'number' && L.base !== undefined && typeof L.base !== 'number'; });
  }).map(([c]) => c);
  t('a limb that carries a numerator carries its base as a number, not as a label', wrong.length === 0, wrong);
}

console.log(fails ? 'FAILURES: ' + fails : 'ALL PASS');
process.exit(fails ? 1 : 0);
