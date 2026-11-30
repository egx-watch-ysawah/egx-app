import React from 'react';
import { Sparkline, dirOf } from './Sparkline';
import { xHold } from './Explain';
import { usePrelim } from '../prelim';
import { useTvClose, pxTv } from '../tvclose';
import { useStatus } from './StockStatus';

const fin = (x: any): x is number => typeof x === 'number' && isFinite(x);
const Chip = ({ l, v, m }: { l: string; v: any; m: string }) => fin(v)
  ? <span className={'hm-c ' + (v > 0 ? 'u' : v < 0 ? 'd' : 'f')} dir="ltr"><small>{l}</small><b>{v > 0 ? '▲' : v < 0 ? '▼' : ''} {Math.abs(v).toFixed(1)}%</b><em dir="rtl">{m}</em></span>
  : <span className="hm-c f"><small>{l}</small><b>لسه مش موجود</b><em dir="rtl">{m}</em></span>;

// Presentation only: mini chart and number chips from the closes already loaded for the holding.
const dm = (d: string) => d.slice(8, 10) + '/' + d.slice(5, 7);
// Same preliminary store (prelim_bars.json) and same rules as the stock page: label "أولية", dated, no volume number, never in indicators or the row price.
function PrelimLine({ code, s, base }: { code: string; s: any; base?: string }) {
  const st = useStatus(code); const bars: any[] = Array.isArray(s && s.bars) ? s.bars : [];
  const p = usePrelim(code, bars.length ? String(bars[bars.length - 1][0]) : null, st ? st.status : undefined, !s || !!s.nohist);
  const tv = useTvClose(code, s && s.officialDate ? String(s.officialDate) : bars.length ? String(bars[bars.length - 1][0]) : null, !s || !!s.nohist);
  if (tv) return <span className="hm-x" dir="rtl" data-tv-close="1" style={{ display: 'block', margin: '4px 0' }}>إقفال {dm(tv.session_date)}: <bdi dir="ltr">{pxTv(tv.close)}</bdi> من TradingView.{base ? ' التغيير اليومي والتكلفة محسوبين على ' + base + '. وباقي الأرقام (تغيير 5 و20 جلسة وRSI ومتوسط 200 يوم) على إقفال TradingView ده.' : ''}<small className="hm-x" data-tv-vol="1" style={{ display: 'block' }}>آخر جلسة {dm(tv.session_date)} من TradingView، الحجم مش نهائي</small></span>;
  if (!p || typeof p.date !== 'string' || !/^\d{4}-\d{2}-\d{2}/.test(p.date)) return null;
  return <span className="hm-x" dir="rtl" data-prelim="1" style={{ display: 'block', margin: '4px 0' }}><span style={{ display: 'inline-block', border: '1px dashed #a5aab2', borderRadius: 8, padding: '0 8px', marginInlineEnd: 6, color: '#e6e9ee' }}>أولية</span>{p.pt ? 'نقطة أولية' : 'شمعة أولية'} بتاريخ {dm(p.date)}: إقفال أولي <bdi dir="ltr">{p.c}</bdi>. لسه ما وصلش إقفال {dm(p.date)} من TradingView.{base ? ' التغير اليومي والتكلفة محسوبين على ' + base + '. وباقي الأرقام (تغير 5 و20 جلسة وRSI ومتوسط 200 يوم) على إقفالات البورصة الرسمية، مش على الإقفال الأولي.' : ''}</span>;
}
export function HoldingMini({ s, code, base }: { s: any; code?: string; base?: string }) {
  const bars: any[] = Array.isArray(s && s.bars) ? s.bars : [];
  const closes = bars.slice(-30).map(r => r[4]).filter(fin);
  const v = (s && s.votes) || {};
  return <span className="hm" dir="ltr">
    <span className="hm-s"><Sparkline data={closes} w={96} h={30} dir={closes.length > 1 ? dirOf(closes[0], closes[closes.length - 1]) : 'flat'} /><em dir="rtl">آخر 30 يوم</em></span>
    <Chip l="5ج" v={s && s.chg5} m="تغير آخر 5 جلسات" /><Chip l="20ج" v={s && s.chg20} m="تغير آخر 20 جلسة" />
    {fin(s && s.rsi) ? <span className="hm-c f"><small>RSI</small><b>{Math.round(s.rsi)}</b><em dir="rtl">قوة الاتجاه من 0 لـ100</em></span> : null}
    {s && s.ok ? <span className={'hm-c ' + (v.trend ? 'u' : 'd')}><small>200</small><b>{v.trend ? '▲ فوق' : '▼ تحت'}</b><em dir="rtl">السعر {v.trend ? 'فوق' : 'تحت'} متوسط 200 يوم</em></span> : null}
    {s && s.ok ? <span className="hm-x" dir="rtl">{xHold(!!v.trend)}</span> : null}
    {code ? <PrelimLine code={code} s={s} base={base} /> : null}
  </span>;
}
