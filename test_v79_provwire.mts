import fs from 'fs';
const s = fs.readFileSync(new URL('./ui2026/DecisionCard.tsx', import.meta.url), 'utf8');
let f = 0; const t = (n: string, c: boolean) => { console.log((c ? 'PASS ' : 'FAIL ') + n); if (!c) f++; };
const L = s.split('\n').find(l => l.includes('className="dc-px"') && l.includes('prov.label')) || '';
t('W1 range card price line uses the provisional label only when flagged and not held', /prov && !holdFl \? prov\.label : 'إقفال ' \+ dateAr\(pdt\)/.test(L));
t('W2 direction line replaces the verdict only when withheld, shown and not stale', s.includes('prov && prov.withheld && show && !stl ? <div className="dc-v">{DIRECTION_WITHHELD_LINE}</div> : head1'));
t('W3 flags come from provisionalView of ranges_slim row', s.includes('provisionalView(slimOf(slimR, String(d.code'));
console.log(f ? 'FAILED ' + f : 'ALL PASS'); process.exit(f ? 1 : 0);
