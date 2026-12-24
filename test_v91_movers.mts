// The three ranking tabs rank every app stock from live_prices.json; writer-excluded rows are out of the % rankings. Run from repo root: tsx test_v91_movers.mts
import fs from 'fs';
let bad = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) bad++; };
const L = await import('./livepx.ts');
const rankMarket = (L as any).rankMarket as (f: any, s: 'val' | 'up' | 'down', base?: any) => any[];
const f: any = {
  fetched_at_utc: '2026-12-03T08:00:00Z',
  prices: {
    AAA: { price: 10, chg: 5, chg_abs: 0.5, prev: 9.5, volume: 100, has_ref: true },
    BBB: { price: 20, chg: -7, chg_abs: -1.5, prev: 21.5, volume: 60, has_ref: true },
    REJ: { price: 5, chg: 3, volume: 10, has_ref: true },
    PMM: { price: 6, chg: 4, volume: 10, has_ref: true },
    HLD: { price: 7, chg: 6, volume: 10, has_ref: true },
    NOREF: { price: 8, volume: 10, has_ref: false },
    CAP: { price: 9, chg: 12, chg_abs: 1, prev: 8, volume: 1000, has_ref: true },
    WILD: { price: 4, chg: 25, chg_abs: 0.8, prev: 3.2, volume: 500, has_ref: true },
  },
  rejected: ['REJ'], prev_mismatch: ['PMM'], held_back: { HLD: 'old_close_hold' },
};
const up = rankMarket(f, 'up').map((r: any) => r.code);
const dn = rankMarket(f, 'down').map((r: any) => r.code);
const val = rankMarket(f, 'val').map((r: any) => r.code);
// THE CAP IS 20%, NOT 10.5% (10 December 2026, QA): livepx.ts records that the old band held back 1,248 days of our own
// history, so a 12% move is a ranking row now and only a move past 20% loses its percentage. The shape these assertions
// hold - order, the cap, the writer-excluded rows - has not changed.
t('M1 gainers: highest first, and the writer-excluded rows out', up.join(',') === 'CAP,AAA,BBB', up);
t('M2 losers: lowest first', dn.join(',') === 'BBB,AAA,CAP', dn);
t('M3 rejected, prev_mismatch and held_back are out of both % rankings', !up.concat(dn).some((c: string) => ['REJ', 'PMM', 'HLD'].includes(c)));
t('M4 a row with no reference has no % and is out of the % rankings', !up.concat(dn).includes('NOREF'));
t('M5 a move over the 20% cap keeps its price but drops its %', !up.includes('WILD') && val.includes('WILD') && up.includes('CAP'));
t('M6 most traded = price x volume, largest first', val.join(',') === 'CAP,WILD,BBB,AAA,NOREF', val);
t('M7 most traded keeps a row the % ranking drops', val.includes('NOREF'));
const real: any = JSON.parse(fs.readFileSync('live_prices.json', 'utf8'));
const off = new Set([...(real.rejected || []), ...(real.prev_mismatch || []), ...Object.keys(real.held_back || {})].map((c: any) => String(c).toUpperCase()));
const ru = rankMarket(real, 'up').map((r: any) => r.code), rd = rankMarket(real, 'down').map((r: any) => r.code), rv = rankMarket(real, 'val').map((r: any) => r.code);
t('M8 on the shipped file no excluded code reaches a % ranking', !ru.concat(rd).some(c => off.has(c)), ru.filter(c => off.has(c)));
t('M9 every % row has a real change and every value row has a value', rankMarket(real, 'up').every((r: any) => Number.isFinite(r.chg)) && rankMarket(real, 'val').every((r: any) => Number.isFinite(r.val) && r.val > 0));
t('M10 the % ranking is no longer limited to one list (more rows than EGX 30)', ru.length > 30, ru.length);
t('M11 the ranking is sorted, not filtered by list', rankMarket(real, 'up').every((r: any, i: number, a: any[]) => i === 0 || a[i - 1].chg >= r.chg));
const idx = fs.readFileSync('idx.tsx', 'utf8');
t('M12 the list screen takes its rows from rankMarket', idx.includes('rankMarket(lpf, sort, byCode)') && !idx.includes("r.lists.includes(which)))).slice()"));
t('M13 the three chips still drive one sort state', idx.includes("chip('val', 'الأعلى تداولًا')") && idx.includes("chip('up', 'الأكثر ارتفاعًا')") && idx.includes("chip('down', 'الأكثر هبوطًا')"));
t('M14 the 20% cap and the writer-exclusion guard are untouched', idx.includes('wildRow(lpf, r.code, r.chg)') && fs.readFileSync('livepx.ts', 'utf8').includes('Math.abs(chg || 0) > 20'));
const S = fs.readFileSync('idx.tsx', 'utf8');
const mk = (L as any).scopeAr as (n?: number) => string;
t('M15 the scope line is on with the approved wording', S.includes('const SCOPE_ON = true;') && S.includes('{SCOPE_ON ?'));
t('M16 the count in the scope line comes from the universe, not a literal', S.includes('scopeAr(U && U.ok ? U.total : undefined)') && !S.includes('232 سهم'), S.slice(S.indexOf('scopeAr(U'), S.indexOf('scopeAr(U') + 60));
t('M17 the line reads the same with and without a known total', mk(232) === 'الترتيب على كل أسهم التطبيق (232 سهم)، مش على القايمة دي لوحدها.' && mk(undefined) === 'الترتيب على كل أسهم التطبيق، مش على القايمة دي لوحدها.' && mk(0) === mk(undefined), [mk(232), mk(undefined)]);

const staleMembers = (L as any).staleMembers as (b: any[], ranked: Set<string>, which: string) => any[];
const baseRows = [
  { code: 'LIVE', lists: ['egx70'], close: 10, date: '2026-12-03' },
  { code: 'OLD', lists: ['egx70'], close: 21.3, date: '2026-11-26' },
  { code: 'NODATE', lists: ['egx70'], close: 5, date: '' },
  { code: 'NOPRICE', lists: ['egx70'], close: 0, date: '2026-11-26' },
  { code: 'OTHER', lists: ['egx30'], close: 7, date: '2026-11-26' },
];
const sm = staleMembers(baseRows, new Set(['LIVE']), 'egx70');
t('M18 a list member with no live row stays, with its last close and date', sm.length === 1 && sm[0].code === 'OLD' && sm[0].price === 21.3 && sm[0].staleClose === '2026-11-26', sm);
t('M19 a stale member carries no % change', sm.every((r: any) => r.chg === null));
t('M20 a ranked row, a row without a date, a row without a price and another list are all left out', !sm.some((r: any) => ['LIVE', 'NODATE', 'NOPRICE', 'OTHER'].includes(r.code)));
const IDX = fs.readFileSync('idx.tsx', 'utf8');
t('M21 the page renders the ranking first, then the stale members', IDX.includes('const allRows = rows.concat(noLive);') && IDX.includes('{allRows.map((r: any) => {'));
t('M22 a stale row shows its close date and no % on the row', IDX.includes("'بسعر إقفال ' + dmC(r.staleClose) + ' من غير نسبة'") && IDX.includes('chg={showPct(r)}'));

console.log(bad ? 'FAILED ' + bad : 'ALL PASS'); process.exit(bad ? 1 : 0);
