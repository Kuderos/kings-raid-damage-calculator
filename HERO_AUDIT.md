# Hero modifier audit, 2026-12-09

The calculator's hero data comes from `tools/extract_heroes.py`, which reads modifiers through `tools/hero_mods.py`.
This audit re-ran the extractor with a recorder attached, to list every operation that `hero_mods` saw and did
not turn into an effect. Only damage-related types were kept: ATK, Crit DMG, penetration, AMP, boss DMG, weakness,
skill power and damage. The source data is SPRK, as of 2026-12-04.

**Scope (2026-12-09): DPS heroes only.** The picker shows 70 heroes. Knights, Priests, Fluss and Oddy are hidden
(`HIDDEN` in `index.html`); their data is still extracted, but they are no longer audited. Supports kept on purpose:
Lorraine, Maria, Veronica, Esker, Mitra, Hanus, Yanne, Theo. Findings below that name a hidden hero still stand
but are low priority.

Fixed in this round, before the audit: flat ATK that grows with level (68 effects, such as Lilia's S4 +41,559),
and Lilia's S4 +0.165% ATK per point of Mana Recovery/Sec.

## DPS re-audit (70 heroes, 2026-12-09)

Re-ran the dropped-operation recorder and the text check on the 70 shown heroes. Sections A, B and E below are from the
first audit; the items they list were resolved in later rounds (see "Stat-based ATK", "Who a buff reaches").

**Dropped operations.** 117 damage-related ops for these heroes aren't turned into effects. Nearly all are correct skips:

- Enemy ATK-down debuffs (Artemia, Chrisha, Estelle, Isolet, Kibera, Lorraine, Maria, Talisha, Viska) and an enemy
  penetration-down (Rebel Clause).
- "vs Hero" race bonuses: PvP only (Cecilia, Gladi, Kasel, Laudia, Riheet, Seria, Xerah, Artemia, Estelle, Hanus).
- Stat overrides for attack speed, mana regen and block chance.
- Ops with no value that only place a **marker state** other skills check for (Arch's Judgement, Kara's KaraTarget,
  Kasel's KaselKyle, Reina, Talisha, Laudia, Seria, Esker, Kirze, Lilia, Crow, Erze, Cecilia UW, Zafir, Tanya, Veronica).
  Their texts give no DMG bonus for the mark itself.
- Gear and perk value-writes on a skill's other forms (Aisha UT2, Rodina UT3 and T3 S1, Veronica UT1/UT3 and T3,
  Yanne T3 S1): the same row already counts that skill's DMG increase.

**Fixed:**

- **Nia UT2:** the Hunt Marks' P.DMG taken +8-20% by star was lost (the marks sit on S2's passive row, out of reach of
  the gear's star pass). The UT2 row now carries it.
- **Maya UW:** "Enemies inflicted with Bleed take 10-25% increased DMG" (`ModDamageByState`, unmapped) was missing. The UW
  row now carries it, by star.
- **Viska S1:** S4's Soul-loss hit (52.7% + 85) was listed once per S1 form and summed three times into the whole-skill
  total. It is now conditional (one fires, and only on a target holding a Soul): tick it to count it.
- **Dimael S2:** the second hit on the ground area is now left out of the default total (see open questions).

**Text vs table, reviewed:** the 12 parts the page flags ("the SPRK skill text gives ...") are perk or gear hits the base
text doesn't describe, and they match the perk texts: Maya T3 S3 light (+40% as a 190% hit), Maya T3 S4 light (+20% per
Bleed stack, ×3), Lilia T3 S3 dark (the extra water drop), Gladi UT2, Kirze S3's Crystal explosion, Viska S1 (S4's hit).

### Open questions

- **Dimael S2, two hits:** one on the target (407.4% + 927) and one on the ground area (339.5% + 773). The text gives one.
  If an enemy takes both, the default total is short by the second.
- **Yanne vs Dragons (added 2026-12-09, Target race on the Damage tab):** her S4 +100% and UT4 +6-15% to Dragons,
  Neraxis T3 S2 dark (+16%) and his hidden effect (+30%), and her Dragon-only hits (S2 part, T3 S1 dark, UW, S3) now
  count when the target race is Dragon. Picking a Dragon Raid boss sets it. Open questions:
  - **How the race bonus stacks.** The tables give "DMG dealt to Dragons" with no hint of where it sits. The
    calculator adds the race bonuses together and applies them as one separate multiplier (S4 + UT4 = ×2.15), after
    the boss and non-hero multipliers. If the game adds them into the boss DMG or the non-hero bucket instead, Yanne's
    Dragon damage here is too high.
  - **Dragon or Draconian.** Every Dragon op has a Draconian twin. The four Dragon Raid bosses are set to Dragon;
    which race the game gives each of them isn't in the boss data. Draconian is in the menu in case.
  - Parts marked "only vs non-Hero" (38 parts, e.g. Cleo S2, Nicky S3) were already counted against every boss and
    still are.

## Correctly skipped

- **Enemy debuffs (34 effects, 21 heroes).** A negative ATK on the target, for example Clause S1's −20% ATK on
  the enemy. These lower the enemy's damage, not yours.
- **Empty values (21 effects).** The value is filled in by another operation at run time.

## Real gaps

### A. Buffs whose value is a formula (24 effects, 16 heroes)

The value is worked out in battle from another stat, so `hero_mods` drops it.

| Hero | Effect | Formula |
|---|---|---|
| Lilia | ATK % (perk 5751) | `$ByTargetMpRatio2(900)`: by Mana ratio, possibly up to +90% |
| Priscilla | flat ATK, self and allies | `$ByPhysicalAttack(150)`: 15% of her ATK; perk: 3% |
| Annette | flat ATK, self and allies | `$ByPhysicalAttack(50/100)` |
| May | flat ATK to allies | `$ByPhysicalAttack(5/10)` |
| Hanus | flat ATK | `$ByPhysicalAttack(50)` |
| Fallen Frey | flat ATK | `$ByPhysicalAttack(70)` |
| Class perk (Frey, Naila, Rodina…) | flat ATK | `$ByPhysicalAttack(50)` |
| Glenwys | flat ATK to allies | `$ByPhysicalDefense(80)`, `$ByMagicalDefense(80)` |
| Ricardo | flat ATK to allies | `$ByMagicalDefense(500)` |
| Isaiah, Shakmeh | flat ATK | `$ByMaxHp2(5/10)` |
| Chase | Crit DMG | `$ByHpRatioM(1000)`: by missing HP |
| Hilda | penetration | `$ByTargetMpRatio2(600)` |
| Erze | ATK % | `$ByErzeSkill1(100)` |
| Nyx | ATK % | `$ByNicxPower(100)` |
| Viska | ATK %, Crit DMG | `$ByViskaSoul(100/300)` |
| Taily | skill power | `$ByPiercePower(500)`: by penetration |

`$ByPhysicalAttack(n)` and the DEF and HP formulas are worked out from the caster's own stat. A hero who buffs
themself this way gains, in effect, +n/10 % ATK. For allies, the value depends on the support's stats, which the
support cards on the Buffs tab already handle for Priscilla, Annette and May.

### B. Positive buffs that land on a "Target" or "Parent" (about 20 effects, 13 heroes)

`hero_mods` treats Target and Parent as the enemy. These are positive buffs, though, so they most likely land on
an ally or on the hero:

- Dark Lord Kasel UW: +80% Crit DMG
- Ezekiel S4: boss DMG
- Hilda: +20% ATK and boss DMG
- Yuria: +30% ATK
- Taily: +50% ATK
- Lucias: +8% ATK
- Mediana perk: +10% ATK
- Glenwys: +30% Crit DMG
- Ophelia: +600 penetration
- Veronica: boss DMG

Each one needs the skill text checked before it changes. This is listed as an open question.

### E. Weakness on self or ally (8 heroes)

Cain, Fallen Frey, Isaiah, Kara, Nia, Shakmeh and Shea each carry a weakness with target 0 (self). This may be a
drawback (the hero takes more DMG) or a mark the hero applies by attacking. It needs the skill text checked.

### G. Damage that scales with HP or DEF, not ATK (fixed 2026-12-10)

Damage worth a share of the hero's own stat (`$ByMaxHp`, `$ByPhysicalDefense`, `$ByMagicalDefense`, per thousand:
`$ByMaxHp(50)` is 5% of Max HP) was dropped. Parts now carry that share, and the P.DEF, M.DEF and Max HP fields on the
Hero modifiers card fill it in (left at 0, it adds nothing).

- **Clause S2:** both hits lost their 100% of P.DEF; the flat now includes it.
- **Jane S4:** the coffin's 5% of Max HP every sec for 5 sec is a new S4 part.
- **Ricardo T3 S1 dark:** an extra hit worth 200% of M.DEF, a new S1 part marked with the perk.
- **Morrah S2:** a hit worth 30% of M.DEF, switched on by T3 S2 dark (see open questions).
- **Nicky S2:** the extra 1% of Max HP on each of the 7 hits, can't crit.
- **Shakmeh S4:** 1% of Max HP on skill hits, 1.5% with T3 S4 light; can't crit.
- **Phillop T3 light:** S2 +10% of Max HP, S3 1% of Max HP per sec, S4 1% of Max HP per attack on 5 stacks.

New parts are listed after the existing ones, so saved builds keep their part numbers.

**Hits outside S1-S4 (added 2026-12-09).** A scan of every damage op with a `$By` stat formula found six owned by a T5
perk or a soul weapon rather than a skill. They are new Skill picker entries after S1-S4, only for these heroes:
**T5 dark perk** (slot 5) and **Soul Weapon** (slot 6), with every damage part of that perk or soul weapon.

- **Sonia T5 dark:** 10% of Max HP, can't crit, 15% chance on attack (marked conditional).
- **Phillop T5 dark:** 10% of Max HP, 10% chance on normal attacks (marked conditional).
- **Phillop SW:** 1% of Max HP on normal attacks (2% with advancement 2), Collision +100% ATK, Headbutt +10% of Max HP.
- **Sonia SW:** 300% ATK, and 3% of Max HP every sec in Raging Magnetic Field (advancement 2), can't crit.
- **Shakmeh SW:** 5% of Max HP every 3 sec, can't crit (two parts, see open questions).
- **Neraxis SW:** `$ByDefense(30)`, read as 30 x (P.DEF + M.DEF) / 2 (see open questions). Uses both DEF fields.

No other hero has such a hit; the remaining `$By` formulas scale on the target (HP, ATK, distance) or a stack count.

## Skill books (fixed)

Each book entry in the tables reads `[skill, part, %]`, where part 0 means every part of that skill. The extractor
used to give every damage part the books aimed at the skill's main id, whichever part they named. It now gives each
part its own books. 364 of 560 part and book combinations changed, for example:

- **Kasel S3:** the books raise the ATK buff (part 1), not the hit, so the hit no longer gets +50%.
- **Morrah S2:** the books raise the M.DEF buff, so the DoT no longer gets +100%.
- **Lorraine S2, Demia S3, Lilia S1/S3, Erze S2/S3, Seria S3:** the books name a linked skill id (for example 1324),
  which the old code missed, so these parts now get +50%.

**Viska:** the 2026-12-04 tables have S1 book IV on part 3 (the ATK buff) and S3 book IV empty. The game client's
2026-12-06 tables have +25% on the hit for both, which matches the in-game text. Rebuilding from the client tables
fixes this; that rebuild also changes Aisha S3 (2 parts), Theo S3 (3 parts) and Lucikiel S2 (2 hits).

## Stat-based ATK (fixed 2026-12-09)

Buffs worth a share of the caster's own stat now count as flat ATK. The scale was checked against the skill text:
`$ByPhysicalAttack(50)` is 5% of ATK (Frey's T5 dark), `$ByMagicalDefense(500)` is 50% of M.DEF (Ricardo's T5 dark),
and `$ByMaxHp2(10)` is 0.1% of Max HP (Isaiah, Shakmeh), so that one is per ten thousand.

- **ATK share** (Frey T5 dark 5%, Priscilla S2 15% and T5 dark 3%, Annette S4 5% and 10%, May S1 0.5% and 1%,
  Hanus S4): worked out from the hero's stat ATK (gear and pet, before battle buffs).
- **P.DEF, M.DEF and Max HP share** (the class T2 perk **Offensive Guard**, ATK +50% of P.DEF, on 17 heroes; Glenwys
  T5 dark 8% of P.DEF and M.DEF; Ricardo T5 dark 50% of M.DEF): fields for P.DEF, M.DEF and Max HP appear on the
  Hero modifiers card for heroes that have one. Left at 0, they add nothing.
- **Buffs for one other ally** (Fallen Frey T3 S4 dark, "excluding self"; Shakmeh T5 dark; Isaiah S2 [Touch of
  Embrace]) are shown but not counted for that hero. The tables can't tell these from team buffs, so they are listed
  from the skill text in `tools/hero_mods.py` (`OTHER_ALLY`).

### Open questions

- **Which ATK the game uses** for `$ByPhysicalAttack`: the stat-page ATK (what the calculator uses) or the battle
  ATK with buffs. If it's battle ATK, these buffs are a little bigger than shown.
- **Hanus S4, two 5% ATK shares:** skill 9740 has two ops of `$ByPhysicalAttack(50)` (parts 1 and 6), both at the start
  of each wave. The text says "+5% of Hanus' ATK" once. Part 1 carries a requirement (ReqIndex 50000) that part 6
  doesn't, so one may be for allies and one for Hanus, but the tables don't say. Ticking the row counts +10%.
- **Shakmeh T5 dark:** three buffs of 0.05%, 0.05% and 0.1% under an unnamed condition (20). The text says 0.1%.
  It's moot for her own damage, since it goes to another ally.
- **Annette:** her S4 passive rows also list the T5 dark 5% buff, which the S4 skill triggers. Ticking both counts it twice.
- The ATK or CDMG card doesn't grow these buffs as ATK rises, so for these heroes "more ATK" is a little understated.

## Mana-ratio and HP-lost buffs (fixed 2026-12-09)

- **Lilia T5 dark** (`$ByTargetMpRatio2(900)`): +90% ATK at full mana, in proportion to how full the bar is.
- **Hilda S4** (`$ByTargetMpRatio2(600)`): +600 DEF penetration at full mana, the same way.
- **Chase S4** (`$ByHpRatioM(1000)`): +1% Crit DMG per 1% HP lost, up to +100%.

The Hero modifiers card gets **Mana orbs held (0–6)** and **HP lost, %** fields for these heroes. Left at 0, the
effects add nothing. The mana bar holds 6 orbs (seen in game, 2026-12-09), so the tables and the text agree: Lilia
+15% ATK per orb, Hilda +100 penetration per orb.

### Open questions

- Chase's ATK Spd per HP lost (`$ByHpRatioM(400)`) isn't counted, since the calculator works per hit.

## Hero-specific stack formulas (fixed 2026-12-09)

Each of these formulas counts a stack the hero builds up. The operation names the stack (`RecalculateValueByStates`);
the per-stack value matches the skill text, and the cap comes from the text:

- **Erze T5 dark** (`$ByErzeSkill1(100)`): +10% ATK per [Sweet Blood] stack, max 5.
- **Nyx S4** (`$ByNicxPower(100)`): +10% ATK per Blade stack.
- **Viska T3 S4 dark** (`$ByViskaSoul(100)`): +10% ATK per Soul, max 5.
- **Viska T5 dark** (`$ByViskaSoul(300)`): +30% Crit DMG per Soul, max 5. Its +50 Crit Chance per Soul isn't counted,
  since crit chance isn't part of the per-hit damage.

The Hero modifiers card shows one field per stack ("Soul stacks (0–5)", and so on). Left at 0, they add nothing.

**Not counted:** Taily T3 S4 dark (`$ByPiercePower(500)`, extra hit DMG grows with DEF penetration) works only in the
Arena (PvP).

### Open questions

- **Neraxis SW scale:** `$ByDefense(30)`. Every other stat formula is per thousand (checked against texts), which would
  make this 3% of average DEF, a few hundred damage. fabeR's text writes it as 30 * (M.DEF + P.DEF) / 2, and the user
  chose that reading (2026-12-09). Not checked against a real hit in game.
- **Shakmeh SW, two 5% hits:** each pulse has two identical ops of 5% Max HP (at 0.8 s and 1.0 s). The text says 5%
  every 3 sec once. Whole-skill totals count both.
- **Morrah T3 S2 dark:** the game data has it switch on a hit worth 30% of M.DEF on S2's targets each second; the perk
  text only mentions 7% less DMG taken from bosses. The calculator lists the hit as a T3 S2 dark part.
- **Viska UW counted once:** the Soul debuff (M.DMG taken 25-60%) is listed under the S1 forms and again under skill
  4346, set off by an S4 perk op. The UW text describes one debuff, so the calculator counts it once. If the two
  copies stack in game, Viska is under-counted by up to 60%.
- **Gear effects with one value:** about 150 still have one value at every star. Their texts give that part a fixed
  number; the star changes something the calculator doesn't model (duration, mana, a stack cap, ATK Spd).
- **Ten effects still marked "skill level"** (Priscilla, Crow, Shamilla, Seria, Lilia, Kara, Glenwys S4) are gated on
  something other than a gear star; they count as always on.
- **Erze "[Soaking Blood] per stack":** +25% DMG dealt ×6, which the S4 text doesn't describe.
- **Nyx's Blade stack cap:** the text doesn't give one, and the state table's MaxStack (1) clearly isn't the count.
  The field accepts any number.

## Who a buff reaches (fixed 2026-12-09)

A buff the skill puts on a state reads its target as Target or Parent, which says nothing about who holds the state.
Neither does the skill's own target type (most of these are 0). So each one was checked against the skill text and
listed in `tools/hero_mods.py` (`WHO_FROM_TEXT`):

- **For the hero:**
  - Dark Lord Kasel UT3: +80% Crit DMG in [Dark Lord] state.
  - Yuria S2: +30% ATK under the Shield.
  - Ophelia S2 [Death]: +600 penetration.
  - Veronica UT1: boss DMG on crit, up to 10 stacks.
  - Hilda [Void Frenzy]: +20% ATK, +50% boss DMG.
  - Ezekiel [Fury]: +20% boss DMG.

  The Hilda and Ezekiel values are in the tables but not in the text.
- **For allies:** Glenwys UT4 (Crit DMG and non-hero DMG for self and an ally), Mediana T3 S1 light (+10% ATK to
  healed allies).
- **On enemies:** Nia S2 [Enhanced Hunt Mark] (+40% P.DMG taken), Shakmeh S3 (+20% P.DMG taken), Shea T3 S3 dark
  (+15% DMG taken).
- **Drawbacks on the hero, not counted:** Kara's Siege Weapon (takes 30% more DMG), Isaiah S4 (takes 25% more),
  Fallen Frey S4 (takes 15% more).
- **Left out:** Lucias S4 (+8% ATK) and Taily S2 (+50% ATK) aren't in their skill text, and Cain's weakness has no
  text either. The Crow, Kirze, Lilia and Zafir entries have no value in the tables.

A value written `'TRUE'` in upper case was missed for "DMG to non-hero enemies". Reading it fixed Glenwys UT4, Nicky S2
("If the target is not a Hero, increases DMG by 100%"), Cecilia UT4 and Lavril S4.

## Stacking effects (fixed 2026-12-09)

Only 4 of the 399 passives could stack before; every other passive was on or off. Laudia's [Blessing of Oasis]
(+30 penetration a stack, 10 stacks, 14–20 with her UW) counted once. Each stacking sentence in every hero's skill, UW
and UT text was read and matched to the effect it multiplies. The list is `STACKS` in `tools/extract_heroes.py`: per
effect kind, a cap; any other effect of the same passive counts once. Gear that sets or raises a cap changes the picker.

- **Passives:**
  - Laudia S4 ×10, 14–20 with her UW.
  - Gau S4 ×20, 30 with UT4.
  - Selene S4 ×3.
  - Reina S4 ×8, +2 with UT4.
  - Aisha S3 M.DEF down ×10, S4 Crit DMG ×10.
  - Theo S1 Crit DMG ×30.
  - Lavril S3 ×10, +2 with UT3.
  - Seria S4 Crit DMG and non-hero DMG ×15.
  - Erze S4 ×25.
  - Isolet S4 ATK ×15.
  - Talisha S4 ×60.
  - Hanus ATK and penetration ×15.
  - May S1 ×8, non-hero DMG ×10.
  - Valance [Manipulated] ×7.
  - Esker S4 ×13, S3 DMG ×10.
  - Artemia [Blessings of Light] ×10.
  - Bernheim S4 ×50.
  - Yuria [Stigma of Stars] ×15, 25 with UT4.
  - Epis S4 ×100.
  - Nia ATK ×5.
  - Scarlet S4 P.DMG taken ×10.
  - Shakmeh [Grudge] ×5, 6–12 with UT2.
  - Gremory [Pippi's Mark] ×10.
  - Lewisia ATK ×10–25, only with UT4.
  - Jane UT2 ×8.
  - Rehartna S4 boss DMG ×3, 6 with UT4.
- **Gear:**
  - Lilia UT3 Crit DMG ×30 (2–5% a stack by star).
  - Epis UW ATK ×5.
  - Reina UW Crit DMG ×5.
  - Nyx UT2 ×5.
  - Gladi UW Crit DMG ×10.
  - Baudouin UW ×7.
  - Glenwys UW ×4.
  - Kara UW ATK ×15–40 by star.
  - Kara UT3 M.DEF down ×20–50 by star.
- **Lilia UT3:** the 30-stack cap is from the user; the UT text gives none. Its Crit DMG was a flat 2% at every star
  and is now 2/2.4/2.9/3.5/4.2/5% from the text. It was listed twice (two linked skills) and now counts once.

### Confirmed and found (2026-12-09)

- **Confirmed by the user:**
  - Lilia UT3 stops at 30 stacks at every star.
  - Glenwys UW doubles its bonus at 4 stacks; this is now modelled.
  - Laudia's T3 S4 light only stacks faster.
- **Found in the client tables:** these stacking buffs sit on active skills, so the modifier list missed them. They
  are now listed (`SKILL_BUFFS` in `tools/extract_heroes.py`):
  - Zafir S1 Crit DMG +5% a use, ×18 (op 4610:3).
  - Naila S2 [Wind Reading] Crit DMG +5% on a dodge, ×10 (passive 2124).
  - Glenwys S1 P.DMG taken +4%, ×7 (op 8710:2).
- **Already counted:** Nyx S4 ATK +10% a Blade, through the Blade stack field (`$ByNicxPower`).
- **Not stacking:** Chrisha holds one Light at a time; each skill clears the others.
- **Star values:** stacking gear now takes them from the item text. These were stuck at their 0★ value:
  - Glenwys UW.
  - Baudouin UW.
  - Gladi UW Crit DMG.
  - Jane UT2 Crit DMG.
  - Nyx UT2 Crit DMG.

- **UT4 star values (fixed):**
  - Reina's UT4 sets her S4 Crit DMG to 2/2.4/2.9/3.5/4.2/5% a stack by star and raises the cap to 10.
  - Rehartna's UT4 sets her S4 boss DMG to 3/3.6/4.3/5.2/6.2/7.5% a stack and the cap to 6.

  Both come from SetSkill and ChangeStateValue ops 9100184x and 9100484x in the client tables. They count at the
  UT4's star now (`vsFrom` in `STACKS`).

- **Phillop S4 (fixed):**
  - The row listed as his S4 (skill 645, ATK +0.8%) was his UW's Dragon Rage. The UW row already counts it, so the
    copy is dropped. The UW now grows by star (0.8–2% a stack, 100 stacks).
  - His real S4 (skill 640) lowers the target's P.DEF by a flat 15 + level scaling (3,559 at level 100), up to 5
    stacks. It counts as a new modifier kind, flat DEF off the target, in the "Flat DEF shred" step.
  - No other hero has a flat enemy DEF reduction in the tables.
- **Hilda S4 (fixed):**
  - [Void Frenzy] switches her mana-based penetration off (`EnablePassiveSkill 8140 False`) and sets it to 1000.
    The reader read that switch-off as "also count skill 8140", so ticking both rows counted 1600. Now 1000.
  - T3 S4 dark sets both penetration values to 0 ("no longer applies"). It now cancels them.
  - In [Void Frenzy], UT4's ATK grows by star (20–50%); it counted 20% at any star.
  - Her UW's ATK (20–50% by star) counted 10% at any star, plus a duplicate row. T3 S4 dark's normal-attack boost was
    also listed twice. Both duplicates are dropped.
- **Hanus (fixed):**
  - Ammo stacks: S1/S3 use, S2 use (with UT2) and T3 S4 dark every 10 s all add to one counter (states
    `Hanus_AttackPower`, `Hanus_PiercePower`), capped at 15: +15% ATK, +300 penetration. They were three rows that
    could count 31 stacks; now one row. The 300 in the text is the Ammo cap.
  - UW: its 12-stack count multiplied the Crit DMG too (+600% at 5★); now Crit DMG counts once and only the missile's
    boss DMG stacks, 1–2.5% by star (30% at 5★ ×12). The missile's duplicate S4 row is dropped.
  - UT2: both of its value ops counted (5.6% a stack, 280% at 50); now 1.6–4% by star, 80–200% at 50.
- **Whole-roster sweep (2026-12-09):**
  - **Stacking gear:** 33 UW/UT rows with a stack count multiplied every effect, flat ones too, and the count defaults
    to the max: Kibera UT1 +5000% skill power, Mitra UT4 +1250%, Rebel Clause UW +2500 penetration, Jane UT3 and
    Gladi UT4 +500%, Naila UW +500% DMG taken. Each row now says from its text which effect stacks, its cap and its
    star values (`GEAR` in `tools/extract_heroes.py`).
  - **Star values from the game data:** a UW/UT has one op per star; 95 gear effects now read their six values from
    them (Gau UT2 Crit DMG 20–50%, was 50% at any star).
  - **Effects gated on a gear star:** some passives list six ops, one per UW/UT star, all counted at once and without
    the gear (Kasel S4 non-hero DMG 30% ×6 = 180%, Frey 200% Crit DMG, Riheet 1800 penetration). Each set is now one
    effect on the gear row, valued by star.
  - **One row per effect:** a skill linking another copied its effects, and gear-only passives had rows of their own,
    so ticking every row counted some buffs two to four times (Theo Crit DMG 820% → 220%, Kara 640% → 220%). Each
    effect now sits on one row; passives that only a UW/UT turns on stay on that gear row.
  - **Kibera's UW:** you equip one of three swords. The row has a sword picker (default Veil); Night Sky and Veil were
    counted together before.
  - **Gear values written into skill parts (2026-12-09):** a gear also sets or adds to a skill part's value per star
    (`SetSkill`, `SetSkillValue`, `ModSkill`, `ModSkillValue`). 92 effects kept the skill's own value at every star:
    Isolet UT3 P.DMG taken 10% (25% at 5★), Crow UW ATK/Crit DMG 30% (75%), Viska UW 10% (25-60%). They now follow
    the star, and so do the passive-row copies the gear switches on (60 more). Where a gear both switched a part on and
    set its value, both counted (Gau UT2 Crit DMG 70% at 5★, 40% at 0★); the set value wins now.
  - **Copies of switched-on parts:** a part a gear or perk switches on was copied onto every row linking it, so all
    rows ticked counted it up to four times (Ezekiel S1 Crit DMG, Scarlet penetration, Taily S2 ATK, Shea, Annette).
    One copy now. Viska UT4's five per-Soul ops (1-5 Souls) were summed; it's one effect, up to 5 stacks. Glenwys
    UT4's buff counted 60% Crit DMG without the UT4; it's on the UT4 row now, for Glenwys herself.
  - **Shared counters:** Artemia's four Blessings of Light rows are one state, capped at 10 (was up to 40). Debuffs
    switched on per skill or form count once (Priscilla T3 S2 dark 30%, was 120%; Hilda T3 S4 light 2% per Void stack).
- **Skills switching other skills off (fixed, all heroes):** `EnablePassiveSkill …, False` is now read as "turns off that
  skill's row" instead of "also counts that skill". This removed wrong copies for Kara (−20% ATK on S1–S3) and Chase
  (S2 skill power on four rows). A `SetSkill` to 0 cancels the part it sets.
- **Rehartna S4 Crit DMG (fixed):** her T3 S4 dark perk switches on +12% Crit DMG for all allies a stack (screenshot from
  the game, 2026-12-09). It stacks with the boss part: 3 stacks, 6 with UT4, so 36% or 72%.

### Open questions

## Unique weapons, treasures and soul weapons (fixed 2026-12-09)

Every UW and UT of every hero in the picker was checked against the game's operations, then every soul weapon.

### Fixed
- **Extra hits (new slot 7).** UW, UT, perk and passive procs ("deals additional P.DMG equal to 400% of ATK") are now parts of their own: 96 parts on 39 heroes. Each names its modifier row. A UW/UT hit takes the ratio of the star picked on that row (5★ while the gear is not owned, so the picker still shows a number). Race-only hits carry their race.
- **Soul weapon damage (slot 6)** now lists every soul weapon hit. Before, it listed only the stat-based ones (Phillop, Sonia, Shakmeh, Neraxis): 54 heroes have one now.
- **Soul weapon buffs: a new "Soul weapon" section.** It has one row for the cast and one for each advancement, from SoulWeaponSkillTable (128 rows on 66 heroes). An advancement counts only while the cast row is on. A value an advancement *sets* replaces the cast's value: Kasel's +30% ATK becomes +50%, not +80%. Effects of the skills that charge the SW are rows too (Cleo: +25 DEF Penetration per SW hit, up to 20 stacks).
- **Race-only effects** now count only against that race: Yanne's SW is +20% DMG taken, or +60% vs Dragons and +40% vs Draconians. Before, all three were added together.
- **Gear that changes a value another row holds** (ModSkill). It now adds to that effect where the effect counts, with its stacks: Yuria UT3 +25% on S3's M.DMG taken, Seria UT4, Artemia UT4 and T3 S4 light, Xerah UT1, Gremory UT3. It used to count on its own or not at all. Artemia's S4 has four forms with one stack between them, so the add-on is counted once.
- **Yuria S3** (+30% M.DMG taken) was not a row. It is one now.
- **Gear that changes only a part** gets a row to set its star:
  - Cleo UW adds 3–7.5% ATK per Ember stack to S1–S3. The "Target stacks" input shows once the UW is owned.
  - Chase UT2 sets S2's per-second hit to 40–100% ATK.
  - Changing a modifier row now updates the picked part's ratio straight away.
- **Erze UW** sets the cap of the S4 ATK stacks (80–200 by star). Without the UW the stacks count nothing.
- **Bernheim UT4** raises the Breakdown cap from 50 to 70–100 by star.
- **Mitra UT2** is now a row: its boss DMG goes on Mitra herself.
- **Hit counts.** Identical parts in one skill block counted once per attack. Gau S1 and Lucias S3 were double.

### Gear with no row, on purpose
85 UW/UTs of heroes in the picker change nothing this calculator models: Mana, cooldown, CC, ATK Spd, heal rate, dispels, durations, target count. (Found by a one-off check of every hero's UW/UT text against the rows.) These are damage-related but not modelled:
- Crit Resistance reduction (Miruru UT1, Rodina UT4, Nia UT1, Ripine UT2): crit is on or off here, there is no crit chance.
- P.Block (Nyx UT1) and M.Dodge (Shamilla UT1) reduction.
- Proc chances (Theo UT2/UT4, Zafir UT3, Kirze UT3, Hilda UT1).

### Open questions
- ~~**Isolet UT4** raises the max stacks of [Explosive Reaction] by 5–10. Do those stacks change damage?~~ Answered 2026-12-10: the tables raise the max of `Isolet_AttackUp`, the S4 ATK +4% stack, to 20–25. Now counted.
- **Cain S2:** three identical ops are merged to 1 hit per attack. Is that right in game?
- **Luna:** the distance hit shows its point-blank value.
- **Variant parts added to existing skills:** Nia S1 6814/6815, Cecilia S1 7018 Crushing Kick, Cain S3 9836, Mitra S4 3546, Talisha S2 9924, Riheet S1 side parts.
- **Extra-hit DoTs and state procs** are not included in slot 7.
- ~~**UW hits whose value is the same at every star** show that value; it is not checked against the item text.~~ Answered 2026-12-10: 11 of them were the 0★ value at every star (see the hero-by-hero audit).
- **Not modelled:**
  - Requina UT4 and UW ($ByOwnRequinaPoisonAmp)
  - Ripine UT4 (Otherworldly Curse stacks)
  - Maya UT2 (Seves' ATK)
  - Naila UT4 (Guild War only)
- **Xerah UT1's** second +50% applies only during the S4 state.
- **Normal attacks.** Skill power aimed at normal attacks is not modelled, because the picker has no normal attacks. Viska S4 is counted under S1. Yanne S3's normal-attack change is not modelled.
- **Soul weapon durations** are shown per effect. The aura debuffs (Yanne: 1.5 s, refreshed every second) are counted as always up while the SW row is on.
- **Hidden heroes (not in the picker):** add-ons whose base effect is in no row: Taily 7630:6, May UW 9010:3, Juno T3 S1 light 9419:2.

## Hero-by-hero audit (2026-12-10)

Every hero in the picker was checked against the client tables (SPRK client of 2026-12-06) and faber's skill text. For each skill, book, T3/T5 perk, UW, UT and soul weapon, the text sits next to what the card models. 223 lines mention damage with nothing modelled. About 170 of those only affect defense, Mana, cooldown, ATK Spd, crit chance, targeting or PvP, which this calculator leaves out.

### Fixed
- **Skill buffs and debuffs** are now a card section: 38 rows on 32 heroes, one on/off row per skill. Examples: Kasel S2 P.DMG taken +25%, Roi S2 team ATK and DMG +20%, Theo S2 M.DMG taken +50%. Until now these went into Team buffs by hand. Left out:
  - skill books (see the open questions)
  - skills that only a perk, gear or soul weapon fires
  - effects another row already counts
  - effects that something else switches on
- **UW/UT extra hits by star.** 11 heroes' UW or UT hits used the 0★ ratio at every star. They now follow the star, and each value matches the item text:
  - Gau, Arch, Crow, Seria, Lilia, Kirze, Chase, Dark Lord Kasel, Hanus and Lucikiel UW
  - Theo UT3
  - For example, Chase 30% → 75% and Kirze 500% → 1250%.
- **Kasel SW Advancement 2** sets the soul weapon's per-second hit from 150% to 300% ATK while that row is on. It is the only advancement that sets a hit's ratio.
- **Parser:**
  - **Switched-on parts that fire another skill are followed:**
    - Lorraine SW Advancement 2: M.DEF −25%
    - Mirianne SW Advancement 2: ignores DEF, +30% on S3
    - Estelle T3 S3 light/dark: non-hero DMG +15% for allies
  - **P./M. DEF penetration** now counts as penetration: Epis S3 and T3 S3 dark, Zafir SW Advancement 1, Theo S4.
  - **Buffs the parser placed on the wrong side** are now read from the text:
    - Mitra T3 S2 dark: Crit DMG +50%
    - Cecilia T3 S2 light: non-hero +20%
    - Hilda SW Advancement 1: DEF −30%
    - Xerah [Darkness Awakened]: non-hero +50%, and 100% with T3 S4 light
    - Dakaris S2: ATK
    - Reina S2: ATK
  - **A hero skill no longer counts a perk's effect it fires.** Annette S4 would have counted T5 dark without the perk.
- **Stack caps that a perk, advancement or treasure changes.** A T3 perk can now raise a cap.
  - Selene S4: 3 → 5 with T3 S4 light
  - Gremory Mana Charge: +2 with SW Advancement 2
  - Bernheim soul weapon DMG: 15 → 30 with SW Advancement 2
  - Talisha S4: 60 → 72–90 with UT4
  - Isolet ATK stack: 15 → 20–25 with UT4
  - Esker S3: 10 → 4 with T3 S3 dark
  - Valance [Manipulated]: 7 → 10 with UT3
  - Naila Crit DMG: 10 → 20 with T3 S2 dark
  - Talisha S3: ATK +5% per use, up to 10
- **Double counts removed:**
  - Roi T3 S1 dark repeated S1's P.DMG taken.
  - Erze's UW repeated her S4 ATK stack.
- **Veronica T3 S3 dark** makes her S3 debuff all DMG taken. The P.DMG half is now added.
- **Xerah skill 7744** is the [Darkness Awakened] state (on/off), not a stack.

### Where the text and the tables disagree (flagged, tables kept)
- **Esker T3 S4 light.** Text: "Increases the ATK boost by 40%." Tables: only sets S4's max stacks to 13, which is unchanged. Nothing added.
- **Esker T3 S3 light.** Text: "Increases DMG by 40%." Tables: switches S3 to its stacking form, with no DMG op. Nothing added.
- **Esker SW Advancement 2.** Text: Crit DMG +10% per stack. Tables: switch on 5% DEF penetration (op 3 of the cast). The tables' value is used.
- **Reina T3 S1 light.** Text: 150% ATK additional DMG at 10 Wound stacks. Tables: max Wound 10 and a Mana cost change, with no damage op. Nothing added.

### Open questions
- **Annette T3 S1 light, Annette T3 S3 dark and Lewisia T3 S1 dark** each add "+25% M.DMG taken", the same as the skill's own debuff. Both count now. Does it stack in game?
- **Cain S3:** the +632 ATK goes to the ally it is cast on (at 10 DEF stacks). Turn it on only for that ally.
- **Not modelled:**
  - Priscilla T3 S1 dark: Crit DMG +150% on S1 only
  - Viska SW Advancement 1: +5% DMG per Soul
  - Rebel Clause SW Advancement 2: DMG that ignores DEF +30%
  - Riheet SW [Black Moon Force]: DMG +5% per stack, max 3, +2 with Advancement 2
  - Esker SW ATK +12%: stacks to 5, or 7 with Advancement 1; the SW row is on/off
  - Annette S2 in [Overcharge]: allies' non-hero DMG +10%
- **PvP only, not modelled:** DMG to heroes from Cecilia T3 S4 dark, Gladi T3 S2 dark and Theo T3 S2 light.
- **P. and M. DEF penetration** both count as penetration for any hit. Only the hero's own damage type matters in practice.

## Skill books (2026-12-10)

Every book is now counted as learned (user's call). "DMG +x%" books on a damage part were already counted. The other book effects go where the game applies them:
- **"ATK Boost +x%" books** make the skill's own buff stronger. Kasel S3 ATK 220 becomes 330 with all three books. 38 heroes in the picker have these. The buff still counts only while its row is on.
- **Books that raise a value another row holds** count with that row:
  - Rodina S1: the S1 passive's DMG +50% becomes +62.5%.
  - Gremory: Mana Charge DMG +2% per stack becomes +5% per stack.
  - Also Yanne S1, Requina S4, Esker S3 and Xerah S1.
  - Lorraine S4's books raise her T3 S4 dark bonus, so they count only with that perk.
- **Books that switch on an effect:**
  - Selene S4 book IV: Crit DMG +10% per attack.
  - Reina S4 book IV: DEF penetration +250.
  - Priscilla S4 book IV: Crit DMG +30%.
- **Timed book effects** join the skill's own on/off row:
  - Dimael S2: M.DMG taken +30%, 6 s.
  - Rodina S2: Crit DMG +50%, 20 s.
  - Maya S3: ATK +20% for 10 s after a kill.
- **Lasting book effects** go in a "Skill books" row that always counts:
  - Isolet S4: Crit DMG +50%.
  - Riheet S4 and Ripine S4: DMG +15%.
  - Valance S4: allies' ATK +15%.
  - Rodina S1/S3/S4 book IV: Crit DMG +50% on that skill's hit only.
- Books on extra hits (Cleo and Aisha T5 dark, Seria S4) add DMG to that hit.
- **Not counted:** books that change Mana, cooldown, healing, shields, crit chance, ATK Spd or DEF. Also Maya's books for Seves, and Hanus S2's books, which raise a DMG +8% stack no row holds yet.

### Where the book text and the tables disagree (flagged, tables kept)
- **Aisha S2.** Each book has two identical ops on the T3 S2 dark boost. With the perk, the boost goes from 200% to 300%. The text implies 250% (+10/15/25% of 100%).
- **Esker S3 book IV.** Text: DMG +25%. Tables: +60 on a value of 300, which is +20%.
- **Veronica S1 to S3, "DMG +10/15/25%".** The tables change a value slot (number 10) that the op does not have, so nothing changes. Nothing is added.
- **Valance S3.** The books fire other skills (11151 to 11153), which were not checked.

## Text vs tables sweep (2026-12-11)

Compared every shown hero's S1-S4 text (ratios, flats, hit counts) with the parts the calculator uses, then followed up each mismatch in the client tables.

### Fixed
- **Extra hits kept no flat.** 32 extra-hit parts (UW/UT procs, perk and passive hits) had a flat of 0 instead of the op's own flat, which grows with level. Examples: Seria's non-Hero S3 hit (734 + scaling), Dakaris UT3 (385), Xerah S2 passive (485), Annette S4 passive (648). 15 hits that ignore DEF weren't marked either (Lucikiel's UW and hidden hits, Seria, Gladi UT2, Kibera T3 S4 dark).
- **Roi S1 [Mortal Wound].** Each of the 3 hits leaves a stack, 15% of ATK a tick for 16 s. It was missing because the hits sit in chained skills 434-436, where the extractor read hits but not DoTs. Roi was the only hero affected.

### Checked, no change
- The other text mismatches are buffs, shields or heals ("ATK +220", "absorbs 1,297"), per-stack numbers the parts already carry (Crow S3, Mitra S3, Hilda S3, Riheet, Ripine, Cleo), or hits listed in another slot (Lucikiel's [Pain of Doom] is in S4).

### Open questions
- **Seria S3 vs bosses.** The text says S3 adds 436.8% + 734 that ignores DEF against non-Heroes (and 456.9% + 773 in Moonlight). The tables fire it from S3 (skills 5552/5553, on S3's hit, S3's level). The calculator lists it under Extra hits, off by default, so S3's whole-skill total vs a boss leaves it out. Should it move into S3?
- **Requina S1 and S2: "5% of ATK per Tickle Tickle Potion stack".** The tables write it as `$ByOwnRequinaPoison(50)`, a formula that isn't in the client code. It isn't counted. The cap is S4's poison MaxStack, which her UT raises (60-110).

## Erze recheck (2026-12-13)

Every Erze skill, book, perk, UT, UW and soul weapon effect was checked against the text and the tables (5610-5653, 600056xx, 910056x5, 930056xx).

### Fixed
- **T3 S1 dark** ("each use +10% DMG, up to 30"): counted once, on S1's first hit only. It now stacks with an "S1 uses (T3 S1 dark)" counter, up to +300%, on both S1 hits (5610_5/6).
- **S2 [Eternal Thirst]** (5650: DMG +25% for 15 s; switches on S3's non-Hero hits): it was the "[Soaking Blood] per stack" row, up to 6 (+150%). It is now one on/off state. An older save holding more than 1 counts once.
- **S2's first hit** needs 1 [Soaking Blood] stack, which S2 itself inflicts, so it now counts by default. The 2nd and 3rd hits (3 and 6 stacks) stay conditional.
- **Soul weapon:** +2% DMG per Essence of Greed stack (4% with Advancement 1) was counted as one stack. The row now takes stacks, 15 or 30 with Advancement 2. Advancement 2's +200% at max stacks counts with that row; it used to need a separate passive row ticked.
- **S4 [Life Drinker] and the UW stacks** (done earlier that day): shown at their boosted value and named.

### Checked, no change
- S1/S2/S3 books (+10/15/25% each), S4 books (ATK boost), T3 S3 dark (+100%), T3 S4 dark (+200% ATK boost), UT1 (P.DMG taken 1-2.5% a stack, 10), UT2 (S2 +50%), UT3 (S3 +20-50%), UT4 (ATK boost +20-50%), T5 light, T5 dark (+10% ATK per [Sweet Blood]).

### Open questions
- **S1's extra hit at 5 [Sweet Blood]** and **S2's 2nd/3rd hits** are conditional (tick them). During [Eternal Thirst] S1 keeps its 5 stacks, so its extra hit fires on every cast.
- **Advancement 2's +200%** fires at 29+ stacks (93005612_5: Erze_SoulWeapon_Buff MoreOrEqual 29). The calculator counts it whenever Advancement 2 is on.

## Live patch of 2026-12-11/12 (2026-12-13)

heroes.js and bosses.js are rebuilt from the live patch tables (client of 2026-12-12). The patch changed about 400 game operations: Morrah, Esker, Shea, Isolet, Lewisia, Requina, Gladi, Kara, Viska, Theo, Reina, Cleo and the Guild Conquest Tyrfas. Every hero row keeps its position, so saved builds still tick the same rows.

### Changed by the patch (now in the data)
- **Morrah:** S1 Flame stacks now add M.DMG taken +0.5% each, up to 120 (+60%). This is one row of up to 120 stacks; S1, its auto attacks and S4 all add to the same count. T3 S4 dark is now M.DEF -30% (was M.DMG taken +40%). T5 dark is now ATK +10% of her M.DEF for one ally (was skill DMG +100%). The soul weapon is ATK +10% plus 5% of her M.DEF (was +60%). T3 S2 light/dark and T3 S3 light no longer do damage: their rows are kept, empty, so later rows don't move.
- **Esker:** S4 stacks up to 7 (13 with T3 S4 dark). S3's DMG stacks go up to 10 (5 with T3 S3 dark, which now adds a stack per kill; the same stack, so it isn't counted twice). S2's ATK, Crit DMG and DEF Pen stack up to 10. T3 S2 dark doubles S2 for Esker alone. T3 S3 light is now +60%. T5 light is now Crit DMG +20%. UW is now M.DMG taken 25-60% on a crit. UT3 is now S3 DMG +20-50%. Soul weapon: ATK +12% a stack, up to 5 (7 with Advancement 1, which also adds Crit DMG +20% a stack); Advancement 2 now only cuts cooldowns, so its row is empty.
- **Shea:** S3's "DMG to bosses +20% in [Trance]" is gone.
- **Isolet:** T3 S2 dark is now +80%; T5 dark gives allies +10% DMG to bosses (was 5%).
- **Lewisia** UT values (30-75%, were 20-50%), **Requina** UT1 (28-70%, was 34-70%), **Gladi** UW (6-15% by star, was 4-15%) and **Kara** S2 (3.1% a Focused Fire stack, was 2.9%).
- **Viska:** the text now matches the tables the calculator already had (S1 ATK +180, no S3 extra hit on non-Heroes, S4 +10% to non-Heroes with 1 enemy).
- **Theo** UT2 and **Reina** T3: chance and Mana Cost only, no damage change.
- **Tyrfas (Guild Conquest):** HP 300T (was 100T). The knockdown window is now M.Weakness +180% only, and it opens after enemies Block 100 of his attacks during Avalanche (40 more each later Avalanche). New **[Frozen Shell]**: after each Avalanche he takes 60% less DMG from Heroes while its stacks last (15 from the first Avalanche, 4 more each later one; each M.DMG DoT tick removes 1). It is listed on his card; Use doesn't apply it, since it depends on the fight.

### Fixed while checking (bugs from before the patch)
- **Damage parts the game calls "state damage" (GetStateDamageR, 59 parts in 19 heroes) took their damage type from nothing:** the engine treated them as physical, so M.DMG-taken and M.DEF-reduction effects never applied to magical heroes' state parts. The game takes the type from the skill (StatController.GetDefaultDamageFlag); each hero now carries its damage type (CreatureTable AttrType) and those parts use it. Changed: Cleo, Pavel, Morrah, Jane, Lewisia, Kara, Riheet and Ripine. Physical heroes are unchanged (checked over all 855 parts).
- **Rows that only raise a stack cap from a T3 perk** were named "T3S4L : " and the like (Selene, Naila, Esker). They now read "T3 S4 light".

### Open questions
- **Morrah's UW** ("doubled against 100+ Flame stacks") and **T3 S4 dark** (100+ Flame) count whenever ticked, as if the target always has 100+ Flame.
- **Morrah's soul weapon Advancement 2** (M.DMG taken +25%, +80% against bosses) is not modelled, before or after the patch: its condition (ConditionType 21) isn't decoded.
- **Esker S2's "DMG dealt +1.5% per stack"** (6926_1, ModAttackByRace 'None') is not modelled; its DEF Pen half is.
- **Esker S2** gives ATK and Crit DMG to random allies, so the stack count is what the picked hero holds, not always 10.
- **State damage type:** the skill's own type (SkillTable AttrType) doesn't decode cleanly, so each hero's type is used for all its state parts. No hero's other hits disagree with it.
- **Requina UT4** (`$ByOwnRequinaPoisonAmp`) changed to (35, 4-8) from (35, 5-9); it is still not modelled.

## Stacking sweep (2026-12-13)

After the Erze stacking fixes, every hero was checked for the same bug: an effect that stacks in the game but was counted once. The check took each row's effects whose game state stacks (the state's MaxStack in StateTable), on rows the page only turns on or off, and compared each with the skill text. Perks have no stack control on the page, so a stacking perk now counts per stack of a counter typed under "Passives, marks and stacks" (e.g. "T5 dark stacks (0-5)"). It counts 0 until set, as Erze's T3 S1 dark already did.

### Fixed
- **Concentration (T2, 12 archers):** Crit DMG +4% every 5 s, 25 stacks. It counted +4%; it now counts per stack, up to +100%.
- **T3/T5 perks counted once:** Gau T3 S1 dark (+15% S1 a use, 10), Selene T3 S4 dark (ATK +5% a battle, 10), Maria T3 S4 light (ATK +10% per cursed target, 5), Miruru T3 S4 light (ATK +0.5% a crit, 100), Reina T3 S4 light (+4% to non-Heroes a stack, 8) and T5 dark (Crit DMG +10% a skill, 10), Naila T5 dark (ATK +3% a crit, 10), Nyx T5 dark, Lorraine T5 dark, Rebel Clause T5 dark, Ripine T5 dark (each a battle, 5), Mitra T5 dark (Crit DMG +0.5% a crit, 120), Theo T5 dark (+1% to non-Heroes, 20), Viska T3 S3 dark (S3 +10% a use, 10), Seria T3 S3 dark (+15% a use, 10), Lilia T3 S1 dark (+20% a use, 15), Talisha T3 S1 dark (+20% a battle, 20) and T3 S3 dark (boss DMG +2% a use, 10), Cecilia T5 dark (ATK +0.5%, 200), Chase T5 dark (+1% to non-Heroes a second, 60), Xerah T5 dark (M.DMG taken +2%, 10), Dark Lord Kasel T5 dark (ATK and boss DMG +1% a normal attack, 30), Lucikiel T5 dark (DMG +5% every 6 s, 10), Hilda T3 S4 light (M.DMG taken +2% per [Void], 20 or 40 with UT3), Cain T3 S2 light (S2 +30% per [King of the Desert], 5).
- **Rows that now take a stack count:** Cleo S4 Ember (12: T3 S4 light M.DEF -2.5% and UT4 M.DMG taken per stack), Pansirone S4 with T5 dark (ATK +5%, 20), Cain S4 [King of the Desert] (ATK and S4 DMG, 5), Dakaris S1 [Will of Resistance] (+25%, 2), Riheet [Black Moon Force] (DMG +5%, 3, 5 with SW Advancement 2), Tanya soul weapon (P.DEF -5%/7%, 10), Nicky soul weapon ([Grudge of Hartnon] P.DMG taken, 15), Hanus soul weapon (Crit DMG +30%, with Advancement 1 ATK +6% and 2 DMG +3%, 7 in Guild battles), Gladi UT3 (S3 +8-20% a use, 15).
- **Effects added to an existing stack:** Selene UT4's non-Hero DMG and Isolet T3 S4 light's non-Hero DMG counted once on rows that already stacked; they now stack with them.
- **Shared counters:** Veronica's [Top Financier's Knowledge] (Crit DMG +30% and her skills +10% a stack, 5) is one counter for her four S4 rows. Nyx's UW normal-attack bonus (+1% per Blade, 5) uses the Blade counter of her S4. Viska's SW Advancement 2 (+75% to S3 each soul weapon use, for good) has a counter of soul weapon uses.
- **Skill power on identical copies of a hit** (one damage part that the tables list two or three times, e.g. once for bosses) was added once per copy: Kasel T3 S1 light and UT1 on S1 counted double, Cain T3 S2 light and UT2 on S2 triple (UT2 +150% instead of +50%). Each row now adds the largest of the copies, as for skill books.
- **Skill power on a buff** (Veronica's "effects of all active skills +10%") now uses the stack count too.
- **Cleo UT4** also switched on the same Ember debuff inside T5 dark's and S2's skills, which an older merge had hidden by accident. Those copies are dropped; the debuff counts once, on the S4 row.

### Checked, no change
- Warlike (T2) already counts per enemy. Gau T3 S4 dark, Yuria T3 S4 light, Zafir T3 S1 light, Esker T3 S2 dark and SW Advancement 1, Erze SW Advancement 1, Reina UT4, Gremory UT4 and Nia UT4 already count with the stacking row they switch on. Cleo's soul weapon DEF Pen already has its own 20-stack row (skill 93000311).
- Extra hits per stack (Roi [Mortal Wound], Maya Bleed, Mitra Death Mark, Requina Tickle Tickle Potion, Cleo S3 per Ember) are not modelled as damage per stack, as before.

### Open questions
- **Pansirone T5 dark:** ATK +5% "for 15 sec every 10 sec", 20 stacks. If each stack keeps its own 15 s, only 2 are ever up at once; the calculator allows 20, as the text and the state's MaxStack say.
- **Hanus soul weapon:** Crit DMG stacks only in Guild battles; elsewhere set it to 1.
- **Selene T3 S4 dark** boss DMG +20% (at 10 stacks) and **Cain S4** boss DMG (at 4 stacks) count whenever ticked, whatever the counter says.
- **Chase S2** ("Crit DMG and ATK Spd grow stronger over time": 7325, S2 normal attacks +10%/+8% a stack, 60 stacks) and **Shamilla S1** ("grows stronger up to max 600%": 5314, +50% a stack, 25) are not clear enough from the text to count per stack; they still count once.
- **Gremory T3 S1 dark** (M.DEF -6% on [Pochi's Mark]; its state stacks 5) counts once: the text doesn't say the mark stacks.
- **Counters start at 0**, so ticking a stacking perk counts nothing until its counter is set.

## Live patches of 2026-12-15 and 2026-12-19 (2026-12-19)

heroes.js, bosses.js, runes.js and pets.js are rebuilt from the live client's tables as of 2026-12-19 (downloaded 2026-12-15 and 2026-12-19; 14 tables changed since the 2026-12-12 build). Runes and pets only get the new date; one boss skill text changed. Every hero row keeps its position.

### Changed by the patches (now in the data)
- **Aisha:** S2 Destruction Ray is now 265.7% + 638 (was 241.6% + 580). Mystic Boost (S3's hits, T5 dark's extra hits) is now 45% + 95 (was 60% + 127). UT4 is reworked: [Mystic Boost] DMG +20-50% by star and a flat own Crit DMG +40% (was DMG +50% and Crit DMG +1-2.5% a stack, up to 20; that stack, passive 2647, is no longer switched on by anything). T5 dark's cooldown is now 1 sec (timing only).
- **Cleo:** T3 S3 light is now DMG +60% (was 40%).
- **Erze:** T3 S1 dark is now +12% a use (was 10%), still up to 30. T5 dark's [Sweet Blood] now gives Crit DMG +20% a stack (was ATK +10%).
- **Esker:** the soul weapon now gives ATK +12% and Crit DMG +20% a stack to all allies, up to 5; Advancement 1 now raises the cap to 7 and cuts S2's cooldown, with no Crit DMG of its own. T3 S3 light is now +40% (was 60%).
- **Isolet:** S2 is now 153% + 242 a hit (was 102% + 161) and its Explosive Reaction 128.5% + 204 (was 85.7% + 136). T3 S2 dark is now +60% (was 80%). UT2 no longer adds DMG (it now lengthens Freeze), so its row is kept, empty. UT3: P.DMG taken +30% for 5 sec, flat (was 10-25% by star); the star value now reduces the enemy's ATK. SW Advancement 2 is now +20% DMG to non-Heroes (was 35%).
- **Pansirone:** S2 now also inflicts a P.DMG DoT, 43.5% + 175 a tick for 10 sec (and Recovery -25%); his UW's +2.5% a stack applies to it.
- **Viska, Seria:** text only. Viska's S4, book IV and T3 S1 light text now matches the tables the calculator already had.

### How the refresh handles the newer tables
- The SPRK skill text (faber's kingsraid-data, 2026-12-12) is older than these tables. Before this refresh, a damage part that didn't match the text took the text's numbers. With `--changed-since <older decoded client>`, a part whose table op changed since that client keeps the table's numbers (marked `tableNewer`; the page says so), and the text only gives its hit count. This applies to Aisha S2 and S3 and both Isolet S2 parts.
- Text the patch changed in the client (gear, perks, soul weapon) replaces faber's in the labels. Skill descriptions keep faber's, because they carry the formulas.
- A sweep of every changed op that heroes.js points to found each one in a changed row, so no other hard-coded value is stale.

### Not in the live tables
- **Velkazar's extra P.DMG reduction -30%** (skill 880176 on his wave, CampaignWaveTable 9900/3 and 9900/103) is in the test server's tables only. The calculator keeps his live -120% P / -190% M.

## Normal attacks (2026-12-19)

The calculator had no normal attacks. KR Meter logs from the test server show them at 20-46% of several heroes' damage: Veronica 46%, Priscilla 40%, Estelle 37%, Mediana 29%, Maya 28%. Each hero now has a **Normal attack** entry (slot 9). Picking a part sets Hit type to Normal attack, so Skill power is skipped and normal-attack DMG buffs count.

- **Source:** the skills from the hero's BaseSkillIndex up to +9 that deal damage. Skills S1-S5, extra skills and skills that gear or a perk switches on are left out (Gladi's UW 9104 is a proc, under Extra hits).
- **Sets:** skills in a row with the same damage ops are one set, labelled by their skill ids. 34 heroes have several sets. The whole-skill total counts one set, and the TM tab lists one row per set.
- **Checked against the logs:** every normal-attack part they recorded matches (base damage = ratio × ATK, no flat). The two Kasel hits from skills 114/116 are in his S1 range and aren't normal attacks.
- **Also found by the log check:** six gear hits listed in their own skill (Hanus S4, Kirze S4, Arch S4, Theo S3, Dark Lord Kasel S4, Lucikiel S4) now follow the gear's star (commit a713ae9). Theo S4 is 132% + 272 on the test server, while live is 171.6% + 353.

## Boss / non-boss pairs (2026-12-19)

Some effects come as a pair of ops, one for non-bosses and one for bosses. The non-boss op sets `ConditionReverseCheck`, which `OperationConditionFactory.MeetCondition` uses to flip the Boss check (condition 21), so only one op of the pair runs on a target. `hero_mods.py` used to label both "target is a boss", and the calculator added them together. The non-boss op is now labelled "target is not a boss", and the engine skips it because every calculator target is a boss.

- **Nicky SW Grudge of Hartnon (93009511):**
  - Was 2% + 4% = 6% per stack, now 4%: 60% at 15 stacks.
  - With Advancement 1 (93009501, SetSkill to 30/60), now 6%: 90% at 15 stacks.
  - The meter log of 2026-12-19 vs Tersio, with Nicky's SW at Advancement 2, measured exactly 6% per stack, up to 900 per mille.
- **Naila SW (93002111):** was 30% + 45%, now 45% P.DMG taken.
- **Morrah SW (93002311):** was 25% + 80%, now 80% M.DMG taken.
- **Rodina SW (93002211), Kirze UW (7145):** their non-boss extra hit is relabelled. Extra hits aren't counted, so the numbers don't change.

### Open questions
- Five other effects in heroes.js have a reversed condition that still carries the plain label:
  - "while a state is on": 93001900:2, 93007211:2
  - "skill level": 2230:5
  - condition 20: 3930:6, 8048:4

  I haven't checked whether the engine reads any of these labels in a way that inverts the effect.
- I haven't checked whether every SPRK raid target counts as a boss (`IsBoss`). The calculator assumes it does.

## Boss, non-hero and race effects multiply per effect (2026-12-19)

In the game, every ModAttackByBoss / ModAttackByRace op is its own damage modifier (`amount x (1000 + v x stacks) / 1000`, applied one after another), so separate effects multiply even within one hero. The engine used to add them within a hero, a support column and the artifact column.

- Meter log 20261219-202648 (Tersio) checks this:
  - Yanne's own factor ×4.4275 = S4 ×2 × UT4 ×1.15 × Monster Hunting ×1.1 × Dragon's Doomstone ×1.25 × ×1.4.
  - With the team's ×3.171 that is ×14.04, matching the logged modifier total exactly. The old engine gave about ×11.
  - Estelle's ×1.746 = 1.15 × 1.15 × 1.2 × 1.1.
- The fix is in `modTotals`/`artTotals` (`X` products) and `compute`, and is checked by `KingsRaidMeter-dev/tools/calc-tests/modx.js`. The per-row regression snapshot is unchanged (21,394 records).

### Open questions
- Nicky's S2 row (9520:5) and S2 passive row (9524:4) are each +100% vs non-heroes. With both ticked the calculator now gives ×4 (it gave ×3). The logs never show ×4, so probably only one applies per hit; this isn't checked in code.
- Effects the extractor drops (found 2026-12-19, not fixed yet; each fix needs a heroes.js rebuild):
  - Reina T3 S2 dark +25% DMG to bosses (1820:4, switched on by 60001821_6): read as landing on the enemy; should be `(1820,4):'self'` in WHO_FROM_TEXT.
  - "All enemies" race ops (race 'None' with the reverse flag): Esker 6926/6927, Viska 4351:1-5, Viska SW 93004311:4.
  - Viska UT4: only the 1-soul row (4348:1) is kept, not the 2–5 soul rows.
  - Possible duplicates not traced: Artemia 6444-6446:3, Chrisha 6025/6035, Glenwys 8748:2, May 93009011:4.
- Maya's UW (ModDamageByState, Bleed) is stored as Weakness, so Toughness cuts it. In the game it is a separate multiplier.
- A picked support's product multiplies whatever is typed in its column (it used to be added to it).

- **One pool per game state (2026-12-20):** rows that put the same game state on (a passive and the UT4 that feeds it, a skill and its T3 variant) now count only the largest row's value for that state, not the sum (140 pools, tagged `st` by tools/row_cleanup.py). Fixed double counts: Roi S1 + T3 S1 dark (P.DMG taken 50% -> 25%), Neraxis UW Crit DMG, Morrah, Nia, Lavril, Hanus ATK/pen stacks and others. The game keys a state per caster (StateController.AddModifier); taking the largest is our reading, not checked in a log.
- **Open:** the catch-all states `Positive`, `Negative` and `Nothing` (Priscilla, Juno, Artemia, Yanne, Demia) are not pooled. Whether the game pools unrelated buffs under one of these per caster is not known.
- **Esker T3 S2 dark (fixed 2026-12-20):** it swaps S2's 6926 for 6927 (SetSkill). The swapped effect now takes S2's stack count: +3% DMG and +60 pen per stack, 30% / 600 at 10 stacks (was 18.45% / 360).
- **Ally-only buffs (fixed 2026-12-20):** effects that reach allies but never the caster (Shakmeh T5 dark, Fallen Frey T3 S4 dark, Isaiah S2 passive 10226) now count on that hero's ally card; before, they counted nowhere.
