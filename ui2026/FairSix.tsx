import {guarded} from '../valuationGuard';
import {ClosedValuation} from './ClosedValuation';
import { RangeLine } from './RangeCard';
import React from 'react';
import { DATA } from '../data';
import { FlowSignal } from './FlowSignal';
import { loadStoreIndex } from '../storeindex';
import { ShortCaveat, ShortTag } from './ShortList';
import { Peers } from './Peers';
import { useLiveQ, useClosedQ, lastCloseDate, delayFor, stampLine } from './LivePrice';
import { inSessionNow } from '../feed';
import { useCur, useUnit, useStatus } from './StockStatus';
// Six-stock page: flow signal + peer comparison. The old fair-value cards are cancelled for these stocks.
// ALPHABETICAL, 28 December 2026 (main). The list used to start with the six codes that carry a full analysis page, in
// the order a person had typed them, which is a holdings list whatever the page is called - it is the same disclosure in
// the bundle as it was in the build scripts. The order carries no meaning here: the page renders FAIR6.map, and the rest
// of the code only asks FAIR6.includes(code). Sorting keeps every code and every number and removes the run.
export const FAIR6: string[] = ['AALR', 'ABUK', 'ACAMD', 'ACAP', 'ACFR', 'ACTF', 'ADIB', 'ADPC', 'ADRI', 'AFDI', 'AFMC', 'AIDC', 'AIFI', 'AIH', 'AIHC', 'AJWA', 'ALCN', 'AMER', 'AMES', 'AMIA', 'AMII', 'AMOC', 'AMPI', 'APSW', 'ARAB', 'ARCC', 'ASCM', 'ASPI', 'ATLC', 'ATQA', 'BIDI', 'BIGP', 'BINV', 'BIOC', 'BONY', 'BQDC', 'BTFH', 'CANA', 'CCAP', 'CEFM', 'CFGH', 'CICH', 'CIEB', 'CLHO', 'CNFN', 'COMI', 'CPCI', 'CPME', 'CSAG', 'DAPH', 'DEIN', 'DGTZ', 'DOMT', 'DSCW', 'EASB', 'EAST', 'EBSC', 'ECAP', 'EDFM', 'EEPM', 'EFID', 'EFIH', 'EGAL', 'EGBE', 'EGCH', 'EGOTH', 'EGREF', 'EGS220N1C016', 'EGSA', 'EGTS', 'EHDR', 'ELKA', 'ELNA', 'ELSH', 'ELWA', 'EMFD', 'ENGC', 'EOSB', 'ETEL', 'ETRS', 'EXPA', 'FAIT', 'FCMD', 'FIRE', 'FTNS', 'FWRY', 'GBCO', 'GMCI', 'GPIM', 'GRCA', 'GSSC', 'GTEX', 'GTWL', 'HALN', 'HDBK', 'HELI', 'HRHO', 'ICFC', 'ICLE', 'IDRE', 'IEEC', 'IFAP', 'IRON', 'ISMA', 'ISMQ', 'ISPH', 'JUFO', 'KABO', 'KWIN', 'LCSW', 'MASR', 'MBEG', 'MBSC', 'MCQE', 'MCRO', 'MEPA', 'MFPC', 'MHOT', 'MILS', 'MIPH', 'MISR', 'MITR', 'MMAT', 'MMHC', 'MOED', 'MOIL', 'MOIN', 'MOSC', 'MPCI', 'MPCO', 'MPRC', 'MTIE', 'NAHO', 'NCCW', 'NEDA', 'NFCI', 'NIPH', 'NMIN', 'OBRI', 'OCDI', 'ODIN', 'OFH', 'OIH', 'ORAS', 'ORHD', 'ORWE', 'PHAR', 'PHDC', 'PHGC', 'POCO', 'POUL', 'PRCL', 'PRDC', 'PRMH', 'QNBE', 'RAKT', 'RAYA', 'RKAZ', 'RMDA', 'ROTO', 'RTVC', 'RUBX', 'SAUD', 'SCEM', 'SCFM', 'SCTS', 'SDTI', 'SEIG', 'SIDC', 'SIEG', 'SIPC', 'SKPC', 'SPIN', 'SPMD', 'SVCE', 'SWDY', 'TALM', 'TAQA', 'TMGH', 'TRTO', 'TWSA', 'TYCN', 'UBEE', 'UEFM', 'UEGC', 'UNIP', 'UPMS', 'VALU', 'VERT', 'WCDF', 'WKOL', 'ZEOT', 'ZMID'];
const M = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر'];
const arD = (iso: string) => { const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso || ''); return m ? Number(m[3]) + ' ' + M[Number(m[2]) - 1] + ' ' + m[1] : ''; };
const lj = (u: string) => fetch(u + '?t=' + Date.now(), { cache: 'no-store' }).then(r => (r.ok ? r.json() : null)).catch(() => null);
// Price and its session date come only from the pipeline files: flow_signal.json (close + date), else peer_compare.json (price + price_session).
function useHeads() {
  const [h, setH] = React.useState<Record<string, { px: number; dt: string }> | undefined>(undefined);
  // store/index.json comes from the shared minute memo, not from lj(): lj appends Date.now(), which is a new request per
// mount and defeats the bucket the loader keeps (main, 26 December 2026).
  React.useEffect(() => { Promise.all([lj('flow_signal.json'), lj('peer_compare.json'), loadStoreIndex()]).then(([f, p, st]) => {
    const sr = (st && st.rows) || {};
    const o: Record<string, { px: number; dt: string }> = {};
    for (const k of FAIR6) {
      const a = f && f.stocks && f.stocks[k], b = p && p.stocks && p.stocks[k], s0 = sr[k];
      if (s0 && typeof s0.close === 'number' && typeof (s0.date || s0.as_of) === 'string') o[k] = { px: s0.close, dt: String(s0.date || s0.as_of) };
      else if (a && typeof a.close === 'number' && typeof a.date === 'string') o[k] = { px: a.close, dt: a.date };
      else if (b && typeof b.price === 'number' && typeof b.price_session === 'string') o[k] = { px: b.price, dt: b.price_session };
      else if (b && typeof b.price === 'number' && p && typeof p.price_session === 'string') o[k] = { px: b.price, dt: p.price_session };
    }
    setH(o); }); }, []);
  return h;
}
// Company names: DATA.stocks holds the original six; the others come from idx/index.json rows (the repo's own list names).
let NP: Promise<Record<string, string>> | null = null;
const loadNames = () => NP || (NP = lj('idx/index.json').then((j: any) => { const o: Record<string, string> = {}; if (j && Array.isArray(j.rows)) for (const r of j.rows) if (r && typeof r.code === 'string' && typeof r.name === 'string') o[r.code] = r.name; return o; }));
function useNames() { const [n, setN] = React.useState<Record<string, string>>({}); React.useEffect(() => { let on = true; loadNames().then(x => on && setN(x)); return () => { on = false; }; }, []); return n; }
const Head = ({ k, h }: { k: string; h: any }) => { const q0 = useLiveQ(k), qc = useClosedQ(k); const lq = inSessionNow() ? q0 : qc; const sst = useStatus(k); const blk = !!sst && ['not_trading_yet', 'no_trades_in_data', 'halted', 'temporary_listing_sme'].includes(sst.status); /* no confirmed trading: neither the peer file nor a feed price is shown */ const lv = !blk && lq && !lq.stale && !lq.over ? lq : null; const lat = lv && lv.at ? (() => { const x = new Date(lv.at); return x.toLocaleDateString('en-GB', { timeZone: 'Africa/Cairo', day: '2-digit', month: '2-digit' }) + ' ' + x.toLocaleTimeString('en-GB', { timeZone: 'Africa/Cairo', hour: '2-digit', minute: '2-digit', hour12: false }); })() : ''; const nm = useNames(); const cw = useUnit(k).word; const dn = (DATA as any).stocks && (DATA as any).stocks[k] ? (DATA as any).stocks[k].name : ''; return <section className="fs-c" aria-label={k}><header><b>{k}</b><span>{dn || nm[k] || ''}</span><ShortTag k={k} /></header>
  <p className="fs-dt">{sst && sst.status === 'new_listing' ? (typeof sst.last_close === 'number' && sst.last_close > 0 ? <>{sst.status_ar}</> : <>سهم مدرج جديد. مفيش سعر مؤكد من مصدر بياناتنا، فمش بنعرض سعر ولا إشارة.</>) : blk ? (typeof sst.last_close === 'number' && sst.last_close > 0 && (sst.last_close_as_of || sst.last_traded) ? <>آخر سعر مؤكد: <bdi dir="ltr">{sst.last_close.toFixed(sst.last_close < 1 ? 3 : 2)}</bdi> {cw}، إقفال {arD(String(sst.last_close_as_of || sst.last_traded))}. {sst.status === 'halted' ? 'السهم مش بيتداول دلوقتي.' : 'مفيش تداول مسجّل عندنا.'}</> : <>مفيش سعر مؤكد من مصدر بياناتنا للسهم ده، فمش بنعرض سعر.</>) : lv ? <>{lv.snap ? 'لقطة السعر' : 'السعر'}: <bdi dir="ltr">{lv.price.toFixed(lv.price < 1 ? 3 : 2)}</bdi> {cw}، <bdi dir="ltr">{lat}</bdi>{lv.src === 'TradingView' ? ' (' + stampLine(lv.ut ? new Date(lv.ut * 1000).toISOString() : '', lv.at, lv.stu) + ')' : ''}</> : h ? <>{sst ? 'السعر من المصدر' : 'السعر'}: <bdi dir="ltr">{h.px.toFixed(h.px < 1 ? 3 : 2)}</bdi> {cw}، {lastCloseDate && h.dt.slice(0, 10) > lastCloseDate ? 'لقطة' : 'إقفال'} {arD(h.dt)}</> : 'السعر: لسه مش موجود. السهم مش في مصدر الأسعار عندنا، أو مفيش عليه تداول مسجّل.'}</p></section>; };
// The fair tab (تجميع ومقارنة) on every stock page: the range line, the flow signal and the peer comparison, each with its own plain unavailable state. This has been the tab's only renderer since 28 November (b706d5e9); the guide.tsx chain that also named fairCard, WideFair and the passed-down fairNode sat after this branch and could not run, and was removed on 13 December.
export function FairInline({ code, now, nowDate }: { code: string; now?: number; nowDate?: string }) {
  if(guarded(code))return <ClosedValuation code={code}/>;
  return <div className="sm fs-in"><RangeLine code={code} now={now} nowDate={nowDate} />{FAIR6.includes(code) ? null : <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 6, margin: '2px 0 4px' }}>
      <span style={{ padding: '4px 10px', borderRadius: 999, border: '1px dashed #4b5563', color: '#b4bac4', fontSize: 12 }}>المقارنة بأرقامنا بس</span>
      <span style={{ padding: '4px 10px', borderRadius: 10, background: '#0b0f12', color: '#edeef0', fontSize: 12 }}>السبب مكتوب تحت كل رقم</span>
      <details className="sm-tip sm-tipd"><summary>إزاي تستفيد</summary><div style={{ display: 'grid', gap: 6, fontSize: 12.5, lineHeight: 1.7, color: '#b4bac4', padding: '4px 0 2px' }}>
        <span><b style={{ color: '#25b896', display: 'inline-block', minWidth: 66 }}>معناها</b>بنقارن بأرقام إحنا حسبناها، مش بأرقام جهات تانية</span>
        <span><b style={{ color: '#25b896', display: 'inline-block', minWidth: 66 }}>بتأثر على</b>لو مفيش شركة شبهه أو مفيش رقم منشور، مفيش مقارنة أصلاً</span>
        <span><b style={{ color: '#25b896', display: 'inline-block', minWidth: 66 }}>مقارنة بـ</b>أرقام الشركة نفسها من القوائم المنشورة</span>
        <span style={{ color: '#a5aab2' }}>المقارنة هنا بالأرقام اللي عندنا بس: لو مفيش شركات شبهه أو مفيش ربح أو قيمة دفترية منشورة، بنكتب السبب تحتها.</span>
      </div></details>
    </div>}<FlowSignal k={code} /><Peers code={code} /></div>;
}
export function FairSix() {
  const h = useHeads();
  return <div className="eg-pad fs"><h1 className="fs-h">تحليل الأسهم دي: إشارة التجميع والمقارنة</h1><span className="fs-tag">تجريبي</span>
    <ShortCaveat />
    {h === undefined ? null : FAIR6.map(k => <React.Fragment key={k}><Head k={k} h={h[k]} /><FlowSignal k={k} /><Peers code={k} /></React.Fragment>)}
  </div>;
}
