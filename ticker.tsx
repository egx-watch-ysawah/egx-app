import { getIndex } from './sharedidx';
import React, { useEffect, useState } from 'react';
import { Link } from './shim';
import { useStarta, inSessionNow, lastPricedDate } from './feed';
import { useLiveStore, quote, storeStamp, overlayRows } from './livestore';
import { stampNote } from './scen_core';
import { useTvFile, tvCov } from './tvclose';
import { portfolioSymbols } from './shared';

// The strip is the reader's own holdings: the symbols come from the portfolio stored on this browser
// (PORTFOLIO_KEY) and nothing else. No portfolio unlocked, no strip.
const fmt = (v: number) => (v >= 1 ? v.toFixed(2) : v.toFixed(3));

// The strip's closed label comes from the dates of the strip's OWN symbols (never the modal date of the whole index), so the label, title, aria-label and prices agree with the rows shown.
export function closedStrip(ir: any[], syms: string[]): { items: { k: string; close: number; d: number | null }[]; label: string; date: string } | null {
  const byK: any = {}; (ir || []).forEach((r: any) => { byK[r.code] = r; });
  const ok = syms.filter(k => byK[k] && byK[k].price > 0 && typeof byK[k].date === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(byK[k].date));
  const date = lastPricedDate(ok.map(k => byK[k])); if (!date) return null;
  const same = ok.filter(k => byK[k].date === date);
  return { items: same.map(k => ({ k, close: byK[k].price, d: Number.isFinite(byK[k].chg) ? byK[k].chg : null })), label: 'إقفال ' + date.slice(8, 10) + '/' + date.slice(5, 7), date };
}

export function Ticker() {
  const [SYMS, setSYMS] = useState<string[]>(() => portfolioSymbols());
  useEffect(() => { const u = () => setSYMS(portfolioSymbols()); window.addEventListener('egx-portfolio-imported', u); window.addEventListener('storage', u); return () => { window.removeEventListener('egx-portfolio-imported', u); window.removeEventListener('storage', u); }; }, []);
  const f0 = useStarta(); const st = useLiveStore(); const tvf = useTvFile();
  const [ix, setIx] = useState<any>(null);
  // THE INDEX LOADS IN SESSION TOO (28 December 2026, and it is why the first attempt at the fallback did nothing): this
  // read was gated on !inSessionNow(), so during a session ix was null and a row with no live print had nothing to fall
  // back to - the code was right and its data was never there. The last close and its date live in this file, and the
  // strip now shows them while the vendor has not refreshed yet.
  useEffect(() => { let on = true; getIndex().then(x => on && x && setIx(x)); return () => { on = false; }; }, []);
  // The strip only animates when one copy of the rows is at least as wide as the frame it scrolls in. A copy
  // narrower than the frame cannot fill it, so the loop would clip the last row at the seam and leave the right
  // side blank at the end of every cycle; in that case the rows render once and sit still. Widths are measured at
  // render time, so the rule holds at phone widths and when the portfolio changes length. Do not go back to
  // "always duplicate and translate -50%": that is the seam this replaced. If a portfolio ever gets long enough
  // that the motion is the only way to fit it, render enough copies to cover twice the frame and translate by
  // 100/reps instead of 50%.
  const vpRef = React.useRef<HTMLDivElement | null>(null);
  const cpRef = React.useRef<HTMLDivElement | null>(null);
  const [anim, setAnim] = React.useState(false);
  useEffect(() => {
    const measure = () => {
      const vp = vpRef.current, cp = cpRef.current;
      if (!vp || !cp) return;
      const w = cp.scrollWidth || cp.getBoundingClientRect().width || 0;
      setAnim(w > 0 && w >= vp.clientWidth);
    };
    measure();
    const ro = typeof ResizeObserver !== 'undefined' ? new ResizeObserver(measure) : null;
    if (ro) { if (vpRef.current) ro.observe(vpRef.current); if (cpRef.current) ro.observe(cpRef.current); }
    window.addEventListener('resize', measure);
    return () => { if (ro) ro.disconnect(); window.removeEventListener('resize', measure); };
  });
  if (!SYMS.length) return null; // every hook above has run; the strip itself is the reader's own holdings, so nothing to show without them
  let closeLbl = ''; let snapBase = '';
  // In session the strip reads the shared price layer (same number as the stock page and the portfolio); a stock with no verified price is left out. Outside the session it shows the last Starta snapshot with its own date.
  let f = f0; let items: { k: string; close: number | null; d: number | null; fd?: string }[];
  if (inSessionNow()) {
    // A HOLDING WITH NO PRICE KEEPS ITS ROW (main, 26 December 2026). The strip used to drop it, so the reader's own holding
    // disappeared from their own strip and "no price today" was indistinguishable from "we do not cover it". The row stays and
    // says «مفيش سعر متاح» where the number would be.
    const qs = SYMS.map(k => ({ k, q: quote(st, k) }));
    if (!qs.length) return null;
    // A ROW WITH NO LIVE PRINT FALLS BACK TO ITS LAST CLOSE (main, 28 December 2026). During a session the strip said
    // «مفيش سعر متاح» for every holding until the vendor's first refresh - worse than the session-old close it replaced,
    // because a reader saw a broken app rather than a price that is a session old. The last close and its date are what
    // the card below the strip already shows, so the row shows the same number with its own date and says nothing at all
    // about live. Only a holding with no close anywhere keeps «مفيش سعر متاح».
    const fbRow: any = {}; ((ix && Array.isArray(ix.rows)) ? ix.rows : []).forEach((r: any) => { if (r && r.code) fbRow[r.code] = r; });
    items = qs.map(x => x.q && !x.q.stale && !x.q.over ? { k: x.k, close: x.q.price, d: x.q.ch }
      : (fbRow[x.k] && Number(fbRow[x.k].price) > 0 ? { k: x.k, close: Number(fbRow[x.k].price), d: null, fd: String(fbRow[x.k].date || '') } : { k: x.k, close: null, d: null }));
    // ONE READ, ONE TIME, AND IT IS A READ (main, 23 December 2026). The strip shows several rows that came from a single
    // read of the source, so the read's own time is the one fact true of every row in it - the inverse of the stock page,
    // where a per-row time is the only honest stamp. It is labelled «قراءة» and not «آخر تحديث» because a read is a thing
    // we did and an update is a thing the source claims: TradingView's update_time lags the price it accompanies by 15 to
    // 30 minutes and moves in bursts, so a per-row time here would print a lagging stamp as if it were the price's own.
    // Do not "fix" this back to per-row: one read, one time, and the word for it is قراءة.
    const readAt = (st as any).file && (st as any).file.fetched_at_utc ? String((st as any).file.fetched_at_utc) : '';
    f = { at: readAt, rows: {} } as any;
  } else {
    if (!f0) return null;
    // Closed: the strip shows the last session's close and change from the shipped official close (same basis as the lists and Home breadth), with that session's date. Until that file loads, price only, no percent.
    const ir: any[] = ix && Array.isArray(ix.rows) ? ix.rows : [];
    const sd = lastPricedDate(ir.filter((r: any) => r.code !== 'VLMR'));
    const byK: any = {}; ir.forEach((r: any) => { byK[r.code] = r; });
    const ok = SYMS.filter(k => byK[k] && byK[k].price > 0);
    const ov: any = ok.length && sd ? overlayRows({ rows: ir }, st) : null; const ovr: any = {}; if (ov && ov.snap) ov.rows.forEach((r: any) => { ovr[r.code] = r; });
    const okS = ov && ov.snap ? ok.filter(k => ovr[k] && ovr[k].live && Number.isFinite(ovr[k].chg)) : [];
    if (okS.length) { items = okS.map(k => ({ k, close: ovr[k].price, d: ovr[k].chg })); f = { at: ov.asof, rows: {} } as any; snapBase = 'عن إقفال ' + sd.slice(5).split('-').reverse().join('/'); const tvc = tvCov(tvf, okS.map(k => ovr[k])); if (tvc.n > 0 && tvc.n === tvc.total && tvc.date) { closeLbl = 'إقفال ' + tvc.date.slice(8, 10) + '/' + tvc.date.slice(5, 7) + ' من TradingView · ' + snapBase.replace('عن إقفال', 'التغيّر عن'); } } // every strip stock has a TradingView close row: the stock page wording, no snapshot stamp
    else if (ok.length && sd) { const cs = closedStrip(ir, SYMS); if (cs) { items = cs.items; closeLbl = cs.label; } else items = []; }
    else items = SYMS.filter(k => f0.rows[k] && f0.rows[k].price > 0).map(k => ({ k, close: f0.rows[k].price, d: null }));
  }
  if (!items.length || !f) return null;
  const hm = (() => { try { return new Date(f.at).toLocaleTimeString('en-GB', { timeZone: 'Africa/Cairo', hour: '2-digit', minute: '2-digit', hour12: false }); } catch { return ''; } })();
  const dm = (() => { try { return new Date(f.at).toLocaleDateString('en-GB', { timeZone: 'Africa/Cairo', day: '2-digit', month: '2-digit' }); } catch { return ''; } })();
  const atTxt = f.at ? dm + ' ' + hm : 'من غير وقت معلن';
  // The total a reader faces: the source's own fifteen plus how long ago we read it. It moves with the writer's cycle,
  // which is the truth of it; the title says so rather than hiding it.
  const readAge = f.at ? Math.round((Date.now() - Date.parse(f.at)) / 60000) : null;
  const delayTxt = readAge === null ? '' : 'المصدر متأخر 15 دقيقة وقريناه من ' + readAge + ' دقيقة، فالمجموع حوالي ' + (15 + readAge) + ' دقيقة';
  const row = (suffix: string) => items.map(i => (
    <Link key={i.k + suffix} to={'/' + i.k.toLowerCase()} className="tk-i" tabIndex={suffix ? -1 : 0} aria-hidden={suffix ? true : undefined}>
      <b dir="ltr">{i.k}</b>
      {i.close === null ? <span className="tk-np">مفيش سعر متاح</span> : <span dir="ltr">{fmt(i.close)}</span>}
      {i.fd ? <span className="tk-fd" dir="ltr">{i.fd.slice(8, 10) + '/' + i.fd.slice(5, 7)}</span> : null}
      {i.d === null ? null : <em dir="ltr" className={Math.abs(i.d) < 0.005 ? 'f' : i.d >= 0 ? 'u' : 'd'}>{Math.abs(i.d) < 0.005 ? '' : i.d >= 0 ? '▲ ' : '▼ '}{(Math.abs(i.d) < 0.005 ? '' : i.d >= 0 ? '+' : '') + (Math.abs(i.d) < 0.005 ? '0.00' : i.d.toFixed(2))}%</em>}
    </Link>
  ));
  return (
    <div className="tk" role="region" aria-label={'شريط الأسهم، ' + (closeLbl || (f.at ? 'قراءة ' : 'أسعار ') + atTxt + (snapBase ? '، التغيّر ' + snapBase : ''))} title={closeLbl ? closeLbl + '، مش لحظي' : snapBase ? 'لقطة ' + atTxt + '، ' + 'التغيّر ' + snapBase + '، مش لحظي' : f.at ? 'قراءة ' + atTxt + ' من المصدر. ' + delayTxt + '. مش لحظي' : 'أسعار الجلسة، من غير وقت معلن لكل سهم'}>
      <div className="tk-vp" ref={vpRef}><div className={'tk-track' + (anim ? ' tk-run' : '')}><div className="tk-cp" ref={cpRef}>{row('')}</div>{anim ? <div className="tk-cp" aria-hidden="true">{row('-b')}</div> : null}</div></div>
      <span className="tk-at" dir="ltr">{closeLbl || (f.at ? 'قراءة ' + atTxt : atTxt) + (snapBase ? ' · ' + snapBase : '')}</span>
    </div>
  );
}
