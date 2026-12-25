import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { useProv } from './sigprov';
import { heldEqualLine } from '../sigwords';
import { useUnit } from './StockStatus';
import { PrelimLink } from './PrelimSparks';
import { inSessionNow } from '../feed';
import { loadStoreIndex } from '../storeindex';

// Home tab "إشارات": live ledger (signals_live_ledger.json) + past-evidence file (signals_tab.json). Nothing is computed here beyond layout.
// Ledger: one entry per stock per signal event (first fire only). Counter = distinct stocks, worked, failed, pending: live only, starts at zero on launch.
type E = { price_unconfirmed?: boolean; vol_basis?: string; status_ar?: string; id?: string; code: string; name_ar?: string; signal: string; fired_at: string; fire_type?: string; price: number; level?: number | null; vol_ratio?: number; locked_combo?: boolean; status: string; sessions_elapsed?: number; target_up?: number; target_down?: number; resolved_at?: string | null; resolved_price?: number | null };
type Ledger = { launched_at?: string; updated_at?: string; counters?: { discovered_stocks: number; worked: number; failed: number; pending: number; close_tv_pending?: number }; entries?: E[] };
type Bt = { n: number; worked_pct: number; move5_pct?: number; base5_pct?: number; worked_base20_pct?: number };
type Lr = { n: number; move5_pct: number; base5_pct: number; worked20_pct: number; worked_base20_pct?: number };
type Ev = { signals?: { code: string; signal: string; backtest?: Bt; news_ar?: string; news_url?: string }[]; locked_rule?: Lr; rsi30_label_ar?: string;
  // THE TAB'S OWN BUILD BLOCK. signals_tab.json has carried build.flow - status, last_data_date and label_ar - since the
  // flow half went stale, and the page never read it: the pause sentence was rendered only from the provisional payload
  // (pv.flowPaused), so a tab whose flow half was three sessions behind looked exactly like one whose flow was current
  // (pod10, 23 December 2026: on the served page «السيولة» appeared zero times while the file said paused). A page that
  // says paused when it is not is an annoyance; a page that says nothing when it is paused is a reader trusting a number
  // that has not moved since Sunday.
  build?: { built_at_cairo?: string; as_of_close?: string; signals_date?: string; basis?: string; official_missing?: string[]; flow?: { status?: string; last_data_date?: string; label_ar?: string } } };
const ok = (x: any): x is number => typeof x === 'number' && isFinite(x);
const f0 = (n: number) => n.toLocaleString('en-US');
const KIND: Record<string, { t: string; d: string; warn?: boolean }> = {
  breakout60: { t: 'اختراق 60 جلسة', d: 'الإقفال عدّى أعلى إقفال في آخر 60 جلسة.' },
  volspike: { t: 'حجم تداول كبير', d: '' },
  rsi30: { t: 'تشبع بيع', d: 'ضغط بيع زايد عن اللزوم. مش إشارة شراء: السهم ممكن يكمل نزول.', warn: true },
};
const DEF = 'نجحت: السهم قفل عند 5% فوق أو أكتر قبل ما يقفل عند 5% تحت أو أقل (بنفحص الإقفال كل جلسة) خلال 20 جلسة. فشلت: قفل عند 5% تحت الأول، أو ما قفلش عند واحد منهم في 20 جلسة.';
const day = (iso: string) => { try { return new Date(String(iso).slice(0, 10) + 'T12:00:00+02:00'); } catch { return new Date(NaN); } };
const dm = (iso: string) => { const d = day(iso); return isNaN(+d) ? '' : d.toLocaleDateString('en-GB', { timeZone: 'Africa/Cairo', day: 'numeric', month: 'numeric', year: 'numeric' }); };
const dmy = (iso: string) => { const d = day(iso); return isNaN(+d) ? '' : d.toLocaleDateString('en-GB', { timeZone: 'Africa/Cairo', day: 'numeric', month: 'numeric', year: 'numeric' }); };
const news = (t: string) => { const x = String(t).replace(/اتعلنت/g, 'أعلنت'); const m = x.match(/\s*\(([^)]+)\)\s*$/); return m ? { txt: x.slice(0, m.index).trim(), src: m[1] } : { txt: x, src: '' }; };
const Hit = ({ n, m5, b5, w20, b20, lead }: { n: number; m5?: number; b5?: number; w20: number; b20?: number; lead?: string }) => <div className="hs-hit">{lead ? <b>{lead} </b> : null}حصلت قبل كده في <b dir="ltr">{f0(n)}</b> حالة. {ok(m5) && ok(b5) ? <>السهم قفل 5% فوق أو تحت في أي إقفال خلال 5 جلسات في <b dir="ltr">{m5.toFixed(1)}%</b> من الحالات، وأي سهم عادي النسبة عنده <b dir="ltr">{b5.toFixed(1)}%</b>. </> : null}وخلال 20 جلسة: قفل عند 5% فوق قبل ما يقفل عند 5% تحت في <b dir="ltr">{w20.toFixed(1)}%</b> من الحالات{ok(b20) ? <>، وأي سهم عادي النسبة عنده <b dir="ltr">{b20.toFixed(1)}%</b></> : null}، وما نجحش في حوالي <b dir="ltr">{Math.round(100 - w20)}%</b>. ده وصف للماضي مش وعد.</div>;
// The store index is the one file that carries every stock's own close and the date of that close, built from the same
// store files and the same engine as the stock page (storeindex.ts). One fetch, shared by all 64 rows.
let PS: Promise<any | null> | null = null;
const loadSI = () => PS || (PS = loadStoreIndex());
const useSI = () => { const [f, setF] = React.useState<any>(null); React.useEffect(() => { let on = true; loadSI().then(x => on && setF(x)); return () => { on = false; }; }, []); return f; };
const get = (u: string) => fetch(u + '?t=' + Math.floor(Date.now() / 60000), { cache: 'no-store' }).then(r => (r.ok ? r.json() : null)).catch(() => null);
let PL: Promise<Ledger | null> | null = null, PE: Promise<Ev | null> | null = null;
export const loadLedger = (): Promise<Ledger | null> => PL || (PL = get('signals_live_ledger.json'));
export const loadEvidence = (): Promise<Ev | null> => PE || (PE = get('signals_tab.json'));
export const useLedger = () => { const [f, setF] = useState<Ledger | null | undefined>(undefined); useEffect(() => { let on = true; loadLedger().then(x => on && setF(x)); return () => { on = false; }; }, []); return f; };
const useEv = () => { const [f, setF] = useState<Ev | null>(null); useEffect(() => { let on = true; loadEvidence().then(x => on && setF(x)); return () => { on = false; }; }, []); return f; };

const CSS = `.hs-row{border:1px solid #1e252f;border-radius:12px;background:#111822;margin:0 0 8px;overflow:hidden}
.hs-row>summary{display:grid;grid-template-columns:auto 1fr auto auto auto;gap:8px;align-items:center;padding:10px 12px;cursor:pointer;list-style:none;min-height:44px}
.hs-row>summary::-webkit-details-marker{display:none}
.hs-row>summary:focus-visible{outline:2px solid #25b896;outline-offset:-2px}
.hs-row .hs-rc{font-weight:700;color:#fff;font-size:15px}
.hs-row .hs-rn{color:#a5aab2;font-size:13px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.hs-row .hs-rp{color:#e6e9ee;font-size:15px;white-space:nowrap}
.hs-row .hs-rp small{color:#8b93a0;font-size:12px;margin-inline-start:6px}
.hs-dec{font-size:13px;border-radius:999px;padding:3px 10px;white-space:nowrap;border:1px solid #2b323c;color:#b4bac4}
.hs-rx{color:#8b93a0;font-size:12px;line-height:1;transform:rotate(0deg)}
.hs-row[open] .hs-rx{transform:rotate(180deg)}
.hs-dec.g{border-color:#25b896;color:#25b896}
.hs-dec.w{border-color:#de575b;color:#de575b}
.hs-row .hs-body{padding:0 12px 12px;border-top:1px solid #1e252f}
.hs-more{border:1px solid #1e252f;border-radius:12px;background:#0b0f12;margin:14px 0 0}
.hs-more>summary{padding:12px;cursor:pointer;color:#b4bac4;font-size:14px;min-height:44px}
.hs-tabs{display:flex;gap:8px;align-items:center;margin:4px 0 8px}.hs-tab{min-height:44px;padding:0 16px;border-radius:12px;border:1px solid #1e252f;background:#111822;color:#b4bac4;font:inherit;font-size:15px;display:inline-flex;align-items:center;gap:8px;cursor:pointer}.hs-tab[aria-selected=true]{background:#1e252f;color:#fff;border-color:#2b323c}.hs-bd{min-width:22px;height:22px;border-radius:11px;background:#25b896;color:#06201a;font-size:12px;font-weight:700;display:inline-flex;align-items:center;justify-content:center;padding:0 6px}
.hs-st{display:flex;flex-wrap:wrap;gap:4px 12px;align-items:baseline;margin:0 0 12px;padding:8px 12px;border:1px solid #1e252f;background:#111822;border-radius:12px;font-size:13px;color:#b4bac4;line-height:1.7}.hs-st b{color:#fff;font-size:15px}.hs-st .w b{color:#25b896}.hs-st .f b{color:#de575b}
.hs-ct{display:grid;grid-template-columns:repeat(2,1fr);gap:8px;margin:0 0 8px}.hs-c{background:#111822;border:1px solid #1e252f;border-radius:12px;padding:10px 8px;text-align:center}.hs-c b{display:block;font-size:22px;color:#fff}.hs-c small{display:block;font-size:12px;color:#b4bac4;margin-top:2px}.hs-c.w b{color:#25b896}.hs-c.f b{color:#de575b}.hs-c.p b{color:#a5aab2}
.hs-bw{display:flex;align-items:center;gap:10px;margin:0 0 8px;color:#b4bac4;font-size:13px}.hs-bw span{white-space:nowrap}.hs-bar{flex:1;display:flex;height:8px;border-radius:4px;overflow:hidden;background:#1e252f}.hs-bar i{display:block;height:100%}
.hs-tl{border:1px solid #1e252f;border-radius:12px;overflow:hidden}.hs-tl-h,.hs-tl-r{display:grid;grid-template-columns:1.5fr 1fr 1fr 1fr;gap:6px;padding:8px 10px;font-size:13px;color:#b4bac4;align-items:center}.hs-tl-h{background:#111822;color:#a5aab2;font-size:12px}.hs-tl-r{border-top:1px solid #1e252f}.hs-tl-r span:first-child{color:#fff}.hs-tl-h span:not(:first-child),.hs-tl-r span:not(:first-child){text-align:center}.hs-c .hs-sk{display:block;font-size:11px;color:#8b93a0;margin-top:1px}.hs-grp{display:flex;gap:10px;align-items:baseline;font-size:14px;color:#b4bac4;margin:18px 0 10px;padding:10px 12px;border:1px solid #2b323c;background:#111822;border-radius:12px;line-height:1.8}.hs-grp b{color:#fff;font-size:20px;line-height:1}.hs-grp span{flex:1}.hs-grp.r{border-style:dashed}.hs-grp.r b{color:#a5aab2}.hs-note{font-size:13px;line-height:1.8;color:#a5aab2;margin:0 0 12px}.hs-card{background:#111822;border:1px solid #1e252f;border-radius:14px;padding:14px;margin:0 0 12px;color:#fff}.hs-nm{font-size:18px;font-weight:700;margin:0}.hs-nm small{color:#a5aab2;font-weight:400;font-size:13px;margin-inline-start:6px}.hs-px{margin:6px 0 4px;font-size:14px;color:#b4bac4}.hs-px b{font-size:22px;color:#fff;margin-inline-end:6px}.hs-sg{margin-top:12px;padding-top:12px;border-top:1px solid #1e252f}.hs-kind{display:inline-block;padding:3px 10px;border-radius:999px;font-size:14px;border:1px solid #25b896;color:#25b896}.hs-kind.w{border-color:#de575b;color:#de575b}.hs-d{font-size:14px;line-height:1.8;color:#b4bac4;margin:6px 0}.hs-s{display:inline-block;font-size:12px;border-radius:6px;padding:2px 8px;margin-inline-start:8px;vertical-align:middle}.hs-s.c{border:1px solid #25b896;color:#25b896}.hs-s.f{border:1px solid #de575b;color:#de575b}.hs-tg{margin-top:10px;font-size:13px;line-height:1.8;color:#b4bac4}.hs-s.u{border:1px dashed #a5aab2;color:#a5aab2}.hs-hit{margin-top:8px;padding:10px 12px;border-radius:10px;background:#0b0f12;border:1px solid #1e252f;font-size:14px;line-height:1.8;color:#b4bac4}.hs-hit b{color:#fff}.hs-nw{margin-top:8px;font-size:13px;line-height:1.8;color:#b4bac4}.hs-nw a{color:#b4bac4;text-decoration:underline}.hs-go{display:flex;align-items:center;justify-content:center;min-height:44px;margin-top:12px;border-radius:12px;border:1px solid #2b323c;color:#fff;text-decoration:none;font-size:15px}.hs-em{background:#111822;border:1px dashed #1e252f;border-radius:14px;padding:18px;text-align:center;color:#b4bac4;font-size:14px;line-height:1.8}.hs-ft{font-size:12px;color:#a5aab2;line-height:1.8;margin:12px 0 0}.hs-rsi{font-size:13px;line-height:1.8;color:#b4bac4;border:1px solid #1e252f;border-radius:12px;padding:10px 12px;margin:0 0 12px}`;

// every box counts STOCKS (distinct codes), computed from the ledger entries; the file's own counters are only the fallback when there are no entries
// a fire on a price still قيد التأكيد is shown on its card but not counted
const cnt = (f: Ledger | null | undefined) => { const en = f && Array.isArray(f.entries) ? f.entries.filter(x => x && x.code && x.status !== 'preliminary' && x.price_unconfirmed !== true) : []; if (en.length) { const u = (st: string) => new Set(en.filter(x => x.status === st || (st === 'pending' && x.status === 'tv_close')).map(x => x.code)).size; return { discovered_stocks: new Set(en.map(x => x.code)).size, worked: u('worked'), failed: u('failed'), pending: u('pending') }; } const c = f && f.counters; return c && [c.discovered_stocks, c.worked, c.failed, c.pending].every(ok) ? c : null; };
const tvp = (f: Ledger | null | undefined) => new Set(rowsOf(f).filter(s => s.price_unconfirmed !== true && isTv(s) && (s.status === 'pending' || s.status === 'tv_close')).map(s => s.code)).size; // stocks measured from a TradingView close, counted from the rows
const rowsOf = (f: Ledger | null | undefined) => (f && Array.isArray(f.entries) ? f.entries.filter(s => s && s.code && s.status !== 'preliminary' && KIND[s.signal] && ok(s.price) && s.fired_at) : []);

// THE COUNTER COUNTS TWO POPULATIONS AND MUST SAY WHICH (main, 25 December 2026). The four boxes count STOCKS; the spark
// total is larger, because one stock can fire more than one rule, so the boxes sum to more than the stock count. Both are
// read from this one population - no preliminary entry, no fire on a price still قيد التأكيد - so they cannot drift apart.
const popOf = (f: Ledger | null | undefined) => (f && Array.isArray(f.entries) ? f.entries.filter(x => x && x.code && x.status !== 'preliminary' && x.price_unconfirmed !== true && KIND[x.signal]) : []);
const skCnt = (f: Ledger | null | undefined) => { const en = popOf(f); if (!en.length) return null; const f1 = (st: string) => en.filter(x => x.status === st || (st === 'pending' && x.status === 'tv_close')); return { sparks: en.length, stocks: new Set(en.map(x => x.code)).size, worked: f1('worked').length, failed: f1('failed').length, pending: f1('pending').length, sWorked: new Set(f1('worked').map(x => x.code)).size, sFailed: new Set(f1('failed').map(x => x.code)).size, sPending: new Set(f1('pending').map(x => x.code)).size }; };
// THE TAB SHOWS LIVE SPARKS ONLY (main, 25 December 2026, his own proposal): a spark that has resolved leaves the tab and
// stays in the ledger, which is what the counter and the tally read. A stock stays on the tab while any of its rules is
// still being measured and drops out when the last one settles.
const LIVE_ST = (s: E) => s.status === 'pending' || s.status === 'tv_close';
// EACH RULE ON ITS OWN RECORD (main, 25 December 2026, change 4 of four). A rule's total includes the sessions where it
// fired beside another rule, and those are the sessions where nobody can say which rule did the work - so the number that
// decides whether a rule stays is the one where it fired ALONE on that stock that session. Settled counts are printed
// beside every rate, because 50% of 8 and 50% of 800 are not the same claim.
const TALLY_RULES = ['breakout60', 'volspike', 'rsi30'];
const tallyOf = (f: Ledger | null | undefined) => { const en = popOf(f); if (!en.length) return null;
  const grp: Record<string, number> = {}; en.forEach(e => { const g = e.code + '|' + e.fired_at; grp[g] = (grp[g] || 0) + 1; });
  const one = (k: string, mode: string) => { const p = en.filter(e => e.signal === k && (mode === 'all' || (mode === 'alone') === (grp[e.code + '|' + e.fired_at] === 1))); const w = p.filter(e => e.status === 'worked').length, fa = p.filter(e => e.status === 'failed').length; return { fires: p.length, w, settled: w + fa, pending: p.length - w - fa }; };
  return TALLY_RULES.map(k => ({ k, alone: one(k, 'alone'), with: one(k, 'with'), all: one(k, 'all') })); };
const KEPT = ['breakout60', 'rsi30'];
const isTv = (s: E) => s.fire_type === 'close_tv' || s.status === 'tv_close'; // close from TradingView after 15:20, waiting for Starta's bar
const statusChip = (s: E) => isTv(s) ? <span className="hs-s u">إقفال TradingView</span> : s.status === 'preliminary' ? <span className="hs-s u">أولية</span> : s.status === 'confirmed' ? <span className="hs-s c">اتأكدت بالإقفال</span> : s.status === 'worked' ? <span className="hs-s c">نجحت{ok(s.resolved_price) ? ' عند ' + p3(s.resolved_price) : ''}</span> : s.status === 'failed' ? <span className="hs-s f">فشلت{ok(s.resolved_price) ? ' عند ' + p3(s.resolved_price) : ''}</span> : <span className="hs-s u">لسه بتتقاس: جلسة {ok(s.sessions_elapsed) ? s.sessions_elapsed : 0} من 20</span>;

function CardBody({ list, ev, prov }: { list: E[]; ev: Ev | null; prov?: boolean }) {
  const a = list[0]; const uu = useUnit(a.code); const combo = !!ev && !!ev.locked_rule && list.some(x => x.locked_combo) && ['breakout60', 'volspike'].every(k => list.some(x => x.signal === k));
  const bt = (k: string) => { const r = ev && ev.signals ? ev.signals.find(x => x.signal === k && x.backtest) : null; return r && r.backtest && ok(r.backtest.n) && ok(r.backtest.worked_pct) ? r.backtest : null; };
  const nw = ev && ev.signals ? ev.signals.find(x => x.code === a.code && x.news_ar) : null;
  const lr = ev && ev.locked_rule; const t0 = list.find(x => ok(x.target_up) && ok(x.target_down) && x.status === 'pending');
  return <div className="hs-body">
    {/* THE SPARK'S OWN PRICE, WITH ITS QUALIFIER. It left the row when the row took the current price, and the qualifier
        has to travel with it: a fire on a price still قيد التأكيد is shown here and is not counted, and without this
        marker the expanded row would present an unconfirmed price as a settled one. */}
    <p className="hs-px"><span style={{ fontSize: 13, color: '#a5aab2' }}>سعر الشرارة وقت ما اشتغلت: </span><b dir="ltr">{p3(a.price)}</b>{list.some(x => x.price_unconfirmed === true) ? ' (قيد التأكيد) ' : ''}{uu.word + '، '}{prov ? 'سعر أولي ' : 'إقفال '}{dmy(a.fired_at)}{isTv(a) ? ' من TradingView' : ''}</p>
    {list.map((s, i) => { const k = KIND[s.signal]; const b = bt(s.signal); return <div className="hs-sg" key={s.signal + i}>
      <span className={'hs-kind' + (k.warn ? ' w' : '')}>{k.t}</span>{statusChip(s)}
      <p className="hs-d">{s.signal === 'volspike' ? (prov ? 'الحجم لسه أولي' : 'حجم التداول يوم الشرارة (' + dm(s.fired_at) + ')' + (ok(s.vol_ratio) ? ' كان ' + Math.round(s.vol_ratio * 100) + '% من متوسط آخر 20 جلسة' : ' عدّى المتوسط')) + (prov ? '، والشرط 300% أو أكتر، والسهم طالع في الشمعة الأولية.' : '، والشرط 300% أو أكتر، والسهم قفل طالع.') : prov ? k.d.replace(/^الإقفال/, 'الإقفال الأولي') : k.d}{s.signal === 'breakout60' && ok(s.level) ? ' المستوى اللي اتعدّى: ' + p3(s.level) + '.' : ''}{isTv(s) && (s.vol_basis === 'tv_not_final' || s.signal === 'volspike' || (s.signal === 'breakout60' && ok(s.vol_ratio))) ? ' الحجم حجم TradingView وممكن يختلف لما الحجم النهائي يوصل.' : ''}{s.signal === 'breakout60' && !s.locked_combo && ok(s.vol_ratio) ? (prov ? ' الحجم لسه أولي، فدي اختراق لوحده لحد ما الإقفال الرسمي يوصل.' : ' حجم يوم الشرارة ' + Math.round(s.vol_ratio * 100) + '% من المتوسط، أقل من 300%، فدي اختراق لوحده مش القاعدة المجمعة.') : ''}</p>
      {combo || s.signal === 'rsi30' ? null : b ? <Hit n={b.n} m5={b.move5_pct} b5={b.base5_pct} w20={b.worked_pct} b20={b.worked_base20_pct} /> : <div className="hs-hit">لسه مفيش تجربة كفاية على التاريخ للشرارة دي.</div>}
    </div>; })}
    {combo && lr ? <Hit n={lr.n} m5={lr.move5_pct} b5={lr.base5_pct} w20={lr.worked20_pct} b20={lr.worked_base20_pct} lead="الشرارتين مع بعض في نفس اليوم، والسهم بيتداول بمتوسط مليون جنيه في اليوم أو أكتر (القاعدة اللي اخترناها):" /> : null}
    {t0 ? <div className="hs-tg">النتيجة بتتحدد كل إقفال لحد 20 جلسة: نجحت لو السهم قفل عند <b dir="ltr">{p3(t0.target_up!)}</b> أو فوق قبل ما يقفل عند <b dir="ltr">{p3(t0.target_down!)}</b> أو تحت (بنفحص الإقفال كل جلسة)، وفشلت لو العكس أو ما قفلش عند واحد منهم خلال 20 جلسة.</div> : null}
    {nw && nw.news_ar ? (() => { const n = news(nw.news_ar); return <div className="hs-nw">الخبر: {n.txt}{(n.src || nw.news_url) ? <> المصدر: {nw.news_url ? <a href={nw.news_url} target="_blank" rel="noopener noreferrer">{n.src || String(nw.news_url).replace(/^https?:\/\/(www\.)?/, '').split('/')[0]}</a> : n.src}</> : null}</div>; })() : null}
    <Link className="hs-go" to={'/s/' + a.code}>افتح صفحة السهم</Link>
  </div>;
}

const p3 = (n: number) => n.toFixed(n >= 1 ? 2 : 3);
const tm = (iso: string) => String(iso || '').slice(11, 16);
const dl = (iso: string) => { const d = dmy(String(iso || '').slice(0, 10)); return d; };
function BuildLine({ ev, f }: { ev: Ev | null; f: Ledger | null | undefined }) {
  const pv = useProv(); const b = pv && pv.build;
  const asOf = ev && (ev as any).as_of_close ? String((ev as any).as_of_close) : b ? String(b.as_of_close || '') : '';
  const gen = ev && (ev as any).generated_at ? String((ev as any).generated_at) : f && f.updated_at ? String(f.updated_at) : '';
  const live = !!pv && pv.entries.length > 0 && !!b;
  // the tab's own pause sentence wins when the two payloads disagree: the tab is what the reader is looking at
  const tf = ev && (ev as any).build && (ev as any).build.flow;
  const tabFlowLabel = tf && tf.status === 'paused' ? String(tf.label_ar || '') : '';
  // TWO DATES ON ONE PAGE, EXPLAINED (main, 23 December 2026). When the official close for the signals' own session has
  // not arrived, the technical readings are computed on the TradingView close of that session while the confirmed
  // signals stay on the last official close - so the page prints two dates. Printing both without a reason is the shape
  // complained about with the MASR box; the file already carries official_missing, so the page can say why.
  const tvS = ev && (ev as any).build ? String((ev as any).build.signals_date || '') : '';
  const om = (ev && (ev as any).build && Array.isArray((ev as any).build.official_missing) ? (ev as any).build.official_missing : []) as string[];
  const omSaid = !!tvS && om.indexOf(tvS) >= 0;
  if (!asOf && !live) return null;
  return <div className="hs-note" role="group" aria-label="تاريخ الإشارات" style={{ marginBottom: 8 }}>
    {asOf ? <div>إشارات مؤكدة بإقفال {dl(asOf)}{!live && tm(gen) ? ' · اتحدثت الساعة ' + tm(gen) : ''}</div> : null}
    {!live && b && b.basis === 'tv_close' && String(b.signals_date || '') > String(b.as_of_close || '') ? <div>إشارات بإقفال {dl(String(b.signals_date))} من TradingView{tm(String(b.built_at_cairo || '')) ? ' · اتحدثت الساعة ' + tm(String(b.built_at_cairo)) : ''}</div> : null}
    {live ? <div>إشارات أولية من شمعة أولية {dl(String(b.signals_date || ''))}{tm(String(b.built_at_cairo || '')) ? ' · اتحدثت الساعة ' + tm(String(b.built_at_cairo)) : ''}</div> : null}
    {omSaid ? <div>إقفال {dl(tvS)} الرسمي لسه ما وصلش، فالإشارات التقنية محسوبة على إقفال TradingView في نفس اليوم{asOf && asOf !== tvS ? '، والمؤكدة على آخر إقفال رسمي ' + dl(asOf) : ''}.</div> : null}
    {tabFlowLabel ? <div style={{ marginTop: 4 }}>{tabFlowLabel}</div> : pv && pv.flowPaused && pv.flowLabel ? <div style={{ marginTop: 4 }}>{pv.flowLabel}</div> : null}
  </div>;
}
function ProvBlock({ ev, srow }: { ev: Ev | null; srow: (c: string) => any }) {
  const pv = useProv(); if (!pv || !pv.entries.length) return null;
  const by: Record<string, E[]> = {}; pv.entries.filter(s => KIND[s.signal]).forEach((s: E) => { (by[s.code] = by[s.code] || []).push(s); });
  const ks = Object.keys(by); if (!ks.length) return null;
  return <section aria-label="شرارات أولية" data-prov="1" style={{ border: '1px dashed #3b4654', borderRadius: 14, padding: '10px 10px 2px', margin: '0 0 12px' }}>
    <p className="hs-note" style={{ marginBottom: 8 }}><b style={{ color: '#fff' }}>أولية من شمعة أولية، وبتتثبت بإقفال البورصة الرسمي</b>. مش داخلة في العداد.</p>
    {ks.map(k => <Row key={k} list={by[k]} ev={ev} prov srow={srow(k)} />)}
  </section>;
}

// THE PAGE OPENS WITH THE STOCKS (main, 25 December 2026, from Youssef's own words: «رغي كتير بلا قرار»). One line per
// stock - the code, the price and its date, and the decision - and everything that explains the tab sits at the bottom
// behind one tap. Nothing is removed: every count, rate and sentence that was on the page is still on the page, moved
// out of the reader's way rather than deleted. The rule is that the reader meets the decision first and can reach the
// evidence in one tap.
//
// THE DECISION WORDING IS HIS: «ادخل» / «استنى» / «متدخلش», Youssef's own answer on 25 December 2026, relayed at 17:03.
// The three labels live in this one constant and nothing else in the file knows their text, so the wording can change
// without touching the mapping - which is the part that carries the meaning and is deliberately not a style choice.
const DEC: Record<string, { t: string; c: string }> = {
  go: { t: 'ادخل', c: 'g' },          // a kept rule, still being measured
  wait: { t: 'استنى', c: '' },        // the oversold rule alone: mirrored, it counts a fall as its success
  skip: { t: 'متدخلش', c: 'w' },      // the retired volume rule alone
};
// which of the three a stock gets, from what the ledger already says: a kept rule that is still being measured is the
// only thing that earns the strongest label, a retired rule on its own is the only thing that earns the weakest, and a
// mirrored rule (oversold, which counts a 5% fall as its success) never earns an entry label at all.
const decOf = (list: E[]) => { const kept = list.some(x => KEPT.includes(x.signal)); const only = list.every(x => x.signal === 'volspike'); return kept ? 'go' : only ? 'skip' : 'wait'; };

// THE PRICE ON THE ROW IS THE PRICE NOW (main, 25 December 2026). The row answers "what do I do about this stock now",
// so the price in it must be the price now; the spark's own price answers "what happened", so it moved into the expanded
// body beside the rule that fired. The current price comes from the store through the same hook the closed card uses, so
// the tab cannot show a number no other screen shows. No current price means the row says so - «مفيش سعر متاح» - and
// never falls back to the fire price, because a fallback is the silent substitution this whole day has been about.
const PRICE_WORD = (pdt: string): string => (inSessionNow() && String(pdt || '').slice(0, 10) === new Date().toLocaleDateString('en-CA', { timeZone: 'Africa/Cairo' }) ? 'آخر سعر ' : 'إقفال '); // the same two words DecisionCard uses, so a price reads the same on both screens
function Row({ list, ev, prov, srow }: { list: E[]; ev: Ev | null; prov?: boolean; srow?: any }) {
  const a = list[0]; const d = DEC[decOf(list)];
  // the same gate overlayStoreIndex applies: a row counts only when its status is one the app prices and its date is a real date
  const cur = srow && typeof srow.close === 'number' && Number.isFinite(srow.close) && /^\d{4}-\d{2}-\d{2}$/.test(String(srow.date || '')) && ['normal', 'short', 'flagged'].includes(srow.status) ? srow.close as number : null;
  const pdt = String((srow && srow.date) || '');
  return <details className="hs-row">
    <summary>
      <span className="hs-rc" dir="ltr">{a.code}</span>
      <span className="hs-rn">{a.name_ar || ''}</span>
      <span className="hs-rp" dir="ltr">{cur != null && pdt ? <>{p3(cur)}<small>{PRICE_WORD(pdt) + dm(pdt)}</small></> : <small>مفيش سعر متاح</small>}</span>
      <span className={'hs-dec' + (d.c ? ' ' + d.c : '')}>{d.t}</span>
      <span className="hs-rx" aria-hidden="true">▾</span>
    </summary>
    <CardBody list={list} ev={ev} prov={prov} />
  </details>;
}

export function SignalList() {
  const f = useLedger(); const ev = useEv(); const si = useSI();
  const srow = (code: string) => (si && si.rows ? si.rows[code] : undefined);
  if (f === undefined) return null;
  const rows = rowsOf(f);
  const liveRows = rows.filter(s => LIVE_ST(s) && s.price_unconfirmed !== true); const lb: Record<string, E[]> = {}; liveRows.forEach(s => { (lb[s.code] = lb[s.code] || []).push(s); });
  const ta = tallyOf(f);
  const lbCodes = Object.keys(lb); const topC = lbCodes.filter(k => lb[k].some(s => KEPT.includes(s.signal))); const botC = lbCodes.filter(k => !topC.includes(k)); const sk = skCnt(f);
  const hbv: any = f && (f as any).held_back; const hbl: any[] = Array.isArray(hbv) ? hbv : hbv && typeof hbv === 'object' && hbv.date ? [hbv] : hbv && typeof hbv === 'object' ? Object.keys(hbv).map(k => (hbv[k] && typeof hbv[k] === 'object' ? { date: k, ...hbv[k] } : { date: k, n: hbv[k] })) : typeof hbv === 'number' ? [{ n: hbv }] : [];
  const hbT = hbl.map((e: any) => { const o = e && typeof e === 'object' ? e : { date: e }; if (typeof o.label_ar === 'string' && o.label_ar.trim()) return o.label_ar.trim(); const d = dmy(String(o.date || o.session || o.session_date || '')); const n = [o.codes_with_bar, o.held, o.n, o.count].find(ok); const m = [o.codes_previous_session, o.of, o.total, o.m].find(ok); if (ok(n) && ok(m) && n === m) return heldEqualLine(String(o.date || o.session || o.session_date || '').slice(0, 10)); return (d ? 'جلسة ' + d : 'جلسة') + ' محتجزة لحد ما بياناتها تكمل' + (ok(n) && ok(m) ? ' (وصلنا ' + n + (n >= 3 && n <= 10 ? ' أسهم' : ' سهم') + ' من ' + m + ')' : ''); });
  const crows = liveRows; const byc: Record<string, E[]> = {}; crows.forEach(s => { (byc[s.code] = byc[s.code] || []).push(s); });
  const c = cnt(f);
  return <div>
    {lbCodes.length ? <>
      <p className="hs-grp" data-grp="kept"><b dir="ltr">{f0(topC.length)}</b><span>شغال</span></p>
      {topC.map(k => <Row key={k} list={lb[k]} ev={ev} srow={srow(k)} />)}
      {botC.length ? <p className="hs-grp r" data-grp="retired"><b dir="ltr">{f0(botC.length)}</b><span>بيتقفل</span></p> : null}
      {botC.map(k => <Row key={k} list={lb[k]} ev={ev} srow={srow(k)} />)}
    </> : <div className="hs-em">مفيش شرارة لسه بتتقاس في القايمة دي. الشرارة اللي حسمت خرجت من الصفحة وفضلت في العداد والسجل، والمبدئية قبل الإقفال في صفحة إشارات.</div>}
    {lbCodes.length ? <p className="hs-note" style={{ marginTop: 10, marginBottom: 4 }} data-taphint="1">دوس على أي سهم تشوف قاعدة إيه وراه، والنتيجة بتتحدد إمتى.</p> : null}
    {crows.length ? <p className="hs-note" style={{ marginTop: 0, marginBottom: 0 }}>{Object.keys(byc).length === 1 ? 'سهم واحد' : Object.keys(byc).length === 2 ? 'سهمين' : Object.keys(byc).length + ' أسهم'} {Object.keys(byc).length === 1 ? 'عليه' : 'عليهم'} {crows.length === 1 ? 'شرارة واحدة' : crows.length === 2 ? 'شرارتين' : crows.length + ' شرارات'}، أحدث شرارة بتاريخ {dm(crows.map(r => r.fired_at).sort().slice(-1)[0])}</p> : null}

    <details className="hs-more" data-more="1">
      <summary>الأرقام والشرح ورا القرار: العداد، سجل كل قاعدة، وإزاي بنحسب</summary>
      {c ? <><div className="hs-ct"><div className="hs-c"><b dir="ltr">{f0(c.discovered_stocks)}</b><small>أسهم اكتشفناها</small>{sk ? <small className="hs-sk">{f0(sk.sparks)} شرارة</small> : null}</div><div className="hs-c p"><b dir="ltr">{f0(c.pending)}</b><small>أسهم لسه بتتقاس{tvp(f) > 0 ? ' (منهم ' + f0(tvp(f)) + ' إقفالهم من TradingView)' : ''}</small>{sk ? <small className="hs-sk">{f0(sk.pending)} شرارة</small> : null}</div><div className="hs-c w"><b dir="ltr">{f0(c.worked)}</b><small>أسهم قفلت +5% الأول</small>{sk ? <small className="hs-sk">{f0(sk.worked)} شرارة</small> : null}</div><div className="hs-c f"><b dir="ltr">{f0(c.failed)}</b><small>أسهم ماوصلتش +5% الأول</small>{sk ? <small className="hs-sk">{f0(sk.failed)} شرارة</small> : null}</div></div>
      <div className="hs-bw"><div className="hs-bar" role="img" aria-label={"اتحسم " + (c.worked + c.failed) + " من " + c.discovered_stocks}><i style={{ width: (c.discovered_stocks ? ((c.worked / c.discovered_stocks) * 100) : 0) + '%', background: '#25b896' }} /><i style={{ width: (c.discovered_stocks ? ((c.failed / c.discovered_stocks) * 100) : 0) + '%', background: '#de575b' }} /></div><span>{f0(c.worked + c.failed)} من {f0(c.discovered_stocks)}</span></div>
      {sk && sk.sparks > sk.stocks ? <p className="hs-note" data-split="1" style={{ marginBottom: 8 }}>العداد بعدّ الأسهم: <b dir="ltr">{f0(sk.stocks)}</b> سهم. الشرارات أكتر لأن السهم الواحد ممكن يكون عليه أكتر من شرارة: <b dir="ltr">{f0(sk.sparks)}</b> شرارة على <b dir="ltr">{f0(sk.stocks)}</b> سهم. عشان كده الخانات بتجمع <b dir="ltr">{f0(sk.sWorked + sk.sFailed + sk.sPending)}</b> مش <b dir="ltr">{f0(sk.stocks)}</b>، وفيه <b dir="ltr">{f0(sk.sWorked + sk.sFailed + sk.sPending - sk.stocks)}</b> سهم عليهم شرارتين بحالتين مختلفتين.</p> : null}
      {sk && sk.worked + sk.failed > 0 ? <p className="hs-note" data-def="1" style={{ marginBottom: 8 }}>نجحت هنا معناها إن السهم قفل <b dir="ltr">5%</b> فوق سعر الشرارة قبل ما يقفل <b dir="ltr">5%</b> تحت، خلال <b dir="ltr">20</b> جلسة، بالإقفال بس. فشلت معناها إنه قفل 5% تحت الأول، أو خلصت الـ20 جلسة ولا واحد منهم حصل. والسهم اللي فشل مش معناه إنه نزل في الآخر: ممكن يطلع بعدها، بس هو قفل 5% تحت قبل ما يقفل 5% فوق. والرقم ده مش نسبة اتجاه ولا نسبة نجاح للشرارة: هو مجموع تلات قواعد، وقاعدة التشبع بيع بتتحسب ناجحة لما السهم ينزل 5%، فهو مينفعش يتقري كإنه <b dir="ltr">{f0(sk.worked)}</b> من <b dir="ltr">{f0(sk.worked + sk.failed)}</b> صعدوا.</p> : null}
      <p className="hs-note">اكتشفنا: عدد الأسهم اللي ظهرت عليها شرارة وإحنا بنتابع السوق. العدد بيبدأ من صفر.{f && f.launched_at ? ' القياس من إقفال ' + dmy(f.launched_at) + '، ودي أول جلسة قسناها،' : ''} ومش من اختبار التاريخ. الشرارات المؤكدة بتتحسب من إقفال البورصة الرسمي. العدّ بيبدأ من أول جلسة بعد إقفال الشرارة (اختراق أو حجم تداول أو تشبع بيع)، وبنعد 20 جلسة من بعدها. لسه بتتقاس: أسهم من آخر 20 جلسة نتيجتها لسه ماتحسمتش. {DEF} الاختبار التاريخي والنتيجة الحية الاتنين بالإقفال.</p></>
      : <p className="hs-note">العدد لسه مش موجود: ملف الشرارات ماوصلش.</p>}
      {hbT.length ? <div className="hs-note" data-held="1" style={{ marginBottom: 8 }}>{hbT.map((t, i) => <div key={i}>{t}</div>)}</div> : null}
      {ta ? <section aria-label="سجل كل قاعدة" data-tally="1" style={{ margin: '0 0 14px' }}>
        <p className="hs-note" style={{ marginBottom: 6 }}><b style={{ color: '#fff' }}>كل قاعدة لوحدها.</b> «لوحدها» = الشرارة الوحيدة على السهم في الجلسة دي، وده الرقم اللي بيقول إذا كانت القاعدة بتضيف حاجة، لأن الشرارة اللي بتيجي مع قاعدة تانية محدش يقدر يقول مين اللي عمل الشغل. الحسم بنفس القاعدة: إقفال 5% فوق قبل 5% تحت خلال 20 جلسة. التشبع بيع معاكس، يعني «نجحت» عنده معناها السهم نزل 5%.</p>
        <div className="hs-tl" role="table">
          <div className="hs-tl-h" role="row"><span>القاعدة</span><span>لوحدها</span><span>مع غيرها</span><span>الإجمالي</span></div>
          {ta.map(r => <div className="hs-tl-r" role="row" key={r.k}>
            <span>{KIND[r.k].t}{r.k === 'volspike' ? ' (متوقفة)' : ''}{r.k === 'rsi30' ? ' (معاكسة)' : ''}</span>
            {[r.alone, r.with, r.all].map((x, i) => <span key={i} dir="ltr">{x.settled ? x.w + '/' + x.settled + ' · ' + Math.round((100 * x.w) / x.settled) + '%' : '—'}</span>)}
          </div>)}
        </div>
        <p className="hs-note" style={{ margin: '6px 0 0' }}>الرقم الأول عدد اللي نجح، والتاني عدد اللي اتحسم. الشرارات اللي لسه بتتقاس مش داخلة في النسبة.</p>
      </section> : null}
      {botC.length ? <p className="hs-note">«بيتقفل»: السهم ده الشرارة الوحيدة الشغالة عليه هي قاعدة الحجم، ودي قاعدة بطّلنا ندخل بيها. بنسيبهم هنا لحد ما يتحسموا عشان يبقوا دليل على القرار: العدد ده بينقص كل ما شرارة تتحسم، ومش بيزيد. لو سهم عدّى 20 جلسة وفضل هنا، يبقى الحساب وقف.</p> : null}
      {ev && ev.rsi30_label_ar ? <p className="hs-rsi"><b>شرح عام، مش على سهم معين.</b> تشبع بيع معناه ضغط بيع زايد عن اللزوم. {String(ev.rsi30_label_ar).replace(/^[^:]*:\s*/, '').replace(/\s*[\u2014\u2013]\s*/g, '، ').replace(/من المرات/g, 'من الحالات').replace(/(في \d+(?:\.\d+)?% من الحالات)/, (m: string, _p: string, _o: number, all: string) => !/أي سهم عادي/.test(all) && (ev as any).rsi30_stats && ok((ev as any).rsi30_stats.base5_pct) ? m + '، وأي سهم عادي ' + (ev as any).rsi30_stats.base5_pct.toFixed(1) + '%' : m)}</p> : null}
      <p className="hs-ft">الصفحة دي بتعرض الشرارات اللي لسه بتتقاس بس: الشرارة اللي حسمت بتخرج منها وتفضل في العداد والسجل. الشرارات المبدئية (قبل الإقفال) مش في الصفحة دي، هي في صفحة إشارات. بعد 15:20 الإقفال بييجي من TradingView، والشرارة اللي عليها "إقفال TradingView" مبنية عليه. لو الإقفال اليومي اختلف بعدين، بنقولك في صفحة السهم. نجحت وفشلت بتتحدث بعد الإقفال بس.</p>
    </details>
    <ProvBlock ev={ev} srow={srow} />
    <BuildLine ev={ev} f={f} />
    <PrelimLink />
  </div>;
}

export const useSignalStocks = () => { const f = useLedger(); return new Set(rowsOf(f).filter(s => s.price_unconfirmed !== true && LIVE_ST(s)).map(s => s.code)).size; };
export function SignalsPage() {
  return <div className="eg-pad"><style>{CSS + ".hs-h1{font-size:18px;margin:56px 0 12px;color:#fff;clear:both}"}</style><h2 className="hs-h1">شرارة</h2><SignalList /></div>;
}
