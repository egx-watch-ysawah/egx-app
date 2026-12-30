import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { inSessionNow } from '../feed';
import { useLiveStore, quote } from '../livestore';
import { useUnit } from './StockStatus';
import { delayFor } from './LivePrice';

// Preliminary intraday sparks. Reads signals_prelim.json (separate from the confirmed ledger). Nothing is computed here except one display check: for breakout60 the badge follows the price on screen against the file's level, the same holding rule the writer applies each run.
// v13b: print_time is when the file first saw the delayed price, seen_at the latest run's scanner snapshot. Neither is a trade time, so no time here is labeled a price time or trade time; the price text only says it is 15 minutes late.
// States in the file: "مبدئية", "رجعت تحت المستوى" (breakout60), "رجع فوق 30" (rsi30). The writer never sets "مؤكدة" or "ملغية": after the close the official provisional list takes over. The block never counts toward the confirmed counters above or below it.
type P = { code: string; name_ar?: string; rule: string; rule_ar?: string; level?: number; live_price?: number; prev_close?: number; vol_ratio?: number; rsi?: number; print_time?: string; seen_at?: string; state: string; note_ar?: string };
type F = { generated_at?: string; session_date?: string; feed?: { source?: string; delay_minutes?: number }; state_label_ar?: string; start_cairo?: string; entries?: P[] };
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

// A UNIT IS A CLAIM ABOUT THE DATA, SO IT WAITS FOR THE DATA (main, 29 December 2026). unitOf() returns «عملة غير
// مؤكدة» both when the currency map has no verified unit for a code AND when the map has not loaded at all. The
// card printed the word unconditionally, so a page still fetching stock_currency.json - or that failed to - told the
// reader the currency was unconfirmed: the card describing its own load as a fact about the stock. On 29 December at
// 12:59 both prelim cards read «عملة غير مؤكدة» with no data change and were back to «جنيه» on the same file minutes
// later. uu.ready is false until the map answers, so nothing is printed until then; a map that HAS answered and has
// no verified unit for the code still says «عملة غير مؤكدة», because that is true.
function Entry({ e }: { e: P }) {
  const st = useLiveStore(); const q = quote(st, e.code); const useQ = !!q && !q.stale && !q.over; const qt = useQ && q!.ts ? hm(q!.ts) : ''; // the shared store's price and stamp: the scanner snapshot time, never a trade time
  const px = useQ ? q!.price : e.live_price; const seen = hm(e.seen_at); const first = hm(e.print_time); const uu = useUnit(e.code);
  const rsi = e.rule === 'rsi30';
  const shown = e.rule === 'breakout60' && ok(e.level) && ok(px) ? (px > (e.level as number) ? 'مبدئية' : 'رجعت تحت المستوى') : e.state; // breakout60 holding checked against the price on screen, so the badge never contradicts it; rsi30 needs the close history, so its state stays the file's last check
  return <div style={{ borderTop: '1px solid #1e252f', paddingTop: 10, marginTop: 10 }}>
    <p style={{ margin: 0, fontSize: 18, fontWeight: 700 }}>{e.name_ar || e.code} <small dir="ltr" style={{ color: '#a5aab2', fontWeight: 400 }}>{e.code}</small></p>
    <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center', margin: '6px 0' }}>
      <span style={{ border: '1px solid #b4bac4', borderRadius: 999, padding: '2px 10px', fontSize: 13, color: '#fff' }}>{shown}</span>
      <span style={{ fontSize: 14, color: '#b4bac4' }}>{e.rule_ar || e.rule}</span>
    </div>
    {ok(px) ? <div style={{ display: 'flex', alignItems: 'baseline', gap: 8, flexWrap: 'wrap' }}><b dir="ltr" style={{ fontSize: 24 }}>{px >= 1 ? px.toFixed(2) : px.toFixed(3)}</b><span style={{ color: '#b4bac4', fontSize: 13 }}>{uu.ready ? <>{uu.word}، </> : null}{useQ && qt ? <>لقطة <bdi dir="ltr">{qt}</bdi></> : seen ? <>من الملف، آخر قراءة <bdi dir="ltr">{seen}</bdi></> : <>من الملف</>}، والسعر {delayFor(useQ && q && q.ts ? q.ts : e.seen_at)}</span></div> : null}
    <p style={sub}>
      {shown === 'رجعت تحت المستوى' ? 'السعر رجع تحت المستوى. ' : shown === 'رجع فوق 30' ? 'RSI رجع 30 أو أعلى. ' : null}
      {first ? <>أول لقطة شافت الشرط الساعة <bdi dir="ltr">{first}</bdi>. </> : null}
      {ok(e.level) ? <>المستوى: <bdi dir="ltr">{e.level.toFixed(2)}</bdi>{e.rule === 'breakout60' ? ' (أعلى إقفال في آخر 60 جلسة).' : '.'} </> : null}
      {rsi && ok(e.rsi) ? <>RSI عند آخر فحص: <bdi dir="ltr">{e.rsi.toFixed(1)}</bdi>، وكان 30 أو أعلى في إقفال آخر جلسة. </> : null}
      {ok(e.prev_close) ? <>إقفال آخر جلسة: <bdi dir="ltr">{e.prev_close.toFixed(2)}</bdi>. </> : null}
      {ok(e.vol_ratio) ? <>حجم الجلسة لحد دلوقتي: <bdi dir="ltr">{Math.round(e.vol_ratio * 100)}%</bdi> من متوسط آخر 20 جلسة{e.vol_ratio < 1 ? ' (أقل من المتوسط).' : '.'}</> : null}
    </p>
    {e.note_ar ? <p style={sub}>{String(e.note_ar).replace(/\s*[—–]\s*/g, '، ')}</p> : null}
    <Link to={'/s/' + e.code} style={{ display: 'inline-flex', alignItems: 'center', minHeight: 44, color: '#25b896', marginTop: 4 }}>افتح صفحة السهم</Link>
  </div>;
}

// After the close the writer settles nothing: this short list only says which sparks showed up today, with no price or state.
function Seen({ e }: { e: P }) {
  const first = hm(e.print_time);
  return <p style={{ ...sub, color: '#fff', margin: '8px 0 0' }}><b>{e.name_ar || e.code}</b> <small dir="ltr" style={{ color: '#a5aab2' }}>{e.code}</small> · {e.rule_ar || e.rule}{first ? <> · أول لقطة شافتها الساعة <bdi dir="ltr">{first}</bdi></> : null}</p>;
}

export function PrelimBlock() {
  const f = usePrelim();
  if (f === undefined || f === null) return null; // no file: no block, the confirmed list stands alone
  const sess = inSessionNow(); const at = f.generated_at ? Date.parse(f.generated_at) : NaN;
  const age = isFinite(at) ? (Date.now() - at) / 60000 : Infinity;
  const today = f.session_date === cairoYmd(new Date());
  const stale = age > STALE_MIN && sess;
  const allowed = ['مبدئية', 'رجعت تحت المستوى', 'رجع فوق 30', 'ملغية'];
  const es0 = Array.isArray(f.entries) ? f.entries.filter(e => e && e.code && ok(e.live_price) && allowed.includes(e.state)) : [];
  if (!sess && !(today && es0.length)) return null; // outside the session the block shows only today's sparks, else nothing
  if (!sess) return <section style={bx} aria-label="شرارة مبدئية">
    <p style={{ margin: 0, fontSize: 17, fontWeight: 700 }}>شرارات مبدئية ظهرت النهارده، لسه مش مؤكدة</p>
    <p style={sub}>السوق قفل. التأكيد أو الإلغاء بييجي من القايمة الرسمية بعد الإقفال (حوالي 3:20 م). الأسعار كانت متأخرة من 15 لـ25 دقيقة، من مصدر واحد، ومش بنعرض سعر ولا حالة بعد الإقفال.</p>
    {es0.map(e => <Seen key={e.code + e.rule} e={e} />)}
    <p style={sub}>آخر تحديث للملف: {hm(f.generated_at) ? <bdi dir="ltr">{hm(f.generated_at)}</bdi> : 'مش معروف'} · جلسة <bdi dir="ltr">{dmy(f.session_date)}</bdi></p>
  </section>;
  const es = es0;
  const start = typeof f.start_cairo === 'string' ? f.start_cairo : '';
  return <section style={bx} aria-label="شرارة مبدئية">
    <p style={{ margin: 0, fontSize: 17, fontWeight: 700 }}>شرارة مبدئية، مش مؤكدة لحد الإقفال</p>
    <p style={sub}>السهم دخل الشرط أثناء الجلسة: اختراق أعلى إقفال في 60 جلسة، أو RSI نزل تحت 30. الأسعار متأخرة من 15 لـ25 دقيقة (15 دقيقة من المصدر، وبعدها لحد ما الملف يتحدّث)، من مصدر واحد. التأكيد بيتم عند الإقفال، ودي مش شرارة مؤكدة ومش داخلة في العدّاد.</p>
    <p style={sub}>آخر تحديث للملف: {hm(f.generated_at) ? <bdi dir="ltr">{hm(f.generated_at)}</bdi> : 'مش معروف'}{f.session_date ? <> · جلسة <bdi dir="ltr">{dmy(f.session_date)}</bdi></> : null}</p>
    {stale ? <p style={{ ...sub, color: '#fff' }}>الملف قديم (آخر تحديث من أكتر من {STALE_MIN} دقيقة)، فمش بنعرض شرارات مبدئية دلوقتي.</p>
      : !today ? <p style={sub}>الملف ده بتاريخ جلسة تانية، فمش بنعرض منه شرارات.</p>
      : es.length ? es.map(e => <Entry key={e.code + e.rule} e={e} />)
        : <p style={{ ...sub, color: '#fff' }}>مفيش شرارة مبدئية دلوقتي.{start ? <> الفحص بيبدأ الساعة <bdi dir="ltr">{start}</bdi>.</> : null}</p>}
  </section>;
}

// #/spark pointer: one line to #/signals while preliminary sparks exist (same rule as PrelimBlock: today's file, not stale, in session, a priced allowed state). Nothing shows otherwise.
const nTxt = (n: number) => n === 1 ? 'فيه شرارة مبدئية واحدة دلوقتي' : n === 2 ? 'فيه شرارتين مبدئيتين دلوقتي' : n <= 10 ? 'فيه ' + n + ' شرارات مبدئية دلوقتي' : 'فيه ' + n + ' شرارة مبدئية دلوقتي';
export function PrelimLink() {
  const f = usePrelim();
  if (!f || !inSessionNow()) return null;
  const at = f.generated_at ? Date.parse(f.generated_at) : NaN;
  if (!(isFinite(at) && (Date.now() - at) / 60000 <= STALE_MIN) || f.session_date !== cairoYmd(new Date())) return null;
  const allowed = ['مبدئية', 'رجعت تحت المستوى', 'رجع فوق 30', 'ملغية'];
  const n = Array.isArray(f.entries) ? f.entries.filter(e => e && e.code && ok(e.live_price) && allowed.includes(e.state)).length : 0;
  if (!n) return null;
  return <p style={{ ...sub, color: '#fff', margin: '0 0 12px' }} data-prelim-link="1">{nTxt(n)}، مش مؤكدة لحد الإقفال. <Link to="/signals" style={{ display: 'inline-flex', alignItems: 'center', minHeight: 44, color: '#25b896' }}>شوفها في صفحة إشارات ←</Link></p>;
}
