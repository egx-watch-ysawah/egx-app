import React, { useEffect, useState } from 'react';
import { NEW, usePage } from './page';
import { discWords, newsTotal } from './news_count';

// "آخر الأخبار": reads news.json (written by the news agent, pushed by the app owner). Facts only, no interpretation.
type Item = { code: string; title: string; source: string; url?: string | null; published_at: string; status: 'confirmed' | 'reported'; note?: string | null };
let cache: Promise<any> | null = null;
const load = () => cache || (cache = fetch('news.json?t=' + Math.floor(Date.now() / 300000), { cache: 'no-store' }).then(r => { if (!r.ok) throw new Error('news'); return r.json(); }).catch(e => { cache = null; throw e; }));
const HOURS = 48;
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
const boxLine = (n: number, dateAr: string, words: (n: number) => string, none: string) => 'آخر الأخبار — ' + (n === 0 ? none : words(n) + (dateAr ? '، آخرها ' + dateAr : ''));

export function NewsBlock({ code }: { code: string }) {
  const [d, setD] = useState<any>(undefined);
  const [pm, setPm] = useState<any>(null);
  const pgN = usePage(code);
  useEffect(() => { setPm(pgN); }, [pgN]);
  useEffect(() => { let on = true; load().then(x => on && setD(x)).catch(() => on && setD(null)); return () => { on = false; }; }, []);
  const now = Date.now();
  const items: Item[] = d && Array.isArray(d.items) ? d.items.filter((x: Item) => x.code === code && now - Date.parse(x.published_at) <= HOURS * 3600e3 && Date.parse(x.published_at) <= now + 3600e3).sort((a: Item, b: Item) => Date.parse(b.published_at) - Date.parse(a.published_at)) : [];
  // The closed line carries the count and the newest item's own date, and falls back to the count alone
  // when the items carry no date rather than borrowing the pull stamp.
  const pmItems: any[] = pm && Array.isArray(pm.news_checks_ar) ? pm.news_checks_ar : [];
  const newestAr: string = pmItems.length && pmItems[0] && typeof pmItems[0].date_ar === 'string' ? pmItems[0].date_ar : '';
  // The header states the same number as the line on the technical tab: both call newsTotal, so a page cannot
  // show two counts for one thing. Three states, and the middle one must not lie in either direction: items
  // present is the total, nothing listed and nothing claimed by the total is a true empty, and a total with no
  // list is a partial write - that page shows no count at all rather than deny sixteen disclosures it cannot
  // list or claim sixteen while showing none.
  const discTot = newsTotal(pm);
  const discLine = pm && Array.isArray(pm.news_checks_ar)
    ? (pmItems.length ? boxLine(discTot > 0 ? discTot : pmItems.length, newestAr, discWords, 'مفيش إفصاحات حديثة')
      : discTot > 0 ? 'آخر الأخبار' : boxLine(0, '', discWords, 'مفيش إفصاحات حديثة'))
    : 'آخر الأخبار';
  // The press feed has three states, and the middle one is the trap: a file that has not been rewritten in
  // longer than the window it describes says nothing about the world, so "no items in 48 hours" there would
  // read as coverage when there is none. Its own stamp is the only honest thing it can offer, because the
  // claim is about the box. On the disclosure branch the reverse holds: the stamp is when we fetched and the
  // item's own date is when the thing happened, so the stamp is never allowed into that line.
  const stampAt = d && typeof d.as_of === 'string' ? Date.parse(d.as_of) : NaN;
  const newsLine = !d || !Array.isArray(d.items) ? 'آخر الأخبار'
    : items.length ? boxLine(items.length, arDay(items[0].published_at), itemAr, '')
    : !isFinite(stampAt) ? 'آخر الأخبار'
    : now - stampAt > HOURS * 3600e3 ? 'آخر الأخبار — الصندوق متأخر، آخر تحديث ' + arDay(d.as_of)
    : 'آخر الأخبار — مفيش بنود حديثة';
  if (NEW(code)) return <details className="eg-ex"><summary>{discLine}</summary><div className="eg-exb"><p className="eg-note">{pm && pm.news_as_of_ar ? <>{pm.news_as_of_ar}. {pm && pm.news_disclosure_ar}</> : d && d.as_of ? <>آخر تحديث لملف الأخبار: <bdi dir="ltr">{when(d.as_of)}</bdi>. مفيش فيه خبر للسهم ده في آخر 48 ساعة قبل التحديث ده (الفحص بالاسم، ممكن يفوت خبر). {pm && pm.news_disclosure_ar}</> : 'ملف الأخبار مش جاهز دلوقتي.'}</p>{pm && pm.news_checks_ar ? pm.news_checks_ar.map((t: any, j: number) => <NC key={'nc' + j} t={t} src={pm.sources_ar} />) : null}</div></details>;
  return <details className="eg-ex"><summary>{newsLine}</summary><div className="eg-exb">
    <p className="eg-use"><b>ده بيفيدك في إيه؟</b> تشوف اللي اتنشر عن الشركة في آخر 48 ساعة ومصدره، من غير تفسير.</p>
    {d === undefined ? <p className="eg-note">بحمّل الأخبار...</p>
      : d === null ? <p className="eg-note">لسه مش موجود: ملف الأخبار مش جاهز دلوقتي.</p>
      : items.length === 0 ? <p className="eg-note">مفيش أخبار في آخر 48 ساعة.</p>
      : <ul className="nw-l">{items.map((x, i) => <li key={i}>
          <b>{x.url ? <a href={x.url} target="_blank" rel="noreferrer">{wd(x.title)}</a> : wd(x.title)}</b>
          <small>{x.source} · <bdi dir="ltr">{when(x.published_at)}</bdi> · <em className={x.status === 'confirmed' ? 'nw-c' : 'nw-r'}>{x.status === 'confirmed' ? 'مؤكد من مصدر رسمي' : 'منشور في الصحافة، محتاج تأكيد'}</em></small>
          {x.note ? <p className="eg-note">{wd(x.note)}</p> : null}
        </li>)}</ul>}
    {d && d.as_of ? <p className="eg-note">آخر تحديث لملف الأخبار: <bdi dir="ltr">{when(Date.parse(d.as_of) > now ? new Date(now).toISOString() : d.as_of)}</bdi></p> : null}
  </div></details>;
}
