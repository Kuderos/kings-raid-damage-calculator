// Checks for the screenshot reader's text parser. Run: node ocr/read.test.js
const K = require('./read.js');
let n = 0, bad = 0;
const eq = (name, got, want) => { n++; const ok = JSON.stringify(got) === JSON.stringify(want); if (!ok) { bad++; console.log('FAIL', name, '\n  got ', JSON.stringify(got), '\n  want', JSON.stringify(want)); } };
const pick = rows => rows.map(r => [r.stat, r.pct, +r.value.toFixed(6), r.section]);

eq('numbers', ['140,520', '12.5', '4,5', '1.568.927', '1 568'].map(K.toNumber), [140520, 12.5, 4.5, 1568927, 1568]);

// armor piece: two lines, an enchant, a rune; noise lines and other stats
const armor = `Ancient Plate +15
Lv 90
ATK +16%
Crit DMG +14%
DEF 12,340
Enchant
ATK +4%
Rune
Crit DMG +11%
ATK Spd +30`;
const rows = K.parse(armor);
eq('armor rows', pick(rows.filter(r => r.stat)), [
  ['atk', true, .16, 'line'], ['cdmg', true, .14, 'line'], ['other', false, 12340, 'line'], ['atk', true, .04, 'ench'], ['cdmg', true, .11, 'rune'], ['other', false, 30, 'rune']]);
const t = rows.map(r => K.suggest('a2', r));
eq('armor targets', t.filter(Boolean), ['atk.a2Line', 'crit.a2Line', 'atk.a2Ench', 'crit.a2Rune']);

// OCR slips: O for 0, l for 1, "Critical Damage", "P.ATK"
const slips = K.parse('P.ATK + l6%\nCritical Damage +2O%\nCrit Rate 15%\nATK 14O,52O');
eq('slips', pick(slips), [['atk', true, .16, 'line'], ['cdmg', true, .2, 'line'], ['crit', true, .15, 'line'], ['atk', false, 140520, 'line']]);
eq('crit rate not used', K.suggest('a1', slips[2]), '');

// weapon: flat ATK → UW, rune % → weapon rune
const uw = K.parse('ATK 140,520\nRune: ATK +75%');
eq('uw', uw.map(r => K.suggest('uw', r)), ['atk.uw', 'atk.wRune']);
// accessory and orb: line vs enchant
const acc = K.parse('ATK 46,659\nATK +16%\nATK +16%\nEnchant ATK +8%');
eq('acc', acc.map(r => K.suggest('acc', r)), ['atk.accAtk', 'atk.accLine', 'atk.accLine', 'atk.accEnch']);
eq('acc totals', K.totals(acc, acc.map(r => K.suggest('acc', r))), { 'atk.accAtk': 46659, 'atk.accLine': .32, 'atk.accEnch': .08 });
eq('ut', K.parse('Crit DMG +28%').map(r => K.suggest('ut3', r)), ['crit.ut3']);
eq('hero page writes nothing', K.parse('ATK 1,568,927\nCrit DMG 150%').map(r => K.suggest('hero', r)), ['', '']);
eq('choices', [K.choices(uw[0]).length, K.choices(uw[1]).includes('atk.wRune'), K.choices(slips[2]).length], [4, true, 0]);
eq('every suggestion is a field', K.SLOTS.every(([s]) => rows.concat(acc, uw).every(r => { const k = K.suggest(s, r); return !k || k in K.FIELDS; })), true);

console.log(`checked ${n}, ${bad} failed`); process.exitCode = bad ? 1 : 0;
