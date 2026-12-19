"""Build bosses.js for the calculator from faber's decoded King's Raid tables.
Usage: python -I extract_bosses.py <tables folder> <out.js> [--enum <krtd folder>] [--label <source text>]
  <tables folder>: a decoded client (hero_tabledata.py and output/), e.g. the SPRK client build.
  --enum: where dlls/.../OperationType.cs lives, when the tables folder has no dlls (default: the tables folder).

Monster stats, from BattleCreatureCreateInfo.Create / CreatureStatDataContainer.GetStatData:
  levelStat = base * LevelFactor(level) / LevelFactor(1)          (CreatureLevelStatTable2 + CreatureLevelFactorTable)
  stat      = levelStat * StarFactor / 1000 (not for DEF) + per-star bonus (not decoded, assumed 0)
  final     = stat * TierStat / 1000                               (MonsterTierTable, statRatio 1000)
Then boss passives may override DEF (OperationType OverrideStat).
"""
import sys, json, re
from pathlib import Path

KR = Path(sys.argv[1]); OUT = Path(sys.argv[2])
_opt = lambda k, d: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d
ENUM = Path(_opt('--enum', str(KR))); LABEL = _opt('--label', 'faberuser/kingsraid-table-data (decoded game tables)')
sys.path.insert(0, str(KR))
import hero_tabledata as H  # reads decoded tables only

rb = H.HeroTableDataRebuilder(KR / 'output')
TJ = KR / 'output' / 'TableJit'
load = lambda n: json.load(open(TJ / n, encoding='utf-8'))
sv = rb._resolve_string_pool_value
C = rb.creatures_by_index
loc = rb.localization.get
cname = lambda i: loc(f'CREATURE_NAME_{i}', '')
clean = lambda t: re.sub(r'\s+', ' ', re.sub(r'\[[0-9A-Fa-f]{6}\]|\[-\]', '', t or '')).strip()

# ---- op type names from the game's enum
src = open(ENUM / 'dlls/Assembly-CSharp/Assembly-CSharp/NShared/OperationType.cs', encoding='utf-8-sig').read()
OPN, n = {}, -1
for line in src[src.index('enum OperationType'):].splitlines()[2:]:
    m = re.match(r'\s*([A-Za-z_]\w*)\s*(?:=\s*(\d+))?\s*,?\s*$', line)
    if m: n = int(m.group(2)) if m.group(2) else n + 1; OPN[n] = m.group(1)
    if line.strip() == '}': break

# ---- stat tables
lvl_rows = {r[0]: r for r in load('CreatureLevelStatTable2.json')}
lf = {(r['FactorIndex'], r['Level']): r for r in load('CreatureLevelFactorTable.json')}
tiers = {r['Index']: r for r in load('MonsterTierTable.json')}
star = {(r['CreatureIndex'], r['Star'], r['Transcended']): r['LevelStatFactor'] for r in load('CreatureStarGradeStatTable.json')}
# Each star row also points (LookupTableIndex) to a block of base stats: DMG reduction, Toughness, Weakness, crit, ...
# The decoded JSON has only the rows; the blocks (Dictionary<StatType, long>) follow them in the .jit as count-prefixed
# msgpack pairs. GetStatData adds them to the creature's base (Xanadus: DMG reduction -850% P / -640% M, seen in game).
def star_lookups():
    import struct, msgpack
    st_src = open(ENUM / 'dlls/Assembly-CSharp/Assembly-CSharp/NShared/StatType.cs', encoding='utf-8-sig').read()
    body = st_src[st_src.index('enum StatType'):]
    names = [m.group(1) for m in re.finditer(r'^\s*([A-Z]\w*),?\s*$', body[:body.index('}')], re.M)]
    d = (KR / 'data' / 'TableJit' / 'CreatureStarGradeStatTable.jit').read_bytes(); o = 0
    for _ in range(2): o += 4 + struct.unpack_from('<i', d, o)[0]
    c = struct.unpack_from('<i', d, o)[0]; o += 4
    offs = struct.unpack_from(f'<{c}i', d, o); o += 4 * c
    rows, lk, i = {}, [], 5
    blob = lambda i: d[o + offs[i]:(o + offs[i + 1]) if i < c - 1 else len(d)]
    while i < c:  # the rows first
        try: x = msgpack.unpackb(blob(i), raw=False, strict_map_key=False)
        except Exception: break
        if not isinstance(x, list): break
        rows[(x[0], x[1], x[2])] = x[4]; i += 1
    for k in range(max(rows.values()) + 1):  # then one stat block per LookupTableIndex (a short trailer follows)
        up = msgpack.Unpacker(); up.feed(blob(i + k)); it = list(up); kv = it[1:]
        if not it or len(kv) != 2 * it[0]: raise SystemExit(f'CreatureStarGradeStatTable.jit: container {i + k} is not a stat block')
        lk.append({names[kv[j]]: kv[j + 1] for j in range(0, len(kv), 2)})
    if len(rows) != len(star): raise SystemExit(f'CreatureStarGradeStatTable.jit: {len(rows)} rows, the decoded JSON has {len(star)}')
    return rows, lk
star_lk, LOOKUPS = star_lookups()

def soften_tough(x):
    """Toughness as GetFinalStat returns it (StatAttenuationTable): as is up to 450, then 0.409x + 266, then toward 900.
    Live check: Xanadus's +500 reads 470 in KR Meter logs."""
    if x <= 450: return x
    return int(0.409 * x + 266) if x <= 1000 else int(900 - 9e8 / (2 * x * x + 1000 * x + 1e6))

def base_effects(cid, st):
    """The base stat block's damage-taken stats, as always-on effects (summed into the variant like a passive)."""
    i = star_lk.get((cid, st, 0))
    lk = LOOKUPS[i] if i is not None and i < len(LOOKUPS) else {}
    out = []
    for stat, label in (('DefensePower', 'DMG reduction'), ('Weakness', 'Weakness'), ('Toughness', 'Tough')):
        p, m = lk.get('Physical' + stat, 0), lk.get('Magical' + stat, 0)
        for kind, v, pre in ((('Both', p, ''),) if p == m else (('Physical', p, 'P.'), ('Magical', m, 'M.'))):
            if not v: continue
            soft = f' (the game softens it to {pct(soften_tough(v))})' if stat == 'Toughness' and soften_tough(v) != v else ''
            out.append({'skill': 'Base stats', 'text': f'{pre}{label} {pct(v)}{soft}', 'when': 'always (applied by Use)', 'mod': (stat, kind, v / 1000)})
    return out
COLS = {'patk': 1, 'matk': 3, 'hp': 5, 'pdef': 7, 'mdef': 9}
TIERK = {'patk': 'PhysicalAttack', 'matk': 'MagicalAttack', 'hp': 'MaxHp', 'pdef': 'PhysicalDefense', 'mdef': 'MagicalDefense'}

def level_stat(row, col, level):
    base, fac = row[col], row[col + 1]
    a, b = lf.get((fac[0], 1)), lf.get((fac[0], level))
    if not a or not b: return base
    va, vb = a.get(f'Value{fac[1]}', 0), b.get(f'Value{fac[1]}', 0)
    return base * vb // va if va and vb else base

def stats(cid, st, level, tier):
    row = lvl_rows.get(cid)
    if not row: return None
    sf = star.get((cid, st, 0), 1000); t = tiers.get(tier)
    out = {}
    for k, col in COLS.items():
        v = level_stat(row, col, level)
        if k not in ('pdef', 'mdef'): v = v * sf // 1000
        if t: v = v * t[TIERK[k]] // 1000
        out[k] = v
    return out

# ---- boss skills and the effects that matter for damage
# Knockdown windows: doing a boss's gimmick knocks it down, and the knockdown fires a timed op with state 129
# (Weakness, often more). The user confirmed this in game (2026-12-11); the tables don't show the link. Most of these
# skills are not in the creature row, so they are added here; the gimmick comes from the boss's own skill text.
UNLISTED = {11301: [1130163], **{c: [342963] for c in (3409, 3419, 3429, 3439, 3449)},
            5501: [550180], 5502: [550280], 7703: [770390], 7707: [770760], 8801: [880170, 880172]}
# Plain-words timing for effects whose trigger the op itself doesn't show.
WHEN = {1130163: 'when knocked down: Block its attacks 100 times during Avalanche (40 more each later Avalanche)', 880370: 'when knocked down: drain its Rage to 0',
        341870: 'when knocked down: drain its Rage to 0',
        342963: 'when knocked down: stop Avalanche with enough M.DMG hits',
        550180: 'when its Core is exposed: hit it with M.DMG during Defensive Mode',
        550280: 'when knocked down (its passive: "takes more DMG after being knocked down")',
        770390: "when knocked down (its skill text doesn't say how)",
        770760: 'when knocked down: break its shield during Avalanche Blast',
        880170: "when neutralized: destroy the Executioner's Casket before it disappears",
        770742: 'while its Avalanche Blast shield is up'}
# Timing that replaces the op's own (it lasts all fight, but only works while a stack count holds)
WHEN_ONLY = {550344: 'each Abyssal Nightmare heal, stacking (not in Use)',  # Xanadus: the live game shows none at the start
             1130140: 'after each Avalanche, while [Frozen Shell] stacks last: 15 from the first Avalanche, 4 more from each later one; '
                       'each M.DMG DoT tick removes 1',  # 1130144; patch of 2026-12-11
             # Velkazar: one stack per break, for the rest of the fight (DefensePower -400, MaxStack 999); research 2026-12-17
             880172: 'each time it is neutralized (chained right after the 8 s window): for the rest of the fight, stacks; '
                     'set the breaks on the Damage tab'}
# The skill rows (field_1 0; rows with field_1 are trigger lists). TriggerType 1 = OnStart: the game keeps an OnStart
# skill's ops for the whole fight with no duration (OperationInfo.IsInfinitePassiveOperation).
SKILLS = [r for r in json.load(open(TJ / 'SkillTable.json', encoding='utf-8')) if not r.get('field_1')]
TRIGGER = {r['Index']: r.get('TriggerType') for r in SKILLS}
# TriggerType 3 = OnTimer: the skill fires every TriggerValue ms (a string-pool value), all fight.
TIMER = {r['Index']: float(str(sv(r['TriggerValue'][0])).split('.')[0]) for r in SKILLS if r.get('TriggerType') == 3 and r.get('TriggerValue')}
# Stack caps of the timer states, by state name (StateTable.json has the caps but its names are only in the raw
# StateTable.jit's own pool; read with extract_heroes.state_caps). A timer op with no state has no cap: each fire adds
# a new operation (OperationController keys them by Uid), so it keeps adding all fight.
TIMER_CAP = {'LarkDmg': 7, 'TurtleDmg': 17}

def skill_list(c, extra):
    ids = [c.get(f'SkillIndex{i}') for i in range(1, 6)] + (c.get('ExtraSkill') or []) + (extra or []) + UNLISTED.get(c.get('Index'), [])
    for i in range(1, 6): ids += c.get(f'LinkedSkillIndex{i}') or []
    return [s for s in dict.fromkeys(ids) if s]

EFF = re.compile(r'Weakness|Toughness|DefensePower|Defence|OverrideStat|Resist|^ModDamage|^SetDamage|^ModCritical')
def pct(v, d=1): return f"{'+' if v > 0 else ''}{v / 10:g}%"
def describe(name, vals):
    try: v = float(vals[0]) if vals else None
    except ValueError: v = None
    if name == 'OverrideStat':
        if not vals or not re.search(r'Defense|Critical|Tough|Weak', vals[0]): return None
        return f"{vals[0]} fixed at {int(vals[2]):,}" if len(vals) > 2 and vals[1] == 'Custom' else None
    if name == 'SetDamage' and vals: return f"takes only {vals[0]} DMG per hit (while active)"
    if name == 'ModDamage' and len(vals) > 1:  # [hits it lasts, DMG taken in permille]: amount += amount * v / 1000 (ModDamage.cs)
        try: n, m = int(vals[0]), float(vals[1])
        except ValueError: return None
        return f"DMG taken {pct(m)} (\u00d7{1 + m / 1000:g} on each hit)" + (f", for {n} hits" if n < 1000000 else '')
    if v is None: return None  # e.g. ModToughness with no value: CC immunity, not the Tough stat
    label = {'ModWeakness': 'Weakness', 'ModPhysicalWeakness': 'P.Weakness', 'ModMagicalWeakness': 'M.Weakness',
             'ModToughness': 'Tough', 'ModPhysicalToughness': 'P.Tough', 'ModMagicalToughness': 'M.Tough',
             'ModDefensePower': 'DMG reduction', 'ModPhysicalDefensePower': 'P.DMG reduction', 'ModMagicalDefensePower': 'M.DMG reduction',
             'ModDefenceR': 'DEF', 'ModPhysicalDefenceR': 'P.DEF', 'ModMagicalDefenceR': 'M.DEF'}.get(name)
    if label and label.endswith('DEF') and v <= -1000: return f"{label} reduced to 0"
    if label: return f"{label} {pct(v)}"
    if name in ('ModDefence', 'ModPhysicalDefence', 'ModMagicalDefence'): return f"{name[3:].replace('Defence', ' DEF').strip()} {int(v):+,}"
    return f"{name} {vals[0]}"

def effects(c, extra):
    out = []
    for s in skill_list(c, extra):
        sname = clean(loc(f'SKILL_NAME_{s}', ''))
        for k in range(1, 60):
            op = rb.operation_data.get(f'{s}_{k}')
            if not op: continue
            nm = OPN.get(op['Type'], '')
            if not EFF.search(nm) or nm.startswith('Get'): continue
            vals = [sv(v) for v in (op.get('Value') or [])]
            if op.get('TargetType'): continue  # debuffs the boss puts on heroes
            d = describe(nm, vals)
            if not d: continue
            dur = op.get('DurationMs') or 0
            # a skill fired by an event (WHEN, WHEN_ONLY: a knockdown, a break) is not the boss's state at the start
            perm = (dur >= 999000 or (dur == 0 and TRIGGER.get(s) == 1)) and not op.get('ConditionType') and s not in WHEN and s not in WHEN_ONLY
            defmod = None
            if perm and re.fullmatch(r'Mod(Physical|Magical)?Defence(R)?', nm):
                try: defmod = (nm, float(vals[0]))
                except (ValueError, IndexError): pass
            when = 'always' if dur == 0 or dur >= 999000 else f'{dur / 1000:g} sec'
            # ConditionType 11 on the op's own state: it doesn't restack while that window is already open, not worth a note
            if op.get('ConditionType') and not (op.get('ConditionType') == 11 and op.get('ConditionValue') == [op.get('State')]):
                when += ', on a condition'
            if s in WHEN: when = f"{when}, {WHEN[s]}"
            if s in WHEN_ONLY: when = WHEN_ONLY[s]
            e = {'skill': sname, 'text': d, 'when': when}
            if defmod: e['def'] = defmod; e['when'] += ' (included in the DEF above)'
            m2 = re.fullmatch(r'Mod(Physical|Magical)?(DefensePower|Weakness)', nm)
            if perm and m2 and TIMER.get(s):
                # grows on a timer: the card shows the timeline, Use enters the start of the fight (no stacks yet)
                st = sv(op['State']) if op.get('State') else ''
                cap = TIMER_CAP.get(st, 0) if st else 0
                e['stack'] = {'every': TIMER[s] / 1000, 'max': cap, 'per': float(vals[0]) / 1000, 'kind': m2.group(1) or 'Both'}
                e['when'] = f"every {TIMER[s] / 1000:g} sec, " + (f"up to {cap} stacks" if cap else "no cap in the tables")
                m2 = None
            if perm and m2:
                try: e['mod'] = (m2.group(2), m2.group(1) or 'Both', float(vals[0]) / 1000); e['when'] += ' (applied by Use)'
                except (ValueError, IndexError): pass
            out.append(e)
    seen, res = set(), []
    for e in out:
        key = (e['skill'], e['text'], e['when'])
        if key not in seen: seen.add(key); res.append(e)
    return res

def skills_text(c):
    res = []
    for i in range(1, 6):
        s = c.get(f'SkillIndex{i}')
        if not s: continue
        nm, ds = clean(loc(f'SKILL_NAME_{s}', '')), clean(loc(f'SKILL_DESC_{s}', ''))
        if nm or ds: res.append({'name': nm or f'Skill {i}', 'desc': ds[:600]})
    return res

def apply_overrides(st, eff):
    for e in eff:
        if not e['when'].startswith('always'): continue  # a timed override (a knockdown window) is not the boss's DEF
        m = re.match(r'(PhysicalDefense|MagicalDefense) fixed at ([\d,]+)', e['text'])
        if m: st['pdef' if m.group(1).startswith('Phys') else 'mdef'] = int(m.group(2).replace(',', ''))
    # Permanent passive DEF: final = base x (1 + sum%) + sum flat (faber, section 1)
    for k, kind in (('pdef', 'Physical'), ('mdef', 'Magical')):
        pc = sum(v for e in eff if 'def' in e for nm, v in [e['def']] if nm.endswith('R') and kind in nm or nm in ('ModDefenceR',))
        fl = sum(v for e in eff if 'def' in e for nm, v in [e['def']] if not nm.endswith('R') and (kind in nm or nm == 'ModDefence'))
        st[k] = int(st[k] * max(1 + pc / 1000, 0) + fl)
        # The flat part is an added stat: % DEF shred never reaches it (StatController.MultAndAddStat: base x (1000 + sum of
        # %)/1000 + sum of flat). Velkazar 45,384 + 60,000: at -50% DEF he has 82,692, not 52,692. Kept for the engine.
        if fl: st[k + 'Flat'] = int(fl)
    return st

# ---- spawn rows
waves = {}
for w in load('CampaignWaveTable.json'):
    waves.setdefault((w['ChapterIndex'], w['DungeonIndex']), []).append(w)
def wave_bosses(ch, dg):
    for w in sorted(waves.get((ch, dg), []), key=lambda w: (w['Difficulty'], w['WaveIndex'])):
        for c in (w.get('field_30') or []):
            if len(c) > 17 and c[17] is True: yield c

groups = {}
def add(group, boss, variant, c, name_hint=None, order=None):
    cid, st, level, tier, extra = c[0], c[1], c[2], c[3], (c[13] if len(c) > 13 else None)
    cr = C.get(cid)
    if not cr: return
    s = stats(cid, st, level, tier)
    if not s: return
    eff = effects(cr, extra) + base_effects(cid, st)
    s = apply_overrides(s, eff)
    key = (group, boss)
    g = groups.setdefault(key, {'group': group, 'name': boss, 'variants': [], 'effects': [], 'skills': [], '_seen': set()})
    v = {'label': variant, 'level': level, **s}
    if order is not None: v['_order'] = order  # display order (Challenge Raid: mode, then Easy..Hell)
    for kind, key in (('Physical', 'p'), ('Magical', 'm')):
        v['red' + key] = round(sum(e['mod'][2] for e in eff if 'mod' in e and e['mod'][0] == 'DefensePower' and e['mod'][1] in (kind, 'Both')), 4)
        v['weak' + key] = round(sum(e['mod'][2] for e in eff if 'mod' in e and e['mod'][0] == 'Weakness' and e['mod'][1] in (kind, 'Both')), 4)
        t = round(sum(e['mod'][2] for e in eff if 'mod' in e and e['mod'][0] == 'Toughness' and e['mod'][1] in (kind, 'Both')), 4)
        if t: v['tough' + key] = t  # raw: the engine softens Toughness itself (penCap), as the game does
    g['variants'].append(v)
    for e in eff:
        k = (e['skill'], e['text'], e['when'])
        if k not in g['_seen']: g['_seen'].add(k); g['effects'].append(e)
    if not g['skills']: g['skills'] = skills_text(cr)

# World bosses
for ch, dg, nm in ((7001, 1, 'Mountain Fortress'), (7001, 2, 'Protianus'), (7004, 1, 'Xanadus')):
    for c in wave_bosses(ch, dg): add('World Boss', nm, 'World Boss', c)

# Raids in chapter 10: dungeon // 100 -> raid, % 100 -> stage (1xxx only; 2xxx repeats the same stats)
RAID10 = {10: 'Galgoria', 11: 'Siegfried', 12: 'Ascalon', 30: 'ARCDIM', 31: 'ARCDIM X'}
for (ch, dg), _ in sorted(waves.items()):
    if ch == 10 and dg // 100 in RAID10 and 1000 <= dg < 2000 or (ch == 10 and dg // 100 in (30, 31)):
        r = dg // 100
        for c in wave_bosses(ch, dg):
            nm = cname(c[0]) or ('Ascalon' if r == 12 else f'Boss {c[0]}')
            add('Raid', f'{RAID10[r]} Raid' if r in (10, 11, 12) else nm, f'Stage {dg % 100}', c)

# Dragon raids and Challenge Raids from RaidTable
# Challenge Raid (Type 7 = Multi Season, 3 players; Type 9 = Single Season, 1 player). Level 1-4 is the in-game
# Easy / Normal / Hard / Hell. Index 7xxxx is the reworked raid (one Multi and one Single entry per boss), as the game
# shows it; 5xxxx (original Multi raid) and 6xxxx (original one-level Single raid) are left out.
# The reworked bosses 77xx have no name in the text tables: they follow the original order (6601 Urkak ... 6608 Kallax).
UNNAMED = {7703: 'Kerberen', 7704: 'Obrigard', 7705: 'Sithrael', 7706: 'Garrow', 7707: 'Thorpe', 7708: 'Kallax',
           7798: 'Dark Lord Kasel', 7799: 'Fallen Frey'}
DIFF = ['Easy', 'Normal', 'Hard', 'Hell']
KASEL_FREY = {6698, 6699, 7798, 7799}
for r in load('RaidTable.json'):
    cs = list(wave_bosses(r['ChapterIndex'], r['DungeonIndex']))
    for c in cs:
        nm = cname(c[0]) or UNNAMED.get(c[0]) or f'Boss #{c[0]}'
        if r['Type'] in (0, 1):
            add('Dragon Raid', nm, f"{'Raid' if r['Type'] == 0 else 'Solo'} stage {r['Level']}", c)
        elif r['Type'] in (2, 3):
            # the dragons' high-level mode (chapters 911-914 / 931-934, levels 1-10, Lv77-120; hero level 70 needed).
            # Its name is in the raid table's own string pool, not decoded: labelled by what the rows show.
            add('Dragon Raid', nm, f"High-level mode · level {r['Level']}", c, order=(1, r['Level']))
        elif r['Type'] in (14, 15, 16, 17):
            continue  # chapter 10 raids (Galgoria, Siegfried, Ascalon, ARCDIM): the same stages as the Raid group above
        elif r['Type'] in (12, 13):
            add('Field Raid', nm, f"Level {r['Level']}", c)  # RaidType FieldRaid / FieldRaidSingle
        elif r['Type'] in (10, 11) or r['ChapterIndex'] == 9901:
            # RaidType GuildSuppress / GuildSuppressSingle (chapter 9900): Guild Conquest. Chapter 9901 (rows 99997-99999,
            # filed as Challenge) holds the same three bosses (Lakreil, Tyrfas, Velkazar) with the same creatures.
            add('Guild Conquest', nm, 'Guild Conquest', c)
        elif r['Type'] in (7, 9) and r['ChapterIndex'] != 9901:
            mode, idx, lv = 'Multi' if r['Type'] == 7 else 'Single', r['Index'], r['Level']
            diff = DIFF[lv - 1] if 1 <= lv <= 4 else f'Level {lv}'
            if idx < 70000: continue  # the original raid from before the rework: no longer in the game
            label, order = f'{mode} · {diff}', (0 if mode == 'Multi' else 1, lv)
            raid = 'Dark Lord Kasel & Fallen Frey' if c[0] in KASEL_FREY else nm
            if len(cs) > 1 or raid != nm: label += f' · {nm}'
            add('Challenge Raid', raid, label, c, order=order)
        elif r['Type'] == 18:
            add('Punishment Raid', nm, 'Raid', c)  # RaidType PunishmentRaid
        elif r['Type'] == 19:
            add('Karma Raid', nm, 'Raid', c)  # RaidType KarmaRaid
        else:
            add('Other Raid', nm, 'Raid', c)

# Shakmeh
for s in load('ShakmehBossTable.json'):
    nm = 'Devourer Shakmeh' if s['DungeonIndex'] == 10 else 'Otherworldly Darkness Shakmeh'
    for c in wave_bosses(s['ChapterIndex'], s['DungeonIndex']): add('Shakmeh', nm, 'Shakmeh', c)

# Guild raids (Conquest): the boss of each chapter, stages 1-5
for g in sorted(load('GuildRaidDungeonTable.json'), key=lambda g: (g['ChapterIndex'], g['Step'])):
    cs = list(wave_bosses(g['ChapterIndex'], g['DungeonIndex']))
    for c in cs:
        nm = {6002: 'Xakios', 6003: 'Nordik', 6004: 'Nubis', 6005: 'Maviel', 6006: 'Gushak', 6007: 'Tyrfas', 6008: 'Lakreil', 6009: 'Manticore'}.get(g['ChapterIndex'], cname(c[0]))
        add('Guild Raid', nm, f"Step {g['Step']}", c)

out = []
for g in groups.values():
    g.pop('_seen')
    for e in g['effects']: e.pop('def', None); e.pop('mod', None)
    uniq, vs = set(), []
    for v in g['variants']:
        k = (v['label'], v['level'], v['pdef'], v['mdef'])
        if k not in uniq: uniq.add(k); vs.append(v)
    g['variants'] = sorted(vs, key=lambda v: (v.get('_order', ()), v['level'], v['label']))
    for v in g['variants']: v.pop('_order', None)
    out.append(g)
ORDER = ['World Boss', 'Raid', 'Challenge Raid', 'Shakmeh', 'Dragon Raid', 'Guild Raid', 'Guild Conquest', 'Field Raid', 'Punishment Raid', 'Karma Raid', 'Other Raid']
out.sort(key=lambda g: (ORDER.index(g['group']), g['name']))
data = {'source': LABEL, 'bosses': out}
OUT.write_text('window.KR_BOSSES=' + json.dumps(data, separators=(',', ':'), ensure_ascii=True) + ';\n', encoding='utf-8')
print(len(out), 'bosses,', sum(len(g['variants']) for g in out), 'variants,', OUT.stat().st_size, 'bytes')
for g in out: print(f"  {g['group']:15} {g['name']:32} {len(g['variants']):2} variants  e.g. {g['variants'][-1]['label']} Lv{g['variants'][-1]['level']} P.DEF {g['variants'][-1]['pdef']:,} M.DEF {g['variants'][-1]['mdef']:,}  effects {len(g['effects'])}")
