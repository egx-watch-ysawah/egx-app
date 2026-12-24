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
// A BLANK TREE IS NOT A RENDER (main, 24 December 2026). The race below renders when hydration wins OR when 2.5 s pass,
// and on a cold cache the first commit sometimes throws - a component reading a file that has not arrived yet - which
// leaves #root empty for the life of the page. That is a blank app to a first-time reader, and nothing retries it: on
// 24 December the served page was blank on a cold load and full on a warm one, on the SAME JavaScript.
// So the mount is retried a few times with a short backoff while #root still has no content. A retry that fires when
// nothing is wrong costs one re-render; a page that stays blank until the reader reloads costs them the app.
const TREE = <FileRouter><App /><Ticker /><AppBar /><SettingsGear /><Motion /></FileRouter>;
let root: ReturnType<typeof createRoot> | null = null;
// RENDERED MEANS THERE IS TEXT (main, 24 December 2026): an app shell with no characters in it is a blank page to a
// reader, so the retry judges on text, not on the presence of child nodes.
const painted = () => { const host = document.getElementById('root'); return !!host && host.childElementCount > 0 && (host.textContent || '').trim().length > 0; };
const paint = (n: number) => {
  const host = document.getElementById('root');
  if (!host || painted()) return;                            // rendered, or there is nowhere to render: nothing to do
  const b = document.getElementById('boot'); if (b) b.remove();
  if (!root) root = createRoot(host);
  root.render(TREE);
  if (n < 4) setTimeout(() => paint(n + 1), 300 * (n + 1));  // 300, 600, 900, 1200 ms
};
const go = () => paint(0);
Promise.race([hydrateSix(), new Promise(r => setTimeout(() => { (window as any).__egxHydrateOff = true; r(0); }, 2500))]).then(go, go); // the six read the store first; data.json when the store is slow or missing
