import fs from 'fs';
const s = fs.readFileSync(new URL('./ui2026/DecisionCard.tsx', import.meta.url), 'utf8');
let f = 0; const t = (n: string, c: boolean) => { console.log((c ? 'PASS ' : 'FAIL ') + n); if (!c) f++; };
const L = s.split('\n').find(l => l.includes('className="dc-px"') && l.includes('prov.label')) || '';
// the shape, not the wording: the label may only be chosen when a provisional value exists and the close is not held, and the fallback must still be the close date itself (priceWord(pdt) + dateAr(pdt) today). A change of wording passes; a label that can print without both guards, or a fallback that stops naming the close date, fails.
const PROV_LINE = /prov && !holdFl \? prov\.label :[^}]*dateAr\(pdt\)/;
t('W1 range card price line uses the provisional label only when flagged and not held', PROV_LINE.test(L));
t('W2 direction line replaces the verdict only when withheld, shown and not stale', s.includes('prov && prov.withheld && show && !stl ? <div className="dc-v">{prov.line}</div> : head1'));
t('W3 flags come from provisionalView of ranges_slim row', s.includes('provisionalView(slimOf(slimR, String(d.code'));
console.log(f ? 'FAILED ' + f : 'ALL PASS'); process.exit(f ? 1 : 0);
