// Gold tab Fed-odds: the row shows while the band in force covers the effective rate the odds are measured
// against, and a probability of exactly 50 is called split, not a view. Run from the repo root: tsx test_v100_goldoddsband.mts
import fs from 'fs';
(globalThis as any).window = {}; (globalThis as any).localStorage = { getItem: () => null, setItem() {} }; (globalThis as any).fetch = async () => ({ ok: false, json: async () => null });
const G: any = await import('./ui2026/GoldForecast.tsx');
let bad = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) bad++; };
const band = { lower: 4.0, upper: 4.25 };
t('B1 band in force and the effective rate inside it: the odds show', G.oddsHonest(band, 4.14) === true);
t('B2 band in force and the effective rate outside it: the odds are withheld', G.oddsHonest(band, 3.89) === false);
t('B3 an absent effective rate withholds the odds', G.oddsHonest(band, Number(undefined)) === false);
t('W1 above 50 the row says the market sees a hike', G.oddsWord(51) === 'السوق شايف رفع');
t('W2 exactly 50 the row says the market is split', G.oddsWord(50) === 'السوق منقسم');
t('W3 below 50 the row says the market sees a hold', G.oddsWord(49) === 'السوق شايف تثبيت');
const src = fs.readFileSync('ui2026/GoldForecast.tsx', 'utf8');
t('S1 honesty is not decided by comparing the effective rate date with the band date', !src.includes("effThrough || '') >= String(m.fedRate.through)"));
t('S2 the row prints the three-state word, not a two-way test on 50', src.includes('oddsWord(fw.hikeProb)') && !src.includes('fw.hikeProb >= 50 ?'));
process.exit(bad ? 1 : 0);
