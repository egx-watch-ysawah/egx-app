const V='egx-__V__';
const FILES=['./','index.html','app.js','app.css','manifest.webmanifest','icon-192.png','icon-512.png','store/index.json'];
self.addEventListener('install',e=>{e.waitUntil(caches.open(V).then(c=>Promise.all(FILES.map(f=>fetch(f,{cache:'reload'}).then(r=>r.ok&&c.put(f,r)).catch(()=>{})))).then(()=>self.skipWaiting()))});
self.addEventListener('activate',e=>{e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==V).map(k=>caches.delete(k)))).then(()=>self.clients.claim()))});
// Files the build writes and nothing rewrites between builds: the store bars and store index, the study pages and cards,
// the fair-value files, the list index. The cache name is the build stamp, so a new build is a new cache and none of these
// can go stale inside one build: cache-first, keyed by path because the app asks for some of them with a per-minute ?t=.
// Anything that moves inside a session (live_prices, tv_close_rows, prelim_bars, the signal ledgers, opportunities) is not
// in this list and keeps the network-first path below, so no figure the app calls live is served from here.
// The site is served under a base path (/egx-app/ on Pages, / at a root deployment), so every path test here runs on the
// path inside the deployment: the base comes from this worker's own scope and is never written down.
const basePath=()=>{try{const s=new URL(self.registration.scope).pathname;return s.length>1&&s.endsWith('/')?s.slice(0,-1):(s==='/'?'':s)}catch(e){return ''}};
const inScope=p=>{const b=basePath();return b&&p.indexOf(b+'/')===0?p.slice(b.length):p};
const buildFile=u=>{const p=inScope(u.pathname);return /^\/(store|studies_rest|fairvalue|idx)\//.test(p)||/^\/(company_names|universe|files_index|fundamentals|fundamentals_rest|stock_currency)\.json$/.test(p)};
const isStatic=u=>/\.(js|css|woff2?|png|webmanifest)$/.test(u.pathname)||u.pathname.endsWith('/')||u.pathname.endsWith('index.html')||u.hostname==='fonts.googleapis.com'||u.hostname==='fonts.gstatic.com';
const isData=u=>/\.json$/.test(u.pathname)||u.hostname!==location.hostname;
self.addEventListener('fetch',e=>{const q=e.request;if(q.method!=='GET')return;const u=new URL(q.url);
const fonts=u.hostname==='fonts.googleapis.com'||u.hostname==='fonts.gstatic.com';
if(u.hostname!==location.hostname&&!fonts)return;
if(u.pathname.endsWith('sw.js'))return;
// app.js is the one file that names every chunk: served from cache it can point at chunk files a newer build deleted,
// so it is network-first (a revalidated 304 when unchanged) and only falls back to the cached copy when offline.
if(/\/app\.js$/.test(u.pathname)){
 e.respondWith(fetch(q,{cache:'no-cache'}).then(r=>{const c=r.clone();if(r.ok)caches.open(V).then(x=>x.put(q,c));return r}).catch(()=>caches.match(q,{ignoreSearch:true}).then(r=>r||caches.match('./'))));
 return}
if(buildFile(u)){
 e.respondWith(caches.open(V).then(c=>{const key=u.origin+u.pathname;return c.match(key,{ignoreSearch:true}).then(hit=>{if(hit)return hit;
  return fetch(q,{cache:'no-store'}).then(r=>{if(r&&r.ok){const w=c.put(key,r.clone());try{e.waitUntil(w)}catch(x){}}return r}).catch(()=>Response.error())})}));
 return}
if(isStatic(u)&&!/\.json$/.test(u.pathname)){
 // stale-while-revalidate: serve cache now, refresh in background
 e.respondWith(caches.open(V).then(c=>c.match(q,{ignoreSearch:false}).then(hit=>{
  const net=fetch(q,{cache:'no-store'}).then(r=>{if(r&&(r.ok||r.type==='opaque'))c.put(q,r.clone());return r}).catch(()=>null);
  if(hit){e.waitUntil(net);return hit}
  return net.then(r=>r||c.match('./')||Response.error())})));
 return}
// data (json): network first, cache fallback offline
e.respondWith(fetch(q,{cache:'no-store'}).then(r=>{const c=r.clone();if(r.ok)caches.open(V).then(x=>x.put(q,c));return r}).catch(()=>caches.match(q).then(r=>r||caches.match('./'))))});
