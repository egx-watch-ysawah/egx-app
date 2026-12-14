// The small pieces of the stock page's guide that other screens use without the guide body itself.
// Keeping them here lets the 600 KB guide chunk stay out of the first load.
import React, { useState } from 'react';
let guideTab = 't'; let guideOn = false; const guideSubs = new Set<() => void>();
export const setGuide = (t: string, on: boolean) => { guideTab = t; guideOn = on; guideSubs.forEach(f => f()); };
// Page blocks that belong to one tab only. With no tab bar on the page (short history), everything shows.
// The tabs this list holds back print HELD_MSG over the summary and financial tabs, which is a dead end: no cause, no
// date, no path out. It was a hand-kept pilot list that stopped being drained after AMIA and CIEB came off on 5 Dec.
// 13 Dec 2026: ATLC, BTFH and CNFN came off - each has a live page with its own decision summary, and their studies
// carry a market-reviewer PASS. AIH and ASPI stay, because their studies have not passed that review (AIH ready for it,
// ASPI pending) and their statement notes are older than the statements the page now reads; each carries its own
// sentence in HELD_WHY below. A code that has to be withheld from a reader belongs in fairvalue/card_status.json, whose
// held line carries the recorded cause and the file's own date; this list is not that mechanism.
export const HELD = ['AIH', 'ASPI', 'AJWA'];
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
  ASPI: 'تقييم السهم ده مش معروض دلوقتي: الدراسة لسه في المراجعة، والأرقام من إفصاحات سنة 2025 ونصف 2026 مش من القوائم سطر بسطر. قفزة أرباح النصف الأول 2026 (+216.5%) الإفصاح ما بيشرحهاش، وزيادة رأس المال رفعت عدد الأسهم من 2.0 لـ3.9 مليار والأرباح اتحققت على العدد الأقدم، ومجموعة المقارنة مش نسخة طبق الأصل من النشاط. التقييم يرجع لما تنزل قوائم 9 شهور 2026 وتتقرا وتخلص المراجعة على الأرقام دي.',
};
export const heldWhy = (c: string) => HELD_WHY[String(c || '').toUpperCase()] || '';
export function OnTab({ id, children }: { id: string; children: React.ReactNode }) {
  const [, tick] = useState(0);
  React.useEffect(() => { const f = () => tick(x => x + 1); guideSubs.add(f); f(); return () => { guideSubs.delete(f); }; }, []);
  return !guideOn || guideTab === id ? <>{children}</> : null;
}
