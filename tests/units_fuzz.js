// Adversarial tests for the mm <-> feet-and-inches conversion in app.html. Run: node tests/units_fuzz.js
// Pulls the real functions out of the page source and attacks them.
const fs = require('fs');
const src = fs.readFileSync(process.argv[2] || require('path').join(__dirname, '..', 'app.html'), 'utf8');
const a = src.indexOf('        function _gcd(');
const b = src.indexOf('        function _unitSpan(');
const code = src.slice(a, b);
const api = new Function(`let _units = 'imperial';\n${code}\nreturn { formatFtIn, parseLength, fmtLen, setU: u => { _units = u; } };`)();
const { formatFtIn, parseLength, fmtLen } = api;

let seed = 12345;
const rnd = () => { seed = (seed * 1103515245 + 12345) & 0x7fffffff; return seed / 0x7fffffff; };
const ri = (lo, hi) => lo + Math.floor(rnd() * (hi - lo + 1));
const pick = arr => arr[ri(0, arr.length - 1)];
const HALF_SIXTEENTH = 25.4 / 32;
let total = 0;
const fails = {};
function check(group, ok, detail) {
  total++;
  if (!ok) { (fails[group] = fails[group] || []).push(detail); }
}
const CANON = /^(?:(\d+)\u2032 )?(?:(\d+)|(\d+) (\d+)\/(\d+)|(\d+)\/(\d+))\u2033$/;
function canonicalOk(s) {
  const m = s.match(CANON);
  if (!m) return false;
  const whole = +(m[2] || m[3] || 0);
  const num = +(m[4] || m[6] || 0), den = +(m[5] || m[7] || 1);
  if (whole >= 12) return false;
  if (num) { if (![2, 4, 8, 16].includes(den) || num >= den || num % 2 === 0) return false; }
  if (m[1] !== undefined && +m[1] === 0) return false;     // no "0′ ..."
  return true;
}

// A. random round trips, 0–10 m, fractional mm
for (let i = 0; i < 20000; i++) {
  const mm = rnd() * 10000;
  const s = formatFtIn(mm);
  const back = parseLength(s);
  check('A round trip within 1/32"', Math.abs(back - mm) <= HALF_SIXTEENTH + 1e-9, { mm, s, back });
  check('A canonical output', canonicalOk(s), { mm, s });
}
// B. values sitting on rounding boundaries (x.5 sixteenths and whole feet ± epsilon)
for (let n = 0; n < 4000; n++) {
  for (const eps of [-1e-9, 0, 1e-9, -1e-6, 1e-6]) {
    const mm = (n + 0.5) * 25.4 / 16 + eps;
    const s = formatFtIn(mm);
    check('B boundary canonical', canonicalOk(s), { mm, s });
    check('B boundary round trip', Math.abs(parseLength(s) - mm) <= HALF_SIXTEENTH + 1e-6, { mm, s });
  }
  for (const eps of [-0.4, -1e-6, 0, 1e-6, 0.4]) {
    const mm = n * 304.8 + eps;
    if (mm < 0) continue;
    const s = formatFtIn(mm);
    check('B whole-foot canonical', canonicalOk(s), { mm, s });
  }
}
// C. every 1/16" from 0 to 20 ft formats exactly and parses back exactly
for (let n = 0; n <= 20 * 192; n++) {
  const mm = n * 25.4 / 16;
  const s = formatFtIn(mm);
  const ft = Math.floor(n / 192), rem = n % 192, inch = Math.floor(rem / 16), f = rem % 16;
  check('C exact sixteenths parse back', Math.abs(parseLength(s) - mm) < 1e-6, { n, s });
  check('C exact sixteenths canonical', canonicalOk(s), { n, s });
  check('C feet and inches correct', s.startsWith(ft ? ft + '\u2032 ' + inch : String(inch)) || (!ft && !inch && f), { n, s, ft, inch });
}
// D. the notations people actually type
const styles = [
  (F, I, fr) => `${F}' ${I}${fr ? ' ' + fr : ''}"`,
  (F, I, fr) => `${F}'${I}${fr ? ' ' + fr : ''}"`,
  (F, I, fr) => `${F}'-${I}${fr ? ' ' + fr : ''}"`,            // US architectural 5'-6"
  (F, I, fr) => `${F}' - ${I}${fr ? ' ' + fr : ''}"`,
  (F, I, fr) => `${F}'-${I}${fr ? '-' + fr : ''}"`,             // 5'-6-1/2"
  (F, I, fr) => `${F}' ${I}${fr ? '-' + fr : ''}"`,             // 5' 6-1/2"
  (F, I, fr) => `${F} ft ${I}${fr ? ' ' + fr : ''} in`,
  (F, I, fr) => `${F}ft ${I}${fr ? ' ' + fr : ''}in`,
  (F, I, fr) => `${F}ft${I}${fr ? ' ' + fr : ''}in`,
  (F, I, fr) => `${F} feet ${I}${fr ? ' ' + fr : ''} inches`,
  (F, I, fr) => `${F}feet${I}${fr ? ' ' + fr : ''}inches`,
  (F, I, fr) => `${F} FT ${I}${fr ? ' ' + fr : ''} IN`,
  (F, I, fr) => `${F}\u2032 ${I}${fr ? ' ' + fr : ''}\u2033`,      // primes, as the app shows them
  (F, I, fr) => `${F}\u2019 ${I}${fr ? ' ' + fr : ''}\u201d`,      // smart quotes from phones
  (F, I, fr) => `${F}' ${I}${fr ? ' ' + fr : ''}''`,            // two apostrophes for inches
  (F, I, fr) => `  ${F}'   ${I}${fr ? '   ' + fr : ''}"  `,
  (F, I, fr) => `${F}' ${I}${fr ? ' ' + fr : ''}`,              // no inch mark
  (F, I, fr) => `${F} ft. ${I}${fr ? ' ' + fr : ''} in.`,
];
const fracs = ['', '1/2', '1/4', '3/4', '1/8', '3/8', '5/8', '7/8', '1/16', '3/16', '15/16', '2/4', '4/8', '12/16'];
for (let i = 0; i < 6000; i++) {
  const F = ri(0, 20), I = ri(0, 11), fr = pick(fracs), si = ri(0, styles.length - 1);
  const s = styles[si](F, I, fr);
  const frv = fr ? fr.split('/').reduce((p, q) => p / q) : 0;
  const want = (F * 12 + I + frv) * 25.4;
  const got = parseLength(s);
  check('D notation style ' + si, Math.abs(got - want) < 1e-6, { s, want, got });
}
const inchStyles = [
  (X, fr) => `${X}${fr ? ' ' + fr : ''}"`, (X, fr) => `${X}${fr ? ' ' + fr : ''} in`,
  (X, fr) => `${X}${fr ? '-' + fr : ''}"`, (X, fr) => `${X}${fr ? ' ' + fr : ''}`,
  (X, fr) => `${X}${fr ? ' ' + fr : ''}inches`, (X, fr) => `${X}${fr ? ' ' + fr : ''}''`,
];
for (let i = 0; i < 3000; i++) {
  const X = ri(0, 240), fr = pick(fracs), si = ri(0, inchStyles.length - 1);
  const s = inchStyles[si](X, fr);
  const want = (X + (fr ? fr.split('/').reduce((p, q) => p / q) : 0)) * 25.4;
  check('D inches style ' + si, Math.abs(parseLength(s) - want) < 1e-6, { s, want, got: parseLength(s) });
}
for (let i = 0; i < 2000; i++) {
  const v = Math.round(rnd() * 50000) / 10;
  const forms = [[`${v}mm`, v], [`${v} mm`, v], [`${v / 10} cm`, v], [`${v / 1000}m`, v], [`${v}MM`, v],
                 [`${(v / 25.4).toFixed(4)}"`, +(v / 25.4).toFixed(4) * 25.4], [`${(v / 304.8).toFixed(5)}'`, +(v / 304.8).toFixed(5) * 304.8],
                 [`.${ri(1, 9)}"`, null]];
  for (const [s, want] of forms) {
    const got = parseLength(s);
    const w = want === null ? parseFloat('0' + s) * 25.4 : want;
    check('D metric and decimal forms', Math.abs(got - w) < 1e-3, { s, want: w, got });
  }
}
// G. display is stable: format -> parse -> format gives the same text
for (let i = 0; i < 20000; i++) {
  const mm = rnd() * 10000;
  const s1 = formatFtIn(mm), s2 = formatFtIn(parseLength(s1));
  check('G display stable', s1 === s2, { mm, s1, s2 });
}
// H. one-character mutations of valid entries: never throw, never accept stray letters
const valid = ["8' 10 1/2\"", "5'-6\"", "106 1/2\"", "2700mm", "8ft 10in", "6-1/2\""];
const pool = "0123456789'\"/.- xqz,;";
for (let i = 0; i < 20000; i++) {
  let s = pick(valid);
  const pos = ri(0, s.length), op = ri(0, 2), ch = pool[ri(0, pool.length - 1)];
  s = op === 0 ? s.slice(0, pos) + ch + s.slice(pos) : op === 1 ? s.slice(0, pos) + s.slice(pos + 1) : s.slice(0, pos) + ch + s.slice(pos + 1);
  let got, threw = false;
  try { got = parseLength(s); } catch (e) { threw = true; }
  check('H mutations never throw', !threw, { s });
  check('H mutations give NaN or a finite, non-negative length', !threw && (Number.isNaN(got) || (Number.isFinite(got) && got >= 0)), { s, got });
  if (/[xqz,;]/.test(s)) check('H stray characters rejected', Number.isNaN(got), { s, got });
}
// E. junk must never throw, never produce a negative, infinite or nonsense number
const nasty = ['', ' ', '\n', "'", '"', "''", '/', '1/0', '0/0', '1//2', '1/2/3', '--5', '-5"', "5'6'7", '\u221e', 'Infinity',
  'NaN', '1e3', '1e400"', '9'.repeat(400), '<script>alert(1)</script>', '\uff18', '5,5"', '2,700mm', '5 6 7', "'5", '"5',
  "5'' 6'", 'mm', 'ft', 'in', '5 ft ft', '5 in in', '5"6\'', '1/2/', '/2', '1/', "5'-", '-', '5.5.5"', '0x10', 'undefined', null, undefined, 42, {}, []];
for (const s of nasty) {
  let got, threw = false;
  try { got = parseLength(s); } catch (e) { threw = true; }
  check('E junk never throws', !threw, { s: String(s) });
  check('E junk gives NaN or a sane length', !threw && (Number.isNaN(got) || (Number.isFinite(got) && got >= 0 && got < 1e7)), { s: String(s), got });
}
const chars = "0123456789 '\"/.-ftinchesm\u2032\u2033xyz,";
for (let i = 0; i < 20000; i++) {
  let s = ''; const n = ri(0, 14);
  for (let k = 0; k < n; k++) s += chars[ri(0, chars.length - 1)];
  let got, threw = false;
  try { got = parseLength(s); } catch (e) { threw = true; }
  check('E random strings never throw', !threw, { s });
  if (/[xyz,]/.test(s)) check('E stray characters rejected', Number.isNaN(got), { s, got });
  check('E random strings give NaN or a sane length', !threw && (Number.isNaN(got) || (Number.isFinite(got) && got >= 0 && got < 1e7)), { s, got });
}
// F. formatting odd inputs never shows NaN or Infinity
for (const v of [NaN, undefined, null, '', 'abc', Infinity, -Infinity, -1, -304.8, 1e9, 0, 1e-12, '2700', 0.39687, 0.39688]) {
  let s, threw = false;
  try { s = formatFtIn(v); } catch (e) { threw = true; }
  check('F format odd input', !threw && !/NaN|Infinity|undefined/.test(s), { v: String(v), s });
}
api.setU('mm');
check('F mm mode unchanged', fmtLen(227) === '227 mm' && fmtLen(192.857, 1) === '192.9 mm', fmtLen(227));

console.log(`${total} checks`);
const groups = Object.keys(fails);
if (!groups.length) { console.log('ALL PASSED'); process.exit(0); }
for (const g of groups) console.log(`FAIL ${g}: ${fails[g].length} cases, e.g. ${JSON.stringify(fails[g].slice(0, 3))}`);
process.exit(1);
