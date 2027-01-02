import {guarded,CHART_BLOCKED,nameOf,unReason,useHidePE,periodAr} from './valuationGuard';
import { srcAr } from './srcname';
import { SrcClause } from './srcline';
import { isRemoved } from './removedCodes';
import { StockChips } from './ui2026/Chips';
import { TechnicalSummary } from './ui2026/TechnicalSummary';
import { xList } from './ui2026/ExplainLists';
import { xHome } from './ui2026/Explain';
import { LcFlag } from "./ui2026/LcFlag";
import { ListHead, ListRow, ListNote, ListSpark, useSpark, statusBadge, voteScore } from './ui2026/Lists';
import { loadStoreIndex } from './storeindex';
import React, { useEffect, useState } from 'react';
import { LivePrice, TvSrcNote, storeFinalToday, registerStorePage } from './ui2026/LivePrice';
import { fetchEgx30Q, fetchLevelQ, levelNotAClose } from './egx30';
import { inSessionNow, marketOpenNow, marketPhaseNow, CLOSE_SETTLED, changeBase, lastPricedDate } from './feed';
import { useLiveStore, overlayRows as overlay } from './livestore';
import { RefreshBar } from './refresh';
import { useLivePrices, wildRow, rankMarket, scopeAr, staleMembers, olderThan, priceFileCountAr, noPriceWhyAr, outOfRankingAr } from './livepx';
import { getLc } from './ui2026/HomePanel';
import { Link, useParams } from './shim';
import { StockChart } from './Chart';
import { usePrelim, IdxBlockedNote, IdxDated, PrelimTag } from './prelim';
import { rows as mkRows, resample, RANGES, TF_AR, TF } from './indic';
import { NoteCard, SourcesBar } from './srcs_lazy';
import { stampNote } from './scen_core';
import { ScenarioBlock, TeamBlock, StudyMeta, Glossary } from './scen_lazy';
import { useClientStock } from './clientidx';
import { getIndex } from './sharedidx';
import { useStoreStock, STORE_FIRST, StoreNote, StoreFlagBanner, StoreShortNote } from './storestock';
import { DATA } from './data';
import { loadPbCard, PB_FAILED } from './pbcard';
import { tvAllFinalWord, useTvFile, tvCov, tvPhrase, useTvStock, TvLine, TvVolLine, TvNote, TvDiffNote, TvReconNote, TvGapNote, tvSess, dmAr } from './tvclose';
import { OtherFacts, OtherLight } from './others';
import { NewsBlock } from './news';
import { useStudy, StudyFin, StudyFair } from './studyrest';
import { WIDE, WideFin } from './wide';
import { V7Card, isV7, useFairNew } from './v7';
import { FAIR6 } from './ui2026/FairSix';
import { FlowCombo } from './ui2026/FlowCombo';
import { PAGED, PAGE_PENDING, PVN, READY, pageOf, routeCode, usePage, usePageGate } from './page';
import { UnavailRows } from './unavailrows';
import { TMO_MS, fetchT, miss, retryOnce } from './net';
import { TopWarn } from './topwarn';
import { ShortListNote } from './ui2026/ShortList';
import { StatusBanner, useCur, useCurMap, useNty, useStatus, useSV, unitPx } from './ui2026/StockStatus';
import { DecisionCard, CARD_ON } from './ui2026/DecisionCard';
import { OnTab, HELD } from './guide_core';
import { isReviewed, reviewedRec } from './guide_rec';
import { StockGuide } from './guide_lazy';
import { AUTO_LABEL, AUTO_NOTE, AUTO_DISCLAIMER, NO_DATA, CARD_TEXT, CARDS, TPL_NOTE, TPL_NAME, FV_METHOD, Tpl } from './fundamentalsText';

const cache: Record<string, Promise<any>> = {};
// Arabic display names for the few companies the data source only lists in English. Short names, checked by the content agent.
const AR_NAMES: Record<string, string> = {
  FWRY: 'فوري',
  RMDA: 'راميدا',
  EFIH: 'إي فاينانس',
  VLMRA: 'فالمور القابضة',
  OFH: 'أو بي المالية القابضة',
  ISMQ: 'الحديد والصلب للمناجم والمحاجر',
  MCRO: 'ماكرو جروب',
  TAQA: 'طاقة عربية',
  IEEC: 'المشروعات الصناعية والهندسية',
  ACTF: 'أكت فاينانشال',
  CNFN: 'كونتكت المالية القابضة',
  VALU: 'يو للتمويل الاستهلاكي (فاليو)',
  GDWA: 'جدوى للتنمية الصناعية',
  BONY: 'بنيان للتنمية والتجارة',
  GOUR: 'جورميه',
  PRDC: 'بايونيرز بروبرتيز',
};
const arName = (code: string, name: string) => (/[A-Za-z]{3}/.test(String(name || '')) && AR_NAMES[code]) || name;
// One read of one file: a missing file (hasFile false or a 404) is a miss and is never retried; a timeout or a network error gets one more try.
const oneJson = (p: string) => (/^idx\/[A-Z0-9]+\.json$/.test(p) && p !== 'idx/index.json' ? hasFile('idx', p.slice(4, -5)) : Promise.resolve(true)).then(h => { if (!h) throw miss(p); return fetchT(p); }).then(r => { if (!r.ok) throw miss(p); return r.json(); });
const getJson = (p: string, force = false) => p === 'idx/index.json' ? getIndex(force).then(x => { if (!x) throw new Error(p); return x; }) : cache[p] || (cache[p] = retryOnce(() => oneJson(p)).catch(e => { delete cache[p]; throw e; }));
// slow: the request is still running past the first timeout, so the page says it is retrying instead of showing an empty loading line.
// net: the last error was a timeout or a network error, not a file that is missing.
function useJson(p: string, nonce = 0) {
  const [d, setD] = useState<any>(null); const [e, setE] = useState(false); const [sl, setSl] = useState(false); const [nt, setNt] = useState(false);
  // sq counts settled attempts. A retry button needs to know when ITS attempt is over, and err alone cannot say that:
  // err is already true when the retry starts, so a flag cleared on err would clear on the very render that set it.
  const [sq, setSq] = useState(0);
  useEffect(() => { let on = true; setSl(false); setNt(false); setE(false); const t: any = setTimeout(() => { if (on) setSl(true); }, TMO_MS); const end = () => { clearTimeout(t); if (on) { setSl(false); setSq(x => x + 1); } };
    getJson(p, nonce > 0).then(x => { if (x && Array.isArray(x.rows)) x.rows.forEach((r: any) => { r.name = arName(r.code, r.name); }); else { const mm = /idx\/([A-Z0-9]+)\.json$/.exec(p); if (x && mm) x.name = arName(mm[1], x.name); } on && setD(x); }).catch((err: any) => { delete cache[p]; if (on) { setE(true); setNt(!(err && err.miss)); } }).then(end);
    return () => { on = false; clearTimeout(t); }; }, [p, nonce]);
  return [d, e, sl, nt, sq] as const;
}
// Loading copy for a request that is slow or has failed. One place, so a wording review changes nothing else.
const SLOW_AR = 'التحميل واخد وقت أطول من المعتاد، وبيحاول تاني...';
const NETFAIL_AR = 'مقدرتش أحمل بيانات السهم دلوقتي. جرب تحدّث الصفحة.';
// One line under the three ranking tabs, saying the ranking covers every app stock (wording approved by Youssef, 3 Dec 2026). SCOPE_ON is the release switch.
const SCOPE_ON = true;
const L = ({ children }: { children: React.ReactNode }) => <bdi dir="ltr">{children}</bdi>;
const fmt = (v: number) => (v >= 1 ? v.toFixed(2) : v.toFixed(3));
const pc = (v: number) => (v > 0 ? '+' : '') + v.toFixed(2) + '%';
const big = (v: number) => { const a = Math.abs(v); return a >= 1e9 ? (v / 1e9).toFixed(2) + ' مليار' : a >= 1e6 ? (v / 1e6).toLocaleString('en-US', { maximumFractionDigits: 1 }) + ' مليون' : Math.round(v).toLocaleString('en-US'); };
const shortN = (v: number) => v >= 1e6 ? (v / 1e6).toFixed(2) + 'M' : v >= 1e3 ? Math.round(v / 1e3) + 'K' : String(Math.round(v));
const Det = ({ title, children, open }: { title: string; children: React.ReactNode; open?: boolean }) => <details className="eg-ex" open={open}><summary>{title}</summary><div className="eg-exb">{children}</div></details>;

function status(r: any) {
  if (r.full) return 'صفحة تحليل كاملة';
  if (!r.ok) return 'مفيش تاريخ كفاية للتحليل الفني';
  const v = r.votes || {};
  return v.trend && v.mid ? 'فوق متوسط 200 و50' : !v.trend && !v.mid ? 'تحت متوسط 200 و50' : v.trend ? 'فوق متوسط 200، تحت 50' : 'تحت متوسط 200، فوق 50';
}

const INDICES_URL = 'https://raw.githubusercontent.com/egx-watch-ysawah/egx-app/main/indices.json';
// Starta Markets' own status file, written by the index feed. When the source is blocked the index levels come from
// TradingView alone, and the card says so with the date it stopped instead of leaving a reader to wonder why a level is old.
function useSourceBlocked(): { since: string; reason: string } | null {
  const [st, setSt] = useState<any>(null);
  useEffect(() => {
    let dead = false;
    fetch('idx/source_status.json?t=' + Date.now(), { cache: 'no-store' }).then(r => (r.ok ? r.json() : null)).catch(() => null)
      .then(x => { if (!dead && x && x.status === 'blocked') setSt(x); });
    return () => { dead = true; };
  }, []);
  if (!st) return null;
  const d = String(st.last_ok || '').slice(0, 10);
  return { since: /^\d{4}-\d{2}-\d{2}$/.test(d) ? d.slice(8, 10) + '/' + d.slice(5, 7) + '/' + d.slice(0, 4) : '', reason: String(st.reason || '').split(',')[0] };
}

// A caller-supplied level quote (lvl) drives the card: the card's own fetching and cache stay off, and the parent hook keeps it fresh.
function IndexSummary({ which, lvl }: { which: 'egx30' | 'egx70'; lvl?: { ms: number; q: any; at: string } | null }) {
  const [j0, setJ] = useState<any>(() => { try { return JSON.parse(localStorage.getItem('egx-indices-v1') || 'null'); } catch { return null; } });
  const srcBlocked = useSourceBlocked();
  const hasLv = !!(lvl && lvl.q && lvl.q.quote);
  useEffect(() => {
    if (hasLv) return;
    let dead = false;
    const save = (x: any) => { if (dead || !x || !x.indices) return; setJ(x); try { localStorage.setItem('egx-indices-v1', JSON.stringify(x)); } catch { /* ignore */ } };
    const go = () => fetchEgx30Q().then(q => {
      const k = q && q.quote;
      if (!k || !(k.value > 0) || !Number.isFinite(k.changePercent) || !k.timestamp) return Promise.reject();
      save({ indices: { egx30: { name: 'EGX 30', close: k.value, chg: k.changePercent, chg_abs: k.change, fetched_at_utc: k.timestamp } }, fetched_at_utc: k.timestamp, live: true, loaded_at: new Date().toISOString(), delay_s: Number.isFinite(q.delaySeconds) ? q.delaySeconds : 900 });
    }).catch(() => fetch(INDICES_URL + '?t=' + Date.now(), { cache: 'no-store' }).then(r => r.ok ? r.json() : Promise.reject()).then(save).catch(() => {}));
    go();
    window.addEventListener('egx-refresh', go);
    const tm = setInterval(() => { if (document.visibilityState === 'visible' && inSessionNow()) go(); }, 60000);
    return () => { dead = true; clearInterval(tm); window.removeEventListener('egx-refresh', go); };
  }, [hasLv]);
  if (which !== 'egx30' && !hasLv) return null;
  const j = hasLv ? { indices: { [which]: { name: which === 'egx30' ? 'EGX 30' : 'EGX 70 EWI', close: lvl!.q.quote.value, chg: lvl!.q.quote.changePercent, fetched_at_utc: lvl!.q.quote.timestamp } }, fetched_at_utc: lvl!.q.quote.timestamp, live: true, loaded_at: new Date(lvl!.ms).toISOString(), delay_s: Number.isFinite(lvl!.q.delaySeconds) ? lvl!.q.delaySeconds : 900 } : j0;
  const x = j && j.indices && j.indices[which];
  if (!x || !Number.isFinite(x.close) || !Number.isFinite(x.chg)) return <section className="hb ixs"><div className="hb-top"><small>{which === 'egx30' ? 'EGX 30' : 'EGX 70'}</small><p className="eg-note">مستوى المؤشر مش جاهز دلوقتي.</p></div></section>;
  const up = x.chg >= 0, cls = up ? 'hb-up' : 'hb-down';
  // Market closed: the card shows the last session's close, so the wording must not say "today" or "delayed".
  const closed = !inSessionNow();
  const lastSess = (() => { const C = (d: Date) => Object.fromEntries(new Intl.DateTimeFormat('en-GB', { timeZone: 'Africa/Cairo', weekday: 'short', day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).formatToParts(d).map(p => [p.type, p.value])) as any; const n = C(new Date()); const mins = +n.hour * 60 + +n.minute; for (let i = 0; i < 8; i++) { const p = C(new Date(Date.now() - i * 86400000)); if (['Sun', 'Mon', 'Tue', 'Wed', 'Thu'].includes(p.weekday) && (i > 0 ? true : mins >= 890)) return p.day + '/' + p.month; } return ''; })();
  const fm0 = (() => { const t = new Date((x && x.fetched_at_utc) || j.fetched_at_utc || ''); if (isNaN(+t)) return null; const p: any = Object.fromEntries(new Intl.DateTimeFormat('en-GB', { timeZone: 'Africa/Cairo', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).formatToParts(t).map(z => [z.type, z.value])); return +p.hour * 60 + +p.minute; })();
  const beforeClose0 = closed && fm0 !== null && fm0 < CLOSE_SETTLED + 15; // same rule as Home and the index card: a stamp before 14:40 is not a close (14:25 settled, 15-minute feed)
  const sg = (v: number, d: number) => (v > 0 ? '+' : v < 0 ? '-' : '') + Math.abs(v).toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
  const ft = (iso: string, timeOnly?: boolean) => { try { const dt = new Date(iso); const o: any = { timeZone: 'Africa/Cairo', hour: '2-digit', minute: '2-digit', hour12: false }; const tm = dt.toLocaleTimeString('en-GB', o); const dd = dt.toLocaleDateString('en-GB', { timeZone: 'Africa/Cairo', day: '2-digit', month: '2-digit' }); const today = new Date().toLocaleDateString('en-GB', { timeZone: 'Africa/Cairo', day: '2-digit', month: '2-digit' }); return timeOnly || dd === today ? tm : tm + ' ' + dd; } catch { return ''; } };
  // Stamp: the block's own fetched_at_utc first, then the old top-level field (removed from new indices.json). An unparsable stamp is hidden, never shown as "Invalid Date".
  // In session, a card whose stamp is not today is showing a previous close: say so, so nobody reads a dated level as today's (QA 7 Dec 2026).
  const isTodayCairo = (iso: string) => { try { const f = (t: Date) => t.toLocaleDateString('en-GB', { timeZone: 'Africa/Cairo' }); return f(new Date(iso)) === f(new Date()); } catch { return true; } };
  const fa: string = (x && x.fetched_at_utc) || j.fetched_at_utc || '';
  // «آخر تغيير» IS THE INDEX'S OWN SCANNER TICK, NOT OUR READ (main, 31 December 2026). The card printed the file's read
  // stamp under the words "last change", overstating the index's freshness by about half an hour on the two cards a reader
  // looks at first: egx30_level.json was read at 13:22 while the scanner's own tick for EGX30 was 12:52:59 and for
  // EGX70EWI 12:48:03. The per-index tick is in the file - as_of, with scanner_update_time the same instant in epoch - so
  // the change line reads it and the read line keeps the file's own stamp: two true statements instead of one true and one
  // false. The note in the file says why the tick sits earlier: the scanner runs about fifteen minutes behind and its
  // indices tick less often than that, so the tick is at or before our read and never after the close.
  const ownIso: string = (x && typeof x.as_of === 'string' && x.as_of)
    || (x && typeof x.scanner_update_time === 'number' && x.scanner_update_time > 0 ? new Date(x.scanner_update_time * 1000).toISOString() : '');
  // The level read's own read stamp (egx30_level.json fetched_at_utc), and the block file's read stamp: printed next to the stamp that is only a change or only the source's tick.
  const lvRd = hasLv && lvl && lvl.q && typeof lvl.q.file_at === 'string' && lvl.q.file_at ? ft(lvl.q.file_at, true) : '';
  const rAt0 = (() => { const w = j && typeof j.written_at_utc === 'string' ? new Date(j.written_at_utc) : null; if (!w || isNaN(+w)) return ''; try { return w.toLocaleTimeString('en-GB', { timeZone: 'Africa/Cairo', hour: '2-digit', minute: '2-digit', hour12: false }) + ' ' + w.toLocaleDateString('en-GB', { timeZone: 'Africa/Cairo', day: '2-digit', month: '2-digit' }); } catch { return ''; } })();
  // The read stamp, kept apart from the change stamp: this one is honestly ours, and the card says so.
  const rAt = (() => { try { const dt = new Date(fa); if (isNaN(+dt)) return ''; return dt.toLocaleTimeString('en-GB', { timeZone: 'Africa/Cairo', hour: '2-digit', minute: '2-digit', hour12: false }); } catch { return ''; } })();
  let at = '';
  try { const dt = new Date(ownIso || fa); if (isNaN(+dt)) throw new Error('bad stamp'); const o: any = { timeZone: 'Africa/Cairo', hour: '2-digit', minute: '2-digit', hour12: false }; const t = dt.toLocaleTimeString('en-GB', o); const d = dt.toLocaleDateString('en-GB', { timeZone: 'Africa/Cairo', day: '2-digit', month: '2-digit' }); at = t + ' ' + d; } catch { /* ignore */ }
  return <section className="hb ixs" aria-label={'مؤشر ' + x.name}>
    <div className="hb-top">
      <small>{which === 'egx30' ? 'مؤشر EGX 30' : 'مؤشر EGX 70 (متساوي الأوزان)'}</small>
      <b className="hb-total" dir="ltr">{x.close.toLocaleString('en-US', { minimumFractionDigits: 1, maximumFractionDigits: 1 })}</b>
      <div className={'hb-day ' + cls} dir="ltr">{Number.isFinite(x.chg_abs) ? <span>{sg(x.chg_abs, 1)}</span> : null}<span>{up ? '▲' : '▼'} {sg(x.chg, 2)}%</span></div>
      <p className="ixs-s">{closed && lastSess ? (up ? 'المؤشر طالع ' : 'المؤشر نازل ') + (beforeClose0 ? 'في آخر قيمة وصلتنا ' : 'في آخر جلسة ') + '(' + lastSess + ')' : up ? 'المؤشر طالع النهارده' : 'المؤشر نازل النهارده'}</p>
      {closed && lastSess ? <p className="ixs-t">{beforeClose0 ? 'آخر قيمة قبل الإقفال، مش إقفال الجلسة' : 'إقفال آخر جلسة'} (<bdi dir="ltr">{lastSess}</bdi>)</p> : j.live ? <><p className="ixs-t">{hasLv ? <>آخر تحديث من المصدر <bdi dir="ltr">{ft(j.loaded_at, true)}</bdi>{lvRd ? <>، آخر قراءة <bdi dir="ltr">{lvRd}</bdi></> : null}</> : <>آخر قراءة <bdi dir="ltr">{ft(j.loaded_at, true)}</bdi></>}. المصدر بيعلن إن الرقم متأخر حوالي {Math.round((j.delay_s || 900) / 60)} دقيقة، مش لحظي.</p><p className="ixs-t">TradingView، متأخر {Math.round((j.delay_s || 900) / 60)} دقيقة</p></>
        : <><p className="ixs-t">{at && <>آخر تغيير <bdi dir="ltr">{at}</bdi>{rAt ? <>، آخر قراءة <bdi dir="ltr">{rAt}</bdi></> : null} · </>}{stampNote(fa)}</p>{!closed && fa && !isTodayCairo(fa) ? <p className="ixs-t">المؤشر لسه ماجالهوش تيك من مصدره النهاردة، فالرقم اللي فوق إقفال سابق مش حركة النهاردة.</p> : null}</>}
      {hasLv && lvl && lvl.q ? (() => { const ln = levelNotAClose(lvl.q); return ln ? <p className="ixs-t" data-level-not-close="1">{ln}</p> : null; })() : null}
      {srcBlocked ? <p className="ixs-t" data-source-blocked="1">بيانات البورصة واقفة{srcBlocked.since ? ' من ' + srcBlocked.since : ''}{srcBlocked.reason ? ': ' + srcBlocked.reason : ''}. المؤشر بيتقرأ من TradingView بس.</p> : null}
    </div>
  </section>;
}

import { useUN, UnNote, unCat, unWhy } from './unavail';
import { useHeld, isHeld, heldLine } from './heldcard';
import { useUni, UniSub, notListed, useUniSlow } from './ui2026/Universe';
import { hasFile } from './ui2026/FileIndex';
const normQ = (s: string) => String(s || '').toLowerCase().replace(/[\u064B-\u0652\u0640]/g, '').replace(/[أإآٱ]/g, 'ا').replace(/ى/g, 'ي').replace(/ة/g, 'ه').trim();

// Index cards fed by the feed blocks indices.egx30 / indices.egx70 {name, close, chg, chg_abs, date, source, fetched_at_utc} in indices.json (15 min cron, TradingView delayed, single source).
// A block is used only if its own date is the latest session date or newer; otherwise the old path (EGX 30) or the bundled last close (EGX 70) is used.
const dmyS = (iso: any) => { const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(iso || '')); return m ? +m[3] + '/' + +m[2] + '/' + m[1] : ''; };
const freshB = (v: any, sess?: string) => !!(v && Number.isFinite(v.close) && Number.isFinite(v.chg) && v.date && (!sess || String(v.date).slice(0, 10) >= String(sess).slice(0, 10)));
// One rule for the tiles: they wait for the published file (up to 5 s) instead of showing an older cached or live value first, so the first read and later reads show the same number.
// One in-flight fetch shared across mounts (same 20 s pattern as fetchEgx30Q): the early-return card and the post-list card share one request, so a remount never discards a nearly done fetch and starts over. A failed fetch is not held: the next caller retries.
let sCache: { at: number; p: Promise<any> } | null = null;
const fetchIndices = (): Promise<any> => {
  if (sCache && Date.now() - sCache.at < 20000) return sCache.p;
  const p = fetch(INDICES_URL + '?t=' + Math.floor(Date.now() / 20000), { cache: 'no-store' }).then(r => (r.ok ? r.json() : null)).catch(() => null);
  p.then(x => { if (x == null && sCache && sCache.p === p) sCache = null; });
  sCache = { at: Date.now(), p };
  return p;
};
function useStatic(): any {
  const [j, setJ] = useState<any>(null);
  const [tried, setTried] = useState(false);
  useEffect(() => { const t = setTimeout(() => setTried(true), 5000); return () => clearTimeout(t); }, []);
  useEffect(() => {
    let dead = false;
    const go = () => fetchIndices().then(x => { if (!dead) { if (x) setJ(x); setTried(true); } });
    go(); window.addEventListener('egx-refresh', go);
    const tm = setInterval(() => { if (document.visibilityState === 'visible' && inSessionNow()) go(); }, 60000);
    return () => { dead = true; clearInterval(tm); window.removeEventListener('egx-refresh', go); };
  }, []);
  return j || (tried ? undefined : null);
}
function IdxCard({ x, title, aria, readAt }: { x: any; title: string; aria: string; readAt?: string }) {
  // A move that rounds to 0.00% but has a real point change: derive the % from the points so the direction matches.
  const c = x.chg === 0 && Number.isFinite(x.chg_abs) && x.chg_abs !== 0 ? (100 * x.chg_abs) / (x.close - x.chg_abs) : x.chg;
  const tiny = c !== 0 && Math.abs(c) < 0.005, up = c >= 0;
  const sg = (v: number, d: number) => (v > 0 ? '+' : v < 0 ? '-' : '') + Math.abs(v).toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
  const todayIso = new Date().toLocaleDateString('en-CA', { timeZone: 'Africa/Cairo' });
  const live = !x.closeOnly && inSessionNow() && String(x.date).slice(0, 10) === todayIso;
  const staleStamp = live && typeof x.fetched_at_utc === 'string' && olderThan(x.fetched_at_utc, 30);
  const fs = typeof x.fetched_at_utc === 'string' ? new Date(x.fetched_at_utc) : null;
  const tm = fs && !isNaN(+fs) ? fs.toLocaleTimeString('en-GB', { timeZone: 'Africa/Cairo', hour: '2-digit', minute: '2-digit', hour12: false }) : '';
  const dd = fs && !isNaN(+fs) ? fs.toLocaleDateString('en-GB', { timeZone: 'Africa/Cairo', day: '2-digit', month: '2-digit' }) : '';
  const at = tm ? (live ? tm : tm + ' ' + dd) : '';
  // Two stamps, never one: the block's stamp is when its number last changed (indices_live.py keeps it while the value holds), and the file's written_at_utc is when we last read the source. One alone misleads: the change stamp makes a flat index look broken, the read stamp would make an unchanged number look fresh (Youssef, 9 Dec 2026).
  const rf = typeof readAt === 'string' && readAt ? new Date(readAt) : null;
  const rtm = rf && !isNaN(+rf) ? rf.toLocaleTimeString('en-GB', { timeZone: 'Africa/Cairo', hour: '2-digit', minute: '2-digit', hour12: false }) : '';
  const rdd = rf && !isNaN(+rf) ? rf.toLocaleDateString('en-GB', { timeZone: 'Africa/Cairo', day: '2-digit', month: '2-digit' }) : '';
  const rAt = rtm ? (live ? rtm : rtm + ' ' + rdd) : '';
  const fm = fs && !isNaN(+fs) ? (() => { const p: any = Object.fromEntries(new Intl.DateTimeFormat('en-GB', { timeZone: 'Africa/Cairo', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).formatToParts(fs).map(z => [z.type, z.value])); return +p.hour * 60 + +p.minute; })() : null;
  const beforeClose = !x.closeOnly && !live && fm !== null && fm < CLOSE_SETTLED + 15; // a stamp before 14:40 is not a close (same rule as Home)
  const sr = typeof x.source === 'string' ? ['TradingView', /delayed 15 min/i.test(x.source) ? 'متأخر 15 دقيقة' : '', /single source/i.test(x.source) ? 'مصدر واحد' : ''].filter(Boolean).join('، ') : '';
  return <section className="hb ixs" aria-label={aria}><div className="hb-top">
    <small>{title}</small>
    <b className="hb-total" dir="ltr">{x.close.toLocaleString('en-US', { minimumFractionDigits: 1, maximumFractionDigits: 1 })}</b>
    {tiny && Number.isFinite(x.chg_abs) ? <div className="hb-day" style={{ color: '#b4bac4' }}>{x.chg_abs < 0 ? 'ناقص ' : 'زائد '}<bdi dir="ltr">{Math.abs(x.chg_abs).toLocaleString('en-US', { minimumFractionDigits: 1, maximumFractionDigits: 1 })}</bdi> نقطة · أقل من <bdi dir="ltr">0.01%</bdi></div>
      : <div className={'hb-day ' + (up ? 'hb-up' : 'hb-down')} dir="ltr">{Number.isFinite(x.chg_abs) ? <span>{sg(x.chg_abs, 1)}</span> : null}<span>{up ? '▲' : '▼'} {sg(c, 2)}%</span></div>}
    <p className="ixs-s">{(up ? 'المؤشر طالع ' : 'المؤشر نازل ') + (live && !staleStamp ? 'النهارده' : live ? 'في آخر قيمة وصلتنا' : x.closeOnly ? 'في إقفال ' + dmyS(x.date) : beforeClose ? 'في آخر قيمة وصلتنا (' + dmyS(x.date) + ')' : 'في جلسة ' + dmyS(x.date))}</p>
    {x.closeOnly ? <p className="ixs-t">إقفال <bdi dir="ltr">{dmyS(x.date)}</bdi>. مش لحظي.</p>
      : <p className="ixs-t">{sr}{sr && at ? ' · ' : ''}{at ? <>آخر تغيير للمؤشر <bdi dir="ltr">{at}</bdi>{rAt ? <>، آخر قراءة <bdi dir="ltr">{rAt}</bdi></> : null}</> : null}{sr || at ? '. ' : ''}مش لحظي، والتاريخ <bdi dir="ltr">{dmyS(x.date)}</bdi>.</p>}
  </div></section>;
}
// The level file (the 10-minute loop) is fresher than the indices block (a */15 cron that lands about once an hour in practice) for most of the session. When the level read validates and its stamp is newer than the block's stamp, the card shows it; otherwise the block stands. After the close the level stamp ages past 20 minutes, the read is rejected, and the block's close shows.
function useLevel(which: 'egx30' | 'egx70'): { ms: number; q: any; at: string } | null {
  const [r, setR] = useState<{ ms: number; q: any; at: string } | null>(null);
  useEffect(() => {
    let dead = false;
    const key = which === 'egx30' ? 'EGX30' : 'EGX70EWI';
    const go = () => fetchLevelQ(key).then(q => {
      const ms = q && q.quote && q.quote.timestamp ? Date.parse(q.quote.timestamp) : NaN;
      if (!dead && Number.isFinite(ms)) setR({ ms, q, at: new Date().toISOString() });
    }).catch(() => { if (!dead) setR(null); }); // a rejected or failed read drops any older accepted level: the block stands
    go();
    window.addEventListener('egx-refresh', go);
    const tm = setInterval(() => { if (document.visibilityState === 'visible' && inSessionNow()) go(); }, 60000);
    return () => { dead = true; clearInterval(tm); window.removeEventListener('egx-refresh', go); };
  }, [which]);
  return r;
}
function Ix70({ sess }: { sess?: string }) {
  const j = useStatic();
  const lv = useLevel('egx70');
  const [lc, setLc] = useState<any>(null);
  useEffect(() => { let on = true; getLc().then(l => on && setLc(l)); return () => { on = false; }; }, []);
  if (j === null) return <section className="hb ixs" aria-label="مؤشر EGX 70"><div className="hb-top"><small>مؤشر EGX 70 (متساوي الأوزان)</small><p className="eg-note" style={{ margin: 0 }}>بيتحمّل...</p></div></section>;
  const fx = j && j.indices && j.indices.egx70;
  // Order: the feed block, else the bundled last-close file (EWI close of the latest session, same number as Home), else "not arrived".
  const li = lc && lc.indices && lc.indices.egx70ewi;
  const fb = li && lc.session_date ? { close: li.close, chg: li.chg_pct, chg_abs: li.chg_abs, date: lc.session_date, closeOnly: true } : null;
  const x = freshB(fx, sess) ? fx : freshB(fb, sess) ? fb : null;
  const bmx = fx && typeof fx.fetched_at_utc === 'string' ? Date.parse(fx.fetched_at_utc) : NaN; // the level file wins only over a date-fresh block, and only with a newer stamp
  if (freshB(fx, sess) && lv && Number.isFinite(bmx) && lv.ms > bmx) return <IndexSummary which="egx70" lvl={lv} />;
  if (!x) return <section className="hb ixs" aria-label="مؤشر EGX 70"><div className="hb-top"><small>مؤشر EGX 70 (متساوي الأوزان)</small><p className="eg-note" style={{ margin: 0 }}>لسه مش واصل{fx && fx.date && Number.isFinite(fx.close) ? <>: آخر رقم عندنا بتاريخ <bdi dir="ltr">{dmyS(fx.date)}</bdi></> : ''}</p></div></section>;
  return <IdxCard x={x} title="مؤشر EGX 70 (متساوي الأوزان)" aria="مؤشر EGX 70" readAt={j && typeof j.written_at_utc === 'string' ? j.written_at_utc : ''} />;
}
function Ix30({ sess }: { sess?: string }) {
  const j = useStatic();
  const lv = useLevel('egx30');
  if (j === null) return <section className="hb ixs" aria-label="مؤشر EGX 30"><div className="hb-top"><small>مؤشر EGX 30</small><p className="eg-note" style={{ margin: 0 }}>بيتحمّل...</p></div></section>;
  const b = j && j.indices && j.indices.egx30;
  const bm = b && typeof b.fetched_at_utc === 'string' ? Date.parse(b.fetched_at_utc) : NaN; // the level file wins only with a newer stamp; otherwise the block stands
  const bRead = j && typeof j.written_at_utc === 'string' ? j.written_at_utc : '';
  return freshB(b, sess) && !(lv && Number.isFinite(bm) && lv.ms > bm) ? <IdxCard x={b} title="مؤشر EGX 30" aria="مؤشر EGX 30" readAt={bRead} /> : <IndexSummary which="egx30" lvl={lv} />;
}

export function IndexList({ which }: { which: 'egx30' | 'egx70' }) {
  const cmap = useCurMap();
  const nty = useNty();
  const sv = useSV();
  // «جرب تاني» on the failure line. One press asks for a fresh read rather than the cached failure, and the button
  // says it is trying again until the read settles either way. Before this the only way out was reopening the app.
  const [rn, setRn] = useState(0); const [rb, setRb] = useState(false); const sqAt = React.useRef(0);
  const [d0, err, slowL, , sq] = useJson('idx/index.json', rn);
  const st = useLiveStore(); const lpf = useLivePrices();
  const U = useUni();
  const UNL = useUN();
  const d = React.useMemo(() => overlay(d0, st), [d0, st.feed, st.file]);
  const [sort, setSort] = useState<'val' | 'up' | 'down'>('val');
  const [q, setQ] = useState('');
  const retryIndex = () => { if (rb) return; setRb(true); sqAt.current = sq; setRn(x => x + 1); };
  // the button stops saying «بيحاول تاني...» when the attempt it started has settled, not before it starts
  React.useEffect(() => { if (rb && sq !== sqAt.current) setRb(false); }, [sq, rb]);
  const spk = useSpark(); const tvfL = useTvFile();
  // The store's own row for every listed code. The badge and the dimming read this, not membership in idx/index.json,
  // which only ever held the 30 EGX30 and 69 EGX70 members; without it the other 129 rows borrowed the nearest wording
  // and claimed a missing date about stocks whose data was current.
  const [siRows, setSiRows] = React.useState<Record<string, any> | null>(null);
  React.useEffect(() => { let on = true; loadStoreIndex().then(si => { const r = si && (si as any).rows; if (on && r && typeof r === 'object' && !Array.isArray(r)) setSiRows(r); }).catch(() => {}); return () => { on = false; }; }, []);
  const UN = useUN();
  const title = which === 'egx30' ? 'EGX 30' : 'EGX 70';
  if (err || rb) return <div className="eg-pad"><h2 className="eg-h">{title}</h2>{which === 'egx30' ? <Ix30 /> : null}<p className="eg-note">مقدرتش أحمل القايمة.</p><button type="button" onClick={retryIndex} disabled={rb} style={{ minHeight: 44, minWidth: 44, padding: '0 18px', fontSize: 15, borderRadius: 10, border: '1px solid #2a3442', background: 'transparent', color: 'inherit', cursor: rb ? 'default' : 'pointer', opacity: rb ? 0.6 : 1 }}>{rb ? 'بيحاول تاني...' : 'جرب تاني'}</button></div>;
  if (!d) return <div className="eg-pad"><h2 className="eg-h">{title}</h2>{which === 'egx30' ? <Ix30 /> : null}<p className="eg-note">{slowL ? SLOW_AR : 'بحمّل القايمة...'}</p></div>;
  const nq = normQ(q); const tvcL = tvCov(tvfL, (d.rows || []).filter((r: any) => r.lists && r.lists.includes(which) && r.live && !r.over && r.code !== 'VLMR')); // after the close, rows with a TradingView close row use the stock page wording
  // One rule for the percent a row shows, used by the row and by the count lines so their numbers match: none for restricted or USD rows, rows over the trade limit, rows with no close date outside live, and a single-source zero (it cannot be told from no data).
  // The list's close date: the newest date among the list's own rows that carry a price (same rows as the list, VLMR left out), by
  // feed.lastPricedDate. A row without a price cannot set a close in either direction, which is what keeps one stale unpriced row from
  // dragging the close back and one forward-dated row from stripping the percent off every other row.
  const LD = lastPricedDate((d.rows || []).filter((r: any) => r.code !== 'VLMR' && r.lists && r.lists.includes(which)));
  // The stamp the list is actually showing: the live price file's own read time. The shipped index file's asof froze on 26/11 when Starta stopped, so it is only the fallback.
  const fileAt = lpf && typeof (lpf as any).fetched_at_utc === 'string' ? (lpf as any).fetched_at_utc : '';
  // A snapshot is named by the price's own time. The overlay carries it when the list's own rows are snapshots; when they are not (the
  // index file is older than the live file, so closedSnap finds no base for these rows and leaves them alone) the rows still show live
  // file prices, so the price's own time is the oldest quote in that file. The writer's stamp is the last resort, never the first.
  // The per-row price times are not a snapshot: they are one last-trade time per stock, of different ages, and the
  // OLDEST of them describes the least active stock rather than the moment the file was read. Taking the min named the
  // page's snapshot by that stock and printed a time ~2 hours behind the file it was describing (fixed 16 Dec 2026).
  // The newest price time is the snapshot's own time, within seconds of the file's fetched_at_utc.
  const ownAtIso = (() => { const pr: any = (lpf && (lpf as any).prices) || {}; const a = Object.keys(pr).map(k => Number(pr[k] && pr[k].ut)).filter(u => Number.isFinite(u) && u > 0); return a.length ? new Date(Math.max.apply(null, a) * 1000).toISOString() : ''; })();
  const atIso = (!inSessionNow() && d.snap && d.asof ? d.asof : '') || ownAtIso || fileAt || '';
  const atDm = atIso ? (() => { try { return new Date(atIso).toLocaleDateString('en-GB', { timeZone: 'Africa/Cairo', day: '2-digit', month: '2-digit' }); } catch { return ''; } })() : '';
  // Date formatters. The close the change is measured from is prevLD, defined below, resolved from the session of the price on screen.
  const dmC = (x: string) => (x ? x.slice(5).split('-').reverse().join('/') : '');
  const hmC = (iso: string) => { try { return new Date(iso).toLocaleTimeString('en-GB', { timeZone: 'Africa/Cairo', hour: '2-digit', minute: '2-digit', hour12: false }); } catch { return ''; } };
  const hmCd = (iso: string) => { try { return new Date(iso).toLocaleDateString('en-GB', { timeZone: 'Africa/Cairo', day: '2-digit', month: '2-digit' }); } catch { return ''; } };
  const snapD = d.snap && d.asof ? (() => { try { return new Date(d.asof).toLocaleDateString('en-GB', { timeZone: 'Africa/Cairo', day: '2-digit', month: '2-digit' }); } catch { return ''; } })() : '';
  // The base the change is measured from: the trading session before the session of the price actually on screen, from the calendar
  // (feed.prevTradingDay, the same holiday list the rest of the app uses), so a holiday is not a session and a Thursday close is measured
  // from Wednesday. The session of the price is the live snapshot's own date when one is displayed, and the list's close date when the
  // list's own closes are displayed - a change belongs to the session it is measured TO, and its base is the session before that one.
  // This is why the base is not simply prevTradingDay(list close): with a snapshot newer than the shipped close, the shipped close IS the
  // base (24 Dec 2026: a 24/12 snapshot is measured from the 23/12 close, not from the 22/12 one). When the calendar cannot resolve the
  // base it stays empty and every sentence that would name it prints the price source and stops: no date is printed that cannot be stood
  // behind, and the date most rows carry is never used as a fallback.
  const priceSess = (!inSessionNow() && d.snap && d.asof ? String(d.asof).slice(0, 10) : '') || LD;
  const prevLD = changeBase(priceSess);
  const bdL = dmC(prevLD);
  const showPct = (r: any): number | null => ((nty && nty[r.code]) || (cmap && cmap[r.code] === 'USD') || r.over || wildRow(lpf, r.code, r.chg) || (!r.live && !r.date) || (!r.live && r.single_source === true) || (!r.live && !!LD && r.date !== LD) || (!r.live && !!d.snap) || !Number.isFinite(r.chg)) ? null : r.chg;
  // A row the writer flagged as prev_mismatch prints its price with no change; the clause says why, so the reader is not left guessing.
  // The three tabs rank every app stock from live_prices.json, not only this list. Rows the writer excludes (rejected, prev_mismatch, held_back) are out of all three tabs.
  const byCode: Record<string, any> = {}; (d.rows || []).forEach((r: any) => { byCode[r.code] = r; });
  const nmOf = (code: string): string => { const b = byCode[code] || {}; return b.name || (UNL && UNL.names && UNL.names[code]) || (UNL && UNL.map && UNL.map[code] && (UNL.map[code] as any).name_ar) || ((DATA as any).stocks && (DATA as any).stocks[code] && (DATA as any).stocks[code].name) || code; };
  const rows = rankMarket(lpf, sort, byCode).map((x: any) => ({ ...(x.base || {}), code: x.code, name: arName(x.code, nmOf(x.code)), price: x.price, chg: x.chg, val: x.val, vol: x.vol, date: x.date || (x.base && x.base.date), lists: (x.base && x.base.lists) || [], live: true, votes: (siRows && siRows[x.code] && siRows[x.code].indicators && siRows[x.code].indicators.votes) || (x.base && x.base.votes), short: !!(siRows && siRows[x.code] && siRows[x.code].short), stStatus: siRows && siRows[x.code] ? siRows[x.code].status : undefined, ok: (x.base && x.base.ok) || (!!(siRows && siRows[x.code]) && ['normal', 'short', 'flagged'].includes(siRows[x.code].status) && Number(siRows[x.code].close) > 0), full: x.base && x.base.full })).filter((r: any) => !nq || (normQ(r.code) + ' ' + normQ(r.name)).includes(nq));
  // A member of this list with no live row today stays on the page: last close, its date, and no % change. It sits below the ranking, which is unchanged.
  const inRank = new Set(rows.map((r: any) => r.code));
  const noLive = staleMembers(d.rows || [], inRank, which).filter((r: any) => !nq || (normQ(r.code) + ' ' + normQ(r.name)).includes(nq));
  const allRows = rows.concat(noLive);
  const nShown = rows.filter((r: any) => r.live && !(r.over || wildRow(lpf, r.code, r.chg))).length;
  const TOT = U && U.ok && (U as any).total > 0 ? (U as any).total : rows.length; // the universe the line above names, so the counts below add up to it
  // One coverage figure for the page, counting the rows this page shows: price with a change, price without one, and how
  // many of the universe are not on this list. The whole-market count lives in the note, said about the price file.
  const COV = (() => {
    if (!(rows.length > 0)) return '';
    const wl = (r: any) => !!(r.over || wildRow(lpf, r.code, r.chg));
    if (inSessionNow()) {
      const n = rows.filter((r: any) => r.live && !wl(r)).length;
      const o = rows.filter(wl).length;
      const m = rows.filter((r: any) => !wl(r) && !r.live && r.price == null).length;
      const dt = LD ? LD.slice(5).split('-').reverse().join('/') : '';
      const c = rows.filter((r: any) => !r.live && !wl(r) && !!LD && r.date === LD).length;
      const z = rows.length - n - o - c;
      if (n === 0) return 'مفيش أسعار دلوقتي، والأسعار ' + (d.nLive ? 'لآخر جلسة من غير نسبة' : 'والنسب لآخر جلسة') + (o > 0 ? '، و' + o + ' سهم حركتهم فوق حد التداول فمش بنعرض لهم نسبة' : '') + (m > 0 ? '، و' + m + ' سهم مفيش سعر لقطة ليهم في القايمة دي' : '') + '.';
      return n + ' من ' + rows.length + ' سهم في القايمة عليهم ' + (marketPhaseNow() === 'continuous' ? 'سعر لحظي دلوقتي' : marketPhaseNow() === 'auction' ? 'آخر سعر في مزاد الإغلاق (السوق قفل على التداول المستمر)' : marketPhaseNow() === 'tradeAtClose' ? 'آخر سعر في التداول بسعر الإقفال' : 'آخر لقطة سعر (السوق قفل)') + (c > 0 ? '، و' + c + ' سهم بسعر إقفال' + (dt ? ' ' + dt : '') + ' من غير نسبة' : '') + (z > 0 ? '، و' + z + ' سهم ' + (dt ? 'تاريخ إقفالهم مختلف عن ' + dt + ' أو ناقص' : 'من غير نسبة') : '') + (o > 0 ? '، و' + o + ' سهم حركتهم فوق حد التداول فمش بنعرض لهم نسبة' : '') + (m > 0 ? '، و' + m + ' سهم مفيش سعر لقطة ليهم في القايمة دي' : '') + '.';
    }
    if (nq) return '';
    const pxOn = (r: any) => !wl(r) && r.price != null;
    const nA = allRows.filter((r: any) => pxOn(r) && showPct(r) !== null).length;
    const nPO = allRows.filter((r: any) => pxOn(r) && showPct(r) === null).length;
    const nO = allRows.filter(wl).length;
    const nMiss = allRows.filter((r: any) => !wl(r) && r.price == null).length;
    const nX = Math.max(0, TOT - allRows.length);
    return (nA > 0 ? nA + ' من ' + allRows.length + ' سهم في القايمة عليهم ' + tvPhrase(tvcL, 'سعر لقطة ' + atDm + ' الساعة ' + hmC(atIso)) + (bdL ? ' وتغيّر من إقفال ' + bdL : '') : nPO + ' من ' + allRows.length + ' سهم في القايمة عليهم سعر' + (bdL ? ' وتغيّر إقفال ' + bdL : '')) + (nPO > 0 ? '، و' + nPO + ' سهم بسعر من غير نسبة' : '') + (nO > 0 ? '، و' + nO + ' سهم حركتهم فوق حد التداول فمش بنعرض لهم نسبة' : '') + (nMiss > 0 ? '، و' + nMiss + ' سهم مفيش سعر لقطة ليهم في القايمة دي' : '') + (nX > 0 ? '، و' + nX + ' سهم من ' + TOT + ' مش في القايمة دي' : '') + '.';
  })();
  const MKF = priceFileCountAr(lpf, U && U.ok ? (U as any).total : undefined); // the price file's own count, for the note
  const chip = (id: 'val' | 'up' | 'down', n: string) => <button type="button" className={'eg-chip' + (sort === id ? ' on' : '')} onClick={() => setSort(id)}>{n}</button>;
  return <div className="eg-pad ix">
    <h2 className="eg-h">{title} <span className="ix-n">{nq ? '· نتايج البحث (' + rows.length + ')' : U && U.ok ? (which === 'egx30' ? '(' + U.n30 + ' سهم)' : '(' + U.n70 + ' من 70)') : ''}</span></h2>
    <UniSub u={U} />
    {which === 'egx30' ? <Ix30 sess={((d.rows || []).find((r: any) => r.date) || {}).date} /> : <Ix70 sess={((d.rows || []).find((r: any) => r.date) || {}).date} />}
    <RefreshBar tvClose={tvcL} none={inSessionNow() && !nShown} at={nShown ? atIso : undefined} src={nShown ? d.src : undefined} closeDate={dmC(prevLD)} closeOnly={!inSessionNow() && !nShown} />
    {COV ? <p className="eg-note" style={{ margin: '4px 0' }}>{COV}</p> : null}
    <IdxDated snap={!inSessionNow() && d.snap && d.asof ? d.asof : fileAt} />

    <label className="ix-search"><svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5" fill="none" stroke="currentColor" strokeWidth="2"/><path d="M15.5 15.5 21 21" stroke="currentColor" strokeWidth="2" strokeLinecap="round"/></svg><input type="search" value={q} onChange={e => setQ(e.target.value)} placeholder="ادخل رمز أو اسم الشركة" aria-label="بحث عن سهم" autoComplete="off" /></label>
    <ListNote line="الحالة وصف للسعر من المتوسطات، مش توصية." date={nShown > 0 && atDm ? atDm : !inSessionNow() && d.snap && snapD ? snapD : LD ? LD.slice(5).split('-').reverse().join('/') : ''}>
      <p>الأسعار: {!inSessionNow() && d.snap && snapD ? ((!d.rows.some((r: any) => r.snapPre) && tvAllFinalWord(d.rows, d.asof)) || tvPhrase(tvcL, 'لقطة ' + snapD + ' الساعة ' + hmC(d.asof) + ' (مش إقفال، ومش لحظي)')) + (bdL ? '، والتغيّر من إقفال ' + bdL : '') : stampNote(atIso, d.src === 'tv' ? 30 : 20)}. التغيّر يومي. الحالة وصف للسعر من متوسط 200 و50 جلسة، مش توصية.{which === 'egx70' ? ' ' + d.note70 : ''}</p>
      {MKF ? <p>{MKF}</p> : null}
      <p>الدايرة = عدد الفحوص الفنية الإيجابية من 5 (اتجاه طويل، متوسط، ماكد، RSI، حجم). الخط = إقفال آخر 30 جلسة.</p>
    </ListNote>
    <div className="eg-chips">{chip('val', 'الأعلى تداولًا')}{chip('up', 'الأكثر ارتفاعًا')}{chip('down', 'الأكثر هبوطًا')}</div>
    {SCOPE_ON ? <p className="eg-note" style={{ margin: '4px 0' }}>{scopeAr(U && U.ok ? U.total : undefined)}</p> : null}
    {outOfRankingAr(lpf) ? <p className="eg-note" style={{ margin: '4px 0' }}>{outOfRankingAr(lpf)}</p> : null}
    <p className="eg-note ix-lg"><b>الحجم:</b> عدد الأسهم اللي اتداولت. <b>القيمة:</b> فلوس التداول بالمليون جنيه.</p>
    <p className="chp-x">{xHome.value} {xList.score}</p>
    {!inSessionNow() && tvcL.n > 0 && tvcL.date && LD && tvcL.date > LD ? <p className="eg-note">{'العلامات (فوق وتحت 200 و50) والقراءة الفنية هنا محسوبة على إقفال ' + dmAr(LD) + '، وصفحة السهم محسوبة على إقفال ' + dmAr(tvcL.date)}.</p> : null}
    <IdxBlockedNote live={nShown > 0} cur={LD || undefined} stale={LD ? rows.filter((r: any) => r.date && r.date < LD).length : 0} />
    <ListHead mid="آخر 30 جلسة" />
    {nq && rows.length === 0 ? (() => {
      // A search that matches a stock in the universe but has no row here is not "no such stock": the stock exists, and the
      // page owes the reader its state and why it has no row, rather than denying it exists because it has no price today.
      const mem = U && U.ok ? [...U.s30, ...U.s70, ...U.sO] : [];
      const hit = mem.find(c => normQ(c).includes(nq)) || mem.find(c => normQ((UN && UN.names && UN.names[c]) || '').includes(nq));
      if (!hit) return <p className="eg-note">مفيش سهم بالاسم ده في EGX 30 أو EGX 70.</p>;
      const u = UN && UN.rows ? UN.rows.find((r: any) => String(r.code).toUpperCase() === hit) : null;
      const why = noPriceWhyAr(lpf, hit);
      return <p className="eg-note">{hit} في الكون بس مالوش صف في القايمة دي: {why ? 'مفيش سعر، ' + why : unCat(u) + (u && unWhy(u) ? '، ' + unWhy(u) : '')}. <Link to={'/s/' + hit}>صفحة السهم</Link></p>;
    })() : null}
    {allRows.map((r: any) => {
      // The line is built from store/index.json, so it is held to THAT session, not to the price on the row: the scanner
      // moves the row's price before the close job has processed the session, and comparing the two dates drew nothing
      // for exactly the window a reader looks at (13 Dec 2026, the first build after the spark regen landed).
      const sparkFrom = siRows && siRows[r.code] && siRows[r.code].date ? String(siRows[r.code].date) : (r.date ? String(r.date) : '');
      const to = r.full ? '/' + r.code.toLowerCase() : '/s/' + r.code;
      const vl = <><span className="ls-c1"><bdi dir="ltr">{r.vol != null && !(nty && nty[r.code]) ? shortN(r.vol) : '-'}</bdi> <bdi>سهم</bdi></span><span className="ls-c2">{r.val != null && !(nty && nty[r.code]) && !(cmap && cmap[r.code] === 'USD') ? <><bdi dir="ltr">{Math.round(r.val / 1e6).toLocaleString('en-US')}</bdi> <bdi>مليون جنيه</bdi></> : null}</span></>;
      return <ListRow key={r.code} to={to} off={!(r.ok || r.full) && !(UNL && UNL.cards.includes(String(r.code).toUpperCase()))} name={r.name} code={r.code} flag={<LcFlag code={r.code} small />} tag={nq ? (r.lists.includes('egx30') ? 'EGX 30' : r.lists.includes('egx70') ? 'EGX 70' : '') : undefined} badge={statusBadge(r)} score={voteScore(r)} spark={<ListSpark c={spk && spk[r.code] && (!spk._asof || !sparkFrom || String(spk._asof) >= sparkFrom) ? spk[r.code].c : undefined} />} price={nty && nty[r.code] || (r.over || wildRow(lpf, r.code, r.chg)) ? undefined : r.price != null ? unitPx(sv, r.code, fmt(r.price)) : siRows && siRows[r.code] && typeof siRows[r.code].close === 'number' ? unitPx(sv, r.code, fmt(siRows[r.code].close)) : undefined} chg={showPct(r)} na={nty && nty[r.code] ? 'مقيد مؤقتًا ولسه ماتداولش' : (r.over || wildRow(lpf, r.code, r.chg)) ? 'حركة اليوم أكبر من حد التداول، فمش بنعرض السعر ولا النسبة' : undefined} volLine={vl} extra={r.staleClose ? <em className="eg-note" style={{ fontStyle: 'normal', fontSize: 12 }}>{'بسعر إقفال ' + dmC(r.staleClose) + ' من غير نسبة'}</em> : !(nty && nty[r.code]) && !(r.over || wildRow(lpf, r.code, r.chg)) && !(cmap && cmap[r.code] === 'USD') ? <PrelimTag code={r.code} lastOfficial={r.date || null} lastClose={typeof r.close === 'number' ? r.close : null} /> : undefined} />;
    })}
    <p className="eg-note">{!inSessionNow() && tvAllFinalWord(d.rows, atIso) ? tvAllFinalWord(d.rows, atIso) : !inSessionNow() && tvcL.n > 0 && tvcL.date ? tvPhrase(tvcL, 'لقطة ' + atDm + ' ' + hmC(atIso)) : null}{!inSessionNow() && (tvAllFinalWord(d.rows, atIso) || (tvcL.n > 0 && tvcL.date)) ? ' · ' : ''}الأسهم اللي فيها تاريخ ناقص بتظهر بالسعر بس.</p>
  </div>;
}

function Card({ k, f, code }: { k: string; f: any; code?: string }) {
  const t = CARD_TEXT[k]; if (!t) return null;
  const fl = f.fields || {}, dv = f.derived || {};
  const raw = k in fl ? fl[k] : k === 'pe' ? dv.pe : k === 'pb' ? dv.pb : k === 'roe_ttm_pct' ? dv.roe_ttm_pct : null;
  if (raw == null) return null;
  const val = k === 'earnings_per_share_basic_ttm' ? raw.toFixed(2) + ' ج' : k === 'net_margin_ttm' || k === 'roe_ttm_pct' ? raw.toFixed(1) + '%' : k === 'pe' || k === 'pb' ? raw.toFixed(2) + ' مرة' : big(raw) + ' ج';
  return <div className="gd-it mid"><div className="gd-h"><span>{t.title}</span><b dir="ltr">{val}</b></div>
    <p><em>يعني إيه: </em>{t.what}</p><p><em>تأثيره على السهم: </em>{t.effect}</p>
    <p className="ix-lbl">{AUTO_LABEL} · {periodAr(f.period, code)}</p></div>;
}
function AutoFin({ f, code }: { f: any; code?: string }) {
  const noPE = useHidePE(code || '');
  if (!f) return <div className="gd-sum">{NO_DATA}<small>{AUTO_LABEL}</small></div>;
  const tpl: Tpl = f.template; const fl = f.fields || {}, dv = f.derived || {};
  const cards = (CARDS[tpl] || CARDS.standard).filter(k => !(noPE && (k === 'pe' || k === 'pb'))).map(k => <Card key={k} k={k} f={f} code={code} />).filter(Boolean);
  const bits: string[] = [];
  const ni = fl.net_income_ttm ?? fl.net_income_fy;
  if (ni != null) bits.push((fl.net_income_ttm != null ? 'ربح آخر 12 شهر ' : 'ربح آخر سنة مالية ') + big(ni) + ' ج.م');
  if (tpl === 'standard' || tpl === 'bank') { if (dv.pe != null && !noPE) bits.push('السهم بيتداول بمضاعف ربحية ' + dv.pe.toFixed(1) + ' مرة'); }
  else if (dv.pb != null && !noPE) bits.push('السهم بيتداول بـ ' + dv.pb.toFixed(2) + ' مرة القيمة الدفترية');
  return <>
    <p className="gd-sum">{bits.length ? bits.join('، ') + '.' : NO_DATA}<small>{AUTO_LABEL} · {periodAr(f.period, code)} · {TPL_NAME[tpl]}</small></p>
    <p className="gd-foot">{AUTO_NOTE}</p>
    <details className="gd-det"><summary>التفاصيل</summary>{cards.length ? cards : <p className="gd-foot">{NO_DATA}</p>}<p className="gd-foot">{TPL_NOTE[tpl]}</p></details>
  </>;
}
function AutoFair({ f, close, code }: { f: any; close: number; code?: string }) {
  const fv = f && f.fair_value;
  if (!fv || !fv.low_base_high) return <p className="gd-sum">{NO_DATA}<small>{fv && fv.reason ? fv.reason + ' · ' : ''}{AUTO_LABEL}</small></p>;
  const [lo, mid, hi] = fv.low_base_high;
  const pos = close < lo ? 'تحت أقل رقم في' : close > hi ? 'فوق أعلى رقم في' : 'جوه';
  const fmx = (x: number) => (x >= 1 ? x.toFixed(2) : x.toFixed(3));
  return <div className="gd-fv"><h4>مدى تقديري بمضاعفات عامة · {AUTO_LABEL}</h4>
    <p className="gd-sum">السعر الحالي {pos} المدى التقديري (الحذر {fmx(lo)}، المتفائل {fmx(hi)}).<small>مضاعفات افتراضية عامة مش مبنية على دراسة السهم · {periodAr(f.period, code)}</small></p>
    <div className="gd-rng"><div><small>حذر</small><b dir="ltr">{fmx(lo)}</b></div><div><small>أساسي</small><b dir="ltr">{fmx(mid)}</b></div><div><small>متفائل</small><b dir="ltr">{fmx(hi)}</b></div></div>
    <div style={{ marginTop: 6 }}><small style={{ color: '#a5aab2', fontSize: '11.5px', lineHeight: 1.6 }}>{AUTO_DISCLAIMER}</small></div>
    <details className="gd-det"><summary>التفاصيل</summary><p className="gd-foot">{FV_METHOD(fv.basis, fv.multiples)}</p><p className="gd-foot">{TPL_NOTE[f.template as Tpl]}</p></details></div>;
}

// The same pb read the decision card makes: one shared request per stock (pbcard.ts), and a failed read stays null here
// because the fair block has nothing to say about it.
const pbCardFile = (code: string) => loadPbCard(code).then(x => (x === PB_FAILED ? null : x));
function usePbCard(code: string) { const [d, setD] = React.useState<any>(null); React.useEffect(() => { let on = true; setD(null); pbCardFile(code).then(x => { if (on) setD(x); }); return () => { on = false; }; }, [code]); return d; }
// The jump dates the page can name for itself, from the store file's own list: a line never points at a banner that may not be rendered.
export const jumpWhen = (s: any): string => { const j = Array.isArray(s && s.storeJumps) ? s.storeJumps : []; const ds = j.filter((x: any) => Array.isArray(x) && /^\d{4}-\d{2}-\d{2}$/.test(String(x[0]))).slice(0, 2).map((x: any) => String(x[0]).split('-').reverse().join('/')); return ds.length === 1 ? ' في ' + ds[0] : ds.length ? '، منها ' + ds[0] + ' و' + ds[1] : ''; };
// Header name: keep the page's own Arabic name, and reach for the checked table only when that name is missing, the ticker itself, or dirty. A table entry never overrides a good page name.
const hdrNameOf = (c: string, nm: string): string => { const t = String(nm || '').trim(); const ticker = !t || t.toUpperCase() === String(c || '').toUpperCase(); return guarded(c) ? nameOf(c, t) : (ticker ? nameOf(c, t) : t); }; // guarded pages keep the old behaviour exactly; elsewhere the checked table is used only when the page has no name at all
export function IdxStock() {
  const { code: kc0 = '' } = useParams();
  const kc = routeCode(kc0); // #/s/comi opens the same page as #/s/COMI
  const okp = usePageGate(kc); const uniSlow = useUniSlow();
  const UL = useUni();
  const stt = useStatus(kc); // a registered stock that has not traded yet still gets a page instead of 'الصفحة دي مش موجودة'
  if (isRemoved(kc)) return <div className="eg-pad" style={{ paddingTop: 54 }} data-not-found="1"><h2 className="eg-h">الصفحة دي مش موجودة</h2><p className="eg-note">اللينك ده قديم أو الصفحة اتشالت.</p><Link className="eg-back" to="/home">← الرئيسية</Link></div>;
  // a code with a published page opens even when it is not in the market universe (IRON is under liquidation and has no store row)
  if (notListed(UL, kc) && !READY().includes(kc)) {
    // A stock can be registered with EGX and not trading yet (NBCC, temporary listing 26 August 2026). It is not in a list, so it stays out of the counts,
    // but a link to it must land on a page that says there is nothing to show. No price is invented from the par value it was registered at.
    if (stt && stt.status === 'not_trading_yet') return <NotTradedYet code={kc} st={stt} />;
    return <div className="eg-pad" style={{ paddingTop: 54 }} data-not-found="1"><h2 className="eg-h">الصفحة دي مش موجودة</h2><p className="eg-note">اللينك ده قديم أو الصفحة اتشالت.</p><Link className="eg-back" to="/home">← الرئيسية</Link></div>;
  }
  if (!okp || UL === undefined) return <p className="eg-note" data-gate-slow={uniSlow ? '1' : '0'}>{uniSlow ? SLOW_AR : 'بحمّل...'}</p>;
  return <IdxStockInner key={kc} />;
}

// A registered stock that has not traded: the page prints the status line the data file carries and says plainly that there is no price to show.
// The sentence below is bound to that status line and to the date it carries, because the status is our record as of a date, not a
// standing fact about the market (same class as the AJWA reason line, 11 Dec 2026).
function NotTradedYet({ code, st }: { code: string; st: any }) {
  const nm = String(st && st.name ? st.name : code);
  return <div className="eg-pad" style={{ paddingTop: 54 }} data-not-traded="1">
    <Link className="eg-back" to="/others">← باقي الأسهم</Link>
    <h2 className="eg-h">{nm} <small dir="ltr">{code}</small></h2>
    {st && st.status_ar ? <p className="eg-note" data-status-line="1">{String(st.status_ar)}</p> : null}
    <p className="eg-note">مفيش سعر نعرضه: السهم مسجل عند البورصة ولسه ماتداولش في آخر معلومة عندنا{st && st.status_ar ? ' اللي فوق' : ''}، فمفيش إقفال ولا شارت ولا تحليل فني{st && st.status_ar ? '، والسطر اللي فوق هو آخر حاجة عندنا عنه' : ''}.</p>
  </div>;
}

export function PageSwitch({ k, old }: { k: string; old: React.ReactElement }) {
  const ok = usePageGate(k); usePage(k);
  if (!ok) return <p className="eg-note">بحمّل...</p>;
  return PAGED(k) ? <IdxStockInner key={k} code={k} /> : old;
}
function IdxStockInner({ code: codeP }: { code?: string }) {
  // The close line's age is our read of the live file; IdxStockInner renders that line, so it takes the read here.
  const lpf = useLivePrices();
  const prm = useParams();
  const U0 = useUni();
  const code0 = routeCode(codeP || prm.code || ''); // the route code is case-insensitive
  const code = U0 && U0.ok && /^EGS/i.test(code0) ? U0.canon(code0) : code0; // an alias ISIN opens the canonical stock
  const [s1, err1, slow1, net1] = useJson('idx/' + code + '.json');
  const [ixN] = useJson('idx/index.json');
  // A corrected figure says so where the reader is: the corrections note is its own tiny file (build.mjs writes it from
  // fairvalue/mirror_corrections.json), so this line does not depend on which tab or disclosure the study note sits in.
  const [corrN] = useJson('studies_rest/studies_rest/corrections_note.json');
  const six = !!((DATA as any).stocks || {})[code]; // the six keep data.json first: that path carries the labelled TradingView close bars
  const stName = (ixN && Array.isArray(ixN.rows) && (ixN.rows.find((r: any) => r.code === code) || {}).name) || (s1 && s1.name) || code;
  const stS = useStoreStock(code, arName(code, stName), STORE_FIRST && !six); // s, done, slow, fail: a stalled or failed store read is shown, not swallowed // store/CODE.json first, the old sources stay as fallbacks
  // The 6 portfolio stocks have no idx/CODE.json: their bars live in data.json (Starta, plus TradingView days after Starta's last bar). Use them instead of the bar-less client stub.
  const sD: any = ((DATA as any).stocks || {})[code]; const dOk = !!(err1 && !!((DATA as any).stocks || {})[code] && sD && sD.ok && Array.isArray(sD.bars) && sD.bars.length >= 60);
  const cl = useClientStock(code, !!err1 && !dOk && stS.done); // the others facts block (cl.row) stays for every code without an idx file, store or not
  const tvs = useTvStock(stS.s || (stS.done ? (s1 || (dOk ? sD : null) || cl.s) : null), code); const s = tvs.s; const tvr = tvs.tv; const tvRow = tvs.row; // TradingView close bar appended while Starta lacks that date
  const err = !!err1 && !dOk && stS.done && !stS.s && cl.done && !cl.s;
  usePage(code); const pm0 = pageOf(code); // the page JSON, for the absence rows on the fallback surface below
  const [fund] = useJson('fundamentals.json');
  const [fundR] = useJson('fundamentals_rest.json');
  const study = useStudy(code);
  const pbCard = usePbCard(code); // the same file the decision card and the fair blocks read: a range exists on the page only when this has low and high
  const hsHeld = useHeld(); const isWh = isHeld(hsHeld, code); // the card's own withheld state, from fairvalue/card_status.json
  const [ix0] = useJson('idx/index.json');
  const st = useLiveStore();
  const ix = React.useMemo(() => overlay(ix0, st), [ix0, st.feed, st.file]);
  const reviewed = isReviewed(code);
  const v7NR = isV7(code) && !reviewed && !PAGED(code);
  const fairNew = useFairNew(code);
  const cur = useCur(code);
  const stx = useStatus(code);
  const pgT = usePage(code);
  const UNS = useUN();
  const unr = UNS && !PAGED(code) ? UNS.map[String(code).toUpperCase()] || null : null;
  const hasCard = !!UNS && UNS.cards.includes(String(code).toUpperCase());
  const unNode = unr && !hasCard ? <div className="gd-sum">{unWhy(unr) ? <><b>{unCat(unr)}:</b> {unWhy(unr)}</> : <b>{unCat(unr)}</b>}</div> : null;
  const held = HELD.includes(code);
  const finNew = !!(PAGED(code) && pgT && pgT.fin_items_ar);
  const [tf, setTf] = useState<TF>('D'); const [n, setN] = useState(130);
  const [t, setT] = useState({ sma: true, vol: false, rsi: false, macd: false, plan: false, bb: false });
  const trows = React.useMemo(() => s && !s.nohist ? mkRows(resample(s.bars, tf)) : [], [s, tf]);
  const row = ix && ix.rows.find((r: any) => r.code === code);
  const prelim0 = usePrelim(code, s && s.officialDate ? String(s.officialDate) : s && Array.isArray(s.bars) && s.bars.length ? String(s.bars[s.bars.length - 1][0]) : null, stx ? stx.status : undefined, !s || !!s.nohist || tf !== 'D');
  const prelim = tvRow ? null : prelim0; // a TradingView close row replaces the preliminary candle
  const isOther = !!cl.s || (!!err1 && !dOk && !row);
  useEffect(() => { (window as any).__egxOther = isOther; window.dispatchEvent(new Event('egx-nav')); return () => { (window as any).__egxOther = false; window.dispatchEvent(new Event('egx-nav')); }; }, [isOther]);
  const back = isOther ? '/others' : row && !row.lists.includes('egx30') ? '/egx70' : '/egx30';
  const tg = (key: keyof typeof t, name: string) => <button type="button" className={'eg-chip' + (t[key] ? ' on' : '')} aria-pressed={t[key]} onClick={() => setT({ ...t, [key]: !t[key] })}>{t[key] ? '✓ ' : ''}{name}</button>;
  // A price-only code with no live row today is not a code without price data: when the pb card carries a dated last close,
  // show that close with the date it was printed and say we hold no newer trading rows for it, instead of the
  // not-in-the-price-data line, which is a false statement about a stock that simply has no print yet (QA 7 Dec 2026).
  // The sentence stops at what we hold: 'no newer rows' is ours, 'it has not traded today' is the market's and we do not
  // know it (AJWA printed both on one page on the live build, 11 Dec 2026).
  const pbLast: any = (pbCard && typeof pbCard.price === 'number' && pbCard.price > 0 && typeof pbCard.price_date === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(pbCard.price_date)) ? pbCard : null;
  const pbDay = pbLast ? (pbLast.price_date.slice(8, 10) + '/' + pbLast.price_date.slice(5, 7)) : '';
  const clRow: any = cl.row || (pbLast ? { symbol: code, name_ar: pbLast.name_ar || '', name_en: code, sector_name: '', last_price: pbLast.price, prev_close: 0, change_percent: null, volume: 0, market_cap: null, pe_ratio: null, pb_ratio: null, high: 0, low: 0, open_price: 0, high_52w: null, low_52w: null, as_of: pbLast.price_date, is_stale: true } : null);
  // The reason under the price is the card's own feed line, not a sentence composed here: the card knows what the source did and says
  // so in feed_status_ar, and a composed line claimed a stock had not traded while the card said we did not know (7 pages, QA 10 Dec 2026).
  // The fallback states the close and its date and claims nothing about the session.
  const clReason = cl.row ? (cl.fail || '') : (pbLast ? (String(pbLast.feed_status_ar || '').trim() || ('آخر سعر ' + pbLast.price + ' بتاريخ ' + pbDay + '.')) : (cl.fail || ''));
  if (code === 'VLMR') return <OtherLight code={code} row={null} reason="" />;
  if (stx && (stx.status === 'not_trading_yet' || stx.status === 'new_listing' || stx.status === 'temporary_listing_sme')) return <OtherLight code={code} row={cl.row || null} reason="" />;
  const hardFail = !!(net1 || stS.fail); // a timeout or a network error: say so, do not present the stock as unlisted
  if (err && !hardFail) return <><OtherLight code={code} row={clRow} reason={clReason} unNode={unr && !cl.row && !hasCard ? <div className="gd-sum">{unWhy(unr) ? <><b>{unCat(unr)}:</b> {unWhy(unr)}</> : <b>{unCat(unr)}</b>}</div> : undefined} />{/* THE LAST TWO PAGES WITH NO DOOR (main, 2 January 2027). HALN and MLIC have a page JSON carrying five and four absence rows and no idx/<CODE>.json, so the guide never mounts for them and this fallback is the whole page. The rows belong on the surface a reader actually gets, not only on the guide: 196 of the 199 pages reach the guide, these two reach this branch. */}{pm0 && (pm0.unavailable || []).length ? <div className="eg-pad"><UnavailRows p={pm0} /></div> : null}{unr && cl.row ? <div className="eg-pad"><div className="gd-sum">{unWhy(unr) ? <><b>{unCat(unr)}:</b> {unWhy(unr)}</> : <b>{unCat(unr)}</b>}</div></div> : null}</>;
  if (!s) return <div className="eg-pad"><Link className="eg-back" to={back}>← رجوع</Link><p className="eg-note">{slow1 || stS.slow ? SLOW_AR : hardFail ? NETFAIL_AR : 'بحمّل...'}</p></div>;
  const f = (fund && fund.stocks && fund.stocks[code]) || (fundR && fundR.stocks && fundR.stocks[code]);
  const hasFairRange = !!((pbCard && pbCard.range && typeof pbCard.range.low === 'number' && typeof pbCard.range.high === 'number') || (study && study.fair_value && Array.isArray(study.fair_value.range) && study.fair_value.range.length === 3) || (f && f.fair_value && Array.isArray(f.fair_value.low_base_high) && f.fair_value.low_base_high.length === 3)); // every source the page can render a range from: the pb card, StudyFair, then AutoFair
  const fairLine = hasFairRange
    ? (s.nohist ? (/^P\/B/i.test(String((pbCard && pbCard.basis) || '')) ? 'الدراسة المالية (المالي وتجميع ومقارنة والخلاصة) مبنية على القوائم، ومفيش فيها سعر تقريبي مبني على تاريخ أسعار لأن مفيش تاريخ أسعار. النطاق اللي في تبويب المالي محسوب من القيمة الدفترية ومكررات شركات شبهه، مش من تاريخ السهم.' : 'الدراسة المالية (المالي وتجميع ومقارنة والخلاصة) مبنية على القوائم، ومفيش فيها سعر تقريبي مبني على تاريخ أسعار لأن مفيش تاريخ أسعار. النطاق اللي في تبويب المالي محسوب من القوائم ومكررات شركات شبهه، مش من تاريخ السهم.') : 'الدراسة المالية (المالي وتجميع ومقارنة والخلاصة) مبنية على القوائم، والسعر التقريبي فيها محسوب من القوائم ومكررات شركات شبهه.')
    : 'الدراسة المالية (المالي وتجميع ومقارنة والخلاصة) مبنية على القوائم، ومفيش فيها سعر تقريبي ولا نطاق لأن مفيش بيانات كافية.';
  const chartNode = code === 'VLMRA' ? null : <Det title="الشارت" open>
        <div className="eg-rowlab">مدة الشمعة</div><div className="eg-chips">{(['D', 'W', 'M'] as TF[]).map(x => <button type="button" key={x} className={'eg-chip' + (tf === x ? ' on' : '')} onClick={() => { setTf(x); setN(RANGES[x][1][1]); }}>{TF_AR[x]}</button>)}</div>
        <div className="eg-rowlab">الفترة المعروضة</div><div className="eg-chips">{RANGES[tf].filter(([, b]) => b <= trows.length).concat([['المتاح كله', trows.length]] as [string, number][]).map(([a, b]) => <button type="button" key={a} className={'eg-chip eg-sm' + (n === b ? ' on' : '')} onClick={() => setN(b)}>{a}</button>)}</div>
        {s.noind ? <p className="eg-note">{s.jump ? 'المؤشرات مش معروضة للسهم ده لأن تاريخ السعر فيه قفزة أكبر من 25%' + jumpWhen(s) + '. الشارت بيعرض الأسعار زي ما هي.' : s.short ? 'تاريخ السهم قصير، فالمؤشر لسه مش متاح. الشارت بيعرض الأسعار بس.' : 'مفيش تاريخ أسعار عندنا للسهم ده، فمفيش شارت ولا مؤشرات. السعر اللي فوق من TradingView.'}</p> : null}
        <StockChart key={code + tf} noIndicators={!!s.noind} prelim={prelim} rows={trows} n={n} t={t} plan={s.plan && s.plan.entry > 0 && s.plan.tv >= 1 ? s.plan : { entry: 0, stop: 0, target: 0, trail: 0 }} closeDate={s.date} code={code} tfName={{D:'يومية',W:'أسبوعية',M:'شهرية'}[tf]} rangeLabel={(RANGES[tf].find(([,b])=>b===n)||['المتاح كله'])[0]} bar={<>{!s.noind && s.plan && s.plan.entry > 0 && s.plan.tv >= 1 ? tg('plan', 'مستويات السيناريو') : null}{s.noind ? null : tg('sma', 'متوسطات')}{tg('vol', 'حجم')}{s.noind ? null : <>{tg('bb', 'بولينجر')}{tg('rsi', 'RSI')}{tg('macd', 'MACD')}</>}</>} />
        {s.storeFile ? <StoreNote s={s} /> : null}
        {!tvr && dOk && sD.tvBars && Array.isArray(sD.tvBars.dates) && sD.tvBars.dates.length ? <p className="eg-note" data-tv-bars="1">{sD.tvBars.dates.length === 1 ? 'جلسة من' : 'جلسات من'} TradingView بعد آخر إقفال يومي عندنا: {sD.tvBars.dates.map((x: string) => dmAr(x)).join('، ')}. حجم التداول مش نهائي.</p> : null}{tvr ? <TvVolLine tv={tvr} /> : null}{tvr ? <TvNote tv={tvr} /> : null}{tvs.gap ? <TvGapNote g={tvs.gap} tv={tvr} /> : null}
      </Det>;
  registerStorePage(code, s);
  return <div className="eg-pad">
    <Link className="eg-back" to={back}>← {back === '/others' ? 'باقي الأسهم' : back === '/egx70' ? 'EGX 70' : 'EGX 30'}</Link>
    {/* THE PAGE SAYS IT IS LOADING (main, 2 January 2027): a ready code whose page JSON has not landed yet used to render this
        surface with a name, a price and no tabs, which reads as a stock with no analysis rather than a page still arriving. */}
    {PAGE_PENDING(code) ? <p className="eg-note" data-page-pending="1">بحمّل صفحة التحليل...</p> : null}
    {isOther || dOk || s.storeTvOnly || storeFinalToday(s) ? null : <IdxBlockedNote tv={tvr ? tvr.session_date : (s && s.storeLastSrc === 'TradingView' && /^\d{4}-\d{2}-\d{2}$/.test(String(s.storeAsOf || '')) ? String(s.storeAsOf) : undefined)} own={s && s.date ? String(s.date).slice(0, 10) : undefined} storeAsOf={s && s.storeAsOf ? String(s.storeAsOf).slice(0, 10) : undefined} />}
    <style>{`.lp .chp-x{color:#b4bac4!important;opacity:1!important}[data-theme=light] .lp{color:#eef2f7!important}[data-theme=light] .lp .chp-x{color:#d5dce5!important;opacity:1!important}`}</style><div className="eg-in">
      <h2 className="eg-h ix-top">{hdrNameOf(code,(unr && unr.name_ar ? unr.name_ar : PAGED(code) && pgT && pgT.title_ar_short ? pgT.title_ar_short : s.name))} {/^EGS/.test(code) ? null : <span dir="ltr">({code})</span>}</h2><LivePrice k={code} tv={tvRow} bsrc={s.storeLastSrc} base={s && !s.nohist && Array.isArray(s.bars) ? (s.officialDate ? { date: String(s.officialDate), close: s.officialClose } : { date: String(s.bars[s.bars.length - 1][0]), close: s.close }) : undefined} prev={s && !s.nohist && !tvr && Array.isArray(s.bars) && s.bars.length > 1 ? { date: String(s.bars[s.bars.length - 2][0]), close: s.bars[s.bars.length - 2][4] } : null}/>{tvRow && !tvr ? <TvLine tv={tvRow} at={lpf && (lpf as any).fetched_at_utc ? String((lpf as any).fetched_at_utc) : ''} /> : null}{tvs.diff ? <TvDiffNote d={tvs.diff} /> : null}{tvs.recon && tvs.recon.reconciled === false ? <TvReconNote rc={tvs.recon} bars={s && Array.isArray(s.bars) ? s.bars : undefined} officialDate={s && s.officialDate ? String(s.officialDate) : undefined} /> : null}<TopWarn k={code}/><StatusBanner k={code} /><ShortListNote k={code} />{unr ? <UnNote r={unr} hideWhy={isWh} /> : null}
      <p className="eg-note">{stx || s.nohist ? null : <>إقفال <bdi>{((d:string)=>{const m=/^(\d{4})-(\d{2})-(\d{2})$/.exec(String(d||''));return m?(+m[3])+' '+['يناير','فبراير','مارس','أبريل','مايو','يونيو','يوليو','أغسطس','سبتمبر','أكتوبر','نوفمبر','ديسمبر'][+m[2]-1]+' '+m[1]:String(d||'')})(s.date)}</bdi> <>· <L>{s.bars.length}</L> جلسة هي اللي التحليل اتحسب عليها{tvr ? <> ({tvSess(s.tvRow)}، وقبلها لحد <bdi>{dmAr(String(s.officialDate))}</bdi> من الإقفال اليومي)</> : null}</></>} <SrcClause source={s.source} sourceName={s.sourceName} tvr={tvr} nohist={s.nohist} /> {tvr ? null : <TvSrcNote k={code} />}</p>
      {(() => { const rw = ix0 && Array.isArray(ix0.rows) ? ix0.rows.find((r: any) => r.code === code) : null; const iso = String((s && s.date) || (rw && rw.date) || '').slice(0, 10); const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso); return m && !stx && !s.nohist ? <p className="eg-note">التحليل على إقفال <bdi dir="ltr">{m[3] + '/' + m[2] + '/' + m[1]}</bdi>{tvr ? ' (TradingView)' : ''}</p> : null; })()}
      {s.nohist ? <p className="eg-note"><b>تنبيه:</b> مفيش تاريخ أسعار حديث عند المصدر، فالقراءة الفنية والشارت والسيناريوهات المبنية على السعر لسه مش موجودة. {stx ? '' : <>آخر سعر عند المصدر: <bdi>{s.close}</bdi> {cur.short}. </>}{fairLine}</p> : null}
      {corrN && corrN[code] ? <p className="eg-note" data-correction="1">{String(corrN[code])}</p> : null}
      {CHART_BLOCKED.has(code)?null:<StoreFlagBanner s={s} />}
      {code === 'VLMRA' || s.noind ? null : <StockChips s={s} code={code} />}
      {isWh ? <p className="gd-sum" data-held={code}>{heldLine(hsHeld, code)}</p> : null}
      <StockGuide hdrName={hdrNameOf(code,(unr && unr.name_ar ? unr.name_ar : PAGED(code) && pgT && pgT.title_ar_short ? pgT.title_ar_short : s.name))} topCard={CARD_ON.has(code) ? <><DecisionCard code={code} close={s.close} date={s.date} snap={s.snap ? { at: s.snapAt, preClose: s.snapPreClose } : undefined} prev={(() => { const b = s && s.bars; if (!Array.isArray(b) || b.length < 2) return undefined; const a = b[b.length - 2][4], z = b[b.length - 1][4]; return Number.isFinite(a) && a > 0 && Number.isFinite(z) && Math.abs(z - s.close) < 1e-9 ? a : undefined; })()} />{s.tv ? <p className="eg-note" data-tv-close="1">سعر الإقفال في الكارت ده من TradingView، إقفال {dmAr(String(s.date))}.</p> : null}</> : null} s={s} k={code} r={reviewed ? reviewedRec(code) : null} light={!reviewed && !PAGED(code)} finChip={pgT && pgT.basis_unstated_ar ? <div className="basis-row"><span className="eg-chip basis-unstated" data-basis-unstated="1">{pgT.basis_unstated_ar}</span></div> : null} fin={unNode ? unNode : v7NR ? <div className="gd-sum">{NO_DATA}</div> : WIDE.includes(code) ? <>{(code === 'COMI' || code === 'TMGH') && CARD_ON.has(code) ? null : <WideFin k={code} />}{reviewed || finNew ? null : study ? <StudyFin st={study} /> : <AutoFin f={f} code={code} />}</> : finNew ? null : study ? <StudyFin st={study} /> : <AutoFin f={f} code={code} />} chart={chartNode} unNote={unNode} />
      {/* THE CHIP RENDERS (main, 28 December 2026, from QA's pixel read). This was guarded by `!isV7(code)`, and pgT
          only exists when usePage loaded the page, which it does only for codes in ready - the same list isV7 tests. So the
          guard was false in every case where it was read, and the marker rendered on no page at all: 42 pages carry
          basis_unstated_ar and a reader saw it on none of them. A condition that cannot be true is not a guard.
          v7.tsx:25 is the other path and reads egx14_v7.json, which carries this field on zero stocks today; if that file
          ever carries it, the two must not both render and one of them goes. */}


      {fairNew || held ? null : <OnTab id="f"><V7Card k={code} /></OnTab>}
      {held ? null : <OnTab id="f">{cl.s && cl.row ? <OtherFacts row={cl.row} code={code} /> : null}</OnTab>}
      {held ? null : <OnTab id="f">{reviewed ? null : <NoteCard code={code} />}</OnTab>}
      
      <OnTab id="t">{s.short ? <p className="eg-note"><b>تنبيه:</b> تاريخ سعر السهم قصير (أقل من 260 جلسة)، فالمؤشرات الفنية والشارت والسيناريوهات أقل موثوقية. {fairLine}</p> : null}{s.jump && !s.storeFlag ? <p className="eg-note"><b>تنبيه:</b> تاريخ سعر السهم فيه قفزة أكبر من 25% في يوم واحد، فالمؤشرات الفنية والشارت والسيناريوهات المبنية على السعر مش موثوقة. {fairLine}</p> : null}</OnTab>
      <OnTab id="t"><StoreShortNote s={s} /></OnTab>
      <OnTab id="t">{code === 'VLMRA' || s.noind ? null : <TechnicalSummary s={s} />}</OnTab>
      {guarded(code) || FAIR6.includes(code) || code === 'VLMRA' ? null : <OnTab id="t"><div className="sm fs-in"><FlowCombo k={code} /></div></OnTab>}
      <OnTab id="t">{code === 'VLMRA' || s.jump || s.short || s.nohist ? null : <ScenarioBlock s={s} />}</OnTab>
      {held ? null : <OnTab id="f"><TeamBlock code={code} /></OnTab>}
      <OnTab id={code === 'VLMRA' ? 'f' : reviewed ? 'd' : 'f'}><NewsBlock code={code} /></OnTab>
      <OnTab id="t"><Glossary /></OnTab>
      {held ? null : <OnTab id="f">{reviewed ? <StudyMeta code={code} /> : null}</OnTab>}
      {held ? null : <OnTab id="f"><SourcesBar code={code} reviewed={reviewed} /></OnTab>}
      {stx || (isV7(code) && !fairNew && !held) || !(reviewed || pgT || fairNew || held || isV7(code)) ? null : <OnTab id="f"><p className="eg-note">دي قراءة تحليلية مش توصية بشراء أو بيع، والقرار النهائي قرارك ومسؤوليتك.</p></OnTab>}
    </div>
  </div>;
}
