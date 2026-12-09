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
  const NUM = /([+-]?)\s*(\d{1,3}(?:[.,]\s?\d{3})+|\d+(?:[.,]\d+)?)\s*(%)?/g;

  /* parse(text) → [{ text, stat: 'atk'|'cdmg'|'crit'|'other'|'', pct, value, section }]
     section is 'line' until a line names an enchant or rune; that line and the ones after it count as that section. */
  function parse(text) {
    const out = []; let section = 'line';
    for (const rawLine of String(text).split(/\r?\n/)) {
      const t = fixDigits(rawLine.trim()); if (!t) continue;
      if (/enchant|ench\b/i.test(t)) section = 'ench';
      else if (/\brune|rune\b/i.test(t)) section = 'rune';
      else if (/\b(options?|lines?|base stats?|stats?)\b/i.test(t) && !/\d/.test(t)) section = 'line';
      const stat = RX.cdmg.test(t) ? 'cdmg' : RX.atkSpd.test(t) ? 'other' : RX.atk.test(t) ? 'atk' : RX.crit.test(t) ? 'crit' : RX.other.test(t) ? 'other' : '';
      const nums = [...t.matchAll(NUM)].filter(m => /\d/.test(m[2]));
      if (!stat || !nums.length) { if (stat || nums.length) out.push({ text: rawLine.trim(), stat: '', pct: false, value: NaN, section }); continue; }
      // the value is the last number after the stat name (skips "Lv 5" and "+15" upgrade marks before it)
      const at = t.search(stat === 'cdmg' ? RX.cdmg : stat === 'atk' ? RX.atk : /./);
      const after = nums.filter(m => m.index >= at), m = (after.length ? after : nums).pop();
      const pct = !!m[3], v = toNumber(m[2]) * (m[1] === '-' ? -1 : 1);
      out.push({ text: rawLine.trim(), stat, pct, value: pct ? v / 100 : v, section });
    }
    return out;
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
    if (slot === 'a1' || slot === 'a2') return S + '.' + slot + { line: 'Line', ench: 'Ench', rune: 'Rune' }[row.section];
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

  const api = { FIELDS, FLAT, SLOTS, parse, suggest, choices, totals, toNumber, recognize };
  if (typeof module === 'object' && module.exports) module.exports = api; else root.KRScan = api;
})(typeof window !== 'undefined' ? window : globalThis);
