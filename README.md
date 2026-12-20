# King's Raid Damage Calculator

This is a web version of Dunavin's King's Raid Damage Calculator v1.3 sheet,
updated to use the game's damage formula from
[faber's research](https://github.com/faberuser/sprk/blob/main/docs/damage-formula.md).

- **[AUDIT.md](AUDIT.md)** checks every damage step and the world boss values
  against faber's research and the game's own tables.
- `engine.js` does all the maths. `index.html` is the calculator page.
- The **legacy mode** reproduces the original sheet's numbers exactly.

## Use it

**Open it online: https://kuderos.github.io/kings-raid-damage-calculator/**

Or download the files and open `index.html` in a browser. Nothing needs to be
installed. Your settings are saved in your browser.

## From a KR Meter fight

**Import / export → From a KR Meter fight** opens a fight log saved by KR Meter (its
`KRMeter\logs` folder). Pick a hero and **Fill calculator** sets the page up with that
hero's build: perks, UW and UT stars, gear lines, runes, TM gear, allies and the boss.
Flat ATK is not in the log: the ATK before battle goes into Base ATK. The hit list runs each
logged hit through this calculator's formula with the stats the log recorded at that hit and
shows how close it lands; **Open** loads one hit exactly as logged. Logs from KR Meter
0.1.22 on carry the stats, stack count and skill modifiers of every hit; older logs only
have the end-of-fight stats, so their replay is rough. The file is read in your browser
(`fight.js`); nothing is uploaded.

## Read from screenshot

The **Read from screenshot** button on the Hero ATK card fills Hero ATK and Hero CDMG
from a gear screenshot. Pick the piece the picture shows (weapon, armor, UT, accessory,
orb), then upload, drop or paste (Ctrl+V) the screenshot. A gear panel scrolls, so add one
picture per scroll of the same piece: the lines add up, and lines two pictures share count
once. The page lists every line it
read and the field each one goes to; change any of them, untick what you don't want,
then press Write. Undo takes it back. A hero stat page screenshot is a check only: it
compares the game's totals with the sheet's.

The reading runs in your browser with [Tesseract.js](https://github.com/naptha/tesseract.js)
(in `ocr/`, about 7 MB, downloaded on first use). Nothing is uploaded. It needs the page
served over http(s), so it doesn't work from a downloaded `index.html` opened as a file.

## Team buffs

The calculator starts blank: every stat, buff and support value is 0, ready for your
own numbers (the hero, skill, levels and fight settings keep a starting choice). Each column of the **Team buffs** table is one ally's buffs on your hero, plus a TM gear column. Your
hero's own buffs come from its board (Hero modifiers) and artifacts from the **Artifacts**
card, so the old "This hero (extra)" and "Artifacts" columns are gone: values typed there in
older saves are cleared when the page loads. Allies 4–7 for an
8-hero World Boss team are behind a button. A **Total** column sums each row, and odd
values (a × of 0 or 20, a % in the thousands) get a warning. **Load Rezin's sheet
example** fills in the full World Boss team from the original sheet, and shows the two old
columns because the sheet uses them.

Each ally column has a **Hero** picker: the current meta supports (Annette, May, Lavril,
Veronica, Aselica, Mediana, Estelle, Valance) first, then every other hero. A picked hero
gets its own board under the table, the same as Hero modifiers (perks, UW and UTs, skill
buffs, soul weapon, passives), read from the game's tables. Its skills' own buffs start on.
Only its buffs on the team and its debuffs on the enemy count, not its self-buffs. Buffs
fill that column, and anything typed in the column adds on top. Debuffs (Weakness,
DEF down) and team pen go on the target, with magic or physical following your hit.
Buffs that grow with skill level use your hero's level and stars. Buffs worth a share of
the support's ATK (or P.DEF, Crit DMG) use the stat typed on its board. ATK in battle can be
typed, or worked out from its sheet ATK, Raider Growth and the %ATK and flat ATK buffs it has
in battle. Picked supports count as team buffs in the TM tab, so "count team buffs" off
leaves them out.

Some support skills pick one ally: the highest P.ATK (Mediana S3 and soul weapon, May,
Veronica's and Estelle's soul weapons, Valance, Aselica S2), the highest M.ATK (Priscilla,
Lavril S2) or the lowest HP (Rephy, Laias). The skill table's target type says which. Under
the Team buffs table you say whether your hero is that ally; in an 8-hero World Boss team
only one damage dealer is. Class T2 team perks (Moral Rise, Amplified Gunpower, Eagle Eye)
give their full value once and the smaller second value for every other wearer.

The Support buffs tab (Rezin's Priscilla, Veronica, Annette, Lavril, Mediana and May cards)
was removed on 2026-12-17: the ally cards read the same skills from the game's tables. The
sheet's version of those cards stays in the engine for the legacy test.

## Artifacts

The **Artifacts** card has your hero's artifact and up to four allies' artifacts, each with
its stars (0★–5★). Only artifacts that change damage are listed: ATK, Crit DMG, DMG dealt
(AMP), boss and non-hero DMG, penetration, crit chance, race DMG, and debuffs that make the
target take more DMG. The allies' lists hold only artifacts that reach other heroes (all
allies, the highest-ATK ally, or a debuff on the target). Each artifact's effects and values
per star come from the game's tables (`EquipItemTable` part type 5 → `EquipOptionTable` →
one skill per star, 80000xxx–80010xxx), with the item text's values checked against the
5★ skill's operations.

- An artifact that works only in a condition (1 enemy, the first 120 sec, HP at 20% or
  below, …) has an On/Off switch. Conditions that hold for most of a raid start on; short
  windows and chance procs start off.
- Stacking artifacts have a stack box: Otherworldly Sword (seconds of stacking, up to 50–100
  by star), Heart of the Abyss, Pendulum of Fantasy and Treasure Hunt Capsule (battles
  started), Infernal Whip (attacks so far), Assassin's Veil (dodges).
- The same artifact on two heroes counts once: the game doesn't stack the same effect
  from allies.
- "The ally with the highest ATK" is taken to be your hero.
- ATK, Crit DMG, AMP, boss and non-hero go into the team totals; penetration, crit chance,
  race DMG and target debuffs count in the hit. Boss, non-hero and race effects each multiply
  on their own, as in the game (the cards show the product, e.g. ×1.25).
- In the TM tab, your own artifact counts as a hero buff ("count hero buffs") and allies'
  artifacts as team buffs.

**Open questions**

- Dragon's Doomstone and Golem's Fuel: the text says the effect is tripled against Dragons /
  the Holy Golem, but the tables add a separate race bonus (+40% at 5★) to the +25% non-hero,
  which is +65%, not +75%. The calculator uses the tables (Dragon only; the Holy Golem isn't a
  target race here).
- LuLu's Necklace: only its 0★ skill has operations in the client tables (non-hero +15%, not
  the text's 20%); 1★–5★ have none. The calculator uses the text's values.
- Feather of Sacrifice: the boss debuff has a "target is a boss" condition; it's counted
  whenever the artifact is on.

## Account buffs

The **Raider Growth, class and guild** card holds the account-wide buffs, read from the game tables (`tools/extract_pets.py` builds `pets.js`, which now holds the Raider Growth data only):

- **Content you are fighting**: decides which content-only "DMG dealt" bonus counts (as AMP). Picking a boss on the Bosses tab sets it (each World Boss on its own, Shakmeh, Dragon Raid, Technomagic Kingdom Raid, Guild Conquest, Field Raid; none for the others).
- **Pets** (Lil' Raiders): removed. SPRK took the stats off pets (the user, 2026-12-17), so only Raider Growth adds stats before battle. The client tables still list pet options (PetOptionTable unchanged since 2025-12-01), so the removal is on SPRK's side and can't be seen in the client files. The legacy (v1.3 sheet) maths keeps the sheet's pet row.
- **Raider Growth Buff** (team level; TeamLevelTable, TeamLevelBuffOptionTable): a node opens at many team levels (the same node can open several times, and each counts), and each node is reinforced with gold from a start value to a max. Enter the totals from the game's "Total Applied Buffs" popup. Fully reinforced at team level 200: ATK +12.5% (8 nodes) and +1,200 (6), DEF Penetration +95 and ATK Spd +95 (5 each), checked in game. Only unlocked, not reinforced: 2.7%, +280, 20 and 20. One "DMG dealt" node per content: 0.7% when unlocked, then 1.5%, 1.9% … 3.5% at enhance +6 (Guild Conquest 0.3% to 1.5%); pick the node's enhance level for the picked content (default +6). Its %ATK and flat ATK also count for a support's sheet ATK on its ally card (ATK before battle = sheet ATK × (1 + %) + flat); Raider Growth DEF (max +12.5% and +600) is not modelled: type a support's DEF from its stat page. The Arena nodes (ATK and HP +8% in League of Victory, League of Honor, Guild War) are not counted. The sheet's own maths (legacy mode) leaves Raider Growth out.
- **Bonus tables** (PetBonusTable, TeamLevelBonusBuffOptionTable): gold, stamina, raid points, Technomagic Essence and other economy bonuses; nothing for battle.
- **Where Raider Growth applies**: everywhere, unless a node's text names a content (the game: "The option effect will be applied instantly upon unlock"). Only the DMG dealt and Arena nodes are content-only. (The decoded client battle setup does not show where the team-level stats are added.)
- **Guild buff** (GuildSkillTable, GuildSkillLevelTable; each skill goes to level 10): ATK +10% everywhere (ModPowerR 1% a level). Guild Raid only: ATK +20%, Crit DMG +20% (and DEF +20%, Max HP +10%). Guild Conquest only: ATK +10%, Crit DMG +20% (and DEF, Max HP +10%). So the %ATK field's max is 10%, 30% in Guild Raid and 20% in Guild Conquest; put the content Crit DMG in a team column. The table also lists Max HP and Crit DMG skills for all content, but neither has any levels in GuildSkillLevelTable (client and SPRK server), so they can't be learned.

Settled from the game code:

- **Stack caps**: every stacking part takes its state's MaxStack from StateTable (Lorraine's Poison 5, Laudia's blades 30, Kara 30, Mitra 200...). A count typed above it is held at the cap; a new stack past it replaces the oldest, so the count stays there.
- **Laudia S3**: the damage runs before the stack is added, so the first blade gets 0 stacks.
- **Damage transfer (Velkazar, Xanadus)**: the share passed to the boss is a new hit from your hero that goes through the whole damage formula again (faber's decoded `StatController.GiveDamage`): no miss and no crit, but your AMP, skill power and DMG-to-bosses effects and the boss's Weakness, Toughness, DMG reduction and DMG-taken effects apply a second time. Velkazar's skips his DEF; Xanadus's meets her fixed DEF. Velkazar links his normal Caskets at 24% and the infinite-HP Casket he summons while neutralized at 36%. Xanadus links her Stones for 15 sec each time she casts [Abyssal Nightmare] (after every 3 skills), while she has Toughness +500.
- **ATK speed**: Raider Growth adds flat ATK Spd before battle (ModAttackSpeed); skill buffs are a percentage of that (ModAttackSpeedR, 582 uses in the tables against 28 flat ones): (sheet + Raider Growth) × (1 + buffs).
- **Yuria S1**: two parts in the tables. Without 'Threading Destiny' the hit ignores M.Block only; with it, the hit ignores DEF and Block. That matches the skill text, and the calculator offers each as its own damage part. In-game check: the skill screen's 295,641 and 147,933 (non-Hero part) both come out exactly with M.ATK 27,864 and the level-100 flat damage.
- **"DMG ×3" perks and skill books**: both are "skill power" bonuses on the same damage part, and the game adds all of them (Lorraine's dark S4 Poison: the perk's +200%, raised to +300% by her books, plus the books' own +50% give +350%, ×4.5, not ×3 × ×1.5).

## ATK or CDMG?

Swaps gear lines between %ATK and %CDMG (32% and 28% a line by default) and says which
way gains damage: alone (your gear and own buffs) and with your team (everything on the
tab). The more ATK or CDMG your buffs already give, the less another line of it is worth.

## Bosses tab

The **Bosses** tab lists 50 bosses and 322 stages: World Bosses, Galgoria, Siegfried,
Ascalon and ARCDIM raids, Challenge Raid, Shakmeh, Dragon Raids (stages 7-20 and the
high-level mode, levels 1-10), Guild Raids and other raids. For
each stage it shows the level, P.DEF, M.DEF, DMG reduction, weakness, HP and ATK, plus
the boss effects that change your damage and its skill text. "Use" sends a stage's
numbers to the Damage tab.

Challenge Raids are listed the way the game shows them: **Multi** (3 players) and
**Single** Season, each at **Easy, Normal, Hard and Hell**. The original version from
before the Challenge Raid rework is left out, since it is no longer in the game.

The data in `bosses.js` comes from the SPRK game client's tables of 2026-12-19 (the same
client as the hero data), decoded with faber's tools, and is rebuilt with
`python tools/extract_bosses.py <decoded client> bosses.js --enum <kingsraid-table-data> --label "..."`.
The earlier copy (faber's older table dump) had Guild Raid, Challenge Raid and Dragon Raid
numbers from an older version of the game: Guild Raid DEF was about 4-5x lower.
Each monster has a small per-star stat bonus that is not decoded yet, so treat DEF as
about ±2%. HP and ATK have not been checked against in-game numbers.

## Runehenge

Runes no longer sit on the weapon and armor: each hero has a **Runehenge** with 5 slots, three
weapon slots (Doh, Laz, Geb), one armor slot (Oth) and one secondary-gear slot (Ans). The
**Runehenge** card on the Damage tab has a picker per slot with only the runes that fit it:
Runes of Blasphemy, Velkazar runes, legendary runes and the lower grades. A Rune of Blasphemy
rolls its main option (ATK 25–30%, Crit DMG 50–60%, Penetration 250–300 …): type the roll the
game shows.

- Rune **ATK** adds to Gear %ATK, rune **Crit DMG** to Hero CDMG, rune **Penetration** to
  the pen points and rune **Crit** to the crit chance. In the game's stat code (`StatCalculator`) every rune on the hero's applied
  rune page adds its stats to the hero's, before the gear options, as the old gear runes did.
- "Penetration on sheet, without runes" (DEF card) and "Crit on sheet, without runes" (Hero
  CDMG card) are the rest of the hero's stat. A number copied from the hero's stat page already
  has the runes in it: take their share off, or it counts twice.
- The other stats are listed, not counted.
- A Rune of Blasphemy's **Additional Skill** depends on the hero's class (Knight/Warrior,
  Assassin/Mechanic/Archer, Wizard/Priest). The card lists the ones for the picked hero, with the
  roll range; they are not counted.
- The old weapon and armor rune fields are under "Typed rune values" in the same card. They keep
  older saves and the screenshot reader working, and add on top of the slots.

The data in `runes.js` comes from the SPRK game client's tables of 2026-12-19 (`RuneItemTable`,
`PunishmentRuneTable`, `PunishmentRuneOptionTable`), rebuilt with
`python tools/extract_runes.py <decoded client> runes.js --label "..."`. Checked against an
in-game Runehenge: three Runes of Blasphemy: Fierce Attack (29.3%, 25.0%, 29.7%) and two Velkazar
Fierce Attack + Sharpness runes give ATK +106% and Penetration +220, as the game shows, and the
Additional Skill texts and numbers match the in-game tooltips.

**Open questions**

- Which stats the game shows as a percent. ATK, DEF, HP, Crit, Crit DMG and mana recovery are
  shown as tenths of a percent (250 = +25%) and the rest as points. ATK and Penetration are
  confirmed by the in-game screen and Crit by the client (`StatUtility.IsPercentageStat`); the
  others (ACC, Lifesteal, …) are not. The game's `StatType` enum flags Penetration as a percent
  although the screen shows it as points, so that flag is not the display rule.
- The rolled Additional Skill value is not entered: the card shows the range.

## Crit chance

The Hero CDMG card has **Crit on sheet, without runes**, and the DEF card **Target Crit
Resistance**. The result shows the crit chance, as the game rolls it (`StatController.GiveDamage`,
faber's decode):

```text
Chance = clamp(Curve(Crit) − Curve(Crit Resistance), 0, 100%)
```

with the curves from the game's `StatAttenuationTable`: Crit is linear to 150%, 175% at 200%,
capped at 200%; Crit Resistance is linear to 50%, 75% at 100%, capped at 100%. **Crits** Yes/No
still decides a single hit. Set **Average by crit chance** to Yes for chance × crit + (1 − chance)
× non-crit.

Open questions: skill effects that add Crit chance to one hit (`OperationFieldType.CriticalChance`)
and team Crit buffs are not counted; the bosses' own Crit Resistance is not read from the tables
yet (enter it by hand); the game also keeps a running "accumulated dodge" adjustment on the roll
(`GetAccumulatedDodgeRatio`), which the average ignores; the TM lines tab still counts a crit on
every hit when Crits is Yes.

## How damage works

The **How damage works** tab explains the damage formula step by step, and how damage
transfer works in the Velkazar and Xanadus raids (read from the game's `PropagateDamage`
effect), with what is still unconfirmed listed as open questions.

## Game data

Hero skills come from **SPRK** (faber's server emulator) tables and skill text. What changed from the older data, and the parts where the tables and the text disagree, are in [SPRK_DATA_NOTES.md](SPRK_DATA_NOTES.md).

The Damage tab's **Hero modifiers** card counts each hero's perks (T1/T2/T3/T5), UW, UTs, passives and stacks such as Mana Charge. How they are read, and the lines not read yet, are in [HERO_MODIFIERS.md](HERO_MODIFIERS.md).

## TM lines tab

Ranks every damage-related Technomagic (TM) gear line for your fight and hero, using the Damage tab setup and target.

- Set the fight: length, enemy count, waves, whether the hero stays above 95% HP, and how many TM pieces the hero wears (up to 4).
- Set where the hero's damage comes from: skills, normal attacks, continuous damage (DoT), skills that ignore DEF, or a mix.
- Choose which buffs to count: the hero's own (This hero column and Hero modifiers card) and the supports, artifacts and normal-attack buffs. The more %ATK, %CDMG or AMP is already there, the less a line of that kind adds. The Damage tab's TM column is never counted, since those are the lines being ranked.
- Each line shows its average damage gain over the whole fight for 1 piece and for all pieces, plus a suggested best mix.
- A **Gain over the fight** chart shows the best mix and the top lines at each moment, so you can see where a ramping line (3% every 15 s) passes a flat one. It replaces the old Galgoria TM tab.
- **This hero's raid set** turns on the Galgoria (Perseverance) 4-piece set. Its effect depends on the wearer's class (game tables EquipSetBonusTable 11xx-17xx, EquipOptionTable 8079-8099, set skills 81001x0-81007x0): Warrior, Assassin and Archer get DMG and ATK +10% → 25%; Wizard and Mechanic get DMG +10% → 25% and Crit DMG +20% → 50%; both rise every 2 s up to 100 s. Knight gets DMG +10% → 20%, every 1 s up to 50 s. "On: by the hero's class" picks the right one.
- **Rest of the team** takes what other heroes' TM gear gives this hero: aura pieces, 2.5%/200 s pieces and the allies' 4-piece sets (Wizard Siegfried DMG +2%, ×2 after 30 s; Archer Siegfried Crit DMG +20%, ×2 for middle- and rear-line heroes; Priest Ascalon ATK +10%; Knight Siegfried ATK +5%). Each is a count of the heroes wearing that set: every copy adds its bonus (checked in game).
- For the picked hero, it lists one cast of each skill and one application of each DoT on your setup, to help estimate the damage shares. For a DoT hero like Lorraine, set the DoT share and the Continuous DMG line moves up.

The line values come from the game tables (EquipOptionTable 8101-8147 and their skill operations). "DMG dealt to enemies" lines count as AMP. Three things are not in the decoded tables and are marked in the tab: the 3%/15 s line's 12-stack cap (it fits the v1.3 sheet's curve exactly, and the in-game item text confirms "max 12 times"), the skill-use ATK line's max stacks, and the enemy count for the "several enemies" line.

## Hero picker

The hero picker fills in a skill's ratio and flat damage from the game's skill
tables: 103 heroes and 294 damage skills, exact for any hero level and star grade.
Its data, `heroes.js`, comes from SPRK's tables and skill text; the rebuild command
is in [SPRK_DATA_NOTES.md](SPRK_DATA_NOTES.md).

Hero portraits (`portraits/`) and perk, UW and UT icons (`icons/`) are from faber's
[kingsraid-data](https://github.com/faberuser/kingsraid-data) assets.

The result card shows the **whole skill** first: every part of the skill, one cast, each
with its own hit count (a DoT counts one application). Conditional parts, alternative
versions of the main hit and parts a perk or UT has to switch on start unticked; tick the
ones that happen in your fight. Below it is the picked part, with the step-by-step details.

Hit counts are read from the skill text where it gives one; skills that don't say
default to 1 hit, so check that field.

Damage over time (DoT) parts, such as Lorraine's Poison, are listed too: "Hits" is the
ticks of one application, they never crit, and Continuous DMG boosts them.

Some parts grow with stacks on the target, such as Laudia's Blades of Arlaq
(23.1% + 7.7% of ATK per stack), Reina's Wound or Lewisia's Blood Curse. For those, set
the stacks at the first hit and whether each hit adds one; "Each hit by stacks" lists
every hit, so Laudia's 30 blades show from 0 to 29 stacks.

Passives, UWs and UTs that stack (Laudia's [Blessing of Oasis], Lilia's UT3 Crit DMG, Talisha's gems...) have a stack
count on the Hero modifiers card, up to the cap from the skill text. A UW or UT that raises a cap (Laudia's UW, Yuria's
UT4) raises it once its star is set.

Maya's wolf **Seves** has his own skill slot: his auto attack, his two skills, the dash chain
he does on Maya's S3 (1 + 9 hits of 110%) and his extra hit on a Bleeding target. In SPRK he
fights with a copy of Maya's stats taken each time S2 summons him, her buffs included, and his
own ATK buffs (T5 dark +100%, Soul Weapon +40%, UT2, S2 book IV) multiply that copy, so her
buffs count twice. Pick whether Maya had the buffs you set when S2 summoned him. Maya's
skill-power perks and gear don't reach his skills, and her DMG vs non-heroes isn't copied.

## Credits

- Dunavin, for the original v1.3 calculator sheet.
- faber ([faberuser](https://github.com/faberuser)), for the damage formula
  research and the decoded game tables.
