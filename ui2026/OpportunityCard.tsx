import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { isRemoved } from '../removedCodes';
import { arD } from './StockStatus';

// Home "فرص بعد الإقفال" card. Reads opportunities.json (written after each close by scripts/build_opportunities.py from store/CODE.json). Nothing is invented here:
// a row that fails any check below is dropped, and a bad or old file shows one honest line instead of numbers. Collapsed by default: one line, opens on tap.
const isN = (v: any): v is number => typeof v === 'number' && isFinite(v);
const card: React.CSSProperties = { background: '#111822', color: '#e6e9ee', border: '1px solid #1e252f', borderRadius: 14, padding: 14, margin: '12px 0' };
const box: React.CSSProperties = { flex: 1, color: '#e6e9ee', background: '#0b0f12', border: '1px solid #1e252f', borderRadius: 10, padding: '8px 4px', textAlign: 'center' };
const sm: React.CSSProperties = { fontSize: 11.5, color: '#a5aab2', display: 'block' };
const note: React.CSSProperties = { fontSize: 12, color: '#a5aab2', lineHeight: 1.7, margin: '6px 0 0' };
const MAX_AGE_DAYS = 4;
const GRADE: Record<string, { t: string; c: string }> = { strong: { t: 'قوية', c: '#25b896' }, medium: { t: 'متوسطة', c: '#d9a441' }, weak: { t: 'ضعيفة، متابعة بس', c: '#a5aab2' } };
const SIZE: Record<string, [number, number]> = { strong: [8, 15], medium: [5, 8], weak: [2, 3] };
const T = (n: number | string) => <bdi dir="ltr">{n}</bdi>;
const px = (n: number) => n.toFixed(n >= 1 ? 2 : 3);
const ordinal = ['', 'الأولى', 'التانية', 'التالتة', 'الرابعة', 'الخامسة'];

const okItem = (x: any) => !!x && typeof x.code === 'string' && !isRemoved(x.code) && typeof x.name_ar === 'string' && x.name_ar.length > 0 && !!GRADE[x.grade]
  && Array.isArray(x.size_pct) && SIZE[x.grade][0] === x.size_pct[0] && SIZE[x.grade][1] === x.size_pct[1]
  && isN(x.close) && x.close > 0 && isN(x.stop) && x.stop > 0 && x.stop < x.close && isN(x.stop_dist_pct) && x.stop_dist_pct > 0 && x.stop_dist_pct <= 10
  && Math.abs(100 * (1 - x.stop / x.close) - x.stop_dist_pct) < 0.15 && isN(x.chg_pct) && isN(x.vol_ratio) && x.vol_ratio > 0 && isN(x.value_m);

const why = (x: any, sd?: string): string => {
  const a = x.above_sma20 && x.above_sma50 ? 'السعر فوق متوسط 20 يوم وفوق متوسط 50 يوم' : x.above_sma20 ? 'السعر فوق متوسط 20 يوم، لكن لسه تحت متوسط 50 يوم (' + px(x.sma50) + ')' : 'السعر تحت متوسط 20 يوم';
  const v = x.vol_ratio >= 1.5 ? 'التداول ' + x.vol_ratio.toFixed(1) + ' ضعف المعتاد' : 'التداول قريب من المعتاد';
  return (x.chg_pct >= 0 ? 'طلع ' : 'نزل ') + Math.abs(x.chg_pct).toFixed(1) + '% ' + (sd ? 'في جلسة ' + arD(sd) : 'في آخر جلسة') + '. ' + a + '، و' + v + '.';
};

function Item({ x, i, sd }: { x: any; i: number; sd?: string }) {
  const g = GRADE[x.grade];
  return <div style={{ borderTop: '1px solid #1e252f', paddingTop: 10, marginTop: 10 }}>
    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8 }}>
      <Link to={'/s/' + x.code} style={{ color: '#e6e9ee', textDecoration: 'none', minWidth: 0 }}><b style={{ fontSize: 15 }}>{x.name_ar}</b> <small dir="ltr" style={{ color: '#a5aab2', marginInlineStart: 6 }}>{x.code}</small></Link>
      <span style={{ fontSize: 12, color: g.c, border: '1px solid ' + g.c, borderRadius: 8, padding: '2px 8px', whiteSpace: 'nowrap' }}>{g.t}</span>
    </div>
    <p style={{ fontSize: 13, color: '#b4bac4', lineHeight: 1.7, margin: '6px 0 8px' }}>{why(x, sd)}</p>
    <div style={{ display: 'flex', gap: 6 }}>
      <div style={box}><b style={{ fontSize: 15 }}>{T(px(x.close))}</b><span style={sm}>الإقفال</span></div>
      <div style={box}><b style={{ fontSize: 15 }}>{T(x.size_pct[0] + '–' + x.size_pct[1] + '%')}</b><span style={sm}>حجم الدخول</span></div>
      <div style={box}><b style={{ fontSize: 15, color: '#de575b' }}>{T(px(x.stop))}</b><span style={sm}>وقف الخسارة</span></div>
    </div>
    <p style={{ ...note, color: '#c5cad2' }}>إزاي تستفيد: لو هتدخل، خصص بين {T(x.size_pct[0] + '%')} و{T(x.size_pct[1] + '%')} من فلوسك الجديدة بس، وحط وقف الخسارة عند {T(px(x.stop))} جنيه. لو السعر نزل له اخرج، والخسارة وقتها حوالي {T(x.stop_dist_pct.toFixed(1))}%.</p>
  </div>;
}

export function OpportunityCard() {
  const [d, setD] = useState<any>(undefined);
  const [open, setOpen] = useState<boolean>(!!(window as any).__OPP_OPEN__);
  const [more, setMore] = useState(false);
  useEffect(() => {
    let on = true;
    fetch('opportunities.json?t=' + Date.now(), { cache: 'no-store' }).then(r => (r.ok ? r.json() : null)).catch(() => null).then(x => on && setD(x));
    return () => { on = false; };
  }, []);
  if (d === undefined) return null;
  const head = (sub: React.ReactNode, chev: boolean) => <button type="button" aria-expanded={open} onClick={() => chev && setOpen(v => !v)} style={{ all: 'unset', cursor: chev ? 'pointer' : 'default', display: 'block', width: '100%' }}>
    <span style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}><h3 style={{ margin: 0, fontSize: 17, color: '#e6e9ee' }}>فرص بعد الإقفال</h3>{chev ? <span aria-hidden="true" style={{ color: '#a5aab2', fontSize: 14 }}>{open ? '▲' : '▼'}</span> : null}</span>
    <span style={{ display: 'block', fontSize: 13, color: '#b4bac4', lineHeight: 1.7, marginTop: 4 }}>{sub}</span></button>;
  const when = typeof d?.as_of === 'string' ? new Date(d.as_of) : null;
  const sd = typeof d?.session_date === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(d.session_date) ? d.session_date : '';
  const age = when && !isNaN(+when) ? Date.now() - +when : NaN;
  if (d === null) return <section style={card} aria-label="فرص بعد الإقفال">{head('لسه أول مسح ما نزلش. هيظهر هنا بعد أول إقفال.', false)}<p style={note}>مش توصية بشراء أو بيع.</p></section>;
  const bad = !d || !sd || !Array.isArray(d.items) || !isFinite(age) || age < -3600000;
  if (bad) return <section style={card} aria-label="فرص بعد الإقفال">{head('لسه مش موجود: ملف الفرص مش مظبوط.', false)}<p style={note}>مش توصية بشراء أو بيع.</p></section>;
  if (age > MAX_AGE_DAYS * 86400000) return <section style={card} aria-label="فرص بعد الإقفال">{head(<>لسه مش موجود: آخر مسح قديم ({arD(sd)}).</>, false)}<p style={note}>مش بنعرض أرقام قديمة. مش توصية بشراء أو بيع.</p></section>;
  const items: any[] = d.items.filter(okItem);
  const dropped = d.items.length - items.length;
  const notes: any[] = (Array.isArray(d.notes) ? d.notes : []).filter((n: any) => n && !isRemoved(n.code) && typeof n.name_ar === 'string' && isN(n.chg_pct) && isN(n.vol_ratio) && (n.kind === 'drop_volume' || n.kind === 'drop'));
  const best = items[0];
  const weakDay = items.length > 0 && !items.some(x => x.grade === 'strong');
  const oneLine = !items.length ? 'مفيش سهم يستاهل المتابعة بعد إقفال ' + arD(sd) + '. الأحسن تستنى.'
    : (items.length === 1 ? 'سهم واحد' : items.length === 2 ? 'سهمين' : items.length + ' أسهم') + ' للمتابعة' + (weakDay ? '، واليوم ضعيف.' : '.');
  const hm = when!.toLocaleTimeString('en-GB', { timeZone: 'Africa/Cairo', hour: 'numeric', minute: '2-digit', hour12: true }).replace(/\s*am/i, ' ص').replace(/\s*pm/i, ' م');
  return <section style={card} aria-label="فرص بعد الإقفال">
    {head(<>{oneLine}<small style={{ display: 'block', color: '#a5aab2', fontSize: 12, marginTop: 2 }}>بعد إقفال {arD(sd)} · مسح الفرص اتعمل الساعة {hm}</small></>, true)}
    {open ? <>
      {items.map((x, i) => <Item key={x.code} x={x} i={i} sd={sd} />)}
      {dropped > 0 ? <p style={note}>فيه {T(dropped)} {dropped === 1 ? 'سهم' : 'أسهم'} اتشال من القايمة لأن أرقامه ماعدّتش الفحص.</p> : null}
      {notes.length ? <div style={{ borderTop: '1px solid #1e252f', paddingTop: 10, marginTop: 12 }}>
        <button type="button" aria-expanded={more} onClick={() => setMore(v => !v)} style={{ all: 'unset', cursor: 'pointer', fontSize: 13, color: '#e6e9ee' }}>تحركات تستاهل الانتباه {more ? '▲' : '▼'}</button>
        {more ? notes.map(n => <p key={n.code} style={{ ...note, color: '#c5cad2' }}><Link to={'/s/' + n.code} style={{ color: '#e6e9ee' }}>{n.name_ar}</Link> نزل {T(Math.abs(n.chg_pct).toFixed(1))}%{n.kind === 'drop_volume' ? <> والتداول {T(n.vol_ratio.toFixed(1))} ضعف المعتاد. نزول بحجم كبير، خد بالك.</> : '.'}</p>) : null}
      </div> : null}
      <p style={{ ...note, borderTop: '1px solid #1e252f', paddingTop: 8, marginTop: 12 }}>الترتيب على السعر وحجم التداول والمتوسطات بس. مفيش مصدر مجاني لصافي شراء المؤسسات. الأسعار من TradingView ومتأخرة حوالي 15 دقيقة.</p>
      <p style={note}>دول أسهم للمتابعة مش توصية بشراء. وقف الخسارة لازم يتحط. مش توصية بشراء أو بيع.</p>
    </> : null}
  </section>;
}
