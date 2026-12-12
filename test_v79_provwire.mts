import fs from 'fs';
const s = fs.readFileSync(new URL('./ui2026/DecisionCard.tsx', import.meta.url), 'utf8');
let f = 0; const t = (n: string, c: boolean) => { console.log((c ? 'PASS ' : 'FAIL ') + n); if (!c) f++; };
const L = s.split('\n').find(l => l.includes('className="dc-px"') && l.includes('prov.label')) || '';
// the shape, not the wording: the label may only be chosen when a provisional value exists and the close is not held, and the fallback must still be the close date itself (priceWord(pdt) + dateAr(pdt) today). A change of wording passes; a label that can print without both guards, or a fallback that stops naming the close date, fails.
// The fallback moved into priceLine(pdt, snap) on 12 Dec 2026: the same sentence now also decides whether the price is a
// close or a snapshot taken before the close (test_v101_snapsaysclose covers both sides). The guard is unchanged: the
// provisional label may only be chosen when a provisional value exists and the close is not held.
const PROV_LINE = /prov && !holdFl \? prov\.label :[^}]*pl\.word \+ pl\.date/;
const PL_FALLBACK = /return \{ word: priceWord\(pdt\), date: dateAr\(pdt\) \};/;
t('W1 range card price line uses the provisional label only when flagged and not held', PROV_LINE.test(L));
t('W1b priceLine still names the close with its own date when the price is not a snapshot', PL_FALLBACK.test(s))
t('W1c both card layouts take the price sentence from priceLine(pdt, snap)', (s.match(/const pl = priceLine\(pdt, snap\);/g) || []).length === 2)
t('W2 direction line replaces the verdict only when withheld, shown and not stale', s.includes('prov && prov.withheld && show && !stl ? <div className="dc-v">{prov.line}</div> : head1'));
t('W3 flags come from provisionalView of ranges_slim row', s.includes('provisionalView(slimOf(slimR, String(d.code'));
console.log(f ? 'FAILED ' + f : 'ALL PASS'); process.exit(f ? 1 : 0);
