# Hero modifiers: how they are read and what is still open

The Damage tab's **Hero modifiers** card lists what can raise the picked hero's damage, for all 103 heroes:
- **Class perks (T1/T2):** yes/no.
- **T3 skill perks:** None / Light / Dark per skill. **T5:** None / Light / Dark.
- **UW and UT1–4:** a star menu. Treasures that stack per use also get a stack count.
- **Passives, marks and stacks** (Mana Charge, Pippi's Mark…): how many are active. The max comes from the skill text where it gives one.
- **Skill buffs and debuffs:** what the hero's own S1–S4 give (Kasel S2 P.DMG taken +25%, Roi S2 team ATK): on/off, or a stack count where the skill stacks.
- **Skill books:** counted as if every book is learned, in a "Skill books" row and on the rows whose effects they raise.

Each effect goes into the same place in the damage formula as in the game. Skill power (Mana Charge, "M.DMG +15% per stack") adds to the skill-book bonus; it does not multiply the whole hit. ATK %, flat ATK, Crit DMG and AMP add to the hero's stats. DMG to bosses, to non-heroes and to one race multiply, each effect on its own, as the game applies them one after another (two +25% boss effects give ×1.5625, not ×1.5). Target DEF cuts add to shred, and "target takes more DMG" adds to weakness.

Effects only count on the damage part they belong to. The card highlights effects on the picked part and greys out the others.

**Don't also type these into the Team buffs "Damage dealer" column**, or they count twice. The TM lines tab counts them when "Hero's own buffs" is on.

The perks are laid out like the game's perk screen: one row per tier (1, 2, 3, 5), with each perk's icon and point cost. Click a tile to pick it; Light and Dark of one skill replace each other. A red dot marks perks that change damage, and it turns gold when the perk changes the damage part you picked.

Icons come from faber's [kingsraid-data](https://github.com/faberuser/kingsraid-data) assets, packed into one 64 px sheet per hero in `icons/`. To rebuild them: `python tools/get_icons.py <icon list> <download folder> <scratch folder>`, then `python tools/make_sheets.py <icon list> <download folder> icons`.

## Where the data comes from
`tools/hero_mods.py`, run by `tools/extract_heroes.py`, reads the game tables:
- `CreatureTable`: `TranscendSkill1/2` (T1/T2), `TranscendSkill3` (T3 light/dark per skill), `TranscendSkill5` (T5), `ExtraSkill` (passives).
- UW (`SubType` 0 with `IsOpenSoulWeapon`) and UT (`SubType` 15–18): `EquipOptionTable` gives one skill per star.
- Each skill's operations (`SkillTable`) become effects. Linked skills (`EnablePassiveSkill`, `UseSkill`) are followed. Values are in permille.
- Effects on enemies: operations aimed at the target or the parent skill's target, unless the skill targets allies.
- `SetSkill … IgnoreDefence` makes a part ignore DEF. `SetSkill … Value` replaces a value of the part (Aisha T3 S2 dark). `ModSkillEnabled` switches on a hidden part.
- "Per enemy" values (`$AddByEnemyCount`) use the card's enemy count.

Coverage: 661 of 859 perk, UT and UW lines that mention damage are read. Of the 198 not read, 46 only affect defense and 152 are listed below.

## Open questions
These need a game check or a new rule, so they are **not counted** now:
- **Extra hits** a perk or UT adds are listed on the card but not added to the damage, because the calculator works out one hit at a time.
- **HP-based damage** (Phillop and other tanks), **ATK given to allies as a % of own ATK** (Frey T5, Annette T5), and **effects stored in a state's own values** (Cleo's Ember, Miruru UT2, Fluss UW).
- **Changes to who is targeted** have no damage number.

The 152 damage-related lines not read yet:

- Frey T3 S4 light: Reduces DMG the target takes from Non-Hero enemies by 30% for the duration of Skill.
- Frey T5 dark: Increases ATK of all allies by 5% of own ATK.
- Cleo T3 S1 dark: Changes the target to the enemy with the highest ATK.
- Cleo UW: Increases ATK Spd by {0}. Skill attacks deal additional M.DMG equal to {1}% of ATK per stack of Ember inflicted on the enemy.
- Cleo UT4: [Flame Diffusion] Ember becomes irremovable and causes the target to take {0}% increased M.DMG per stack.
- Gau T3 S4 dark: Reduces own DEF by 3% per stack, and changes DMG dealt to Non-Hero enemies to 2.5%.
- Phillop T3 S2 light: Deals extra P.DMG equal to 10% of max HP.
- Phillop T3 S3 light: Deals 1% of Max HP as DMG per sec to nearby enemies.
- Phillop T3 S4 light: Enemies with 5 stacks take 1% extra P.DMG based off Max HP per attack.
- Phillop T5 dark: When auto attacking, there is a 10% chance to Stun the target for 2 sec and deal extra DMG worth 10% of own HP.
- Lakrak T3 S3 dark: Changes the target to the enemy with the highest ATK.
- Kaulah T3 S2 light: Allies take 25% less DMG while skill is in effect.
- Kaulah T5 dark: When Kaulah takes DMG, reduces ATK Spd of the attacker by 300 for 5 sec and its Mana by 200 every sec. This effect is only activated once every 5 sec.
- Epis T3 S3 dark: M. DEF Penetration is changed to 500.
- Epis T3 S4 dark: While stack number is higher than 5, Mana is always at 100%, DMG dealt to Non-Hero enemies is increased to 35%, and cooldowns are decreased by an additional 1 s
- Miruru T3 S2 dark: For each enemy that takes DMG, reduce cooldown by 8%.
- Miruru UT2: [Roll Over] increases DMG by {0}% on every use and recovers 120 MP upon a Crit Hit. This effect stacks up to max 10 times.
- Lorraine T3 S4 light: Reduces target's ATK by 5% per stack of Poison.
- Rephy T3 S4 dark: Also supplies 1 orb of mana to the ally with the highest ATK.
- Reina T3 S1 light: Mana Cost is increased by 1, and the maximum number of Wound stack is increased to 10. Deals additional DMG equal to 150% of ATK against enemies with 10 stacks 
- Pavel T3 S2 dark: Target changes to the enemy with the highest ATK.
- Demia T3 S3 light: Upon jumping into the air, charge at the target with the highest ATK.
- Demia T5 dark: At the beginning of every battle, decrease the ATK of all enemies by 20% for 6 sec. This effect cannot be dispelled.
- Demia UT1: [Penetration] Increases ACC by 750, and CC ACC by {0} for the duration of skill.
- Naila T3 S2 dark: Increases the max number of stacks for Crit DMG Boost effect to 20.
- Naila UT4: [Tornado Strike] Increases the chance of dealing additional DMG by 10% and upon activation during Guild War, deals additional P.DMG equal to {0}% of target's Ma
- Morrah T3 S2 dark: Reduces all allies' DMG taken from Bosses by 7% for the duration of the skill.
- Jane UT4: [Rest in Peace] Upon activation, dispels all negative effects from all allies and reduces All DMG dealt on self by {0}% for 10 sec.
- Aisha T3 S2 dark: The mana cost of the Boosted Ray is doubled and the DMG increase is boosted from 100% to 200%.
- Aisha T3 S3 light: Deals AoE DMG.
- Fluss T3 S2 light: Increases P.DMG the Marked enemy takes by 25%.
- Fluss T3 S4 dark: Increases M.DEF equal to 5% of own ATK.
- Fluss UW: Increases ATK by {0}% and ATK Spd by {1} for 30 sec every 7 sec. This effect can stack up to 3 times and cannot be removed.
- Laias T3 S2 light: Changes the target to the ally with the highest ATK.
- Laias T3 S3 light: DMG effect occurs every 3 sec.
- Laias T3 S3 dark: Changes the target of the whirlpool to the enemy with the highest ATK.
- Laias T3 S4 dark: The DMG Reduction effect becomes irremovable.
- Arch T3 S3 dark: DMG Boost effect also applies to enemies without Judgment Sigil, and increases the duration of the effect by 5 sec.
- Nyx T3 S4 light: DMG is increased by 15% per each enemy on the field.
- Annette T5 dark: Increases all allies' ATK Spd by 200 and ATK by 5% of Annette's ATK for the duration of [Overcharge].
- Mitra T3 S2 dark: Increases Crit DMG by 50% for the duration of Skill.
- Mitra UT2: [Time to Die!] Reduces Mana Cost by 1, and increases DMG dealt to bosses by {0}% for the duration of Skill.
- Ricardo T3 S1 dark: Deals extra P.DMG equal to 200% of M.DEF.
- Ricardo T3 S2 light: In exchange for 1 additional Mana Cost, Ricardo gains 30% DMG resistance to DMG taken due to covering for allies.
- Ricardo UT4: [Divine Blessing] Increases duration by 5 sec. Reduces M.DMG dealt to self by {0}% per stack.
- Tanya UW: At the beginning of each battle, becomes Stealth for 10 sec and dodges all attacks for {0} sec. Every time Tanya becomes Stealth, her Crit DMG increases by {1}%
- Ezekiel UT4: [Cursed Blood] At the beginning of first battle, Ezekiel gains 2 stacks of Cursed Blood. While under Fury, DMG dealt to bosses increases by {0}%.
- Cassandra T3 S4 light: All DMG upon allies is reduced by 20% for 5 sec.
- Theo T3 S2 light: While in God of Lightning state, DMG dealt to Heroes is increased by 10%.
- Theo T3 S4 dark: DMG is increased by 40% and Stun duration is increased by 0.3 sec.
- Oddy T3 S4 light: Changes the instances of gaining extra DMG from using the skill to 3 times.
- Viska T3 S3 dark: Upon every use, DMG is increased by 10%. This effect stacks up to 10 times.
- Viska T3 S4 dark: Per each stacked Soul, ATK is increased by 10%
- Viska T5 dark: Per each stacked Soul, Crit Chance is increased by 50 and Crit DMG is increased by 30%. Also, CC Resist is increased by 150 per each stacked Soul.
- Viska UT4: [Yummy Souls!] Per each stacked Soul, DMG dealt to Non-Hero enemies is increased by {0}% and ATK Spd is increased by 100.
- Priscilla T3 S1 dark: No longer Crits unconditionally, and Crit DMG is increased by 150%.
- Priscilla T5 dark: Increase all allies' ATK and P.DEF by 3% of own ATK and P.DEF.
- Yanne T3 S4 light: Changes the DMG Reduction effect from Dragons of all allies to 30%.
- Yanne T3 S4 dark: The DMG Reduction effect from Dragons is not applied to allies, but self’s DMG Boost effect against Dragons is applied as 130%.
- Yanne UT4: [Dragon Slayer] Reduces DMG that allies take from Dragons by an additional 10% and increases DMG dealt to Dragons by {0}%.
- Zafir T3 S1 light: Crit DMG boost per use changes to 10%.
- Yuria T3 S2 dark: Increases Mana Cost by 1 but the same effect will be cast on an ally with the highest ATK.
- Yuria T3 S4 light: Changes M.DMG Boost effect to 2.5%.
- Rehartna T3 S1 dark: Reduces DEF Penetration of the hit target by 250 for 10 sec.
- Rehartna UW: Upon using Skills 3 times, dispels negative effects from all allies and reduces All DMG they take by {0}% for 10 sec.
- Ophelia T3 S4 light: At the start of each battle, gains the card of [Death]. This card does not have DMG boost effect.
- Requina UT1: [Tears of Mr. Python!] Reduces Mana Cost by 1. Enemies inflicted with [Tears of Mr. Python] take {0}% increased DMG instead.
- Aselica T3 S2 light: Increases Mana Cost by 1 and grants the effect to 2 allies with the highest ATK.
- Aselica T5 dark: At the beginning of the first battle, increases P.DEF of the ally with the highest ATK by 20% of self's P.DEF. This effect is irremovable.
- Aselica UT2: [Blessing of the Sun] Reduces Mana Cost by 1 and target takes {0}% decreased P.DMG for 10 sec.
- Crow T3 S1 light: Upon each DMG dealt, recovers 30 Mana.
- Shamilla T3 S2 dark: Changes the target to the enemy with the highest ATK.
- Lavril T3 S4 light: Changes the DMG Boost effect against Non-Hero enemies of Lavril and the ally bound to 'Soul Link' to 12%.
- Lavril UT3: [Leave Me Alone...!] Increases the max stack of the effect by 2 and each hit increases M.DMG the target takes by {0}%.
- Seria T3 S2 dark: Upon each DMG dealt, recovers 200 Mana.
- Seria T5 dark: Seria's all attacks will be a Crit Hit, but her All Block will be disabled and she takes 15% increased DMG from Heroes.
- Erze T5 dark: Lifesteals HP equal to 25% of DMG dealt by the final normal attack and gains 1 stacks of [Sweet Blood]. Increases ATK by 10% per stack of [Sweet Blood].
- Erze UW: Each Skill hit increases own ATK and ATK Spd by 0.5% for 30 sec. This effect can be stacked up to max {0} times and is irremovable.
- Lilia T5 dark: ATK is increased by 15% per 1 orb of mana.
- Laudia T3 S4 dark: Per each stack, takes 2% less DMG from enemies other than heroes
- Lucias T3 S3 light: Additional P.DMG from [Stigmata] decreases the target's ACC by 150 for 5 sec.
- Chrisha T3 S4 light: Enhances the effect of Lights on normal attacks. / Red Light: Changes Cooldown Reduction to 2 sec. / Blue Light: Target takes 60% increased M.DMG. / Green Light: Heal
- Neraxis T3 S2 dark: Increases DMG dealt to Bosses of all allies by 8% for 15 sec. This effect is tripled against [Dragon] enemies.
- Neraxis T3 S3 dark: Changes the M.DEF Reduction effect to increase M.DMG taken by 30%.
- Neraxis T3 S4 light: All effects of [Black Dragon Scale] also apply to the ally with the highest ATK.
- Neraxis UT1: [Black Lightning Claw] Recovers Mana by 100 upon each hit, and increases M.DMG taken by hit enemies by {0}% for 10 sec.
- Scarlet T3 S4 dark: The P.DMG taken boost effect becomes irremovable.
- Scarlet T5 dark: When receiving Critical DMG, there is a 5% chance the attacker is dispelled of all positive effects and is stunned for 1 sec. Skill cooldown is 8 sec.
- Sonia T3 S2 dark: Additional DMG effect applies to all enemies.
- Sonia T3 S4 dark: Increased M.DMG taken' effect changes to 'Increased P. and M. DMG taken'.
- Artemia T3 S4 light: Increases DMG dealt to Non-Hero enemies an additional 2.5%.
- Artemia T3 S4 dark: Changes DMG Reduction from Non-Hero enemies to DMG Reduction from all enemies.
- Mirianne T3 S4 dark: Receives 30% reduced DMG when enemy is inflicted by 'Target Lock On'.
- Shea T3 S3 dark: All enemies take 15% more DMG for 12 seconds.
- Kara T3 S1 dark: [Anti-personnel Laser] - Reduces 300 MP of the enemy that took the DMG. / [Siege Laser] - Reduces Mana Cost by 1.
- Esker T3 S3 light: Increases DMG by 40%.
- Esker T3 S3 dark: The Cooldown Reduction effect is applied 3 times per use, but the DMG increase effect can be stacked up to max 4 times.
- Esker T3 S4 light: Increases the ATK boost by 40%.
- Esker UT2: [My Turn] The effect of My Turn becomes irremovable, and additionally grants {0} ATK Spd per stack to the ally with the highest ATK.
- Cecilia T3 S2 light: Increases DMG to Non-Hero enemies by 20% for the duration of Skill.
- Cecilia T3 S4 dark: Increases DMG to Heroes by 15%.
- Kibera UW: Selects one of Midnight Demonic Swords, Night Sky & Dark Shadow & Veil and earns one of the following effects: / [Nocturnal Demonic Sword, Night Sky] Increases AT
- Dakaris UW: Dakaris takes {0}% reduced DMG, and increases CC Resist by {1}. After using a Skill, the effects are doubled for 2 sec.
- Taily T3 S4 light: Reduces ATK of the hit target by 20% for 3 sec.
- Taily T3 S4 dark: Upon hitting an enemy at the Arena, Taily deals additional P.DMG equal to 2% of the target’s Max HP. This effect does not inflict a Crit Hit, but its DMG increa
- Taily UT3: [Charge! Knight Commander Power!] Every hit besides the final blow inflicts Stun on the enemy for 2 sec. The final blow increases All DMG the target takes by an
- Xerah T3 S1 dark: Increases Mana Cost by 1 and changes the target to the enemy with the highest ATK.
- Xerah T3 S4 light: While in [Darkness Awakened] state, changes the DMG Boost effect against Non-Hero enemies to 100%.
- Xerah UT4: [Darkness Awakened] Increases the duration by {0} sec, and changes the duration in which [Darkness] stacks cannot be gained upon receiving fatal DMG to 5 sec.
- Evan T3 S1 dark: [Uproar of Naav Gehen] Changes the duration of the P.DMG Boost effect to 20 sec.
- Evan T3 S4 light: Changes P.DMG Reduction to 25%.
- Evan UW: Whenever Evan uses a Skill, recovers own Mana by {0}, reduces P.DMG all allies take by {1}% for 5 sec, and increases P.DMG all enemies take by {2}% for 5 sec.
- Shakmeh T5 dark: Increases ATK of 1 ally with the highest ATK by 0.1% of own Max HP and takes 20% of All DMG dealt to the target instead. This effect is irremovable, and when Sh
- Shakmeh UW: Dealing DMG to an enemy with a normal attack heals own HP equal to 0.5% of Max HP and grants an irremovable stack of [Demon Beast] upon self. [Demon Beast] can 
- Hilda T3 S4 light: Changes the Cooldown of [Void Frenzy] to 7 sec. Enemies take 2% increased M.DMG per [Void] stack.
- Hilda T3 S4 dark: The DEF Penetration Boost no longer applies, and increases DMG of normal attacks by 50%. [Void Frenzy] state cannot be dispelled (PvE only).
- Hilda T5 dark: Increases DMG dealt to bosses by 50% during [Void Frenzy] state.
- Hilda UT4: [Void Frenzy] Recovers 100 Mana every sec, and increases ATK by {0}% for the duration of [Void Frenzy].
- Isolet T3 S3 dark: Increases DMG by 60%.
- Rebel Clause UT4: [Power of Galicta] Increases CC Resist by {0}, and reduces the target’s DEF Penetration by 200 for the duration of [Curse of Galicta].
- Fallen Frey T3 S1 light: Increases All DMG the hit enemies take by 20% for 10 sec.
- Fallen Frey T3 S4 light: At the beginning of the first battle, grants [Blessing of the Fallen Angel] to all allies excluding self, reducing All DMG the targets take by 10% and increasin
- Fallen Frey T3 S4 dark: At the beginning of the first battle, grants [Bond of the Fallen Angel] to 1 ally with the highest ATK excluding self, increasing the target's ATK Spd by 200 an
- Gremory T3 S4 light: Increases All DMG Reduction effect by 20% while in use.
- Gremory UT3: [Pippi, wrap them!] Increases the duration of [Pippi's Mark] by 8 sec and the M.DMG Boost effect by {0}%.
- Glenwys T3 S4 light: DMG effect dealt to Non-Hero enemies is now 20%.
- Glenwys T3 S4 dark: DMG effect received from Non-Hero enemies is now 20%.
- Glenwys T5 dark: Increases ATK of all allies by 8% of self's All DEF.
- Ripine T3 S2 light: Changes the target to the enemy with the highest ATK.
- Ripine UW: Increases Crit Chance by {0}, and at the beginning of each battle, increases DMG dealt to enemies by {1}% and DMG dealt to bosses by {2}% for 120 sec. This effe
- May T3 S1 dark: The DMG Boost effect against Non-Hero enemies of [Only the Best of the Best!!] now stacks up to max 15 times.
- May UW: Reduces self's Cooldown of all Skills by {0} sec and increases ATK Spd Boost and DEF Penetration Boost of [Take Anything!] by {1}.
- Gladi T3 S2 light: While in War God state, DMG dealt to Non-Hero enemies is increased by 10%.
- Gladi T5 dark: Increases all DEF by 10% of ATK.
- Veronica T3 S2 light: After the beginning of the first battle, changes the DMG Boost effect against Bosses to 25% for 3 Skill uses.
- Veronica T3 S3 dark: Target takes increased M.DMG and P.DMG.
- Loman T5 dark: Upon successfully blocking M.DMG, all allies have their M.Block increased by 200 and M.DEF by 10% of Loman's M.DEF for 5 sec. This effect is activated only once
- Juno T3 S4 dark: Reduces DEF Penetration of all enemies by 200.
- Dosarta UT4: [Let Us Challenge Together!] Applies the P.DEF Boost and P.Crit Resistance Boost effects to all allies. Additionally, all allies take {0}% reduced P.DMG for the
- Hanus T3 S2 dark: Hanus no longer takes additional DMG from enemies.
- Hanus T3 S3 light: Ignores the target's DMG Reduction effects in Guild War.
- Hanus T3 S4 light: At the beginning of Guild War, reduces DMG all allies take from Heroes by 30% for 6 sec.
- Cain T3 S4 light: DMG Boost against Bosses changes to 100%.
- Cain UT1: [Tremble!] Increases All DMG Reduction effect of the Skill by an additional {0}%. / [Kneel.] Reduces Mana Cost by 1.
- Estelle T3 S3 light: Increases melee Heroes' DMG dealt to Non-Hero enemies by 15% for the duration of Skill.
- Estelle T3 S3 dark: Increases ranged Heroes' DMG dealt to Non-Hero enemies by 15% for the duration of Skill.
- Estelle T3 S4 dark: Dealing normal attacks during [Adventure Guide] state increases P.DMG the target takes by 20% for 10 sec.
- Estelle UT1: [Blow, Tailwind!!] Reduces Mana Cost by 1, and [Tailwind] additionally increases All Dodge Chance of all allies by {0}. / [Blow, Headwind!!] Silences the hit targ
- Isaiah UT4: [Baptism of the Goddess] Increases the number of the ally with the highest ATK by 1 and [Baptism of the Goddess] effect additionally increases DMG dealt to Non-
- Valance T3 S1 light: [Hologram] applies to 2 allies with the highest ATK.
- Valance T3 S4 light: Reduces DMG all allies take by 30% in Technomagic Kingdom.
- Valance UW: The following buffs are applied to the target based on the number of Technomagic Gear equipped to each ally. / 1 Part: Increases ATK by {0}% / 2 Parts: Increases Al
