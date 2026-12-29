// The BONY age sentence, rendered from the real page's own numbers. Written 26 December 2026 with the pilot.
// The line exists to stop a stale company reading as a quiet one, so the number and its reference date are the whole
// content: a sentence that renders but names the wrong close is worse than no sentence.
import fs from 'fs';
(globalThis as any).window = {};
const N: any = await import('./news.tsx');
let bad = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) bad++; };

const page = JSON.parse(fs.readFileSync('studies_rest/studies_rest/pages/BONY.json', 'utf8')).stocks.BONY;
t('N1 the BONY page carries the field the sentence needs', typeof page.news_age_sessions === 'number' && /^\d{4}-\d{2}-\d{2}$/.test(String(page.news_age_until)), [page.news_age_sessions, page.news_age_until]);
// The sentence prints the count it is given and the date it is given; the count passed here is the page's own
// field, so a sentence saying 28 beside a page that says 29 was the contradiction, not the number (main, 28 Dec 2026).
// Whether the count should be 29 or 28 is a definition of "sessions since the disclosure" and is not settled here.
// N2 WAS KEYED TO THE LITERAL 29 (29 December 2026). It passed the page's own field in and then asserted a number the
// page no longer carried: the 29 December session settled, the field moved to 30, and the suite went red on a sentence
// that was right. The comment above it already says the count is the page's own and that 29-versus-28 is not settled
// here, so the expected string is now built from the number that was passed - the shape and the reference date are what
// this asserts, not one day's arithmetic. N4 and N5 keep the 1, 2 and 3-to-10 forms.
const n2 = page.news_age_sessions;
t('N2 the sentence reads with its own reference date', N.ageSentence(n2, '24 ديسمبر 2026') === 'آخر إفصاح عند الشركة من ' + n2 + ' جلسة تداول، محسوبة على إقفال 24 ديسمبر 2026.', N.ageSentence(n2, '24 ديسمبر 2026'));
t('N3 the number is the page\'s, not a literal', N.ageSentence(31, '24 ديسمبر 2026').indexOf('31 جلسة') > 0);
t('N4 1 and 2 take their own forms', N.ageSentence(1, 'x') === 'آخر إفصاح عند الشركة من جلسة واحدة تداول، محسوبة على إقفال x.' && N.ageSentence(2, 'x') === 'آخر إفصاح عند الشركة من جلستين تداول، محسوبة على إقفال x.', [N.ageSentence(1, 'x'), N.ageSentence(2, 'x')]);
t('N5 3 to 10 take the plural', N.ageSentence(4, 'x').indexOf('4 جلسات') > 0 && N.ageSentence(10, 'x').indexOf('10 جلسات') > 0);
t('N6 no number or no date prints nothing', N.ageSentence(null, 'x') === '' && N.ageSentence(5, '') === '');
t('N7 no warning wording: it reads as a fact', !/قديم|تحذير|خطر|انتبه/.test(N.ageSentence(28, '24 ديسمبر 2026')));
process.exit(bad ? 1 : 0);
