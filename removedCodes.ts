// 1 Dec 2026: stocks with no trading are removed from the app (30 codes, total 277 to 247; the last five are the USD no-trade rule: SEIGA SAIB NDRL GPPL SPHT). A removed code opens a plain not-found page, never a half page.
// Codes as in the data engineer's list. SIDC and EEPM are the old universe aliases of CID and EEP.
export const REMOVED_CODES = new Set('ALXD ANCC CID DCCC EEP EFAC EGS65101C015 EGS65621C012 EGS65861C014 EGS72L31C011 EGS73M81C012 EGWA ELAB ENPI GEOS HDST KNGC PMSC SINA TOUR YAYT EPPK GROV OCAP MLIC SEIGA SAIB NDRL GPPL SPHT'.split(' '));
const REMOVED_ALIASES = new Set(['SIDC', 'EEPM']);
export const isRemoved = (c: any) => { const u = String(c || '').trim().toUpperCase(); return REMOVED_CODES.has(u) || REMOVED_ALIASES.has(u); };
