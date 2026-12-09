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

## Suggested order

1. **A, self-buffs only:** treat `$ByPhysicalAttack(n)` on the hero itself as +n/10 % ATK, and add the Lilia
   Mana-ratio ATK and the Chase missing-HP Crit DMG, each with an input like Mana Recovery/Sec.
2. **B:** check each skill text in the game, then let the confirmed ones count as the hero's own or as team buffs.
3. **E and G:** list them on the hero's card as "not counted", so nobody is surprised.
4. Re-run against the SPRK client's newer tables (2026-12-06) and diff.
