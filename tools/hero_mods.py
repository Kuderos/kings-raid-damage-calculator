"""Damage modifiers per hero, read from the game's operations (not from wording).

Sources: class perks (T1/T2), skill perks (T3 light/dark per skill), T5 light/dark, UW and UT1-4 (0-5 star),
the hero's passive and hidden skills (S4, extra skills such as Gremory's Mana Charge).

Each operation type is mapped to the engine input it feeds. Evidence for the mapping (SPRK tables):
  ModSkillPowerR [skill, part, permille]  skill power of one damage part, the same bucket as books
                                          (books are ModSkillPowerR too; Gremory T3 S3 dark "+100% DMG" = 1000)
  SetSkill [skill, part, 'Value', 'IgnoreDefence']   that part ignores DEF (Gremory T3 S1 light)
  ModSkillEnabled [skill, part]           switches on a part flagged Disabled (OperationFlag 7)
  ModPowerR / ModPower                    ATK % / flat ATK             ModCriticalPower   Crit DMG
  ModPiercePower                          DEF penetration              ModAttackPower     AMP ("DMG dealt")
  ModAttackByRace ['Hero', v, ., 'True']  DMG to non-hero enemies ('True' = not heroes; without it the effect is vs heroes)      ModAttackByBoss [., v]  DMG to bosses
  Mod(Physical|Magical)Weakness / ModWeakness on an enemy   the target takes more DMG
  Mod(Physical|Magical)DefenceR < 0 on an enemy            the target's DEF down
Values are permille. Anything else is listed as "other" with its type so nothing is silently dropped.
"""
import re

# OperationConditionType names (NShared/OperationConditionType.cs)
COND = {4: 'HP ratio', 5: 'HP above', 6: 'HP at or above', 7: 'HP below', 8: 'HP at or below', 9: 'after a crit',
        10: 'while a state is on', 11: 'while a state is off', 12: 'summon count', 13: 'Mana ratio', 14: 'debuff count',
        15: 'stat comparison', 16: 'state stacks', 17: 'skill level', 18: 'while on cooldown', 19: 'target race',
        21: 'target is a boss', 24: 'hero class count', 25: 'hero class', 26: 'own class', 31: 'Mana per second'}
ALLY = {5, 7, 8, 10, 11, 13, 14, 16, 17, 19, 20, 22, 23, 25, 26, 28, 29, 31, 32, 34, 39, 40, 42, 43, 45, 48, 49}
ENEMY = {6, 9, 12, 15, 18, 21, 24, 27, 30, 33, 41, 44, 46, 47}
PERM = 999999


# Conditions with values worth spelling out (NShared.NOperationCondition, dectest decompile):
#   3 Random: NextRandom(1000) < v (a per-mille chance)   20 BattleDefineCode: the battle's code is one of the values
#   23 Chapter: DungeonData.ChapterIndex is one of the values (Valance 10 = Technomagic Kingdom)
#   27 CreaturePositionType: the TARGET hero's position (Front/Middle/Rear)   28 CreatureIndex: the target is that creature
#   29 HeroEquipTypeCount [type, n, compare, onCaster]: how many items of an equip type the target (caster if 'True') wears
COND.update({1: 'all of several conditions', 2: 'one of several conditions', 3: 'chance', 20: 'battle mode', 22: 'stamina type',
             23: 'chapter', 27: 'target position', 28: 'target is one creature', 29: 'gear set count', 30: 'damage comparison'})
CHAPTER = {10: 'Technomagic Kingdom'}
MODE = {'Arena': 'Arena', 'Arena2': 'Arena (mode 2)', 'Arena3': 'Arena (mode 3)', 'GuildRaid': 'Guild Raid',
        'GuildSuppress': 'Conquest', 'GuildSuppress1': 'Conquest (1)', 'GuildSuppressSingle': 'Conquest (single)',
        'GuildSuppress1Single': 'Conquest (1, single)'}
CMP = {'MoreOrEqual': 'or more', 'Equal': 'exactly', 'LessOrEqual': 'or fewer', 'More': '+1 or more', 'Less': '-1 or fewer'}


def cond_label(o, sv=None):
    """An op's condition as text. ConditionReverseCheck flips it (OperationConditionFactory.MeetCondition): soul weapon
    debuffs come as a pair, one op for non-bosses (reversed) and one for bosses (Nicky SW 93009511: 2% / 4% per stack),
    and only one of them runs on a target. Only the boss check is flipped here; other reversed conditions keep their label.
    sv: the string-pool lookup, to spell out the values of conditions whose label needs them."""
    t = o['ConditionType']; rev = o.get('ConditionReverseCheck')
    if t == 21 and rev: return 'target is not a boss'
    cv = [str(sv(x)) for x in (o.get('ConditionValue') or [])] if sv else []
    nt = 'not ' if rev else ''
    if t == 3 and cv: return f"{nt}{int(cv[0]) / 10:g}% chance"
    if t == 20 and cv: return f"{nt}only in " + ' / '.join(MODE.get(x, x) for x in cv)
    if t == 23 and cv: return f"{nt}only in " + ' / '.join(CHAPTER.get(int(x), f'chapter {x}') for x in cv if x.isdigit())
    if t == 27 and cv: return f"{nt}target in the {'/'.join(x.lower() for x in cv)} position"
    if t == 28 and cv: return f"{nt}target is creature {', '.join(cv)}"
    if t == 29 and len(cv) > 1:
        who = 'the caster wears' if len(cv) > 3 and cv[3].lower() == 'true' else 'the target wears'
        return f"{nt}{who} {cv[1]} {CMP.get(cv[2] if len(cv) > 2 else 'Equal', cv[2] if len(cv) > 2 else '')} {cv[0]} gear".replace('TechnoMagic', 'Technomagic')
    return COND.get(t, f'condition {t}')
BUFF = {'ModPowerR': 'atk', 'ModPower': 'atkFlat', 'ModCriticalPower': 'cdmg', 'ModPiercePower': 'pen', 'ModAttackPower': 'amp',
        # P./M. DEF penetration (Epis S3 M.Pen 300, T3 S3 dark 500): counted as penetration; the hero deals that type
        'ModPhysicalPiercePower': 'pen', 'ModMagicalPiercePower': 'pen'}
WEAK = {'ModWeakness': 'weak', 'ModPhysicalWeakness': 'pweak', 'ModMagicalWeakness': 'mweak'}
DEFR = {'ModDefenceR': 'def', 'ModPhysicalDefenceR': 'pdef', 'ModMagicalDefenceR': 'mdef'}
DEFF = {'ModDefence': 'def', 'ModPhysicalDefence': 'pdef', 'ModMagicalDefence': 'mdef'}  # flat DEF, not %
# Buffs the skill text gives to one OTHER ally, so they never raise this hero's own damage. The target type can't tell
# these apart from team buffs, so they are listed from the text:
#   60008541 Fallen Frey T3 S4 dark: "1 ally with the highest ATK excluding self ... 7% of Fallen Frey's ATK"
#   8048 Shakmeh T5 dark: "ATK of 1 ally with the highest ATK by 0.1% of own Max HP and takes 20% of All DMG dealt to the target instead"
#   10226 Isaiah S2 [Touch of Embrace]: placed on "the ally with the highest ATK", "0.1% of Isaiah's Max HP"
OTHER_ALLY = {60008541, 8048, 10226}
# Who an operation reaches, where its target type misleads (sub-skills put on a state read Target/Parent as whoever
# holds the state). Each entry was checked against the skill text, 2026-12-09:
WHO_FROM_TEXT = {
    **{(k, 2): 'self' for k in range(91008430, 91008436)},  # Dark Lord Kasel UT3: "Crit DMG by 80% during [Dark Lord] state"
    (4725, 6): 'self',
    (3520, 6): 'self',
    **{(93004511, k): 'enemy' for k in (2, 3, 4)},  # Yanne SW: "increases All DMG that all enemies take by 20%" (60% vs Dragons)     # Mitra S2 (a self-buff): UT2 "increases DMG dealt to bosses by {0}%" for the skill's duration     # Yuria S2: while the Shield is active, "increases ATK by 30%"
    (4926, 1): 'self',     # Ophelia S2 [Death]: "DEF Penetration increases by 600" ([Love] shares it with allies)
    (9214, 1): 'self',     # Veronica UT1: "increases DMG to Bosses by {0}% ... upon Critical Hit", stacks 10 times
    (8144, 4): 'self',     # Hilda [Void Frenzy] (her own state): +20% ATK; in the tables, not in the text
    (8144, 5): 'self',     # Hilda [Void Frenzy]: +50% DMG to bosses; in the tables, not in the text
    (3840, 8): 'self',     # Ezekiel [Fury] (his own state, "enhancing all Skill effects"): +20% DMG to bosses; tables only
    # Glenwys UT4: "Crit DMG of self and an ally with the highest ATK besides self ... DMG to Non-Hero enemies". Two skills:
    # 8747 targets Myself (her own copy), 8748 targets MaxPhysicalPowerFriend (the ally; tagged one 'p', ex below).
    # 2026-12-19: 8747 was 'team', which gave every ally her copy and dropped 8748 as a duplicate.
    (8747, 1): 'self',
    (8747, 2): 'self',
    (60004110, 1): 'team', # Mediana T3 S1 light: "Boosts healed ally ATK by 10%"
    (6829, 4): 'enemy',    # Nia S2 [Enhanced Hunt Mark]: enemies "take 40% increased P.DMG"
    (8046, 1): 'enemy',    # Shakmeh S3: "increase P.DMG the targets take by 20%"
    (6637, 1): 'enemy',    # Shea T3 S3 dark: "All enemies take 15% more DMG"
    # 2026-12-10, buffs under a parent op (Target/Parent of a self skill), checked against the text:
    (3520, 5): 'self',     # Mitra T3 S2 dark: "Increases Crit DMG by 50% for the duration of Skill"
    (7020, 5): 'self',     # Cecilia T3 S2 light: "Increases DMG to Non-Hero enemies by 20% for the duration of Skill"
    (93004600, 3): 'self', # Zafir SW Advancement 1: "Increases DEF Penetration of self by 500"
    (93008111, 2): 'enemy',  # Hilda SW Advancement 1: "reduces DEF of all enemies by 30%"
    (10134, 1): 'team',    # Estelle T3 S3 light: "melee Heroes' DMG dealt to Non-Hero enemies by 15%"
    (10135, 1): 'team',    # Estelle T3 S3 dark: "ranged Heroes' DMG dealt to Non-Hero enemies by 15%"
    (7744, 4): 'self',     # Xerah [Darkness Awakened]: DMG to Non-Hero enemies +50% (T3 S4 light: 100%)
    (7520, 3): 'self',     # Dakaris S2: "increasing ATK by 387 + ..." (his own heal-over-time target is himself)
    (1820, 1): 'self',     # Reina S2: "increases ATK by 171 + ... for 20 sec"
    # Reina T3 S2 dark (60001821 switches on 1820:3 and 1820:4): "Crit Chance effect is changed to a 100% Crit DMG boost.
    # Also gains a 25% DMG boost towards Bosses." S2 targets Myself; these ops sit on Parent, which read as the enemy.
    (1820, 3): 'self',
    (1820, 4): 'self',
    # Lucias UT4 (switches on 5940:3, value by star): "Targets have their ATK increased by 8-20% for 5 sec" = the allies
    # his S4 passive heals (5940 is a passive, so its Target ops read as the enemy). 2026-12-19.
    (5940, 3): 'team',
}
# Readable names for a hero's own state counters, where a skill lists one op per stack count (ConditionType 16 'Equal')
STATE_NAME = {'ViskaSoul': 'Soul', 'ViskaSoulTreat': 'Soul Treat'}
# $By<counter>(n): n per stack of a hero's own counter; the name the card shows, and the counter's cap where the text gives one
STACK_NAME = {'ErzeSkill1': 'Sweet Blood', 'NicxPower': 'Blade', 'ViskaSoul': 'Soul', 'ShakmehStack': 'Dark Spirit', '8440': 'Dark Energy'}
STACK_CAP = {'Sweet Blood': 5, 'Soul': 5, 'Dark Spirit': 30, 'Dark Energy': 40}
ONE_ALLY = {17: ('p', 0), 19: ('p', 1), 20: ('m', 0), 22: ('m', 1), 8: ('low', 0), 10: ('low', 1)}  # target type -> (who, not the caster)
DMG_OPS = {'GetPhysicalDamageR', 'GetMagicalDamageR', 'GetDamageR', 'GetStateDamageR', 'GetPhysicalDotR', 'GetMagicalDotR'}


def num(x):
    try: return float(x)
    except (TypeError, ValueError): return None


class Mods:
    def __init__(self, rb, opnames, skill_table):
        self.rb, self.OPN, self.sv = rb, opnames, rb._resolve_string_pool_value
        self.target = {}  # the table mixes skill rows and operation rows under one Index: the first row is the skill
        for r in skill_table: self.target.setdefault(r['Index'], r.get('TargetType') or 0)
        self.unmapped = {}

    def ops(self, s):
        return [self.rb.operation_data[f'{s}_{k}'] for k in range(1, 60) if f'{s}_{k}' in self.rb.operation_data]

    def value(self, raw):
        """Permille number, ('perEnemy', n) for $AddByEnemyCount(n), ('perMana', n) for $ByTargetMpOnTime(n),
        ('byStat', (stat, share)) for a share of the caster's ATK, P.DEF, M.DEF or Max HP, else None."""
        v = raw if isinstance(raw, str) else self.sv(raw); n = num(v)  # str: already resolved (a SetSkill override)
        if n is not None: return n
        m = re.match(r'\$AddByEnemyCount\((-?\d+)\)', str(v))
        if m: return ('perEnemy', int(m.group(1)))
        m = re.match(r'\$ByTargetMpOnTime\((-?\d+)\)', str(v))  # per point of Mana Recovery/Sec (Lilia S4: 1650 = 0.165%)
        if m: return ('perMana', int(m.group(1)) / 1000)
        # By how full the caster's mana bar is: Lilia T5 dark $ByTargetMpRatio2(900) = +90% ATK at full mana (text: +15% per
        # orb), Hilda S4 $ByTargetMpRatio2(600) = +600 pen at full (text: +100 per orb). The bar holds 6 orbs, read as 'Mana orbs held'.
        m = re.match(r'\$ByTargetMpRatio2\((-?\d+)\)$', str(v))
        if m: return ('manaRatio', int(m.group(1)))
        # Per stack of a hero's own counter (the operation's RecalculateValueByStates names it). Per-stack value and cap
        # from the skill text: Erze T5 dark +10% ATK per [Sweet Blood] (max 5), Nyx S4 +10% ATK per Blade stack (no cap
        # in the text), Viska T3 S4 dark +10% ATK and T5 dark +30% Crit DMG per Soul (max 5).
        # 2026-12-19: Shakmeh S3 $ByShakmehStack(10) / (5) = P.DMG taken +1% / ATK +0.5% per [Dark Spirit] stack (max 30);
        # Dark Lord Kasel S3 $By8440(2000) / (10) = ATK +2000 / DEF Pen +10 per [Dark Energy] stack consumed (state 8440, max 40).
        m = re.match(r'\$By(ErzeSkill1|NicxPower|ViskaSoul|ShakmehStack|8440)\((-?\d+)\)$', str(v))
        if m: return ('perStack', (STACK_NAME[m.group(1)], int(m.group(2))))
        # By HP lost: Chase S4 $ByHpRatioM(1000) = +1% Crit DMG per 1% HP lost. Read with 'HP lost, %'.
        m = re.match(r'\$ByHpRatioM\((-?\d+)\)$', str(v))
        if m: return ('hpLost', int(m.group(1)))
        # A share of the caster's own stat, checked against the skill text: $ByPhysicalAttack(50) = 5% of ATK (Frey perk),
        # $ByMagicalDefense(500) = 50% of M.DEF (Ricardo), $ByMaxHp2(10) = 0.1% of Max HP (Isaiah, Shakmeh): per ten thousand.
        m = re.match(r'\$By(PhysicalAttack|MagicalAttack|PhysicalDefense|MagicalDefense|MaxHp2)\((-?\d+)\)$', str(v))
        if m:
            stat = {'PhysicalAttack': 'atk', 'MagicalAttack': 'atk', 'PhysicalDefense': 'pdef', 'MagicalDefense': 'mdef', 'MaxHp2': 'hp'}[m.group(1)]
            return ('byStat', (stat, int(m.group(2)) / (10000 if m.group(1) == 'MaxHp2' else 1000)))
        # A share of the caster's own Crit DMG: Lavril S2 $ByMagicalCriticalPower(150) = "+15% of Lavril's Crit DMG"
        # (the only one in the tables, 2026-12-17). Read with the support's Crit DMG typed on its card.
        m = re.match(r'\$By(?:Physical|Magical)CriticalPower\((-?\d+)\)$', str(v))
        if m: return ('byStat', ('cdmg', int(m.group(1)) / 1000))
        return None

    # Op types that never read a ModSkillPowerR aimed at them. The game reads skill power only in damage and heal
    # resolution (StatController, DoT and HoT ticks included), SetStatBase stat ops and CreateShieldR; ModAttackByBoss
    # takes its raw value (Veronica S4 on S2's boss DMG: no effect, as players measured 2026-12-14).
    SP_UNREAD = {'ModAttackByBoss', 'DashToTarget', 'GetManaR'}

    def sp_unread(self, sv):
        """True when a ModSkillPowerR's target part does nothing with it: a type above, or a part that does not exist."""
        sk, part = int(num(sv[0]) or 0), int(num(sv[1]) or 0)
        if not part: return False  # part 0: the whole skill
        t = [o for o in self.ops(sk) if o['OperationNo'] == part]
        return not t or self.OPN.get(t[0]['Type'], '') in self.SP_UNREAD

    def per_count(self, skill):
        """One op per stack count of a state (ConditionType 16 [state, n, 'Equal'], only one of them runs): Viska 4351
        (T3 S1 light, [Soul Treat] 1-5: DMG +5/10/../25%) and 4348 (UT4, Soul 1-5). When the value is n x the 1-stack
        value, the 1-stack op stands for all of them as a per-stack effect: {op: (state, cap)} for it, 'skip' for the rest."""
        groups = {}
        for o in self.ops(skill):
            cv = [self.sv(v) for v in (o.get('ConditionValue') or [])]
            if o['ConditionType'] != 16 or len(cv) < 3 or cv[2] != 'Equal' or num(cv[1]) is None: continue
            vals = [self.sv(v) for v in (o.get('Value') or [])]
            i = 1 if self.OPN.get(o['Type']) in ('ModAttackByRace', 'ModAttackByBoss') else 0
            if len(vals) <= i or num(vals[i]) is None: continue
            key = (o['Type'], cv[0], tuple(v for j, v in enumerate(vals) if j != i))
            groups.setdefault(key, []).append((int(num(cv[1])), num(vals[i]), o['OperationNo']))
        out = {}
        for (_, state, _), g in groups.items():
            g.sort(); one = next((v for n, v, _ in g if n == 1), None)
            if len(g) < 2 or not one or [n for n, _, _ in g] != list(range(1, len(g) + 1)) or any(abs(v - n * one) > 1e-9 for n, v, _ in g):
                continue
            out[g[0][2]] = (state, len(g))
            for _, _, op in g[1:]: out[op] = 'skip'
        return out

    def effects(self, skill, slot_of, only=None, seen=None, override=None):
        """Engine effects of one skill's operations. slot_of(skillIndex) -> skill slot 1-4, 'sw', or None.
        only: an operation number, to read just that part (what a ModSkillEnabled switches on)."""
        who_skill = self.target.get(skill, 0)
        seen = seen or set(); seen.add(skill)
        out = []
        per_count = self.per_count(skill)
        for o in self.ops(skill):
            if only is not None and o['OperationNo'] != only: continue
            if per_count.get(o['OperationNo']) == 'skip': continue  # another stack count's copy of the op kept below
            t = self.OPN.get(o['Type'], str(o['Type'])); vals = list(o.get('Value') or [])
            sv = [self.sv(v) for v in vals]
            if override:  # SetSkill replaced one of this part's values
                i, new = override
                while len(sv) <= i: sv.append(None); vals.append(None)
                sv[i] = new; vals[i] = new
            on_target = o.get('TargetType') in (1, 3)  # OperationTargetType: 1 Target, 3 Parent (whoever the parent hit struck)
            # A perk or passive 'targets itself', but its operations on Target/Parent land on whoever it hits: an enemy.
            who = 'team' if on_target and who_skill in ALLY else 'enemy' if on_target else 'self'
            # On Parent (OperationTargetType 3, flag HasParent): the op lands where its parent op (the 'Parent' field, an
            # op number of the same skill) landed. A parent on Myself with no radius (a shield, a UsePassiveSkill, a self
            # buff) means the caster. Found 2026-12-19: Yuria S2 ATK +30% (parent: her shield), the Crit DMG / DMG buffs of
            # Aisha, Roi, Ripine and Lilia's soul weapons (parent: the soul weapon's own passive or shield) were read as
            # enemy buffs and dropped.
            if o.get('TargetType') == 3 and o.get('Parent'):
                par = next((x for x in self.ops(skill) if x['OperationNo'] == o['Parent']), None)
                if par and not par.get('TargetType') and not (par.get('RadiusMm') or 0): who = 'self'
                # A parent that is a damage op lands on enemies, whatever the skill's own target: Fallen Frey S1 (a heal on
                # allies that also hits enemies, 8510:3) T3 S1 light "All DMG the hit enemies take +20%" (8510:8) was read
                # as a buff on the healed allies and dropped (2026-12-19).
                elif par and self.OPN.get(par['Type'], '') in DMG_OPS: who = 'enemy'
            # An operation on Myself with a radius lands on everyone in that area. Its side is TargetSelectType
            # (OperationTargetSelectType 0 Same, 1 Opponent), counted from the skill's own target: a skill on Myself or
            # an ally, Same = allies (Annette's soul weapon); a skill on an enemy, Same = enemies (Hilda's soul weapon),
            # Opponent = allies (Arch UT3).
            if not o.get('TargetType') and (o.get('RadiusMm') or 0) > 0 and (o.get('TargetSelectType') or 0) in (0, 1):
                ally_skill = who_skill == 0 or who_skill in ALLY
                who = 'team' if ally_skill == ((o.get('TargetSelectType') or 0) == 0) else 'enemy'
            who = WHO_FROM_TEXT.get((skill, o['OperationNo']), who)
            e = None
            if t == 'ModSkillPowerR' and len(sv) > 2 and self.value(vals[2]) is not None and not self.sp_unread(sv):
                v = self.value(vals[2])  # a number, or ('perEnemy', n) for $AddByEnemyCount(n)
                e = {'k': 'sp', 'slot': slot_of(int(num(sv[0]) or 0)), 'skill': int(num(sv[0]) or 0), 'part': int(num(sv[1]) or 0),
                     **({'v': v / 1000} if not isinstance(v, tuple) else {'perEnemy': v[1] / 1000})}
            elif t == 'SetSkill' and 'IgnoreDefence' in sv:
                e = {'k': 'ign', 'slot': slot_of(int(num(sv[0]) or 0)), 'skill': int(num(sv[0]) or 0), 'part': int(num(sv[1]) or 0)}
            elif t == 'SetSkill' and len(sv) > 3 and sv[2] == 'Value' and only is None:
                # replaces one value of a part: read that part again with the new value
                sk, part = int(num(sv[0]) or 0), int(num(sv[1]) or 0)
                idx = int(num(sv[4])) if len(sv) > 4 and num(sv[4]) is not None else 0
                gives = [g for g in self.effects(sk, slot_of, only=part, override=(idx, sv[3])) if g['k'] not in ('on', 'extraHit')]
                if gives: e = {'k': 'on', 'slot': slot_of(sk), 'part': part, 'skill': sk, 'gives': gives, 'set': 1}
            elif t == 'ModSkill' and len(sv) > 3 and sv[2] == 'CriticalPower' and num(sv[3]) and only is None:
                # Crit DMG for one damage part only (Rodina S1/S3/S4 book IV: +50% on that skill's hit)
                e = {'k': 'cdmg', 'who': 'self', 'v': num(sv[3]) / 1000, 'slot': slot_of(int(num(sv[0]) or 0)), 'skill': int(num(sv[0]) or 0), 'part': int(num(sv[1]) or 0), 'onPart': 1}
            elif t in ('ModSkill', 'ModSkillValue') and len(sv) > 3 and (sv[2] == 'Value' or t == 'ModSkillValue') \
                    and num(sv[3]) is not None and only is None:
                # adds to one value of a part (Viska UT2: M.DEF reduction -30% -> -50%; Gremory UT3 mark 5% -> 8%):
                # read that part again with the sum
                sk, part = int(num(sv[0]) or 0), int(num(sv[1]) or 0)
                # ModSkill [skill, op, 'Value', amount, index]; ModSkillValue [skill, op, index, amount] (game code)
                idx = int(num(sv[2]) or 0) if t == 'ModSkillValue' else int(num(sv[4])) if len(sv) > 4 and num(sv[4]) is not None else 0
                tgt = next((x for x in self.ops(sk) if x['OperationNo'] == part), None)
                old = num(self.sv((tgt.get('Value') or [None] * (idx + 1))[idx])) if tgt and len(tgt.get('Value') or []) > idx else None
                # Skipped when this gear also reads that skill itself: the star values already include it (Crow UW)
                linked = {int(num(self.sv((x.get('Value') or [0])[0])) or 0) for x in self.ops(skill) if self.OPN.get(x['Type']) in ('UseSkill', 'EnablePassiveSkill')}
                if old is not None and sk not in linked:
                    # only the difference, at this gear op ('at'), on top of the part it changes ('base'): an op that is off
                    # by default (Viska's 4320:4, switched on by her 4344) counts only once something switches it on
                    for g in self.effects(sk, slot_of, only=part, override=(idx, sv[3])):
                        if g['k'] in ('on', 'extraHit'): continue
                        g['base'], g['at'] = g['at'], f"{skill}:{o['OperationNo']}"
                        if 7 in (tgt.get('Flags') or []): g['off'] = 1
                        out.append(g)
                continue
            elif t == 'ModSkillEnabled' and len(sv) > 1 and only is None:
                sk, part = int(num(sv[0]) or 0), int(num(sv[1]) or 0)
                gives = [g for g in self.effects(sk, slot_of, only=part) if g['k'] != 'on']
                e = {'k': 'on', 'slot': slot_of(sk), 'part': part, 'skill': sk, **({'gives': gives} if gives else {})}
            elif t in BUFF and vals and who != 'enemy':
                v = self.value(vals[0])
                scale = 1 if t == 'ModPower' else 1000  # ModPower is flat ATK, the rest are permille
                if isinstance(v, tuple) and v[0] == 'perStack':
                    e = {'k': BUFF[t], 'who': who, 'stack': v[1][0], 'perStack': v[1][1] / scale, **({'cap': STACK_CAP[v[1][0]]} if v[1][0] in STACK_CAP else {})}
                elif isinstance(v, tuple) and v[0] == 'byStat':
                    if t == 'ModPower': e = {'k': 'atkFlat', 'who': who, 'byStat': v[1][0], 'r': v[1][1]}  # flat ATK = share × own stat
                    elif t == 'ModCriticalPower' and v[1][0] == 'cdmg': e = {'k': 'cdmg', 'who': who, 'byStat': 'cdmg', 'r': v[1][1]}
                elif v is not None: e = {'k': BUFF[t], 'who': who, **({'v': v / scale} if not isinstance(v, tuple) else {v[0]: v[1] / scale})}
                vf = o.get('ValueFactor') or []
                if e and len(vf) > 1 and vf[1] and 'v' in e: e['vf'] = [vf[0], vf[1] / scale]  # grows with skill level, like damage parts
            elif t == 'ModAttackByRace' and len(sv) > 3 and sv[0] == 'Hero' and str(sv[3]).lower() == 'true' and num(sv[1]) and who != 'enemy':
                # ['Hero', dealt, taken, 'True'] = vs NOT heroes (Gremory T5 dark, Monster Hunting); without 'True' it is vs heroes (PvP)
                e = {'k': 'nonHero', 'who': who, 'v': num(sv[1]) / 1000}
            elif t == 'ModAttackByRace' and len(sv) > 3 and sv[0] == 'None' and str(sv[3]).lower() == 'true' and who != 'enemy':
                # ['None', dealt, taken, 'True'] = vs every race but None, i.e. every enemy: "DMG dealt" (Esker S2 "DMG dealt
                # of all allies by 1.5%", Viska T3 S1 light, Viska SW Advancement 1). A ModAttackByRace like the non-Hero
                # one (its own multiplier, ModAttackByRace.cs), and raid bosses are never heroes: the same engine key,
                # marked 'all' (it also counts vs heroes, which no damage target here is).
                v = self.value(vals[1])
                if isinstance(v, tuple) and v[0] == 'perStack':
                    e = {'k': 'nonHero', 'all': 1, 'who': who, 'stack': v[1][0], 'perStack': v[1][1] / 1000, **({'cap': STACK_CAP[v[1][0]]} if v[1][0] in STACK_CAP else {})}
                elif isinstance(v, (int, float)) and v: e = {'k': 'nonHero', 'all': 1, 'who': who, 'v': v / 1000}
            elif t == 'ModAttackByRace' and len(sv) > 3 and sv[0] not in ('Hero', 'None') and str(sv[3]).lower() == 'true' \
                    and (num(sv[1]) or 0) > 0 and who != 'enemy':
                # [race, dealt, taken, 'True'] = vs every race BUT that one (Neraxis SW Advancement 1, 6198:1: "DMG dealt
                # +10%, tripled against Dragons" = +10% vs non-Dragons here, +30% vs Dragons in 6198:2). Same multiplier as
                # the 'None' one above, kept off a target of that race by its 'race' check ('!Dragon').
                e = {'k': 'nonHero', 'all': 1, 'who': who, 'v': num(sv[1]) / 1000, 'race': '!' + sv[0]}
            elif t == 'ModAttackByRace' and len(sv) > 1 and sv[0] in ('Dragon', 'Draconian') and (num(sv[1]) or 0) > 0                     and who != 'enemy' and not (len(sv) > 3 and str(sv[3]).lower() == 'true'):
                # [race, DMG dealt, DMG taken]: more DMG to one race (Yanne S4 +100% to Dragons, UT4 +6-15% for all allies).
                # Counted only while the Damage tab's target race matches.
                e = {'k': 'race', 'race': sv[0], 'who': who, 'v': num(sv[1]) / 1000}
            elif t == 'ModAttackByBoss' and len(sv) > 1 and num(sv[1]) and who != 'enemy':
                e = {'k': 'boss', 'who': who, 'v': num(sv[1]) / 1000}
            elif t in WEAK and vals and who == 'enemy' and num(sv[0]):
                e = {'k': WEAK[t], 'v': num(sv[0]) / 1000}
            elif t in WEAK and vals and who == 'enemy' and isinstance(self.value(vals[0]), tuple) and self.value(vals[0])[0] == 'perStack':
                st, n = self.value(vals[0])[1]  # per stack of the caster's counter (Shakmeh S3: +1% per [Dark Spirit])
                e = {'k': WEAK[t], 'stack': st, 'perStack': n / 1000, **({'cap': STACK_CAP[st]} if st in STACK_CAP else {})}
            elif t in DEFF and vals and who == 'enemy' and (num(sv[0]) or 0) < 0:
                # a flat DEF reduction on the target (Phillop S4: P.DEF -15 + level scaling a stack); grows with skill level
                vf = o.get('ValueFactor') or []
                e = {'k': 'defFlat', 'type': DEFF[t], 'v': -num(sv[0]), **({'vf': [vf[0], -vf[1]]} if len(vf) > 1 and vf[1] else {})}
            elif t in DEFR and vals and who == 'enemy' and (num(sv[0]) or 0) < 0:
                e = {'k': 'defDown', 'type': DEFR[t], 'v': -num(sv[0]) / 1000}
            elif t == 'EnablePassiveSkill' and len(sv) > 1 and str(sv[1]).lower() == 'false':
                # switches another passive OFF (Hilda [Void Frenzy] turns off her mana-based penetration): never read its effects in
                linked = int(num(sv[0]) or 0)
                if linked: e = {'k': 'disable', 'skill': linked}
            elif t in ('EnablePassiveSkill', 'UseSkill', 'UsePassiveSkill') and sv:
                # also when a switch turns this part on (Lorraine SW Advancement 2: the part fires 93001312, M.DEF -25%)
                # the effect lives in another skill (many UTs and perks work this way): read that skill too
                linked = int(num(sv[0]) or 0)
                # a hero skill that fires a perk or gear skill (Annette S4 -> T5 dark 60003451): that perk's row counts it
                if linked >= 60000000 > skill: continue
                if linked and linked not in seen and len(seen) < 8:
                    for g in self.effects(linked, slot_of, seen=seen):
                        if o['ConditionType'] and 'cond' not in g: g['cond'] = cond_label(o, self.sv)
                        out.append(g)
                continue
            elif t in DMG_OPS:
                e = {'k': 'extraHit', 'kind': t, 'r': num(sv[0]) if sv else None}
            if e is None:
                self.unmapped[t] = self.unmapped.get(t, 0) + 1
                continue
            if skill in OTHER_ALLY and e.get('who') == 'team': e['who'] = 'other'
            # A team buff on the skill's own target, where the skill picks one ally (SkillTargetType, NShared): 17/19
            # MaxPhysicalPowerAlly/Friend, 20/22 MaxMagicalPowerAlly/Friend, 8/10 MinHpAlly/Friend. 'Friend' leaves the
            # caster out. It reaches the damage dealer only if that hero is the one picked (the Damage tab says so).
            # Checked 2026-12-17 on every 'team' effect: Mediana S3/SW, May 9015/SW, Priscilla S2, Lavril, Veronica SW...
            # An op with a radius around the target (TargetType 0) is an area: not tagged.
            if e.get('who') == 'team' and o.get('TargetType') in (1, 3) and who_skill in ONE_ALLY:
                e['one'], ex = ONE_ALLY[who_skill]
                if ex: e['ex'] = 1
            if o['ConditionType']: e['cond'] = cond_label(o, self.sv)
            pc = per_count.get(o['OperationNo'])
            if isinstance(pc, tuple) and isinstance(e.get('v'), (int, float)):  # the 1-stack op of a per-count set
                e['perStack'] = e.pop('v'); e['stack'] = STATE_NAME.get(pc[0], pc[0]); e['cap'] = pc[1]
            if o['ConditionType'] == 19:  # only against a race, as on damage parts: 'Dragon', '!Hero' (the engine checks it)
                e['race'] = ('!' if o.get('ConditionReverseCheck') else '') + '|'.join(str(self.sv(x)) for x in (o.get('ConditionValue') or []))
            if o['ConditionType'] == 17:  # 'skill level': only while this UW/UT op (its star) is equipped
                cv = [num(self.sv(v)) for v in (o.get('ConditionValue') or [])]
                g = int(cv[0]) if cv and cv[0] else 0
                if 90000000 <= g < 92000000: e['gear'] = ['uw' if g < 91000000 else f'ut{g // 10 % 10}', g % 10]
            d = o.get('DurationMs') or 0
            if 0 < d < PERM: e['dur'] = d / 1000
            e['at'] = f"{skill}:{o['OperationNo']}"  # which operation this is, so a ModSkillEnabled can find it
            if 7 in (o.get('Flags') or []) and only is None: e['off'] = 1
            if o.get('MaxAccCount'): e['maxAcc'] = o['MaxAccCount']
            out.append(e)
        return out
