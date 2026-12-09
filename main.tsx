import React from 'react';
import { createRoot } from 'react-dom/client';
import { FileRouter } from './shim';
import { App } from './App';
import './style.css';
import './polish.css';
import './native.css';
import './ui2.css';
import './live.css';
import './ui3.css';
import './ui4.css';
import './ui5.css';
import './ui6.css';
import './ui7.css';
import './ui8.css';
import './ui9.css';
import './ui10.css';
import './ui11.css';
import './ui12.css';
import './ui13.css';
import './ui2026/ui2026.css';
import './ui2026/colors.css';
import './ui2026/colors-manual.css';
import { Ticker } from './ticker';
import { AppBar } from './appbar';
import { SettingsGear } from './settings';
import { Motion } from './motion';
import { initTheme } from './theme';
initTheme();

import { hydrateSix } from './storehydrate';
import { loadStoreFileX } from './storestock';
import { hashCode } from './page';
// The route's own store file starts here, at boot, in parallel with the app shell: the page then finds it in flight
// (or done) instead of asking for it after two other hops.
try { const c0 = hashCode(); /* #/o/CODE parses as code "O" (the o route prefix): not a store file, so no fetch */ if (c0 && !/^#\/o\//i.test(location.hash)) loadStoreFileX(c0); } catch (e) { /* the page asks for it itself if this throws */ }
const go = () => { const b = document.getElementById('boot'); if (b) b.remove(); createRoot(document.getElementById('root')!).render(<FileRouter><App /><Ticker /><AppBar /><SettingsGear /><Motion /></FileRouter>); };
Promise.race([hydrateSix(), new Promise(r => setTimeout(() => { (window as any).__egxHydrateOff = true; r(0); }, 2500))]).then(go, go); // the six read the store first; data.json when the store is slow or missing
