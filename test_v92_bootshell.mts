// The static boot shell in index.html: something visible before app.js finishes. Run from repo root: tsx test_v92_bootshell.mts
import fs from 'fs';
let bad = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) bad++; };
const H = fs.readFileSync('index.html', 'utf8');
const M = fs.readFileSync('main.tsx', 'utf8');
const bootAt = H.indexOf('<div id="boot"');
const rootAt = H.indexOf('<div id="root"');
t('B1 index.html carries a boot shell, and it sits before #root', bootAt > 0 && rootAt > bootAt, { bootAt, rootAt });
t('B2 the shell is inside <body>', H.indexOf('<body>') < bootAt);
const shell = H.slice(bootAt, H.indexOf('<div id="root"'));
t('B3 the shell needs no extra request: its CSS is inline in the document', /<style>[\s\S]*#boot/.test(H) && H.indexOf('#boot .bt-bar') < rootAt);
const pal = ['#0b0f12', '#111822', '#1e252f', '#25b896'];
t('B4 the shell uses the app palette', pal.every(c => H.includes(c)), pal.filter(c => !H.includes(c)));
t('B5 the light theme gets its own colours', H.includes('[data-theme=light] #boot'));
// every visible word in the shell is a string the app already shows
const texts = (shell.match(/>[^<>]+</g) || []).map(s => s.slice(1, -1).trim()).filter(Boolean);
const allowed = ['أسهمي', 'بحمّل...'];
t('B6 the shell shows only existing wording', texts.every(x => allowed.includes(x)), texts);
t('B7 the shell is replaced, not duplicated: main.tsx removes #boot before it mounts React', /const go = \(\) => \{[\s\S]{0,200}getElementById\('boot'\)[\s\S]{0,200}createRoot\(/.test(M));
t('B8 the shell is still removed when the six-stock hydrate rejects (the same go runs)', /\.then\(go, go\)/.test(M));
// built output keeps it, and the version stamp still lands
const D = fs.existsSync('dist/index.html') ? fs.readFileSync('dist/index.html', 'utf8') : '';
t('B9 dist/index.html carries the shell and the stamped app.js', !D || (D.includes('<div id="boot"') && /src="app\.js\?v=/.test(D) && /href="app\.css\?v=/.test(D)));
// Re-pinned when the bundle was split (step a): the entry is now an ES module, so it is deferred by the browser.
// The boot shell is what covers that gap; this check keeps the entry stamped and type=module.
t('B10 the app script is a stamped type=module entry', !D || /<script type="module" src="app\.js\?v=[^"]+"><\/script>/.test(D), D.match(/<script[^>]*app\.js[^>]*>/));
console.log(bad ? 'FAILED ' + bad : 'ALL PASS');
process.exit(bad ? 1 : 0);
