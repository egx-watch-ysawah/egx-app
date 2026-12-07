import React, { useEffect, useState } from 'react';
import { Link } from '../shim';
import { DATA } from '../data';
import { inSessionNow } from '../feed';
import { useLiveStore, quote } from '../livestore';
import { refClose, guard, lastBarIso as LBD } from './LivePrice';
import { IDXREF } from '../livepx';
import { useTvFile, hasTvRow } from '../tvclose';

// Intraday technical reading for the الإشارات tab. Reads signals_votes_intraday.json (separate from the close batch idx/index.json). Nothing is computed here.
// Pilot: one stock only. Change INTRADAY_CODES to roll out. The close-based lists below stay as they are and are never mixed with this block.
export const INTRADAY_CODES = ['ORHD'];
type S = { code: string; name_ar?: string; price?: number; prev_close?: number; chg_pct?: number; votes?: Record<string, number>; votes_at_close?: Record<string, number>; flipped?: string[]; vol_ratio?: number; vol_ratio_label_ar?: string; no_live_price?: boolean; price_anomaly?: boolean; bars_stale?: boolean };
type F = { generated_at?: string; session_date?: string; as_of_close?: string; feed?: { delay_minutes?: number }; stale?: boolean; stale_threshold_minutes?: number; stocks?: S[] };
const NAMES = ['trend', 'mid', 'macd', 'rsi', 'vol'];
const LBL: Record<string, string> = { trend: 'فوق 200', mid: 'فوق 50', macd: 'ماكد', rsi: 'RSI', vol: 'حجم' };
const ok = (x: any): x is number => typeof x === 'number' && isFinite(x);
const hm = (iso?: string) => { const d = iso ? new Date(iso) : null; return d && !isNaN(+d) ? d.toLocaleTimeString('en-GB', { timeZone: 'Africa/Cairo', hour: '2-digit', minute: '2-digit', hour12: false }) : ''; };
const dm = (ymd?: string) => { const m = /^\d{4}-(\d{2})-(\d{2})/.exec(String(ymd || '')); return m ? m[2] + '/' + m[1] : ''; };
const cairoYmd = () => new Date().toLocaleDateString('en-CA', { timeZone: 'Africa/Cairo' });
const VOTES_URL = 'https://raw.githubusercontent.com/egx-watch-ysawah/egx-app/main/signals_votes_intraday.json'; // same raw base as LIVE_PRICES_URL: deploys are only 13:30 and 17:45 UTC
const STALE_MIN = 30, EVERY_MS = 5 * 60 * 1000;
const score = (v?: Record<string, number>) => NAMES.reduce((a, n) => a + (v && v[n] ? 1 : 0), 0);
const bx: React.CSSProperties = { background: '#111822', border: '1px dashed #4b5563', borderRadius: 14, padding: 14, margin: '0 0 14px', color: '#fff' };
const sub: React.CSSProperties = { color: '#b4bac4', fontSize: 13, lineHeight: 1.8, margin: '4px 0 0' };

function useVotes() {
  const [f, setF] = useState<F | null | undefined>(undefined);
  useEffect(() => {
    let on = true;
    const go = () => fetch(VOTES_URL + '?t=' + Date.now(), { cache: 'no-store' }).then(r => { if (!r.ok) console.warn('signals_votes_intraday.json', r.status); return r.ok ? r.json() : null; }).catch(e => { console.warn('signals_votes_intraday.json failed', String(e)); return null; }).then(x => { if (on) setF(x && typeof x === 'object' ? x : null); });
    go();
    const id = setInterval(() => { if (document.visibilityState === 'visible' && inSessionNow()) go(); }, EVERY_MS);
    window.addEventListener('egx-refresh', go);
    return () => { on = false; clearInterval(id); window.removeEventListener('egx-refresh', go); };
  }, []);
  return f;
}

function Row({ s, asOf, at }: { s: S; asOf?: string; at?: string }) {
  const st = useLiveStore(); const q = quote(st, s.code); const rp = (v: number) => +(v >= 1 ? v.toFixed(2) : v.toFixed(3));
  // One price: the shared store's verified price and percent when it has them; the file's price (same snapshot, same base by contract) otherwise. The votes (state) always come from the file and are never recomputed here.
  const useQ = !!q && !q.stale && !q.over && q.ch !== null; const px = useQ ? q!.price : s.price!; const pc = useQ ? (q!.ch as number) : ok(s.prev_close) ? 100 * (rp(s.price!) / rp(s.prev_close as number) - 1) : (s.chg_pct as number); const differs = useQ && Math.abs(rp(q!.price) - rp(s.price!)) > 0;
  const now = score(s.votes), then = score(s.votes_at_close);
  const fl = (s.flipped || []).filter(n => LBL[n]);
  return <div style={{ borderTop: '1px solid #1e252f', paddingTop: 10, marginTop: 10 }}>
    <p style={{ margin: 0, fontSize: 18, fontWeight: 700 }}>{s.name_ar || s.code} <small dir="ltr" style={{ color: '#a5aab2', fontWeight: 400 }}>{s.code}</small></p>
    <div style={{ display: 'flex', alignItems: 'baseline', gap: 8, flexWrap: 'wrap', margin: '4px 0' }}>
      <b dir="ltr" style={{ fontSize: 24 }}>{px >= 1 ? px.toFixed(2) : px.toFixed(3)}</b>
      {ok(pc) ? <><span dir="ltr" style={{ color: pc > 0.005 ? '#25b896' : pc < -0.005 ? '#de575b' : '#b4bac4', fontWeight: 600 }}>{pc > 0.005 ? '▲ +' : pc < -0.005 ? '▼ -' : '– '}{Math.abs(pc).toFixed(2)}%</span><small style={{ color: '#b4bac4' }}>عن إقفال {dm(useQ ? ((IDXREF[s.code] && IDXREF[s.code][1]) || LBD() || asOf) : asOf)}</small></> : null}
    </div>
    {differs ? <p style={sub}>الإشارة محسوبة على سعر <bdi dir="ltr">{s.price!.toFixed(2)}</bdi>{at ? <> الساعة <bdi dir="ltr">{at}</bdi></> : null}، والسعر المعروض فوق أحدث منه.</p> : null}
    <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', margin: '8px 0' }} dir="ltr">
      {NAMES.map(n => { const on = !!(s.votes && s.votes[n]); return <span key={n} style={{ minHeight: 32, display: 'inline-flex', alignItems: 'center', padding: '0 10px', borderRadius: 999, fontSize: 13, border: '1px solid ' + (on ? '#25b896' : '#4b5563'), color: on ? '#25b896' : '#b4bac4' }}>{on ? '✓ ' : ''}{LBL[n]}</span>; })}
    </div>
    <p style={sub}>القراءة دلوقتي: <bdi dir="ltr">{now}/5</bdi>. عند إقفال آخر جلسة: <bdi dir="ltr">{then}/5</bdi>.{fl.length ? ' اللي اتغيّر أثناء الجلسة: ' + fl.map(n => LBL[n]).join('، ') + '.' : ' ولا مؤشر اتغيّر أثناء الجلسة.'}</p>
    {s.votes && s.votes.vol && ok(s.vol_ratio) ? <p style={sub}>حجم النهارده لحد دلوقتي <bdi dir="ltr">{Math.round(s.vol_ratio * 100)}%</bdi> من متوسط جلسة كاملة، فقراءته أثناء الجلسة أقل دقة من قراءته بعد الإقفال.</p> : null}
    <Link to={!!(DATA as any).stocks[s.code] ? '/' + s.code.toLowerCase() : '/s/' + s.code} style={{ display: 'inline-flex', alignItems: 'center', minHeight: 44, color: '#25b896' }}>افتح صفحة السهم</Link>
  </div>;
}

export function IntradayBlock() {
  const f = useVotes(); const tvf = useTvFile();
  if (f === undefined || f === null) return null;
  const sess = inSessionNow(); const at = f.generated_at ? Date.parse(f.generated_at) : NaN;
  const age = isFinite(at) ? (Date.now() - at) / 60000 : Infinity;
  const today = f.session_date === cairoYmd();
  const stale = sess && (f.stale === true || age > STALE_MIN);
  const delay = f.feed && ok(f.feed.delay_minutes) ? f.feed.delay_minutes : 15;
  const all = Array.isArray(f.stocks) ? f.stocks.filter(s => s && INTRADAY_CODES.includes(s.code) && ok(s.price) && !s.no_live_price && !s.price_anomaly) : [];
  const why = (s: S): '' | 'far' | 'src' | 'ref' | 'miss' => { const r = refClose(s.code); if (!ok(s.price) || !ok(s.prev_close) || !ok(s.chg_pct)) return 'miss'; if (!r) return 'ref'; const g = guard(s.code, s.price, s.prev_close, r); if (g === 'bad') return 'far'; if (g !== 'ok' || Math.abs(s.chg_pct - 100 * (s.price / r - 1)) > 0.02) return 'src'; return ''; };
  const rows = all.filter(s => !s.bars_stale && why(s) === '');
  const stl = all.some(s => s.bars_stale); const bad = Array.isArray(f.stocks) ? f.stocks.filter(s => s && INTRADAY_CODES.includes(s.code) && !s.no_live_price && !s.bars_stale && !rows.includes(s)) : []; const cause = bad.length ? (bad[0].price_anomaly ? 'far' : why(bad[0])) : '';
  const tvDone = !sess && !!tvf && !!tvf.date && (Array.isArray(f.stocks) ? f.stocks : []).some(s => s && hasTvRow(tvf, s.code)); // closed market with a TradingView close: no in-session wording at all
  return <section style={bx} aria-label={sess ? 'قراءة فنية أثناء الجلسة' : 'قراءة فنية بعد الإقفال'}>
    <p style={{ margin: 0, fontSize: 17, fontWeight: 700 }}>{sess ? 'قراءة فنية أثناء الجلسة، مبدئية' : 'قراءة فنية بعد الإقفال'}</p>
    {sess ? <p style={sub}>نفس المؤشرات الخمسة اللي تحت، محسوبة بسعر الجلسة بدل الإقفال. وبتتثبت بإقفال النهارده، ولسه ممكن تتغيّر. السعر متأخر {delay} دقيقة من مصدر واحد. دي مش توصية ومش بتغيّر القايمة اللي تحت.</p> : null}
    {tvDone && tvf ? <p style={sub}>الأسعار إقفال <bdi dir="ltr">{dm(tvf.date)}</bdi> من TradingView{f.as_of_close ? <> · القراءة اللي تحت على إقفال <bdi dir="ltr">{dm(f.as_of_close)}</bdi></> : null}</p> : <p style={sub}>لقطة الملف {hm(f.generated_at) ? <bdi dir="ltr">{hm(f.generated_at)}</bdi> : 'غير معروف'}{sess ? <> والسعر متأخر {delay} دقيقة</> : null}{f.session_date ? <> · جلسة <bdi dir="ltr">{dm(f.session_date)}</bdi></> : null}{f.as_of_close ? <> · القراءة اللي تحت على إقفال <bdi dir="ltr">{dm(f.as_of_close)}</bdi></> : null}{sess ? ' · بنحدّث كل 5 دقايق' : ''}</p>}
    {!sess ? (tvDone ? null : <p style={{ ...sub, color: '#fff' }}>القراءة المؤكدة في القايمة اللي تحت.</p>)
      : stale ? <p style={{ ...sub, color: '#fff' }}>الملف قديم (آخر تحديث من أكتر من {STALE_MIN} دقيقة)، فمش بنعرض القراءة دلوقتي.</p>
      : !today ? <p style={sub}>الملف ده بتاريخ جلسة تانية، فمش بنعرض منه قراءة.</p>
      : stl ? <p style={{ ...sub, color: '#fff' }}>الشموع اليومية لسه ما اتحدّثتش، فمش بنعرض القراءة.</p>
      : rows.length ? rows.map(s => <Row key={s.code} s={s} asOf={f.as_of_close} at={hm(f.generated_at) || undefined} />)
        : <p style={{ ...sub, color: '#fff' }}>{cause === 'far' ? 'السعر بعيد عن الإقفال بأكتر من 12%، فمش بنعرض قراءته دلوقتي.' : cause === 'ref' ? 'مفيش إقفال رسمي نقارن بيه دلوقتي، فمش بنعرض القراءة.' : cause === 'src' ? 'نسبة الملف ما بتطابقش حسابنا من الإقفال، فمش بنعرض القراءة.' : 'مفيش قراءة أثناء الجلسة للسهم ده دلوقتي.'}</p>}
  </section>;
}
