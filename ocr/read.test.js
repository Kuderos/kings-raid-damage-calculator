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
const slips = K.parse('P.ATK + l6%\nCritical Damage +2O%\nCrit +15%\nATK 14O,52O');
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


// The real TM armor panel (user's screenshots, 2026-12-09): it scrolls, so one piece takes several pictures.
const shotA = `Reclaimed Wrath of Perseverance Pauldron
P.DEF
35809
Level Limit 91 Class Limit
Additional Options
♦ Option: ATK +16%
♦ Option: ATK +16%
Additional Skill
♦ Increases DMG dealt to enemies by 3% every
15 sec. This effect can be stacked up to max
12 times.`;
const shotB = `Reclaimed Wrath of Perseverance Pauldron
P.DEF
35809
Level Limit 91 Class Limit
Enchant Option
♦ Enchant Option: ATK +4%
♦ Enchant Option: Lifesteal +40
♦ Enchant Option: Crit +40`;
const shotC = `♦ Enchant Option: Lifesteal +40
♦ Enchant Option: Crit +40
Set Option
♦ 4 Set: Increases DMG dealt to enemies by 10%
and ATK by 10%. This effect increases up to
max 25% over 100 sec.`;
const pa = K.parse(shotA), pb = K.parse(shotB, pa.section), pc2 = K.parse(shotC, pb.section);
eq('real A', pick(pa), [['other', false, 35809, 'main'], ['atk', true, .16, 'line'], ['atk', true, .16, 'line']]);
eq('real B', pick(pb), [['other', false, 35809, 'main'], ['atk', true, .04, 'ench'], ['other', false, 40, 'ench'], ['crit', false, 40, 'ench']]);
eq('real C skips the set sentence', pick(pc2), [['other', false, 40, 'ench'], ['crit', false, 40, 'ench']]);
const all = [pa, pb, pc2].reduce(K.merge, []);
eq('merged rows', all.length, 6);
// a weapon's main stat shows in every picture of its panel but counts once
{ const w = 'Unique weapon\nP.ATK\n140520\nLevel Limit 91\n', a = K.parse(w + 'Option: ATK +16%'), b = K.parse(w + 'Rune: ATK +75%', a.section), m = K.merge(a, b);
  eq('weapon main stat once', K.totals(m, m.map(r => K.suggest('uw', r))), { 'atk.uw': 140520, 'atk.wRune': .91 }); }
eq('merged totals', K.totals(all, all.map(r => K.suggest('a1', r))), { 'atk.a1Line': .32, 'atk.a1Ench': .04 });
// the upgrade screen shows "current / max": take the current one
eq('current / max', pick(K.parse('ATK +16% / +20%')), [['atk', true, .16, 'line']]);
eq('sentence ignored', K.parse('and ATK by 10%. This effect').length, 0);
eq('name then number', pick(K.parse('P.ATK\n140,520')), [['atk', false, 140520, 'line']]);
// Tesseract's own text of the real screenshots (the icon edge leaks into lines; headers come out garbled)
const ocrA = "Reclaimed!Wrath of; Perseverance Pauldron J\nCv 7mm <b |\n7 iN\\d| P.DEF\nFie\n5) 35809\n(xia)\n&\nLevel Limit @ Class Limit &\nUa\\CICLICLC I CLR [DCL IS)\n¢ ODI on: ATK +16%\n¢ Option: ATK +16%\nNdditiona BS Kill\n¢ Increases DMG dealt to enemies | V 370 every\n| 5 se ) | NIS eftel Carl Ne Stal } ed up [ ) 11a)\n| 2 times.\n";
const ocrB = "Reclaimed!Wrath ofi Perseverance Pauldron X\nay\nTi \\4| P.DEF\nie\n275 35809\n(Zia)\n&\nLevel Limit 91 Class Limit &\nEndnheni Oypitfion\n¢ Enchant Option: ATK +4%\n¢ Enchant Option: Lifesteal +40\n¢ Enchant Option: Crit +40\n";
const ocrC = "Reclaimed Wrath of Perseverance Pauldron X\nay 0)\n2is\\d| P.DEF\nfry\n275) 35809\n(Lys)\new \\7\nLevel Limit © Class Limit &\n¢ Enchant Option: Lifesteal +40\n¢ Enchant Option: Crit +40\nSet Option ERE.\n¢ 4 Set: Increases DMG dealt to enemies 0); 10%\naN A K DV | () 0. 1S ett (C1 T creases un to\nmax 25% over 100 sec.\n";
const ocrUp = ")\n‘Additional Options)\n) ATK +16% / 416%\nATK 16% / +16% {\n~ Additional Skill a“ TE 20 1\n| Increases DMG dealt to enemies by 3% every 15 sec.\n";
{ const a = K.parse(ocrA), b = K.parse(ocrB, a.section), c = K.parse(ocrC, b.section), m = [a, b, c].reduce(K.merge, []);
  eq('real OCR main stat', pick(b)[0], ['other', false, 35809, 'main']);
  eq('real OCR merged', K.totals(m, m.map(r => K.suggest('a1', r))), { 'atk.a1Line': .32, 'atk.a1Ench': .04 });
  eq('real OCR rows', m.length, 6);
  eq('real OCR upgrade screen', K.totals(K.parse(ocrUp), K.parse(ocrUp).map(r => K.suggest('a2', r))), { 'atk.a2Line': .32 }); }

console.log(`checked ${n}, ${bad} failed`); process.exitCode = bad ? 1 : 0;
