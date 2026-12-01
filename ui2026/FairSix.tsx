import {guarded} from '../valuationGuard';
import {ClosedValuation} from './ClosedValuation';
import { RangeLine } from './RangeCard';
import React from 'react';
import { Link } from 'react-router-dom';
import { DATA } from '../data';
import { FlowSignal } from './FlowSignal';
import { Peers } from './Peers';
import { useLiveQ, useClosedQ, lastCloseDate } from './LivePrice';
import { inSessionNow } from '../feed';
import { useCur, useStatus } from './StockStatus';
// Six-stock page: flow signal + peer comparison. The old fair-value cards are cancelled for these stocks.
export const FAIR6: string[] = ['MASR', 'ORHD', 'HRHO', 'PHAR', 'BONY', 'UNIP', 'COMI', 'ETEL', 'TMGH', 'SWDY', 'EAST', 'TAQA', 'SKPC', 'ABUK', 'ORAS', 'PHDC', 'ADIB', 'FWRY', 'RMDA', 'RAYA', 'ORWE', 'MFPC', 'MCQE', 'LCSW', 'JUFO', 'ISPH', 'ISMA', 'ICFC', 'HDBK', 'ELKA', 'EFIH', 'EFID', 'DSCW', 'ARCC', 'AMOC', 'UEGC', 'MEPA', 'ETRS', 'AMER', 'MCRO', 'ENGC', 'MPRC', 'ATQA', 'POUL', 'MTIE', 'MBSC', 'SCEM', 'EXPA', 'OCDI', 'EGAL', 'CLHO', 'CCAP', 'AIFI', 'ALCN', 'ASCM', 'DAPH', 'EGCH', 'EHDR', 'ELSH', 'EMFD', 'GBCO', 'GPIM', 'HELI', 'IDRE', 'IEEC', 'MPCO', 'NCCW', 'OBRI', 'PRDC', 'SDTI', 'SIPC', 'ZMID', 'AIH', 'AMIA', 'ASPI', 'ATLC', 'BTFH', 'CIEB', 'CNFN', 'CSAG', 'EGTS', 'ISMQ', 'KABO', 'MOED', 'MPCI', 'OFH', 'OIH', 'PRCL', 'SVCE', 'VALU', 'ZEOT', 'ACAMD', 'BIGP', 'BINV', 'ELWA', 'EPPK', 'MBEG', 'MHOT', 'MMAT', 'ODIN', 'SCTS', 'SEIG', 'SPHT', 'TRTO', 'AFMC', 'AMII', 'APSW', 'BIOC', 'DEIN', 'EDFM', 'EGREF', 'GTWL', 'ICLE', 'MOIL', 'MOIN', 'NDRL', 'RUBX', 'SPIN', 'SPMD', 'TALM', 'VERT', 'AALR', 'ACAP', 'ACFR', 'ACTF', 'ADPC', 'ADRI', 'AIDC', 'AJWA', 'ALXD', 'AMES', 'AMPI', 'ANCC', 'BIDI', 'BQDC', 'CFGH', 'CICH', 'CID', 'CPME', 'DCCC', 'DGTZ', 'DOMT', 'ECAP', 'EEP', 'EFAC', 'EGOTH', 'EGS65101C015', 'EGS65621C012', 'EGS65861C014', 'EGS72L31C011', 'EGSA', 'EGWA', 'ELAB', 'ENPI', 'FIRE', 'FTNS', 'GEOS', 'GMCI', 'GPPL', 'GROV', 'GSSC', 'GTEX', 'HDST', 'IRON', 'KNGC', 'MISR', 'MITR', 'MLIC', 'MMHC', 'NAHO', 'NFCI', 'NMIN', 'OCAP', 'PHGC', 'PMSC', 'POCO', 'QNBE', 'RAKT', 'RTVC', 'SIEG', 'SINA', 'TOUR', 'TWSA', 'TYCN', 'UBEE', 'UPMS', 'WCDF', 'WKOL', 'YAYT', 'AIHC', 'EEPM', 'EGS220N1C016', 'EGS73M81C012', 'FCMD', 'HALN', 'SEIGA', 'SIDC', 'AFDI', 'ARAB', 'CANA', 'CEFM', 'CPCI', 'EASB', 'EBSC', 'EGBE', 'ELNA', 'EOSB', 'FAIT', 'GRCA', 'IFAP', 'KWIN', 'MILS', 'MIPH', 'MOSC', 'NEDA', 'NIPH', 'PRMH', 'RKAZ', 'ROTO', 'SAIB', 'SAUD', 'SCFM', 'UEFM'];
const M = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر'];
const arD = (iso: string) => { const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso || ''); return m ? Number(m[3]) + ' ' + M[Number(m[2]) - 1] + ' ' + m[1] : ''; };
const lj = (u: string) => fetch(u + '?t=' + Date.now(), { cache: 'no-store' }).then(r => (r.ok ? r.json() : null)).catch(() => null);
// Price and its session date come only from the pipeline files: flow_signal.json (close + date), else peer_compare.json (price + price_session).
function useHeads() {
  const [h, setH] = React.useState<Record<string, { px: number; dt: string }> | undefined>(undefined);
  React.useEffect(() => { Promise.all([lj('flow_signal.json'), lj('peer_compare.json')]).then(([f, p]) => {
    const o: Record<string, { px: number; dt: string }> = {};
    for (const k of FAIR6) {
      const a = f && f.stocks && f.stocks[k], b = p && p.stocks && p.stocks[k];
      if (a && typeof a.close === 'number' && typeof a.date === 'string') o[k] = { px: a.close, dt: a.date };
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
const Head = ({ k, h }: { k: string; h: any }) => { const q0 = useLiveQ(k), qc = useClosedQ(k); const lq = inSessionNow() ? q0 : qc; const sst = useStatus(k); const blk = !!sst && ['not_trading_yet', 'no_trades_in_data', 'halted', 'temporary_listing_sme'].includes(sst.status); /* no confirmed trading: neither the peer file nor a feed price is shown */ const lv = !blk && lq && !lq.stale && !lq.over ? lq : null; const lat = lv && lv.at ? (() => { const x = new Date(lv.at); return x.toLocaleDateString('en-GB', { timeZone: 'Africa/Cairo', day: '2-digit', month: '2-digit' }) + ' ' + x.toLocaleTimeString('en-GB', { timeZone: 'Africa/Cairo', hour: '2-digit', minute: '2-digit', hour12: false }); })() : ''; const nm = useNames(); const cw = useCur(k).word; const dn = (DATA as any).stocks && (DATA as any).stocks[k] ? (DATA as any).stocks[k].name : ''; return <section className="fs-c" aria-label={k}><header><b>{k}</b><span>{dn || nm[k] || ''}</span></header>
  <p className="fs-dt">{sst && sst.status === 'new_listing' ? (typeof sst.last_close === 'number' && sst.last_close > 0 ? <>{sst.status_ar}</> : <>سهم مدرج جديد. مفيش سعر مؤكد من مصدر بياناتنا، فمش بنعرض سعر ولا إشارة.</>) : blk ? (typeof sst.last_close === 'number' && sst.last_close > 0 && (sst.last_close_as_of || sst.last_traded) ? <>آخر سعر مؤكد: <bdi dir="ltr">{sst.last_close.toFixed(sst.last_close < 1 ? 3 : 2)}</bdi> {cw}، إقفال {arD(String(sst.last_close_as_of || sst.last_traded))}. {sst.status === 'halted' ? 'السهم مش بيتداول دلوقتي.' : 'مفيش تداول مسجّل عندنا.'}</> : <>مفيش سعر مؤكد من مصدر بياناتنا للسهم ده، فمش بنعرض سعر.</>) : lv ? <>{lv.snap ? 'لقطة السعر' : 'السعر'}: <bdi dir="ltr">{lv.price.toFixed(lv.price < 1 ? 3 : 2)}</bdi> {cw}، <bdi dir="ltr">{lat}</bdi>{lv.src === 'TradingView' ? ' (متأخر 15 دقيقة)' : ''}</> : h ? <>{sst ? 'السعر من المصدر' : 'السعر'}: <bdi dir="ltr">{h.px.toFixed(h.px < 1 ? 3 : 2)}</bdi> {cw}، {lastCloseDate && h.dt.slice(0, 10) > lastCloseDate ? 'لقطة' : 'إقفال'} {arD(h.dt)}</> : 'السعر: لسه مش موجود. السهم مش في مصدر الأسعار عندنا، أو مفيش عليه تداول مسجّل.'}</p></section>; };
// Inside the stock page's السعر العادل tab: no duplicate panel, only the way to the new page.
export function FairCard({ code }: { code: string }) {
  if (!FAIR6.includes(code)) return null;
  return <Link to="/fair" className="fs-link"><span><b>تحليل الأسهم دي</b><small>إشارة التجميع ومقارنة بالشركات اللي زيها، للأسهم دي في صفحة واحدة.</small></span><em aria-hidden="true">‹</em></Link>;
}
// Mounted inside the stock page's الفني tab (guide.tsx) for the six: flow signal + peer comparison, each with its own plain unavailable state.
export function FairInline({ code, now, nowDate }: { code: string; now?: number; nowDate?: string }) {
  if(guarded(code))return <ClosedValuation code={code}/>;
  return <div className="sm fs-in"><RangeLine code={code} now={now} nowDate={nowDate} />{FAIR6.includes(code) ? null : <p className="eg-note">المقارنة هنا بالأرقام اللي عندنا بس: لو مفيش شركات شبهه أو مفيش ربح أو قيمة دفترية منشورة، بنكتب السبب تحتها.</p>}<FlowSignal k={code} /><Peers code={code} /></div>;
}
export function FairSix() {
  const h = useHeads();
  return <div className="eg-pad fs"><h1 className="fs-h">تحليل الأسهم دي: إشارة التجميع والمقارنة</h1><span className="fs-tag">تجريبي</span>
    {h === undefined ? null : FAIR6.map(k => <React.Fragment key={k}><Head k={k} h={h[k]} /><FlowSignal k={k} /><Peers code={k} /></React.Fragment>)}
  </div>;
}
export function FairLink() {
  return <Link to="/fair" className="fs-link"><span><b>تحليل الأسهم دي</b><small>إشارة التجميع ومقارنة بالشركات اللي زيها. مش نصيحة.</small></span><em aria-hidden="true">‹</em></Link>;
}
