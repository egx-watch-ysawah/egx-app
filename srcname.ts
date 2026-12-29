// Display name for a data source: the upstream vendor name never shows to the user (standing decision: TradingView is the source). Internal ids and links keep the real name.
// The chip shows the source of the bar it sits on, not a blend of the history behind it (main, 17 December):
// a TradingView bar prints «TradingView» (the chip's own s.tv test), an old-feed bar prints a dated historical
// label, and no reader is shown a vendor name they do not recognise. The combined string goes rather than being
// translated: a chip that names two sources is describing a history, and the chip sits on one close.
export const srcAr = (x: any): string => String(x == null ? '' : x)
  .replace(/Starta Markets \+ TradingView/g, 'مصدر تاريخي لحد 26 نوفمبر 2026')
  .replace(/Starta Markets/g, 'مصدر تاريخي لحد 26 نوفمبر 2026')
  .replace(/Starta/g, 'مصدر تاريخي لحد 26 نوفمبر 2026');

// THE CLOSE AND THE HISTORY ARE TWO FACTS, AND ONE LABEL MUST NOT COVER BOTH (main, 29 December 2026).
// A row whose source is the combined string "Starta Markets + TradingView" carries a TradingView bar appended after the
// old feed's last bar, so its CLOSE is TradingView and the old feed is the HISTORY behind it. The rule above said the
// combined string goes rather than being translated, and the code translated it anyway: on 29 December the IDRE card
// printed «إقفال 28/12 · من TradingView» and, one line down, «الإقفال والتاريخ من مصدر تاريخي لحد 26 نوفمبر 2026» about
// the same close. 95 rows carry the combined string, so the same wrong clause was on 95 pages.
// A close is attributed with srcCloseAr, history coverage with srcHistAr; srcAr keeps its meaning - the label for a bar
// that came from the old feed.
export const isCombined = (x: any): boolean => /Starta Markets \+ TradingView/.test(String(x == null ? '' : x));
export const srcCloseAr = (x: any): string => (isCombined(x) ? 'TradingView' : srcAr(x));
export const srcHistAr = (x: any): string => (isCombined(x) ? 'مصدر تاريخي لحد 26 نوفمبر 2026' : srcAr(x));
