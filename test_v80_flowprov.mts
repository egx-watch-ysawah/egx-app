import fs from 'fs';
const s = fs.readFileSync(new URL('./ui2026/FlowSignal.tsx', import.meta.url), 'utf8');
let f = 0; const t = (n: string, c: boolean) => { console.log((c ? 'PASS ' : 'FAIL ') + n); if (!c) f++; };
t('F1 prov is strictly volumeFinal === false', s.includes('prov: v.volumeFinal === false'));
t('F2 label only on a fire that is provisional', s.includes('{me.fired && me.prov ? <div className="fx-bn" data-flow-prov="1">الحجم لسه أولي</div> : null}'));
t('F3 wording reused, no new Arabic', (s.match(/الحجم لسه أولي/g) || []).length === 1);
console.log(f ? 'FAILED ' + f : 'ALL PASS'); process.exit(f ? 1 : 0);
