import React from 'react';

// ONE DOOR FOR THE ABSENCE ROWS (main, 2 January 2027). A page carries its own `unavailable` list - the valuation model
// that is not shown and why, the free float not yet read, the opinions not yet found - and by tonight it had been
// rendered by two components neither of which mounts on the pages that carry it: V7Card is skipped when the new card is
// on, and ui2026/FinancialTab is a branch guide.tsx only takes for a page with a financial_tab, which is not the branch
// these pages reach. 199 of the 226 pages carry 637 rows and a cold load showed none of them.
//
// So the rows are drawn HERE, once, and both nodes call this. A second copy of the logic is how the next mount change
// hides them again: the fault of 28 December, 31 December and 2 January is always a block built somewhere a mount does
// not go, and the answer is one function called from the component that renders every stock page rather than a third
// place that happens to look right.
//
// Two shapes are read because two exist: an object with item_ar and reason_ar, and a bare string. The reason is printed
// as the data carries it - some rows say a thing EXISTS (CLHO's statements row says the 7 December filing is there and
// the figures above come from it) and a hardcoded "not available" label would contradict them.
export const unavailRows = (p: any): { item: string; reason: string }[] => {
  const src = (p && p.unavailable) || [];
  const out: { item: string; reason: string }[] = [];
  for (const u of src) {
    if (typeof u === 'string') { if (u.trim()) out.push({ item: '', reason: u.trim() }); }
    else if (u && (u.item_ar || u.reason_ar)) out.push({ item: String(u.item_ar || ''), reason: String(u.reason_ar || '') });
  }
  return out;
};

export function UnavailRows({ p }: { p: any }) {
  const rows = unavailRows(p);
  if (!rows.length) return null;
  return <div className="unavail-rows" data-unavail-rows="1">
    <div className="gd-sub"><b>بنود وحالتها</b></div>
    {rows.map((r, i) => <p className="eg-note" key={i} data-unavail-row={i}>{r.item ? <b>{r.item}: </b> : null}{r.reason}</p>)}
  </div>;
}
