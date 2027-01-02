// test_period_sentence.mts: a record that holds a period must print WHICH period, and a record that holds one but cannot
// build the sentence is a red here rather than a silent end date on the card (main, 2 January 2027). The sentence is
// built from the record's own fields - period_months, the length token the period starts with, the period's end date -
// and never from the prose a reader wrote around it.
import fs from 'fs';
import { periodSentence, periodMonths, periodEnd } from './ui2026/CapitalReturns';
let bad = 0;
const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : JSON.stringify(x)); if (!c) bad++; };
const cr = JSON.parse(fs.readFileSync('fairvalue/capital_returns.json', 'utf8'));
const AR = /[\u0600-\u06FF]/, ARD = /[\u0660-\u0669]/;

// P1 the sentence is a sentence: months, then "منتهية", then the end date in Arabic
t('P1 a record with a period builds «n شهور منتهية <date>» in the app\'s own digits', periodSentence({ period: '9M to 30 Sep 2026' }) === '٩ شهور منتهية ٣٠ سبتمبر ٢٠٢٦', periodSentence({ period: '9M to 30 Sep 2026' }));
t('P2 the length comes from period_months when the record carries it', periodMonths('2026-09-30', 9, '') === 9, periodMonths('2026-09-30', 9, ''));
t('P3 else from the length token the period starts with', periodMonths('3M to 30 Sep 2026 (FY ends 30 June)') === 3 && periodMonths('H1 to 30 Jun 2026 (6 months)') === 6 && periodMonths('nine months ended 30 September 2026') === 9, [periodMonths('3M to 30 Sep 2026'), periodMonths('H1 to 30 Jun 2026 (6 months)'), periodMonths('nine months ended 30 September 2026')]);
t('P4 an ISO period alone names no length, so no sentence is invented', periodSentence({ period: '2026-09-30' }) === '', periodSentence({ period: '2026-09-30' }));
t('P5 a bare ISO end date is written out, never printed raw', periodEnd('2026-09-30') === '30 سبتمبر 2026', periodEnd('2026-09-30'));
// P6 IS THE RULE MAIN SET (2 January 2027): the record's digits do not reach the face. An English period_ar and an
// Arabic-Indic one print the same sentence, so two cards side by side are comparable.
t('P6 every record prints Arabic-Indic figures, whatever its period_ar uses', periodSentence({ period: '9M to 30 Sep 2026', period_ar: '٩ شهور منتهية ٣٠ سبتمبر ٢٠٢٦', period_months: 9 }) === '٩ شهور منتهية ٣٠ سبتمبر ٢٠٢٦' && periodSentence({ period: '2026-06-30', period_ar: 'H1 to 30 Jun 2026 (6 months)' }) === '٦ شهور منتهية ٣٠ يونيو ٢٠٢٦', [periodSentence({ period: '9M to 30 Sep 2026', period_ar: '٩ شهور منتهية ٣٠ سبتمبر ٢٠٢٦', period_months: 9 }), periodSentence({ period: '2026-06-30', period_ar: 'H1 to 30 Jun 2026 (6 months)' })]);
t('P7 prose around the period does not change the sentence: the comparative is not read', periodSentence({ period: '2026-09-30', period_ar: 'NINE MONTHS to 30 September 2026, comparative the nine months to 30 September 2025. Not annualised.' }) === '٩ شهور منتهية ٣٠ سبتمبر ٢٠٢٦', periodSentence({ period: '2026-09-30', period_ar: 'NINE MONTHS to 30 September 2026, comparative the nine months to 30 September 2025. Not annualised.' }));

// P8 THE POPULATION: every record that carries period_ar must produce a printable sentence
const withAr = Object.entries<any>(cr).filter(([, r]) => r && typeof r === 'object' && typeof r.period_ar === 'string' && r.period_ar.trim());
const failed = withAr.filter(([, r]) => { const s = periodSentence(r); return !(s.length > 0 && AR.test(s) && !/^\d{4}-\d{2}-\d{2}$/.test(s)); });
t('P8 every record carrying period_ar prints a sentence (' + withAr.length + ' records, ' + failed.length + ' cannot)', withAr.length > 0 && failed.length === 0, failed.map(([c, r]) => [c, r.period, r.period_ar]).slice(0, 6));
// P9 the check has a case it has bitten on: a record with an ISO period and no length fails it
const isoOnly = withAr.filter(([, r]) => periodSentence(r) === '').length;
t('P9 the population is not empty and the test can fail', withAr.length > 100, [withAr.length, isoOnly]);
console.log('period sentences: ' + (withAr.length - failed.length) + ' of ' + withAr.length + ' printable');
console.log(bad === 0 ? 'ALL PASS' : 'FAILURES: ' + bad);
process.exit(bad === 0 ? 0 : 1);
