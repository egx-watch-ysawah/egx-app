// The one clock formatter and the one delay sentence, in a leaf module so a component can print them without pulling
// in a page or the data bundle. Cairo HH:MM, and the source's own fifteen minutes plus how long ago we read the file.
export const hm = (iso: string) => { const d = new Date(iso); return isNaN(+d) ? '' : d.toLocaleTimeString('en-GB', { timeZone: 'Africa/Cairo', hour: '2-digit', minute: '2-digit', hour12: false }); };
export const delayLabel = (delayMin: number | null): string => delayMin === null ? 'متأخر 15 دقيقة على الأقل' : 'متأخر حوالي ' + delayMin + ' دقيقة';
// How many minutes ago a stamp is, or null when it cannot be read: the one place this arithmetic lives.
export const ageMin = (iso: string): number | null => { const t = Date.parse(String(iso || '')); return isNaN(t) ? null : (Date.now() - t) / 60000; };
