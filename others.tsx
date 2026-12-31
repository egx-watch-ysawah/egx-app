import { TeamBlock } from './scen_lazy';
import { NewsBlock } from './news';
import { useStudy, StudyLight, StudyLightFair } from './studyrest';
import { FairInline, FAIR6 } from './ui2026/FairSix';
import { FlowCombo } from './ui2026/FlowCombo';
import { PrelimPoint } from './prelim';
import { StatusBanner, UsdNote, useCur, useStatus, useNty, useSV, unitPx, arD } from './ui2026/StockStatus';
const ComboOnly = ({ code }: { code: string }) => FAIR6.includes(code) ? null : <div className="sm fs-in"><FlowCombo k={code} /></div>;
const NMO: Record<string, string> = {"ORHD": "أوراسكوم للتنمية مصر", "NMIN": "النصر للتعدين", "EGS370O1C013": "الشركة الوطنية للطباعة", "EGOTH": "المصرية العامة للسياحة والفنادق - إيجوث", "MITR": "مصر للسياحة", "NFCI": "النصر للأسمدة والصناعات الكيماوية", "NBCC": "النصر للمباني والإنشاءات - ايجيكو", "MMHC": "المعمورة للتعمير والتنمية السياحية"}; // official Arabic names where the feed has only English
import React, { useEffect, useMemo, useState } from 'react';
import { Link, useParams } from './shim';
import { RefreshBar } from './refresh';
import { useLivePrices, wildRow, IDXREF, FILE_STALE_MIN, heldTailAr, noPriceWhyAr } from './livepx';
import { useLiveStore, quote, storeStamp, cairoYMD } from './livestore';
import { loadStoreIndex } from './storeindex';
import { tvFinalWord } from './tvclose';
import { inSessionNow, marketOpenNow, marketPhaseNow, isTradingDay, CLOSE_SETTLED, predatesClose } from './feed';
import { LivePrice } from './ui2026/LivePrice';
import { PAGED } from './page';
import { xList } from './ui2026/ExplainLists';
import { ListHead, ListRow, ListNote, DayRange } from './ui2026/Lists';
import { useUni, UniSub } from './ui2026/Universe';
import { DecisionCard, CARD_ON } from './ui2026/DecisionCard';
import { DATA } from './data';
// "باقي الأسهم": symbols of live_prices.json that are not in EGX 30, EGX 70 or the portfolio pages. Automatic data only, no review, no verdict.
const PORT: string[] = Object.keys(DATA.stocks);
const fmt = (v: number) => (v == null || !isFinite(v) ? '-' : v >= 1 ? v.toFixed(2) : v.toFixed(3));
const pc = (v: number) => (v > 0 ? '+' : '') + v.toFixed(2) + '%';
const big = (v: number) => { const a = Math.abs(v); return a >= 1e9 ? (v / 1e9).toFixed(2) + ' مليار' : a >= 1e6 ? (v / 1e6).toFixed(1) + ' مليون' : Math.round(v).toLocaleString('en-US'); };
const normQ = (s: string) => String(s || '').toLowerCase().replace(/[\u064B-\u0652\u0640]/g, '').replace(/[أإآٱ]/g, 'ا').replace(/ى/g, 'ي').replace(/ة/g, 'ه').trim();
const cairo = (iso: string) => { try { const d = new Date(iso); return d.toLocaleDateString('en-GB', { timeZone: 'Africa/Cairo', day: '2-digit', month: '2-digit' }) + ' ' + d.toLocaleTimeString('en-GB', { timeZone: 'Africa/Cairo', hour: '2-digit', minute: '2-digit' }); } catch { return ''; } };
const L = ({ children }: { children: React.ReactNode }) => <bdi dir="ltr">{children}</bdi>;
type Row = { symbol: string; name_ar: string; name_en: string; sector_name: string; last_price: number; prev_close: number; change_percent: number; volume: number; market_cap: number | null; pe_ratio?: number | null; pb_ratio?: number | null; high: number; low: number; open_price: number; high_52w: number | null; low_52w: number | null; as_of: string; is_stale: boolean };
type Data = { all: Row[]; mine: Set<string> };
const status = (r: Row) => r.is_stale ? 'آخر سعر قديم، ' + cairo(r.as_of) : (r as any)._vn ? '' : !(r.volume > 0) ? 'مفيش تداول في آخر لقطة' : '';
// The banner says what the reader is looking at. On a page that also renders a study built from the statements, claiming
// there is no statement check and no analysis is false about the page the reader is on (AJWA, read on the live build 11 Dec 2026).
const Label = ({ study }: { study?: boolean }) => <p className="eg-note ot-lb"><b>بيانات آلية فقط، مش مراجَعة.</b> الأرقام من TradingView بدون مراجعة، {study ? 'والدراسة المالية تحت مبنية على القوائم، مش مراجَعة.' : 'من غير فحص قوائم ولا تحليل ولا رأي.'}</p>;

let UNP: Promise<Record<string, string>> | null = null;
// Arabic names for codes the feed does not carry, from the study files (names only).
const useUnNames = (): Record<string, string> | undefined => {
  const [m, setM] = useState<Record<string, string> | undefined>(undefined);
  useEffect(() => { let on = true; (UNP || (UNP = fetch('studies_rest/studies_rest/unavailable.json', { cache: 'no-store' }).then(r => (r.ok ? r.json() : [])).catch(() => []).then((a: any) => { const o: Record<string, string> = {}; const arr: any[] = Array.isArray(a) ? a : (a && Array.isArray(a.rows) ? a.rows : []); if (arr.length) arr.forEach((r: any) => { if (r && r.code && r.name_ar) o[String(r.code).toUpperCase()] = r.name_ar; }); return o; }))).then(x => on && setM(x)); return () => { on = false; }; }, []);
  return m;
};
// The store index (store/index.json): each code's close, previous close and session date from the store bars. Read here so a
// closed session prints that session's own close, not a feed quote taken before the close.
const useStoreRows = (): Record<string, any> | null => {
  const [m, setM] = useState<Record<string, any> | null>(null);
  useEffect(() => { let on = true; loadStoreIndex().then((si: any) => { if (on && si && si.rows && typeof si.rows === 'object') setM(si.rows); }); return () => { on = false; }; }, []);
  return m;
};
// A row with no price carries its own date. The reason «آخر إقفال مرجعي عندنا أقدم من 5 جلسات» names no date, so a reader
// has to open the card to learn when that close was. The date is the card's own price_date, the same number the stock page
// prints, fetched only for the codes whose reason is about an old close - so the row and the card cannot disagree.
// (main, 22 Dec 2026: a statement carries its own date; a row that borrows one is one refactor away from carrying none.)
const dmShort = (iso: string) => { const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso || ''); return m ? m[3] + '/' + m[2] : ''; };
// The key is the reason, and it is the same reason livepx.noPriceWhyAr turns into the sentence being replaced:
// a row is dated here because the reason that made it generic is the reason that says its close is old. That is
// agreement by construction, not by coincidence - a list of three codes would agree today and drift tomorrow.
const DATE_REASONS = new Set(['study_close_too_old', 'old_close', 'no_study_close']);
const useHeldDates = (lpf: any): Record<string, string> => {
  const codes = useMemo(() => { const hb = (lpf && lpf.held_back) || {}; return Object.keys(hb).filter((c) => DATE_REASONS.has(hb[c])).sort(); }, [lpf]);
  const [m, setM] = useState<Record<string, string>>({});
  const key = codes.join(',');
  useEffect(() => {
    if (!codes.length) return; let on = true;
    Promise.all(codes.map((c) => fetch('studies_rest/studies_rest/pb/' + c + '.json', { cache: 'no-store' }).then((r) => (r.ok ? r.json() : null)).catch(() => null)))
      .then((list) => { if (!on) return; const o: Record<string, string> = {}; list.forEach((d: any) => { const k = d && d.code ? String(d.code).toUpperCase() : ''; if (k && typeof d.price_date === 'string' && d.price_date) o[k] = d.price_date; }); setM(o); });
    return () => { on = false; };
  }, [key]);
  return m;
};
export function OthersList() {
  const lpf = useLivePrices(); const store = useLiveStore();
  const nty = useNty();
  const sv = useSV();
  const sIdx = useStoreRows();
  const hd = useHeldDates(lpf);
  const d0: Data | null = null; const err = true; // rows come from the shared live_prices.json store only
  const [q, setQ] = useState('');
  const U = useUni();
  // The list reads the rows of live_prices.json (the same snapshot the EGX lists use).
  const fbData = useMemo<Data | null>(() => { const f = store.file; if (!f || !f.prices || Object.keys(f.prices).length < 20) return null; const all: Row[] = []; for (const k of Object.keys(f.prices)) { const v: any = f.prices[k]; if (!v || !(v.price > 0)) continue; all.push({ symbol: k, name_ar: '', name_en: k, sector_name: '', last_price: v.price, prev_close: v.prev, change_percent: v.chg, volume: v.volume, market_cap: null, high: 0, low: 0, open_price: 0, high_52w: null, low_52w: null, as_of: f.fetched_at_utc, is_stale: (Date.now() - Date.parse(f.fetched_at_utc)) / 60000 > FILE_STALE_MIN } as any); } return { all, mine: new Set(PORT) }; }, [store.file]);
  const fb = !d0 && err && !!U && U.ok && !!fbData;
  const d: Data | null = d0 || (fb ? fbData : null);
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
    const pr = (v: number) => +(v >= 1 ? v.toFixed(2) : v.toFixed(3));
    const ff = store.file; const ft = ff && !ses ? cairoYMD(ff.fetched_at_utc) : null; const fOk = !!ft && isTradingDay(ft.y, ft.mo, ft.da) && ft.m >= CLOSE_SETTLED; // closed: the file snapshot counts only when it was stamped on a trading day at or after the day settled (14:25)
    const fsRow = (r: Row): Row => { if (!fOk || !ff || (ff.held_back && ff.held_back[r.symbol])) return r; const v: any = ff.prices[r.symbol]; if (!v || !(v.price > 0)) return r; const price = pr(v.price); const vol = Number.isFinite(v.volume) ? v.volume : 0; const ref = IDXREF[r.symbol];
      // A closed session's row prints that session's close. The feed's own quote can predate the close (the writer snapshots a delayed feed),
      // so a quote stamped before CLOSE_SETTLED (14:25, when the closing auction fixes the day's price) is not a close: the row takes the store's close for that session and the store's own previous close
      // for the change. No store row for that session means the row is left exactly as it was; nothing is substituted for a missing close.
      const qAtIso = (x: any) => (typeof x.ut === 'number' && x.ut > 0 ? new Date(x.ut * 1000).toISOString() : ff.fetched_at_utc); // the price's own time, the one clock the list names a quote by
      const qt = predatesClose(typeof v.ut === 'number' && v.ut > 0 ? new Date(v.ut * 1000).toISOString() : ff.fetched_at_utc); // the quote's own time, one rule with closedQuote and the card
      const sid: any = sIdx ? sIdx[r.symbol] : null;
      const sOk = !!(sid && String(sid.date || '') === String(v.date || '') && Number.isFinite(sid.close) && sid.close > 0);
      if (qt) { if (!sOk) {
        // The snapshot's quote is stamped before the 14:30 close (the feed is delayed), so it is not a close: the price stays a snapshot
        // price. The change is still real arithmetic against the snapshot's own previous close, so it is measured from it, with the same
        // checks the close path uses: the writer says has_ref false when it has no previous close, and the base must agree with the store's
        // own last close within 0.5%. The idx reference is only consulted when it is as fresh as the store; a stale index is not a base.
        const sref = sid && Number.isFinite(sid.close) && sid.close > 0 ? pr(sid.close) : null;
        const refFresh = !!(ref && sid && String(ref[1] || '') === String(sid.date || ''));
        if (v.has_ref === false || !(v.prev > 0) || (sref && Math.abs(v.prev / sref - 1) > 0.005) || (refFresh && Math.abs(v.prev / pr(ref[0]) - 1) > 0.005)) return { ...r, last_price: price, change_percent: NaN, volume: vol, as_of: qAtIso(v), is_stale: false, _fs: true } as any;
        const chp = 100 * (price / pr(v.prev) - 1); if (Math.abs(chp) > 20.5) return { ...r, _over: true } as any;
        return { ...r, last_price: price, prev_close: pr(v.prev), change_percent: chp, volume: vol, as_of: qAtIso(v), is_stale: false, _fs: true } as any; }const sc = pr(sid.close); const spv = Number.isFinite(sid.prev_close) && sid.prev_close > 0 ? pr(sid.prev_close) : null; const sch = spv ? 100 * (sc / spv - 1) : NaN; if (Math.abs(sch) > 10.5) return { ...r, _over: true } as any; return { ...r, last_price: sc, prev_close: spv ?? r.prev_close, change_percent: sch, volume: vol, as_of: qAtIso(v), is_stale: false, _fs: true } as any; }
      if (v.has_ref === false || !(v.prev > 0) || (ref && Math.abs(v.prev / ref[0] - 1) > 0.005)) return { ...r, last_price: price, change_percent: NaN, volume: vol, as_of: qAtIso(v), is_stale: false, _fs: true } as any; const ch = 100 * (price / pr(v.prev) - 1); if (Math.abs(ch) > 10.5) return { ...r, _over: true } as any; return { ...r, last_price: price, prev_close: pr(v.prev), change_percent: ch, volume: vol, as_of: qAtIso(v), is_stale: false, _fs: true } as any; };
    const based: Row[] = !ses ? base.map(fsRow) : ses ? base.map(r => { const k = quote(store, r.symbol); if (!k || k.stale) return (r.last_price > 0 ? { ...r, _nq: true } : r) as any; if (k.over) return { ...r, _over: true } as any; // volume comes from the same source as the price shown; no matching volume means "-"
      const fvv = store.file && store.file.prices[r.symbol] ? store.file.prices[r.symbol].volume : undefined; const vol = k.src === 'Starta Markets' ? (r.last_price > 0 && Number.isFinite(r.volume) ? r.volume : null) : (Number.isFinite(fvv as number) ? fvv : null); return { ...r, last_price: k.price, change_percent: k.ch, volume: vol, _vn: vol === null, _q: k } as any; }) : base;
    const f = nq ? based.filter(r => (normQ(r.symbol) + ' ' + normQ(r.name_ar) + ' ' + normQ(r.name_en)).includes(nq)) : based;
    const wl = (r: Row) => (r as any)._over || (r as any)._nq || wildRow(lpf, r.symbol, r.change_percent) ? 1 : 0;
    return f.slice().sort((a, b) => wl(a) - wl(b) || (b.last_price * (b.volume || 0)) - (a.last_price * (a.volume || 0)) || String(a.name_ar || a.name_en || a.symbol).localeCompare(String(b.name_ar || b.name_en || b.symbol), 'ar'));
  }, [d, q, U, unr, sv, lpf, sIdx, store.feed, store.file]);
  // The list's own time is the oldest price time it shows, never the writer's file stamp: the stamp says when the file was read, which is a build fact, not a quote time.
  // THE LIST'S STAMP IS THE FILE'S READ, NOT A ROW'S DATE (main, 31 December 2026). This sentence used to print
  // `atF`, the OLDEST as_of among rows that carry a TradingView snapshot, as "the snapshot this list came from", while
  // the freshness clause beside it computed from the file stamp - two moments in one sentence, and on the 129-stock
  // page one old row dragged the date a reader saw backwards. A per-row snapshot date belongs against the row, where
  // the row's own details print it; the list speaks for the file it was read from.
  const nFs = rows.filter(r => (r as any)._fs).length; const atF = nFs > 0 ? rows.map(r => ((r as any)._fs ? String(r.as_of || '') : '')).filter(Boolean).sort()[0] || '' : '';
  const lq = rows.map(r => (r as any)._q).filter((x: any) => x && !wildRow(lpf, '', x.ch)); const rbAt = lq.length ? (storeStamp(store) || lq.map((x: any) => x.ts || '').filter(Boolean).sort()[0]) : (atF || undefined); const rbSrc = lq.length ? (lq.some((x: any) => x.src !== 'Starta Markets') ? 'tv' : 'starta') as 'tv' | 'starta' : atF ? 'tv' as const : undefined;
  if (!d && store.file) return <div className="eg-pad"><h2 className="eg-h">باقي الأسهم</h2><p className="eg-note">لقطة الأسعار مش جاهزة دلوقتي. جرب تاني بعد شوية.</p></div>;
  if (!d) return <div className="eg-pad"><h2 className="eg-h">باقي الأسهم</h2><p className="eg-note">بحمّل القايمة...</p></div>;
  const at = d.all.reduce((m, r) => (!r.is_stale && r.as_of > m ? r.as_of : m), '');
  // What a row displays, with the same conditions as the row below: na = no price shown; pct = a percent shown. Used by the closed count line so its numbers add up to the list.
  // The percent a row shows. In session: the store's change (_q) or the feed's. Closed: Starta's own change against its previous close, only when it matches last price and previous close, the row's snapshot date is the list's snapshot date, and it traded; otherwise price only.
  const cD = (iso: string) => { try { return new Date(iso).toLocaleDateString('en-CA', { timeZone: 'Africa/Cairo' }); } catch { return ''; } };
  const SDd = at ? cD(at) : '';
  const pctOf = (r: any): number | null => { if (r._q) return r.change_percent; if (r._fs) { const c0 = r.change_percent; if (c0 == null || !Number.isFinite(c0) || (!(r.volume > 0) && !c0)) return null; return c0; } const c = r.change_percent; if (c == null || !Number.isFinite(c)) return null; if (!(r.volume > 0) && !c) return null; if (!inSessionNow() && (!(r.prev_close > 0) || !(r.last_price > 0) || Math.abs(100 * (r.last_price / r.prev_close - 1) - c) > 0.05 || r.is_stale || !r.as_of || !at || Math.abs(+new Date(r.as_of) - +new Date(at)) > 60000)) return null; return c; };
  const disp = (r: any) => { const sr = sv && sv.rows[r.symbol]; const nt = !!(nty && nty[r.symbol]); const lag = !nt && sr && sr.status === 'feed_lag'; const sx = !nt && !lag && sr && typeof sr.last_close === 'number'; const npx = !nt && !lag && !sx && !(r.last_price > 0); const unv = !nt && !sx && !npx && !!r._nq; const wild = !nt && !sx && !npx && (!!r._over || wildRow(lpf, r.symbol, r.change_percent)); const hid = nt || sx || npx || wild || unv; const rq = r._q; const c = pctOf(r); return { na: nt || npx || wild || unv, pct: !hid && c != null, fs: !!r._fs }; };
  // A row the writer flagged prev_mismatch keeps its price and prints no change; the clause says why, so the reader is not left guessing.
  // GMCI renders here (باقي الأسهم), not on the EGX 30 or EGX 70 tabs, where prev_mismatch rows are out of the ranking.
  const prevMismatch = (c: string): boolean => (((lpf as any) && (lpf as any).prev_mismatch) || []).map((x: any) => String(x).toUpperCase()).includes(String(c).toUpperCase());
  return <div className="eg-pad ix">
    <h2 className="eg-h">باقي الأسهم <span className="ix-n">{q ? '· نتايج البحث (' + rows.length + ')' : U && U.ok ? '(' + U.nO + ' سهم)' : ''}</span></h2>
    <UniSub u={U} />
    <Label />
    <RefreshBar tvOnly={(!!atF && !inSessionNow()) || (fb && rbSrc === 'tv' && !!rbAt)} none={inSessionNow() && !rbAt} at={rbAt} src={rbSrc} baseText={atF && !inSessionNow() ? "والتغيّر عن الإقفال السابق حسب TradingView" : "والتغيّر عن الإقفال السابق حسب TradingView"} />
    {fb && store.file ? <p className="eg-note" style={{ margin: '4px 0' }}>القايمة دي من ملف الأسعار اللي قريناه {cairo(store.file.fetched_at_utc)}{(Date.now() - Date.parse(store.file.fetched_at_utc)) / 60000 > FILE_STALE_MIN ? '، وفيه لقطة أحدث لسه ماوصلتش.' : ' (متأخرة 15 دقيقة).'} تاريخ لقطة كل سهم مطبوع في تفاصيله. التغيّر عن الإقفال السابق في نفس الملف، والسهم من غير سعر مرجعي بيظهر بالسعر بس.</p> : null}
    <label className="ix-search"><svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5" fill="none" stroke="currentColor" strokeWidth="2"/><path d="M15.5 15.5 21 21" stroke="currentColor" strokeWidth="2" strokeLinecap="round"/></svg><input type="search" value={q} onChange={e => setQ(e.target.value)} placeholder="ادخل رمز أو اسم الشركة" aria-label="بحث في باقي الأسهم" /></label>
    <ListNote line="آلي من المصدر، مش مراجَع، مش توصية. مرتبة بقيمة التداول." date={at ? cairo(at).slice(0, 5) : undefined}>
      <p>الأسهم دي مش في EGX 30 ولا EGX 70 ولا صفحات محفظتك. المصدر: {store.file && store.file.fetched_at_utc ? 'TradingView، القايمة اتقرت ' + cairo(store.file.fetched_at_utc) : 'TradingView' + (at ? '، آخر لقطة ' + cairo(at) : '')}. مرتبة بقيمة التداول.{!inSessionNow() && !atF ? ' بعد الإقفال: السعر ' + (tvFinalWord(at) || 'لقطة ' + (at ? cairo(at) : '')) + '، والتغيّر عن الإقفال السابق حسب TradingView (المصدر مش بيدي تاريخه). السهم اللي لقطته بتاريخ تاني، أو مفيش تداول، بيظهر بالسعر بس.' : ''}</p>
      <p>الشريط الصغير في الصف = مدى اليوم (أقل وأعلى سعر) ونقطة آخر سعر، وبيظهر بس لما المدى والسعر من نفس المصدر. مفيش تاريخ أسعار لباقي الأسهم هنا، فمفيش خط تاريخي. لسه مش موجود = المصدر مش بيدي الرقم.</p>
    </ListNote>
    <p className="ls-lg"><b>الحجم:</b> عدد الأسهم اللي اتداولت.</p>
    <p className="chp-x">{xList.range}</p>
    {inSessionNow() && !nq0 ? (() => { const n = rows.filter(r => (r as any)._q && !wildRow(lpf, r.symbol, (r as any)._q.ch)).length; const rest = rows.length - n; return n > 0 ? <p className="eg-note" style={{ margin: '4px 0' }}>{n} من {rows.length} سهم عليهم {marketOpenNow() ? 'سعر متأخر 15 دقيقة' : 'آخر لقطة سعر (السوق قفل)'}{rest > 0 ? '، و' + rest + ' سهم مفيش ليهم سعر دلوقتي' + heldTailAr(lpf, rest) : ''}.</p> : <p className="eg-note" style={{ margin: '4px 0' }}>مفيش أسعار دلوقتي، فمش بنعرض سعر ولا نسبة للأسهم دي.</p>; })() : null}{!inSessionNow() && !nq0 && rows.length > 0 ? (() => { const ds = rows.map(disp); const nP = ds.filter(x => !x.na && x.pct).length, nPf = ds.filter(x => !x.na && x.pct && x.fs).length, nO = ds.filter(x => !x.na && !x.pct).length, nN = ds.filter(x => x.na).length; const bits: string[] = []; if (nP) bits.push(nP + ' سهم بسعر ونسبة تغيّر عن الإقفال السابق' + (atF && nPf === nP ? ' (لقطة ' + cairo(atF) + '، TradingView)' : atF ? ' (' + nPf + ' من TradingView لقطة ' + cairo(atF) + '، و' + (nP - nPf) + ' من لقطة ' + (at ? cairo(at) : '') + ')' : at ? ' (لقطة ' + cairo(at) + '، TradingView، من ملف الأسعار)' : '')); if (nO) bits.push(nO + ' سهم بسعر من غير نسبة (مفيش إقفال سابق مطابق في الملف، أو مفيش تداول)' + (atF && !nP ? '، لقطة ' + cairo(atF) + ' من TradingView' : '')); if (nN) bits.push(nN + ' سهم مفيش سعر ليهم'); return <p className="eg-note" style={{ margin: '4px 0' }}>من {rows.length} سهم: {bits.join('، ')}.</p>; })() : null}
    <p className="eg-note" style={{ margin: '4px 0' }}>التغيّر في القايمة دي محسوب عن الإقفال السابق اللي في نفس مصدر السعر (TradingView)؛ ولو للسهم إقفال رسمي عندنا، التغيّر بيبقى عنه.</p>
    <ListHead mid="مدى اليوم" />
    {rows.length === 0 && <p className="eg-note">مفيش سهم بالاسم ده في الأسهم الباقية. جرب EGX 30 أو EGX 70.</p>}
    {rows.slice(0, cap).map(r => { const sr = sv && sv.rows[r.symbol]; const nt = !!(nty && nty[r.symbol]); const lag = !nt && sr && sr.status === 'feed_lag'; const sx = !nt && !lag && sr && typeof sr.last_close === 'number'; const npx = !nt && !lag && !sx && !(r.last_price > 0); const nl = !!(sr && sr.status === 'new_listing'); const st = (r as any)._q && (r as any)._q.lt && !nt && !sx ? 'آخر سعر تداول (مش بالضرورة النهارده)' : nt ? (nl ? 'إدراج جديد' : '') : npx ? '' : lag ? 'بيانات متأخرة' : sx ? (sr.status === 'temporary_listing_sme' ? 'مقيد مؤقتًا (SME)' : sv.lab(r.symbol)) : status(r); const unv = !nt && !sx && !npx && !!(r as any)._nq; const wild = !nt && !sx && !npx && (!!(r as any)._over || wildRow(lpf, r.symbol, r.change_percent)); const hid = nt || sx || npx || wild || unv; const rq = (r as any)._q; return <ListRow key={r.symbol} to={'/s/' + r.symbol} name={NMO[r.symbol] || r.name_ar || r.name_en} code={/^EGS/i.test(r.symbol) ? '' : r.symbol} /* The day-range bar needs an intraday low and high from the same source as the price in the same row. The prices here come from live_prices.json (TradingView), which carries price, change, chg_abs, prev and volume and no low/high; the row's low/high are the Starta snapshot, so drawing the bar would put a Starta range beside a TradingView price. To fill the gap the live file itself has to carry the day's low and high from the same read, not a second source.
       The status badge prints only when there is a status: an empty status used to fall back to a fixed phrase on every healthy row. */
      badge={st ? { t: st, tone: 'gr' } : null} spark={hid || (r as any)._fs || (rq && rq.src !== 'Starta Markets') ? undefined : <DayRange lo={r.low} hi={r.high} last={r.last_price} />} price={nt || wild || unv ? undefined : sx ? <>{unitPx(sv, r.symbol, sr.last_close)}</> : r.last_price != null ? unitPx(sv, r.symbol, fmt(r.last_price)) : fmt(r.last_price)} chg={hid ? null : pctOf(r)} na={nt ? (nl ? 'إدراج جديد، مفيش سعر عندنا' : 'مقيد مؤقتًا ولسه ماتداولش') : npx ? (hd[r.symbol] ? 'مفيش سعر: آخر إقفال ' + dmShort(hd[r.symbol]) : noPriceWhyAr(lpf, r.symbol) ? 'مفيش سعر: ' + noPriceWhyAr(lpf, r.symbol) : 'مفيش سعر عندنا دلوقتي') : wild ? 'حركة اليوم أكبر من حد التداول، فمش بنعرض السعر ولا النسبة' : unv ? 'مفيش سعر متأكد منه دلوقتي' : undefined} volLine={hid ? (sx && sr.status === 'temporary_listing_sme' && sr.last_close_as_of ? <span style={{ fontSize: 11, color: '#a5aab2', whiteSpace: 'normal' }}>بيانات المصدر <bdi style={{ whiteSpace: 'nowrap' }}>{arD(sr.last_close_as_of)}</bdi></span> : undefined) : <span className="ls-c1"><bdi dir="ltr">{(r as any)._vn ? '-' : big(r.volume || 0)}</bdi> <bdi>سهم</bdi></span>} extra={!hid && pctOf(r) == null && r.last_price > 0 && prevMismatch(r.symbol) ? <em className="eg-note" style={{ fontStyle: 'normal', fontSize: 12 }}>من غير نسبة، لأن إقفال المصدر مش مطابق لآخر إقفال عندنا</em> : undefined} />; })}
    {rows.length > cap && <p className="eg-note">معروض أول {cap} سهم. اكتب في البحث عشان توصل لباقي الأسهم.</p>}
  </div>;
}

function HistChart({ code }: { code: string }) {
  const [h, setH] = useState<{ date: string; close: number }[] | null>(null); const [bad, setBad] = useState(false);
  useEffect(() => {
    let on = true; setH(null); setBad(false);
    fetch('idx/' + code + '.json', { cache: 'no-store' }).then(r => { if (!r.ok) throw 0; return r.json(); }).then(j => { if (!j || !Array.isArray(j.bars)) throw 0; const c = j.bars.filter((x: any) => Array.isArray(x) && x[4] > 0 && x[0]).map((x: any) => ({ date: String(x[0]), close: x[4] })); on && setH(c.slice(-250)); }).catch(() => on && setBad(true));
    return () => { on = false; };
  }, [code]);
  if (bad) return <p className="eg-note">مفيش تاريخ أسعار للسهم ده في ملفاتنا لسه.</p>;
  if (!h) return <p className="eg-note">بحمّل التاريخ...</p>;
  if (h.length < 20) return <p className="eg-note">التاريخ المتاح قصير ({h.length} يوم)، فمفيش رسم.</p>;
  const v = h.map(x => x.close); const lo = Math.min(...v), hi = Math.max(...v);
  const pts = v.map((y, i) => (i / (v.length - 1) * 300).toFixed(1) + ',' + (88 - 80 * (y - lo) / ((hi - lo) || 1)).toFixed(1));
  const up = v[v.length - 1] >= v[0];
  return <div className="ot-ch">
    <svg viewBox="0 0 300 96" preserveAspectRatio="none" role="img" aria-label="رسم إقفال يومي"><path d={'M' + pts.join('L')} fill="none" stroke={up ? '#4cf0b0' : '#e58f9b'} strokeWidth="1.6" vectorEffect="non-scaling-stroke" /></svg>
    <div className="ot-ax"><span dir="ltr">{h[0].date}</span><span dir="ltr">{fmt(lo)} - {fmt(hi)}</span><span dir="ltr">{h[h.length - 1].date}</span></div>
    <p className="eg-note">إقفال يومي لآخر {h.length} جلسة (من ملف الإقفال في التطبيق). الخط بيوصف اللي حصل، مش توقع.</p>
  </div>;
}

const NA = (why: string) => <span className="na">لسه مش موجود <small>({why})</small></span>;
export function OtherFacts({ row: r, code }: { row: any; code?: string }) {
  const cur = useCur(String(code || (r && r.code) || ''));
  const own = !!(r && r.symbol && PAGED(r.symbol));
  const m = (k: string, v: React.ReactNode, i?: React.ReactNode) => <div className="eg-m"><span>{k}</span><b>{v}</b>{i ? <i>{i}</i> : null}</div>;
  const in52 = r.high_52w && r.low_52w && r.high_52w > r.low_52w ? Math.round(100 * (r.last_price - r.low_52w) / (r.high_52w - r.low_52w)) : null;
  return <details className="eg-ex" open={false}><summary>أرقام السوق من المصدر · آلي، مش مراجَع</summary><div className="eg-exb">
    <p className="eg-use"><b>ده بيفيدك في إيه؟</b> تشوف حجم الشركة وسعر السهم بالنسبة لسنة كاملة{own ? '' : ' وبالنسبة لمضاعفات المصدر'}، من غير تحليل.</p>
    <p className="eg-note">آخر لقطة من TradingView: <L>{cairo(r.as_of)}</L>{r.is_stale ? '. السعر ده قديم، مفيش تحديث جديد من المصدر للسهم ده.' : '. متأخرة حتى 20 دقيقة.'} التغيّر يومي.</p>
    <div className="ot-g">
      {m('الحجم', <L>{big(r.volume || 0)}</L>, 'سهم')}
      {m('إقفال امبارح', r.prev_close > 0 ? <L>{fmt(r.prev_close)}</L> : NA('مش في اللقطة'))}
      {m('أعلى / أقل اليوم', r.high > 0 && r.low > 0 ? <L>{fmt(r.high)} / {fmt(r.low)}</L> : NA('مش في اللقطة'))}
      {m('نطاق 52 أسبوع', r.high_52w && r.low_52w ? <L>{fmt(r.low_52w)} - {fmt(r.high_52w)}</L> : NA('المصدر مش بيدي النطاق'), in52 != null ? 'السعر عند ' + in52 + '% من النطاق' : undefined)}
      {m('القيمة السوقية', r.market_cap ? <L>{big(r.market_cap)}</L> : NA('المصدر مش بيدي القيمة السوقية للسهم ده'), r.market_cap && cur.word === 'جنيه' ? 'جنيه' : undefined)}
      {own ? null : m('مضاعف الربحية P/E', r.pe_ratio != null ? <L>{(+r.pe_ratio).toFixed(1)} مرة</L> : NA('المصدر مش بيدي المضاعف'))}
      {own ? null : m('السعر على القيمة الدفترية P/B', r.pb_ratio != null ? <L>{(+r.pb_ratio).toFixed(2)} مرة</L> : NA('المصدر مش بيدي المضاعف'))}
      {own ? null : m('القطاع (بالمصدر)', r.sector_name ? <L>{r.sector_name}</L> : NA('المصدر مش بيحدده'))}
    </div>
    <p className="eg-note">الأرقام دي من TradingView بدون مراجعة. مفيش مقارنة بقوائم الشركة.</p>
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
    {unNode ? null : <PrelimPoint code={code} status={nty ? nty.status : undefined} />}
    {unNode ? unNode : <p className="eg-note">مش معروض: {study ? 'سعر السوق والقراءة الفنية. ' : ''}{(nty && nty.status === 'not_trading_yet' ? 'لسه ماتداولش فمفيش سعر.' : nty && nty.status === 'no_trades_in_data' ? 'مفيش تداول في بياناتنا.' : nty && nty.status === 'halted' ? 'السهم موقوف عن التداول، فمفيش شارت ولا مؤشرات.' : '') || reason || (nty && nty.status === 'temporary_listing_sme' ? 'مفيش بيانات تداول حديثة.' : nty && nty.status === 'not_trading_yet' ? 'لسه ماتداولش فمفيش سعر.' : nty && nty.status === 'new_listing' ? 'مفيش سعر مؤكد عندنا للإدراج الجديد.' : 'مفيش بيانات للسهم ده.')}{study ? ' الدراسة المالية تحت من القوائم، مش مراجَعة.' : ''}</p>}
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
    <Label study={!!study} />
    <div className="ot-px"><b dir="ltr">{fmt(row.last_price)}</b><small>{cur.short}</small>{Number.isFinite(row.change_percent) && row.prev_close > 0 ? <span className={row.change_percent >= 0 ? 'u' : 'd'} dir="ltr">{row.change_percent >= 0 ? '▲' : '▼'} {Math.abs(row.change_percent).toFixed(2)}%</span> : <small>السعر بس</small>}</div>
    <UsdNote k={code} />
    {CARD_ON.has(code) ? <DecisionCard code={code} /> : null}
    <p className="eg-note">مش معروض: القراءة الفنية والسيناريو والرسم. السبب: {reason}</p>
    <OtherFacts row={row} code={code} />
    <FairInline code={code} />
    <ComboOnly code={code} />
    {study ? <><StudyLight st={study} /><StudyLightFair st={study} /></> : null}
    <TeamBlock code={code} />
    <NewsBlock code={code} />
    <p className="eg-note">المصدر: لقطة TradingView وملفات الإقفال في التطبيق. مش نصيحة استثمار.</p>
  </div>;
                                                                                                                                                                                                                                                                                                    }
