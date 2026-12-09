# Hero modifier audit, 2026-12-09

The calculator's hero data comes from `tools/extract_heroes.py`, which reads modifiers through `tools/hero_mods.py`.
This audit re-ran the extractor with a recorder attached, to list every operation that `hero_mods` saw and did
not turn into an effect. Only damage-related types were kept: ATK, Crit DMG, penetration, AMP, boss DMG, weakness,
skill power and damage. The source data is SPRK, as of 2026-12-04.

Fixed in this round, before the audit: flat ATK that grows with level (68 effects, such as Lilia's S4 +41,559),
and Lilia's S4 +0.165% ATK per point of Mana Recovery/Sec.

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

### G. Damage that scales with HP or DEF, not ATK (7 effects)

Jane (`$ByMaxHp`), Morrah and Ricardo (`$ByMagicalDefense`). The calculator models damage from ATK only. Adding
these would need HP and DEF inputs.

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
- **Hanus S4:** the tables have two 5% ATK-share buffs that are always on. The text says "+1% ATK per Ammo, up to 300",
  which doesn't match. Ticking the passive counts +10% of ATK.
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

- **Hilda:** the S4 [Void Frenzy] row also lists the S4 penetration buff. Ticking both counts it twice. Void
  Frenzy fixes penetration at 1000, which isn't modelled.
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

## Suggested order

1. **A:** done (see above). Taily's formula is Arena-only and left out.
2. **B:** done (see above), apart from Lucias, Taily and Cain.
3. **E:** done (see above). **G:** list on the hero's card as "not counted", or add HP and DEF inputs to the hit.
4. Re-run against the SPRK client's newer tables (2026-12-06) and diff.
