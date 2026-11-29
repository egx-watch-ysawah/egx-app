import { TeamBlock } from './scen';
import { NewsBlock } from './news';
import { useStudy, StudyLight, StudyLightFair } from './studyrest';
import { FairInline, FAIR6 } from './ui2026/FairSix';
import { FlowCombo } from './ui2026/FlowCombo';
import { StatusBanner, UsdNote, useCur, useStatus, useNty, useSV, unitPx, arD } from './ui2026/StockStatus';
const ComboOnly = ({ code }: { code: string }) => FAIR6.includes(code) ? null : <div className="sm fs-in"><FlowCombo k={code} /></div>;
const NMO: Record<string, string> = {"ORHD": "أوراسكوم للتنمية مصر", "EEP": "منصة مصر للتعليم", "NMIN": "النصر للتعدين", "OCAP": "أو جى كابيتال للاستثمارات ذات غرض الاستحواذ", "EGS370O1C013": "الشركة الوطنية للطباعة", "EGS65621C012": "النصر للإسكان والتعمير", "EGOTH": "المصرية العامة للسياحة والفنادق - إيجوث", "MITR": "مصر للسياحة", "NFCI": "النصر للأسمدة والصناعات الكيماوية", "CID": "تنمية الصناعات الكيماوية - سيد", "ALXD": "الإسكندرية للاستثمارات والتنمية العمرانية", "NBCC": "النصر للمباني والإنشاءات - ايجيكو", "TOUR": "التعمير السياحي", "MMHC": "المعمورة للتعمير والتنمية السياحية", "PMSC": "خدمات البترول البحرية", "ELAB": "المصرية لإنتاج الألكيل بنزين الخطي - إيلاب", "ENPI": "الهندسية للصناعات البترولية والكيماوية - إنبي"}; // official Arabic names where the feed has only English
import React, { useEffect, useMemo, useState } from 'react';
import { Link, useParams } from './shim';
import { RefreshBar } from './refresh';
import { useLivePrices, wildRow } from './livepx';
import { useLiveStore, quote, storeStamp } from './livestore';
import { inSessionNow, marketOpenNow } from './feed';
import { LivePrice } from './ui2026/LivePrice';
import { NEW } from './page';
import { xList } from './ui2026/ExplainLists';
import { ListHead, ListRow, ListNote, DayRange } from './ui2026/Lists';
import { useUni, UniSub } from './ui2026/Universe';
import { DecisionCard, CARD_ON } from './ui2026/DecisionCard';
// "باقي الأسهم": Starta symbols that are not in EGX 30, EGX 70 or the portfolio pages. Automatic data only, no review, no verdict.
const URL_STOCKS = 'https://startamarkets.com/api/v1/egx/stocks';
const URL_HIST = 'https://startamarkets.com/api/v1/egx/history/';
const PORT = ['MASR', 'BONY', 'HRHO', 'UNIP', 'PHAR', 'ORHD'];
const fmt = (v: number) => (v == null || !isFinite(v) ? '-' : v >= 1 ? v.toFixed(2) : v.toFixed(3));
const pc = (v: number) => (v > 0 ? '+' : '') + v.toFixed(2) + '%';
const big = (v: number) => { const a = Math.abs(v); return a >= 1e9 ? (v / 1e9).toFixed(2) + ' مليار' : a >= 1e6 ? (v / 1e6).toFixed(1) + ' مليون' : Math.round(v).toLocaleString('en-US'); };
const normQ = (s: string) => String(s || '').toLowerCase().replace(/[\u064B-\u0652\u0640]/g, '').replace(/[أإآٱ]/g, 'ا').replace(/ى/g, 'ي').replace(/ة/g, 'ه').trim();
const cairo = (iso: string) => { try { const d = new Date(iso); return d.toLocaleDateString('en-GB', { timeZone: 'Africa/Cairo', day: '2-digit', month: '2-digit' }) + ' ' + d.toLocaleTimeString('en-GB', { timeZone: 'Africa/Cairo', hour: '2-digit', minute: '2-digit' }); } catch { return ''; } };
const L = ({ children }: { children: React.ReactNode }) => <bdi dir="ltr">{children}</bdi>;
type Row = { symbol: string; name_ar: string; name_en: string; sector_name: string; last_price: number; prev_close: number; change_percent: number; volume: number; market_cap: number | null; pe_ratio?: number | null; pb_ratio?: number | null; high: number; low: number; open_price: number; high_52w: number | null; low_52w: number | null; as_of: string; is_stale: boolean };
type Data = { all: Row[]; mine: Set<string> };
let cache: Promise<Data> | null = null; let cacheAt = 0;
const load = (force = false): Promise<Data> => {
  if (!force && cache && Date.now() - cacheAt < 30000) return cache;
  cacheAt = Date.now();
  cache = Promise.all([
    fetch(URL_STOCKS + '?t=' + Date.now(), { cache: 'no-store' }).then(r => { if (!r.ok) throw 0; return r.json(); }),
    fetch('idx/index.json', { cache: 'no-store' }).then(r => r.json()).catch(() => null),
  ]).then(([s, ix]) => {
    if (!Array.isArray(s)) throw 0;
    const mine = new Set<string>(PORT);
    if (ix && Array.isArray(ix.rows)) ix.rows.forEach((r: any) => mine.add(r.code));
    return { all: s.filter((x: any) => x && x.symbol), mine };
  });
  cache.catch(() => { cache = null; });
  return cache;
};
function useData() {
  const [d, setD] = useState<Data | null>(null); const [err, setErr] = useState(false);
  useEffect(() => {
    let on = true;
    const go = (force = false) => load(force).then(x => { if (on) { setD(x); setErr(false); } }).catch(() => { if (on) setErr(true); });
    go();
    const h = () => go(true); window.addEventListener('egx-refresh', h);
    return () => { on = false; window.removeEventListener('egx-refresh', h); };
  }, []);
  return [d, err] as const;
}
const status = (r: Row) => r.is_stale ? 'آخر سعر قديم، ' + cairo(r.as_of) : (r as any)._vn ? '' : !(r.volume > 0) ? 'مفيش تداول في آخر لقطة' : '';
const Label = () => <p className="eg-note ot-lb"><b>بيانات آلية فقط، مش مراجَعة.</b> الأرقام من المصدر زي ما هي، من غير فحص قوائم ولا تحليل ولا رأي.</p>;

let UNP: Promise<Record<string, string>> | null = null;
// Arabic names for codes the feed does not carry, from the study files (names only).
const useUnNames = (): Record<string, string> | undefined => {
  const [m, setM] = useState<Record<string, string> | undefined>(undefined);
  useEffect(() => { let on = true; (UNP || (UNP = fetch('studies_rest/studies_rest/unavailable.json', { cache: 'no-store' }).then(r => (r.ok ? r.json() : [])).catch(() => []).then((a: any) => { const o: Record<string, string> = {}; if (Array.isArray(a)) a.forEach((r: any) => { if (r && r.code && r.name_ar) o[String(r.code).toUpperCase()] = r.name_ar; }); return o; }))).then(x => on && setM(x)); return () => { on = false; }; }, []);
  return m;
};
export function OthersList() {
  const lpf = useLivePrices(); const store = useLiveStore();
  const nty = useNty();
  const sv = useSV();
  const [d, err] = useData();
  const [q, setQ] = useState('');
  const U = useUni();
  const cap = U && U.ok ? 400 : 120; const nq0 = !!normQ(q);
  const unr = useUnNames();
  const rows = useMemo(() => {
    if (!d) return [];
    const nq = normQ(q);
    // Membership comes from universe.json; the feed only adds prices. Codes with no feed price become no-price rows.
    const feed: Record<string, Row> = {}; if (U && U.ok) for (const r of d.all) { const c = U.canon(r.symbol); if (!feed[c] || r.symbol === c) feed[c] = r; }
    const nameOf = (c: string) => NMO[c] || (unr && unr[c]) || '';
    const base: Row[] = U && U.ok ? [...U.sO].map(c => feed[c] ? { ...feed[c], symbol: c } : ({ symbol: c, name_ar: nameOf(c), name_en: (sv && sv.rows[c] && sv.rows[c].name) || (/^EGS/i.test(c) ? '' : c), last_price: 0, volume: 0 } as any as Row)) : d.all.filter(r => !d.mine.has(r.symbol) && r.last_price > 0 && r.symbol !== 'VLMR');
    // One price rule: in session a row shows the shared store's verified price and change; no verified price means no live number (never the raw feed value).
    const ses = inSessionNow();
    const based: Row[] = ses ? base.map(r => { const k = quote(store, r.symbol); if (!k || k.stale) return (r.last_price > 0 ? { ...r, _nq: true } : r) as any; if (k.over) return { ...r, _over: true } as any; // volume comes from the same source as the price shown; no matching volume means "-"
      const fvv = store.file && store.file.prices[r.symbol] ? store.file.prices[r.symbol].volume : undefined; const vol = k.src === 'Starta Markets' ? (r.last_price > 0 && Number.isFinite(r.volume) ? r.volume : null) : (Number.isFinite(fvv as number) ? fvv : null); return { ...r, last_price: k.price, change_percent: k.ch, volume: vol, _vn: vol === null, _q: k } as any; }) : base;
    const f = nq ? based.filter(r => (normQ(r.symbol) + ' ' + normQ(r.name_ar) + ' ' + normQ(r.name_en)).includes(nq)) : based;
    const wl = (r: Row) => (r as any)._over || (r as any)._nq || wildRow(lpf, r.symbol, r.change_percent) ? 1 : 0;
    return f.slice().sort((a, b) => wl(a) - wl(b) || (b.last_price * (b.volume || 0)) - (a.last_price * (a.volume || 0)) || String(a.name_ar || a.name_en || a.symbol).localeCompare(String(b.name_ar || b.name_en || b.symbol), 'ar'));
  }, [d, q, U, unr, sv, lpf, store.feed, store.file]);
  const lq = rows.map(r => (r as any)._q).filter((x: any) => x && !wildRow(lpf, '', x.ch)); const rbAt = lq.length ? (storeStamp(store) || lq.map((x: any) => x.ts || '').filter(Boolean).sort()[0]) : undefined; const rbSrc = lq.length ? (lq.some((x: any) => x.src !== 'Starta Markets') ? 'tv' : 'starta') as 'tv' | 'starta' : undefined;
  if (err && !d) return <div className="eg-pad"><h2 className="eg-h">باقي الأسهم</h2><p className="eg-note">مقدرتش أوصل للمصدر دلوقتي. جرب تاني بعد شوية.</p></div>;
  if (!d) return <div className="eg-pad"><h2 className="eg-h">باقي الأسهم</h2><p className="eg-note">بحمّل القايمة...</p></div>;
  const at = d.all.reduce((m, r) => (!r.is_stale && r.as_of > m ? r.as_of : m), '');
  // What a row displays, with the same conditions as the row below: na = no price shown; pct = a percent shown. Used by the closed count line so its numbers add up to the list.
  // The percent a row shows. In session: the store's change (_q) or the feed's. Closed: Starta's own change against its previous close, only when it matches last price and previous close, the row's snapshot date is the list's snapshot date, and it traded; otherwise price only.
  const cD = (iso: string) => { try { return new Date(iso).toLocaleDateString('en-CA', { timeZone: 'Africa/Cairo' }); } catch { return ''; } };
  const SDd = at ? cD(at) : '';
  const pctOf = (r: any): number | null => { if (r._q) return r.change_percent; const c = r.change_percent; if (c == null || !Number.isFinite(c)) return null; if (!(r.volume > 0) && !c) return null; if (!inSessionNow() && (!(r.prev_close > 0) || !(r.last_price > 0) || Math.abs(100 * (r.last_price / r.prev_close - 1) - c) > 0.05 || r.is_stale || !r.as_of || !at || Math.abs(+new Date(r.as_of) - +new Date(at)) > 60000)) return null; return c; };
  const disp = (r: any) => { const sr = sv && sv.rows[r.symbol]; const nt = !!(nty && nty[r.symbol]); const lag = !nt && sr && sr.status === 'feed_lag'; const sx = !nt && !lag && sr && typeof sr.last_close === 'number'; const npx = !nt && !lag && !sx && !(r.last_price > 0); const unv = !nt && !sx && !npx && !!r._nq; const wild = !nt && !sx && !npx && (!!r._over || wildRow(lpf, r.symbol, r.change_percent)); const hid = nt || sx || npx || wild || unv; const rq = r._q; const c = pctOf(r); return { na: nt || npx || wild || unv, pct: !hid && c != null }; };
  return <div className="eg-pad ix">
    <h2 className="eg-h">باقي الأسهم <span className="ix-n">{q ? '· نتايج البحث (' + rows.length + ')' : U && U.ok ? '(' + U.nO + ' سهم)' : ''}</span></h2>
    <UniSub u={U} />
    <Label />
    <RefreshBar none={inSessionNow() && !rbAt} at={rbAt} src={rbSrc} baseText="والتغيّر عن الإقفال السابق حسب Starta" />
    <label className="ix-search"><svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5" fill="none" stroke="currentColor" strokeWidth="2"/><path d="M15.5 15.5 21 21" stroke="currentColor" strokeWidth="2" strokeLinecap="round"/></svg><input type="search" value={q} onChange={e => setQ(e.target.value)} placeholder="ادخل رمز أو اسم الشركة" aria-label="بحث في باقي الأسهم" /></label>
    <ListNote line="آلي من المصدر، مش مراجَع، مش توصية. مرتبة بقيمة التداول." date={at ? cairo(at).slice(0, 5) : undefined}>
      <p>الأسهم دي مش في EGX 30 ولا EGX 70 ولا صفحات محفظتك. المصدر: Starta Markets{at ? '، آخر لقطة ' + cairo(at) : ''}. مرتبة بقيمة التداول.{!inSessionNow() ? ' بعد الإقفال: السعر لقطة ' + (at ? cairo(at) : '') + '، والتغيّر عن الإقفال السابق حسب Starta (المصدر مش بيدي تاريخه). السهم اللي لقطته بتاريخ تاني، أو مفيش تداول، بيظهر بالسعر بس.' : ''}</p>
      <p>الشريط الصغير في الصف = مدى اليوم (أقل وأعلى سعر) ونقطة آخر سعر. مفيش تاريخ أسعار لباقي الأسهم هنا، فمفيش خط تاريخي. لسه مش موجود = المصدر مش بيدي الرقم.</p>
    </ListNote>
    <p className="ls-lg"><b>الحجم:</b> عدد الأسهم اللي اتداولت.</p>
    <p className="chp-x">{xList.range}</p>
    {inSessionNow() && !nq0 ? (() => { const n = rows.filter(r => (r as any)._q && !wildRow(lpf, r.symbol, (r as any)._q.ch)).length; const rest = rows.length - n; return n > 0 ? <p className="eg-note" style={{ margin: '4px 0' }}>{n} من {rows.length} سهم عليهم {marketOpenNow() ? 'سعر لحظي دلوقتي' : 'آخر لقطة سعر (السوق قفل)'}{rest > 0 ? '، و' + rest + ' سهم مفيش ليهم سعر لحظي (بعضهم من غير سعر خالص)' : ''}.</p> : <p className="eg-note" style={{ margin: '4px 0' }}>مفيش أسعار لحظية دلوقتي، فمش بنعرض سعر ولا نسبة للأسهم دي.</p>; })() : null}{!inSessionNow() && !nq0 && rows.length > 0 ? (() => { const ds = rows.map(disp); const nP = ds.filter(x => !x.na && x.pct).length, nO = ds.filter(x => !x.na && !x.pct).length, nN = ds.filter(x => x.na).length; return <p className="eg-note" style={{ margin: '4px 0' }}>{nP} من {rows.length} سهم عليهم {at ? 'سعر لقطة ' + cairo(at) + ' ونسبة تغيّر عن الإقفال السابق حسب Starta' : 'آخر سعر ونسبة'}{nO ? '، و' + nO + ' بسعر من غير نسبة' : ''}{nN ? '، و' + nN + ' مفيش سعر ليهم' : ''}.</p>; })() : null}
    <ListHead mid="مدى اليوم" />
    {rows.length === 0 && <p className="eg-note">مفيش سهم بالاسم ده في الأسهم الباقية. جرب EGX 30 أو EGX 70.</p>}
    {rows.slice(0, cap).map(r => { const sr = sv && sv.rows[r.symbol]; const nt = !!(nty && nty[r.symbol]); const lag = !nt && sr && sr.status === 'feed_lag'; const sx = !nt && !lag && sr && typeof sr.last_close === 'number'; const npx = !nt && !lag && !sx && !(r.last_price > 0); const nl = !!(sr && sr.status === 'new_listing'); const st = (r as any)._q && (r as any)._q.lt && !nt && !sx ? 'آخر سعر تداول (مش بالضرورة النهارده)' : nt ? (nl ? 'إدراج جديد' : '') : npx ? '' : lag ? 'بيانات متأخرة' : sx ? (sr.status === 'temporary_listing_sme' ? 'مقيد مؤقتًا (SME)' : sv.lab(r.symbol)) : status(r); const unv = !nt && !sx && !npx && !!(r as any)._nq; const wild = !nt && !sx && !npx && (!!(r as any)._over || wildRow(lpf, r.symbol, r.change_percent)); const hid = nt || sx || npx || wild || unv; const rq = (r as any)._q; return <ListRow key={r.symbol} to={'/s/' + r.symbol} name={NMO[r.symbol] || r.name_ar || r.name_en} code={/^EGS/i.test(r.symbol) ? '' : r.symbol} badge={st ? { t: st, tone: 'gr' } : { t: 'بيانات آلية', tone: 'gr' }} spark={hid || (rq && rq.src !== 'Starta Markets') ? undefined : <DayRange lo={r.low} hi={r.high} last={r.last_price} />} price={nt || wild || unv ? undefined : sx ? <>{unitPx(sv, r.symbol, sr.last_close)}</> : r.last_price != null ? unitPx(sv, r.symbol, fmt(r.last_price)) : fmt(r.last_price)} chg={hid ? null : pctOf(r)} na={nt ? (nl ? 'إدراج جديد، مفيش سعر عندنا' : 'مقيد مؤقتًا ولسه ماتداولش') : npx ? 'مفيش سعر عندنا دلوقتي' : wild ? 'حركة اليوم أكبر من حد التداول، فمش بنعرض السعر ولا النسبة' : unv ? 'مفيش سعر متأكد منه دلوقتي' : undefined} volLine={hid ? (sx && sr.status === 'temporary_listing_sme' && sr.last_close_as_of ? <span style={{ fontSize: 11, color: '#a5aab2', whiteSpace: 'normal' }}>بيانات المصدر <bdi style={{ whiteSpace: 'nowrap' }}>{arD(sr.last_close_as_of)}</bdi></span> : undefined) : <span className="ls-c1"><bdi dir="ltr">{(r as any)._vn ? '-' : big(r.volume || 0)}</bdi> <bdi>سهم</bdi></span>} />; })}
    {rows.length > cap && <p className="eg-note">معروض أول {cap} سهم. اكتب في البحث عشان توصل لباقي الأسهم.</p>}
  </div>;
}

function HistChart({ code }: { code: string }) {
  const [h, setH] = useState<{ date: string; close: number }[] | null>(null); const [bad, setBad] = useState(false);
  useEffect(() => {
    let on = true; setH(null); setBad(false);
    fetch(URL_HIST + code, { cache: 'no-store' }).then(r => { if (!r.ok) throw 0; return r.json(); }).then(j => { if (!Array.isArray(j)) throw 0; const c = j.filter((x: any) => x && x.close > 0 && x.date).map((x: any) => ({ date: x.date, close: x.close })); on && setH(c.slice(-250)); }).catch(() => on && setBad(true));
    return () => { on = false; };
  }, [code]);
  if (bad) return <p className="eg-note">مقدرتش أحمل التاريخ من المصدر دلوقتي.</p>;
  if (!h) return <p className="eg-note">بحمّل التاريخ...</p>;
  if (h.length < 20) return <p className="eg-note">التاريخ المتاح قصير ({h.length} يوم)، فمفيش رسم.</p>;
  const v = h.map(x => x.close); const lo = Math.min(...v), hi = Math.max(...v);
  const pts = v.map((y, i) => (i / (v.length - 1) * 300).toFixed(1) + ',' + (88 - 80 * (y - lo) / ((hi - lo) || 1)).toFixed(1));
  const up = v[v.length - 1] >= v[0];
  return <div className="ot-ch">
    <svg viewBox="0 0 300 96" preserveAspectRatio="none" role="img" aria-label="رسم إقفال يومي"><path d={'M' + pts.join('L')} fill="none" stroke={up ? '#4cf0b0' : '#e58f9b'} strokeWidth="1.6" vectorEffect="non-scaling-stroke" /></svg>
    <div className="ot-ax"><span dir="ltr">{h[0].date}</span><span dir="ltr">{fmt(lo)} - {fmt(hi)}</span><span dir="ltr">{h[h.length - 1].date}</span></div>
    <p className="eg-note">إقفال يومي لآخر {h.length} جلسة (المصدر: Starta Markets). الخط بيوصف اللي حصل، مش توقع.</p>
  </div>;
}

const NA = (why: string) => <span className="na">لسه مش موجود <small>({why})</small></span>;
export function OtherFacts({ row: r, code }: { row: any; code?: string }) {
  const cur = useCur(String(code || (r && r.code) || ''));
  const own = !!(r && r.symbol && NEW(r.symbol));
  const m = (k: string, v: React.ReactNode, i?: React.ReactNode) => <div className="eg-m"><span>{k}</span><b>{v}</b>{i ? <i>{i}</i> : null}</div>;
  const in52 = r.high_52w && r.low_52w && r.high_52w > r.low_52w ? Math.round(100 * (r.last_price - r.low_52w) / (r.high_52w - r.low_52w)) : null;
  return <details className="eg-ex" open={false}><summary>أرقام السوق من المصدر · آلي، مش مراجَع</summary><div className="eg-exb">
    <p className="eg-use"><b>ده بيفيدك في إيه؟</b> تشوف حجم الشركة وسعر السهم بالنسبة لسنة كاملة{own ? '' : ' وبالنسبة لمضاعفات المصدر'}، من غير تحليل.</p>
    <p className="eg-note">آخر لقطة من المصدر: <L>{cairo(r.as_of)}</L>{r.is_stale ? '. السعر ده قديم، مفيش تحديث جديد من المصدر للسهم ده.' : '. متأخرة حتى 20 دقيقة.'} التغيّر يومي.</p>
    <div className="ot-g">
      {m('الحجم', <L>{big(r.volume || 0)}</L>, 'سهم')}
      {m('إقفال امبارح', <L>{fmt(r.prev_close)}</L>)}
      {m('أعلى / أقل اليوم', <L>{fmt(r.high)} / {fmt(r.low)}</L>)}
      {m('نطاق 52 أسبوع', r.high_52w && r.low_52w ? <L>{fmt(r.low_52w)} - {fmt(r.high_52w)}</L> : NA('المصدر مش بيدي النطاق'), in52 != null ? 'السعر عند ' + in52 + '% من النطاق' : undefined)}
      {m('القيمة السوقية', r.market_cap ? <L>{big(r.market_cap)}</L> : NA('المصدر مش بيدي القيمة السوقية للسهم ده'), r.market_cap && cur.word === 'جنيه' ? 'جنيه' : undefined)}
      {own ? null : m('مضاعف الربحية P/E', r.pe_ratio != null ? <L>{(+r.pe_ratio).toFixed(1)} مرة</L> : NA('المصدر مش بيدي المضاعف'))}
      {own ? null : m('السعر على القيمة الدفترية P/B', r.pb_ratio != null ? <L>{(+r.pb_ratio).toFixed(2)} مرة</L> : NA('المصدر مش بيدي المضاعف'))}
      {own ? null : m('القطاع (بالمصدر)', r.sector_name ? <L>{r.sector_name}</L> : NA('المصدر مش بيحدده'))}
    </div>
    <p className="eg-note">الأرقام دي من Starta Markets زي ما هي. مفيش مراجعة ولا مقارنة بقوائم الشركة.</p>
  </div></details>;
}

export function OtherLight({ code, row, reason, unNode }: { code: string; row: any; reason: string; unNode?: React.ReactNode }) {
  const study = useStudy(code);
  const cur = useCur(code);
  const nty = useStatus(code);
  const U = useUni();
  const UNn = useUnNames();
  const back = <Link className="eg-back" to="/others">← باقي الأسهم</Link>;
  if (U && U.ok && !(U.s30.has(U.canon(code)) || U.s70.has(U.canon(code)) || U.sO.has(U.canon(code))) && !FAIR6.includes(code)) return <div className="eg-pad">{back}<p className="eg-note">السهم ده مش موجود في قايمة الأسهم عندنا.</p></div>;
  if (code === 'VLMR') return <div className="eg-pad">{back}<p className="eg-note">السهم ده مش معروض في التطبيق.</p></div>;
  if (!row) return <div className="eg-pad">{back}
    <h2 className="eg-h">{NMO[code] || (UNn && UNn[code]) || (study && study.record.name) || (nty && nty.name) || ''} <L>{code}</L></h2>
    <LivePrice k={code} />
    <StatusBanner k={code} />
    <UsdNote k={code} />
    {CARD_ON.has(code) ? <DecisionCard code={code} /> : null}
    {unNode ? unNode : <p className="eg-note">مش معروض: {study ? 'سعر السوق والقراءة الفنية. ' : ''}{reason || (nty && nty.status === 'temporary_listing_sme' ? 'مفيش بيانات تداول حديثة.' : nty && nty.status === 'not_trading_yet' ? 'لسه ماتداولش فمفيش سعر.' : nty && nty.status === 'new_listing' ? 'مفيش سعر مؤكد عندنا للإدراج الجديد.' : 'مفيش بيانات للسهم ده.')}{study ? ' الدراسة المالية تحت من القوائم، مش مراجَعة.' : ''}</p>}
    <FairInline code={code} />
    <ComboOnly code={code} />
    {study ? <><StudyLight st={study} /><StudyLightFair st={study} /><TeamBlock code={code} /><NewsBlock code={code} /></> : null}</div>;
  if (nty && (nty.status === 'not_trading_yet' || nty.status === 'new_listing' || nty.status === 'temporary_listing_sme')) return <div className="eg-pad">{back}
    <h2 className="eg-h">{NMO[code] || row.name_ar || nty.name || row.name_en} <L>{code}</L></h2>
    <LivePrice k={code} />
    <StatusBanner k={code} />
    <UsdNote k={code} />
    {CARD_ON.has(code) ? <DecisionCard code={code} /> : null}
    <p className="eg-note">{nty.status === 'temporary_listing_sme' ? 'مفيش سعر حالي ولا تغيير ولا حجم.' : nty.status === 'new_listing' ? (typeof nty.last_close === 'number' && nty.last_close > 0 ? 'مفيش تغيير ولا حجم عندنا، لأن السعر من مصدر واحد.' : 'مفيش سعر ولا تغيير ولا حجم، لأن مفيش سعر مؤكد عندنا للإدراج الجديد.') : 'مفيش سعر ولا تغيير ولا حجم، لأن السهم لسه ماتداولش.'}</p>
    <FairInline code={code} />
  </div>;
  return <div className="eg-pad">{back}
    <h2 className="eg-h">{NMO[code] || row.name_ar || row.name_en} <L>{code}</L></h2>
    <LivePrice k={code} />
    <StatusBanner k={code} />
    <Label />
    <div className="ot-px"><b dir="ltr">{fmt(row.last_price)}</b><small>{cur.short}</small><span className={row.change_percent >= 0 ? 'u' : 'd'} dir="ltr">{row.change_percent >= 0 ? '▲' : '▼'} {Math.abs(row.change_percent || 0).toFixed(2)}%</span></div>
    <UsdNote k={code} />
    {CARD_ON.has(code) ? <DecisionCard code={code} /> : null}
    <p className="eg-note">مش معروض: القراءة الفنية والسيناريو والرسم. السبب: {reason}</p>
    <OtherFacts row={row} code={code} />
    <FairInline code={code} />
    <ComboOnly code={code} />
    {study ? <><StudyLight st={study} /><StudyLightFair st={study} /></> : null}
    <TeamBlock code={code} />
    <NewsBlock code={code} />
    <p className="eg-note">المصدر: <a href={'https://startamarkets.com/symbol/' + code} target="_blank" rel="noreferrer">Starta Markets</a>. مش نصيحة استثمار.</p>
  </div>;
}
