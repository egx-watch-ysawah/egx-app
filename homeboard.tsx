import { official, delayFor } from './ui2026/LivePrice';
import { HOLD_OLD_CLOSE } from './livepx';
import { refClose, guard, refDateAr, lastBarAr, dataIsToday, closedQuote } from './ui2026/LivePrice';
import { isLiveCode } from './livepx';
import { useLiveStore, quote, LiveQ } from './livestore';
import { HistCurve, DivCalendar } from './extras';
import { stampNote } from './scen_core';
import { loadStarta, useStarta, inSessionNow } from './feed';
import { RefreshBar } from './refresh';
import { HoldingMini } from './ui2026/HoldingMini';
import { useTvFile, pickTv, withTv, dmAr, tvFinalWord } from './tvclose';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Link } from './shim';
import { DATA } from './data';
import { CASH_EGP } from './cash';

const fmt = (v: number) => (v >= 1 ? v.toFixed(2) : v.toFixed(3));
const sgn = (v: number, d = 2) => (v > 0 ? '+' : v < 0 ? '-' : '') + Math.abs(v).toFixed(d);
const money = (v: number) => Math.round(v).toLocaleString('en-US');

type Live = { at: string; stocks: Record<string, { close: number; prev: number }> } | null;

export function useLive(): Live {
  const [live, setLive] = useState<Live>(() => {
    try { const c = JSON.parse(localStorage.getItem('egx-feed-v1') || 'null'); return c && c.stocks ? c : null; } catch { return null; }
  });
  useEffect(() => {
    let dead = false;
    const go = async () => {
      try {
        const sf = await loadStarta();
        if (!sf) return;
        if (sf) {
          const so: Record<string, { close: number; prev: number }> = {};
          for (const k of Object.keys(sf.rows)) so[k] = { close: sf.rows[k].price, prev: sf.rows[k].prev };
          if (!dead) {
            const nv = { at: sf.at, stocks: so };
            setLive(nv);
            try { localStorage.setItem('egx-feed-v1', JSON.stringify(nv)); } catch { /* ignore */ }
          }
          return;
        }
      } catch { /* keep the daily data */ }
    };
    go();
    const id = setInterval(go, 60000);
    window.addEventListener('egx-refresh', go);
    return () => { dead = true; clearInterval(id); window.removeEventListener('egx-refresh', go); };
  }, []);
  const fd = useStarta();
  const derived = useMemo<Live>(() => { if (!fd) return null; const so: Record<string, { close: number; prev: number }> = {}; for (const k of Object.keys(fd.rows)) so[k] = { close: fd.rows[k].price, prev: fd.rows[k].prev }; return { at: fd.at, stocks: so }; }, [fd]);
  return derived || live;
}

const inSession = inSessionNow;
function freshState(at?: string, file?: boolean): string {
  if (!inSession()) return 'closed';
  const t = at ? Date.parse(at) : NaN;
  if (!Number.isFinite(t)) return 'stale';
  const age = (Date.now() - t) / 60000;
  return age <= (file ? 30 : 20) ? 'fresh' : age <= (file ? 55 : 45) ? 'aging' : 'stale';
}
function useCount(v: number): number {
  const [d, setD] = useState(v);
  const from = useRef(v);
  useEffect(() => {
    if (from.current === v) return;
    if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) { from.current = v; setD(v); return; }
    const a = from.current, t0 = performance.now();
    let raf = 0;
    const step = (t: number) => {
      const k = Math.min(1, (t - t0) / 500), e = 1 - Math.pow(1 - k, 3);
      setD(a + (v - a) * e);
      if (k < 1) raf = requestAnimationFrame(step); else from.current = v;
    };
    raf = requestAnimationFrame(step);
    return () => { cancelAnimationFrame(raf); from.current = v; };
  }, [v]);
  return d;
}
function FlashVal({ v, children }: { v: number; children: React.ReactNode }) {
  const prev = useRef(v);
  const [c, setC] = useState('');
  useEffect(() => {
    if (prev.current === v) return;
    setC(v > prev.current ? 'fl-up' : 'fl-down');
    prev.current = v;
    const t = setTimeout(() => setC(''), 900);
    return () => clearTimeout(t);
  }, [v]);
  return <span className={'hb-val ' + c}>{children}</span>;
}

function prevClose(s: any): number | null {
  const b = s && s.bars;
  if (!Array.isArray(b) || b.length < 2) return null;
  const a = b[b.length - 2][4], z = b[b.length - 1][4];
  if (!Number.isFinite(a) || a <= 0 || !Number.isFinite(z) || Math.abs(z - s.close) > 1e-9) return null;
  return a;
}

function stamp(at?: string): string {
  const g = at || (DATA as any).generated_at;
  const d = g ? new Date(g) : null;
  if (!d || isNaN(+d)) return (DATA as any).asof || '';
  const o: any = { timeZone: 'Africa/Cairo' };
  const day = d.toLocaleDateString('en-GB', { ...o, day: '2-digit', month: '2-digit' });
  const t = d.toLocaleTimeString('en-GB', { ...o, hour: '2-digit', minute: '2-digit' });
  return day + ' ' + t;
}

const par = (d: string) => (d ? ' (' + d + ')' : '');
export function HomeBoard({ holdings }: { holdings: any[] }) {
  const store = useLiveStore(); const tvf = useTvFile();
  const tvBases = useMemo(() => { const m: Record<string, any> = {}; for (const h of holdings) { const b0 = DATA.stocks[h.symbol]; if (!b0) continue; const l = Array.isArray(b0.bars) && b0.bars.length ? String(b0.bars[b0.bars.length - 1][0]) : null; m[h.symbol] = withTv(b0, !b0.nohist ? pickTv(tvf, h.symbol, l) : null, h.symbol); } return m; }, [holdings, tvf]); // one withTv per stock, not per render
  const [, tick] = useState(0);
  useEffect(() => { const id = setInterval(() => tick(x => x + 1), 30000); return () => clearInterval(id); }, []);
  // One price rule for the whole app (livestore.ts): fresh Starta that passes the reference check, else the file row, else the last close.
  const qs: Record<string, LiveQ> = {};
  for (const h of holdings) { if (!DATA.stocks[h.symbol] || !isLiveCode(h.symbol)) continue; const q = inSessionNow() ? quote(store, h.symbol) : closedQuote(store.feed, store.file, h.symbol); if (q && !q.stale) qs[h.symbol] = q; } // market closed: the same snapshot the lists and the stock page show (closedSnap), never the older shipped close next to a newer ticker
  // The board is live only when at least one holding has a live day change. A snapshot with no usable change is "no live prices", never "nothing moved".
  const hasChg = (q: LiveQ) => !q.over && q.ch !== null && !q.np && !q.hold && !!q.oc;
  if (!Object.values(qs).some(hasChg)) for (const k of Object.keys(qs)) if (!qs[k].over) delete qs[k];
  const usable = Object.values(qs).filter(q => !q.over);
  const tsAll = usable.map(q => q.ts || '').filter(Boolean); const tsMixed = new Set(tsAll.map(x => x.slice(0, 16))).size > 1; // the board stamp is the OLDEST price time among the holdings; say so when they differ
  const dly = usable.length && usable.every(q => q.src === 'TradingView') ? ' (' + delayFor(tsAll.slice().sort()[0]) + ')' : ''; // only when every price is the delayed TradingView file
  const live: Live = usable.length ? { at: usable.map(q => q.ts || '').filter(Boolean).sort()[0] || '', stocks: {} } : null;
  const allStarta = usable.length > 0 && usable.every(q => q.src === 'Starta Markets');
  const usedLp = usable.length > 0 && !allStarta;
  const snapMode = !inSessionNow() && usable.some(q => q.snap); const snapFinal = snapMode && usable.filter(q => q.snap).every(q => q.src === 'TradingView' && q.preClose !== true && !!tvFinalWord(q.at)); const sDm = (iso?: string) => { const d = iso ? new Date(iso) : null; return d && !isNaN(+d) ? d.toLocaleDateString('en-GB', { timeZone: 'Africa/Cairo', day: '2-digit', month: '2-digit' }) : ''; }; const snapBd = (() => { const b = usable.find(q => q.bd)?.bd; return b ? b.slice(8, 10) + '/' + b.slice(5, 7) : ''; })();
  const live0 = allStarta ? live : null;
  const fresh = freshState(live ? live.at : undefined, !allStarta && usedLp);
  const rows = [...holdings].filter(h => DATA.stocks[h.symbol]).sort((a, b) => b.weight - a.weight).map(h => {
    const base0 = DATA.stocks[h.symbol]; const q = qs[h.symbol] || null; const b0 = base0 && Array.isArray(base0.bars) && base0.bars.length ? String(base0.bars[base0.bars.length - 1][0]) : null;
    const base = tvBases[h.symbol] || base0; // same TradingView bar as the stock page: one set of indicators
    const over = !!q && !!q.over;
    const s = q && !over ? { ...base, close: base && base.tv && !inSessionNow() ? base.close : q.price } : base; // after the close the TradingView close is the one price shown, so cost and day badges use it too // a rejected or unverified row never shows or enters the totals
    const p = q ? (!over && q.ch !== null && !q.np && !q.hold ? q.oc : null) : live ? null : prevClose(base); // with any live row on the board, a holding without one is price-only: never mix the last session's own move into a live headline
    const tvp = base && base.tv && !inSessionNow() && base.tvRow ? (Number.isFinite(base.tvRow.prev_close) && base.tvRow.prev_close > 0 ? base.tvRow.prev_close : Number.isFinite(base.tvRow.chg_pct) ? base.close / (1 + base.tvRow.chg_pct / 100) : null) : null; // after close the TradingView row's own previous close is the day-change base
    const pp = tvp || p;
    const d = pp ? s.close - pp : null;
    const dp = pp ? 100 * (s.close / pp - 1) : null;
    return { h, s, d, dp, over, po: !!q && pp === null && !over && !q.np };
  });
  const useQty = rows.length > 0 && rows.every(r => Number.isFinite(r.h.quantity) && r.h.quantity > 0 && r.d !== null);
  const wSum = rows.reduce((a, r) => a + (r.dp !== null ? r.h.weight : 0), 0);
  const lastSess = !live && !dataIsToday();
  const nTvR = inSessionNow() ? 0 : rows.filter(r => r.s && r.s.tv).length; const tvIsoR = nTvR > 0 ? String(((rows.find(r => r.s && r.s.tv) as any).s as any).date || '').slice(0, 10) : ''; const tvAllR = nTvR > 0 && nTvR === rows.length; // held stocks already on their TradingView close say so in the board label
  const nLive = rows.filter(r => r.dp !== null).length;
  const totW = rows.reduce((a, r) => a + r.h.weight, 0);
  const wDay = wSum > 0 ? rows.reduce((a, r) => a + (r.dp !== null ? r.h.weight * r.dp : 0), 0) / wSum : null;
  const total = useQty ? rows.reduce((a, r) => a + r.h.quantity * r.s.close, 0) : null;
  const dayAmt = useQty ? rows.reduce((a, r) => a + r.h.quantity * (r.d as number), 0) : null;
  const dayPct = useQty && total !== null && dayAmt !== null && total - dayAmt > 0 ? 100 * dayAmt / (total + CASH_EGP - dayAmt) : wDay;
  const hasCost = useQty && rows.every(r => Number.isFinite(r.h.averageCost) && r.h.averageCost > 0);
  const cost = hasCost ? rows.reduce((a, r) => a + r.h.quantity * r.h.averageCost, 0) : null;
  const costAmt = cost !== null && total !== null ? total - cost : null;
  const costPct = cost !== null && cost > 0 && costAmt !== null ? 100 * costAmt / cost : null;
  const grand = total !== null ? total + CASH_EGP : null;
  const shownTotal = useCount(grand !== null ? grand : 0);
  const up = rows.filter(r => r.dp !== null && r.dp > 0).length;
  const down = rows.filter(r => r.dp !== null && r.dp < 0).length;
  const byDp = rows.filter(r => r.dp !== null).sort((a, b) => (b.dp as number) - (a.dp as number));
  const best = byDp[0]; const worst = byDp.length > 1 ? byDp[byDp.length - 1] : undefined; // worst is always a different stock from best
  const sd = (holdings[0] && (holdings[0].asof || holdings[0].as_of || holdings[0].date)) || ''; const snapDate = /^\d{4}-\d{2}-\d{2}/.test(String(sd)) ? String(sd).slice(8, 10) + '/' + String(sd).slice(5, 7) : '';
  const cls = (v: number | null) => (v === null || v === 0 ? '' : v > 0 ? 'hb-up' : 'hb-down');
  return (
    <section className="hb" data-fresh={fresh} aria-label="متابعة المحفظة">
      <div className="hb-top">
        <small>{useQty ? 'إجمالي المحفظة (ج.م)' : (live && wSum > 0 && wSum < totW - 0.05 ? (inSessionNow() ? 'حركة الأسهم اللي عندها سعر دلوقتي' : 'حركة الأسهم اللي عندها سعر، على آخر لقطة سعر') : snapMode ? 'حركة المحفظة في لقطة ' + sDm(live ? live.at : '') : live || dataIsToday() ? 'حركة المحفظة اليوم' : 'حركة المحفظة في آخر جلسة' + par(lastBarAr()) + (nTvR > 0 ? '، و' + nTvR + (nTvR <= 10 ? ' أسهم' : ' سهم') + ' على إقفال ' + dmAr(String(((rows.find(r => r.s && r.s.tv) || { s: { date: '' } }).s as any).date)) + ' من TradingView' : ''))}</small>
        {useQty && total !== null && <b className="hb-total" dir="ltr">{money(shownTotal)}</b>}
        {dayPct !== null && (
          <div className={'hb-day ' + cls(dayPct)} dir="ltr">
            {dayAmt !== null && <span>{sgn(dayAmt, 0)}</span>}
            <span>{dayPct >= 0 ? '▲' : '▼'} {sgn(dayPct)}%</span>
          </div>
        )}
        {live && wSum > 0 && wSum < totW - 0.05 ? <small className="hb-note" style={{ display: 'block', margin: '6px 0' }}>النسبة دي على {Math.round(100 * wSum / totW)}% من وزن المحفظة ({rows.filter(r => r.dp !== null).map(r => r.h.symbol).join('، ')}) بس، والباقي من غير نسبة يومية.</small> : null}
        {costAmt !== null && costPct !== null && (
          <div className={'hb-cost ' + cls(costAmt)} dir="ltr">
            <small>عن التكلفة</small>
            <span>{sgn(costAmt, 0)}</span>
            <span>{costAmt >= 0 ? '▲' : '▼'} {sgn(costPct)}%</span>
          </div>
        )}
        {useQty && CASH_EGP > 0 && (
          <div className="hb-cash"><small>كاش</small><b dir="ltr">{CASH_EGP.toLocaleString('en-US', { maximumFractionDigits: 2 })}</b></div>
        )}
        {!useQty && <small className="hb-note">نسبة تقريبية بأوزان آخر لقطة للمحفظة{snapDate ? ' (' + snapDate + ')' : ''}. أضف الكميات في ملف المحفظة عشان تظهر القيمة بالجنيه.</small>}
        <small className="hb-stamp"><i className="fd" role="img" aria-label={fresh} title={fresh} />{tvAllR ? 'إقفال ' + dmAr(tvIsoR) + ' من TradingView' : live ? (tsMixed ? (snapMode ? 'أقدم لقطة ' : 'أقدم سعر ') : 'آخر تحديث ') + stamp(live.at) + (nLive < holdings.length ? ' (' + rows.filter(r => r.dp !== null).map(r => r.h.symbol).join('، ') + ')' : '') : (inSessionNow() ? 'مفيش أسعار لحظية للأسهم دي دلوقتي. الأرقام إقفال' + par(lastBarAr()) : (nTvR > 0 ? 'ملفات الإقفال لحد ' + lastBarAr() + '، وإقفال TradingView ' + dmAr(tvIsoR) + ' لـ' + nTvR + ' من ' + rows.length : 'آخر تحديث ' + stamp() + ' · إقفال يومي، مش أسعار لحظية'))}</small>
        <RefreshBar tvClose={nTvR > 0 ? { n: nTvR, total: rows.length, date: tvIsoR } as any : undefined} none={!live && inSessionNow()} at={live ? live.at : null} src={live0 ? 'starta' : usedLp ? 'tv' : null} />
      </div>
      <div className="hb-tiles">
        <div><small>{lastSess ? 'صاعد آخر جلسة' : snapMode ? 'صاعد في اللقطة' : 'صاعد اليوم'}</small><b className={up > 0 ? 'hb-up' : ''} data-dir={up > 0 ? 'up' : undefined}>{up}</b></div>
        <div><small>{lastSess ? 'هابط آخر جلسة' : snapMode ? 'هابط في اللقطة' : 'هابط اليوم'}</small><b className={down > 0 ? 'hb-down' : ''} data-dir={down > 0 ? 'down' : undefined}>{down}</b></div>
        {nLive >= 2 && <div><small>الأقوى</small><b dir="ltr">{best ? best.h.symbol : '-'}</b>{best && <em className={best.dp === 0 ? '' : cls(best.dp)} dir="ltr">{sgn(best.dp as number)}%</em>}</div>}
        {nLive >= 2 && <div><small>{worst && (worst.dp as number) < 0 ? 'الأكثر نزولًا' : worst && (worst.dp as number) > 0 ? 'الأقل صعودًا' : 'الأقل حركة'}</small><b dir="ltr">{worst ? worst.h.symbol : '-'}</b>{worst && <em className={worst.dp === 0 ? '' : cls(worst.dp)} dir="ltr">{sgn(worst.dp as number)}%</em>}</div>}
      </div>
      <div className="hb-mix" aria-hidden="true">{rows.map(r => <i key={r.h.symbol} className={cls(r.dp)} style={{ flexGrow: r.h.weight }} />)}</div>
      <p className="hb-lbl">{snapMode ? <>القيمة والنسبة على سعر {snapFinal ? tvFinalWord(live ? live.at : '') : <>{tsMixed ? 'أقدم لقطة' : 'لقطة'} {stamp(live ? live.at : '')}{dly}</>}، والنسبة = تغيّر {snapFinal ? 'الإقفال' : 'اللقطة'} عن إقفال {snapBd}{par('')} · عرض الشريط = وزن السهم، لونه = حركة اللقطة</> : live || dataIsToday() ? (!inSessionNow() && dataIsToday() && lastBarAr() && refDateAr()) ? <>النسبة = تغيّر {lastBarAr()} مقارنة بإقفال {refDateAr()} · عرض الشريط = وزن السهم، لونه = حركة اليوم</> : <>النسبة = تغيّر اليوم عن إقفال آخر جلسة{par(refDateAr())} · عرض الشريط = وزن السهم، لونه = حركة اليوم</> : <>{tvAllR ? <>النسبة = تغيّر إقفال {dmAr(tvIsoR)} من TradingView عن إقفال {lastBarAr()}</> : <>النسبة = تغيّر آخر جلسة{par(lastBarAr())} عن إقفال اللي قبلها{nTvR > 0 ? '، و' + nTvR + (nTvR <= 10 ? ' أسهم' : ' سهم') + ' على إقفال ' + dmAr(tvIsoR) + ' من TradingView عن إقفال اللي قبله' : ''}</>} · عرض الشريط = وزن السهم، لونه = حركة آخر جلسة</>}</p>
      {rows.some(r => r.over) ? <small className="hb-note" style={{ display: 'block', margin: '6px 0' }}>{rows.filter(r => r.over).map(r => r.h.symbol).join('، ')}: حركة السهم عن إقفال {refDateAr()} أكبر من حد التداول، فمش بنعرض نسبة التغير ومش بنحسبها في المحفظة.</small> : null}
      <div className="hb-list">
        {rows.map(({ h, s, d, dp, po }) => (
          <Link key={h.symbol} to={'/' + h.symbol.toLowerCase()} className="hb-row" data-dir={dp === null || dp === 0 ? undefined : dp > 0 ? 'up' : 'down'}>
            <i className={'hb-ico ' + cls(dp)} dir="ltr">{h.symbol.slice(0, 2)}</i>
            <span className="hb-name"><b dir="ltr">{h.symbol}</b><small>{s.name} · وزن {h.weight.toFixed(1)}%</small></span>
            <FlashVal v={s.close}>
              <b dir="ltr">{useQty ? money(h.quantity * s.close) : fmt(s.close)}</b>
            </FlashVal>
            <span className="hb-two" dir="ltr">
              {dp !== null && d !== null
                ? <span className={'hb-chip ' + cls(dp)}><small>{lastSess ? 'آخر جلسة' : snapMode ? 'لقطة' : 'يومي'}</small>{useQty && <b>{sgn(h.quantity * d, 0)}</b>}<b>{dp === 0 ? '' : dp > 0 ? '▲ ' : '▼ '}{Math.abs(dp).toFixed(2)}%</b></span>
                : <span className="hb-chip"><small>{po ? 'مفيش نسبة' : lastSess ? 'آخر جلسة' : 'يومي'}</small>{po ? null : <b>-</b>}</span>}
              {Number.isFinite(h.averageCost) && h.averageCost > 0 && Number.isFinite(h.quantity) && h.quantity > 0
                ? (() => { const ca = h.quantity * (s.close - h.averageCost); const cp = 100 * (s.close / h.averageCost - 1); return <span className={'hb-chip ' + cls(ca)}><small>تكلفة</small><b>{sgn(ca, 0)}</b><b>{ca >= 0 ? '▲' : '▼'} {Math.abs(cp).toFixed(2)}%</b></span>; })()
                : null}
            </span>
            <HoldingMini s={s} code={h.symbol} base={s.tv && !inSessionNow() ? 'إقفال TradingView ' + dmAr(String(s.date)) : snapMode ? (snapFinal ? tvFinalWord(live ? live.at : '') : 'لقطة ' + stamp(live ? live.at : '')) : live || dataIsToday() ? 'سعر النهارده ' + stamp(live ? live.at : '') : 'إقفال آخر جلسة' + par(lastBarAr())} />
            <i className="hb-w" style={{ width: Math.min(100, h.weight) + '%' }} />
          </Link>
        ))}
      </div>
      <HistCurve value={grand} />
      <DivCalendar />
    </section>
  );
    }
