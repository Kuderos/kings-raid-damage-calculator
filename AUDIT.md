# King's Raid Damage Calculator: audit against faber's research

Date: 2026-12-08

I checked the calculator's damage steps against faber's write-up
([`sprk/docs/damage-formula.md`](https://github.com/faberuser/sprk/blob/main/docs/damage-formula.md)).
I checked the world boss numbers against the game's own tables, decoded with
faber's [kingsraid-table-data](https://github.com/faberuser/kingsraid-table-data)
tools.

## Summary

Status: the fixes in section 3 have been applied.


- **Damage formula:** every step the calculator models matches faber's
  pipeline. It reproduces faber's worked example exactly: 685,152. It also
  passes 31 point checks against faber's tables (K values, pen curve,
  softening, DEF kept), plus 114 checks that the legacy mode still gives the
  same numbers as the original sheet.
- **World boss DEF:** close, but a few values are off.
  - Xanadus's fixed DEF from the game is **300,000 P.DEF / 280,000 M.DEF**.
    The calculator had 301,652 P.DEF.
  - The Mountain Fortress and Protianus values are within about 1.2% of what
    the tables give.
  - On the example build, these DEF gaps change a hit by under 0.5%.
- **Bigger gaps are missing boss effects, not wrong numbers:**
  - Protianus takes +100% damage when knocked down, +240% from physical
    damage. The calculator does not apply this.
  - Mountain Fortress gains +20,000 DEF in Defensive Mode. The calculator has
    no option for it.
- **Not verifiable yet:** the bosses' "Def Power" values (WB1 −700, WB3
  −6,400 / −8,500). They are not in any boss skill. They are probably in a
  base-stat table that the decoder does not unpack yet.

## 1. Damage steps

| Step | faber's research | Calculator | Verdict |
| --- | --- | --- | --- |
| Final ATK | `Base × max(1 + Σ%, 0) + Σflat`, % summed before applying | Same | ✅ |
| Negative % softening | Below −50% net, bent toward −100% | Same, applied to net DEF% (buffs − shreds) and ATK | ✅ |
| Raw damage | `ATK × ratio + flat` | Same | ✅ |
| Skill ratio growth | `base + Factor × SkillLevelFactor × StarFactor` | Same, in the hero picker, from the game tables | ✅ |
| Penetration | Points = pen + target DEF × %Pen; 3-part curve; cap 90% | Same | ✅ |
| DEF multiplier | `floor(20 + 980·K/(K + effDEF))` ‰, K from both levels (19,248 at 80 v 80) | Same | ✅ |
| Weakness / Tough | `× (1 + Weakness − Tough)`, Tough through its curve | Same | ✅ |
| Crit damage | `× (2 + CDMG + CDMG taken)` | Same | ✅ |
| Crit chance | Crit curve minus Crit Resistance curve | Not modelled: assumes every hit crits | ⚠️ by design |
| Skill power | `× (1 + SkillPower + skill-specific) + flat`; SkillPower stat skipped on normal attacks | Same, but skill-specific power is also skipped on normal attacks | ⚠️ minor |
| Stacks, 2% floor | `× stacks`, then at least 2% of raw | Same | ✅ |
| Ignore-DEF / DoT power | Only on ignore-DEF hits / DoT ticks | Same | ✅ |
| DMG increase / reduction | `× (1 + AttackPower) × (1 − DefensePower)` | Same (AMP and boss DMG reduction) | ✅ |
| Effect modifiers | Each separate effect multiplies; stacks of one effect add | Boss, non-hero and normal-attack rows multiply; %DMG multiplies across heroes | ✅ Boss, non-hero and race effects multiply one by one, also within one hero and one ally (2026-12-19: the game applies each as its own damage modifier; meter log Yanne vs Tersio ×14.04 matched). %DMG still adds within one hero's cell. |
| Dodge, block | Before / after the DEF maths | Not modelled (assumed not dodged or blocked) | ⚠️ by design |

### Skill books: the game data differs from faber's write-up

faber's section 2 says books add to the skill ratio. In the game data, Laudia's
S3 books (skills 5831–5833) are `ModSkillPowerR` operations. `ModSkillPowerR`
writes to the skill's `SkillPowerR` field, so books add skill power to that
skill: +10% / +15% / +25%, for +50% at book IV. This fits faber's own
section 6 ("skill-specific SkillPowerR"). The calculator treats books as skill
power, which is why the example Laudia hit is lower than the old sheet's
`× 2.5 books`.

## 2. World bosses

All three spawn at **level 80, 1★, monster tier 70010110** (CampaignWaveTable,
chapters 7001–7004). The tier multiplies DEF by ×50. For monsters, base DEF
scales with level but not with stars (`BattleCreatureCreateInfo.Create`).

| Boss | Value | Calculator (from the sheet) | Game tables | Verdict |
| --- | --- | --- | --- | --- |
| WB1 Mountain Fortress | M.DEF | 74,150 | 39 × 38.4968 (Lv80) → 1,501 × 50 = **75,050** | ⚠️ 1.2% lower; hit changes 0.4% |
| | P.DEF | — | 53 → 2,040 × 50 = **102,000** | ➕ missing |
| | Defensive Mode | — | **+20,000 DEF** for 15 sec (skill 550120) | ➕ missing |
| | Knocked down | 725 | Not found in the boss's skills | ❓ unverified |
| | Def Power | −700 (M.DMG ×1.7) | Base stat block: M.DefensePower **−700** (lookup 278), P.Toughness 200 | ✅ confirmed 2026-12-19 (KR Meter matches) |
| WB2 Protianus | P.DEF | 143,250 | 75 → 2,887 × 50 = **144,350** | ⚠️ 0.8% lower; hit changes 0.2% |
| | M.DEF | — | 82 → 3,156 × 50 = **157,800** | ➕ missing |
| | After knock-down | — | **+100% Weakness, +140% P.Weakness** (skill 550225, "Skin of Protianus") | ❗ missing: up to ×3.4 physical, ×2 magic |
| WB3 Xanadus | P.DEF | 301,652 | Fixed at **300,000** (skill 550350 `OverrideStat`) | ❗ wrong; hit changes 0.3% |
| | M.DEF | 280,000 | Fixed at **280,000** | ✅ |
| | Crit Resistance | — | 300 (skill 550350) | ➕ matters if crit chance is modelled |
| | Extra effects | — | +10% Weakness in one phase; +2.4% DMG reduction in another (states 5015 / 7395) | ➕ situational |
| | Def Power | −6,400 / −8,500 | Base stat block: P **−8,500** / M **−6,400** (lookup 280) | ✅ confirmed 2026-12-19 (KR Meter matches) |

**Caveat on the DEF numbers:** each monster also has a small set of per-star
bonus stats (`CreatureStarGradeStatTable.LookupTableIndex`). The decoded
tables do not include them. They may explain the 900-point WB1 gap, and they
are the likely home of "Def Power". Until that table is decoded, the ➕ / ⚠️
DEF values above are at about 85% confidence. Xanadus's DEF is fixed by a
skill, so it is certain.

**Update 2026-12-19:** the per-star stat blocks are decoded now
(`tools/extract_bosses.py` reads them from the `.jit`). They hold no DEF, so
the DEF numbers stand; they do hold "Def Power" (DMG reduction), Toughness and
Weakness, which the boss data now includes for every boss.

## 3. Fixes made after this audit

All of these are now in the calculator. The tables above show what it had
before the fixes.

1. ✅ Xanadus P.DEF is now 300,000.
2. ✅ New "WB2 knocked down" buttons set Weakness to +240% (physical) or
   +100% (magic).
3. ✅ New "WB1 Defensive Mode" button: 95,050 DEF.
4. ✅ WB1 M.DEF is now 75,050 and Protianus P.DEF is 144,350. Added WB1
   P.DEF (102,000) and Protianus M.DEF (157,800).
5. ✅ Books now have their own "Skill power from books" field, which also
   counts on normal attacks. The general Skill power stat still skips them.
6. Still open: crit chance against boss Crit Resistance (Xanadus 300), and
   checking "Def Power" once the per-star stat table is decoded.

## 4. Boss data from the newer game client (2026-12-10)

`bosses.js` is now built from the SPRK client tables of 2026-12-06, the same client as
the hero data. Before, it came from faber's older table dump (commit `1511969c`).

**Where the two sources disagree.** I kept the newer client's numbers and flagged the gaps here:
- **Same in both:** World Bosses, the Raid group (Galgoria, Siegfried, Ascalon, ARCDIM),
  Shakmeh and the other raid bosses. The world boss checks in section 2 still hold.
- **Guild Raid:** DEF is about 4× higher in the newer client (5.3× at Step 1), with
  higher ATK and HP. Example: Gushak Step 5 P.DEF went from 68,687 to 274,750. In the
  newer client, Step 1's DEF (122,160) is higher than Step 2's (109,900). That is what
  the tables say.
- **Challenge Raid:** DEF is about 1.7–2.2× higher, and Urkak's is 3–10× higher.
  Example: Satria Multi Hell went from 126,013 to 262,524.
- **Dragon Raid:**
  - Stages 7–8 changed slightly.
  - The newer client adds stages 9–20.
  - It also adds a high-level mode: levels 1–10, Lv77–120, needs hero level 70. Its name
    is in a string table that isn't decoded, so the page calls it "High-level mode".
- **New entries:** 4 named bosses under Other Raid (Black Knight, Imperial Army Rifleman
  Captain, Infira, Kibeord), 2 levels each.
- **Left out:** the chapter-10 raid entries of RaidTable types 14–17. They repeat the
  Raid group's stages exactly.

Still open: "Def Power" and the per-star bonus. The newer client has
`CreatureStarGradeStatTable`, but its `LookupTableIndex` points into a table that isn't
decoded yet. HP and ATK haven't been checked against in-game numbers.

## Sources

- faber, [damage-formula.md](https://github.com/faberuser/sprk/blob/main/docs/damage-formula.md)
- faber, [kingsraid-table-data](https://github.com/faberuser/kingsraid-table-data),
  commit `1511969c`. Tables: CampaignWaveTable, CreatureLevelStatTable2,
  CreatureLevelFactorTable, MonsterTierTable, OperationData. Code:
  `BattleCreatureCreateInfo`, `CreatureStatDataContainer`, `ModSkillPowerR`.
- The calculator is built on Dunavin's King's Raid Damage Calculator v1.3 sheet.
