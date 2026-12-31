import { getIndex } from '../sharedidx';
import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { fetchEgx30Q, EGX30_URL } from '../egx30';
import { inSessionNow, marketOpenNow, CLOSE_SETTLED, baseCloseDate, lastPricedDate } from '../feed';
import { xHome } from './Explain';
import { PrelimTag } from '../prelim';
import { MarketClock } from './MarketClock';
import { RangeCard, dmy } from './RangeCard';
import { OpportunityCard } from './OpportunityCard';
import { useUni, UniSub } from './Universe';
import { useLiveStore, overlayRows, useStoreReady } from '../livestore';
import { useTvFile, tvCov, tvPhrase, tvAllFinalWord } from '../tvclose';
import { useLivePrices, marketCountAr, useFeedHealth, FEED_FAIL_LIMIT, ageMin } from '../livepx';
import { delayFor } from './LivePrice';
import { PriceStale, valueDay } from './PriceStale';

const INDICES_URL = 'https://raw.githubusercontent.com/egx-watch-ysawah/egx-app/main/indices.json';
const fin = (x: any): x is number => typeof x === 'number' && isFinite(x);
const sg = (v: number, d = 2) => (v > 0 ? '+' : v < 0 ? 'ناقص ' : '') + Math.abs(v).toFixed(d);
const cairoDate = (iso: string) => { try { if (isNaN(+new Date(iso))) return ''; return new Date(iso).toLocaleDateString('en-GB', { timeZone: 'Africa/Cairo', day: '2-digit', month: '2-digit', year: 'numeric' }); } catch { return ''; } };

// Home market panel. Every number comes from idx/index.json (all rows share one session date) and indices.json.
export const LC_FILES = ['last_close_fallback.json', 'last_close.json'];
let LC_P: Promise<any> | null = null;
export const getLc = (): Promise<any> => LC_P || (LC_P = LC_FILES.reduce((p: Promise<any>, f) => p.then(x => x || fetch(f, { cache: 'no-store' }).then(r => (r.ok ? r.json() : null)).catch(() => null)), Promise.resolve(null)));
export const FLAG: Record<string, string> = { 'single-source': 'مصدر واحد', single: 'مصدر واحد', unconfirmed: 'غير مؤكد' };
const fixN = (n: any) => typeof n === 'string' ? n.replace(/للادوية/g, 'للأدوية') : n;
export function HomePanel() {
  const U = useUni();
  const lpf = useLivePrices();
  const MK = marketCountAr(lpf, U && U.ok ? U.total : undefined); // the whole market: the total and how many carry a price, so the 99-of-99 above is not read as the market
  const [lc, setLc] = useState<any>(null);
  useEffect(() => { let on = true; getLc().then(l => on && setLc(l)); return () => { on = false; }; }, []);
  const flag = (code: string, rowDate?: any) => { const sd = lc && lc.session_date ? String(lc.session_date).slice(0, 10) : ''; const rd = rowDate ? String(rowDate).slice(0, 10) : ''; if (!sd || !rd || sd !== rd) return null; const st = lc && lc.stocks && lc.stocks[code] && lc.stocks[code].status; return st && st !== 'confirmed' ? (FLAG[st] || null) : null; }; // a status outside the known map prints nothing: 'غير مؤكد' is itself a claim
  const [ix, setIx] = useState<any>(null);
  const [statDone, setStatDone] = useState(false); // the tiles wait for the published file (up to 5 s) so the first read shows the same value as every later read
  useEffect(() => { const t = setTimeout(() => setStatDone(true), 5000); return () => clearTimeout(t); }, []);
  const [stat, setStat] = useState<any>(null); // static indices.json, read on its own so the live egx30 quote never drops indices.egx70
  useEffect(() => { let on = true; const go = () => fetch(INDICES_URL + '?t=' + Date.now(), { cache: 'no-store' }).then(r => (r.ok ? r.json() : null)).catch(() => null).then(x => { if (on) { if (x) setStat(x); setStatDone(true); } }); go(); window.addEventListener('egx-refresh', go); const tm = setInterval(() => { if (document.visibilityState === 'visible' && inSessionNow()) go(); }, 60000); return () => { on = false; clearInterval(tm); window.removeEventListener('egx-refresh', go); }; }, []);
  const [ind, setInd] = useState<any>(() => { try { return JSON.parse(localStorage.getItem('egx-indices-v1') || 'null'); } catch { return null; } });
  // THE SCANNER'S OWN TICK PER INDEX, kept apart from every file stamp (main, 31 December 2026). egx30_level.json carries
  // as_of per index - the scanner's tick for that index - and the cards printed the block file's read stamp under the words
  // "last change" instead, which overstated freshness by about half an hour on the two cards a reader looks at first.
  const [lvAs, setLvAs] = useState<{ e30: string; e70: string; read: string }>({ e30: '', e70: '', read: '' });
  useEffect(() => {
    let on = true;
    getIndex().then(x => on && setIx(x || { err: true }));
    const save = (x: any) => { if (!on || !x || !x.indices) return; setInd(x); try { localStorage.setItem('egx-indices-v1', JSON.stringify(x)); } catch { /* ignore */ } };
    // Same sources and order as the EGX 30 page: live quote first, then the published indices.json.
    fetchEgx30Q().then(q => {
      if (q && typeof q.as_of === 'string' && q.as_of) setLvAs(v => ({ ...v, e30: q.as_of }));
      const k = q && q.quote;
      if (!k || !(k.value > 0) || !Number.isFinite(k.changePercent) || !k.timestamp) return Promise.reject();
      save({ indices: { egx30: { name: 'EGX 30', close: k.value, chg: k.changePercent, chg_abs: k.change, fetched_at_utc: k.timestamp, source: 'TradingView, delayed 15 min, single source' } }, fetched_at_utc: k.timestamp });
    }).catch(() => fetch(INDICES_URL + '?t=' + Date.now(), { cache: 'no-store' }).then(r => (r.ok ? r.json() : null)).catch(() => null).then(x => {
      if (x && x.indices) return save(x);
      // Last resort: static last-close snapshot served with the app (same origin, no CORS).
      return getLc().then(l => {
        const e = l && l.indices && l.indices.egx30;
        if (!on || !e || !(e.close > 0) || !Number.isFinite(e.chg_pct) || !l.session_date) return;
        setInd({ indices: { egx30: { name: 'EGX 30', close: e.close, chg: e.chg_pct, chg_abs: e.chg_abs } }, last_close: String(l.session_date), lc_status: e.status });
      });
    }));
    // THE TICK IS READ STRAIGHT FROM THE FILE, WITHOUT THE QUOTE'S FRESHNESS GATE (main, 31 December 2026). fetchLevelQ
    // rejects a level whose tick is more than twenty minutes old, and the scanner's own tick sits about thirty minutes
    // behind our read - so the one call that carries the tick was exactly the one that refused to return it, and the card
    // fell back to the block file's read stamp. A tick is a fact about when the scanner last updated this index; it does
    // not stop being that fact when it is old, and printing it is how a reader sees the index is behind.
    fetch(EGX30_URL + '?t=' + Date.now(), { cache: 'no-store' }).then(r => (r.ok ? r.json() : null)).catch(() => null).then(j => {
      const g = (k: string) => (j && j.indices && j.indices[k] && typeof j.indices[k].as_of === 'string' ? j.indices[k].as_of : '');
      if (!on || !j) return;
      const e30 = g('EGX30'), e70 = g('EGX70EWI');
      // «آخر قراءة» IS THIS FILE'S OWN READ STAMP, NOT THE BLOCK'S (main, 31 December 2026). The card took the read from the
      // block it drew (indices.egx30.fetched_at_utc), so the two cards dated one read two ways - 13:22 on EGX 30 and 13:32
      // on EGX 70 - while egx30_level.json was read once, at 13:32:43. The same fault as the change stamp, the other way
      // round: each half must name its own object. The read is the file's fetched_at_utc, the same on both cards; the change
      // is the index's own as_of and differs, which is the whole point of printing both.
      const rd = j && typeof j.fetched_at_utc === 'string' ? j.fetched_at_utc : '';
      if (e30 || e70 || rd) setLvAs(v => ({ e30: e30 || v.e30, e70: e70 || v.e70, read: rd || v.read }));
    });
    return () => { on = false; };
  }, []);
  // One shared price layer: in session, every row the store has a verified price and change for is live (N of M); the rest are left out, never mixed in as close rows.
  const st = useLiveStore(); const ready = useStoreReady(); const tvf = useTvFile(); const hold = !ready;
  // The loader's own health: after FEED_FAIL_LIMIT failures in a row the page stops pretending it is still working.
  const health = useFeedHealth(); const feedDown = health.stalled || health.fails >= FEED_FAIL_LIMIT;
  // The stamp of the prices themselves, not the time this browser downloaded them: a reader can use the age of the
  // numbers, and the download time is an internal fact that only reads as the page contradicting its own other line.
  const lastOkAr = (() => { const st = health.lastStamp; if (!st) return ''; const d = new Date(st); if (isNaN(d.getTime())) return ''; const opt: any = { timeZone: 'Africa/Cairo' }; const day = d.toLocaleDateString('en-GB', { ...opt, day: '2-digit', month: '2-digit' }); const hm = d.toLocaleTimeString('en-GB', { ...opt, hour: '2-digit', minute: '2-digit', hour12: false }); const today = new Date().toLocaleDateString('en-GB', { ...opt, day: '2-digit', month: '2-digit' }); return day === today ? hm : day + ' ' + hm; })();
  // Rendered ahead of every early return below: a feed that stopped loading must say so on the page even when the
  // panel has no rows to show, which is exactly the case a spinner used to cover.
  const feedDownLine = feedDown ? <p className="eg-note" data-feed-down="1" role="status">{lastOkAr ? 'أسعار الأسهم مش بتوصل دلوقتي، وآخر أسعار وصلت كانت بتاعة ' + lastOkAr + '.' : 'أسعار الأسهم النهارده مش بتوصل، ولسه مفيش تحميل ناجح.'}</p> : null;
  const ixL = React.useMemo(() => overlayRows(ix, st), [ix, st.feed, st.file]);
  if (!ix) return <section className="hp">{feedDownLine}<p className="eg-note">بحمّل...</p></section>;
  const liveMode = !!ixL && ixL.nLive > 0 && Array.isArray(ixL.rows) && ixL.rows.some((r: any) => r.live && fin(r.chg));
  const memAll = (ix.rows || []).filter((r: any) => Array.isArray(r.lists) && (r.lists.includes('egx30') || r.lists.includes('egx70'))).length;
  const snapMode = liveMode && !!ixL.snap; // market closed, rows are the last snapshot against the shipped close
  const hmH = (iso: any) => { try { return new Date(iso).toLocaleTimeString('en-GB', { timeZone: 'Africa/Cairo', hour: '2-digit', minute: '2-digit', hour12: false }); } catch { return ''; } };
  const dmH = (iso: any) => { try { return new Date(iso).toLocaleDateString('en-GB', { timeZone: 'Africa/Cairo', day: '2-digit', month: '2-digit' }); } catch { return ''; } };
  // The close the snapshot's change is measured from: the newest date among the index rows that carry a price (feed.lastPricedDate), not
  // the date most rows carry. majD below stays the mode on purpose: it is a mixing guard over which rows count in breadth, not a date the
  // reader is shown.
  const baseD = (() => { const d = lastPricedDate((ix.rows || []).filter((r: any) => r.code !== 'VLMR')); return d ? d.slice(8, 10) + '/' + d.slice(5, 7) : ''; })();
  const tvc = tvCov(tvf, snapMode ? ixL.rows.filter((r: any) => r.live && fin(r.chg)) : []); const tvP = (old: string) => snapMode && tvAllFinalWord(ixL.rows, ixL.asof) ? tvAllFinalWord(ixL.rows, ixL.asof) : tvPhrase(tvc, old); const tvAllH = snapMode && tvc.n > 0 && tvc.n === tvc.total; // after the close, rows with a TradingView close row say "إقفال" like their stock page
  const todL = snapMode ? tvP('لقطة ' + dmH(ixL.asof)) : ixL && ixL.asof ? 'إقفال ' + dmH(ixL.asof) : 'آخر إقفال وصلنا';
  // No live layer: the 6 portfolio rows (full) can carry a newer close date than the other rows (data.json bar after Starta's last). A row whose date is not the majority date is left out of breadth, movers and leaders, so two different days are never mixed.
  const majD = baseCloseDate((ix.rows || []).filter((r: any) => r.code !== 'VLMR').map((r: any) => r.date));
  const srcRows: any[] = liveMode ? ixL.rows.filter((r: any) => r.live) : (ix.rows || []).filter((r: any) => !((r.full === true || r.late === true) && r.date && majD && String(r.date).slice(0, 10) !== String(majD).slice(0, 10)));
  const rows: any[] = srcRows.filter((r: any) => fin(r.chg) && (r.ok !== false || r.full === true));
  if (!rows.length) return <section className="hp">{feedDownLine}<p className="hp-na">لسه مش موجود: مقدرتش أقرا بيانات الأسهم دلوقتي.</p></section>;
  const date = (rows.find((r: any) => r.date) || {}).date as string | undefined;
  // Breadth: every EGX30/EGX70 member with a day change counts (the ok flag is ignored here). Movers and leaders below keep the stricter rows.
  const bset: any[] = srcRows.filter((r: any) => fin(r.chg) && Array.isArray(r.lists) && (r.lists.includes('egx30') || r.lists.includes('egx70')));
  const up = bset.filter(r => r.chg > 0).length, dn = bset.filter(r => r.chg < 0).length, fl = bset.length - up - dn;
  const sorted = [...rows].sort((a, b) => b.chg - a.chg);
  const top = sorted.slice(0, 3), bot = sorted.slice(-3).reverse();
  const mx = Math.max(...top.map(r => Math.abs(r.chg)), ...bot.map(r => Math.abs(r.chg)), 0.01);
  const lead = rows.filter(r => fin(r.val)).sort((a, b) => b.val - a.val).slice(0, 5);
  const lm = lead.length ? lead[0].val : 1;
  const q = ind && ind.indices && ind.indices.egx30;
  const waitIdx = !stat && !statDone;
  const newestB = (...bs: any[]) => bs.filter(b => b && fin(b.close)).sort((x: any, y: any) => (+new Date(y.fetched_at_utc || 0) || 0) - (+new Date(x.fetched_at_utc || 0) || 0))[0] || null; // the block with the newest stamp wins, never the one that answered first; a tie keeps the published file (listed first)
  const e30 = bset.filter(r => r.lists.includes('egx30')), e70 = bset.filter(r => r.lists.includes('egx70'));
  const n30 = 30, n70 = 70, tot = bset.length, miss = n30 + n70 - tot; // 30 and 70 are the index sizes by definition
  const brd = (a: any[]) => ({ u: a.filter(r => r.chg > 0).length, d: a.filter(r => r.chg < 0).length, n: a.length });
  const Row = ({ r, w }: { r: any; w: number }) => <Link to={'/s/' + r.code} className="hp-r">
    <span className="hp-n"><b title={fixN(r.name)}>{fixN(r.name)}</b><small dir="ltr">{r.code}{flag(r.code, r.date) ? <em className="hp-fl"> · {flag(r.code, r.date)}</em> : null}</small>{liveMode ? <PrelimTag code={r.code} lastOfficial={r.date || null} lastClose={typeof r.close === 'number' ? r.close : null} /> : null}</span>
    <div className="hp-b" dir="ltr"><i className={r.chg > 0 ? 'u' : r.chg < 0 ? 'd' : 'g'} style={{ width: Math.max(3, (Math.abs(r.chg) / w) * 100) + '%' }} /></div>
    <span className={'hp-v ' + (r.chg > 0 ? 'u' : r.chg < 0 ? 'd' : 'f')} dir="ltr">{r.chg > 0 ? '▲' : r.chg < 0 ? '▼' : '–'} {Math.abs(r.chg).toFixed(2)}%</span>
  </Link>;
  const Br = ({ t, a }: { t: string; a: { u: number; d: number; n: number } }) => <div className="hp-br"><span>{t}</span>
    <div className="hp-st" dir="ltr"><i className="u" style={{ flex: a.u }} /><i className="f" style={{ flex: a.n - a.u - a.d }} /><i className="d" style={{ flex: a.d }} /></div>
    <b dir="ltr" style={{ display: 'flex', gap: 6, whiteSpace: 'nowrap' }}><span className="u" dir="ltr">▲ {a.u}</span><span className="f" dir="rtl" style={{ unicodeBidi: 'isolate' }}>ثابت {a.n - a.u - a.d}</span><span className="d" dir="ltr">▼ {a.d}</span></b></div>;
  return <section className="hp" aria-label="ملخص السوق">
    <MarketClock />
    <OpportunityCard />
    <RangeCard />
    {(() => {
      // EGX 70 EWI: indices.egx70 {name, close, chg, chg_abs, date} (live state, else static indices.json) wins; else the bundled last-close file (indices.egx70ewi + session_date). Shown only if its date is the latest session date.
      const li = lc && lc.indices && lc.indices.egx70ewi, fk = newestB(stat && stat.indices && stat.indices.egx70, ind && ind.indices && ind.indices.egx70);
      const fkOk = !!fk && fin(fk.close) && !!date && String(fk.date).slice(0, 10) >= String(date).slice(0, 10);
      const e70c = fkOk ? { close: fk.close, chg: fk.chg, chg_abs: fk.chg_abs, date: fk.date, fetched_at_utc: fk.fetched_at_utc } : li && fin(li.close) ? { close: li.close, chg: li.chg_pct, chg_abs: li.chg_abs, date: lc.session_date } : null;
      // Shown when its own date is the latest session date or newer (a live intraday value carries today's date and is labelled with it). An older date or no block: "لسه مش واصل".
      const e70x = e70c && date && String(e70c.date).slice(0, 10) >= String(date).slice(0, 10) ? { ...e70c, source: fkOk ? fk.source : undefined, as_of: lvAs.e70 } : null;
      // EGX 30 has no session date of its own: label it with its own fetch stamp (indices.egx30.fetched_at_utc, Cairo), so it never looks fresher than it is. Last-close fallback uses the session date.
      // EGX 30: the feed block indices.egx30 {close, chg, chg_abs, date, source, fetched_at_utc} wins when its date is the latest session date or newer. Otherwise the old chain (live quote or the last close).
      const b30 = stat && stat.indices && stat.indices.egx30;
      const e30b = b30 && fin(b30.close) && fin(b30.chg) && b30.date && date && String(b30.date).slice(0, 10) >= String(date).slice(0, 10) ? b30 : null;
      const useB = !!e30b && !(q && q.fetched_at_utc && e30b.fetched_at_utc && +new Date(q.fetched_at_utc) > +new Date(e30b.fetched_at_utc)); // the newer of the published block and the live quote, so Home never shows an older EGX 30 time than the EGX 30 page
      const q30 = useB ? { ...e30b, as_of: lvAs.e30 } : { ...(q || {}), as_of: lvAs.e30 };
      const dt = (useB ? String(e30b.date).slice(8, 10) + '/' + String(e30b.date).slice(5, 7) + '/' + String(e30b.date).slice(0, 4) : '') || (q && q.fetched_at_utc ? cairoDate(q.fetched_at_utc) : '') || (ind && ind.fetched_at_utc ? cairoDate(ind.fetched_at_utc) : '') || (ind && ind.last_close ? dmy(String(ind.last_close)) : '');
      const todayD = cairoDate(new Date().toISOString());
      const e30Close = !(dt && dt === todayD && inSessionNow());
      const tmS = (iso: any) => { const d = new Date(iso); return typeof iso === 'string' && !isNaN(+d) ? d.toLocaleTimeString('en-GB', { timeZone: 'Africa/Cairo', hour: '2-digit', minute: '2-digit', hour12: false }) : ''; }; // EGX 30 tile is a close unless its stamp is today's and the market is open
      const cmOf = (iso: any) => { const d = new Date(iso); if (typeof iso !== 'string' || isNaN(+d)) return null; const p: any = Object.fromEntries(new Intl.DateTimeFormat('en-GB', { timeZone: 'Africa/Cairo', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).formatToParts(d).map(z => [z.type, z.value])); return +p.hour * 60 + +p.minute; };
      const isCloseStamp = (iso: any) => { const m = cmOf(iso); return m === null || m >= CLOSE_SETTLED + 15; }; // "إغلاق" only for a value stamped at least 15 min after the day settled (14:25 + the feed's 15 minutes = 14:40) or one with no stamp (the shipped close file)
      const isOld = (iso: any) => !!iso && inSessionNow() && !isNaN(+new Date(iso)) && (Date.now() - +new Date(iso) > 30 * 60000 || (!!ixL && !!ixL.asof && +new Date(ixL.asof) - +new Date(iso) > 30 * 60000)); // older than the file-source limit, or older than the app stamp by more than it
      const sh = (d: string) => d.slice(0, 5);
      const iso = (d: string) => { const m = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(d); return m ? m[3] + '-' + m[2] + '-' + m[1] : ''; };
      const e70Date = e70x ? String(e70x.date).slice(0, 10) : '';
      const e70Live = !!e70x && inSessionNow() && iso(todayD) === e70Date;
      const srcAr = (sr: any) => { if (typeof sr !== 'string' || !sr) return ''; const a = ['TradingView']; if (/delayed 15 min/i.test(sr)) a.push('المصدر بيعلن تأخير 15 دقيقة'); if (/single source/i.test(sr)) a.push('مصدر واحد'); return a.join('، '); };
      const pts = (v: any) => fin(v) && v !== 0 ? <small style={{ color: '#b4bac4', fontSize: 12 }}>{v < 0 ? 'ناقص ' : 'زائد '}<bdi dir="ltr">{Math.abs(v).toLocaleString('en-US', { minimumFractionDigits: 1, maximumFractionDigits: 1 })}</bdi> نقطة</small> : null;
      const beforeCloseT = !!q30 && !!q30.fetched_at_utc && !isCloseStamp(q30.fetched_at_utc);
      const lvRead = lvAs.read; // the level file's own read stamp: one value, both index cards
      const Half = ({ nm, x, line, pre: pre0, rd }: { nm: string; x: any; line: React.ReactNode; pre?: string; rd?: string }) => {
        const beforeClose = pre0 === 'إغلاق ' && !!x && !!x.fetched_at_utc && !isCloseStamp(x.fetched_at_utc);
        const oldV = pre0 === '' && !!x && isOld(x.fetched_at_utc);
        const pre = beforeClose || oldV ? 'آخر قيمة ' : pre0; // same title whenever the value is not a close or is older than the limit
        if (waitIdx) return <div className="hp-ix"><small>{nm}</small><span className="hp-na">بيتحمّل...</span><p className="chp-x">{line}</p></div>;
        if (!(x && fin(x.close) && fin(x.chg))) return <div className="hp-ix"><small>{nm}</small><span className="hp-na">لسه مش واصل</span><p className="chp-x">{line}</p></div>;
        // A move that rounds to 0.00% but has a real point change: derive the % from the points (points / previous close) so the arrow matches the subtext.
        const c = x.chg === 0 && fin(x.chg_abs) && x.chg_abs !== 0 ? (100 * x.chg_abs) / (x.close - x.chg_abs) : x.chg;
        const tiny = Math.abs(c) < 0.005 && c !== 0;
        return <div className="hp-ix"><small><bdi dir="ltr">{nm}</bdi>{x.date || dt ? <> · {pre || ''}<bdi dir="ltr">{x.date ? dmy(x.date) : dt}</bdi></> : ''}</small>
          <b dir="ltr">{x.close.toLocaleString('en-US', { minimumFractionDigits: 1, maximumFractionDigits: 1 })}</b>
          {tiny ? <span style={{ color: '#b4bac4', fontSize: 13 }}><span style={{ display: 'block' }}>{c < 0 ? 'ناقص ' : 'زائد '}<bdi dir="ltr">{fin(x.chg_abs) ? Math.abs(x.chg_abs).toLocaleString('en-US', { minimumFractionDigits: 1, maximumFractionDigits: 1 }) : ''}</bdi> نقطة</span><span style={{ display: 'block', whiteSpace: 'nowrap' }}>أقل من <bdi dir="ltr">0.01%</bdi></span></span>
            : Math.abs(c) < 0.005 ? <span className="f" dir="ltr" style={{ color: '#b4bac4' }}>0.00%</span>
            : <span className={c >= 0 ? 'u' : 'd'} dir="ltr">{c >= 0 ? '▲ +' : '▼ -'}{Math.abs(c).toFixed(2)}%</span>}
          {tiny ? null : pts(x.chg_abs)}{pre !== '' ? <small style={{ color: '#b4bac4', fontSize: 11.5 }}>مش لحظي</small> : null}{srcAr(x.source) ? <small style={{ color: '#b4bac4', fontSize: 11.5 }}>{srcAr(x.source)}{(() => {
            // «آخر تغيير» IS THE INDEX'S OWN SCANNER TICK, NOT OUR READ (main, 31 December 2026). The card printed the file's
            // read stamp under the words "last change" and overstated the index's freshness by about half an hour on the two
            // cards a reader looks at first: egx30_level.json was read at 13:22 while the scanner's own tick was 12:52:59 for
            // EGX30 and 12:48:03 for EGX70EWI. The per-index tick is in the file (as_of, with scanner_update_time the same
            // instant in epoch), so the change line reads it and the read line keeps the file's own stamp: two true
            // statements instead of one true and one false. The file's own note explains why the tick is earlier: the scanner
            // runs about fifteen minutes behind and its indices tick less often than that.
            const own = (x && typeof (x as any).as_of === 'string' && (x as any).as_of)
              || (x && typeof (x as any).scanner_update_time === 'number' && (x as any).scanner_update_time > 0 ? new Date((x as any).scanner_update_time * 1000).toISOString() : '');
            const chgAt = own || (x && x.fetched_at_utc) || '';
            const readAt = lvRead || (x && x.fetched_at_utc) || rd || '';
            if (!tmS(chgAt) && !tmS(readAt)) return null;
            // THE AGE BELONGS TO THE CHANGE, NOT TO THE READ (main, 31 December 2026). With the change stamp now the index's
            // own tick and the read stamp ours, an age printed after the read would answer the wrong question: the card read
            // «آخر تغيير 12:52، آخر قراءة 13:22، بقالها حوالي 5 دقيقة», where the five minutes is how long ago WE looked and
            // the index itself had stood still for thirty-five. The age now follows the change it describes, and the read
            // stamp is printed last without one, because when we looked is not a fact about the market.
            const ca = ageMin(String(chgAt));
            return <> · {pre === 'آخر قيمة ' ? 'آخر قيمة' : 'آخر تغيير'} <bdi dir="ltr">{tmS(chgAt)}</bdi>{ca === null ? null : <>، بقالها حوالي {Math.round(ca)} دقيقة</>}{tmS(readAt) ? <> · آخر قراءة <bdi dir="ltr">{tmS(readAt)}</bdi></> : null}{beforeClose ? ' (قبل الإقفال)' : ''}</>;
          })()}</small> : null}<p className="chp-x">{line}</p></div>;
      };
      return <><PriceStale live={lpf} ready={ready} idxDates={[valueDay(e30b ? e30b.date : (q && q.date ? String(q.date).slice(0, 10) : undefined), e30b ? (e30b.ut || e30b.fetched_at_utc) : (q ? (q.ut || q.fetched_at_utc) : undefined)),valueDay(e70x ? e70x.date : (li && lc ? lc.session_date : undefined), e70x ? (e70x.ut || e70x.fetched_at_utc) : (lc ? lc.session_date : undefined))]} /><div className="hp-ix2">
        <Half nm="EGX 30" x={q30} pre={e30Close ? 'إغلاق ' : ''} rd={useB && e30b && stat && typeof stat.written_at_utc === 'string' ? stat.written_at_utc : ''} line={e30Close && dt && q30 && q30.fetched_at_utc && !isCloseStamp(q30.fetched_at_utc) ? 'ده آخر رقم وصل للمؤشر، قبل الإقفال، مش إقفال الجلسة. التفاصيل في تاب EGX 30.' : e30Close && dt ? <>آخر إغلاق لـ<bdi dir="ltr">EGX30</bdi> هو <bdi dir="ltr">{sh(dt)}</bdi>. الرقم اللحظي في تاب EGX 30.</> : 'بيلخص حركة أكبر 30 سهم.'} />
        <Half nm="EGX 70 EWI" x={e70x} pre={e70Live ? '' : 'إغلاق '} rd={fkOk && fk && stat && stat.indices && stat.indices.egx70 && fk.fetched_at_utc === stat.indices.egx70.fetched_at_utc && typeof stat.written_at_utc === 'string' ? stat.written_at_utc : ''} line="مؤشر متساوي الأوزان: كل سهم وزنه زي التاني." />
      </div>
      {!hold && e30Close && q30 && q30.fetched_at_utc && !isCloseStamp(q30.fetched_at_utc) && !liveMode ? <p className="chp-x" style={{ textAlign: 'center' }}>الاتساع والأسهم تحت من آخر إقفال رسمي، والمؤشر قيمة أحدث منه.</p> : null}
      {!hold && !waitIdx && !inSessionNow() && baseD && dt && (snapMode || sh(dt) !== baseD) ? <p className="chp-x" style={{ textAlign: 'center' }}>{snapMode ? <>المؤشر {e30Close && !beforeCloseT ? 'إقفال' : 'آخر قيمة'} <bdi dir="ltr">{sh(dt)}</bdi>، والأسهم تحت {tvc.n > 0 ? tvP('لقطة ' + dmH(ixL.asof) + ' الساعة ' + hmH(ixL.asof)) : <>لقطة <bdi dir="ltr">{dmH(ixL.asof)}</bdi> الساعة <bdi dir="ltr">{hmH(ixL.asof)}</bdi></>} والتغيّر من إقفال <bdi dir="ltr">{baseD}</bdi>.</> : <>المؤشر {e30Close && !beforeCloseT ? 'إقفال' : 'آخر قيمة'} <bdi dir="ltr">{sh(dt)}</bdi>، والأسهم تحت على إقفال <bdi dir="ltr">{baseD}</bdi>.</>}</p> : null}
      {e70x && dt && iso(dt) && e70Date > iso(dt) ? <p className="chp-x" style={{ textAlign: 'center' }}>{e70Live ? <>الشمال أرقام النهارده و{delayFor(lpf && (lpf as any).fetched_at_utc)} ومقارنة بإغلاق <bdi dir="ltr">{sh(dt)}</bdi>، اليمين آخر جلسة مغلقة <bdi dir="ltr">{sh(dt)}</bdi>.</> : <>الشمال إغلاق <bdi dir="ltr">{e70Date.slice(8, 10) + '/' + e70Date.slice(5, 7)}</bdi>، اليمين إغلاق <bdi dir="ltr">{sh(dt)}</bdi>.</>}</p> : e70x && dt && iso(dt) && e70Date < iso(dt) && !e30Close ? <p className="chp-x" style={{ textAlign: 'center' }}>الشمال آخر إغلاق <bdi dir="ltr">{e70Date.slice(8, 10) + '/' + e70Date.slice(5, 7)}</bdi> لأن مؤشر EGX 70 مش واصل، واليمين رقم النهارده {delayFor(lpf && (lpf as any).fetched_at_utc)}.</p> : null}</>;
    })()}
    {feedDownLine ? feedDownLine : hold ? <p className="eg-note">بيتحمّل الأسعار...</p> : <>
    <h3 className="hp-h">اتساع المؤشرين {liveMode ? '· ' + todL : date ? '· إغلاق ' + (dmy(date) || date) : ''}</h3>
    <div className="hp-st big" dir="ltr"><i className="u" style={{ flex: up }} /><i className="f" style={{ flex: fl }} /><i className="d" style={{ flex: dn }} /></div>
    <div className="hp-lg" dir="ltr"><span className="u">▲ {up} طالع</span><span className="f">{fl} ثابت</span><span className="d">▼ {dn} نازل</span></div>
    <p className="chp-x" style={{ textAlign: 'center' }}>{liveMode ? <>{snapMode ? 'الاتساع ده من أسعار ' + tvP('لقطة ' + dmH(ixL.asof)) + ' مقارنة بإقفال ' + baseD + '، لـ' : 'الاتساع ده من أسعار النهارده ' + delayFor(lpf && (lpf as any).fetched_at_utc) + '، لـ'} <bdi dir="ltr">{tot}</bdi> من <bdi dir="ltr">{memAll}</bdi> سهم. الباقي مش محسوب هنا لأن مفيش له سعر متأكد منه دلوقتي. {tvAllH ? null : <>آخر لقطة <bdi dir="ltr">{(() => { try { return new Date(ixL.asof).toLocaleTimeString('en-GB', { timeZone: 'Africa/Cairo', hour: '2-digit', minute: '2-digit', hour12: false }); } catch { return ''; } })()}</bdi>.{marketOpenNow() ? null : snapMode ? ' السوق قفل، ودي آخر لقطة.' : ' السوق قفل، ودي آخر لقطة قبل الإقفال.'}</>}</> : date ? <>الاتساع ده من إغلاق <bdi dir="ltr">{dmy(date) || date}</bdi>، مش من تداول النهارده. </> : null}{liveMode ? null : <>من <bdi dir="ltr">{tot}</bdi> سهم (اللي عندنا في القائمتين).</>}{!liveMode && miss > 0 ? (miss === 1 ? ' عضو واحد في EGX 70 لسه مش في قايمتنا.' : <> <bdi dir="ltr">{miss}</bdi> أعضاء لسه مش في قايمتنا.</>) : null}</p>
    {MK ? <p className="eg-note" style={{ margin: '4px 0', textAlign: 'center' }}>{MK}</p> : null}
    <p className="chp-x">{xHome.breadth}</p>
    {e30.length ? <Br t={'EGX 30 · ' + e30.length + ' من ' + n30} a={brd(e30)} /> : null}{e70.length ? <Br t={'EGX 70 · ' + e70.length + ' من ' + n70} a={brd(e70)} /> : null}
    <div className="hp-lg" dir="ltr" style={{ justifyContent: 'center', gap: 14, marginTop: 4, fontWeight: 400, color: '#b4bac4' }}><span><i style={{ display: 'inline-block', width: 10, height: 10, borderRadius: 3, background: '#25b896', marginInlineEnd: 5 }} />طالع</span><span><i style={{ display: 'inline-block', width: 10, height: 10, borderRadius: 3, background: '#4b5563', marginInlineEnd: 5 }} />ثابت</span><span><i style={{ display: 'inline-block', width: 10, height: 10, borderRadius: 3, background: '#de575b', marginInlineEnd: 5 }} />نازل</span></div>
    <h3 className="hp-h">الأقوى{liveMode ? ' · ' + todL : date ? ' · ' + (dmy(date) || date) : ''}</h3>{!liveMode && date ? <p className="chp-x">الترتيب على تغيّر إقفال {dmy(date) || date}</p> : null}{top.map(r => <Row key={r.code} r={r} w={mx} />)}
    <p className="chp-x">{liveMode ? (snapMode ? 'ده أكبر تغيّر في ' + tvP('لقطة ' + dmH(ixL.asof)) + ' مقارنة بإقفال ' + baseD + (tvAllH ? '' : '، بسعر ' + delayFor(lpf && (lpf as any).fetched_at_utc)) + '. قارنه بحجم التداول قبل ما تدي له وزن.' : 'ده أكبر تغيّر النهارده بس، بسعر ' + delayFor(lpf && (lpf as any).fetched_at_utc) + '. قارنه بحجم التداول قبل ما تدي له وزن.') : xHome.movers}</p>
    <h3 className="hp-h">الأقل أداءً{liveMode ? ' · ' + todL : date ? ' · ' + (dmy(date) || date) : ''}</h3>{!liveMode && date ? <p className="chp-x">الترتيب على تغيّر إقفال {dmy(date) || date}</p> : null}{bot.map(r => <Row key={r.code} r={r} w={mx} />)}
    <h3 className="hp-h">الأعلى قيمة تداول (مليون جنيه){liveMode ? ' · ' + todL : date ? ' · ' + (dmy(date) || date) : ''}</h3>
    {lead.some(r => flag(r.code, r.date) === 'مصدر واحد') ? <p className="chp-x">"مصدر واحد" جنب سهم يعني سعر إقفاله جاي من مصدر واحد بس. باقي الأسهم مؤكدة من أكتر من مصدر.</p> : null}
    <p className="chp-x">{liveMode ? 'الترتيب على قيمة التداول في ' + todL + (tvAllH ? '' : ' (لقطة مش إقفال رسمي)') : date ? 'الترتيب على قيمة التداول في إقفال ' + (dmy(date) || date) : ''}</p>
    {lead.map(r => <Link key={r.code} to={'/s/' + r.code} className="hp-r"><span className="hp-n"><b title={r.name}>{r.name}</b><small dir="ltr">{r.code}{flag(r.code, r.date) ? <em className="hp-fl"> · {flag(r.code, r.date)}</em> : null}</small>{liveMode ? <PrelimTag code={r.code} lastOfficial={r.date || null} lastClose={typeof r.close === 'number' ? r.close : null} /> : null}</span>
      <div className="hp-b" dir="ltr"><i className="g" style={{ width: Math.max(3, (r.val / lm) * 100) + '%' }} /></div>
      <span className="hp-v" dir="ltr">{Math.round(r.val / 1e6).toLocaleString('en-US')}</span></Link>)}
    <p className="chp-x">{xHome.value}</p>
    <p className="hp-na">القطاعات: لسه مش موجود، مفيش تقسيم قطاعي رسمي من البورصة هنا. أسهم محددة بس عليها تصنيف مزود البيانات في صفحة تحليلها.</p>
    <p className="hp-note">الأسهم المحسوبة: <bdi dir="ltr">{tot}</bdi> سهم من <bdi dir="ltr">EGX 30</bdi> و<bdi dir="ltr">EGX 70</bdi>{tot > rows.length ? <>. الأقوى والأقل أداءً والأعلى تداول بيستبعدوا <bdi dir="ltr">{tot - rows.length}</bdi> أسهم بياناتها ناقصة أو مش مظبوطة.</> : '.'} {liveMode ? (snapMode ? 'أسعار ' + tvP('لقطة ' + dmH(ixL.asof) + ' الساعة ' + hmH(ixL.asof)) + '، والتغيّر من إقفال ' + baseD + (tvAllH ? '.' : '، من TradingView.') : 'أسعار النهارده ' + delayFor(lpf && (lpf as any).fetched_at_utc) + '، من TradingView.') : 'الإقفال اليومي.'} مش توصية.</p>
    </>}
    <UniSub u={U} />
  </section>;
}
