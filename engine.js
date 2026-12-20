/* King's Raid damage engine — a faithful port of the v1.3 sheet's hidden "Formula Module".
   compute(state, {legacy}) is pure: same input, same output.
   legacy:true reproduces the sheet exactly (including its quirks) and is what the tests check;
   legacy:false (the default) applies the fixes listed in QUIRKS. */
(function (root) {
  const fl = Math.floor;
  const sum = a => Math.round(a.reduce((s, v) => s + (+v || 0), 0) * 1e10) / 1e10; // sheets round sums to 15 digits
  const prod = a => a.reduce((s, v) => s * (v === '' || v == null ? 1 : +v), 1);

  // Columns 1-3 are a 4-hero party's allies; 4-7 the rest of an 8-hero World Boss team. Indexes stay as in the sheet.
  const TEAM_COLS = ['This hero (extra)', 'Ally 1', 'Ally 2', 'Ally 3', 'Ally 4', 'Ally 5', 'Ally 6', 'Ally 7', 'Artifacts', 'TM gear'];
  const TEAM_ROWS = [
    ['flat', 'Flat ATK', 'num'], ['atk', '%ATK', 'pct'], ['cdmg', '%CDMG', 'pct'], ['amp', 'AMP', 'pct'],
    ['dmg', '%DMG', 'pct'], ['nonHero', 'Non-hero ×', 'mult'], ['boss', 'Boss DMG ×', 'mult'],
    ['ignoreDef', 'Ignore DEF', 'pct'], ['cont', 'Continuous DMG', 'pct'], ['aa', 'Normal AA ×', 'mult']];

  // Auto-attack damage buffs: value added to a ×(1+v) multiplier. Option lists come from the sheet's lookup rows.
  const UT = [0, .2, .24, .29, .35, .42, .5];
  const AA_BUFFS = [
    ['Chase S2', [0, .75]], ['Dark Lord Kasel S3D', [0, .5]], ['Ezekiel S4', [0, 1]], ['Gau S4', [0, 1]],
    ['Hilda UT2', UT], ['Luna UW', UT], ['Naila S4L', [0, .25]], ['Nyx UW', [0, .3, .36, .43, .52, .62, .75]],
    ['Requina S3L', [0, 1]], ['Tanya T5D', [0, .5]], ['Yuria UT4', UT], ['Chrisha RL/BL', [-.3, 0, .7, 1]],
    ['Kasel S3', [0, 1.25]], ['Kibera UW S1 Blade', [0, .2, .24, .29, .35, .42, .5, .7, .74, .79, .85, .92, 1]],
    ['Fluss T5D/S3D/SW', [0, .35, .5, .85, 1, 1.35]]];

  const LAVRIL_OPTS = {
    uw: [0, .3, .36, .42, .51, .63, .75], ut2: UT, esker: [0, .07, .14, .21, .28, .35, .42, .49, .56, .63, .7],
    vero: UT, sheaSW: [0, .5, 1], sheaUT3: UT, medUT: UT };

  // Galgoria TM: %DMG gained per enchant mix, sampled every 5 s from 15 s to 360 s (sheet rows 57–61).
  const GALG_TIMES = Array.from({ length: 70 }, (_, i) => 15 + i * 5);
  const GALG_MIXES = ['4× 3%/15s', '3× 3%/15s + 1× 25%/95s', '2× 3%/15s + 2× 25%/95s', '1× 3%/15s + 3× 25%/95s', '4× 25%/95s'];
  const GALG_TABLE = [
    [.1,.12,.14,.16,.18,.2,.22,.24,.26,.28,.3,.32,.34,.36,.38,.4,.42,.44,.46,.48,.5,.52,.54,.56,.58,.6,.62,.64,.66,.68,.7,.72,.74,.76,.78,.8,.82,.84,.8555,.871,.886,.901,.916,.929,.942,.955,.966333,.977667,.989,.999333,1.00967,1.02,1.029,1.038,1.047,1.05533,1.06367,1.072,1.07933,1.08667,1.094,1.101,1.108,1.115,1.121,1.127,1.133,1.13867,1.14433,1.15],
    [.35,.365,.38,.395,.41,.425,.44,.455,.47,.485,.5,.515,.53,.545,.56,.575,.59,.605,.62,.635,.65,.665,.68,.695,.71,.725,.74,.755,.77,.785,.8,.815,.83,.845,.86,.875,.89,.905,.917,.929,.94,.951,.962,.971667,.981333,.991,.999667,1.00833,1.017,1.02467,1.03233,1.04,1.047,1.054,1.061,1.067,1.073,1.079,1.08467,1.09033,1.096,1.101,1.106,1.111,1.11567,1.12033,1.125,1.12933,1.13367,1.138],
    [.6,.61,.62,.63,.64,.65,.66,.67,.68,.69,.7,.71,.72,.73,.74,.75,.76,.77,.78,.79,.8,.81,.82,.83,.84,.85,.86,.87,.88,.89,.9,.91,.92,.93,.94,.95,.96,.97,.978,.986,.993333,1.00067,1.008,1.01467,1.02133,1.028,1.03367,1.03933,1.045,1.05,1.055,1.06,1.06467,1.06933,1.074,1.078,1.082,1.086,1.08967,1.09333,1.097,1.10033,1.10367,1.107,1.11033,1.11367,1.117,1.11967,1.12233,1.125],
    [.85,.855,.86,.865,.87,.875,.88,.885,.89,.895,.9,.905,.91,.915,.92,.925,.93,.935,.94,.945,.95,.955,.96,.965,.97,.975,.98,.985,.99,.995,1,1.005,1.01,1.015,1.02,1.025,1.03,1.035,1.039,1.043,1.04667,1.05033,1.054,1.05733,1.06067,1.064,1.06667,1.06933,1.072,1.07467,1.07733,1.08,1.08233,1.08467,1.087,1.089,1.091,1.093,1.095,1.097,1.099,1.10067,1.10233,1.104,1.10533,1.10667,1.108,1.10967,1.11133,1.113],
    Array(70).fill(1.1)];

  // World boss quick-fills from the game files. Base DMG reduction / Weakness / Toughness come from each creature's stat block
  // (CreatureStarGradeStatTable lookup, read by tools/extract_bosses.py since 2026-12-19; KR Meter logs match it).
  // [label, DEF, DMG reduction, weakness, toughness (500 = .5)]. DEF from the game tables (Lv80, tier ×50).
  // A knock-down window's DEF −999.9% goes through the DEF shred curve (soften) to −99.5%: the DEF typed here is that result.
  // WB3: Xanadus's stat block has P.DefensePower −8500, M −6400 (Stones −6600 / −5800); KR Meter read the same in 9 live fights.
  // GiveDamage multiplies by (1 − DMG reduction): Rezin's sheet's +850% P / +640% M. faber's ×1.10 / ×0.63 are the Weakness / Toughness part only.
  const BOSSES = [
    ['WB1 Mountain Fortress', 'M.DEF 75,050 · P.DEF 102,000 · Defensive Mode: DEF +20,000 for 15 sec · Core exposed (M.DMG during Defensive Mode), 10 sec: Weakness +90%, M.Weakness +350%, DEF −999.9% (≈355 M / ≈483 P after the shred curve) · base stats (creature table): M.DMG reduction −70%, so ×1.7 M.DMG (the sheet’s ×1.7), and P.Tough +20%',
      [['WB1 magic', 75050, -.7, 0], ['WB1 Defensive Mode, magic', 95050, -.7, 0], ['WB1 Core exposed, magic', 355, -.7, 4.4],
       ['WB1 physical', 102000, 0, 0, .2], ['WB1 Defensive Mode, physical', 122000, 0, 0, .2], ['WB1 Core exposed, physical', 483, 0, .9, .2]]],
    ['WB2 Protianus', 'P.DEF 144,350 · M.DEF 157,800 · Skin of Protianus, all fight: Weakness +100%, P.Weakness +140% · Knocked down, 10 sec: Weakness +30%, P.Weakness +120%, DEF −999.9% (≈684 P / ≈748 M after the shred curve) · DEF +30% for each living Dryad (up to 3) · base stats (creature table): P.DMG reduction −85% (×1.85 P.DMG), P.Weakness +140% (on top of the Skin’s), M.Tough +10%',
      [['WB2 physical', 144350, -.85, 3.8], ['WB2 knocked down, physical', 684, -.85, 5.3], ['WB2 magic', 157800, 0, 1, .1], ['WB2 knocked down, magic', 748, 0, 1.3, .1]]],
    ['WB3 Xanadus', 'DEF fixed at 300,000 P / 280,000 M (Resistance of Ancient Species) · Crit Resistance 300 · Stones M.DEF 275,000 / P.DEF 297,000 (game tables; the sheet says 270,000 / 298,845) · Weakness +10% (P and M) · DMG reduction +2.4% per S4 heal, permanent and stacking (0.3% on the global server; 42 stacks = no damage; Heal Rate Reduction stops it; add any you let through to the DMG reduction) · [Abyssal Nightmare]: Toughness +500 (the game softens it to +47%) for 15 sec, so ×0.63 instead of ×1.10 (faber measured both in game) · DMG reduction −850% P / −640% M all fight, so she takes ×9.5 P.DMG / ×7.4 M.DMG (her base stats in the creature table; Rezin’s +850% / +640%; KR Meter reads the same in game) · Stones: −660% P / −580% M (×7.6 / ×6.8) · Crystal DMG transfer 3%',
      [['WB3 magic', 280000, -6.4, .1], ['WB3 physical', 300000, -8.5, .1], ['WB3 Abyssal Nightmare, magic', 280000, -6.4, .1, .5], ['WB3 Abyssal Nightmare, physical', 300000, -8.5, .1, .5]]]];

  // Rezin's v1.3 sheet example: a full World Boss team. The tests check the sheet port against it; "Load sheet example" loads it.
  const sheetExample = () => ({
    // Laudia S3 at Lv100 5★ from the game tables: 30 hits of 34.7% ATK + 12,645. Books give skill power. mod/base/books are the sheet's form, legacy only.
    skill: { name: 'Laudia S3 Dance of the Desert', ratio: 10.41, flat: 379350, mod: 10.41, base: 377408, books: 2.5 },
    hit: { type: 'skill', crit: true, critAvg: 0, critStat: 0, ignoresDef: false, stacks: 1, skillPower: 0, bookPower: .5, skillPowerFlat: 0 },
    target: { atkLv: 80, defLv: 80, defBuff: 0, pctPen: 0, weakness: 0, tough: 0, critTaken: 0, critRes: 0, dmgRed: 0, race: '',
      defFlat: 0, boss: '', kind: '' },  // defFlat: the flat part of the target's DEF; boss/kind: set by a Bosses-tab Use (P or M)
    // Velkazar: breaks so far, 'during a break' (8 s), and where DMG taken starts (0: game files, 1: faber's post)
    velk: { breaks: 0, brk: 0, start: 0 },
    // Maya's Seves: snap 1 = summoned while Maya has the buffs set here (his base = her battle ATK), 0 = summoned with none
    // of her battle buffs on (his base = her ATK before battle)
    seves: { snap: 1 },
    atk: { base: 24688, uw: 140520, sw: 190422, wRune: .75, a1Line: .32, a1Ench: .04, a1Rune: .11, a2Line: .32, a2Ench: .04, a2Rune: .11,
      ut1: .14, ut2: .14, ut3: .14, ut4: .14, accAtk: 46659, accLine: .32, accEnch: .08, orbLine: .32, orbEnch: .04 },
    crit: { base: .3, wRune: 0, a1Line: 0, a1Ench: .04, a1Rune: 0, a2Line: 0, a2Ench: .04, a2Rune: 0,
      ut1: .28, ut2: .28, ut3: 0, ut4: 0, accLine: 0, accEnch: 0, orbLine: 0, orbEnch: 0 },
    pet: { atk: .125, flat: 1200, pen: 95, aspd: 0 },  // the v1.3 sheet's pet row: legacy only (SPRK removed pet stats; Raider Growth takes its place)
    classAtk: .24, guildAtk: .1, bossAmp: 0,
    raider: { atk: .125, flat: 1200, pen: 95, aspd: 95, content: '', step: 6 },  // Raider Growth Buff, every option at max (see RAIDER_DMG); content: what you fight, for content-only DMG; step: its DMG dealt node, -1 locked, 0 unlocked, 1-6 enhanced
    team: {
      flat: [75000, 1595899, 0, 170976, 7322345, 3763671, 75000, 0, 0, 0],
      atk: [1.05, .8, .25, .15, .5, .4, .8, .45, 1.55, .2],
      cdmg: [1, 0, .7, 1.5, .5, 1.2, 3.18, .8, 1.6, 0],
      amp: [.5, .55, 0, .75, 0, .4, .78, .59, .5, 0],
      dmg: [0, 0, 0, 0, 0, .3, 0, .3, 0, 0],
      nonHero: [1.1, 1.3, 1.15, 1, 1, 1, 1, 1.25, 1.125, 1],
      boss: [1, 1.2, 1.3325, 1.75, 1, 1, 1, 1, 1.25, 1],
      ignoreDef: Array(10).fill(0), cont: Array(10).fill(0), aa: Array(10).fill(1) },
    art4: { atk: 1.75, cdmg: 0 },
    aa: Array(AA_BUFFS.length).fill(0),
    def: { shred: [.25, .3, 0, 0, 0, 0, 0, 0], pen: 1400, target: 725, flat: 0 },
    aspd: { sheet: 100000, buffs: [150, 0, 0, 0, 0, 0, 0, 0] },
    swap: { a: { atk: -.32, cdmg: .28 }, b: { atk: .32, cdmg: -.28 }, line: { atk: .32, cdmg: .28, n: 1 } },
    pris: { pdefBase: 7328, bracelet: 0, pdefGear: 67147, pdefGearPct: 1.34, pdefRunePct: .11,
      mdefBase: 8792, necklace: 0, mdefGear: 40928, mdefGearPct: 0, mdefRunePct: 0, sheetAtk: 1568927,
      petDefPct: .125, petDefFlat: 600,
      flat: [0, 0, 170976, 0, 3657462, 527201, 0], atk: [.92, .25, .15, .35, .5, 0, .2, .75, .1, .28], def: [.35, 0, 0, 0, 0, 0, 0, 0, .1] },
    vero: { stacks: 0 },
    annette: { sheetAtk: 1704671, flat: [0, 0, 0, 0, 0], atk: [.45, .2, .8, .1, .22] },
    lavril: { base: 0, gear: 4, rune: 1.38, uw: .75, ut2: .5, esker: 0, vero: .5, mechT2: .3, sheaSW: 0, sheaUT3: 0, artifact: .6, medUT: .5 },
    mediana: { sheetAtk: 1701655, ut4: 0, flat: [0, 0, 170976, 0, 527201, 0, 0], atk: [.85, .25, .15, .35, 0, 0, 1.2, 1.8, .1, .3] },
    may: { sheetAtk: 1691332, petAtk: .125, petFlat: 1200, stacks: 8, flat: [0, 0, 170976, 0, 0, 0, 0], atk: [.45, .25, .15, .35, .5, 0, .3, .8, .1, .3] },
    galg: { set: 0, wizSieg: 0, priAsc: 0, kniSieg: 0, archSieg: 0, pieces25: 0, atkAura: 0, cdmgAura: 0, time: 210, kind: 'phys' },
    tm: { time: 180, enemies: 1, hp95: 1, mana: .3, skillStacks: 10, battles: 1, pieces: 4, hero: 1, team: 1, skill: 1, aa: 0, dot: 0, ign: 0 },
    pick: { hero: 'Laudia', slot: 3, op: 0, level: 100, stars: 5, book: 3, hits: 30, stacks: 0, grow: '', parts: {} },
    rh: { id: [0, 0, 0, 0, 0], roll: [0, 0, 0, 0, 0] },  // Runehenge: rune item id per slot (Doh, Laz, Geb, Oth, Ans), Rune of Blasphemy roll as shown in game (29.3 for +29.3%; 0 = top roll)
    mods: { hero: '', n: {}, g: {}, k: {}, c: {}, t1: [], t2: [], enemies: 1, mana: 120, pdef: 0, mdef: 0, hp: 0, manaOrbs: 0, hpLost: 0, stk: {} },  // ticked hero modifiers, see modTotals
    art: { own: { n: '', s: 5 }, ally: Array.from({ length: 4 }, () => ({ n: '', s: 5 })) },  // artifacts (artTotals)
    sup: Array.from({ length: 7 }, () => ({ hero: '' })),  // support heroes picked for Ally 1-7, each with its own board (supTotals)
    // Buffs a skill puts on one ally (tools/hero_mods.py ONE_ALLY): 1 = your hero is that ally. p: the highest P.ATK
    // ally, m: the highest M.ATK ally, low: the lowest-HP ally.
    top: { p: 1, m: 1, low: 0 },
    // World Boss debuffs on your hero (GAME_CODE_FINDINGS, 2026-12-17), counted only while that boss is the content:
    // near = Xanadus S1, atkDown = Xanadus S2, protAtk = Protianus line attack
    wb: { near: 0, atkDown: 0, protAtk: 0 },
  });

  // A blank sheet for people to fill in: every stat, buff and support value is 0 (×1 for the multiplying rows).
  // Kept: the picked hero and skill, the two levels, gear-line sizes and the fight settings (TM, Galgoria), which
  // are choices rather than stats. The tests use sheetExample().
  const defaults = () => {
    const S = sheetExample(), zero = o => { for (const k in o) {
      if (Array.isArray(o[k])) o[k] = o[k].map(() => 0); else if (typeof o[k] === 'number') o[k] = 0; else if (o[k] && typeof o[k] === 'object') zero(o[k]); } };
    zero(S.atk); zero(S.crit); zero(S.pet); zero(S.def); zero(S.aspd); zero(S.art4);
    ['pris', 'vero', 'annette', 'lavril', 'mediana', 'may'].forEach(k => zero(S[k]));
    S.classAtk = 0; S.guildAtk = 0; S.bossAmp = 0;
    TEAM_ROWS.forEach(([k, , kind]) => { S.team[k] = S.team[k].map(() => kind === 'mult' ? 1 : 0); });
    return S;
  };

  const penCurve = p => p <= 450 ? p / 1000 : p <= 1000 ? .45 + ((p - 450) / 100 * (67.5 - 45) / 550) : (900 - 900 * 1e6 / (2 * p * p + 1000 * p + 1e6)) / 1000;
  const shredCurve = s => s <= .5 ? s : -(-1000 + 1e9 / (2 * s * s * 1e6 + 1e6 * s + 1e6)) / 1000;
  const aspdCurve = a => a <= 1600 ? a / 1000 : a <= 2400 ? 1.6 + (a - 1600) / 2000 : (2500 - 2500 * 1e6 / (a * a - 733 * a + 1e6)) / 1000;

  /* ---- Game formula, after faber's sprk research (github.com/faberuser/sprk, docs/damage-formula.md) ---- */
  const defK = (atkLv, defLv) => Math.round(500 * Math.pow(1.047294, 3 * Math.min(atkLv, 80) - 2 * Math.min(defLv, 80) - 1));
  // Net DEF%/ATK% below −50% bends toward −100% (same curve as the sheet's shred rule, on the signed net value)
  const soften = m => m >= -.5 ? m : (-1000 + 1e9 / (2 * (m * 1000) ** 2 - 1000 * (m * 1000) + 1e6)) / 1000;
  const atkOf = (petAtk, pct, flat) => fl(petAtk * Math.max(1 + soften(pct), 0)) + flat;
  const penCap = x => Math.min(penCurve(Math.max(x, 0)), .9);
  // Crit chance (StatController.GiveDamage, faber's decode): Curve(Crit) − Curve(target Crit Resistance), 0–100%. Curves from
  // StatAttenuationTable, in tenths of a percent: Crit (StatType 5) linear to 150%, then x/2 + 75% to 175% at 200%, then
  // 200% − 200%·10⁶/(x² + 1500x + 10⁶); Crit Resistance (StatType 15) linear to 50%, then x/2 + 25%, then 100% − 100%·10⁶/(3x² + 10⁶).
  const critCurve = x => x <= 1500 ? x : x <= 2000 ? x / 2 + 750 : 2000 - 2000 * 1e6 / (x * x + 1500 * x + 1e6);
  const critResCurve = x => x <= 500 ? x : x <= 1000 ? x / 2 + 250 : 1000 - 1000 * 1e6 / (3 * x * x + 1e6);
  const critChance = (crit, res) => Math.min(Math.max((critCurve(Math.max(crit, 0)) - critResCurve(Math.max(res, 0))) / 1000, 0), 1);

  // One hit through the pipeline. Every step truncates, as the game's permille integer maths does.
  function hitDamage(p) {
    const steps = [], push = (l, m, v) => steps.push([l, m, v]), x = v => '×' + (+v.toFixed(4));
    const raw = fl(p.atk * p.ratio + p.flat); push('Raw: ATK × skill ratio + flat', '', raw);
    const defPct = soften(p.defBuff - p.shred);
    // Final DEF = base x (1 + soften(sum of %)) + sum of flat (StatController.MultAndAddStat): % shred never reaches a boss's
    // flat DEF (Velkazar 45,384 + 60,000). A DEF override (Velkazar's break: 20,000) replaces the final stat: no shred at all.
    const flatDef = Math.min(Math.max(+p.defFlat || 0, 0), p.targetDef);
    const tgtDef = p.defFixed ? p.defFixed : Math.max((p.targetDef - flatDef) * (1 + defPct) + flatDef - p.flatShred, 0);
    const penPts = Math.max(p.pen, 0) + tgtDef * p.pctPen, pen = penCap(penPts);
    const effDef = p.ignoresDef ? 0 : tgtDef * (1 - pen), K = defK(p.atkLv, p.defLv);
    const defMult = fl(20 + 980 * K / (K + effDef)) / 1000;
    let d = fl(raw * defMult); push('× DEF multiplier', x(defMult), d);
    const wt = 1 + p.weakness - Math.min(penCap(p.tough * 1000), 1);
    if (wt !== 1) { d = fl(d * wt); push('× (1 + weakness − tough)', x(wt), d); }
    const crit = 2 + p.cdmg + p.critTaken;
    if (p.crit) { d = fl(d * crit); push('× crit (2 + CDMG + CDMG taken)', x(crit), d); }
    // The Skill power stat skips normal attacks; skill-specific power (books, skill effects) does not.
    const sp = (p.type === 'aa' ? 0 : p.skillPower || 0) + (p.bookPower || 0), spFlat = p.type === 'aa' ? 0 : p.skillPowerFlat || 0;
    if (sp || spFlat) { d = fl(d * (1 + sp)) + spFlat; push('× skill power', x(1 + sp), d); }
    if (p.stacks > 1) { d = fl(d * p.stacks); push('× stacks', x(p.stacks), d); }
    if (d < fl(raw * .02)) { d = fl(raw * .02); push('raised to the 2% floor', '', d); }
    if (p.ignoresDef && p.ignoreDefPow !== 1) { d = fl(d * p.ignoreDefPow); push('× ignore-DEF power', x(p.ignoreDefPow), d); }
    if (p.type === 'dot' && p.dotPow !== 1) { d = fl(d * p.dotPow); push('× DoT power', x(p.dotPow), d); }
    d = fl(d * (1 + p.amp)); push('× (1 + AMP)', x(1 + p.amp), d);
    if (p.dmgRed) { d = fl(d * (1 - p.dmgRed)); push('× (1 − target DMG reduction)', x(1 - p.dmgRed), d); }
    if (p.boss !== 1) { d = fl(d * p.boss); push('× boss DMG', x(p.boss), d); }
    if (p.nonHero !== 1) { d = fl(d * p.nonHero); push('× non-hero DMG', x(p.nonHero), d); }
    if (p.race && p.race !== 1) { d = fl(d * p.race); push(`× DMG vs ${p.raceName}s`, x(p.race), d); }
    if (p.type === 'aa' && p.aa !== 1) { d = fl(d * p.aa); push('× normal attack DMG', x(p.aa), d); }
    if (p.dmg !== 1) { d = fl(d * p.dmg); push('× %DMG effects', x(p.dmg), d); }
    if (p.extra && p.extra !== 1) { d = fl(d * p.extra); push('× TM bonus', x(p.extra), d); }
    return { steps, total: d, raw, defPct, tgtDef, penPts, pen, effDef, K, defMult, critMult: crit };
  }

  /* Damage transfer (Velkazar's Casket, Xanadus's Stones). PropagateDamage takes `taken` permille of the hit on the Casket/Stone
     (at EndOfFinal) and deals `share` permille of that to the boss through StatController.GiveDamage, as a new hit from the hero:
     the whole pipeline runs again with the hero as attacker. Its flags: Unavoidable and NoCritical (both); Velkazar's also
     IgnoreDefence and IgnoreModAttackByRace. GiveDamage's own rules for that hit (faber's decode):
       - skill power: only the hero's SkillPower stat (the op is not a normal attack); skill-specific power (books, perks) is
         looked up for the boss's own skill, so it doesn't apply;
       - DEF: the boss's DEF with the hero's penetration, unless IgnoreDefence (then × ignore-DEF power);
       - weakness/tough, AMP, the boss's DMG reduction, DMG-to-boss and DMG-taken effects apply again.
     Boss states while the link exists: Velkazar's 36% Casket only spawns while he is neutralized (Weakness +100%, skill 880170);
     Xanadus's link only lasts through [Abyssal Nightmare], which gives her Toughness +500 (skill 550340; 47% after the game's softening).
     B = r.hitBase (the Damage tab's setup, with the boss as the target). */
  const XFER = [
    { id: 'velk24', boss: 'Velkazar', target: 'Casket', taken: .7, share: .24, ign: true, noRace: true },
    { id: 'velk36', boss: 'Velkazar', target: 'Casket (neutralized)', taken: .7, share: .36, ign: true, noRace: true, weak: 1 },
    { id: 'xan', boss: 'Xanadus', target: 'Stone', taken: .9, share: .03, ign: false, tough: .5 },
  ];
  function transfer(B, hit) {
    return XFER.map(t => {
      const passed = fl(fl(hit * t.taken) * t.share);  // amount × taken / 1000, then × share / 1000, truncated
      const h = hitDamage({ ...B, atk: 1, ratio: 0, flat: passed, crit: false, stacks: 1, type: 'skill', bookPower: 0, extra: 1,
        ignoresDef: t.ign, weakness: B.weakness + (t.weak || 0), tough: B.tough + (t.tough || 0),
        nonHero: t.noRace ? 1 : B.nonHero, race: t.noRace ? 1 : B.race });
      return { ...t, passed, keeps: hit - fl(hit * t.taken), total: h.total, steps: h.steps };
    });
  }

  /* Hero picker: one damage part of a skill at a level and star grade, from the decoded game tables (heroes.js).
     Game: value + floor(floor(F × LevelFactor(type, level) / 1000) × StarFactor / 1000), ratio in permille. */
  /* Hits a part lands: its own count from the skill text (o.n), else the skill's. */
  /* A part that only hits one race: o.race 'Dragon', or '!Hero' (any non-Hero, so every raid boss). Target race '' = other. */
  const raceOK = (o, race) => !o || !o.race || (o.race[0] === '!' ? !o.race.slice(1).split('|').includes(race || 'Other') : o.race.split('|').includes(race || ''));
  const partHits = (s, i) => { const o = s.ops[Math.min(+i || 0, s.ops.length - 1)]; return (o && o.n) || s.hits; };
  const stackInfo = (s, o, p) => {
    const selfish = o.st === 'self' || /same (?:target|enemy)/i.test(s.desc || '');
    // cap: the state's MaxStack (StateTable). At the cap a new stack replaces the oldest (OverflowRule Replace), so the count stays there.
    const cap = o.stCap || Infinity;
    return { ps: o.ps / 1000, source: o.st, cap: o.stCap || null, start: Math.min(cap, Math.max(0, +p.stacks || 0)), grow: p.grow == null || p.grow === '' ? selfish : !!+p.grow, growDefault: selfish };
  };
  // stats: the hero's P.DEF, M.DEF and Max HP (the modifier card's fields), for parts worth a share of one (Clause S2)
  /* A part as the hero's gear changes it. sel = the hero modifier picks (sel.n[i] = star + 1 of row i, 0 = not owned).
     rs: an extra hit's ratio by the star on its row (xh); 5★ while not owned, so the picker still shows a number.
     gs: a ratio a gear sets by star, only while that gear is owned (Chase UT2 on S2's per-second hit).
   psG: a per-stack ratio a gear adds (Cleo UW: +3-7.5% ATK per Ember stack), only while that gear is owned. */
  function gearPart(h, o, sel = {}) {
    const n = i => +((sel.n || {})[i]) || 0;
    let r = o;
    if (o.rs && o.xh != null) { const k = n(o.xh); r = { ...r, r: o.rs[k ? Math.min(k - 1, 5) : 5] }; }
    if (o.gs) { const k = n(o.gs.xh); if (k) r = { ...r, r: o.gs.vs[Math.min(k - 1, 5)], rf: null }; }  // a part a gear sets by star (Chase UT2)
    if (o.psG && h) { const i = h.mods.findIndex(m => m.src === o.psG.src), k = i < 0 ? 0 : n(i);
      if (k) r = { ...r, ps: o.psG.vs[Math.min(k - 1, 5)], st: o.psG.st }; }
    return r;
  }
  function heroSkill(D, p, stats = {}) {
    const h = D.heroes.find(x => x.name === p.hero), s = h && h.skills.find(x => x.slot === +p.slot);
    if (!s) return null;
    const o = gearPart(h, s.ops[Math.min(+p.op || 0, s.ops.length - 1)], stats), L = Math.max(1, Math.min(200, +p.level || 1)), sf = h.stars[Math.max(1, Math.min(5, +p.stars || 5)) - 1];
    const sc = (v, fac) => !fac ? v : v + fl(fl(fac[1] * (fac[0] === 9999 ? L * 1000 : (D.factors[fac[0]] || [])[L] || 0) / 1000) * sf / 1000);
    // Books are per part in the game tables (part 0 = the whole skill); older data has only the skill's list.
    const hits = Math.max(1, +p.hits || 1), bl = o.bk || s.books, books = +p.book > 0 ? (bl[+p.book - 1] || 0) : 0;
    const ratio = (o.rs ? o.r : sc(o.r, o.rf)) / 1000, flat = sc(o.f, o.ff) + (o.stat ? fl((o.sr || 0) * (o.stat === 'adef' ? ((+stats.pdef || 0) + (+stats.mdef || 0)) / 2 : +stats[o.stat] || 0)) : 0);
    // Stacking parts: each hit deals (ratio + perStack × stacks on the target). stacks = the count at the first hit;
    // grow = each hit of this part adds one before the next (Laudia's blades). Default grow: the part's own stacks, or
    // skill text about hitting "the same target/enemy".
    const st = o.ps ? stackInfo(s, o, p) : null;
    const byHit = st ? Array.from({ length: hits }, (_, k) => ratio + st.ps * Math.min(st.cap || Infinity, st.start + (st.grow ? k : 0))) : null;
    const total = byHit ? byHit.reduce((a, b) => a + b, 0) : ratio * hits;
    // flags from the tables: ign = the part skips DEF; cond = it only fires while a condition holds (marks, HP...)
    // dot = damage over time: each tick is one hit, ticks can't crit (NoCritical in the tables), 'Continuous DMG' boosts it
    return { hero: h, skill: s, part: o, perHit: { ratio: byHit ? byHit[0] : ratio, flat }, ratio: total, flat: flat * hits, hits, books,
      ignoresDef: !!o.ign, conditional: !!o.cond, dot: !!o.dot, aa: !!o.aa, noCrit: !!o.nc, stat: o.stat || null, stack: st, byHit, base: ratio };
  }

  /* Hero modifiers (perks, UW, UT, passives) read from the game's operations by tools/hero_mods.py.
     sel.n[i] = how many of mod i: 0 off, 1 on, more = stacks; for UW/UT it is the star + 1 (0 = not owned).
     Returns totals in engine terms for the picked skill part, and one line per ticked mod for the breakdown. */
  // A modifier value that grows with skill level (vf = [factor type, base]) scales like a damage part's flat value:
  // + base × level factor × star factor, for the picked hero's level and stars.
  function scaleMod(D, pick, v, vf) {
    if (!vf) return v;
    const h = D.heroes.find(x => x.name === pick.hero); if (!h) return v;
    const L = Math.max(1, Math.min(200, +pick.level || 1)), sf = h.stars[Math.max(1, Math.min(5, +pick.stars || 5)) - 1];
    const f = vf[0] === 9999 ? L * 1000 : ((D.factors || {})[vf[0]] || [])[L] || 0;
    return v + fl(fl(vf[1] * f / 1000) * sf / 1000);
  }
  // ctx.atk: the hero's stat ATK, for buffs worth a share of the caster's own ATK ($ByPhysicalAttack). P.DEF, M.DEF and
  // Max HP come from the modifier card's fields.
  // A stacking mod's cap for one effect kind (or its highest), after the gear that raises it: set = the new cap (by the
  // gear's star when a list), add = extra stacks. Gear counts once owned (sel.n = star + 1); a T3 perk once picked.
  function stackCap(h, m, sel, kind) {
    const base = kind ? m.stk[kind] : Math.max(...Object.values(m.stk));
    return (m.capBy || []).reduce((c, b) => {
      const t3 = /^t3s\d[ld]$/.test(b.src), gi = h.mods.findIndex(x => x.src === b.src);  // a T3 perk counts when picked
      const n = t3 ? ((sel.g || {})[b.src.slice(0, 4)] === b.src.slice(-1) ? 1 : 0) : gi < 0 ? 0 : +((sel.n || {})[gi]) || 0;
      if (!n || (b.k && kind && b.k !== kind)) return c;  // b.k: a cap for one effect kind only (May T3 S1 dark: non-Hero DMG)
      return b.set != null ? (Array.isArray(b.set) ? b.set[Math.min(n - 1, b.set.length - 1)] : b.set) : c + (b.add || 0);
    }, base);
  }
  const TEAM_DEBUFF = new Set(['weak', 'mweak', 'pweak', 'defDown', 'defFlat']);
  // Support heroes picked for the Team buffs ally columns (S.sup[0..6] = Ally 1..7): each one's board (same shape as S.mods)
  // read from heroes.js. ATK-scaling buffs use that support's ATK in battle: typed, or worked out from its sheet ATK,
  // Raider Growth (as for your hero) and the %ATK and flat ATK buffs it has in battle (supAtk).
  const supAtk = (sel, Ra = {}) => +sel.atk || (+sel.sheetAtk ? fl(fl(+sel.sheetAtk * (1 + (+Ra.atk || 0)) + (+Ra.flat || 0)) * (1 + (+sel.atkPct || 0)) + (+sel.atkFlat || 0)) : 0);
  /* Artifacts that change damage, from the game tables (EquipItemTable PartType 5 -> EquipOptionTable -> one skill per star,
     80000xxx-80010xxx; values for stars 0-5 from the item text, checked against the 5-star skill's operations).
     to: who it lands on. self = the wearer; all = every ally; top = the ally with the highest ATK (taken to be the damage
     dealer); topX = the highest-ATK allies other than the wearer; enemy = a debuff on the target.
     c: a condition (an on/off switch, `off` = starts off); stk: stacks (per-stack values; max by star). Pen and crit in points. */
  const S6 = (...v) => v, PCT = a => a.map(x => x / 100);
  const ARTIFACTS = [
    ['Ancient God King\'s Coin', [['atk', 'self', PCT([20, 24, 29, 35, 42, 50])], ['cdmg', 'self', PCT([20, 24, 29, 35, 42, 50])]]],
    ['Abyssal Crown', [['atk', 'top', PCT([30, 36, 43, 52, 63, 75])]], { c: 'from 30 sec into the battle' }],
    ['Heart of the Abyss', [['atk', 'top', PCT([8, 10, 12, 14, 17, 20])]], { c: 'first 100 sec of each battle', stk: { max: 5, def: 1, what: 'battles (waves) started' } }],
    ['Hero\'s Plaque of Appreciation', [['cdmg', 'topX', PCT([50, 60, 70, 80, 90, 100])]], { c: 'from 30 sec into the battle' }],
    ['Apocalypsion\'s Tear', [['atk', 'all', PCT([12, 14, 17, 21, 25, 30])], ['cdmg', 'all', PCT([24, 28, 34, 42, 50, 60])]], { c: '1 enemy, or more than 5' }],
    ['Academic Achievement Award', [['atk', 'all', PCT([8, 10, 12, 14, 17, 20])]]],
    ['Honorary Medal', [['atk', 'all', PCT([7.5, 9, 10.5, 12, 13.5, 15])]]],
    ['Pumpkin-Stuck Evil Spirit', [['atk', 'all', PCT([20, 24, 29, 35, 42, 50])]], { c: '1 enemy' }],
    ['New Year\'s Fanfare', [['atk', 'all', PCT([5, 6, 7.2, 8.6, 10.4, 12.5])]], { c: 'first 20 sec of each battle', off: 1 }],
    ['Heart Cotton Candy', [['atk', 'top', PCT([10, 12, 14, 17, 21, 25])]], { c: 'first 20 sec of each battle', off: 1 }],
    ['Abyssal Breath', [['nonHero', 'topX', PCT([5, 6, 7.2, 8.6, 10.4, 12.5])]]],
    ['Vase of Sacrifice', [['atk', 'all', PCT([30, 36, 43, 51, 63, 75])]], { c: 'after the wearer takes 50 hits, on one random ally, 10 sec', off: 1 }],
    ['Feather of Sacrifice', [['weak', 'enemy', PCT([10, 12, 14, 17, 21, 25])]], { c: 'first 120 sec, on the boss' }],
    ['Infernal Whip', [['weak', 'enemy', PCT([10, 12, 14, 17, 21, 25])]], { c: '5 sec after each 8-sec attack', stk: { max: 25, def: 0, what: 'attacks so far', per: PCT([.4, .5, .6, .7, .8, 1]) } }],
    ['Earth Storm', [['weak', 'enemy', PCT([12, 14, 17, 21, 25, 30])]], { c: '10 sec after the wearer is CC\'d, enemies near them', off: 1 }],
    ['Juno\'s Special Dessert', [['weak', 'enemy', PCT([10, 12, 14, 17, 21, 25])]], { c: '20% chance when the wearer is hit, 5 sec', off: 1 }],
    ['Otherworldly Sword', [['amp', 'self', S6(.005, .005, .005, .005, .005, .005)], ['cdmg', 'self', S6(.005, .005, .005, .005, .005, .005)]],
      { c: 'HP above 25% (drains 4-10% of current HP a sec)', stk: { max: [50, 60, 70, 80, 90, 100], def: 0, what: 'seconds of stacking' } }],
    ['Infernal Greatsword', [['pen', 'self', S6(300, 360, 430, 520, 630, 750)], ['cdmg', 'self', PCT([30, 36, 43, 52, 63, 75])]]],
    ['Infernal Gate', [['amp', 'self', PCT([6, 7.2, 8.6, 10.5, 12.5, 15])], ['nonHero', 'self', PCT([6, 7.2, 8.6, 10.5, 12.5, 15])]]],
    ['Book of the Mad', [['amp', 'self', PCT([14, 17, 21, 25, 30, 35])]]],
    ['Angry Pumpkin Head', [['amp', 'self', PCT([10, 12, 14, 17, 20, 25])]]],
    ['Christmas Tree of Holy Night', [['cdmg', 'self', PCT([50, 60, 72, 87, 105, 125])]]],
    ['Fancy Traditional Pendant', [['crit', 'self', S6(100, 120, 140, 170, 210, 250)], ['cdmg', 'self', PCT([20, 24, 29, 35, 42, 50])]]],
    ['Tarot Card of Loss', [['crit', 'self', S6(-150, -180, -210, -260, -310, -375)], ['atk', 'self', PCT([30, 36, 43, 52, 63, 75])]]],
    ['Honorary Trophy', [['atk', 'self', PCT([25, 30, 35, 40, 45, 50])], ['crit', 'self', S6(250, 300, 350, 400, 450, 500)]]],
    ['Earth Core', [['atk', 'self', PCT([10, 12, 14, 17, 20, 25])]]],
    ['Blessing of Earth', [['atk', 'self', PCT([40, 48, 58, 69, 83, 100])]], { c: '1 enemy' }],
    ['Earth Fortress', [['boss', 'self', PCT([10, 12, 14, 17, 21, 25])]], { c: '1 enemy' }],
    ['Nail Ornament of the Deep', [['boss', 'self', PCT([20, 24, 29, 35, 42, 50])]], { c: 'first 200 sec of each battle (DEF fixed to 0)' }],
    ['Trident of the Deep', [['atk', 'self', PCT([30, 36, 44, 53, 63, 75])], ['crit', 'self', S6(200, 240, 290, 350, 420, 500)]], { c: '15 sec after every 100 hits dealt', off: 1 }],
    ['Pendulum of Fantasy', [['atk', 'self', PCT([10, 12, 14, 17, 21, 25])]], { stk: { max: 5, def: 1, what: 'battles (waves) started' } }],
    ['New Year\'s Fireworks', [['atk', 'self', PCT([5, 6, 7.2, 8.6, 10.4, 12.5])]], { c: 'first 60 sec of each battle', off: 1 }],
    ['Primer for the Heroes', [['atk', 'self', PCT([30, 36, 43, 51, 62, 75])]], { c: 'HP at 20% or below', off: 1 }],
    ['Drinking Horn of Ancient Cow', [['atk', 'self', PCT([10, 12, 14, 17, 20, 25])]], { c: '10% chance on a normal attack, 10 sec', off: 1 }],
    ['Assassin\'s Veil', [['atk', 'self', PCT([1, 1.2, 1.4, 1.7, 2.1, 2.5])]], { stk: { max: 20, def: 0, what: 'dodges' } }],
    ['The Ancient Scope', [['crit', 'self', S6(400, 480, 570, 690, 830, 1000)]], { c: 'Mana full, then 10 sec every 20 sec', off: 1 }],
    ['Fantastic Hybrid Animals', [['nonHero', 'self', PCT([12, 14, 17, 21, 25, 30])]], { c: 'first 200 sec' }],
    ['LuLu\'s Necklace', [['nonHero', 'self', PCT([20, 24, 28, 34, 42, 50])]], { c: 'first 30 sec', off: 1 }],
    ['Treasure Hunt Capsule', [['nonHero', 'self', PCT([1, 1.2, 1.4, 1.7, 2.1, 2.5])]], { stk: { max: 10, def: 1, what: 'battles (waves) started' } }],
    ['Golem\'s Fuel', [['nonHero', 'self', PCT([10, 12, 14, 17, 21, 25])]]],
    ['Dragon\'s Doomstone', [['nonHero', 'self', PCT([10, 12, 14, 17, 21, 25])], ['race', 'self', PCT([18, 21.5, 24.6, 29.1, 34.8, 40]), 'Dragon']]],
    ['Mask of Draconic', [['race', 'self', PCT([40, 48, 57, 69, 83, 100]), 'Draconian']]],
  ].map(([n, fx, o = {}]) => ({ n, fx: fx.map(([k, to, v, race]) => ({ k, to, v, race })), ...o }));
  const ART_TEAM = new Set(ARTIFACTS.filter(a => a.fx.some(e => e.to !== 'self')).map(a => a.n));
  /* S.art = { own: {n, s, on, stk}, ally: [{n, s, on, stk} x4] }: the damage dealer's artifact and allies' artifacts.
     An effect that "does not stack with other similar effects cast by allies" counts once: one copy of each artifact. */
  function artTotals(S, race) {
    const A = S.art || {}, T = { atk: 0, cdmg: 0, amp: 0, boss: 0, nonHero: 0, pen: 0, crit: 0, race: 0, weak: 0, lines: [], X: { boss: 1, nonHero: 1, race: 1 } }, seen = new Set();
    [['own', A.own], ...(A.ally || []).map(x => ['ally', x])].forEach(([who, x]) => {
      const a = x && ARTIFACTS.find(q => q.n === x.n); if (!a || seen.has(a.n)) return;
      if (a.c && !(x.on == null ? !a.off : +x.on)) return;
      const s = Math.max(0, Math.min(5, Math.round(x.s == null ? 5 : +x.s))), max = a.stk ? [].concat(a.stk.max)[Math.min(s, [].concat(a.stk.max).length - 1)] : 0;
      const n = a.stk ? Math.max(0, Math.min(max, Math.round(x.stk == null ? a.stk.def : +x.stk))) : 1;
      let used = false;
      a.fx.forEach(e => {
        if (who === 'own' ? e.to === 'topX' : e.to === 'self') return;
        if (e.race && e.race !== race) return;
        const per = a.stk && a.stk.per ? a.stk.per[s] : 0;
        const v = a.stk && a.stk.per ? e.v[s] + per * n : e.v[s] * n;
        T[e.k] += v; if (e.k in T.X) T.X[e.k] *= 1 + v; used = true;
      });
      if (used) { seen.add(a.n); T.lines.push(a.n); }
    });
    return T;
  }

  function supTotals(D, S) {
    const out = [], top = S.top;
    const held = new Set(D && S.mods ? modTotals(D, S.pick, S.mods, { top }).t2 : []);
    (S.sup || []).forEach((sel, i) => {
      if (!sel || !sel.hero || !D) return;
      const atk = supAtk(sel, S.raider);
      const M = modTotals(D, S.pick, sel, { support: sel.hero, atk, race: (S.target || {}).race || '', top, t2held: new Set(held) });
      M.t2.forEach(x => held.add(x));
      out.push({ col: i + 1, hero: sel.hero, atkUsed: atk, M });
    });
    return out;
  }
  /* Rows tools/row_cleanup.py hid (hide, into = the row that holds the same game state now): a save made before the
     cleanup may still tick the hidden row. Its count moves to that row (the larger of the two counts), so old saves
     keep their value and the hidden row never counts on its own. mutate: write into sel (the page's own state). */
  function foldRows(h, sel, mutate) {
    if (!h || !sel || !h.mods.some(m => m.hide)) return sel;
    const out = mutate ? sel : { ...sel, n: { ...(sel.n || {}) }, k: { ...(sel.k || {}) } };
    out.n = out.n || {}; out.k = out.k || {};
    h.mods.forEach((m, i) => { if (!m.hide || m.into == null) return;
      for (const f of ['n', 'k']) { const v = out[f][i]; if (v == null || v === '') continue;
        if (+v > (+out[f][m.into] || 0)) out[f][m.into] = v; delete out[f][i]; } });
    return out;
  }
  function modTotals(D, pick, sel, ctx = {}) {
    // X: DMG vs bosses / non-heroes / one race as the game applies them. Each op is its own IAttackModifier
    // (ModAttackByBoss / ModAttackByRace: amount x (1000 + v x stacks) / 1000, one after another), so effects multiply;
    // the sums (boss, nonHero, race) stay for the cards. Meter log 2026-12-19: Yanne vs Tersio x14.04 = her own x4.4275 x team x3.171.
    const T = { atk: 0, atkFlat: 0, cdmg: 0, pen: 0, amp: 0, boss: 0, nonHero: 0, race: 0, weak: 0, shred: 0, flatShred: 0, sp: 0, ign: false, lines: [], partOn: false, t2: [], satk: 0, sm: false, X: { boss: 1, nonHero: 1, race: 1 } };
    // ctx.support: a support hero's board (sel) counted on the damage dealer's hit (pick): only its team buffs and its
    // debuffs on the enemy, with magic/physical from the damage dealer's part.
    const dd = D && D.heroes.find(x => x.name === pick.hero), s = dd && dd.skills.find(x => x.slot === +pick.slot);
    const h = ctx.support ? D.heroes.find(x => x.name === ctx.support) : dd;
    if (!h || !s || !sel || sel.hero !== h.name) return T;
    sel = foldRows(h, sel);
    const part = s.ops[Math.min(+pick.op || 0, s.ops.length - 1)], magic = part.kind === 'magic' || (part.kind === 'state' && dd.dmg === 'magic'), enemies = Math.max(1, +sel.enemies || 1);
    const isPart = e => e.part === part.op || (part.same || []).includes(e.part);  // same = identical copies merged into this part
    // A summon's hit (Seves, part.sm): his ATK % is his own ('satk'); DMG vs a race is a damage modifier on Maya, not a stat,
    // so it isn't in the stats he copies (his own, who: 'summon', counts).
    T.sm = !!part.sm && !ctx.support;
    const scaled = (v, vf) => scaleMod(D, ctx.support ? { ...pick, hero: h.name } : pick, v, vf);  // a support: its own star table, at your hero's level and stars
    const mana = Math.max(0, sel.mana == null || sel.mana === '' ? 120 : +sel.mana || 0);  // Mana Recovery/Sec, for $ByTargetMpOnTime
    const stat = k => Math.max(0, k === 'atk' ? +ctx.atk || 0 : +sel[k] || 0);
    // one-ally buffs: they reach the damage dealer only if it is that ally; 'ex' (a Friend target) never the caster itself
    const top = { p: 1, m: 1, low: 0, ...(ctx.top || {}) }, reach = e => !(e.ex && !ctx.support) && !!+top[e.one];
    // Class T2 team perks (Moral Rise, Amplified Gunpower, Eagle Eye): op 1 while the perk's state is off, op 2 while it is
    // on, so the first wearer gives op 1 and each later wearer op 2 (text: "only ... additional"). t2held: worn already.
    const t2held = ctx.t2held || new Set();
    const pct = k => Math.max(0, Math.min(100, +sel[k] || 0)) / 100;  // HP lost, % typed on the card
    const orbs = Math.max(0, Math.min(6, +sel.manaOrbs || 0)) / 6;  // the mana bar holds 6 orbs (seen in game)
    const stk = e => Math.max(0, Math.min(e.cap || 99, +((sel.stk || {})[e.stack]) || 0));  // a hero's own counter (Soul, Blade...)
    const val = (e, star) => e.perStack != null ? e.perStack * stk(e) : e.byStat === 'cdmg' ? e.r * stat('cdmg') / 100 : e.byStat ? fl(e.r * stat(e.byStat)) : e.manaRatio != null ? e.manaRatio * orbs : e.hpLost != null ? e.hpLost * pct('hpLost') : e.perEnemy != null ? e.perEnemy * enemies : e.perMana != null ? e.perMana * mana : e.vs && star != null ? (e.vs[star] ?? e.v) : scaled(e.v, e.vf);
    let rowSp = new Map(), curRow = -1;
    const pool = new Map();  // 'state|kind' -> row -> { e, v }
    const apply = (e, n, star, why) => {
      if ((e.who === 'other' && !ctx.support) || e.base) return;  // allies only, never the caster (OTHER_ALLY in tools/hero_mods.py): counts from an ally card; an add-on (counted with its base)
      if (e.one && !reach(e)) return;  // one ally's buff, and your hero isn't that ally
      if (e.cond === 'target is not a boss') return;  // every target here is a boss: the op's boss twin counts instead (Nicky SW 4%, not 2% + 4%)
      if (ctx.support && e.k !== 'on' && !(e.who === 'team' || e.who === 'other' || (!e.who && TEAM_DEBUFF.has(e.k)))) return;  // a support: team buffs and enemy debuffs only
      if (e.race && e.k !== 'race' && !raceOK(e, ctx.race)) return;
      if (e.onPart && !(e.skill === part.skill && isPart(e))) return;  // one damage part only (Rodina S1 book IV: Crit DMG +50%)  // only against one race (Yanne SW: +60% vs Dragons; 'Hero' = PvP)
      if (T.sm && (e.k === 'nonHero' || e.k === 'race') && e.who !== 'summon') return;
      const v = (val(e, star) + (addAt.get(e.at + '|' + e.k) || 0)) * n * boost(e);
      // one stack pool per game state (e.st, tools/row_cleanup.py): rows that put the same state on add nothing on top
      // of each other; the largest row's total for that state counts, once (see the pool pass after the rows)
      if (e.st) { const key = e.st + '|' + e.k, p = pool.get(key) || pool.set(key, new Map()).get(key), r = p.get(curRow) || p.set(curRow, { e, v: 0, n: 0 }).get(curRow);
        r.v += v; r.n = Math.max(r.n, n); if (why === 'set') r.set = true; return; }
      add(e, v, n, star);
    };
    const add = (e, v, n, star) => {
      switch (e.k) {
        case 'satk': if (T.sm) T.satk += v; break;
        case 'atk': T.atk += v; break; case 'atkFlat': T.atkFlat += v; break; case 'cdmg': T.cdmg += v; break;
        case 'pen': T.pen += v * 1000; break; case 'amp': T.amp += v; break;
        case 'boss': T.boss += v; T.X.boss *= 1 + v; break; case 'nonHero': T.nonHero += v; T.X.nonHero *= 1 + v; break;
        case 'race': if (e.race === ctx.race) { T.race += v; T.X.race *= 1 + v; } break;  // DMG to one race (Yanne: Dragons), only vs that target
        case 'weak': T.weak += v; break; case 'pweak': if (!magic) T.weak += v; break; case 'mweak': if (magic) T.weak += v; break;
        case 'defDown': if (e.type === 'def' || (e.type === 'mdef') === magic) T.shred += v; break;
        case 'defFlat': if (e.type === 'def' || (e.type === 'mdef') === magic) T.flatShred += v; break;  // flat DEF off the target
        // skill power is summed per copy of the part: identical copies (same) take the largest, as only one of them hits
        case 'sp': if (e.skill === part.skill && isPart(e)) rowSp.set(e.part, (rowSp.get(e.part) || 0) + v); break;
        case 'ign': if (e.skill === part.skill && isPart(e)) T.ign = true; break;
        case 'on': if (e.skill === part.skill && isPart(e)) T.partOn = true;
          (e.gives || []).forEach(g => { if (e.set || !setAt.has(g.at + '|' + g.k)) apply(g, n, star, e.set ? 'set' : undefined); }); break;
      }
    };
    // A part flagged off counts only once a ticked mod switches it on. If that part lives in another mod (a stack
    // buff), it counts there, times that mod's stacks; the switch's own copy ('gives') counts only when it doesn't.
    // 'l'/'d', 'ld' (T5 only: the game pairs light and dark only on T3 skill perks, CreatureData.IsHeroSkillTranscend), or the mod's number
    const picked = (m, i) => { const g = (sel.g || {})[m.group]; return (typeof g === 'string' && /^[ld]+$/.test(g) && g.includes(m.src.slice(-1))) || +g === i + 1; };
    const perk = (m) => { const nm = m.label.split(':')[0]; return ((sel[m.src] || [])).includes(nm) ? 1 : 0; };  // T1/T2: names picked on the board
    // a skill row another row replaces (m.unless = that passive's skill id) doesn't count while that row is on
    const replaced = m => m.unless && h.mods.some((x, j) => x.label.endsWith(`(skill ${m.unless})`) && count00(x, j));
    const count0 = (m, i) => replaced(m) ? 0 : count00(m, i);
    const count00 = (m, i) => m.hide ? 0 : m.src === 'book' ? 1 : m.group ? (picked(m, i) ? 1 : 0) : /^t[12]$/.test(m.src) ? Math.max(perk(m), +(sel.n || {})[i] || 0) : +(sel.n || {})[i] || 0;
    // soul weapon advancements (sw1, sw2) change the cast: they count only while the cast row (sw) is on
    const swOn = h.mods.some((m, i) => m.src === 'sw' && count0(m, i));
    // a row 'with' another counts exactly when that row does (Erze: Advancement 2's max-stack bonus)
    const count = (m, i) => { if (m.with) { const j = h.mods.findIndex(x => x.src === m.with); return j >= 0 && count(h.mods[j], j) ? 1 : 0; }
      return /^sw\d$/.test(m.src) && !swOn ? 0 : count0(m, i); };
    const enabled = new Set(), inMods = new Set();
    // A ticked mod can also switch another skill off (Hilda [Void Frenzy] turns off her mana penetration), or set a
    // part to 0 (Hilda T3 S4 dark: "the DEF Penetration Boost no longer applies"): those parts then count nowhere.
    // A gear that switches a part on and also sets its value by star (Gau UT2: Crit DMG 20-50%) counts the set value only.
    const disabled = new Set(), zeroed = new Set(), setAt = new Set(), setV = new Map();
    h.mods.forEach((m, i) => m.fx.forEach(e => { inMods.add(e.at); if (!count(m, i)) return;
      if (e.k === 'on') { enabled.add(e.skill + ':' + e.part); if (e.set && e.gives && e.gives.every(g => !g.v)) e.gives.forEach(g => zeroed.add(g.at)); if (e.set) (e.gives || []).forEach(g => { setAt.add(g.at + '|' + g.k); setV.set(g.at + '|' + g.k, { g, star: (m.src === 'uw' || /^ut\d/.test(m.src)) ? count(m, i) - 1 : null }); }); }
      if (e.k === 'disable') disabled.add(String(e.skill)); }));
    const gone = e => e.at && (zeroed.has(e.at) || disabled.has(e.at.split(':')[0]));
    // Skill power aimed at a buff's own operation scales that buff, as the game scales the operation's value:
    // Epis UT4 "ATK boost +50%" makes her S4 ATK buff ×1.5. (Aimed at a damage part, it is skill power: case 'sp'.)
    const spAt = new Map();
    h.mods.forEach((m, i) => { const n = count(m, i); if (!n) return; const gear = m.src === 'uw' || /^ut\d/.test(m.src);
      const walk = fx => fx.forEach(e => { if (e.k === 'on') { if (enabled.has(e.skill + ':' + e.part) || !e.off) walk(e.gives || []); return; }
        if (e.k !== 'sp' || e.off || (e.v == null && e.perStack == null)) return; const k = e.skill + ':' + e.part;
        spAt.set(k, (spAt.get(k) || 0) + (e.perStack != null ? val(e) : e.vs && gear ? (e.vs[n - 1] ?? e.v) : e.v)); });
      walk(m.fx); });
    const boost = e => e.at && e.k !== 'sp' && e.k !== 'on' && spAt.has(e.at) ? 1 + spAt.get(e.at) : 1;
    T.boostAt = Object.fromEntries(spAt);  // for the modifier card: a buff shown at its boosted value
    // A gear that adds to another effect's value (ModSkill: Viska UT2 −20% more M.DEF, Seria UT4 +1.5% per stack) has
    // base = that effect. The amount joins the base effect wherever it counts: only while it is on, times its stacks.
    const addAt = new Map();
    h.mods.forEach((m, i) => { const n = count(m, i); if (!n) return; const gear = m.src === 'uw' || /^ut\d/.test(m.src);
      m.fx.forEach(e => { if (!e.base || e.v == null) return; const k = e.base + '|' + e.k;
        addAt.set(k, (addAt.get(k) || 0) + (e.vs && gear ? (e.vs[n - 1] ?? e.v) : e.v)); }); });
    h.mods.forEach((m, i) => {
      const n = count(m, i); if (!n) return;
      const gear = m.src === 'uw' || /^ut\d/.test(m.src), star = gear ? n - 1 : null;
      // m.stk: only these effect kinds stack, each up to its cap (gear can raise it); the mod's other effects count once
      const cap = m.stk ? stackCap(h, m, sel) : m.max;
      const times = gear ? (cap ? Math.min(+((sel.k || {})[i] ?? cap), cap) : 1) : (m.stk ? Math.min(n, cap) : m.max || m.stack ? n : Math.min(n, 1));  // stacking UT: its own stack count; an on/off row counts once (an older save may hold more)
      const each = e => { if (!m.stk) return times; if (!(e.k in m.stk)) return Math.min(times, 1);
        const c = stackCap(h, m, sel, e.k), t = Math.min(times, c); return m.dblAtMax && t >= c ? t * 2 : t; };  // Glenwys UW: doubled at max
      // vsFrom: a passive's value picked by another item's star (Reina S4 Crit DMG by her UT4)
      const starOf = e => { if (!e.vsFrom) return star; const gi = h.mods.findIndex(x => x.src === e.vsFrom), g = gi < 0 ? 0 : count(h.mods[gi], gi); return g ? g - 1 : star; };
      // a row offering a choice (Kibera's UW: one of three swords) counts only the chosen option's effects
      const pick = m.choices ? m.choices[+((sel.c || {})[i] ?? m.choice ?? 0)] || m.choices[0] : null;
      const chosen = e => !pick || !m.choices.some(c => c.skills.includes(+e.at.split(':')[0])) || pick.skills.includes(+e.at.split(':')[0]);
      // a value another ticked mod sets (SetSkill: Kasel SW Advancement 1 makes the cast's ATK +30% into +50%) counts at the
      // set value, where the effect lives (so with its stacks); the setter's own copy then counts nothing
      rowSp = new Map(); curRow = i;
      const t2w = m.src === 't2' && m.fx.some(e => /^while a state is (on|off)$/.test(e.cond || '')), again = t2w && t2held.has(m.label);
      if (t2w) T.t2.push(m.label);
      m.fx.forEach(e0 => { if (t2w && /^while a state is (on|off)$/.test(e0.cond || '') && (e0.cond === 'while a state is on') !== again) return; const sx = e0.k !== 'on' && setV.get(e0.at + '|' + e0.k), e = sx ? { ...e0, v: val(sx.g, sx.star), vs: null, vf: null } : e0;
        if ((e.off && !enabled.has(e.at)) || gone(e) || !chosen(e)) return; if (e.k === 'on' && inMods.has(e.skill + ':' + e.part)) return apply({ ...e, gives: null }, each(e), starOf(e)); apply(e, each(e), starOf(e)); });
      if (rowSp.size) T.sp += Math.max(...rowSp.values());
      T.lines.push(m.label.split(':')[0] + (gear ? ` ${n - 1}★` : '') + (pick ? ` (${pick.name.split(':')[0]})` : '') + (times > 1 && (!pick || m.fx.some(e => m.stk && e.k in m.stk && chosen(e))) ? ` ×${times}` : ''));
    });
    // the pools: each state counts its largest row (a skill power part inside one, 'sp', never pools)
    // A row whose switch replaces the state's skill (SetSkill, Esker T3 S2 dark: 6926 -> 6927) holds the stacks the other
    // rows of the pool built: its per-stack value times their count.
    for (const p of pool.values()) {
      const most = Math.max(0, ...[...p.values()].filter(r => !r.set).map(r => r.n));
      let best = null;
      for (const r of p.values()) { const v = r.set && r.n && most > r.n ? r.v / r.n * most : r.v; if (!best || Math.abs(v) > Math.abs(best.v)) best = { e: r.e, v }; }
      if (best) add(best.e, best.v);
    }
    return T;
  }

  // Raider Growth Buff (TeamLevelBuffOptionTable, enhanced up to 6 times). TeamLevelTable grants an option at many team
  // levels and the same option comes back at several of them, so they add up. At team level 200 with every option at max:
  // Raider Growth (team level buff, TeamLevelBuffOptionTable): nodes open at team levels and are reinforced with gold from a
  // start value to a max. Fully reinforced at team level 200 they sum to ATK +12.5% (8 nodes), +1,200 (6), DEF Penetration
  // +95 and ATK Spd +95 (5 each), as the game's "Total Applied Buffs" popup shows (checked in game 2026-12-14), and "DMG
  // dealt" (ModAttackPower, counted as AMP) +3.5% in each kind of content (one node each; each World Boss its own), Guild
  // Conquest +1.5%. Not counted: the Arena-only ATK +8% nodes. The fields hold the popup's totals.
  // The game's text: "The option effect will be applied instantly upon unlock". A node counts everywhere unless its text
  // names a content (the DMG dealt and Arena nodes).
  const RAIDER_DMG = { tm: .035, dragon: .035, field: .035, shakmeh: .035, eclipse: .035, wb1: .035, wb2: .035, wb3: .035, wb: .035, guild: .015 };  // wb: older saves

  function compute(S, opt = {}) {
    const Ra = S.raider || {};
    // SPRK removed the pets' stats (the user, 2026-12-17): only Raider Growth (team level) adds stats before battle. It
    // takes the sheet's pet slot, so every hero's "ATK before battle" (an ally card's sheet ATK too) is sheet x (1 + %) + flat.
    if (!opt.legacy) S = { ...S, pet: { atk: +Ra.atk || 0, flat: +Ra.flat || 0, pen: 0, aspd: 0 }, may: { ...S.may, petAtk: +Ra.atk || 0, petFlat: +Ra.flat || 0 } };
    // picked support heroes: their team buffs join their ally column (on top of anything typed there)
    const SUP = !opt.legacy && opt.heroes ? supTotals(opt.heroes, S) : [];
    if (SUP.length) {
      const team = Object.fromEntries(Object.entries(S.team).map(([k, v]) => [k, v.slice()]));
      SUP.forEach(({ col, M }) => { const add = (k, v) => { team[k][col] = (+team[k][col] || 0) + v; };
        add('flat', M.atkFlat); add('atk', M.atk); add('cdmg', M.cdmg); add('amp', M.amp); const mul = (k, f) => { team[k][col] = (+team[k][col] || 1) * f; }; mul('boss', M.X.boss); mul('nonHero', M.X.nonHero); });
      S = { ...S, team };
    }
    // artifacts: their ATK / CDMG / AMP / boss / non-hero join the Artifacts column; pen, crit, race and debuffs go below
    const ART = opt.legacy ? null : artTotals(S, (S.target || {}).race || '');
    if (ART && ART.lines.length) {
      const team = Object.fromEntries(Object.entries(S.team).map(([k, v]) => [k, v.slice()]));
      ['atk', 'cdmg', 'amp'].forEach(k => { team[k][8] = (+team[k][8] || 0) + ART[k]; }); ['boss', 'nonHero'].forEach(k => { team[k][8] = (+team[k][8] || 1) * ART.X[k]; });
      S = { ...S, team };
    }
    const r = computeSheet(S, opt);
    if (opt.legacy) return r;
    r.sup = SUP; r.teamEff = S.team; r.art = ART;
    const SD = SUP.reduce((a, { M }) => ({ weak: a.weak + M.weak, shred: a.shred + M.shred, flatShred: a.flatShred + M.flatShred, pen: a.pen + M.pen, race: a.race + M.race, raceX: a.raceX * M.X.race }),
      { weak: ART ? ART.weak : 0, shred: 0, flatShred: 0, pen: ART ? ART.pen : 0, race: ART ? ART.race : 0, raceX: ART ? ART.X.race : 1 });  // their debuffs on the enemy, and team pen (artifacts' too)
    // the content's DMG dealt node at its enhance step (pets.js; 0.7% unlocked to 3.5% at +6, Guild Conquest 0.3% to 1.5%)
    const node = (opt.pets || root.KR_PETS || { raider: { content: [] } }).raider.content.find(c => c.k === 'amp' && c.content === Ra.content);
    const step = Ra.step == null || Ra.step === '' ? 6 : Math.round(+Ra.step);
    const raAmp = step < 0 ? 0 : node && node.steps ? node.steps[Math.min(step, node.steps.length - 1)] : RAIDER_DMG[Ra.content] || 0;
    r.raider = { atk: +Ra.atk || 0, flat: +Ra.flat || 0, pen: +Ra.pen || 0, aspd: +Ra.aspd || 0, amp: raAmp };
    // ATK speed (StatController, faber's decode): Raider Growth is ModAttackSpeed, a flat add to the stat before battle;
    // skill buffs are ModAttackSpeedR, a % of that: (sheet + raider) x (1 + buffs). The legacy sheet multiplied the pet in.
    r.aspdTotal = (S.aspd.sheet + r.raider.aspd) * (1 + r.aspdBuffs); r.aspd = aspdCurve(r.aspdTotal);
    r.petAtk = r.sheetAtk * (1 + r.raider.atk) + r.raider.flat;  // ATK before battle: sheet + Raider Growth (name kept from the sheet's pet row)
    r.buffedAtk = fl(r.petAtk * (1 + r.atkBuffPct));
    r.amp += raAmp;
    const M = opt.heroes && S.mods ? modTotals(opt.heroes, S.pick, S.mods, { atk: r.petAtk, race: S.target.race || '', top: S.top }) : null;  // ticked hero modifiers
    if (M) { r.atkBuffPct += M.atk; r.flatBuff += M.atkFlat; r.cdmg += M.cdmg; r.amp += M.amp; r.boss *= M.X.boss; r.nonHero *= M.X.nonHero; r.mods = M; }
    // World Boss debuffs on your hero. Xanadus S1 550310_4 ModAttackPower -500 for the rest of the fight on the nearest hero
    // (state XanaAttackDown2 is not negative: Cleanse can't remove it); Xanadus S2 550320_3 ModPowerR -500, 20 s, CD 21 s (Cleanse
    // removes it); Protianus 550240 ATK -20%, 10 s. ATK debuffs join the battle %ATK sum, as every ATK buff does.
    const wbC = (S.raider || {}).content, W = S.wb || {};
    r.wb = { atk: (wbC === 'wb3' && +W.atkDown ? -.5 : 0) + (wbC === 'wb2' && +W.protAtk ? -.2 : 0), amp: wbC === 'wb3' && +W.near ? -.5 : 0 };
    r.atkBuffPct += r.wb.atk; r.amp += r.wb.amp;
    const T = S.team, H = S.hit, G = S.target, D = S.def;
    // Velkazar (Guild Conquest, creature 8801): each break adds DEF Power -40% for the rest of the fight (880172); during the
    // 8 s break DEF is fixed at 20,000 and he takes +100% DMG (Weakness, 880170). faber's post (2026-12-17) also starts him at
    // DEF Power P -120% / M -190%; that is in no table we have (Open questions), so it is a choice (velk.start).
    const V = S.velk || {}, vk = G.boss === 'Velkazar', nb = Math.max(0, Math.round(+V.breaks || 0));
    r.velk = vk ? { red: (+V.start ? (G.kind === 'm' ? -1.9 : -1.2) : 0) - .4 * nb, brk: !!+V.brk } : null;
    const base = {
      ratio: S.skill.ratio, flat: S.skill.flat, targetDef: D.target, defFlat: +G.defFlat || 0, defFixed: r.velk && r.velk.brk ? 20000 : 0, defBuff: G.defBuff, shred: r.shredSum + (M ? M.shred : 0) + SD.shred, flatShred: D.flat + (M ? M.flatShred : 0) + SD.flatShred,
      pen: D.pen + r.runes.pen + r.raider.pen + (M ? M.pen : 0) + SD.pen, pctPen: G.pctPen, ignoresDef: H.ignoresDef || !!(M && M.ign), atkLv: G.atkLv, defLv: G.defLv,
      weakness: G.weakness + (M ? M.weak : 0) + SD.weak + (r.velk && r.velk.brk ? 1 : 0), tough: G.tough, crit: H.crit, critTaken: G.critTaken, type: H.type,
      skillPower: H.skillPower, bookPower: H.bookPower + (M ? M.sp : 0), skillPowerFlat: H.skillPowerFlat, stacks: H.stacks,
      ignoreDefPow: r.ignoreDef, dotPow: r.cont, amp: r.amp, dmgRed: G.dmgRed + (r.velk ? r.velk.red : 0), boss: r.boss, nonHero: r.nonHero, race: (M ? M.X.race : 1) * SD.raceX, raceName: G.race,
      aa: S.aa.reduce((m, v) => m * (1 + (+v || 0)), 1) * prod(T.aa), dmg: T.dmg.reduce((m, v) => m * (1 + (+v || 0)), 1) };
    // Battle ATK: base × max(1 + Σ%, 0) + Σflat, with the < −50% softening
    const atkOf = (petAtk, pct, flat) => fl(petAtk * Math.max(1 + soften(pct), 0)) + flat;
    r.totalAtk = atkOf(r.petAtk, r.atkBuffPct, r.flatBuff);
    // Seves (SPRK SpawnCreature.SprkInheritSummonerStats): his base stats are Maya's final stats when S2 summons him, so his
    // ATK = that copy x (1 + his own ATK %). Her Crit DMG, pen and the enemy's debuffs carry over as they are.
    const SV = S.seves || {};
    r.seves = M && M.sm ? { snap: +SV.snap !== 0, pct: M.satk } : null;
    if (r.seves) { r.seves.base = r.seves.snap ? r.totalAtk : fl(r.petAtk); r.seves.atk = fl(r.seves.base * Math.max(1 + soften(M.satk), 0)); }
    r.atkUsed = r.seves ? r.seves.atk : r.totalAtk;
    r.hitBase = base;
    const h = hitDamage({ ...base, atk: r.atkUsed, cdmg: r.cdmg });
    Object.assign(r, { steps: h.steps, totalDmg: h.total, raw: h.raw, netDef: h.defPct, finalDef: h.tgtDef, penTotal: h.penPts, pen: h.pen,
      effDef: h.effDef, K: h.K, defMult: h.defMult, reduc: 1 - h.defMult, afterDef: h.total, dmgMult: base.dmg });
    r.noCrit = hitDamage({ ...base, atk: r.atkUsed, cdmg: r.cdmg, crit: false }).total;
    // Crit chance from the sheet's Crit (without runes) + rune Crit, against the target's Crit Resistance. With "Average by crit
    // chance" the result is chance × crit + (1 − chance) × non-crit; otherwise Crits Yes/No decides, as before.
    r.critPts = (+H.critStat || 0) * 1000 + r.runes.crit + (ART ? ART.crit : 0); r.critChance = critChance(r.critPts, (+G.critRes || 0) * 1000);
    if (H.crit && H.critAvg && H.type !== 'dot') { r.critHit = r.totalDmg; r.totalDmg = fl(r.critChance * r.totalDmg + (1 - r.critChance) * r.noCrit);
      r.steps = [...r.steps, ['Average by crit chance', +(r.critChance * 100).toFixed(1) + '%', r.totalDmg]]; }

    const A = S.atk, flatGear = A.base + A.uw + A.sw + A.accAtk;
    // ATK or CDMG: move some gear lines between %ATK and %CDMG. "Alone" counts the hero's own buffs (This hero column,
    // class, guild, Hero modifiers); "team" counts everything entered, so its Current equals the Damage tab (as a crit).
    const L = S.swap.line || { atk: .32, cdmg: .28, n: 1 }, nL = Math.max(+L.n || 0, 0);
    const own = { pct: T.atk[0] + S.classAtk + S.guildAtk + (M ? M.atk : 0), flat: T.flat[0] + (M ? M.atkFlat : 0), cd: T.cdmg[0] + (M ? M.cdmg : 0) };
    const scen = [['Keep as is', 0, 0], ['More CDMG', -L.atk * nL, L.cdmg * nL], ['More ATK', L.atk * nL, -L.cdmg * nL]];
    r.swap = scen.map(([n, da, dc]) => {
      const pa = r.gearAtkPct + da, pc = r.gearCdmg + dc, pet = fl(flatGear * (1 + pa)) * (1 + r.raider.atk) + r.raider.flat;
      const soloAtk = atkOf(pet, own.pct, own.flat), soloCd = pc + own.cd;
      const teamAtk = atkOf(pet, r.atkBuffPct, r.flatBuff), teamCd = r.cdmg + dc;
      const dm = (atk, cdmg) => hitDamage({ ...base, atk, cdmg, crit: true }).total;
      return { name: n, atkPct: pa, cdmgPct: pc, ok: pa >= -1e-9 && pc >= -1e-9, solo: [soloAtk, soloCd, dm(soloAtk, soloCd)], team: [teamAtk, teamCd, dm(teamAtk, teamCd)] };
    });
    const gain = (v, b) => b > 0 ? v / b - 1 : 0;  // a blank sheet deals 0: no gain either way
    r.swap.forEach(x => { x.soloGain = gain(x.solo[2], r.swap[0].solo[2]); x.teamGain = gain(x.team[2], r.swap[0].team[2]); });

    const Gl = S.galg, cdNoTM = r.gearCdmg + sum(T.cdmg.slice(0, 9));  // Lavril's S2: her ally column, in T.cdmg
    r.galg = { phys: [], magic: [] };
    GALG_TIMES.forEach((t, i) => {
      const { g, wz } = galgRamp(t);
      const sieg = t <= 25 ? .02 : .04, pieces = t <= 200 ? Gl.pieces25 * .025 : 0;
      const f = (atkAdd, cdAdd, mix, dmgAdd) => hitDamage({ ...base,
        atk: atkOf(r.petAtk, r.atkBuffPct + atkAdd + Gl.atkAura * .05, r.flatBuff), cdmg: cdNoTM + cdAdd + Gl.cdmgAura * .1,
        extra: 1 + GALG_TABLE[mix][i] + dmgAdd + Gl.wizSieg * sieg + pieces }).total;
      r.galg.phys.push(GALG_TABLE.map((_, m) => f(g, 0, m, g)));
      r.galg.magic.push(GALG_TABLE.map((_, m) => f(0, wz, m, g)));  // the magic set: Crit DMG and DMG dealt (in-game text)
    });
    return r;
  }

  // Runehenge (StatCalculator, live client): every rune on the hero's applied rune page adds its stats to the hero's,
  // before the gear options; so rune %ATK joins the gear %ATK pool and rune Crit DMG the gear Crit DMG, as the old
  // weapon/armor rune lines did; rune Penetration adds to the sheet's Penetration points and rune Crit to the sheet's Crit. A Rune of Blasphemy rolls one main option value, used for each of its stats.
  // Units (runes.js): %-stats in tenths of a percent (250 = +25%), the rest in stat points. A rune in a slot it does
  // not fit counts nothing and is reported in bad.
  const runeIndex = new WeakMap();
  function runeTotals(rh, data) {
    const t = { stats: {}, atk: 0, cdmg: 0, pen: 0, crit: 0, used: [], bad: [] };
    if (!data || !rh) return t;
    let byId = runeIndex.get(data); if (!byId) runeIndex.set(data, byId = new Map(data.runes.map(x => [x.id, x])));
    rh.id.forEach((id, i) => { const x = byId.get(+id); if (!x) return;
      if (!x.slots.includes(i + 1)) { t.bad.push(i); return; }
      const st = x.stats || Object.fromEntries(Object.entries(x.roll).map(([k, [lo, hi]]) => [k, Math.min(hi, Math.max(lo, Math.round((+rh.roll[i] || 0) * (data.pct.includes(k) ? 10 : 1)) || hi))]));
      for (const k in st) t.stats[k] = (t.stats[k] || 0) + st[k];
      t.used.push({ slot: i, rune: x, stats: st }); });
    t.atk = (t.stats.AddAttackR || 0) / 1000; t.cdmg = (t.stats.CriticalPower || 0) / 1000; t.pen = t.stats.PiercePower || 0; t.crit = t.stats.CriticalChance || 0;  // pen in points, crit in tenths of a percent
    return t;
  }

  // The v1.3 sheet's own maths, kept so tests can prove the port; compute(S, {legacy:true}) returns it.
  function computeSheet(S, opt = {}) {
    const legacy = !!opt.legacy, A = S.atk, C = S.crit, T = S.team, P = S.pet, r = {};
    const flatGear = A.base + A.uw + A.sw + A.accAtk;
    r.gearAtkPct = A.wRune + A.a1Line + A.a1Ench + A.a1Rune + A.a2Line + A.a2Ench + A.a2Rune + A.ut1 + A.ut2 + A.ut3 + A.ut4 + A.accLine + A.accEnch + A.orbLine + A.orbEnch;
    r.gearCdmg = C.base + C.wRune + C.a1Line + C.a1Ench + C.a1Rune + C.a2Line + C.a2Ench + C.a2Rune + C.ut1 + C.ut2 + C.ut3 + C.ut4 + C.accLine + C.accEnch + C.orbLine + C.orbEnch;
    if (!legacy) { r.runes = runeTotals(S.rh, opt.runes || root.KR_RUNES); r.gearAtkPct += r.runes.atk; r.gearCdmg += r.runes.cdmg; }  // Runehenge, on top of typed rune fields
    r.sheetAtk = fl(flatGear * (1 + r.gearAtkPct));
    r.petAtk = r.sheetAtk * (1 + P.atk) + P.flat;
    r.atkBuffPct = sum(T.atk) + S.classAtk + S.guildAtk;
    r.flatBuff = sum(T.flat);
    r.buffedAtk = fl(r.petAtk * (1 + r.atkBuffPct));
    r.totalAtk = r.buffedAtk + r.flatBuff;
    r.cdmg = r.gearCdmg + sum(T.cdmg);
    r.amp = sum(T.amp) + S.bossAmp;
    r.boss = prod(T.boss); r.nonHero = prod(T.nonHero);
    r.dmg = 1 + sum(T.dmg); r.ignoreDef = 1 + sum(T.ignoreDef); r.cont = 1 + sum(T.cont);
    const aaBuffs = S.aa.reduce((m, v) => m * (1 + (+v || 0)), 1);
    r.aa = (legacy ? T.aa[9] : prod(T.aa)) * aaBuffs;

    const sk = S.skill, steps = [];
    let d = fl(r.totalAtk * sk.mod); steps.push(['× skill modifier', '×' + sk.mod, d]);
    d = fl(d + sk.base); steps.push(['+ skill base damage', '+' + sk.base, d]);
    d = fl(d * sk.books); steps.push(['× skill books', '×' + sk.books, d]);
    d = fl(d * (2 + r.cdmg)); steps.push(['× crit (2 + %CDMG)', '×' + (2 + r.cdmg), d]);
    d = fl(d * (1 + r.amp)); steps.push(['× (1 + AMP)', '×' + (1 + r.amp), d]);
    d = fl(d * r.boss); steps.push(['× boss DMG', '×' + r.boss, d]);
    d = fl(d * r.nonHero); steps.push(['× non-hero DMG', '×' + r.nonHero, d]);
    d = fl(d * r.dmg); steps.push(['× (1 + %DMG)', '×' + r.dmg, d]);
    d = fl(d * r.ignoreDef); steps.push(['× (1 + ignore DEF)', '×' + r.ignoreDef, d]);
    d = fl(d * r.cont); steps.push(['× (1 + continuous DMG)', '×' + r.cont, d]);
    d = fl(d * r.aa); steps.push(['× normal AA', '×' + r.aa, d]);
    r.steps = steps; r.totalDmg = d;

    const D = S.def;
    r.shredSum = sum(D.shred); r.shred = shredCurve(r.shredSum);
    r.penTotal = D.pen + P.pen; r.pen = penCurve(r.penTotal);
    r.finalDef = (D.target * (1 - r.shred) - D.flat) * (1 - r.pen);
    r.reduc = .98 * r.finalDef / (r.finalDef + 19205);
    r.afterDef = d * (1 - r.reduc);

    r.aspdBuffs = sum(S.aspd.buffs) / 1000;
    r.aspdTotal = S.aspd.sheet * (1 + P.aspd / 1000) * (1 + r.aspdBuffs);
    r.aspd = aspdCurve(r.aspdTotal);

    // ATK ⇄ CDMG trade-off for the damage dealer alone, and with the first three supports (4-man team)
    const scen = [['Current', 0, 0], ['Scenario A', S.swap.a.atk, S.swap.a.cdmg], ['Scenario B', S.swap.b.atk, S.swap.b.cdmg]];
    const dmgOf = (atk, cd) => ((atk * sk.mod) + sk.base) * sk.books * (2 + cd);
    r.swap = scen.map(([n, da, dc]) => {
      const pa = r.gearAtkPct + da, pc = r.gearCdmg + dc;
      const base = (flatGear * (1 + pa)) * (1 + P.atk) + P.flat;
      const soloAtk = base * (1 + T.atk[0]) + T.flat[0], soloCd = pc + T.cdmg[0];
      const teamAtk = base * (1 + T.atk[0] + T.atk[1] + T.atk[2] + T.atk[3] + S.art4.atk) + T.flat[0] + T.flat[1] + T.flat[2] + T.flat[3];
      const teamCd = pc + T.cdmg[0] + T.cdmg[1] + T.cdmg[2] + T.cdmg[3] + S.art4.cdmg;
      return { name: n, atkPct: pa, cdmgPct: pc, solo: [soloAtk, soloCd, dmgOf(soloAtk, soloCd)], team: [teamAtk, teamCd, dmgOf(teamAtk, teamCd)] };
    });

    r.buffs = buffs(S, r);
    r.galg = galg(S, r, legacy);
    return r;
  }

  function buffs(S, r) {
    const o = {}, Pr = S.pris, pet = S.pet;
    // ATK before battle; a blank sheet ATK stays 0 (Raider Growth's flat ATK alone is not a support's ATK)
    const up = (sheet, pct = pet.atk, flat = pet.flat) => +sheet ? fl(sheet * (1 + pct) + flat) : 0;
    const pdef = fl((Pr.pdefBase + Pr.bracelet + Pr.pdefGear) * (1 + Pr.pdefGearPct + Pr.pdefRunePct));
    const mdef = fl((Pr.mdefBase + Pr.necklace + Pr.mdefGear) * (1 + Pr.mdefGearPct + Pr.mdefRunePct));
    const petPdef = fl(pdef * (1 + Pr.petDefPct) + Pr.petDefFlat), petMdef = fl(mdef * (1 + Pr.petDefPct) + Pr.petDefFlat);
    const atkPet = up(Pr.sheetAtk);
    const totDef = fl(petPdef * (1 + sum(Pr.def))), t2 = fl(totDef / 2);
    const totAtk = fl(atkPet * (1 + sum(Pr.atk)) + sum(Pr.flat) + t2);
    const s2pct = fl(totAtk * .3), s2flat = fl(18518 * 1.5);
    o.pris = { pdef, mdef, petPdef, petMdef, atkPet, totDef, t2, totAtk, t5Atk: fl(totAtk * .03), t5Def: fl(totDef * .03), s2pct, s2flat, s2: s2pct + s2flat };

    const st = S.vero.stacks, k = 1 + st / 10;
    o.vero = { s1cc: 2 * k, s2atk: fl(56992 * (1 + (.5 + st / 10))), s3amp: .3 * k, s3cc: 5 * k };

    const An = S.annette, anPet = up(An.sheetAtk);
    const anTot = fl(anPet * (1 + sum(An.atk)) + sum(An.flat));
    o.annette = { atkPet: anPet, totAtk: anTot, buff: fl(anTot * .115) };

    const L = S.lavril, lTot = L.base + L.gear + L.rune;
    o.lavril = { total: lTot, s2: .5 + L.uw + ((lTot + L.uw + L.esker + L.vero + L.mechT2 + L.sheaSW + L.sheaUT3 + L.artifact + L.medUT) / 100 * 15) + L.ut2 };

    const M = S.mediana, mPet = up(M.sheetAtk), mTot = fl(mPet * (1 + sum(M.atk)) + sum(M.flat));
    // Mediana at Lv.100 5 stars, all books (SPRK tables): T3 S1 light 60004110 +10% ATK, all allies, 10 s. S3 4130 (the ally
    // with the highest ATK, TargetCount 1; 2 with T3 S3 light 60004130; 15 s): op 2 flat ATK = 20% of her ATK and op 1 flat
    // 180 + 180 x level scaling (42,740), both x1.5 from books 4131-4133 (+10/15/25%). S4 4140 (all allies, always): 25 +
    // 25 x level scaling = 5,937, books 4141-4142 +25%, UT4 91004145 +50% more; she is never the highest-ATK ally with 2+
    // allies (4146). T5 dark 60004151: all allies +2% ATK each time she takes DMG, state MaxStack 20: +40% at full stacks.
    // SW 93004100: 20% of her ATK to the ally with the highest ATK, 10 s, x1.5 from Advancement 2 (93004102).
    const s3flat = fl(42740 * 1.5), s4 = fl(5937 * (1.25 + (M.ut4 ? .5 : 0)));
    o.mediana = { atkPet: mPet, totAtk: mTot, s1: .1, s3pct: fl(mTot * .3), s3flat, s3: fl(mTot * .3) + s3flat, s4, t5: .4, sw: fl(mTot * .3) };

    const Y = S.may, yPet = up(Y.sheetAtk, Y.petAtk, Y.petFlat), n = Y.stacks;
    const yTot = fl(((yPet * (1 + sum(Y.atk)) + sum(Y.flat)) + 7833 * n) * (1 + .0075 * n));
    o.may = { atkPet: yPet, totAtk: yTot, dd: fl((yTot + 7833 * (2.98475 * n)) * (.0075 * (2.98475 * n))), s1: fl((yTot + 7833 * n) * (.0075 * n)), sw: .8 };
    return o;
  }

  function galg(S, r, legacy) {
    const G = S.galg, T = S.team, sk = S.skill;
    // CDMG before the TM's own auras. The sheet left out gear CDMG and Support 7 and added Lavril's S2 buff from its Lavril card.
    // The page has no such card now (2026-12-17): Lavril picked in an ally column is already in the team's Crit DMG.
    const cdNoTM = legacy ? T.cdmg[0] + T.cdmg[1] + T.cdmg[2] + T.cdmg[3] + T.cdmg[4] + T.cdmg[5] + T.cdmg[6] + T.cdmg[8] + r.buffs.lavril.s2
      : r.gearCdmg + sum(T.cdmg.slice(0, 9));
    const out = { phys: [], magic: [] };
    GALG_TIMES.forEach((t, i) => {
      const { g, wz } = legacy ? { g: Math.min(.1225 + .0075 * (t - 15) / 5, .25), wz: Math.min(.245 + .015 * (t - 15) / 5, .5) } : galgRamp(t);
      const sieg = t <= 25 ? .02 : .04, pieces = t <= 200 ? G.pieces25 * .025 : 0;
      const f = (atkAdd, cdAdd, mix, dmgAdd) => fl(((r.petAtk * (1 + r.atkBuffPct + atkAdd + G.atkAura * .05) + r.flatBuff) * sk.mod + sk.base) * sk.books
        * (2 + cdNoTM + cdAdd + G.cdmgAura * .1) * (1 + r.amp) * r.boss * r.nonHero
        * (r.dmg + GALG_TABLE[mix][i] + dmgAdd + G.wizSieg * sieg + pieces) * r.ignoreDef * r.cont * r.aa);
      out.phys.push(GALG_TABLE.map((_, m) => f(g, 0, m, g)));
      out.magic.push(GALG_TABLE.map((_, m) => f(0, wz, m, g)));
    });
    return out;
  }

  const QUIRKS = [
    'Normal AA: the sheet multiplied only the TM column of the “Normal AA” row; every column now counts.',
    'Galgoria comparison: the sheet left your gear CDMG and Support 7 out of the CDMG total and added Lavril’s S2 buff on top; it now uses the main calculator’s CDMG, with Lavril’s S2 from her ally column when she is picked.',
    'ATK ⇄ CDMG comparison: the three rows all used your current numbers, so they never differed; each scenario now has its own %ATK and %CDMG change.',
    'Galgoria set ramp: the sheet held the 4-set bonus at its 15 s value before 15 s and rose in 5 s steps; it now follows the game: from +10% (Crit DMG +20%) at the start, +0.3% (+0.6%) every 2 s, max 25% (50%) at 100 s.'];

  // How the game formula (faber's sprk research) differs from the sheet's
  const FORMULA = [
    'Skill books are skill power (ModSkillPowerR in the game tables): +10%, +15% and +25% for books II, III and IV, so +50% in total. The sheet multiplied by 2.5 instead.',
    'DEF: damage kept = 2% + 98% × K ÷ (K + effective DEF), rounded down to 0.1%. K is 19,248 at Lv80 vs Lv80 (the sheet used 19,205) and depends on both levels.',
    'DEF shred softening now works on net DEF% (DEF buffs minus shreds), and %Pen adds a share of the target’s DEF as pen points. Pen is capped at 90%.',
    'Boss DEF comes from the game tables: Lv80 base DEF × 50 (monster tier); Xanadus’s DEF is fixed by its passive. Protianus takes +100% (physical +240%) all fight from Skin of Protianus.',
    'The boss’s “Def Power” is its DMG reduction, a separate × (1 − value) step. The sheet’s WB1 −700 (“M.DMG ×1.7”) has no source in the game files and is dropped.',
    'A skill’s flat damage grows with hero level and stars: flat + factor × level factor × star factor, from the game’s tables. The hero picker does this for you.',
    'New steps: weakness and tough, CDMG taken, skill power (skipped on normal attacks), stacks, and the floor of 2% of raw damage.',
    'The Ignore DEF row only counts on hits that ignore DEF (they skip DEF entirely), Continuous DMG only on DoT ticks, and the normal-attack rows only on normal attacks.',
    '%DMG from different heroes multiplies, since each is a separate effect; within one hero’s cell it adds.',
    'DMG vs bosses, vs non-heroes and vs one race: every effect multiplies, also within one hero (each is its own damage modifier in the game). The sheet added them.'];


  /* ---- Technomagic (TM) gear lines ----
     From the game tables: EquipOptionTable 8101..8147 → skills 8101001..8101047 → their operations.
     Values are per piece. ModAttackPower ("DMG dealt to enemies") is AMP, so those lines add to AMP.
     "every 15 sec, max 12" is not in the decoded tables; it fits the v1.3 sheet's TM curve exactly, and the in-game item text
     says "stacked up to max 12 times" (Reclaimed Wisdom of Perseverance Robe, screenshot 2026-12-10). */
  const TM_LINES = [
    { id: 47, name: 'ATK +25%', stat: 'atk', v: .25 },
    { id: 40, name: 'Crit DMG +50%', stat: 'cdmg', v: .5 },
    { id: 42, name: 'DEF Penetration +250', stat: 'pen', v: 250 },
    { id: 20, name: 'DMG that ignores DEF +25%', stat: 'ign', v: .25, note: 'Only hits that ignore DEF.' },
    { id: 21, name: 'Continuous DMG +20%', stat: 'dot', v: .2, note: 'Only DoT ticks.' },
    { id: 30, name: 'Normal attack DMG +25%', stat: 'aa', v: .25, note: 'Only normal attacks.' },
    { id: 17, name: 'DMG +3% every 15 sec (max 12 stacks)', stat: 'amp', v: .03, ramp: [15, 12], note: 'Reaches +36% at 180 s. Max 12 stacks, as the in-game item text says.' },
    { id: 6, name: 'DMG +25% while HP is above 95%', stat: 'amp', v: .25, on: F => +F.hp95, note: 'Off if the hero gets hit below 95% HP.' },
    { id: 29, name: 'DMG +2.5% for 200 sec (highest-ATK ally)', stat: 'amp', v: .025, until: 200, note: 'Lands on the ally with the highest ATK, whoever wears it.' },
    { id: 7, name: 'DMG +15% for 10 sec at full Mana', stat: 'amp', v: .15, on: F => F.mana, note: 'Uptime is your estimate (Mana-line uptime).' },
    { id: 1, name: 'ATK +35% when there is 1 enemy', stat: 'atk', v: .35, on: F => +(F.enemies <= 1) },
    { id: 3, name: 'ATK +35% when there are several enemies', stat: 'atk', v: .35, on: F => +(F.enemies > 1), note: 'Enemy count needed is not in the decoded tables; counted as on with 2 or more.' },
    { id: 25, name: 'ATK +6% per enemy', stat: 'atk', v: .06, on: F => Math.max(1, F.enemies) },
    { id: 23, name: 'ATK +5% at the start of each battle (stacks)', stat: 'atk', v: .05, on: F => Math.max(1, F.battles), note: 'One stack per battle (wave).' },
    { id: 12, name: 'ATK +2% per skill use (stacks)', stat: 'atk', v: .02, on: F => F.skillStacks, note: 'Max stacks are not in the decoded tables: set "Skill-use stacks".' },
    { id: 35, name: 'ATK +50%, All DEF −25%', stat: 'atk', v: .5, note: 'Costs survivability.' },
    { id: 39, name: 'ATK +40%, ATK Spd fixed at 1000', stat: 'atk', v: .4, note: 'Fewer normal attacks if your ATK Spd is above 1000: not counted here.' },
    { id: 26, name: 'ATK of all allies +5% (aura)', stat: 'atk', v: .05, team: 1, note: 'Shown for this hero; every ally gets it.' },
    { id: 27, name: 'Crit DMG of all allies +10% (aura)', stat: 'cdmg', v: .1, team: 1, note: 'Shown for this hero; every ally gets it.' }];
  const TM_TYPES = [['skill', 'skill', false], ['aa', 'aa', false], ['dot', 'dot', false], ['ign', 'skill', true]];

  // The Galgoria (Perseverance) TM 4-piece set at time t (sec). Its effect depends on the wearer's class (EquipSetBonusTable
  // 11xx-17xx, one set per class and raid; EquipOptionTable 8079-8099; set skills 81001x0-81007x0 with DescParam filled in):
  //   Warrior 8100210, Assassin 8100310, Archer 8100410: DMG +10% and ATK +10%, +0.3% each every 2 s, max 25% (100 s)
  //   Mechanic 8100510, Wizard 8100610: DMG +10% and Crit DMG +20%, +0.3% / +0.6% every 2 s, max 25% / 50% (100 s)
  //   Knight 8100110: DMG +10% and DMG taken -10%, +0.2% every 1 s, max 20% (50 s). Priest 8100710: heal/shield, no DMG.
  // The tick is the sub-skill's timer (2000 ms; 1000 ms for the Knight). Warrior's text says "ATK and All DEF"; its
  // operations are DMG and ATK, like the Assassin's and Archer's, which is what counts here.
  function galgRamp(t) { const k = Math.floor(Math.max(0, t) / 2);
    return { g: Math.min(.1 + .003 * k, .25), wz: Math.min(.2 + .006 * k, .5), kn: Math.min(.1 + .002 * Math.floor(Math.max(0, t)), .2) }; }
  const GALG_CLASS = { Warrior: 'phys', Assassin: 'phys', Archer: 'phys', Wizard: 'magic', Mechanic: 'magic', Knight: 'knight' };
  const galgSet = G => G.set === 'auto' ? GALG_CLASS[G.cls] || 0 : G.set;
  // This hero's Galgoria set and what the rest of the team's TM gear gives this hero, at time t (sec).
  // Allies' 4-piece sets (all allies, TargetType 1): Wizard Siegfried 8100620 DMG +2%, after 30 s x2 for the one ally who
  // dealt the most DMG (taken to be this hero); Priest Ascalon 8100720 ATK +10% (confirmed in game); Knight Siegfried 8100120 ATK +5% (and DEF);
  // Archer Siegfried 8100420 Crit DMG +20%, again +20% for heroes in the middle or rear line (CreaturePositionType).
  // Each field is how many heroes wear that set: every wearer's copy counts (seen in game: the same set on two heroes stacks).
  function tmTeamAt(S, t) {
    const G = S.galg || {}, a = { atk: .05 * (+G.atkAura || 0), cdmg: .1 * (+G.cdmgAura || 0), amp: 0 }, { g, wz, kn } = galgRamp(t), set = galgSet(G);
    if (set === 'phys') { a.atk += g; a.amp += g; }
    if (set === 'magic') { a.cdmg += wz; a.amp += g; }
    if (set === 'knight') a.amp += kn;
    const n = k => Math.max(0, Math.min(8, +G[k] || 0));  // up to 8: World Boss 1 fields a main and a sub team
    a.amp += n('wizSieg') * (t < 30 ? .02 : .04);
    a.atk += n('priAsc') * .1 + n('kniSieg') * .05;
    a.cdmg += n('archSieg') * (G.pos === 'middle' || G.pos === 'rear' ? .4 : .2);
    if (t <= 200) a.amp += .025 * (+G.pieces25 || 0);
    return a;
  }
  const tmTeamTimed = S => { const G = S.galg || {}; return !!galgSet(G) || +G.wizSieg || +G.pieces25; };

  // Damage with counts[i] pieces of TM_LINES[i], relative to none (1 = no change): the average over the fight,
  // or, with `at` (sec), the damage at that moment.
  function tmScore(S, r, counts, at) {
    const F = S.tm, B = r.hitBase, T = Math.max(1, +F.time || 1), mix = TM_TYPES.map(([k]) => Math.max(0, +F[k] || 0)), tot = mix.reduce((a, b) => a + b, 0) || 1;
    const fixed = { atk: 0, cdmg: 0, pen: 0, ign: 0, dot: 0, aa: 0, amp: 0 }, timed = [];
    TM_LINES.forEach((L, i) => { const n = counts[i] || 0; if (!n) return; const k = L.on ? +L.on(F) || 0 : 1;
      if (L.ramp || L.until) timed.push([L, n * k]); else fixed[L.stat] += L.v * n * k; });
    const dmg = (a, type, ign) => hitDamage({ ...B, type, ignoresDef: ign, crit: type === 'dot' ? false : B.crit || B.type === 'dot',  // DoTs never crit; with a DoT part picked, its skills' hits still do
      atk: atkOf(r.petAtk, r.atkBuffPct + a.atk, r.flatBuff), cdmg: r.cdmg + a.cdmg,
      pen: B.pen + a.pen, ignoreDefPow: B.ignoreDefPow + a.ign, dotPow: B.dotPow + a.dot, aa: B.aa * (1 + a.aa), amp: B.amp + a.amp }).total;
    const step = Math.max(1, T / 240);
    const ts = at != null ? [at] : timed.length || tmTeamTimed(S) ? Array.from({ length: Math.ceil(T / step) }, (_, i) => Math.min(T, (i + .5) * step)) : [0];
    let score = 0;
    TM_TYPES.forEach(([k, type, ign], ti) => { if (!mix[ti]) return; let with_ = 0, without = 0;
      ts.forEach(t => { const tm = tmTeamAt(S, t), z = { atk: tm.atk, cdmg: tm.cdmg, pen: 0, ign: 0, dot: 0, aa: 0, amp: tm.amp }, a = { ...fixed };
        a.atk += tm.atk; a.cdmg += tm.cdmg; a.amp += tm.amp;
        timed.forEach(([L, n]) => { a.amp += n * (L.ramp ? L.v * Math.min(Math.floor(t / L.ramp[0]), L.ramp[1]) : t < L.until ? L.v : 0); });
        with_ += dmg(a, type, ign); without += dmg(z, type, ign); });
      score += mix[ti] / tot * with_ / (without || 1); });
    return score;
  }

  // The setup the TM tab ranks against: the Damage tab, minus its TM column (those are the lines being ranked),
  // minus the damage dealer's own buffs (tm.hero = 0) and the supports, artifacts and AA buffs (tm.team = 0).
  // With `heroes`, it also notes the picked hero's class and line (for the raid sets).
  function tmSetup(S0, heroes) {
    const S = JSON.parse(JSON.stringify(S0)), keep = i => i === 9 ? 0 : i === 0 ? +S.tm.hero : +S.tm.team;
    const h = heroes && heroes.heroes && S.pick ? heroes.heroes.find(x => x.name === S.pick.hero) : null;
    S.galg = { ...(S.galg || {}), cls: h ? h.class : '', pos: h ? h.pos || '' : '' };
    TEAM_ROWS.forEach(([k, , kind]) => { S.team[k] = S.team[k].map((v, i) => keep(i) ? v : kind === 'mult' ? 1 : 0); });
    if (!+S.tm.team) { S.aa = S.aa.map(() => 0); S.sup = []; }  // picked supports are team buffs too
    S.art = { own: +S.tm.hero ? (S.art || {}).own : null, ally: +S.tm.team ? (S.art || {}).ally : [] };  // own artifact = hero buff, allies' = team
    if (!+S.tm.hero) S.mods = null;  // hero's own perks/UT/UW are hero buffs too
    return S;
  }

  // Every line alone (1 piece and N pieces) plus a greedy best mix of N pieces. A hero wears at most 4 TM pieces.
  function tmRank(S0, heroes) {
    const S = tmSetup(S0, heroes), r = compute(S, { heroes }), N = Math.max(1, Math.min(4, Math.round(+S.tm.pieces || 4)));
    const lines = TM_LINES.map((L, i) => ({ ...L, one: tmScore(S, r, { [i]: 1 }) - 1, all: tmScore(S, r, { [i]: N }) - 1 }));
    const counts = {}; let cur = 1; const best = [];
    for (let k = 0; k < N; k++) { let bi = 0, bs = -Infinity;
      TM_LINES.forEach((_, i) => { if (TM_LINES[i].team) return; const s = tmScore(S, r, { ...counts, [i]: (counts[i] || 0) + 1 }); if (s > bs + 1e-12) { bs = s; bi = i; } });
      counts[bi] = (counts[bi] || 0) + 1; best.push(bi); cur = bs; }
    return { N, lines, best, bestGain: cur - 1, counts, base: { atk: r.totalAtk, atkPct: r.atkBuffPct, cdmg: r.cdmg, amp: r.amp } };
  }

  // Gain at each moment of the fight for a few setups ({label, counts}), for the TM tab's chart.
  function tmCurve(S0, heroes, sets, times) {
    const S = tmSetup(S0, heroes), r = compute(S, { heroes });
    return sets.map(x => ({ ...x, gain: times.map(t => tmScore(S, r, x.counts, t) - 1) }));
  }

  const api = { ARTIFACTS, ART_TEAM, artTotals, supTotals, supAtk, runeTotals, RAIDER_DMG, XFER, transfer, compute, defaults, sheetExample, stackInfo, scaleMod, hitDamage, heroSkill, gearPart, partHits, raceOK, modTotals, foldRows, stackCap, defK, soften, FORMULA, TEAM_COLS, TEAM_ROWS, AA_BUFFS, LAVRIL_OPTS, GALG_TIMES, GALG_MIXES, BOSSES, QUIRKS, TM_LINES, tmScore, tmRank, tmSetup, tmCurve, penCurve, critCurve, critResCurve, critChance, shredCurve, aspdCurve };
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.KR = api;
})(this);
