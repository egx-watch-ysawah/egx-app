// One reader for the disclosure count. Two places state it on the same page: the line on the technical tab
// and the header of the box on the financial tab. They read this function so they cannot state two numbers.
// The count is the number of disclosures, not the length of the list the box happens to show: the sentence
// the box carries already states it ("16 إفصاح ... تحت آخر 8 إفصاح منهم"), and once the pull writes news_total
// that field wins. Falling back to the sentence keeps today's pages right instead of quoting 8 for a page
// with 16, and the fallback is a fallback: news_total is the field, this parse only covers pages written
// before it existed.
export const discWords = (n: number) => n === 1 ? 'إفصاح واحد' : n === 2 ? 'إفصاحين' : n + ' إفصاحات';
export const newsTotal = (pm: any) => { const t = Number(pm && pm.news_total); if (t > 0) return t; const m = /:\s*([0-9]+)\s*إفصاح/.exec(String((pm && pm.news_disclosure_ar) || '')); if (m) return Number(m[1]); return 0; };
