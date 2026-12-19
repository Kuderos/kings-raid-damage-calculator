# SPRK hero data: what changed and what to check

Hero data now comes from **SPRK** (faber's server emulator):
- the CBT phase 2 tables we had, with SPRK's 28 patched tables laid over them (github.com/faberuser/sprk, `client/overrides`, last table change 2026-11-27)
- SPRK's rendered skill text and level-scaling tables (github.com/faberuser/kingsraid-data, `table-data/sprk`, 2026-12-04)
- since 2026-12-09, the tables come from the SPRK game client itself (`King's Raid_Data/Documents/Patch/StandaloneWindows/TableJit`,
  patched 2026-12-06), decoded with the same tools. They are newer than the repo's overrides: Viska's S1 and S3 book IV
  are +25% DMG (the older tables had S3 book IV empty), Aisha S3 has 2 damage parts, Theo S3 has 3, and Lucikiel S2 hits twice.
- since 2026-12-13, the tables are the live patch of 2026-12-11/12 (Morrah, Esker, Shea, Isolet, Lewisia, Requina, Gladi,
  Kara, Tyrfas and others; see HERO_AUDIT.md, "Live patch of 2026-12-11/12"). That patch also changed the state table, so
  `--states` must point at the StateTable.jit of the same build as the tables.
- since 2026-12-19, the tables are the live client of 2026-12-19 (patches of 2026-12-15 and 2026-12-19: Aisha, Cleo, Erze,
  Esker, Isolet, Pansirone; see HERO_AUDIT.md, "Live patches of 2026-12-15 and 2026-12-19"). These tables are newer than
  the SPRK text, so the rebuild passes `--changed-since <the previous decoded client>`: a damage part whose op changed since
  then keeps the table's numbers (`tableNewer`), and gear, perk and soul weapon text the patch changed replaces faber's.

Rebuild with:
`python -I tools/extract_heroes.py <merged tables> heroes.js --text <kingsraid-data>/table-data/sprk/en/heroes --scaling <kingsraid-data>/table-data/sprk/formula-scaling.json --label "SPRK game client tables of 2026-12-19" --order-from heroes.js --states <decoded client>/data/TableJit/StateTable.jit --changed-since <previous decoded client>`
(`<merged tables>` is the decoded client folder: `output/TableJit`, `output/TableData` and `output/heroes`.)

## What's new in the data
- **Hit counts** come from the skill text ("over 10 times", "3 * (...)", "(...) * 30"), and per damage part where the text gives one. Gremory S3: 10 hits (was 20).
- **Ignore-DEF** parts are marked, and picking one switches "Ignores DEF" on (42 parts; the flag is read from the combined `A|B|C` flag string, which added Yuria S1's two parts).
- **Conditional** parts (marks, HP, enemy count…) are marked (119 parts).
- **Level scaling** (type 5) is SPRK's curve: 29.561 at level 100 (was 29.7), and 98.031 at level 200 (was 59.7).
- **Damage over time** parts (28, on 21 heroes) come from the Get*DotR operations: ratio per tick, ticks = duration ÷ tick time. Lorraine's S4 Poison: 70% of ATK a tick × 20 ticks. Identical copies of one DoT are merged, keeping the copy's number so perks aimed at it still count. DoTs based on max HP or target HP are left out.
- **Skill books** no longer count twice: a book has one entry per damage effect it boosts, and those used to be summed. About 90 skills had book II/III/IV at 2× or 3× the book text (Lorraine S4 showed +20/50/100% instead of +10/25/50%); now the largest entry is used.
- **Parts with no ATK ratio and no flat** (15: damage from max HP, or bursting a stacked state such as Cleo's Burn) are left out, since the calculator would show 0 for them. Shakmeh S4 has no ATK-based part left, so it is not listed.
- New heroes: Luna and Rodina.

## Table vs text: how the differences were handled
The patched tables stop at 2026-11-27, and the text is newer.

- **3 parts use the newer text** (one new formula in the text, one unmatched part): Baudouin S1, Aisha S2 and Aisha S4. These are marked "(newer text)" below.
- **2 variants, the table is right:** Ezekiel S3 Fury (×3) and May S3's 10% double (×2) are stored as their own parts.
- **16 side parts, the table is used:** summons and enhanced attacks with a plain % of ATK. The skill text gives no formula for them.
- **13 parts in 8 skills are open questions; the table value is kept**, and the page shows what the text says. Most look like a later rebalance in the text: Lilia S3's numbers are all about 11% higher in the text. Patch notes or an in-game check would settle them:

- Maya S3 Seves: table 190% + 420 | text 475% + 1040 (F 1040)
- Maya S4 Bouncing Boomerang: table 20% + 40 | text 100% + 220 (F 220)
- Dimael S2 Black Shackle: table 339.5% + 773 | text 407.4% + 927 (F 927)
- Viska S1 Meal Time!!: table 52.7% + 85 | text 363.3% + 573 (F 573)
- Lavril S3 Leave Me Alone...!: table 55.5% + 148 | text 135.5% + 178 (F 178)
- Lilia S3 Celestial Cataract: table 29.5% + 51, 149.5% + 240 | text 32.7% + 56 (F 56), 165.9% + 266 (F 266)
- Kirze S3 Bloom, Crimson Flower!: table 200% + 290 | text 221.3% + 518 (F 518), 354% + 828 (F 828)
- Gladi S2 Advent of the War God: table 83.7% + 189 | text 299% + 681 (F 681), 165.8% + 375 (F 375)

## Full comparison with the old data (CBT phase 2)
```
Unchanged skills 181, changed 101 (hit count changes 64). Level scaling type 5 at L100: 29700 -> 29561, L200: 59700 -> 98031
Frey S3 Heaven's Vengeance: hits 1 -> 6
Cleo S1 Fire Needle: hits 1 -> 5
Cleo S3 Fire Rain: hits 1 -> 5
Phillop S1 Collision: hits 1 -> 2
Kaulah S4 Chain Lightning: hits 3 -> 1
Epis S3 Devil's Prom: part 3 removed; part 4 removed
Selene S1 Arrow Rain: part 1 80.4%+128 -> 70.7%+161
Selene S2 Rush: part 1 144.8%+230 -> 154.3%+351; part 2 144.8%+230 -> 154.3%+351
Selene S3 Moonlight Flash: part 1 434.2%+685 -> 335.5%+765
Selene S4 Moonlight Arrow: hits 6 -> 1
Maria S3 Area of Darkness: part 3 removed; part 4 removed
Miruru S1 Baaaam!: part 1 300%+830 -> 400%+830
Miruru S2 Roll Over: part 1 200%+415 -> 116.4%+241; part 2 200%+415 -> 116.4%+241; part 3 200%+415 -> 116.4%+241; hits 3 -> 1
Miruru S3 Miruru Pirates!: part 3 removed; part 4 removed; hits 1 -> 5
Miruru S4 Boooooom!: part 2 removed
Lorraine S1 Thornbush Forest: hits 1 -> 3
Lorraine S3 Wrath of the Forest: hits 1 -> 6
Maya S1 Penetrating Boomerang: part 1 250%+0 -> 250%+550; part 2 added; part 3 added
Maya S3 Seves: part 1 475%+0 -> 475%+1040; part 2 added
Maya S4 Bouncing Boomerang: part 1 100%+0 -> 100%+220; part 2 added; part 3 added; part 4 added
Clause S2: new damage skill
Clause S4 Vow of Knights: hits 4 -> 1
Rephy S3 Soulrush: hits 1 -> 10
Dimael S1 Dark Rampage: part 1 108.8%+172 -> 131.1%+297; part 2 186.4%+294 -> 131.1%+297; part 3 121.1%+257 -> 131.1%+297; part 4 196.6%+445 -> 131.1%+297; hits 1 -> 5
Dimael S4 Black Stain: part 1 25%+57 -> 51.2%+115
Reina S1 Float Like a Butterfly: part 1 152%+240 -> 160.5%+277
Reina S3 Shooting Star: part 1 202.7%+320 -> 72.3%+126; part 2 1215.7%+1918 -> 651.5%+1132
Pavel S3 Icy Conquest: hits 1 -> 5
NEW hero Rodina
Morrah S3 Lava Eruption: part 1 113.7%+180 -> 195.7%+253; part 2 113.7%+180 -> 195.7%+253; part 3 113.7%+180 -> 195.7%+253
Morrah S4 Fire Smash: hits 5 -> 1
Baudouin S1 Holy Nova: part 1 205.3%+328 -> 105.3%+168; part 2 100%+0 -> 318.3%+506 (newer text)
Baudouin S2 Spear of Light: part 1 453.2%+713 -> 303.2%+485
Aisha S1 Mystic Barrage: hits 1 -> 4
Aisha S2 Destruction Ray: part 1 120.8%+290 -> 241.6%+580 (newer text)
Aisha S3 Torrential Rainfall: hits 5 -> 30
Aisha S4 Mystic Boost: part 1 38.2%+91 -> 60%+127 (newer text)
Leo S3 Rune of Silence: part 1 450%+690 -> 143.8%+230
Fluss S3 Bloody Petals: hits 1 -> 16
NEW hero Luna
Arch S1 Celestial Arrow: part 1 196.3%+310 -> 250.9%+520
Arch S2 Purifying Blaze: part 1 92.6%+146 -> 155.6%+354; part 2 138.8%+219 -> 297.1%+676
Arch S3 Arbiter: part 1 782.7%+1235 -> 660%+1505
Arch S4 The Last Judgment: part 1 366.4%+578 -> 403.2%+920; part 2 122.2%+193 -> 189%+430; part 3 250%+0 -> 200%+0; part 4 250%+0 -> 200%+0
Lewisia S1 Blood Orb: part 1 371.5%+586 -> 440.5%+693
Lewisia S2 Blood Zone: part 1 297.5%+470 -> 448.5%+930; part 2 59.5%+94 -> 32.5%+66
Lewisia S3 Blood Banquet: part 1 300.3%+474 -> 131.5%+271
Nyx S1 Dimension Blade: hits 5 -> 1
Nyx S2 Dimension Cleaver: hits 1 -> 10
Nyx S3 Infinity Blades: hits 1 -> 10
Annette S1 Blasting Ray: part 1 189.1%+299 -> 311.8%+648; part 2 189.1%+299 -> 311.8%+648
Annette S3 Process of Elimination: part 1 87.7%+139 -> 84.1%+201; part 2 87.7%+139 -> 84.1%+201; hits 1 -> 9
Mitra S4 You're Next!!: hits 200 -> 1
Priscilla S1 Vital Strike: part 1 306.5%+625 -> 406.5%+925
Priscilla S3 Turbulent Dance: part 1 499.8%+789 -> 581.6%+1326
Zafir S1 Judgment of the Desert: part 1 226.2%+357 -> 215.6%+514; part 2 339.2%+535 -> 431.3%+1028
Zafir S4 Calling of the Guardian: part 1 58.7%+93 -> 114%+273; hits 10 -> 1
Lavril S3 Leave Me Alone...!: hits 10 -> 1
Seria S1 Mysterious Sword - Falling Petals: part 1 408.2%+644 -> 295%+485; part 2 612.2%+966 -> 320%+510
Seria S2 Blood Scattering Blade: part 1 128%+202 -> 54.5%+86; part 2 56.9%+90 -> 81.1%+151; part 3 56.9%+90 -> 80.3%+147; part 4 removed; part 5 removed
Seria S3 Red Moon Blade: part 1 1273.6%+2009 -> 699%+1120; part 2 1273.6%+2009 -> 699%+1120; part 3 1592%+2511 -> 782%+1230; part 4 1592%+2511 -> 782%+1230
Erze S1 Sweet Blood: hits 5 -> 1
Erze S2 Soaking Blood: hits 6 -> 1
Laudia S1 Whisper of Sand: part 1 152.9%+242 -> 154.2%+243; part 2 229.3%+362 -> 200.4%+316
Laudia S2 Enchanting Flow: part 1 305.7%+483 -> 144.6%+228; part 2 212.3%+335 -> 151.8%+239; part 3 353.8%+558 -> 214.7%+337; part 4 353.8%+558 -> 214.7%+337
Lucias S3 Stigmata: hits 1 -> 4
Chrisha S3 Green Zone: hits 1 -> 6
Sonia S1 Lightning Strike!: hits 1 -> 10
Sonia S4 Shock: part 2 removed; hits 30 -> 1
Artemia S1 Pillar of Light: hits 1 -> 10
Artemia S4 Blessings of Light: hits 10 -> 1
Mirianne S4 Target Eliminated: part 1 125%+0 -> 200%+0
Nia S3 Demonic Eyes of Petrification: hits 3 -> 1
Esker S3 Shall I Try My Luck?: hits 10 -> 1
Kirze S1 Slash, Blade of Judgment!: part 1 26.2%+46 -> 26.2%+52; part 2 263.1%+384 -> 263.1%+548; hits 1 -> 7
Kirze S2 Disperse, Crystal Haze!: part 2 27.8%+44 -> 159%+280
Kibera S1 Mm, You Better Pay Attention!: hits 11 -> 7
Dakaris S1 Judgment Upon Them!: hits 2 -> 1
Taily S4 Blessing of da Shuti Tribe!: hits 50 -> 1
Xerah S1 Orbs of Darkness: hits 1 -> 6
Xerah S3 Blood Moon: hits 1 -> 10
Bernheim S1 Circle of Futility: hits 1 -> 4
Bernheim S3 Destroyer: hits 1 -> 10
Shakmeh S1 Wind of Hatred: hits 0 -> 5
Shakmeh S2 Gate of Grudges: hits 0 -> 12
Shakmeh S3 Advent of Despair: hits 0 -> 1
Shakmeh S4 Vessel of Dark Spirit: hits 0 -> 1
Hilda S1 Void Whirlwind: hits 1 -> 12
Hilda S2 Transcendent: hits 0 -> 1
Dark Lord Kasel S4 One Fallen to Darkness: hits 0 -> 1
Fallen Frey S3 Heaven's Vengeance: hits 5 -> 20
Gremory S3 Pippi, wrap them!: hits 20 -> 10
Glenwys S2 I Will Not Stay My Hand: hits 1 -> 10
Riheet S4 Otherworldly Mana: hits 30 -> 1
Ripine S1 Silver Moon Gust: hits 0 -> 4
Ripine S3 Silver Moon Bladestorm: hits 0 -> 5
Ripine S4 Otherworldly Mana: hits 0 -> 1
Hanus S2 Shoot You Full of Holes!: hits 0 -> 10
Hanus S4 I Shall Train You Hard!: hits 300 -> 1
Cain S3 Gaze Upon My Almighty Power!: hits 10 -> 1
Talisha S1 Radiance of Cimatis: hits 2 -> 1
Lucikiel S2 Annihilation Wave: hits 2 -> 1
Isaiah S1 Light of Salvation: hits 1 -> 5
Valance S3 Ultimate Laser Cannon – NCE: hits 7 -> 1
```

## Stacking damage parts (2026-12-09)

State damage operations (Type 16) carry `Value = [ratio, flat, flags, stack source, ratio per stack]`; the game text
writes them `((ratio + perStack * Stacks) / 10)% of ATK`. The extractor now keeps the per-stack ratio as `ps` and the
source as `st` (`self` when the source is the part's own skill, so each hit adds a stack: Laudia S3, Reina S1).
44 parts stack. 12 parts that deal damage only per stack (Cleo's Burn, Riheet/Ripine's Curse, Hilda S3) were skipped
before and are listed last now. Five plain "hits" that were really the text's per-stack number were dropped: Laudia S3
(7.7%), Pansirone S3 (30%) and S4 (92%), Ripine S1 (15%) and S3 (25%).
Laudia S3's 30 blades on one target: 4,042.5% of ATK (0 to 29 stacks) instead of 693%.

## Level-scaled modifiers and Mana Recovery/Sec (2026-12-09)

ModPower (flat ATK) operations carry a ValueFactor like damage parts do: 87 in the tables, 68 of them on hero
modifiers. They were read as the bare base value (Lilia's S4: 175); they now keep `vf` and the engine scales them by
the picked level and stars (Lilia S4 at Lv100 5★: 41,559, as the game shows). Lilia S4's ATK % is
`$ByTargetMpOnTime(1650)`: 0.165% of ATK per point of Mana Recovery/Sec ("+1% per 6"). It is kept as `perMana`;
the Mana Recovery/Sec is typed on the page (default 120, what S4 sets). Her UW's +125 Mana/Sec is not in the
operations read here, so it is counted only through that typed number.
