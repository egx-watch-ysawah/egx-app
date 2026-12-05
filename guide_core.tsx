// The small pieces of the stock page's guide that other screens use without the guide body itself.
// Keeping them here lets the 600 KB guide chunk stay out of the first load.
import React, { useState } from 'react';
let guideTab = 't'; let guideOn = false; const guideSubs = new Set<() => void>();
export const setGuide = (t: string, on: boolean) => { guideTab = t; guideOn = on; guideSubs.forEach(f => f()); };
// Page blocks that belong to one tab only. With no tab bar on the page (short history), everything shows.
export const HELD = ['AIH', 'ASPI', 'ATLC', 'BTFH', 'CIEB', 'CNFN']; // AMIA removed locally for the pilot render only
export const HELD_MSG = 'الصفحة دي لسه تحت المراجعة ومش جاهزة للعرض.';
export function OnTab({ id, children }: { id: string; children: React.ReactNode }) {
  const [, tick] = useState(0);
  React.useEffect(() => { const f = () => tick(x => x + 1); guideSubs.add(f); f(); return () => { guideSubs.delete(f); }; }, []);
  return !guideOn || guideTab === id ? <>{children}</> : null;
}
