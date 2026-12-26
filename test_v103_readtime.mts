// The read time on a price, and what a page says when there is no price to show. Written 26 December 2026 for the fix that
// went out on 24 December attached to an unrelated crash and was reverted with it. Run from repo root: tsx test_v103_readtime.mts
// The fault: a detail page printed «وقريناه من Infinity دقيقة» because a read time it could not parse became a number.
import fs from 'fs';
(globalThis as any).window = {};
const D: any = await import('./ui2026/LivePrice.tsx');
const L: any = await import('./livepx.ts');
const R: any = await import('react-dom/server');
const React: any = await import('react');
let bad = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) bad++; };
const text = (h: string) => h.replace(/<[^>]+>/g, '');
const titleOf = (h: string) => (/title="([^"]*)"/.exec(h) || [, ''])[1];

// R1. A stamp nothing can parse is not an age. This is the line the page printed a number from.
t('R1 ageMin gives null for a stamp it cannot read', L.ageMin('not-a-date') === null && L.ageMin('') === null && L.ageMin(undefined as any) === null, [L.ageMin('not-a-date'), L.ageMin('')]);
t('R2 a readable stamp still gives minutes', Math.abs((L.ageMin(new Date(Date.now() - 5 * 60000).toISOString()) as number) - 5) < 1);
t('R3 an unreadable stamp is stale, never fresh', L.olderThan('not-a-date', 30) === true && L.olderThan('', 30) === true && L.olderThan(new Date(Date.now() - 5 * 60000).toISOString(), 30) === false);

// R4. THE RENDER, with the malformed stamp that caused it. No number, and no Infinity anywhere in the markup.
const h1 = R.renderToStaticMarkup(React.createElement(D.DelayNote, { src: 'TradingView', at: 'not-a-date' }));
t('R4 the malformed stamp prints the floor, not a number', text(h1) === 'متأخر 15 دقيقة على الأقل', text(h1));
t('R5 no Infinity reaches the markup', !h1.includes('Infinity') && !h1.includes('NaN'), h1);
t('R6 the hover says the read time is unavailable', titleOf(h1) === 'المصدر نفسه متأخر 15 دقيقة، ووقت القراءة مش متاح', titleOf(h1));

// R7. A readable read time still gives the true total: the source's own fifteen plus our read age.
const at10 = new Date(Date.now() - 10 * 60000 - 2000).toISOString();
const h2 = R.renderToStaticMarkup(React.createElement(D.DelayNote, { src: 'TradingView', at: at10 }));
t('R7 a readable read time gives the total', text(h2) === 'متأخر حوالي 25 دقيقة', text(h2));
t('R8 and the hover spells out both halves', titleOf(h2).indexOf('وقريناه من 10 دقيقة') >= 0 && titleOf(h2).indexOf('حوالي 25 دقيقة') >= 0, titleOf(h2));
t('R9 a non-TradingView source prints no delay note at all', R.renderToStaticMarkup(React.createElement(D.DelayNote, { src: 'Starta Markets', at: at10 })) === '');

// R10. THE NULL PATH: a page with no price says so, in one sentence, with the reason in the small print.
const lp = fs.readFileSync('ui2026/LivePrice.tsx', 'utf8');
t('R10 the null path renders the sentence instead of nothing', /if \(!q\) return official \? <OfficialBlock[^;]*: <NoPriceBlock k=\{k\} \/>;/.test(lp));
t('R11 the sentence is one line where the number would be', lp.indexOf('>مفيش سعر متاح</b>') > 0 && lp.indexOf('data-no-price="1"') > 0);
t('R12 the reason comes from a fixed set, not from free text', ['السوق قافل ومفيش لقطة لآخر جلسة عندنا.', 'المصدر حاجب السهم ده، فمفيش سعر معلن.', 'مفيش صف سعر للسهم ده في ملف الأسعار.', 'السعر اللي وصلنا مش صالح للعرض.', 'السعر اللي وصلنا مش متطابق مع إقفالنا، فمش بنعرضه.'].every(x => lp.indexOf(x) > 0));
const why = D.noQuoteReason(null, null, 'X');
t('R13 with no feed and no file the reason names the missing row', why === 'السوق قافل ومفيش لقطة لآخر جلسة عندنا.' || why === 'مفيش صف سعر للسهم ده في ملف الأسعار.', why);

// R14. THE READ TIME COMES FROM THE FILE, as the ticker reads it - not the source's lagging stamp, and not empty.
t('R14 the tv row takes the file read time, as the ticker does', lp.indexOf("at = row.src === 'tv' ? String((file && file.fetched_at_utc) || '') : row.at;") > 0);
t('R15 the ticker keeps a row it cannot price', fs.readFileSync('ticker.tsx', 'utf8').indexOf('<span className="tk-np">مفيش سعر متاح</span>') > 0);

// R17. ONE BAD STAMP MUST NOT CONDEMN EVERY ROW (main, 26 December 2026). liveRow used to mark every row stale when the
// file's read time could not be parsed: 224 pages said «اللقطة قديمة» and none said why. It now returns no live row, and
// the page's no-price path speaks. These are source assertions because liveRow is gated on the session being open.
const lpx = fs.readFileSync('livepx.ts', 'utf8');
t('R17 an unreadable file stamp yields no live row, not 224 stale rows', lpx.indexOf('const _age = ageMin(f.fetched_at_utc);') > 0 && lpx.indexOf('if (_age === null) return null;') > 0 && lpx.indexOf('return { r, stale: _age > FILE_STALE_MIN };') > 0);
t('R18 the page says it could not read the time, and since when', lp.indexOf('مقدرناش نقرا وقت قراءة الأسعار الحية') > 0 && lp.indexOf('آخر قراءة نعرفها كانت') > 0 && lp.indexOf('lastGoodStamp()') > 0);
t('R19 and an empty block is never the answer', /if \(!q\) return official \? <OfficialBlock[^;]*: <NoPriceBlock k=\{k\} \/>;/.test(lp));

// R16. THE GUARD ON THE CLASS: no surface may compute a minute count from an age that can be null without saying what it does.
const files = ['ui2026/LivePrice.tsx', 'idx.tsx', 'livepx.ts', 'guide.tsx', 'screen_stock.tsx', 'ui2026/FairSix.tsx', 'ui2026/DecisionCard.tsx', 'ticker.tsx', 'homeboard.tsx', 'livestore.ts'];
const bare = files.filter(f => /ageMin\([^)]*\)\s*[><]/.test(fs.readFileSync(f, 'utf8')) || /Math\.round\(ageMin\(/.test(fs.readFileSync(f, 'utf8')));
t('R16 no file compares or rounds an age that can be null', bare.length === 0, bare);
process.exit(bad ? 1 : 0);
