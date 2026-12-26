import fs from 'fs';
let f = 0; const t = (n: string, c: boolean) => { console.log((c ? 'PASS ' : 'FAIL ') + n); if (!c) f++; };
const idx = fs.readFileSync('idx.tsx', 'utf8'), cv = fs.readFileSync('ui2026/ClosedValuation.tsx', 'utf8');
t('D1 banner date falls back to the store TradingView segment date, only when the last stored bar is TradingView', idx.includes("<IdxBlockedNote tv={tvr ? tvr.session_date : (s && s.storeLastSrc === 'TradingView' && /^\\d{4}-\\d{2}-\\d{2}$/.test(String(s.storeAsOf || '')) ? String(s.storeAsOf) : undefined)} own={s && s.date ? String(s.date).slice(0, 10) : undefined} storeAsOf={s && s.storeAsOf ? String(s.storeAsOf).slice(0, 10) : undefined} />"));
const re = /^(السعر [\d.,]+ جنيه) في \d{1,2} \S+ \d{4}/;
const x = 'السعر 228.0 جنيه في 30 نوفمبر 2026. مفيش مضاعف سوقي: ربحية';
t('D2 comparison sentence prefix is rewritten to the label', x.replace(re, '$1، إقفال مبدئي 30 نوفمبر') === 'السعر 228.0 جنيه، إقفال مبدئي 30 نوفمبر. مفيش مضاعف سوقي: ربحية');
t('D3 a sentence without that prefix is untouched', 'مفيش مضاعف سوقي'.replace(re, 'X') === 'مفيش مضاعف سوقي');
// D4 asserts a source shape, so an edit to the component makes it stale rather than wrong: the closed card now runs the
// sentence through periodLine before it renders, and the old assertion ended at ':d.sentence;return <section' and could
// not match. It is updated to the code as it stands and still asserts the property: the sentence is rewritten ONLY when pv
// (the provisional view) is non-null, and what is rendered is that sentence, not d.sentence directly.
t('D4 the closed card sentence is rewritten only for a provisional row', cv.includes("const pv0=provisionalView(sr0);const pv=pv0&&sr0&&d.date&&String(sr0.price_date||'')===String(d.date)?pv0:null;") && cv.includes(":pv&&typeof d.sentence==='string'?d.sentence.replace(/^(السعر [\\d.,]+ جنيه) في \\d{1,2} \\S+ \\d{4}/,'$1، '+pv.label):d.sentence;") && cv.includes('const _pl=periodLine(sentence,d.period);return <section'));
t('D5 closed card price line shows the label for a provisional row, not when flagged', cv.includes("<small>{pv&&!fl?'، '+pv.label:<>، إقفال <bdi dir=\"ltr\">{dm}</bdi>{fl?' (قيد التأكيد)':''}</>}</small>"));
console.log(f ? 'FAILED ' + f : 'ALL PASS'); process.exit(f ? 1 : 0);
