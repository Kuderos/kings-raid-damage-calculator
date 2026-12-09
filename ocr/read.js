/* Read from screenshot: turns the text OCR reads off a King's Raid screen into Hero ATK / Hero CDMG field values.
   parse() and suggest() are plain functions (the tests run them in Node); recognize() drives Tesseract.js in the page.
   Nothing here writes to the sheet: the page shows what was read and writes only what the player ticks. */
(function (root) {
  'use strict';

  // Every field the reader may fill, with the label its card shows.
  const FIELDS = {
    'atk.base': 'Base ATK', 'atk.uw': 'Unique weapon ATK', 'atk.sw': 'Soul weapon ATK', 'atk.accAtk': 'Accessory ATK',
    'atk.wRune': 'Weapon rune %ATK', 'atk.a1Line': 'Primary line %ATK', 'atk.a1Ench': 'Primary enchant %ATK', 'atk.a1Rune': 'Primary rune %ATK',
    'atk.a2Line': 'Secondary line %ATK', 'atk.a2Ench': 'Secondary enchant %ATK', 'atk.a2Rune': 'Secondary rune %ATK',
    'atk.ut1': 'UT 1 %ATK', 'atk.ut2': 'UT 2 %ATK', 'atk.ut3': 'UT 3 %ATK', 'atk.ut4': 'UT 4 %ATK',
    'atk.accLine': 'Accessory line %ATK', 'atk.accEnch': 'Accessory enchant %ATK', 'atk.orbLine': 'Orb line %ATK', 'atk.orbEnch': 'Orb enchant %ATK',
    'crit.base': 'Base CDMG', 'crit.wRune': 'Weapon rune CDMG', 'crit.a1Line': 'Primary line CDMG', 'crit.a1Ench': 'Primary enchant CDMG', 'crit.a1Rune': 'Primary rune CDMG',
    'crit.a2Line': 'Secondary line CDMG', 'crit.a2Ench': 'Secondary enchant CDMG', 'crit.a2Rune': 'Secondary rune CDMG',
    'crit.ut1': 'UT 1 CDMG', 'crit.ut2': 'UT 2 CDMG', 'crit.ut3': 'UT 3 CDMG', 'crit.ut4': 'UT 4 CDMG',
    'crit.accLine': 'Accessory line CDMG', 'crit.accEnch': 'Accessory enchant CDMG', 'crit.orbLine': 'Orb line CDMG', 'crit.orbEnch': 'Orb enchant CDMG',
  };
  const FLAT = ['atk.base', 'atk.uw', 'atk.sw', 'atk.accAtk'];
  const pctFields = stat => Object.keys(FIELDS).filter(k => !FLAT.includes(k) && k.startsWith(stat === 'atk' ? 'atk.' : 'crit.'));

  // The screen the player says the picture shows. pre = field-key prefix for its line / enchant / rune.
  const SLOTS = [
    ['uw', 'Unique weapon'], ['sw', 'Soul weapon'], ['a1', 'Primary armor'], ['a2', 'Secondary armor'],
    ['ut1', 'UT 1'], ['ut2', 'UT 2'], ['ut3', 'UT 3'], ['ut4', 'UT 4'], ['acc', 'Accessory'], ['orb', 'Orb'],
    ['hero', 'Hero stat page (check only)'],
  ];

  // OCR slips inside numbers: O→0, l/I/|→1, S→5, B→8 (only between digits or next to %, so words survive).
  const fixDigits = s => s.replace(/(?<=[\d+.,])[Oo](?=[\d%.,]|$)|(?<=^|[\s+])[Oo](?=[\d.,])/g, '0')
    .replace(/(?<=[\d+.,])[lI|](?=[\d%.,]|$)|(?<=[\s+])[lI|](?=\d)/g, '1').replace(/(?<=\d)S(?=\d)/g, '5').replace(/(?<=\d)B(?=\d)/g, '8');

  // "140,520" → 140520; "12.5" → 12.5; "4,5" (comma decimal) → 4.5; "1.568.927" → 1568927.
  function toNumber(raw) {
    let s = raw.replace(/\s+/g, '');
    if (/^\d{1,3}([.,]\d{3})+$/.test(s)) return +s.replace(/[.,]/g, '');
    if (/^\d+,\d{1,2}$/.test(s)) return +s.replace(',', '.');
    s = s.replace(/,/g, ''); const n = parseFloat(s); return isFinite(n) ? n : NaN;
  }

  const RX = {
    cdmg: /\b(?:cr[i1l]t(?:[i1l]cal)?\.?\s*(?:dmg|damage|dm6)|cdmg|c\.?\s*dmg)\b/i,
    crit: /\bcr[i1l]t(?:[i1l]cal)?\b(?!\.?\s*(?:dmg|damage|res))/i,
    atkSpd: /\b(?:atk|attack)\s*\.?\s*(?:spd|speed)\b/i,
    atk: /(?:^|[^a-z])(?:[pm]\.?\s*)?(?:atk|attack|at\s?k)\b/i,
    other: /\b(def(?:ense)?|hp|pen(?:etration)?|acc(?:uracy)?|dodge|block|lifesteal|cc\s*res|recovery|mp|tough|dmg)\b/i,
  };
  const VAL = /^\s*[:：]?\s*([+-]?)\s*(\d{1,3}(?:[.,]\s?\d{3})+|\d+(?:[.,]\d+)?)\s*(%)?/;
  const STATS = [['cdmg', RX.cdmg], ['other', RX.atkSpd], ['atk', RX.atk], ['crit', RX.crit], ['other', RX.other]];

  /* parse(text, section) → [{ text, stat: 'atk'|'cdmg'|'crit'|'other', pct, value, section }]
     A stat line is a stat name with its number right after it: "Option: ATK +16%", "ATK  +16% / +16%" (the first
     number is the current value), or a name alone with the number on the next line ("P.ATK" then "140520").
     Sentences ("…and ATK by 10%") don't count. Headers set the section of the lines after them: Additional Options →
     line, Enchant Option → ench, Rune → rune, Additional Skill / Set Option → skip. A line's own prefix wins:
     "Enchant Option: ATK +4%" is ench, "Option: ATK +16%" is line. Rows above "Level Limit" are 'main'. Pass the last section of the previous screenshot
     of the same piece to carry on where it left off. */
  function parse(text, section = 'line') {
    const out = [], lines = String(text).split(/\r?\n/).map(l => l.trim()).filter(Boolean);
    // The panel's top (name, main stat, Level Limit) stays put while the rest scrolls: rows above it are 'main'.
    const top = lines.findIndex(l => /level\s*limit|class\s*limit/i.test(l)), carry = section;
    if (top >= 0) section = 'main';
    for (let i = 0; i < lines.length; i++) {
      if (i === top) { section = carry; continue; }
      const raw = lines[i], t = fixDigits(raw), head = !/\d/.test(t);
      if (head && /additional\s*skill|set\s*option|\bskill\b/i.test(t)) { section = 'skip'; continue; }
      if (head && /enchant/i.test(t)) { section = 'ench'; continue; }
      if (head && /\brune/i.test(t)) { section = 'rune'; continue; }
      if (head && /options?\b|base\s*stats?/i.test(t) && !STATS.some(([, rx]) => rx.test(t))) { section = 'line'; continue; }
      if (/^\W*\d\s*set\s*:/i.test(t)) { section = 'skip'; continue; }
      const own = /enchant/i.test(t) ? 'ench' : /\brune/i.test(t) ? 'rune' : /(^|\W)option\s*[:：]/i.test(t) ? 'line' : '';
      let hit = null;
      for (const [stat, rx] of STATS) {
        const m = t.match(rx); if (!m) continue;
        let rest = t.slice(m.index + m[0].length);
        // a name alone, its number on the next line: that line may carry icon specks ("275 35809"), so take its last number
        // (up to two short junk lines without digits, like "ie", may sit between)
        if (!/\d/.test(rest)) for (let j = i + 1; j < Math.min(i + 4, lines.length); j++) {
          const nx = fixDigits(lines[j]); if (/[a-z]{3}/i.test(nx)) break;
          const last = nx.match(/([+-]?\s*(?:\d{1,3}(?:[.,]\s?\d{3})+|\d+(?:[.,]\d+)?)\s*%?)\W*$/);
          if (last) { rest = last[1]; i = j; break; }
        }
        const v = rest.match(VAL); if (v) hit = [stat, v]; break;
      }
      if (!hit) continue;
      const sec = own || section; if (sec === 'skip') continue;
      const [stat, v] = hit, pct = !!v[3], n = toNumber(v[2]) * (v[1] === '-' ? -1 : 1);
      out.push({ text: raw, stat, pct, value: pct ? +(n / 100).toFixed(6) : n, section: sec });
    }
    out.section = section; return out;
  }

  /* Several screenshots of one scrolled panel: add the new rows, dropping the ones the two pictures share
     (the longest run at the end of the old list that the new list starts with). */
  const key = r => [r.stat, r.pct, r.value, r.section].join('|');
  function merge(old, add) {
    const seen = new Set(old.filter(r => r.section === 'main').map(key));
    add = add.filter(r => r.section !== 'main' || !seen.has(key(r)));
    for (let k = Math.min(old.length, add.length); k > 0; k--)
      if (old.slice(-k).every((r, j) => key(r) === key(add[j]))) return old.concat(add.slice(k));
    return old.concat(add);
  }

  // The field a read line most likely belongs to on this slot's screen; '' = don't use.
  function suggest(slot, row) {
    if (slot === 'hero' || !(row.stat === 'atk' || row.stat === 'cdmg') || !isFinite(row.value)) return '';
    const S = row.stat === 'atk' ? 'atk' : 'crit';
    if (!row.pct) {
      if (row.stat !== 'atk') return '';
      return { uw: 'atk.uw', sw: 'atk.sw', acc: 'atk.accAtk' }[slot] || '';
    }
    if (slot === 'uw' || slot === 'sw') return S + '.wRune';
    if (/^ut\d$/.test(slot)) return S + '.' + slot;
    if (slot === 'a1' || slot === 'a2') return S + '.' + slot + { main: 'Line', line: 'Line', ench: 'Ench', rune: 'Rune' }[row.section];
    if (slot === 'acc' || slot === 'orb') return S + '.' + slot + (row.section === 'ench' ? 'Ench' : 'Line');
    return '';
  }

  // The fields a row may be sent to (its dropdown): flat ATK goes to flat fields, % to the % fields of its stat.
  const choices = row => row.stat === 'atk' && !row.pct ? FLAT : row.stat === 'atk' || row.stat === 'cdmg' ? pctFields(row.stat) : [];

  // Sum the rows sent to each field: two ATK% lines on one armor piece make one "line" value.
  function totals(rows, targets) {
    const t = {}; rows.forEach((r, i) => { const k = targets[i]; if (k && isFinite(r.value)) t[k] = +((t[k] || 0) + r.value).toFixed(6); }); return t;
  }

  /* Page side: load Tesseract.js from this folder on first use only, then read an image. */
  let workerP = null;
  const here = () => { const s = root.document && [...root.document.scripts].find(x => /ocr\/read\.js/.test(x.src)); return s ? new URL('.', s.src).href : new URL('ocr/', root.location.href).href; };
  function loadScript(src) { return new Promise((ok, no) => { const s = root.document.createElement('script'); s.src = src; s.onload = ok; s.onerror = () => no(new Error('Could not load ' + src)); root.document.head.appendChild(s); }); }
  function worker(onProgress) {
    if (!workerP) workerP = (async () => {
      const base = here();
      if (!root.Tesseract) await loadScript(base + 'tesseract.min.js');
      // corePath names one file: the SIMD build every browser since 2021–2023 runs (Chrome 91, Firefox 89, Safari 16.4).
      return root.Tesseract.createWorker('eng', 1, {
        workerPath: base + 'worker.min.js', corePath: base + 'tesseract-core-simd-lstm.wasm.js', langPath: base.replace(/\/$/, ''), gzip: true,
        logger: m => onProgress && onProgress(m),
      });
    })().catch(e => { workerP = null; throw e; });
    return workerP;
  }

  // Scale small pictures up, make it grey, and turn light-on-dark text dark-on-light, which Tesseract reads best.
  async function prepare(blob) {
    const img = await createImageBitmap(blob), k = Math.min(3, Math.max(1, 1800 / Math.max(img.width, img.height)));
    const c = root.document.createElement('canvas'); c.width = Math.round(img.width * k); c.height = Math.round(img.height * k);
    const x = c.getContext('2d'); x.imageSmoothingQuality = 'high'; x.drawImage(img, 0, 0, c.width, c.height);
    const d = x.getImageData(0, 0, c.width, c.height), p = d.data; let sum = 0;
    for (let i = 0; i < p.length; i += 4) { const g = .299 * p[i] + .587 * p[i + 1] + .114 * p[i + 2]; p[i] = p[i + 1] = p[i + 2] = g; sum += g; }
    if (sum / (p.length / 4) < 128) for (let i = 0; i < p.length; i += 4) p[i] = p[i + 1] = p[i + 2] = 255 - p[i];
    x.putImageData(d, 0, 0); return c;
  }

  async function recognize(blob, onProgress) {
    const w = await worker(onProgress), c = await prepare(blob);
    const { data } = await w.recognize(c);
    return data.text;
  }

  const api = { FIELDS, FLAT, SLOTS, parse, merge, suggest, choices, totals, toNumber, recognize };
  if (typeof module === 'object' && module.exports) module.exports = api; else root.KRScan = api;
})(typeof window !== 'undefined' ? window : globalThis);
