// files_index.json is written at build time and lists the per-stock files that exist (idx, studies, flow_combo, store).
// Used to skip requests that would only 404. If the index is missing, nothing is skipped.
import { fetchT } from '../net';
let P: Promise<any> | null = null;
const idx = (): Promise<any> => P || (P = fetchT('files_index.json?t=' + Date.now()).then(r => (r.ok ? r.json() : null)).catch(() => null).then((j: any) => { if (!j) P = null; return j; }));
export const hasFile = (kind: 'idx' | 'studies' | 'combo' | 'store', code: string): Promise<boolean> => idx().then(j => !j || !Array.isArray(j[kind]) || j[kind].includes(String(code).toUpperCase()));
