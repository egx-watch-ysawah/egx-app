import React from 'react';
import { PVN, PAGED, pageOf } from './page';
const LBL: Record<string, string> = { revenue: 'الإيراد', gross: 'مجمل الربح', operating: 'الربح التشغيلي', pretax: 'الربح قبل الضريبة', parent_profit: 'ربح مساهمي الشركة الأم', eps_printed_post_bonus: 'ربح السهم المطبوع (بعد الأسهم المجانية)', eps_printed_pre_bonus: 'ربح السهم المطبوع (قبل الأسهم المجانية)', equity_parent: 'حقوق مساهمي الأم', cash: 'النقدية', operating_cash_flow: 'التدفق النقدي التشغيلي' };
const PER: Record<string, string> = { '9M26': '9 شهور 2026', '9M25': '9 شهور 2025', '30_9_26': '30 سبتمبر 2026', '31_12_25': '31 ديسمبر 2025' };
const fmt = (n: number) => n.toLocaleString('en-US', { maximumFractionDigits: 2 });
export function FinTabBlock({ k }: { k: string }) {
  const p = pageOf(k);
  // A ready page can carry no financial_tab at all: MTIE and QNBE have never had that key, so this block drew nothing
  // and the مالي tab had no line saying why the numbers table was absent. The page's own bills line carries the reason
  // and financial_tab_note_ar carries the date; both are shown when the table itself is missing.
  const noTab = p && !p.financial_tab ? [p.financial_tab_bills_ar, p.financial_tab_note_ar].filter(Boolean) : [];
  const noTabEl = noTab.length ? <>{noTab.map((t: string, i: number) => <p key={i} className={i ? 'gd-sum' : 'gd-foot'}>{t}</p>)}</> : null;
  if (PVN() && PAGED(k) && p && p.fin_items_ar) return p.financial_tab && p.financial_tab_bills_ar ? <p className="gd-foot">{p.financial_tab_bills_ar}</p> : noTabEl;
  if (!(PVN() && PAGED(k) && p && p.financial_tab)) return noTabEl;
  const ft = p.financial_tab;
  return <div className="gd-it mid"><div className="gd-h"><span>أرقام القوائم{ft.unit_ar ? ' (' + ft.unit_ar + ')' : ''}</span></div>
    {Object.keys(LBL).filter(x => ft[x] != null).map(x => { const v = ft[x]; return typeof v === 'string' ? <p key={x}>• {LBL[x]}: {v}</p> : <p key={x}>• {LBL[x]}: {Object.keys(v).map((q, i) => <span key={q}>{i ? ' مقابل ' : ''}<bdi dir="ltr">{fmt(v[q])}</bdi> ({PER[q] || q})</span>)}</p>; })}
    {p.statements_line_date_ar ? <p><small>{p.statements_line_date_ar}</small></p> : null}
    {p.cash_assets_line_ar ? <p>• {p.cash_assets_line_ar}</p> : null}
    {p.financial_tab_bills_ar ? <p>• {p.financial_tab_bills_ar}</p> : null}
  </div>;
}
