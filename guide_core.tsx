// The small pieces of the stock page's guide that other screens use without the guide body itself.
// Keeping them here lets the 600 KB guide chunk stay out of the first load.
import React, { useState } from 'react';
let guideTab = 't'; let guideOn = false; const guideSubs = new Set<() => void>();
export const setGuide = (t: string, on: boolean) => { guideTab = t; guideOn = on; guideSubs.forEach(f => f()); };
// Page blocks that belong to one tab only. With no tab bar on the page (short history), everything shows.
// The tabs this list holds back print HELD_MSG over the summary and financial tabs, which is a dead end: no cause, no
// date, no path out. It was a hand-kept pilot list that stopped being drained after AMIA and CIEB came off on 5 Dec.
// 13 Dec 2026: ATLC, BTFH and CNFN came off - each has a live page with its own decision summary, and their studies
// carry a market-reviewer PASS. AIH stays, because its study has not passed that review and its statement note is older
// than the statements the page now reads; it carries its own sentence in HELD_WHY below.
// 2 Jan 2027: ASPI came off, and by the route a HELD entry should always leave by - it was held for a stated reason (the
// 9M 2026 statements had not been read), that document was read, the record was computed from it (24.7 on a proven
// average base), the page was rebuilt on it (patch 68), and the release is confirmed by a DOM read of the painted card.
// Its HELD_WHY sentence went with it: a held-reason that is no longer true tells a reader a review is pending when it
// finished. A code that has to be withheld from a reader belongs in fairvalue/card_status.json, whose
// held line carries the recorded cause and the file's own date; this list is not that mechanism.
export const HELD = ['AIH', 'AJWA'];
export const HELD_MSG = 'الصفحة دي لسه تحت المراجعة ومش جاهزة للعرض.';
// Why a held page shows no valuation, and what brings it back, in the reader's words. Written from the code's own study
// (review_status, confidence_ar, basis) and its page (dec_ar, missing_ar), never from a template. A held code with no
// sentence here falls back to HELD_MSG, which is the defect this file's list already produced once: do not add a code
// to HELD without writing its sentence.
export const HELD_WHY: Record<string, string> = {
  // AJWA has no store row - store/AJWA.json does not exist - so there is no card for card_status.json to withhold
  // and no second answer is created by holding it here. Released when both sides of the kholasa carry text and the
  // mali tab carries a table like the other pages.
  AJWA: 'الصفحة دي مش جاهزة للعرض دلوقتي: الخلاصة متغطية من جهة واحدة بس، وجدول المالي مش موجود زي باقي الصفحات. الصفحة هترجع لما يبقى في الخلاصة كلام على الجهتين، ويبقى في المالي جدول زي باقي الصفحات.',
  AIH: 'تقييم السهم ده مش معروض دلوقتي: الدراسة لسه ما خلصتش المراجعة، والمراجعة المحدودة لقوائم 9 شهور لحد 30 سبتمبر 2026 متحفظة، لأن مصادقة بنك مصر على أرصدة شركة تابعة ما وصلتش للمراجع. الرصيد المعني 110.6 مليون جنيه، حوالي 68% من حقوق مساهمي الأم، فالقيمة الدفترية اللي النطاق مبني عليها محل شك. التقييم يرجع لما تتأكد الأرصدة دي وتخلص المراجعة.',
};
export const heldWhy = (c: string) => HELD_WHY[String(c || '').toUpperCase()] || '';
export function OnTab({ id, children }: { id: string; children: React.ReactNode }) {
  const [, tick] = useState(0);
  React.useEffect(() => { const f = () => tick(x => x + 1); guideSubs.add(f); f(); return () => { guideSubs.delete(f); }; }, []);
  return !guideOn || guideTab === id ? <>{children}</> : null;
}
