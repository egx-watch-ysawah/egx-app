// A price taken before the day settled must never be printed as إقفال, and a price taken after it must still be. Three-sided,
// on the same code, through the real functions: the day settles when the closing auction stops (14:23 to 14:25, random), so a
// print inside the auction is a snapshot with its own time, and a print from 14:25 to 14:30 executes at the closing price and IS
// the day. MLIC, 10 Dec 2026, whose real quote was 14:29:56 with the writer's file stamped 14:43, is the third case: that price
// was the day's close, so a header calling it a snapshot understates it. A fix that deletes the word إقفال fails the third case.
// Run from the repo root: tsx test_v101_snapsaysclose.mts
import fs from 'fs';
let f = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) f++; };

// A fixed clock: Saturday 12 Dec 2026, 22:00 Cairo, market closed. The suites run in CI at any hour, so the closed-market
// path must not depend on when the gate happens to run.
const FIXED = Date.parse('2026-12-12T20:00:00Z');
const RealDate = Date;
class FakeDate extends RealDate { constructor(...a: any[]) { if (!a.length) super(FIXED); else super(...(a as [any])); } static now() { return FIXED; } }
(globalThis as any).Date = FakeDate;
// The minimum a UI module needs to import and render in node: no network, no storage, nothing on disk.
(globalThis as any).window = { addEventListener() {}, removeEventListener() {}, matchMedia: () => ({ matches: false, addEventListener() {}, removeEventListener() {} }), dispatchEvent() {}, location: { href: 'http://localhost/' } };
(globalThis as any).document = { visibilityState: 'visible', addEventListener() {}, removeEventListener() {}, querySelector: () => null, querySelectorAll: () => [], createElement: () => ({ style: {}, setAttribute() {}, appendChild() {} }), documentElement: { dataset: {} } };
(globalThis as any).localStorage = { getItem: () => null, setItem() {}, removeItem() {} };
(globalThis as any).fetch = async () => ({ ok: false, status: 404, json: async () => null });

const { closedQuote } = await import('./ui2026/LivePrice.tsx');
const { closedSnap } = await import('./livestore.ts');
const { buildStock } = await import('./clientidx.ts');
const { priceLine } = await import('./ui2026/DecisionCard.tsx');
const { predatesClose } = await import('./feed.ts');

// The writer's file: stamped 14:43 Cairo on a trading day, carrying MLIC's price and the price's own time (ut, seconds).
const STAMP = '2026-12-10T12:43:13Z';
const ut = (hhmm: string) => Date.parse('2026-12-10T' + hhmm + ':00Z') / 1000; // UTC == the Cairo clock minus 2h in December
const file = (code: string, hhmm: string, prev: number, price = 12.12) => ({ fetched_at_utc: STAMP, session_date: '2026-12-10', prices: { [code]: { price, prev, has_ref: prev > 0 ? undefined : false, src: 'tv', volume: 9991043, ut: ut(hhmm), date: '2026-12-10' } } } as any);

// 1. The seam: closedQuote carries what the price is.
const A = closedQuote(null, file('MLIC', '12:20', 0), 'MLIC'); // 14:20 Cairo, inside the closing auction: the day is not fixed yet
const B = closedQuote(null, file('MLIC', '13:10', 0), 'MLIC'); // 15:10 Cairo, after it
t('A1 a pre-close snapshot comes back marked as a snapshot', !!A && A.snap === true, A);
t('A2 it carries the price\'s own time, not the writer\'s stamp', !!A && A.snapAt === '2026-12-10T12:20:00.000Z', A && A.snapAt);
t('A3 it carries that the price predates the day settling', !!A && A.preClose === true, A && A.preClose);
t('B1 a post-close snapshot is still a snapshot', !!B && B.snap === true, B);
t('B2 it carries its own time', !!B && B.snapAt === '2026-12-10T13:10:00.000Z', B && B.snapAt);
t('B3 and does not claim to predate the close', !!B && B.preClose === false, B && B.preClose);

// 2. The card's sentence, from what the seam carried: the same function both card layouts print.
const pa = priceLine('2026-12-10', { at: A!.snapAt, preClose: A!.preClose });
const pb = priceLine('2026-12-10', { at: B!.snapAt, preClose: B!.preClose });
t('A4 before the close the card says «لقطة»', pa.word.trim() === 'لقطة', pa);
t('A5 with the price\'s own time', pa.date === '10/12 14:20', pa.date);
t('A6 and never the word «إقفال»', !/إقفال/.test(pa.word + pa.date), pa);
t('B4 after the close «إقفال» still prints', pb.word.trim() === 'إقفال', pb);
t('B5 with its date', /10 ديسمبر 2026$/.test(pb.date), pb.date);
t('B6 and is not demoted to a snapshot', !/لقطة/.test(pb.word + pb.date), pb);

// 3. The decision card's own price source: a price-only stock is built from the snapshot and must carry the same two facts.
const sA = buildStock('MLIC', 'MLIC', [], { last_price: 12.12, as_of: STAMP, quote_at: '2026-12-10T12:20:00.000Z' } as any).s;
const sB = buildStock('MLIC', 'MLIC', [], { last_price: 12.12, as_of: STAMP, quote_at: '2026-12-10T13:10:00.000Z' } as any).s;
t('A7 the price-only stock the card reads is marked a snapshot with its own time', sA.snap === true && sA.snapAt === '2026-12-10T12:20:00.000Z', [sA.snap, sA.snapAt]);
t('A8 and says it predates the close', sA.snapPreClose === true, sA.snapPreClose);
t('B7 after the close the same stock does not claim to predate it', sB.snap === true && sB.snapPreClose === false, [sB.snap, sB.snapPreClose]);

// 4. The list rows read the same seam (closedSnap is what overlayClosed puts on a list row), two-sided on a code with a base.
const csA = closedSnap({ feed: null, file: file('COMI', '12:20', 100, 101.2) } as any, 'COMI', 100, '2026-12-09');
const csB = closedSnap({ feed: null, file: file('COMI', '13:10', 100, 101.2) } as any, 'COMI', 100, '2026-12-09');
t('A9 a list snapshot before the close carries preClose', !!csA && csA !== 'over' && csA.preClose === true && csA.at === '2026-12-10T12:20:00.000Z', csA);
t('B8 a list snapshot after the close does not', !!csB && csB !== 'over' && csB.preClose === false, csB);

// 1b. The third side: a print from 14:25 to 14:30 executes at the closing price, so it IS the day even though the source's own
// final stamp comes later. This is MLIC's real case, 14:29:56 on 10 Dec.
const C = closedQuote(null, file('MLIC', '12:27', 0), 'MLIC');
const pc = priceLine('2026-12-10', { at: C!.snapAt, preClose: C!.preClose });
t('C1 a print from 14:25 does not predate the day settling', !!C && C.snap === true && C.preClose === false, C && C.preClose);
t('C2 the card names the day, with the price\'s own date', pc.word.trim() === 'إقفال' && /10 ديسمبر 2026$/.test(pc.date), pc);
t('C3 and it is not demoted to a snapshot', !/لقطة/.test(pc.word + pc.date), pc.word + pc.date);
t('C4 the list row agrees with the card', (() => { const cs: any = closedSnap({ feed: null, file: file('COMI', '12:27', 100, 101.2) } as any, 'COMI', 100, '2026-12-09'); return !!cs && cs !== 'over' && cs.preClose === false; })());

// 5. The rule itself, and that the surfaces are wired to it rather than each deciding again.
t('R1 the one rule reads a stamp before 14:25 as before the day settled', predatesClose('2026-12-10T12:20:00.000Z') === true && predatesClose('2026-12-10T12:24:59Z') === true && predatesClose('2026-12-10T11:29:59Z') === true);
t('R2 and a stamp from 14:25 as the day', predatesClose('2026-12-10T12:25:00Z') === false && predatesClose('2026-12-10T12:27:00Z') === false && predatesClose('2026-12-10T13:10:00Z') === false);
t('R3 an unreadable stamp is not called pre-close', predatesClose('') === false && predatesClose(null) === false);
const card = fs.readFileSync('ui2026/DecisionCard.tsx', 'utf8');
const idx = fs.readFileSync('idx.tsx', 'utf8');
const home = fs.readFileSync('homeboard.tsx', 'utf8');
const oth = fs.readFileSync('others.tsx', 'utf8');
t('W1 the card takes the facts as a prop and prints them through one function', /snap\?: Snap/.test(card) && (card.match(/priceLine\(pdt, snap\)/g) || []).length === 2 && !/priceWord\(pdt\) \+ dateAr\(pdt\)/.test(card), (card.match(/priceLine\(pdt, snap\)/g) || []).length);
t('W2 the stock page hands the card the facts it holds', idx.includes('snap={s.snap ? { at: s.snapAt, preClose: s.snapPreClose } : undefined}'));
t('W3 the portfolio row cannot print a final close for a pre-close snapshot', home.includes('q.preClose !== true && !!tvFinalWord(q.at)'));
t('W4 the list row uses the same rule as the seam, not its own cutoff', oth.includes('const qt = predatesClose(') && !oth.includes('qt.m < SESSION_CLOSE'));

console.log(f ? 'FAILED ' + f : 'ALL PASS'); process.exit(f ? 1 : 0);
