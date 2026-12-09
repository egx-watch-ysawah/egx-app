import { getIndex } from './sharedidx';
import React, { useEffect, useState } from 'react';
import { Link } from './shim';
import { useStarta, inSessionNow, baseCloseDate } from './feed';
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
  const date = baseCloseDate(ok.map(k => byK[k].date)); if (!date) return null;
  const same = ok.filter(k => byK[k].date === date);
  return { items: same.map(k => ({ k, close: byK[k].price, d: Number.isFinite(byK[k].chg) ? byK[k].chg : null })), label: 'إقفال ' + date.slice(8, 10) + '/' + date.slice(5, 7), date };
}

export function Ticker() {
  const [SYMS, setSYMS] = useState<string[]>(() => portfolioSymbols());
  useEffect(() => { const u = () => setSYMS(portfolioSymbols()); window.addEventListener('egx-portfolio-imported', u); window.addEventListener('storage', u); return () => { window.removeEventListener('egx-portfolio-imported', u); window.removeEventListener('storage', u); }; }, []);
  const f0 = useStarta(); const st = useLiveStore(); const tvf = useTvFile();
  const [ix, setIx] = useState<any>(null);
  useEffect(() => { let on = true; if (!inSessionNow()) getIndex().then(x => on && x && setIx(x)); return () => { on = false; }; }, []);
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
  let f = f0; let items: { k: string; close: number; d: number | null }[];
  if (inSessionNow()) {
    const qs = SYMS.map(k => ({ k, q: quote(st, k) })).filter(x => x.q && !x.q.stale && !x.q.over) as { k: string; q: any }[];
    if (!qs.length) return null;
    items = qs.map(x => ({ k: x.k, close: x.q.price, d: x.q.ch }));
    f = { at: storeStamp(st) || qs.map(x => x.q.ts || '').filter(Boolean).sort()[0] || (f0 ? f0.at : ''), rows: {} } as any;
  } else {
    if (!f0) return null;
    // Closed: the strip shows the last session's close and change from the shipped official close (same basis as the lists and Home breadth), with that session's date. Until that file loads, price only, no percent.
    const ir: any[] = ix && Array.isArray(ix.rows) ? ix.rows : [];
    const sd = baseCloseDate(ir.filter((r: any) => r.code !== 'VLMR').map((r: any) => r.date));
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
  const row = (suffix: string) => items.map(i => (
    <Link key={i.k + suffix} to={'/' + i.k.toLowerCase()} className="tk-i" tabIndex={suffix ? -1 : 0} aria-hidden={suffix ? true : undefined}>
      <b dir="ltr">{i.k}</b>
      <span dir="ltr">{fmt(i.close)}</span>
      {i.d === null ? null : <em dir="ltr" className={Math.abs(i.d) < 0.005 ? 'f' : i.d >= 0 ? 'u' : 'd'}>{Math.abs(i.d) < 0.005 ? '' : i.d >= 0 ? '▲ ' : '▼ '}{(Math.abs(i.d) < 0.005 ? '' : i.d >= 0 ? '+' : '') + (Math.abs(i.d) < 0.005 ? '0.00' : i.d.toFixed(2))}%</em>}
    </Link>
  ));
  return (
    <div className="tk" role="region" aria-label={'شريط الأسهم، ' + (closeLbl || 'آخر لقطة ' + dm + ' ' + hm + (snapBase ? '، التغيّر ' + snapBase : ''))} title={closeLbl ? closeLbl + '، مش لحظي' : snapBase ? 'لقطة ' + dm + ' ' + hm + '، ' + 'التغيّر ' + snapBase + '، مش لحظي' : 'آخر لقطة من المصدر ' + dm + ' ' + hm + '، ' + stampNote(f.at)}>
      <div className="tk-vp" ref={vpRef}><div className={'tk-track' + (anim ? ' tk-run' : '')}><div className="tk-cp" ref={cpRef}>{row('')}</div>{anim ? <div className="tk-cp" aria-hidden="true">{row('-b')}</div> : null}</div></div>
      <span className="tk-at" dir="ltr">{closeLbl || dm + ' ' + hm + (snapBase ? ' · ' + snapBase : '')}</span>
    </div>
  );
}
