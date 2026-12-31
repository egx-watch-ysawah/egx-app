import { srcAr } from '../srcname';
import { noFireLine } from '../sigwords';
import { getIndex } from '../sharedidx';
import React, { useEffect, useState } from 'react';
import { Link } from '../shim';
import { DATA } from '../data';
import { RULE_AR } from '../shared';
import { xSig } from './Explain';
import { IntradayBlock } from './IntradayVotes';
import { PrelimBlock } from './PrelimSparks';
import { lastPricedDate, prevTradingDay } from '../feed';
import { useLiveStore, overlayRows, useStoreReady } from '../livestore';
import { useTvFile, tvCov, tvPhrase } from '../tvclose';
import { PriceStale } from './PriceStale';
import { loadEvidence } from './HomeSignals';
// Signals screen. Only data that exists:
//  - fired signals + their own backtest sample (n, win %, avg %) for the 6 held stocks (data.json: fire, bt)
//  - technical score = count of positive indicators out of 5 (votes) for EGX30/EGX70 rows in idx/index.json
// Missing = grey badge with reason. No stock is in both the strong and the weak list (score >=4 vs <=1).
const MIN_N = 20; // proposed minimum sample for a colored result (product agent to confirm)
const NAMES = ['trend', 'mid', 'macd', 'rsi', 'vol'] as const;
const LBL: Record<string, string> = { trend: 'فوق 200', mid: 'فوق 50', macd: 'ماكد', rsi: 'RSI', vol: 'حجم' };
const sg = (v: number) => (v > 0 ? '+' : v < 0 ? '-' : '') + Math.abs(v).toFixed(1) + '%';
const cls = (v: number) => (v > 0 ? 'up' : v < 0 ? 'dn' : 'gr');
const to = (code: string) => ((DATA as any).stocks[code] ? '/' + code.toLowerCase() : '/s/' + code);

function Dots({ votes }: { votes: any }) {
  return <span className="sg-dots" dir="ltr" aria-label="المؤشرات الإيجابية">{NAMES.map(n => <i key={n} className={votes[n] ? 'on' : ''} title={LBL[n]} />)}</span>;
}

export function Signals() {
  const [d0, setD] = useState<any>(null); const [err, setErr] = useState(false);
  // the whole evidence payload, not only its close date. signals_tab.json carries build.flow, and the pause sentence in it
  // was rendered only by the /spark screen (HomeSignals BuildLine): this page, the one at /signals, said nothing while the
  // flow half was three sessions behind (pod10, 23 December 2026 - the file said paused, the page printed nothing).
  const [evTab, setEvTab] = useState<any>(null);
  useEffect(() => { loadEvidence().then((x: any) => setEvTab(x || null)); }, []);
  const evClose = String((evTab && evTab.as_of_close) || ''); // the close the signals were evaluated on, from signals_tab.json - never the price row's date
  const flowPause = evTab && evTab.build && evTab.build.flow && evTab.build.flow.status === 'paused' ? String(evTab.build.flow.label_ar || '').trim() : '';
  const tvf = useTvFile(); const st = useLiveStore(); const ready = useStoreReady(); const d = React.useMemo(() => (d0 ? overlayRows(d0, st) : d0), [d0, st.feed, st.file]); // same price layer as the lists and the ticker: live in session, the closed-market snapshot after, else the shipped close
  useEffect(() => { getIndex().then(j => { if (j) setD(j); else setErr(true); }); }, []);
  const fired: any[] = [];
  Object.keys(DATA.stocks).forEach(k => { const s = (DATA as any).stocks[k]; if (s && s.ok) (s.fire || []).forEach((f: string) => fired.push({ k, s, f, bt: s.bt && s.bt[f] })); });
  const rows: any[] = d ? d.rows.filter((r: any) => r.votes) : [];
  const score = (r: any) => NAMES.reduce((a, n) => a + (r.votes[n] ? 1 : 0), 0);
  const strong = rows.filter(r => score(r) >= 4).sort((a, b) => score(b) - score(a));
  const weak = rows.filter(r => score(r) <= 1).sort((a, b) => score(a) - score(b));
  const missing = d ? d.rows.length - rows.length : 0;
  const LD = d ? lastPricedDate(d.rows.filter((r: any) => r.code !== 'VLMR')) : ''; // the confirmed readings are computed on the shipped close: price and change here are that close's, named below; a row on another date or single-source shows price only
  const nShown = strong.length + weak.length, nSnap = [...strong, ...weak].filter(r => r.live === true).length;
  const tvcS = tvCov(tvf, [...strong, ...weak].filter(r => r.live === true)); // rows with a TradingView close row use the stock page wording
  const LDs = LD ? LD.slice(8, 10) + '/' + LD.slice(5, 7) : '';
  // The percent is measured from the session BEFORE the shipped close, not from the close itself: naming the close as the base is the
  // same wrong end the index list had. When the calendar cannot resolve it, the clause prints no date at all.
  const baseS = LD ? prevTradingDay(LD) : '';
  const baseDs = baseS ? baseS.slice(8, 10) + '/' + baseS.slice(5, 7) : '';
  const chgOf = (r: any) => (typeof r.chg === 'number' && LD && r.date === LD && r.single_source !== true ? r.chg : null);
  const hm = (iso: string) => { const x = new Date(iso); return isNaN(+x) ? '' : x.toLocaleDateString('en-GB', { timeZone: 'Africa/Cairo', day: '2-digit', month: '2-digit' }) + ' ' + x.toLocaleTimeString('en-GB', { timeZone: 'Africa/Cairo', hour: '2-digit', minute: '2-digit', hour12: false }); };
  const Row = ({ r }: { r: any }) => (
    <Link to={to(r.code)} className="sg-r">
      <div className="sg-n"><b>{r.name}</b><small dir="ltr">{r.code}</small><Dots votes={r.votes} /></div>
      <div className="sg-k" dir="ltr">{score(r)}/5</div>
      <div className="sg-q" dir="ltr">{r.price}</div>
      <div className={'sg-g ' + (chgOf(r) !== null ? cls(chgOf(r) as number) : 'gr')} dir="ltr">{chgOf(r) !== null ? ((chgOf(r) as number) > 0 ? '▲ ' : (chgOf(r) as number) < 0 ? '▼ ' : '') + sg(chgOf(r) as number) : 'من غير نسبة'}</div>
      <p className="chp-x">{xSig(score(r))}</p>
    </Link>);
  const Head = () => <div className="sg-hd" aria-hidden="true"><span>السهم</span><span>النقاط</span><span>السعر</span><span>التغير</span></div>;
  return (
    <div className="eg-pad sg">
      <h2 className="eg-h" style={{ marginTop: 56 }}>الإشارات</h2>
      <PrelimBlock />
      <IntradayBlock />
      <p className="sg-note">باقي الصفحة: وصف للي حصل لحد الإقفال، مش توصية. الأرقام من نفس بيانات صفحات الأسهم.</p>
      {/* THE TWO BASES ARE NAMED BEFORE THE NUMBERS, NOT AFTER THEM (main, 31 December 2026). This sentence
          was below the fired list: a reader met prices from today's snapshot and a score computed on the
          shipped close, and the line saying which is which came after. Position only, not a word changed.
          It says «القايمتين دول», which now points forward to the two lists below it. */}
      {LDs && d && d.nLive ? <p className="sg-note">السعر والتغيّر في القايمتين دول على {d.snap && tvcS.n > 0 ? tvPhrase(tvcS, 'لقطة ' + hm(d.asof)) : <>{d.snap ? (d.tsMixed ? 'أقدم لقطة' : 'لقطة') : 'سعر'} <bdi dir="ltr">{hm(d.asof)}</bdi>{d.src === 'tv' ? ' (متأخر 15 دقيقة)' : ''}</>} ({nSnap} من {nShown} سهم){baseDs ? <>، والنسبة عن إقفال <bdi dir="ltr">{baseDs}</bdi>.</> : '.'} السهم اللي من غير {tvcS.n > 0 ? 'إقفال TradingView' : 'لقطة'} سعره وتغيّره إقفال <bdi dir="ltr">{LDs}</bdi>. القراءة (النقاط) محسوبة على إقفال <bdi dir="ltr">{LDs}</bdi>. السهم اللي من غير نسبة بياناته ناقصة أو من مصدر واحد.</p> : LDs ? <p className="sg-note">السعر والتغيّر في القايمتين دول إقفال <bdi dir="ltr">{LDs}</bdi>، والقراءة محسوبة عليه. السهم اللي من غير نسبة بياناته ناقصة أو من مصدر واحد.</p> : null}
      <PriceStale live={st.file} ready={ready} />
      {flowPause ? <p className="sg-note" data-flow-paused="1">{flowPause}</p> : null}
      <h3 className="sg-h">إشارات آخر إقفال</h3>
      {fired.length === 0 ? <div className="sg-na">{noFireLine(evClose || String((DATA as any).stocks.HRHO?.date || ''), String((DATA as any).stocks.HRHO?.date || ''))}</div> :
        fired.map(x => (
          <div key={x.k + x.f} className="sg-c">
            <Link to={to(x.k)} className="sg-n"><b>{x.s.name}</b><small dir="ltr">{x.k}</small></Link>
            <div className="sg-t">{RULE_AR[x.f] || x.f}</div>
            {x.bt ? <div className="sg-3" dir="ltr">
              <span><i>العينة</i><b>{x.bt.n}</b></span>
              <span><i>نجحت</i><b className="gr">{x.bt.win}%</b></span>
              <span><i>متوسط النتيجة</i><b className={x.bt.n >= MIN_N ? cls(x.bt.avg) : 'gr'}>{sg(x.bt.avg)}</b></span>
            </div> : <div className="sg-na">نتايج التجارب السابقة لسه مش موجودة للإشارة دي</div>}
            {x.bt && x.bt.n < MIN_N ? <div className="sg-na">عينة صغيرة (أقل من {MIN_N} إشارة)، النتيجة مش للاعتماد</div> : null}
            <div className="sg-f">إقفال {x.s.date} · {srcAr(x.s.sourceName)}</div>
          </div>))}
      <p className="sg-note">باقي الأسهم (EGX 30 و70 غير الأسهم دي): الإشارات المفعّلة لسه مش موجودة هنا حاليًا، لأن بيانات الإشارة مش متضمنة في القايمة العامة.</p>
      <h3 className="sg-h">أقوى قراءة فنية (4 من 5 مؤشرات إيجابية أو أكتر)</h3>
      {err ? <div className="sg-na">مقدرتش أحمل القايمة</div> : !d ? <div className="sg-na">بحمّل...</div> : strong.length ? <><Head />{strong.map(r => <Row key={r.code} r={r} />)}</> : <div className="sg-na">مفيش</div>}
      <h3 className="sg-h">الأقل إيجابية في القراءة الفنية (مؤشر واحد إيجابي أو أقل)</h3>
      {d ? (weak.length ? <><Head />{weak.map(r => <Row key={r.code} r={r} />)}</> : <div className="sg-na">مفيش</div>) : null}
      <p className="sg-note">النقط الخمسة: فوق متوسط 200 · فوق متوسط 50 · ماكد · RSI · الحجم. نقطة مضيئة = إيجابي. {missing ? missing + ' أسهم بدون بيانات كافية (مش معروضة).' : ''} {d ? 'القايمة بتاريخ ' + String(LD || d.asof).slice(0, 10) + '، من الإقفال اليومي.' : ''}</p>
    </div>
  );
}
