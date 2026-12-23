// Reviewer-approved wording: #/signals block and the #/spark held line. Run from repo root: tsx test_v77_sigwords.mts
import fs from 'fs';
const W = await import('./sigwords.ts');
let bad = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) bad++; };
// REPINNED 23 December 2026. The line gained its scope when the signals block stopped claiming the whole market: it now
// says it is the six stocks the section follows. Old: «مفيش إشارة اتفعلت على أي سهم بإقفال 30 نوفمبر.» New: «مفيش
// إشارة اتفعلت على أي من الأسهم الستة اللي بيتابعها القسم ده بإقفال 30 نوفمبر.» The 30 November session is unchanged;
// only the scope words are. sigwords.ts is the source, not this suite.
t('W1 no-fire line, exact', W.noFireLine('2026-11-30') === 'مفيش إشارة اتفعلت على أي من الأسهم الستة اللي بيتابعها القسم ده بإقفال 30 نوفمبر.', W.noFireLine('2026-11-30'));
t('W2 no ISO date and no "النهاردة" in the line', !/\d{4}-\d{2}/.test(W.noFireLine('2026-11-30')) && !W.noFireLine('2026-11-30').includes('النهاردة') && !W.noFireLine('').includes('النهاردة'));
t('W3 held line, exact', W.heldEqualLine('2026-11-30') === 'جلسة 30 نوفمبر 2026 لسه ما اتحسبتش في الدفتر، مستنية باقي الأسهم.', W.heldEqualLine('2026-11-30'));
const sg = fs.readFileSync('ui2026/Signals.tsx', 'utf8'), hs = fs.readFileSync('ui2026/HomeSignals.tsx', 'utf8');
t('W4 heading is "إشارات آخر إقفال" and the old heading is gone', sg.includes('<h3 className="sg-h">إشارات آخر إقفال</h3>') && !sg.includes('>إشارات اليوم<'));
t('W5 Signals uses noFireLine, old sentence gone', sg.includes('noFireLine(') && !sg.includes('مفيش إشارة اتفعلت النهاردة'));
t('W6 held line only when the two counts are equal; unequal counts keep the old wording with the numbers', hs.includes('n === m) return heldEqualLine(') && hs.includes("' محتجزة لحد ما بياناتها تكمل'") && hs.includes("' (وصلنا '"));
process.exit(bad ? 1 : 0);
