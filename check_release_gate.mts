// Release gate: before a code is released, its card must carry no catalogued ratio that is stale at the store close (R1),
// and (R2) every sentence that prints a multiple must also print the price it was computed at. Run from the repo root:
//   npx tsx check_release_gate.mts ARAB DGTZ ...      exit 1 if any code fails, quoting the sentence.
// Every code that enters leaves with one explicit verdict - PASS, STALE, UNREAD, NOPRICE or NOCARD - and the run fails
// if the verdicts do not add up to the codes entered. A code that leaves without a verdict is the fault this gate is
// meant to catch: WKOL printed «15.4 مرة» where the close gives 15.3 and the gate said PASS, because a sentence the
// catalogue cannot parse produced no figures and no figures was read as no problem.
import fs from 'fs';
(globalThis as any).window = {};
const M: any = await import('./multiples.ts');
const J = (p: string) => JSON.parse(fs.readFileSync(p, 'utf8'));
const si = J('store/index.json').rows, inp = J('fairvalue/ui_inputs.json').rows;
const codes = process.argv.slice(2).filter(a => !a.startsWith('--'));
// A sentence that prints a ratio about this card must be read, or it is UNREAD. The words are the cards' own: the
// possessive forms («ربح السهم», «قيمته الدفترية») are what the sentences use, and «السعر بيساوي/يعني حوالي» prints a
// price without a digit after «السعر». A peer comparison prints other companies' multiples and is not a claim about
// this card's number, so it is out of the claim set by name rather than by luck.
const RATIO_NUM = /\d+(?:\.\d+)?\s*مرة/;
const CLAIM = /القيمة الدفترية|قيمته الدفترية|قيمتها الدفترية|قيمتهم الدفترية|الدفترية للسهم|على الدفترية|ربح السنة|ربح السهم|ربح سهم|الأرباح|مكرر ربحية|مكرر الربحية/;
// A ratio sentence carries BOTH a multiple and an operand of this card's own. The operand is the price printed OR
// the base printed, and that is deliberate (main ratified it, 28 Dec 2026): requiring the price literally would let
// WKOL pass in silence, because its sentence prints its base («وربح السهم 10.37 جنيه») and names the price as a word
// without a figure («والسعر بيساوي حوالي 15.3 مرة»). Do not narrow this back to the price alone: a rule that turns a
// silent pass into a silent pass to satisfy its own wording is not a rule.
// per-share base. HBCO's coverage sentence prints 8.9, 13.7 and 20.0 with neither, so it is not a ratio sentence
// about this card at all. WKOL's sentence prints its base («وربح السهم 10.37 جنيه») and its price only as a word
// («والسعر بيساوي حوالي 15.3 مرة»), so the operand test has to accept the printed base or WKOL goes back to passing
// in silence, which is the fault this gate exists for.
const OPERAND = /السعر\s+\d|إقفال\s+\d|جنيه للسهم|السهم\s+\d+(?:\.\d+)?\s*جنيه|ربح السهم\s+\d|ربح سهم\s+\d|الدفترية\s+\d/;
// A MULTIPLE BELONGS TO THIS CARD ONLY WHEN ITS OPERAND IS THIS CARD'S. ABUK was failed on «المقارنة بمجموعة النشاط
// في بيانات السوق … المالية والصناعية المصرية 4.60 مرة القيمة الدفترية»: the sentence is right, 4.60 is another
// company's multiple, and the gate read it as ABUK's and reported STALE against ABUK's own 3.3 - a false accusation,
// which is worse than a miss because it names a card that is correct. The same fault appeared this morning in the
// page parser and will appear in the next tool that reads sentences: a figure in a sentence is not a figure about the
// subject until something in the sentence says it is. So a sentence that names a peer set, the market or another
// company's list, and prints no price of this card's own, is not a claim about this card and is left out entirely -
// not failed, not counted as unread, not counted as NOPRICE.
// The marker is where THIS CARD'S CLAIM ENDS, not where the sentence ends: NIPH prints its own multiple and then the
// peers' in one sentence («السوق بيدفع 62 مرة الربح مقابل 9.5 إلى 20.6 مرة عند 6 شركات أدوية شبهها»), so the prefix
// up to the marker is checked and everything after it belongs to somebody else. CPME, NAHO and OFH print only peers
// («الشركات القابضة اللي بنقارن بيها بتتداول بين 1.04 و1.42 مرة») and have no prefix figure at all, which is the
// correct reading of those sentences rather than a pass.
const PEER_MARK = /مقابل|بتتداول بين|بنقارن بيها|شركات أدوية شبهها|غير النزهة|غير السهم نفسه|بيانات السوق|الشركات المقارنة|مجموعة النشاط|مقارنة بمجموعة|عند \d+ شركات|الأقران|شركات\s*:/;
const OWN_PRICE = /السعر\s+\d|إقفال\s+\d/;
// A SENTENCE MAY NAME A BASE OF ITS OWN, and that base wins for that sentence. DAPH prints «حالة القيمة الدفترية 27.59
// جنيه (المصدر المتأخر): السعر يبقى حوالي 3.27 مرة الدفترية» - a sensitivity case on a second book - and the gate
// compared it against the record's 24.0 and reported «where the close gives 3.24», a third base that appears nowhere on
// the card. A check that invents a base reports a wrong number with the authority of a check, so the sentence's own
// named book is used when it has one. It only overrides a figure that is already a book multiple, never a P/E.
const BOOK_NAMED = /(?:القيمة\s+)?الدفترية\s*(?:للسهم\s*)?(?:حالة\s*)?\(?\s*(\d+(?:\.\d+)?)/;
const HOLD = process.argv.includes('--hold');
let bad = 0;
let populationBad = 0;  // tool faults only: a verdict that never left the loop. Under --hold this is the only thing that exits non-zero.
const reasons: Record<string, string[]> = {};
const tally: Record<string, number> = { PASS: 0, STALE: 0, UNREAD: 0, NOPRICE: 0, NOCARD: 0 };
let entered = 0;
let whatIfSeen = 0, whatIfChecked = 0;
const waSents: Record<string, string[]> = {};
for (const code of codes) {
  entered++;
  const f = 'studies_rest/studies_rest/pb/' + code + '.json';
  if (!fs.existsSync(f)) { tally.NOCARD++; console.log('NOCARD ' + code + ' no card'); continue; }
  const stored = J(f); const sr = si[code]; const row = inp[code];
  const close = sr && sr.close;
  // the card a reader gets: repriced where the code is piloted, the stored file everywhere else
  const m = M.multipleOf(row, sr);
  let pb = stored;
  if (m && (M.MULT_PILOT as string[]).includes(code)) { try { pb = M.repricePb(stored, m, row && row.bvps_base != null ? row.bvps_base : null).card; } catch (e) {} }
  const bases = { eps: row && row.eps_base != null ? row.eps_base : null, bvps: row && row.bvps_base != null ? row.bvps_base : null };
  let stale = 0, noPrice = 0, unread = 0;
  reasons[code] = [];
  waSents[code] = [];
  if (!(close > 0)) { noPrice++; const why = 'no store close, so no multiple on this card can be checked'; reasons[code].push('NOPRICE ' + why); console.log('  NOPRICE ' + code + ' ' + why); }
  const cardText = [String(pb.headline_ar || ''), ...(pb.lines_ar || [])].join(' ');
  for (const t of [String(pb.headline_ar || ''), ...(pb.lines_ar || [])]) {
    for (const raw of String(t).split(/(?<=\.)\s+/)) {
      let s = raw;
      if (/^\s*لو\s/.test(s)) waSents[code].push(s);
      const mark = PEER_MARK.exec(s);
      if (mark && !OWN_PRICE.test(s.slice(0, mark.index))) s = s.slice(0, mark.index);  // the rest is somebody else's claim
      let figs: any[] = []; try { figs = M.ratioFigures(s, bases); } catch (e) {}
      if (!figs.length) {
        // R3, widened: a sentence that prints a ratio about this card and yields no figure is unread, not clean.
        if (RATIO_NUM.test(s) && CLAIM.test(s) && OPERAND.test(s)) { unread++; reasons[code].push('UNREAD ' + s.slice(0, 200)); console.log('  UNREAD ' + code + ' prints a ratio the catalogue cannot parse: ' + s.slice(0, 115)); }
        continue;
      }
      if (!/السعر\s+\d|إقفال\s+\d/.test(s)) { noPrice++; reasons[code].push('NOPRICE ' + s.slice(0, 200)); console.log('  NOPRICE ' + code + ' prints a multiple without the price: ' + s.slice(0, 120)); }
      // One checkable multiple per sentence: the one computed at the price the sentence prints. MEPA prints «السعر
      // 1.32 يعني 3.77 على القيمة الدفترية، والسهم ما تداولش تحت 3.46 … في آخر 250 جلسة» - the second ratio belongs to
      // the 250-session low (1.21), not to this close, and checking it against the close reported a wrong multiple on a
      // card that was right. A second ratio in the same sentence refers to a price the sentence does not attribute.
      const nb = BOOK_NAMED.exec(s);
      let checkedOne = false;
      for (const g of figs) {
        if (checkedOne) break;
        if (!(g.val > 0) || !(g.base > 0) || !(close > 0)) continue;
        let base = g.base;
        if (nb && bases.bvps && Math.abs(g.base - bases.bvps) < 1e-9) base = +nb[1];
        const dec = (String(g.val).split('.')[1] || '').length;
        const exp = +(close / base).toFixed(dec);
        checkedOne = true;
        if (exp !== +g.val) { stale++; reasons[code].push('STALE prints ' + g.val + ' where the close gives ' + exp + ': ' + s.slice(0, 200)); console.log('  STALE ' + code + ' prints ' + g.val + ' where the close gives ' + exp + ': ' + s.slice(0, 120)); }
      }
    }
  }
  // A WHAT-IF MUST SHARE EVERY INPUT WITH ITS BASE CASE EXCEPT THE ONE IT VARIES, and the sentence must name that
  // one. DAPH printed a sensitivity on a second book whose range implied multiples 1.4201 and 1.8851 while the base
  // case stated 1.37 and 1.783 - the sentence answered a different question from the one it asked, and every check
  // passed it because both numbers were plausible. So a what-if that prints a range is recomputed from the base
  // case's own stated multiples and the book the what-if names.
  for (const WA of (waSents[code] || [])) {
    whatIfSeen++;
    const wb = BOOK_NAMED.exec(WA);
    const wr = /النطاق\s*(\d+(?:\.\d+)?)\s*لـ\s*(\d+(?:\.\d+)?)/.exec(WA);
    if (wb && wr) {
      const base = cardText.match(/من\s*(\d+(?:\.\d+)?)\s*مرة[^.]{0,40}?لـ\s*(\d+(?:\.\d+)?)\s*مرة/);
      if (base) {
        whatIfChecked++;
        const lo = +( +base[1] * +wb[1]).toFixed(2), hi = +( +base[2] * +wb[1]).toFixed(2);
        const okLo = Math.abs(lo - +wr[1]) <= 0.02, okHi = Math.abs(hi - +wr[2]) <= 0.02;
        if (!okLo || !okHi) { stale++; reasons[code].push('STALE what-if range ' + wr[1] + '-' + wr[2] + ' but the base multiples give ' + lo + '-' + hi + ': ' + WA.slice(0, 200)); console.log('  STALE ' + code + ' what-if range ' + wr[1] + '-' + wr[2] + ' where the base multiples give ' + lo + '-' + hi); }
      }
    }
  }
  const verdict = stale ? 'STALE' : unread ? 'UNREAD' : noPrice ? 'NOPRICE' : 'PASS';
  tally[verdict]++;
  if (verdict !== 'PASS') bad++;
  console.log(verdict + ' ' + code + ' stale=' + stale + ' noPrice=' + noPrice + ' unread=' + unread);
}
const sum = tally.PASS + tally.STALE + tally.UNREAD + tally.NOPRICE + tally.NOCARD;
if (sum !== entered) { console.log('FAIL population: ' + entered + ' codes entered, ' + sum + ' left with a verdict'); bad++; populationBad++; }
// --hold: a held code is a code that does not enter the release set, not a reason to stop the market publishing. The
// verdict and the sentence that produced it are written where card_status can carry them, and the run fails only when
// the population itself is broken, because that is the tool being wrong rather than a card.
// THE EXIT CODE BELOW IS WHAT MAKES THAT TRUE (31 December 2026). Until today this comment described the intent and the
// line did the opposite: `bad` counts every held code, and the exit read `bad`, so a single hold failed 4z3b, which
// skipped 4z3c (the verdict never reached card_status) and 6b (nothing published). One bad page held the whole market,
// against the ruling of 6-7 December. Population faults are counted separately now, and under --hold only they exit.
if (HOLD) {
  const verdictOf: Record<string, string> = {};
  const held: any[] = [];
  const released: string[] = [];
  for (const code of codes) {
    if (tally.NOCARD && !fs.existsSync('studies_rest/studies_rest/pb/' + code + '.json')) { verdictOf[code] = 'NOCARD'; held.push({ code, verdict: 'NOCARD', reasons: ['no card'] }); continue; }
    const r = reasons[code] || [];
    const v = r.some(x => x.startsWith('STALE')) ? 'STALE' : r.some(x => x.startsWith('UNREAD')) ? 'UNREAD' : r.some(x => x.startsWith('NOPRICE')) ? 'NOPRICE' : 'PASS';
    verdictOf[code] = v;
    if (v === 'PASS') released.push(code); else held.push({ code, verdict: v, reasons: r });
  }
  const out = { session: (() => { try { return J('fairvalue/card_status.json').computed_for; } catch (e) { return null; } })(), entered, counts: tally, released, held };
  fs.writeFileSync('fairvalue/release_gate.json', JSON.stringify(out, null, 1) + '\n');
  console.log('HOLD ' + held.length + ' of ' + entered + ': ' + held.map(h => h.code + '(' + h.verdict + ')').join(' '));
  console.log('RELEASED ' + released.length + ': ' + released.join(' '));
}
// THE POPULATION IS PART OF THE RESULT (main, 28 December 2026). A PASS on the pb card is not a clean code:
// COMI's stale multiple lives in studies_rest/pages/COMI.json, which no repricer and no gate reads, and the card
// carries no ratio sentence at all - so the gate returned PASS on a code whose live surface was wrong. The scope is
// printed beside every run so nobody reads PASS as "this code is clean".
console.log('SCOPE checked: pb card lines only (studies_rest/studies_rest/pb/<CODE>.json). The study page data, ' +
  'studies_rest/studies_rest/pages/<CODE>.json, is NOT examined by this gate.');
// Printed as a fraction of what it looked at, in the words main asked for, because 1 of 23 is not coverage: it is one
// check with twenty-two named gaps beside it. The gaps are sentences whose what-if names inputs the sentence does not
// carry, so nothing but a card generated from structured inputs can check them - no writer, no maintenance.
console.log('WHATIF checked ' + whatIfChecked + ' من ' + whatIfSeen + ' (a what-if range recomputed from the base case multiples and the book it names; the rest print inputs the sentence does not carry)');
// A REFUSAL IS COUNTED AND THE COUNT IS READ (caller check, 28 December 2026). noteRefusal() kept every refused card
// with its reason and nothing ever added them up, so the caller check named repriceRefusals and repriceRefusalTotal as
// dead weight - correctly: a total nobody reads is a note, not a check. The gate is where a refused reprice matters, so
// it prints the line on every run rather than leaving the counter for a reader who does not exist.
const refRows: any[] = M.repriceRefusals();
const refCards = new Set(refRows.map((r: any) => r.code)).size;
console.log('REFUSED reprice refusals: ' + M.repriceRefusalTotal() + ' on ' + refCards + ' cards' +
  (refRows.length ? ' (' + refRows.slice(0, 6).map((r: any) => r.code).join(' ') + ')' : ''));
console.log('SUMMARY entered=' + entered + ' PASS=' + tally.PASS + ' STALE=' + tally.STALE + ' UNREAD=' + tally.UNREAD + ' NOPRICE=' + tally.NOPRICE + ' NOCARD=' + tally.NOCARD);
// --hold exits on the population alone; without --hold every held code is still a failure, as before.
process.exit((HOLD ? populationBad : bad) ? 1 : 0);
