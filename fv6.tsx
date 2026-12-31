import { fixBookRatio } from './cardtext';
import { tdP } from './feed';
import { DATA } from './data';
import { arD } from './ui2026/StockStatus';
import { studyPxText } from './ui2026/StudyPx';
import React, { useEffect, useState } from 'react';

// Sourced fair price and experimental targets for the six holdings. Data-only: studies_rest/studies_rest/fair_value_sourced_six.json is written by the content agent. Market data only.
export const SIX: string[] = Object.keys(DATA.stocks);
let cache: Promise<any> | null = null;
const load = () => cache || (cache = fetch('studies_rest/studies_rest/fair_value_sourced_six.json?t=' + Math.floor(Date.now() / 300000), { cache: 'no-store' }).then(r => (r.ok ? r.json() : null)).then(noCodes).catch(() => null));
// Display-only: the content files name the two scenarios T1/T3 (and the removed T2); readers see words, not codes.
export const noCodes: any = (x: any) => typeof x === 'string' ? x.replace(/\bT1\b/g, 'سيناريو 1').replace(/\bT3\b/g, 'سيناريو 2').replace(/\bT2\b/g, 'الطريقة التالتة') : Array.isArray(x) ? x.map(noCodes) : x && typeof x === 'object' ? Object.fromEntries(Object.entries(x).map(([k, v]) => [k, noCodes(v)])) : x;
const STALE_AN = 'أهداف جهات تانية من صفحات stockanalysis وممكن تكون محسوبة على أسعار أقدم من ' + 'السعر الحالي' + '، فنسبة الفرق عن السعر الحالي مش دقيقة.';
const num = (v: any) => typeof v === 'number' && isFinite(v);
const reasonLine = (status: string, reason: string) => { const r = String(reason || ''); const st = String(status || ''); return !st || r.startsWith(st.split(' ')[0]) ? r : st + ': ' + r; };
const PEERS = 'مضاعفات الأقران من stockanalysis آخر 12 شهر ومن تواريخ مختلفة، وربحنا 9 شهور محوّلة لسنة كاملة: الأساس مش متطابق.';
export const tidy = (x: any) => String(x == null ? '' : x).replace(/((?:مكاسب|مكسب|خسائر|خسارة|أرباح|ربح|فروق|فرق|تغير|التغير|إعادة تقييم)(?:\s+(?:في|ال))?\s*)((?:ال)?قيمة العادلة|(?:ال)?قيمة عادلة)/g, (_m: string, a: string, b: string) => a + b.replace(/ /g, '\u00A0')).replace(/القيمة العادلة/g, 'السعر التقريبي').replace(/قيمة عادلة/g, 'سعر تقريبي').replace(/([.،؛:])(\s*[.،؛:])+/g, (m: string) => { const c = m.replace(/[\s]/g, ''); return c[c.length - 1]; }).replace(/(^|\s)([\u0600-\u06FF]{3,})\s+\2(?=\s|[.،؛:]|$)/g, '$1$2').replace(/ {2,}/g, ' ').replace(/\u00A0/g, ' ');
const isPeer = (m: any) => m && (m.method_key === 'PE' || m.method_key === 'PB' || /شركات شبهها|شركات مشابهة|أقران/.test(String(m.name_ar || m.label_ar || '')));
const Cell = ({ l, v, t }: { l: string; v: any; t?: string }) => <div><small>{l}</small>{num(v) ? <b dir="ltr">{fx(v)}</b> : t ? <b className="mid">{t}</b> : <b dir="ltr">-</b>}</div>;
const Vals = ({ c, b, o, m }: { c: any; b: any; o: any; m?: any }) => (num(c) || num(b) || num(o)) ? <div className="vv"><Cell l={(m && m.low_label_ar) || 'محافظ'} v={c} /><Cell l="الوسط" v={b} t={m && m.midpoint_text_ar} /><Cell l={(m && m.high_label_ar) || 'متفائل'} v={o} /></div> : null;
const Caveat = ({ m }: { m: any }) => <>{m.caveat ? <div className="ours">ملحوظة: {m.caveat}</div> : null}{m.number_caveat && !String(m.caveat || '').includes(m.number_caveat) ? <div className="ours">{m.number_caveat}</div> : null}</>;
export const Card = ({ c }: { c: any }) => <>
  {c.headline_ar ? <div className="ch"><b>{tidy(c.headline_ar)}</b></div> : null}
  {(c.lines_ar || []).map((l: string, i: number) => <div className="cl" key={i}>{fixBookRatio(tidy(l))}</div>)}
  {c.caveat_line_ar ? <div className="ours">{tidy(c.caveat_line_ar)}</div> : null}
  {(c.details_ar || []).length ? <Fold t="تفاصيل أكتر">{(c.details_ar || []).map((l: string, i: number) => <div className="na" key={i}>{tidy(l)}</div>)}</Fold> : null}
</>;
export const Srcs = ({ l }: { l: any }) => Array.isArray(l) && l.length ? <div className="na"><b>المصادر:</b><ul style={{ margin: '2px 0', paddingInlineStart: 18 }}>{l.map((x: any) => <li key={x.url}><a href={x.url} target="_blank" rel="noreferrer">{x.title_ar}</a></li>)}</ul></div> : null;
const rangeOf = (vs: number[]) => vs.length ? (Math.min(...vs) === Math.max(...vs) ? <bdi dir="ltr">{fx(vs[0])}</bdi> : <><bdi dir="ltr">{fx(Math.min(...vs))}</bdi> إلى <bdi dir="ltr">{fx(Math.max(...vs))}</bdi></>) : null;
const fx = (v: number) => '\u2066' + (v >= 1 ? v.toFixed(2) : v.toFixed(3)) + '\u2069';
export const FV6CSS = `
.fv6 .q{margin:10px 0 2px;display:flex;justify-content:space-between;align-items:center;gap:8px;font-size:16px;font-weight:700;color:#9da3ab}
.fv6 .tg{font-size:11.5px;font-weight:400;border:1px solid #454950;color:#8a919c;border-radius:10px;padding:2px 8px;white-space:nowrap}
.fv6 .big{font-size:24px;font-weight:700;color:#fff;margin:2px 0}
.fv6 .vv2{display:flex;gap:8px;margin:4px 0}.fv6 .vv2 div{flex:1;background:#111822;border-radius:10px;text-align:center;padding:6px 2px}.fv6 .vv2 small{display:block;color:#969da6;font-size:11.5px}.fv6 .vv2 b{color:#fff;font-size:22px}
.fv6 .ex{font-size:13px;line-height:1.8;color:#bfc3c9;margin:2px 0 6px}
.fv6 .mm{background:#0b0f12;border:1px solid #1e252f;border-radius:10px;padding:9px;margin:8px 0;font-size:13px;line-height:1.8;color:#dbdde1}
.fv6 .mm h5{margin:0 0 4px;font-size:14px;color:#fff}
.fv6 .vv{display:flex;gap:6px;margin:4px 0}.fv6 .vv div{flex:1;background:#111822;border-radius:8px;text-align:center;padding:4px 2px}
.fv6 .vv small{display:block;color:#969da6;font-size:11px}.fv6 .vv b{color:#fff}
.fv6 .src{color:#aeb3ba}.fv6 .src a{color:#b7bbc2;word-break:break-all}.fv6 .ours{color:#aaafb6}
.fv6 .vv .mid{font-size:11.5px;font-weight:500;line-height:1.6;color:#d5d8dc}.fv6 .ch{margin:6px 0;line-height:1.8;color:#edeef0}.fv6 .cl{color:#d5d8dc;font-size:13px;line-height:1.9;margin:3px 0}
.fv6 .na a,.fv6 .src a{display:inline-block;padding:10px 0}
.fv6 .na{color:#a4a9b1;font-size:12.5px;line-height:1.8;margin:4px 0}
.fv6 .an{border-top:1px dashed #42464d;margin-top:8px;padding-top:6px;font-size:13px;color:#dbdde1}
.fv6 hr{border:0;border-top:1px solid #1e252f;margin:12px 0}
.fv6 .nt{font-size:12px;color:#969da6;line-height:1.7;margin:6px 0}
`;
export const snum = (k: any) => { const x = String(k); return /1$/.test(x) ? '1' : /3$|2$/.test(x) && /سيناريو 2|T3/.test(x) ? '2' : x.replace(/^سيناريو /, ''); };
const A = ({ u }: { u: string }) => <a href={u} target="_blank" rel="noreferrer">{u.replace(/^https?:\/\//, '')}</a>;
const Fold = ({ t, children }: { t: string; children: React.ReactNode }) => <details className="gd-det"><summary>{t}</summary>{children}</details>;

export function SourcedFair({ k }: { k: string }) {
  const [d, setD] = useState<any>(undefined);
  useEffect(() => { let on = true; load().then(x => on && setD(x)); return () => { on = false; }; }, []);
  if (d === undefined) return <p className="gd-sum">بحمّل...</p>;
  const s = d && d.stocks && d.stocks[k];
  if (!s) return <p className="gd-sum">لسه مش موجود: مقدرتش أحمّل بيانات السعر التقريبي والمستهدف دلوقتي. جرب تاني بعد شوية.</p>;
  const a = s.aggregate, ts: any[] = s.targets_experimental || [], an = s.analyst_reference || {};
  const vis = ts.filter(t => num(t.value)), vs: number[] = vis.map(t => t.value), hiddenN = ts.length - vis.length;
  const aOk = !!a && num(a.conservative) && num(a.optimistic);
  const bt = (vis.find(t => t.backtest_line && !/مكتوبة مرة واحدة/.test(t.backtest_line)) || {}).backtest_line;
  // THE DATE IS FORMATTED, NOT SPECIAL-CASED (main, 31 December 2026). This line carried the literal '2026-11-25' with
  // its Arabic rendering beside it, so one record's as_of printed as a date and every other one printed as raw ISO.
  // The record that carries 2026-11-25 is studies_rest/studies_rest/fair_value_sourced_six.json, which this component
  // fetches, so the branch was not dead by data - it was one date's formatting baked into the code. Every as_of now
  // goes through the app's own formatter.
  const day = arD(d.as_of);
  return <div className="gd-fv fv6"><style>{FV6CSS}</style>
    <div className="q"><span>السعر التقريبي</span><span className="tg">تقديري · {day}</span></div>
    {s.price_label_ar ? <p className="ex" style={{ opacity: .85 }}>الأرقام دي محسوبة على سعر {s.price_label_ar}{num(s.price) ? <> (<bdi dir="ltr">{fx(s.price)}</bdi>)</> : null}، مش على سعر اليوم.</p> : null}
    {aOk ? <div className="big"><bdi dir="ltr">{fx(a.conservative)}</bdi> إلى <bdi dir="ltr">{fx(a.optimistic)}</bdi></div> : <div className="big">{a && a.headline_ar ? 'مفيش رقم مجمّع' : 'لسه مش موجود'}</div>}
    <p className="ex">{aOk ? <>سعر تقديري من طرق ليها مرجع مكتوب تحت، عشان تقارنه بالسعر في السوق. {num(a.base) ? <>الوسط <bdi dir="ltr">{fx(a.base)}</bdi>. </> : null}{a.label} ({a.n_methods} طريقة). </> : a && a.headline_ar ? <>{tidy(a.headline_ar)} {tidy(a.have_ar)} </> : <>لسه مش موجود: {(a && a.reason) || 'مفيش تجميع، لأن الطرق الموثوقة أقل من طريقتين.'} الطرق وحالة كل واحدة تحت. </>}سعر الدراسة <bdi dir="ltr">{fx(s.price)}</bdi> ({studyPxText(s.price_note, s.price_label_ar)}).</p>
    {a && a.noncore_warning_ar ? <div className="ours">{a.noncore_warning_ar}</div> : null}
    <Fold t="الطرق والمصادر">
      {s.methods.map((m: any) => <div className="mm" key={m.method_key}>
        <h5>{m.name_ar} <span className="tg">{m.status || m.label}</span></h5>
        <Vals c={m.conservative} b={m.base} o={m.optimistic} m={m} />{m.noncore_warning_ar && !m.card_ar ? <div className="ours">{m.noncore_warning_ar}</div> : null}
        {m.status_reason ? <div className="na"><b>{reasonLine(m.status, m.status_reason)}</b></div> : null}
        {isPeer(m) && !m.peers && (num(m.conservative) || num(m.optimistic)) ? <div className="na">{PEERS}</div> : null}
        {Array.isArray(m.peers) && m.peers.length ? <div className="na">{m.peers_label_ar || 'الشركات المشابهة، والمضاعف بتاعها، وتاريخ سعرها:'}<ul style={{ margin: '2px 0', paddingInlineStart: 18 }}>{m.peers.map((p: any) => <li key={p.code}>{p.name_ar}: <bdi dir="ltr">{p.value}</bdi> · سعر {p.price_as_of}</li>)}</ul></div> : null}
        {m.peers_note ? <div className="na">{m.peers_note}</div> : null}{m.implied_pb ? <div className="na">{m.assumed_multiple_label_ar || 'المضاعف المفترض'}: <bdi dir="ltr">{m.implied_pb}</bdi></div> : null}
        {m.card_ar ? <Card c={m.card_ar} /> : <><div>الحساب: {m.basis}</div>
        <div className="src">المرجع: {m.curriculum_basis}<br /><A u={m.source} /><br /><small>{m.source_status}</small></div>
        <Caveat m={m} /></>}</div>)}
      {s.peers_note ? <div className="na">{s.peers_note}</div> : null}
      {s.circular_peers_note_ar ? <div className="na">{s.circular_peers_note_ar}</div> : null}
      {s.share_basis_note ? <div className="na">{s.share_basis_note}</div> : null}
      {(s.unavailable || []).map((u: any, i: number) => <div className="na" key={i}><b>{u.method_name}:</b> {u.reason}</div>)}
      {aOk ? <div className="na">{a.name_ar}. {a.curriculum_basis}</div> : null}
      <Srcs l={s.sources_detail_ar} />
    </Fold>
    <hr />
    <div className="q"><span>{d.scenarios_heading_ar || 'السيناريوهات (تجريبي)'}</span><span className="tg">تجريبي · {day}</span></div>
    {vis.length ? <div className="vv2">{vis.map((t: any) => <div key={t.key}><small>سيناريو {snum(t.key)}</small><b dir="ltr">{fx(t.value)}</b></div>)}</div> : <div className="big">لسه مش موجود</div>}
    <p className="ex">{vs.length ? 'سيناريوهين بسيطين بنجرب بيهم سعر ممكن يوصله السهم، كل واحد بمدخلاته المكتوبة تحت. تجريبي ومش وعد.' : 'لسه مش موجود: السيناريوهين مخفيين لأنهم مش موثوقين.'}{hiddenN && vis.length === 0 && !s.scenarios_note_ar ? ' ' + String((ts.find((t: any) => t.status_reason) || {}).status_reason || '') : ''}</p>
    {((a && a.noncore_warning_ar) || (s.methods || []).map((m: any) => m.noncore_warning_ar).find(Boolean)) ? <div className="ours">{(a && a.noncore_warning_ar) || (s.methods || []).map((m: any) => m.noncore_warning_ar).find(Boolean)}</div> : null}
    {d.targets_rule_ar ? <p className="nt">{d.targets_rule_ar}</p> : null}
    {bt ? <p className="nt">{bt} <a href="https://github.com/egx-watch-ysawah/egx-app/tree/main/docs/backtest" target="_blank" rel="noreferrer">طريقة إعادة الحساب والملفات</a></p> : null}
    <Fold t="السيناريوهين والمصادر">
      {ts.map((t: any) => <div className="mm" key={t.key}>
        <h5>سيناريو {snum(t.key)}: {num(t.value) ? <bdi dir="ltr">{fx(t.value)}</bdi> : 'غير موثوق'} <span className="tg">{t.status || t.label}</span></h5>
        {t.card_ar ? <>{!num(t.value) && t.status_reason ? <div className="na"><b>{t.status_reason}</b></div> : null}<Card c={t.card_ar} /></> : <>
        <div>{t.name_ar}</div>
        {num(t.value) && t.scenario_ar ? <div className="na">{t.scenario_ar}</div> : null}
        {num(t.value) && t.formula_ar ? <div className="ours"><b>الحساب:</b> <bdi dir="ltr">{t.formula_ar}</bdi></div> : null}
        {num(t.value) && t.growth_note_ar ? <div className="na">{t.growth_note_ar}</div> : null}
        {num(t.value) && t.caveat_ar ? <div className="ours"><b>تحذير:</b> {t.caveat_ar}</div> : null}
        {!num(t.value) && t.status_reason ? <div className="na"><b>{t.status_reason}</b></div> : null}
        <div className="src"><b>من المصدر:</b> {t.part_from_source}<br />{t.source_reference}<br />{t.source_status ? <><small>{t.source_status}</small><br /></> : null}{(t.source_links || []).map((u: string, i: number) => <React.Fragment key={u}>{i ? <br /> : null}<A u={u} /></React.Fragment>)}</div>
        <div className="ours"><b>من عندنا:</b> {t.part_ours}</div>
        <div className="na">{t.basis_status}</div>
        {num(t.value) && t.t2_note ? <div className="na">{t.t2_note}</div> : null}
        {num(t.value) && t.backtest_line && t.backtest_line !== bt && !/مكتوبة مرة واحدة/.test(t.backtest_line) ? <div className="na">{t.backtest_line}</div> : null}</>}</div>)}
      {an.avg != null
        ? <div className="an"><b>{an.label}</b>: متوسط <bdi dir="ltr">{fx(an.avg)}</bdi> (من <bdi dir="ltr">{fx(an.low)}</bdi> إلى <bdi dir="ltr">{fx(an.high)}</bdi>) · {an.n} جهات<br /><small>{an.note}</small>{an.stale ? <><br /><small><b>قديم:</b> مرجع بس، ومش قيمتنا.</small></> : null}{s.analyst_stale_note && !String(an.note || '').includes(s.analyst_stale_note) ? <><br /><small>{s.analyst_stale_note}</small></> : null}<br /><small>{STALE_AN}</small><br /><A u={an.source} /></div>
        : <div className="an"><b>مستهدف جهات تانية، مش قيمتنا:</b> {an.status || 'لسه مش موجود'}. {an.reason}</div>}
    </Fold>
    {d.peer_dates_note_ar ? <p className="nt">{d.peer_dates_note_ar}</p> : null}
    {d.t2_removed_note_ar ? <p className="nt">{d.t2_removed_note_ar}</p> : null}
    <p className="nt">{d.curriculum_note_ar}</p>
    <p className="nt">{d.note_ar}</p>
  </div>;
}


// Scenarios block, shared by the wide-range card. Same rendering as SourcedFair; texts come from the data file.
export function SixScen({ d, s }: { d: any; s: any }) {
  const ts: any[] = s.targets_experimental || [], an = s.analyst_reference || {}, a = s.aggregate;
  const vis = ts.filter(t => num(t.value)), vs: number[] = vis.map(t => t.value), hiddenN = ts.length - vis.length;
  const bt = (vis.find(t => t.backtest_line && !/مكتوبة مرة واحدة/.test(t.backtest_line)) || {}).backtest_line;
  // THE DATE IS FORMATTED, NOT SPECIAL-CASED (main, 31 December 2026). This line carried the literal '2026-11-25' with
  // its Arabic rendering beside it, so one record's as_of printed as a date and every other one printed as raw ISO.
  // The record that carries 2026-11-25 is studies_rest/studies_rest/fair_value_sourced_six.json, which this component
  // fetches, so the branch was not dead by data - it was one date's formatting baked into the code. Every as_of now
  // goes through the app's own formatter.
  const day = arD(d.as_of);
  return <>
    <hr />
    <div className="q"><span>{d.scenarios_heading_ar || 'السيناريوهات (تجريبي)'}</span><span className="tg">تجريبي · {day}</span></div>
    {vis.length ? <div className="vv2">{vis.map((t: any) => <div key={t.key}><small>سيناريو {snum(t.key)}</small><b dir="ltr">{fx(t.value)} <small>جنيه</small></b></div>)}</div> : <div className="big">لسه مش موجود</div>}
    {vs.length ? Array.from(new Set(ts.filter(t => num(t.value) && t.backtest_under_numbers_ar).map(t => String(t.backtest_under_numbers_ar)))).map((x, i) => <p className="nt" key={i}>{x}</p>) : null}
    <p className="ex">{vs.length ? (s.scenarios_intro_ar || d.scenarios_intro_ar || '') : ''}{hiddenN && vis.length === 0 && !s.scenarios_note_ar ? ' ' + String((ts.find((t: any) => t.status_reason) || {}).status_reason || '') : ''}</p>
    {s.scenarios_note_ar ? <p className="nt">{s.scenarios_note_ar}</p> : null}
    {(() => { const nc = (ts.find((t: any) => num(t.value) && t.caveat_ar) || {}).caveat_ar || (a && a.noncore_warning_ar) || (s.methods || []).map((m: any) => m.noncore_warning_ar).find(Boolean); return nc ? <div className="ours">{nc}</div> : null; })()}
    {bt && !vs.length ? null : bt && !ts.some((x: any) => num(x.value) && x.backtest_under_numbers_ar) ? <p className="nt">{bt} <a href="https://github.com/egx-watch-ysawah/egx-app/tree/main/docs/backtest" target="_blank" rel="noreferrer">طريقة إعادة الحساب والملفات</a></p> : null}
    <Fold t="السيناريوهين والمصادر">
      {ts.map((t: any) => <div className="mm" key={t.key}>
        <h5>سيناريو {snum(t.key)}: {num(t.value) ? <bdi dir="ltr">{fx(t.value)}</bdi> : 'غير موثوق'} <span className="tg">{t.status || t.label}</span>{t.section_title_ar ? <span className="tg">{t.section_title_ar}</span> : null}</h5>
        {t.card_ar ? <>{!num(t.value) && t.status_reason ? <div className="na"><b>{t.status_reason}</b></div> : null}<Card c={t.card_ar} /></> : <>
        <div>{t.name_ar}</div>
        {num(t.value) && t.scenario_ar ? <div className="na">{t.scenario_ar}</div> : null}
        {num(t.value) && t.formula_ar ? <div className="ours"><b>الحساب:</b> <bdi dir="ltr">{t.formula_ar}</bdi></div> : null}
        {num(t.value) && t.growth_note_ar ? <div className="na">{t.growth_note_ar}</div> : null}
        {num(t.value) && t.caveat_ar ? <div className="ours"><b>تحذير:</b> {t.caveat_ar}</div> : null}
        {!num(t.value) && t.status_reason ? <div className="na"><b>{t.status_reason}</b></div> : null}
        <div className="src"><b>من المصدر:</b> {t.part_from_source}<br />{t.source_reference}<br />{t.source_status ? <><small>{t.source_status}</small><br /></> : null}{(t.source_links || []).map((u: string, i: number) => <React.Fragment key={u}>{i ? <br /> : null}<A u={u} /></React.Fragment>)}</div>
        <div className="ours"><b>من عندنا:</b> {t.part_ours}</div>
        <div className="na">{t.basis_status}</div>
        {num(t.value) && t.t2_note ? <div className="na">{t.t2_note}</div> : null}
        {num(t.value) && t.backtest_line && t.backtest_line !== bt && !/مكتوبة مرة واحدة/.test(t.backtest_line) ? <div className="na">{t.backtest_line}</div> : null}</>}</div>)}
      {an.avg != null
        ? <div className="an"><b>{an.label}</b>: متوسط <bdi dir="ltr">{fx(an.avg)}</bdi> (من <bdi dir="ltr">{fx(an.low)}</bdi> إلى <bdi dir="ltr">{fx(an.high)}</bdi>) · {an.n} جهات<br /><small>{an.note}</small>{an.stale ? <><br /><small><b>قديم:</b> مرجع بس، ومش قيمتنا.</small></> : null}{s.analyst_stale_note && !String(an.note || '').includes(s.analyst_stale_note) ? <><br /><small>{s.analyst_stale_note}</small></> : null}<br /><small>{STALE_AN}</small><br /><A u={an.source} /></div>
        : <div className="an"><b>مستهدف جهات تانية، مش قيمتنا:</b> {an.status || 'لسه مش موجود'}. {an.reason}</div>}
    </Fold>
  </>;
}

// Financial-tab valuation block for the six holdings. Data-only: studies_rest/studies_rest/financial_tab_wording_six.json is written by the content agent.
let cacheF: Promise<any> | null = null;
const loadF = () => cacheF || (cacheF = fetch('studies_rest/studies_rest/financial_tab_wording_six.json?t=' + Math.floor(Date.now() / 300000), { cache: 'no-store' }).then(r => (r.ok ? r.json() : null)).then(noCodes).catch(() => null));
const rename = (t: string) => String(t || '').replace(/القيمة العادلة/g, 'السعر التقريبي');
export function FinVal6({ k, bony }: { k: string; bony?: boolean }) {
  const [d, setD] = useState<any>(undefined);
  useEffect(() => { let on = true; loadF().then(x => on && setD(x)); return () => { on = false; }; }, []);
  if (d === undefined) return null;
  const s = d && d.stocks && d.stocks[k];
  if (!s) return <div className={bony ? 'bf-value' : 'fin-value'}><span>السعر التقريبي</span><b>لسه مش موجود</b><small>مقدرتش أحمّل النص دلوقتي.</small></div>;
  const an = s.analyst_reference || {};
  const seenBt = new Set<string>(); const once = (x: any) => { const v = String(x || '').trim(); if (!v || /مكتوبة مرة واحدة/.test(v) || seenBt.has(v)) return null; seenBt.add(v); return <div className="na">{tidy(v)}</div>; };
  return <>
    <div className={bony ? 'bf-value' : 'fin-value'}><span>{rename(s.block_title || s.title)}</span><b>{s.badge_ar ? s.badge_ar : s.aggregate_headline_ar ? (/^\s*(مفيش|غير)/.test(s.aggregate_headline_ar) ? 'مفيش رقم مجمّع' : 'تقديري') : (/مفيش نطاق/.test(String(s.summary || '')) ? 'لسه مش موجود' : 'تقديري')}</b><small>{s.aggregate_headline_ar ? <>{tidy(s.aggregate_headline_ar)} {tidy(s.aggregate_have_ar)}</> : <>{rename(s.summary)} {rename(s.small)}</>}</small>{s.profit_change_line ? <small>{s.profit_change_line}</small> : null}</div>
    <div className="fv6"><style>{FV6CSS}</style>
      {s.glossary_ar && Object.keys(s.glossary_ar).length ? <Fold t="معنى الكلمات">{Object.entries(s.glossary_ar).map(([a, b]: any) => <div className="na" key={a}><b>{a}:</b> {String(b)}</div>)}</Fold> : null}
      <Fold t="طرق السعر التقريبي ومصادرها">
        {(s.methods || []).map((m: any, i: number) => <div className="mm" key={i}>
          <h5>{m.label_ar} <span className="tg">{m.status || 'تقديري'}</span></h5>
          <Vals c={(m.values || {}).conservative} b={(m.values || {}).base} o={(m.values || {}).optimistic} m={m} />{m.noncore_warning_ar && !m.card_ar ? <div className="ours">{m.noncore_warning_ar}</div> : null}
          {m.status_reason ? <div className="na"><b>{reasonLine(m.status, m.status_reason)}</b></div> : null}
          {isPeer({ name_ar: m.label_ar }) && !m.peers && !m.card_ar && !m.peers_note && !s.circular_peers_note_ar && (num((m.values || {}).conservative) || num((m.values || {}).optimistic)) ? <div className="na">{PEERS}</div> : null}
          {Array.isArray(m.peers) && m.peers.length ? <div className="na">{m.peers_label_ar || 'الشركات المشابهة، والمضاعف بتاعها، وتاريخ سعرها:'}<ul style={{ margin: '2px 0', paddingInlineStart: 18 }}>{m.peers.map((p: any) => <li key={p.code}>{p.name_ar}: <bdi dir="ltr">{p.value}</bdi> · سعر {p.price_as_of}</li>)}</ul></div> : null}
          {m.peers_note ? once(m.peers_note) : null}{m.implied_pb ? <div className="na">{m.assumed_multiple_label_ar || 'المضاعف المفترض'}: <bdi dir="ltr">{m.implied_pb}</bdi></div> : null}
          {m.card_ar ? <Card c={m.card_ar} /> : <><div>الحساب: {m.how}</div>
          <div className="src">المرجع: {m.curriculum_basis}<br /><A u={m.source} /></div>
          <Caveat m={m} /></>}</div>)}
        <div className="na">{tidy(s.special)}</div>
        {Array.isArray(s.roe_lines_ar) ? s.roe_lines_ar.map((l: string, i: number) => <div className="na" key={'r' + i}>{tidy(l)}</div>) : null}
        {s.segments_reconciliation_ar ? <div className="na">{s.segments_reconciliation_ar}{s.segments_reconciliation_source && !s.sources_detail_ar ? <> <A u={s.segments_reconciliation_source} /></> : null}</div> : null}
        {s.circular_peers_note_ar ? once(s.circular_peers_note_ar) : null}
        {s.statement_sources ? <div className="na">{s.statement_sources.note_ar} {(s.sources_detail_ar ? [] : (s.statement_sources.urls || [])).map((u: string, i: number) => <React.Fragment key={u}><br /><A u={u} /></React.Fragment>)}</div> : null}
        {s.treasury_note ? <div className="na">{s.treasury_note}</div> : null}
        {(s.unavailable || []).map((u: any, i: number) => <div className="na" key={i}>{typeof u === 'string' ? u : (u.method_name || '') + ': ' + (u.reason || '')}</div>)}
        {once(rename(s.method_explainer))}
        <div className="na">{s.assumptions}</div>
        <Srcs l={s.sources_detail_ar} />
      </Fold>
      {d.source_checks_ar && d.source_checks_ar[k] ? <Fold t="مقارنة أرقامنا بمصدر تاني">
        <div className="na">{d.source_checks_ar.note}</div>
        <div className="na"><b>من القوائم:</b> {d.source_checks_ar[k].verified}</div>
        <div className="na"><b>موقع stockanalysis:</b> {d.source_checks_ar[k].stockanalysis}</div>
        <div className="na">{d.source_checks_ar[k].status}</div>
        <div className="na"><a href={d.source_checks_ar[k].statement} target="_blank" rel="noreferrer">افتح القوائم المالية (PDF)</a></div>
      </Fold> : null}
      <Fold t="الأهداف التجريبية وتفاصيلها">
        {s.targets_rule_ar ? <div className="na">{s.targets_rule_ar}</div> : null}
        {(s.targets_experimental || []).map((t: any, i: number) => <div className="mm" key={i}>
          <h5>{t.label_ar}: {num(t.value) ? <bdi dir="ltr">{fx(t.value)}</bdi> : 'غير موثوق'} <span className="tg">{t.status || 'تجريبي'}</span></h5>
          {t.card_ar ? <>{!num(t.value) && t.status_reason ? <div className="na"><b>{t.status_reason}</b></div> : null}<Card c={t.card_ar} />{num(t.value) ? once(t.backtest_line) : null}</> : <>
          {!num(t.value) && t.status_reason ? <div className="na"><b>{t.status_reason}</b></div> : null}
          <div className="src"><b>من المصدر:</b> {t.from_source}<br />{t.source_reference}<br />{t.source_status ? <><small>{t.source_status}</small><br /></> : null}<A u={t.source} /></div>
          {num(t.value) && t.scenario_ar ? <div className="na">{t.scenario_ar}</div> : null}
          {num(t.value) && t.formula_ar ? <div className="ours"><b>الحساب:</b> <bdi dir="ltr">{t.formula_ar}</bdi></div> : null}
          {num(t.value) && t.growth_note_ar ? <div className="na">{t.growth_note_ar}</div> : null}
          {num(t.value) && t.caveat_ar ? <div className="ours"><b>تحذير:</b> {t.caveat_ar}</div> : null}
          <div className="ours"><b>من عندنا:</b> {t.ours}</div>
          <div className="na">{t.note}</div>
          {num(t.value) && t.t2_note ? <div className="na">{t.t2_note}</div> : null}
          {num(t.value) ? once(t.backtest_line) : null}</>}</div>)}
        {an.avg != null
          ? <div className="an"><b>{an.label}</b>: متوسط <bdi dir="ltr">{fx(an.avg)}</bdi> (من <bdi dir="ltr">{fx(an.low)}</bdi> إلى <bdi dir="ltr">{fx(an.high)}</bdi>) · {an.n} جهات<br /><small>{an.note}</small>{an.stale ? <><br /><small><b>قديم:</b> مرجع بس، ومش قيمتنا.</small></> : null}{s.analyst_stale_note && !String(an.note || '').includes(s.analyst_stale_note) ? <><br /><small>{s.analyst_stale_note}</small></> : null}<br /><small>{STALE_AN}</small><br /><A u={an.source} /></div>
          : <div className="an"><b>مستهدف جهات تانية، مش قيمتنا:</b> {an.status || 'لسه مش موجود'}. {an.reason}</div>}
        {once(s.backtest_line)}
        {once(s.backtest_note)}
        {s.sources_detail_ar ? <Srcs l={s.sources_detail_ar} /> : <div className="na">المصادر: {(s.sources || []).map((u: string, i: number) => <React.Fragment key={u}><br /><A u={u} /></React.Fragment>)}</div>}
      </Fold>
    </div>
  </>;
}

export function SummaryWorry({ k }: { k: string }) {
  const [d, setD] = useState<any>(undefined);
  useEffect(() => { let on = true; loadF().then(x => on && setD(x)); return () => { on = false; }; }, []);
  const w = d && d.stocks && d.stocks[k] && d.stocks[k].summary_worry_ar;
  return w ? <p>• {w}</p> : null;
}
