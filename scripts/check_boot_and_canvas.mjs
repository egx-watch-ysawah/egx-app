#!/usr/bin/env node
// check_boot_and_canvas.mjs - the two runtime facts two retired node suites could only pretend to assert.
//
// WHY THIS EXISTS (1 January 2027). test_v92_bootshell.mjs asserted "the shell is replaced, not duplicated" with a regex
// over main.tsx: /const go = \(\) => \{[\s\S]{0,200}getElementById\('boot'\)[\s\S]{0,200}createRoot\(/. When the removal
// moved out of that shape the regex kept passing, because it was asserting where a line sat in a file rather than what a
// browser sees. test_v66_runtime.tsx asserted a canvas mounts, and it could not run in the node gate at all:
// MutationObserver does not exist there, so it crashed before its first assertion. Both are runtime facts, and a browser
// is the only place they can be observed. The two files are retired and their correct parts live here.
//
// WHAT IT ASSERTS, on a page the app really served:
//   1. #boot is GONE once React has mounted - the shell is replaced, not left under the app or duplicated beside it;
//   2. the app actually rendered - the body carries text, so "no #boot" cannot pass on a blank page or a 404;
//   3. a chart page mounts at least one canvas.
// States: PAGE OK, PAGE FAILED (a fact is false), PAGE UNREADABLE (nothing to read: no navigation, no server, a timeout).
// An unreadable page is a refusal, never a pass: a check that reads no page has proved nothing.
//
// Needs a server in front of dist/ (the site is a hash router and file:// breaks the relative fetches):
//   python3 -m http.server 8099 --directory dist &
//   node scripts/check_boot_and_canvas.mjs ABUK [--base http://127.0.0.1:8099]
const argv = process.argv.slice(2);
const bi = argv.indexOf('--base');
const base = bi >= 0 ? argv[bi + 1] : 'http://127.0.0.1:8099';
const code = argv.find((a, i) => !a.startsWith('--') && (bi < 0 || i !== bi + 1)) || 'ABUK';

const puppeteer = (await import('puppeteer-core')).default;
const browser = await puppeteer.launch({ executablePath: '/usr/bin/google-chrome', headless: 'new', args: ['--no-sandbox', '--disable-gpu'] });
let rc = 3;
try {
  const page = await browser.newPage();
  const url = base + '/#/s/' + code;
  let resp = null;
  try { resp = await page.goto(url, { waitUntil: 'networkidle2', timeout: 45000 }); } catch (e) { resp = null; }
  const status = resp ? resp.status() : 0;
  await new Promise(r => setTimeout(r, 4000));
  const got = await page.evaluate(() => ({
    boot: !!document.getElementById('boot'),
    bootCount: document.querySelectorAll('#boot').length,
    canvases: document.querySelectorAll('canvas').length,
    text: String(document.body.textContent || '').replace(/\s+/g, ' ').trim().length,
  }));
  if (!status || status >= 400 || got.text < 200) {
    console.log('PAGE UNREADABLE ' + url + ' (http ' + status + ', ' + got.text + ' chars of text): a check that reads no page is not a pass');
    rc = 3;
  } else if (got.boot || got.bootCount > 0) {
    console.log('PAGE FAILED ' + url + ': #boot is still in the DOM after React mounted (' + got.bootCount + ' element(s)); the shell is replaced, not left under the app');
    rc = 1;
  } else if (got.canvases < 1) {
    console.log('PAGE FAILED ' + url + ': the page rendered but mounted no canvas; the chart is the thing this page exists for');
    rc = 1;
  } else {
    console.log('PAGE OK ' + url + ': #boot absent after mount, ' + got.canvases + ' canvas(es) mounted, ' + got.text + ' chars of text');
    rc = 0;
  }
} finally {
  await browser.close();
}
process.exit(rc);
