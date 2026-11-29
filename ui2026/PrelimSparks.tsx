import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { inSessionNow } from '../feed';
import { useLiveStore, quote } from '../livestore';

// Preliminary intraday sparks. Reads signals_prelim.json (separate from the confirmed ledger). Nothing is computed here: the file carries the level, live price, state and times.
// States in the file: "مبدئية", "رجعت تحت المستوى", "مؤكدة", "ملغية". The block never counts toward the confirmed counters above or below it.
type P = { code: string; name_ar?: string; rule: string; rule_ar?: string; level?: number; live_price?: number; prev_close?: number; vol_ratio?: number; print_time?: string; state: string; note_ar?: string };
type F = { generated_at?: string; session_date?: string; feed?: { source?: string; delay_minutes?: number }; state_label_ar?: string; entries?: P[] };
const ok = (x: any): x is number => typeof x === 'number' && isFinite(x);
const hm = (iso?: string) => { const d = iso ? new Date(iso) : null; return d && !isNaN(+d) ? d.toLocaleTimeString('en-GB', { timeZone: 'Africa/Cairo', hour: '2-digit', minute: '2-digit', hour12: false }) : ''; };
const cairoYmd = (d: Date) => d.toLocaleDateString('en-CA', { timeZone: 'Africa/Cairo' });
const dmy = (ymd?: string) => { const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(ymd || '')); return m ? +m[3] + '/' + +m[2] + '/' + m[1] : ''; };
const PRELIM_URL = 'https://raw.githubusercontent.com/egx-watch-ysawah/egx-app/main/signals_prelim.json'; // same raw base as LIVE_PRICES_URL
const STALE_MIN = 30, EVERY_MS = 3 * 60 * 1000;
const bx: React.CSSProperties = { background: '#111822', border: '1px dashed #4b5563', borderRadius: 14, padding: 14, margin: '0 0 14px', color: '#fff' };
const sub: React.CSSProperties = { color: '#b4bac4', fontSize: 13, lineHeight: 1.8, margin: '4px 0 0' };

export function usePrelim() {
  const [f, setF] = useState<F | null | undefined>(undefined);
  useEffect(() => {
    let on = true;
    const go = () => fetch(PRELIM_URL + '?t=' + Date.now(), { cache: 'no-store' }).then(r => { if (!r.ok) console.warn('signals_prelim.json', r.status); return r.ok ? r.json() : null; }).catch(e => { console.warn('signals_prelim.json failed', String(e)); return null; }).then(x => { if (on) setF(x && typeof x === 'object' ? x : null); });
    go();
    const id = setInterval(() => { if (document.visibilityState === 'visible' && inSessionNow()) go(); }, EVERY_MS);
    window.addEventListener('egx-refresh', go);
    return () => { on = false; clearInterval(id); window.removeEventListener('egx-refresh', go); };
  }, []);
  return f;
}

function Entry({ e, delay, at }: { e: P; delay: number; at: string }) {
  const hold = e.state === 'مبدئية';
  const st = useLiveStore(); const q = quote(st, e.code); const useQ = !!q && !q.stale && !q.over; const qt = useQ && q!.ts ? hm(q!.ts) : ''; // the shared store's price and stamp; the file's own stamp is its last write, never a price time
  return <div style={{ borderTop: '1px solid #1e252f', paddingTop: 10, marginTop: 10 }}>
    <p style={{ margin: 0, fontSize: 18, fontWeight: 700 }}>{e.name_ar || e.code} <small dir="ltr" style={{ color: '#a5aab2', fontWeight: 400 }}>{e.code}</small></p>
    <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center', margin: '6px 0' }}>
      <span style={{ border: '1px solid #b4bac4', borderRadius: 999, padding: '2px 10px', fontSize: 13, color: '#fff' }}>{hold ? 'مبدئية' : e.state}</span>
      <span style={{ fontSize: 14, color: '#b4bac4' }}>{e.rule_ar || e.rule}</span>
    </div>
    {ok(e.live_price) ? <div style={{ display: 'flex', alignItems: 'baseline', gap: 8, flexWrap: 'wrap' }}><b dir="ltr" style={{ fontSize: 24 }}>{(useQ ? q!.price : e.live_price) >= 1 ? (useQ ? q!.price : e.live_price).toFixed(2) : (useQ ? q!.price : e.live_price).toFixed(3)}</b><span style={{ color: '#b4bac4', fontSize: 13 }}>جنيه، {useQ && qt ? <>لقطة <bdi dir="ltr">{qt}</bdi></> : <>سعر الملف، ووقت كتابة الملف <bdi dir="ltr">{at}</bdi> مش وقت السعر</>} والسعر متأخر {delay} دقيقة{e.print_time ? <>، أول ظهور في الملف <bdi dir="ltr">{hm(e.print_time)}</bdi></> : null} (الوقتين بتوقيت القاهرة)</span></div> : null}
    <p style={sub}>
      {ok(e.level) ? <>المستوى: <bdi dir="ltr">{e.level.toFixed(2)}</bdi>{e.rule === 'breakout60' ? ' (أعلى إقفال في آخر 60 جلسة).' : '.'} </> : null}
      {ok(e.prev_close) ? <>إقفال آخر جلسة: <bdi dir="ltr">{e.prev_close.toFixed(2)}</bdi>. </> : null}
      {ok(e.vol_ratio) ? <>حجم النهارده لحد دلوقتي: <bdi dir="ltr">{Math.round(e.vol_ratio * 100)}%</bdi> من متوسط آخر 20 جلسة{e.vol_ratio < 1 ? ' (أقل من المتوسط).' : '.'}</> : null}
    </p>
    {e.note_ar ? <p style={sub}>{String(e.note_ar).replace(/\s*[—–]\s*/g, '، ')}</p> : null}
    <Link to={'/s/' + e.code} style={{ display: 'inline-flex', alignItems: 'center', minHeight: 44, color: '#25b896', marginTop: 4 }}>افتح صفحة السهم</Link>
  </div>;
}

export function PrelimBlock() {
  const f = usePrelim();
  if (f === undefined || f === null) return null; // no file: no block, the confirmed list stands alone
  const sess = inSessionNow(); const at = f.generated_at ? Date.parse(f.generated_at) : NaN;
  const age = isFinite(at) ? (Date.now() - at) / 60000 : Infinity;
  const today = f.session_date === cairoYmd(new Date());
  const stale = age > STALE_MIN && sess;
  const allowed = ['مبدئية', 'رجعت تحت المستوى', 'ملغية'];
  const es0 = Array.isArray(f.entries) ? f.entries.filter(e => e && e.code && ok(e.live_price) && allowed.includes(e.state)) : [];
  const es = sess ? es0 : es0.filter(e => e.state === 'ملغية'); const hidden = !sess && es0.length > es.length;
  const delay = f.feed && ok(f.feed.delay_minutes) ? f.feed.delay_minutes : 15;
  return <section style={bx} aria-label="شرارة مبدئية">
    <p style={{ margin: 0, fontSize: 17, fontWeight: 700 }}>شرارة مبدئية، مش مؤكدة لحد الإقفال</p>
    <p style={sub}>السهم عدّى المستوى أثناء الجلسة، بس التأكيد بيتم عند الإقفال. لو قفل تحت المستوى بتتلغي. الأسعار متأخرة {delay} دقيقة من مصدر واحد. دي مش شرارة مؤكدة ومش داخلة في العدّاد.</p>
    <p style={sub}>آخر تحديث للملف: {hm(f.generated_at) ? <bdi dir="ltr">{hm(f.generated_at)}</bdi> : 'غير معروف'}{f.session_date ? <> · جلسة <bdi dir="ltr">{dmy(f.session_date)}</bdi></> : null}{sess ? ' · بنحدّث كل 3 دقايق' : ''}</p>
    {stale ? <p style={{ ...sub, color: '#fff' }}>الملف قديم (آخر تحديث من أكتر من {STALE_MIN} دقيقة)، فمش بنعرض شرارات مبدئية دلوقتي.</p>
      : !today ? <p style={sub}>الملف ده بتاريخ جلسة تانية، فمش بنعرض منه شرارات.</p>
      : es.length ? <>{!sess ? <p style={{ ...sub, color: '#fff', fontWeight: 700 }}>شرارات اتلغت عند الإقفال</p> : null}{es.map(e => <Entry key={e.code + e.rule} e={e} delay={delay} at={hm(f.generated_at)} />)}</>
        : hidden ? null : <p style={{ ...sub, color: '#fff' }}>مفيش شرارة مبدئية دلوقتي.</p>}
    {!stale && today && hidden ? <p style={{ ...sub, color: '#fff' }}>الملف لسه ما اتحدّثش بعد الإقفال، فمفيش تأكيد للشرارة دي.</p> : null}
  </section>;
}
