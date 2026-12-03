// sources.json (66 KB) and notes.json (56 KB) are only needed by these two blocks at the bottom of a stock page,
// so they load in their own chunk after the page paints. Placeholder wording is the app's existing one.
import React, { Suspense } from 'react';
const wrap = (pick: (m: any) => any) => (props: any) => { const C = React.useMemo(() => React.lazy(() => import('./srcs').then(m => ({ default: pick(m) }))), []); return <Suspense fallback={null}><C {...props} /></Suspense>; };
export const NoteCard = wrap((m: any) => m.NoteCard);
export const SourcesBar = wrap((m: any) => m.SourcesBar);
