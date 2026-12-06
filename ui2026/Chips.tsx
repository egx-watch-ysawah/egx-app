import React from 'react';
import { srcAr } from '../srcname';
import { dmy } from './RangeCard';
import { verdict } from '../shared';
import { LcFlag } from './LcFlag';
import { loadAtrAll, atrOf, xTech, xRsi, xChg, xPos, xAtr, xVol, xRef } from './Explain';
import { VAL, VAL_ASOF, VAL_METHOD } from './valuation';
import { FAIR6 } from './FairSix';
import { NEW, pageOf } from '../page';
import { loadStoreIndex } from '../storeindex';
// Chip row for stock pages. Uses only fields already in the stock JSON (close, date, chg5/20/60, rsi, votes, plan.atrpct, volx, hi52, lo52).
// Every missing field is a grey "لسه مش موجود" chip, never a made-up number.
const num = (v: any) => typeof v === 'number' && Number.isFinite(v);
const sg = (v: number) => (v > 0 ? '+' : v < 0 ? 'ناقص ' : '') + Math.abs(v).toFixed(1) + '%';
const dir = (v: number) => (v > 0 ? 'up' : v < 0 ? 'dn' : 'gr');
const NA = <b className="chp-v gr">لسه مش موجود</b>;
export function StockChips({ s, code }: { s: any; code?: string }) {
  const [atrAll, setAtrAll] = React.useState<number[] | null>(null);
  // A published page with no valuation, for a code with no market row in the store, has nothing to place against a year range.
  const [si, setSi] = React.useState<any>(null);
  React.useEffect(() => { let on = true; loadStoreIndex().then(x => on && setSi(x)); return () => { on = false; }; }, []);
  const pgN = code && NEW(String(code).toUpperCase()) ? pageOf(String(code).toUpperCase()) : null;
  const noRange = !!(si && pgN && !(pgN.scenarios || pgN.book_value || pgN.market_price) && !(si.rows && si.rows[String(code).toUpperCase()]));
  React.useEffect(() => { let on = true; loadAtrAll().then(a => on && setAtrAll(a)); return () => { on = false; }; }, []);
  if (!s || s.nohist) return null;
  // the six stocks show one fair-value card (fair_six.json) in their السعر التقريبي tab, so the second comparison number is hidden there
  const val = code && !FAIR6.includes(code.toUpperCase()) ? VAL[code.toUpperCase()] : undefined;
  const v = s.ok ? verdict(s) : null;
  const vcls = !v ? 'gr' : v.c === 'go' ? 'up' : v.c === 'wait' ? 'dn' : 'gr';
  const lo = s.lo52, hi = s.hi52, c = s.close;
  const pos = num(lo) && num(hi) && num(c) && hi > lo ? Math.max(0, Math.min(100, ((c - lo) / (hi - lo)) * 100)) : null;
  const tvV = !!s.tv || !!(s.tvBars && s.tvBars.last_bar_from_tv); // last bar's volume comes from TradingView (not final)
  const ch: [string, any][] = [['5 جلسات', s.chg5], ['20 جلسة', s.chg20], ['60 جلسة', s.chg60]];
  const planAtr = s.plan && num(s.plan.atrpct) ? s.plan.atrpct : null;
  const atr = (atrAll && atrAll.length >= 30 && code ? atrOf(code) : null) ?? planAtr;
  return (
    <section className="chp" aria-label="ملخص بالأرقام">
      <LcFlag code={code} closeDate={s.date} />
      <div className="chp-c"><small>القراءة الفنية</small>{v ? <b className={'chp-v ' + vcls}>{vcls === 'up' ? '+ ' : vcls === 'dn' ? 'ناقص ' : ''}{v.t}</b> : NA}<p className="chp-x">{v && v.c !== 'na' ? xTech(v.c) : ''}</p></div>
      <div className="chp-c"><small>RSI 14</small>{num(s.rsi) ? <b className="chp-v gr" dir="ltr">{s.rsi.toFixed(0)}</b> : NA}<p className="chp-x">{xRsi(s.rsi)}</p></div>
      <div className="chp-c chp-w"><small>التغير</small>
        <div className="chp-3">{ch.map(([n, x]) => <span key={n}><i>{n}</i>{num(x) ? <b className={dir(x)} dir="ltr">{sg(x)}</b> : <b className="gr">لسه مش موجود</b>}</span>)}</div><p className="chp-x">{xChg(s.chg5, s.chg20, s.chg60)}</p></div>
{noRange ? null :       <div className="chp-c chp-w"><small>مكان السعر في مدى سنة (إقفال)</small>
        {pos === null ? NA : <><div className="chp-bar" dir="ltr"><u style={{ left: pos + '%' }} /></div><div className="chp-rg" dir="ltr"><span>{lo}</span><span>{c}</span><span>{hi}</span></div><p className="chp-x">{xPos(pos)}</p></>}</div>}
      <div className="chp-c"><small>تذبذب يومي (متوسط 14 جلسة)</small>{atr === null ? NA : <b className="chp-v gr" dir="ltr">{atr}%</b>}<p className="chp-x">{xAtr(atr, atrAll)}</p></div>
      <div className="chp-c"><small>{tvV ? 'حجم TradingView آخر جلسة من المعتاد' : 'حجم آخر جلسة من المعتاد'}</small>{num(s.volx) ? <b className="chp-v gr" dir="ltr">{Math.round(s.volx * 100)}%</b> : NA}<p className="chp-x">{tvV && s.volx < 1.5 ? `حجم TradingView لسه مش نهائي (${Math.round(s.volx * 100)}%)، فمش بنحكم عليه لحد ما الحجم النهائي يوصل.` : xVol(s.volx)}</p></div>
      {val && (val.fv == null || val.price == null
        ? <div className="chp-c chp-w"><small>رقم للمقارنة من حساب تاني</small><b className="chp-v gr">لسه مش موجود</b><p className="chp-s">{val.why} · بتاريخ {VAL_ASOF}</p></div>
        : (() => { const price = val.price as number; const gap = (price / val.fv - 1) * 100; const wide = val.lo != null && val.hi != null && (val.hi - val.lo) / val.fv > 2; 
          return <div className="chp-c chp-w"><small>رقم للمقارنة من حساب تاني</small>
            <b className="chp-v gr" dir="ltr">{val.fv}</b>
            <span className="chp-n">{gap > 0 ? 'السعر أعلى منه بحوالي ' : 'السعر أقل منه بحوالي '}<bdi dir="ltr">{Math.abs(gap).toFixed(0)}%</bdi></span>
            <p className="chp-x">{xRef(gap)}</p>
            <details className="chp-dt"><summary>تفاصيل</summary>
              {val.models_differ ? <span className="chp-wd">نموذجان مختلفان</span> : null}{val.ke_ar ? <span className="chp-n" dir="rtl" style={{unicodeBidi:"plaintext"}}>{val.ke_ar}</span> : null}
              {val.lo != null && <div className="chp-rg" dir="ltr"><span>{val.lo}</span><span>المدى</span><span>{val.hi}</span></div>}
              {wide && <span className="chp-wd">مدى واسع: الرقم تقدير تقريبي، مش دقيق</span>}
              <p className="chp-s">ده وسيط {val.methods == null ? 'عدد لسه مش موجود من' : val.methods} طريقة حساب ({VAL_METHOD}) بتاريخ {VAL_ASOF}. السعر إقفال {val.price_date}. مش توصية.</p></details></div>; })())}
      <p className="chp-s">لحد إقفال {dmy(s.date) || s.date} · {s.tv ? 'TradingView' : srcAr(s.sourceName) || 'المصدر المجاني'} · وصف للي حصل، مش توصية.</p>
    </section>
  );
}
