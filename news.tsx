import React, { useEffect, useState } from 'react';
import { usePage, READY } from './page';
import { discWords, newsTotal } from './news_count';

// "آخر الأخبار": the news lives in the page files (news_checks_ar / news_as_of_ar / news_disclosure_ar), written by the
// content agent. Root news.json was deleted from the repo on 10 December 2026 (nothing had written it since 25 November): a page without news fields says it has
// no news file for that stock instead of printing a fifteen-day-old feed under a heading that reads as current.
const wd = (x: string) => (x || '').replace(/[٠-٩]/g, c => String('٠١٢٣٤٥٦٧٨٩'.indexOf(c))).replace(/٫/g, '.').replace(/٬/g, ',');
const when = (iso: string) => { try { const d = new Date(iso); return d.toLocaleDateString('en-GB', { timeZone: 'Africa/Cairo', day: '2-digit', month: '2-digit' }) + ' ' + d.toLocaleTimeString('en-GB', { timeZone: 'Africa/Cairo', hour: '2-digit', minute: '2-digit', hour12: false }); } catch { return ''; } };

const outlet = (l: string) => { const g = /^خبر\s+(.+?)\s+عن\s/.exec(l); if (g) return g[1].trim(); const m = /\(([^()]+)\)\s*$/.exec(l); return m && !/\d/.test(m[1]) && m[1].length < 30 ? m[1].trim() : ''; };
const NC = ({ t, src }: { t: any; src?: any[] }) => {
  const txt: string = typeof t === 'string' ? t : (t && (t.text || t.text_ar)) || '';
  const own: string | null = t && typeof t === 'object' && typeof t.url === 'string' && /^https:\/\//.test(t.url) ? t.url : null;
  const links = own ? [{ label: 'المصدر', url: own }] : (typeof t === 'string' ? (src || []).filter((s: any) => s && s.url && /^https:\/\//.test(s.url) && outlet(s.label || '') && txt.indexOf(outlet(s.label)) >= 0) : []);
  return <><p className="eg-note">{txt}</p>{links.length ? <p className="eg-note v7-s">{links.map((l: any, i: number) => <React.Fragment key={i}>{i ? ' · ' : 'المصدر: '}<a className="eg-src" href={l.url} target="_blank" rel="noreferrer noopener">{own ? 'افتح المستند' : outlet(l.label)}</a></React.Fragment>)}</p> : null}</>;
};
// Closed-line text for the news box: how many items it carries and the newest item's own date.
// A date is never taken from the pull stamp: on BONY the stamp is the pull's own day while the newest
// disclosure is three weeks older, so a stamp date would read as fresh news that is not there.
// Two noun forms, because the two branches carry different things: a page's box carries official
// disclosures (إفصاح), the general box carries press reports (بند). Neither word is true of the other,
// and calling a newspaper story an official filing is the one claim the line must never make.
const AR_MONTHS = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر'];
const arDay = (iso: string) => { const t = Date.parse(iso); if (!isFinite(t)) return ''; const g = new Date(t); return g.getDate() + ' ' + AR_MONTHS[g.getMonth()] + ' ' + g.getFullYear(); };
const itemAr = (n: number) => n === 1 ? 'بند واحد' : n === 2 ? 'بندين' : n + ' بنود';
// A box that shows eight of fourteen disclosures stated two counts on one box: the title counted what it SHOWS
// and the sentence inside counted what the pull READ. The title now says both - «8 إفصاحات من 14» - so a reader
// stopping at the collapsed title meets the same fact the sentence carries. (main, 22 December 2026)
const boxLine = (n: number, dateAr: string, words: (n: number) => string, none: string, total = 0, ageAr = '') => 'آخر الأخبار — ' + (n === 0 ? none : words(n) + (total > n ? ' من ' + total : '') + (dateAr ? (n === 1 ? '، آخره ' : '، آخرها ') + dateAr : '') + ageAr);

// The sentence itself, exported so a test can pin it against a real page's numbers rather than describing it. Arabic
// agreement matters here because the number is the whole point of the line: 1 and 2 take their own forms, 3-10 the
// plural, 11 and up the singular again.
export const ageWords = (n: number): string => n === 1 ? 'جلسة واحدة' : n === 2 ? 'جلستين' : n <= 10 ? n + ' جلسات' : n + ' جلسة';
// THE FACE OF THE BOX CARRIES THE AGE, NOT ONLY THE DATE (main, 31 December 2026). «آخره 16 نوفمبر 2026» asks a reader to
// subtract two dates and to know the exchange's calendar to get an answer, so a box that has found nothing for six weeks
// looks like a box that is simply closed. The count is the pull's own, to the last settled close - the same number the open
// sentence prints - so the face and the open line cannot state two ages for one page.
export const faceAge = (n: number | null, untilAr: string): string => n == null ? ''
  : n === 0 ? '، أحدث إفصاح في جلسة إقفال ' + untilAr + ' نفسها'
  : '، عمر أحدث إفصاح ' + ageWords(n) + (n >= 3 ? ' تداول' : '');
// n === 0 is its own sentence: a disclosure filed in the session the page is priced on is not "0 sessions old",
// it is this session's disclosure, and a reader who sees a zero reads it as missing data (main, 28 December 2026).
export const ageSentence = (n: number | null, untilAr: string): string => n == null || !untilAr ? ''
  : n === 0 ? 'آخر إفصاح عند الشركة في جلسة إقفال ' + untilAr + ' نفسها، فمفيش جلسات فاصلة.'
  : 'آخر إفصاح عند الشركة من ' + ageWords(n) + ' تداول، محسوبة على إقفال ' + untilAr + '.';
export function NewsBlock({ code }: { code: string }) {
  const pm = usePage(code);
  const readyList = READY();
  // The page file is still on its way: that is loading, not "there is no news file", so the two are never confused.
  const waiting = !!code && readyList.includes(code) && !pm;
  const pmItems: any[] = pm && Array.isArray(pm.news_checks_ar) ? pm.news_checks_ar : [];
  const newestAr: string = pmItems.length && pmItems[0] && typeof pmItems[0].date_ar === 'string' ? pmItems[0].date_ar : '';
  const discTot = newsTotal(pm);
  const ageN = pm && typeof (pm as any).news_age_sessions === 'number' ? (pm as any).news_age_sessions : null;
  const ageUntilAr = ageN == null ? '' : arDay(String((pm as any).news_age_until || ''));
  const ageLine = ageSentence(ageN, ageUntilAr);
  const discLine = pm && Array.isArray(pm.news_checks_ar)
    ? (pmItems.length ? boxLine(pmItems.length, newestAr, discWords, 'مفيش إفصاحات حديثة', discTot, faceAge(ageN, ageUntilAr))
      : discTot > 0 ? 'آخر الأخبار' : boxLine(0, '', discWords, 'مفيش إفصاحات حديثة'))
    : 'آخر الأخبار';
  const NO_NEWS = 'مفيش عندنا ملف أخبار للسهم ده.';
  // The age of the newest disclosure, in trading sessions, written by the news pull and counted to the close the
  // page is priced on. It is a fact about the company, always printed and never only past a threshold: a company
  // that has gone quiet and a company with nothing to say look identical on a page that does not say how old its
  // newest disclosure is. ROLLED OUT TO EVERY PAGE (main, 28 December 2026): the pilot condition was that Youssef had
  // seen the sentence, and he has - it has been live and read by pixel and by DOM since 26 December - so the gate is
  // gone and the sentence shows wherever the page file carries the number.

  if (waiting) return <details className="eg-ex"><summary>آخر الأخبار</summary><div className="eg-exb"><p className="eg-note">بحمّل الأخبار...</p></div></details>;
  // No rows is one state, whatever else the file carries: the box says we have no news file, and a page that does carry a
  // disclosure line says it under that sentence instead of replacing it (QNBE is the only page in that shape).
  if (!pmItems.length) return <details className="eg-ex"><summary>آخر الأخبار</summary><div className="eg-exb"><p className="eg-note">{NO_NEWS}</p>{pm && pm.news_disclosure_ar ? <p className="eg-note">{pm.news_disclosure_ar}</p> : null}{ageLine ? <p className="eg-note" data-news-age="1">{ageLine}</p> : null}</div></details>;
  return <details className="eg-ex"><summary>{discLine}</summary><div className="eg-exb"><p className="eg-note">{pm && pm.news_as_of_ar ? <>{pm.news_as_of_ar}. {pm && pm.news_disclosure_ar}</> : pm && pm.news_disclosure_ar ? <>{pm.news_disclosure_ar}</> : NO_NEWS}</p>{ageLine ? <p className="eg-note" data-news-age="1">{ageLine}</p> : null}{pmItems.length ? pmItems.map((t: any, j: number) => <NC key={'nc' + j} t={t} src={pm.sources_ar} />) : null}</div></details>;
}
