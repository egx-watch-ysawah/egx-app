// Display name for a data source: the upstream vendor name never shows to the user (standing decision: TradingView is the source). Internal ids and links keep the real name.
export const srcAr = (x: any): string => String(x == null ? '' : x).replace(/Starta Markets/g, 'المصدر اليومي').replace(/Starta/g, 'المصدر اليومي');
