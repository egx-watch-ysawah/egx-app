#!/usr/bin/env node
// check_why_page.mjs - the page-side half of the explanation coverage gate.
//
// The record-side half (check_why_coverage.py) proves the answers exist. It cannot prove the arrow is drawn: a record
// can carry a perfect `why` and a component can fail to mount the arrow beside the number, and the record-side check
// would still say OK. That is the release gate that covered the pb card lines and nothing else, in a new place. So
// this half opens the built page and asserts, for every number in scripts/why_mounts.json, that the arrow is actually
// there.
//
// THREE STATES, and the third is a refusal, not a pass (main, 28 December 2026):
//   PAGE OK         every mounted number has its arrow on the page.
//   PAGE MISSING    the page loaded and a mounted number has no arrow and no missing marker.
//   PAGE UNREADABLE the page could not be read at all - no navigation, no card, a timeout, or a server that had no
//                   page to give. That is a refusal.
//
// A CHECK THAT READS NO PAGE IS NOT A PASS (main, 29 December 2026). If every code comes back without a page the
// summary says so and the exit code is 3, whatever the reasons were: PAGE_NA over every code passes nothing.
// The reason a page was unreadable is printed with it. On close-build #16 the server had no dist/ behind it at all
// and this harness reported "did not render (156 chars)" 89 times - the 156 chars were python's own 404 page, and the
// line as written sent the reader looking for a rendering fault instead of a missing build.
//
// Needs a server in front of dist/ (the site is a hash router and file:// breaks the relative fetches):
//   python3 -m http.server 8099 --directory dist &
//   node scripts/check_why_page.mjs ADCI [--base http://127.0.0.1:8099]
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const here = path.dirname(fileURLToPath(import.meta.url));
const cfg = JSON.parse(fs.readFileSync(path.join(here, 'why_mounts.json'), 'utf8'));
const mounts = cfg.mounts;
const labels = cfg.labels || {};
const argv = process.argv.slice(2);
const bi = argv.indexOf('--base');
const base = bi >= 0 ? argv[bi + 1] : 'http://127.0.0.1:8099';
const codes = argv.filter((a, i) => !a.startsWith('--') && (bi < 0 || i !== bi + 1));
if (!codes.length) { console.log('usage: check_why_page.mjs CODE [CODE ...] [--base URL]'); process.exit(2); }

const puppeteer = (await import('puppeteer-core')).default;
const browser = await puppeteer.launch({ executablePath: '/usr/bin/google-chrome', headless: 'new', args: ['--no-sandbox', '--disable-gpu'] });
let ok = 0, missing = 0, unreadable = 0, na = 0;
for (const code of codes) {
  const page = await browser.newPage();
  let state = 'PAGE UNREADABLE', why = '';
  try {
    const resp = await page.goto(base + '/#/s/' + code, { waitUntil: 'networkidle2', timeout: 45000 });
    const httpStatus = resp ? resp.status() : 0;
    await new Promise(r => setTimeout(r, 3500));
    const got = await page.evaluate((limbs, labs) => {
      const arrows = Array.from(document.querySelectorAll('[data-arrow]')).map(e => e.getAttribute('data-arrow'));
      const miss = Array.from(document.querySelectorAll('[data-why-missing]')).map(e => e.getAttribute('data-why-missing'));
      const body = String(document.body.textContent || '').length;
      const text = String(document.body.textContent || '');
      // A REFUSAL IS THE OPPOSITE OF A NUMBER (main, 28 December 2026): a limb whose refusal is on the page is not
      // printed, so it is neither missing nor expected, and no arrow belongs there.
      const refused = Array.from(document.querySelectorAll('[data-refused-limb]')).map(e => e.getAttribute('data-refused-limb'));
      const printed = limbs.filter(l => (!labs[l] || text.indexOf(labs[l]) >= 0) && !refused.includes(l));
      return { arrows, miss, body, printed, refused, snip: text.replace(/\s+/g, ' ').trim().slice(0, 120) };
    }, mounts, labels);
    if (httpStatus >= 400) {
      // THE SERVER HAD NO PAGE TO GIVE: say that, and not "did not render", because the two send a reader to
      // different places - one to the build, one to the component.
      why = 'the server served no page: HTTP ' + httpStatus + ' for ' + base + '/';
    } else if (got.body < 500) { why = 'page did not render (' + got.body + ' chars): ' + got.snip; }
    else {
      // A number the page does not print at all cannot be missing its arrow: only a printed number is checked.
      const absent = got.printed.filter(l => !got.arrows.includes(l) && !got.miss.includes(l));
      if (!got.printed.length) { state = 'PAGE N/A'; why = 'prints none of these numbers' + (got.refused.length ? ' (refused: ' + got.refused.join(', ') + ')' : ''); }
      else if (absent.length) { state = 'PAGE MISSING'; why = absent.join(', '); }
      else { state = 'PAGE OK'; why = got.printed.join(', ') + (got.refused.length ? ' (refused, no arrow: ' + got.refused.join(', ') + ')' : ''); }
    }
  } catch (e) { why = String(e && e.message || e).slice(0, 120); }
  if (state === 'PAGE OK') ok++; else if (state === 'PAGE MISSING') missing++; else if (state === 'PAGE N/A') na++; else unreadable++;
  console.log('  ' + state + ' ' + code + ' ' + why);
  await page.close();
}
await browser.close();
console.log('SUMMARY codes=' + codes.length + ' PAGE_OK=' + ok + ' PAGE_MISSING=' + missing + ' PAGE_NA=' + na + ' PAGE_UNREADABLE=' + unreadable);
if (!ok) {
  console.log('REFUSED no page was read: PAGE_OK=0 over ' + codes.length + ' code(s) - ' + unreadable + ' unreadable, ' + na + ' printing none of these numbers, ' + missing + ' missing. A render check that passes with nothing rendered is worse than no check.');
  await browser.close();
  process.exit(3);
}
console.log('SCOPE reads the built page at ' + base + ' and looks only for the arrows this component mounts (' + mounts.join(', ') + '). The answers themselves are checked by check_why_coverage.py.');
process.exit(missing || unreadable ? 1 : 0);
