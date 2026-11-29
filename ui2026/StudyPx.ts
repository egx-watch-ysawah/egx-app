// The price a study was written on is fixed at study time. The data file's note is never printed raw: only a date read from it is shown, in a fixed sentence.
const MON: Record<string, string> = { 'يناير': '01', 'فبراير': '02', 'مارس': '03', 'أبريل': '04', 'ابريل': '04', 'مايو': '05', 'يونيو': '06', 'يوليو': '07', 'أغسطس': '08', 'اغسطس': '08', 'سبتمبر': '09', 'أكتوبر': '10', 'اكتوبر': '10', 'نوفمبر': '11', 'ديسمبر': '12' };
export function studyPxText(...notes: any[]): string {
  for (const n of notes) {
    if (typeof n !== 'string') continue;
    const m = /(?:إغلاق|اغلاق|إقفال|اقفال)\s+(\d{1,2})\s+(يناير|فبراير|مارس|أبريل|ابريل|مايو|يونيو|يوليو|أغسطس|اغسطس|سبتمبر|أكتوبر|اكتوبر|نوفمبر|ديسمبر)\s+\d{4}/.exec(n);
    if (m && MON[m[2]]) return 'سعر إقفال ' + String(+m[1]).padStart(2, '0') + '/' + MON[m[2]] + ' وقت إعداد الدراسة، مش سعر النهارده';
  }
  return 'سعر وقت إعداد الدراسة، مش سعر النهارده';
}
