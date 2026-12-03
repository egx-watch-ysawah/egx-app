// team.json (416 KB) and study_meta.json (34 KB) are only needed by these blocks, so they load in their own chunk
// after the page paints instead of in the first load. Placeholder wording is the app's existing one.
import React, { Suspense } from 'react';
const M = React.lazy(() => import('./scen'));
const P = () => <p className="eg-note">بحمّل...</p>;
const wrap = (pick: (m: any) => any) => (props: any) => { const C = React.useMemo(() => React.lazy(() => import('./scen').then(m => ({ default: pick(m) }))), []); return <Suspense fallback={<P />}><C {...props} /></Suspense>; };
export const TeamBlock = wrap((m: any) => m.TeamBlock);
export const Glossary = wrap((m: any) => m.Glossary);
export const ScenarioBlock = wrap((m: any) => m.ScenarioBlock);
export const StudyMeta = wrap((m: any) => m.StudyMeta);
void M;
