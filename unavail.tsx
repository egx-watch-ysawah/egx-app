import { unReason, unShort } from './valuationGuard';
import { heldText, heldCause } from './heldcard';
import { NAMES, NAME_UNRESOLVED } from './canonicalNames';
import React, { useEffect, useMemo, useState } from 'react';
import { Link } from './shim';
import { useUni, UniSub } from './ui2026/Universe';
import { CARD_ON } from './ui2026/DecisionCard';

// "الدراسة غير متوافرة حاليا": stocks with no study yet. Data-only: a name, a code, a status and a short reason.
// No numbers, no valuation, no opinion. Data: studies_rest/studies_rest/unavailable.json ([{code,name_ar,reason_ar,extra?}]).
// ready_names.json maps the published study codes to names; pages/index.json says which studies are live.
export type UnRow = { code: string; name_ar: string; reason_ar: string; extra?: boolean; kind?: string };
type St = { map: Record<string, UnRow>; rows: UnRow[]; ready: string[]; names: Record<string, string>; cards: string[]; slim: Record<string, any>; held: Set<string>; heldWhy: Record<string, string> } | null;
const bust = () => Math.floor(Date.now() / 300000);
const getJ = (u: string): Promise<any> => fetch('studies_rest/studies_rest/' + u + '?t=' + bust(), { cache: 'no-store' }).then(r => (r.ok ? r.json() : null)).catch(() => null);
const getF = (u: string): Promise<any> => fetch('fairvalue/' + u + '?t=' + bust(), { cache: 'no-store' }).then(r => (r.ok ? r.json() : null)).catch(() => null);
// /#/all labels a row with the name the pipeline resolved, and only with that name. A code NAME_UNRESOLVED holds
// back prints its code: withholding is the pipeline's more recent judgement, and a display fallback is not the
// place to overturn it. Do not widen this to company_names.json - that would name the withheld rows.
const pipelineName = (c: string) => (!NAME_UNRESOLVED.has(c) && NAMES[c]) || '';
let cache: Promise<St> | null = null;
const load = (): Promise<St> => cache || (cache = Promise.all([getJ('unavailable.json'), getJ('pages/index.json'), getJ('ready_names.json'), getJ('card_codes.json'), getF('ranges_slim.json'), getF('card_status.json')]).then(([u, ix, nm, cc, sl, cst]) => {
  // unavailable.json is {session, rows} since 23 December 2026 (it was a bare list); both shapes are read so a page never goes empty
  // because a file changed shape underneath it.
  const uRows: any[] = Array.isArray(u) ? u : (u && Array.isArray((u as any).rows) ? (u as any).rows : []);
  const rows: UnRow[] = uRows.filter((r: any) => r && r.code && r.reason_ar);
  const map: Record<string, UnRow> = {}; rows.forEach(r => { map[String(r.code).toUpperCase()] = r; });
  const ready: string[] = ix && Array.isArray(ix.ready) ? ix.ready.map((c: any) => String(c).toUpperCase()) : [];
  const cards: string[] = cc && Array.isArray(cc.codes) ? cc.codes.map((c: any) => String(c).toUpperCase()).filter((c: string) => CARD_ON.has(c)) : [];
  // The list badge reads the card's own state: the slim range file says whether a band is shown, card_status says whether the card is held. Nothing here is a second mapping of the same fact.
  const slim: Record<string, any> = sl && sl.rows && typeof sl.rows === 'object' ? sl.rows : {};
  const held = new Set<string>(Object.keys((cst && cst.rows) || {}).filter(k => cst.rows[k] && cst.rows[k].status === 'withhold').map(k => k.toUpperCase()));
  // The reason each held card carries, from the row's own condition: it is the sentence the page banner prints, and it
  // carries the date the band was withdrawn. A badge must not print the session date instead - a date beside a state
  // word reads as the date of that state (main, 23 December 2026).
  const heldWhy: Record<string, string> = {};
  Object.keys((cst && cst.rows) || {}).forEach(k => {
    const row = cst.rows[k] || {}; const cond = row.condition || {};
    if (row.status === 'withhold' && typeof cond.why_ar === 'string' && cond.why_ar.trim()) heldWhy[k.toUpperCase()] = cond.why_ar.trim();
  });
  // files_index.json used to decide this and it was the wrong file: it lists store rows, not published cards. A card
  // that exists is on its page whether or not a store row gives it a fresh price, so the list no longer asks it.
  return { map, rows, ready, names: nm && typeof nm === 'object' ? nm : {}, cards, slim, held, heldWhy };
}));
export function useUN(): St {
  const [s, setS] = useState<St>(null);
  useEffect(() => { let on = true; load().then(x => { if (on) setS(x); }); return () => { on = false; }; }, []);
  return s;
}
const CSS = '.un-row{align-items:start}.un-note{grid-column:1/-1;margin-top:4px}.un-badge{display:inline-block;padding:2px 10px;border-radius:999px;background:#ffffff14;color:#cbd5e1;font-size:12px;line-height:1.5}.un-wip{border-radius:12px;white-space:normal;max-width:100%;padding:4px 10px;line-height:1.6}.un-all .ix-r:has(.un-wip){height:auto;min-height:92px;overflow:visible}.un-ok{background:#5eead41a;color:#5eead4}.un-why{margin:6px 0 0;font-size:13px;line-height:1.5;color:#b6c2d4;overflow-wrap:anywhere}.un-all{min-width:0}.un-all .ix-r{display:block}.un-top{display:flex;align-items:center;justify-content:space-between;gap:8px;min-width:0}.un-top b{font-size:15px;line-height:1.35;min-width:0;overflow-wrap:anywhere}.un-top small{color:#98a8bf;font-size:12px;flex:none}.un-link{display:block;margin:8px 0;padding:11px 12px;border-radius:14px;background:#10203a;border:1px solid #ffffff12;color:inherit;text-decoration:none}.un-link b{display:block;font-size:15px}.un-link small{color:#98a8bf;font-size:12px}';
if (typeof document !== 'undefined' && !document.getElementById('un-css')) { const el = document.createElement('style'); el.id = 'un-css'; el.textContent = CSS; document.head.appendChild(el); }
// Every row states its category from the data (kind); the specific reason sits under it, and is dropped when it would repeat the label.
export const KIND_LABEL: Record<string, string> = {
  filings: 'مستنيين قوائم من الشركة',
  model: 'مش في نموذج التقييم',
  loss: 'خسارة في الفترة',
  price: 'مستنيين سعر أو تداول',
  unread: 'قوائم لسه ما اتقراتش عندنا',
  shares: 'عدد الأسهم بعد زيادة رأس المال لسه ما اتأكدش',
};
export const unCat = (r?: UnRow | null) => (r && r.kind && KIND_LABEL[r.kind]) || 'لسه مفيش دراسة';
const unNorm = (s: string) => String(s || '').replace(/[\u064B-\u0652]/g, '').replace(/خسران/g, 'خسارة').replace(/\s+/g, ' ').trim();
export const unWhy = (r: UnRow) => { const w = unShort(r.code)?.short ?? unReason(r.code, r.reason_ar); const c = unCat(r); return w && unNorm(w) !== unNorm(c) ? w : ''; };
export const UnNote = ({ r, hideWhy, heldSentence }: { r: UnRow; hideWhy?: boolean; heldSentence?: string }) => <div className="un-note"><span className="un-badge">{unCat(r)}</span>{heldSentence ? <p className="un-why">{heldSentence}</p> : unWhy(r) && !hideWhy ? <p className="un-why">{unWhy(r)}</p> : null}{unShort(r.code) ? <details className="un-more" style={{ fontSize: 12, marginTop: 6 }}><summary>التفاصيل</summary><p className="un-why" style={{ fontSize: 12 }}>{unShort(r.code)!.full}</p></details> : null}</div>;
const normQ = (s: string) => String(s || '').toLowerCase().replace(/[\u064B-\u0652\u0640]/g, '').replace(/[أإآٱ]/g, 'ا').replace(/ى/g, 'ي').replace(/ة/g, 'ه').replace(/\s+/g, ' ').trim();

export function AllStocks() {
  const st = useUN();
  const U = useUni();
  const [q, setQ] = useState('');
  const all = useMemo(() => {
    if (!st) return [];
    if (U && U.ok) {
      // Membership and count come from universe.json; the study files only add names and reasons.
      const rs = new Set(st.ready.map(U.canon)); const m2: Record<string, UnRow> = {};
      st.rows.forEach(r => { const c = U.canon(String(r.code).toUpperCase()); if (!m2[c] || String(r.code).toUpperCase() === c) m2[c] = r; });
      return [...U.s30, ...U.s70, ...U.sO].map(c => { const u = m2[c] || null; return { code: c, name: st.names[c] || (u && u.name_ar) || pipelineName(c) || (/^EGS/i.test(c) ? '' : c), un: rs.has(c) ? null as UnRow | null : u, ok: rs.has(c) }; }).sort((a, b) => a.name.localeCompare(b.name, 'ar'));
    }
    const rs = new Set(st.ready);
    const un = st.rows.filter(r => !rs.has(String(r.code).toUpperCase())).map(r => ({ code: String(r.code).toUpperCase(), name: r.name_ar || pipelineName(String(r.code).toUpperCase()) || r.code, un: r, ok: false }));
    const unc = new Set(un.map(x => x.code));
    const rd = st.ready.filter(c => !unc.has(c)).map(c => ({ code: c, name: st.names[c] || pipelineName(c) || c, un: null as UnRow | null, ok: true }));
    return [...rd, ...un].sort((a, b) => a.name.localeCompare(b.name, 'ar'));
  }, [st, U]);
  // The card's own sentence about the price feed, carried through the slim. A card with no price series says so on its
  // own page; the row has to say it too, or «دراسة متوافرة» is a true statement that lost half of itself (BQDC, HALN,
  // AJWA and the other eight, 11 Dec 2026).
  const feedWhy = (code: string) => String((st.slim[code] || {}).feed_status_ar || '').trim();
  const nq = normQ(q);
  const rows = useMemo(() => (nq ? all.filter(x => (normQ(x.code) + ' ' + normQ(x.name)).includes(nq)) : all), [all, nq]);
  // A stock we have studied never says we have not studied it: the badge is the card's own state.
  // A card that exists is on its page: every code with a pb card renders it, with its own price and date, even when no
  // store row means that price is old. Measured on the live site 10 Dec 2026 for AFDI, BQDC, EGBE, FAITA, HALN, NAHO,
  // AREH and AJWA. files_index.json lists store rows, not published cards, and was the wrong file for this question.
  const cardBadge = (code: string) => {
    const sl0 = st.slim[code];
    if (st.held.has(code)) return <span className="un-badge un-wip">{heldText(st.heldWhy[code] || heldCause(code))}</span>; // same sentence as the page banner
    if (sl0 && sl0.status === 'range') return <span className="un-badge un-ok">دراسة متوافرة</span>;
    return sl0 ? <span className="un-badge">تقييم من غير نطاق</span> : <span className="un-badge">{unCat(null)}</span>;
  };
  if (!st || U === undefined) return <div className="eg-pad"><h2 className="eg-h">كل الأسهم</h2><p className="eg-note">بحمّل القايمة...</p></div>;
  return <div className="eg-pad ix un-all">
    <h2 className="eg-h">كل الأسهم <span className="ix-n" id="un-count">{nq ? '· نتايج البحث (' + rows.length + ')' : U && U.ok ? '(' + U.total + ' سهم)' : ''}</span></h2>
    <UniSub u={U} />
    <p className="eg-note">كل سهم بيفتح على صفحته. اللي مالوش دراسة متوافرة دلوقتي مكتوب جنبه حالته والسبب.</p>
    <label className="ix-search"><svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5" fill="none" stroke="currentColor" strokeWidth="2"/><path d="M15.5 15.5 21 21" stroke="currentColor" strokeWidth="2" strokeLinecap="round"/></svg><input type="search" value={q} onChange={e => setQ(e.target.value)} placeholder="ادخل رمز أو اسم الشركة" aria-label="بحث في كل الأسهم" /></label>
    {rows.length === 0 && <p className="eg-note">مفيش سهم بالاسم ده.</p>}
    {rows.map(x => <Link key={x.code} to={'/s/' + x.code} className="ix-r"><div className="un-top">{x.name && x.name !== x.code ? <b>{x.name}</b> : null}<small dir="ltr">{/^EGS/i.test(x.code) ? '' : x.code}</small></div>{x.un ? <UnNote r={x.un} heldSentence={st.held.has(x.code) ? heldText(st.heldWhy[x.code] || heldCause(x.code) || unWhy(x.un)) : ''} /> : x.ok ? <span className="un-badge un-ok">دراسة متوافرة</span> : cardBadge(x.code)}{feedWhy(x.code) ? <p className="un-why">{feedWhy(x.code)}</p> : null}</Link>)}
  </div>;
}
