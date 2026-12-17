// Display name for a data source: the upstream vendor name never shows to the user (standing decision: TradingView is the source). Internal ids and links keep the real name.
// The chip shows the source of the bar it sits on, not a blend of the history behind it (main, 17 December):
// a TradingView bar prints «TradingView» (the chip's own s.tv test), an old-feed bar prints a dated historical
// label, and no reader is shown a vendor name they do not recognise. The combined string goes rather than being
// translated: a chip that names two sources is describing a history, and the chip sits on one close.
export const srcAr = (x: any): string => String(x == null ? '' : x)
  .replace(/Starta Markets \+ TradingView/g, 'مصدر تاريخي لحد 26 نوفمبر 2026')
  .replace(/Starta Markets/g, 'مصدر تاريخي لحد 26 نوفمبر 2026')
  .replace(/Starta/g, 'مصدر تاريخي لحد 26 نوفمبر 2026');
