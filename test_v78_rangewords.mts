// Reviewer-approved range-card strings. Run from repo root: tsx test_v78_rangewords.mts
const R = await import('./rangewords.ts');
let bad = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) bad++; };
t('R1 label exact', R.provisionalLabel('2026-11-30') === 'إقفال مبدئي 30 نوفمبر', R.provisionalLabel('2026-11-30'));
t('R2 label follows the date, no ISO digits', R.provisionalLabel('2026-12-01') === 'إقفال مبدئي 1 ديسمبر' && !/\d{4}-/.test(R.provisionalLabel('2026-11-30')));
t('R3 label without a date still says مبدئي', R.provisionalLabel('') === 'إقفال مبدئي');
t('R4 direction line exact', R.DIRECTION_WITHHELD_LINE === 'الاتجاه بيتأكد بعد الإقفال النهائي.');
t('R5 not provisional: no label, no withheld', R.provisionalView({ price_date: '2026-11-30' }) === null && R.provisionalView({ price_provisional: false, direction_withheld: true }) === null && R.provisionalView(null) === null);
t('R6 provisional, direction prints normally', JSON.stringify(R.provisionalView({ price_provisional: true, direction_withheld: false, price_date: '2026-11-30' })) === JSON.stringify({ label: 'إقفال مبدئي 30 نوفمبر', withheld: false, line: R.DIRECTION_WITHHELD_LINE }));
t('R10 final close, number doubtful: label "إقفال D (قيد التأكيد)", no مبدئي, own direction line', (() => { const v = R.provisionalView({ price_unconfirmed: true, direction_withheld: true, price_date: '2026-12-01' })!; return v.label === 'إقفال 1 ديسمبر (قيد التأكيد)' && v.withheld === true && v.line === R.DIRECTION_UNCONFIRMED_LINE && !v.label.includes('مبدئي'); })());
t('R11 final close, nothing doubtful: no view at all (price_provisional false, no unconfirmed flag)', R.provisionalView({ price_provisional: false, price_date: '2026-12-01' }) === null);
t('R7 provisional and withheld', R.provisionalView({ price_provisional: true, direction_withheld: true, price_date: '2026-11-30' })!.withheld === true);
t('R8 only boolean true counts (string "true" and 1 do not)', R.provisionalView({ price_provisional: 'true', price_date: '2026-11-30' }) === null && R.provisionalView({ price_provisional: 1, price_date: '2026-11-30' }) === null);
t('R9 withheld without provisional is ignored (the 5% rule only applies to a provisional price)', R.provisionalView({ price_provisional: false, direction_withheld: true }) === null);
process.exit(bad ? 1 : 0);
