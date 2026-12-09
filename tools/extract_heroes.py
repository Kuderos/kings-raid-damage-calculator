"""Build heroes.js for the calculator from faber's decoded King's Raid tables.
Usage: python -I extract_heroes.py <krtd folder> <out.js> [--text <hero text dir>] [--scaling <formula-scaling.json>] [--label <data version>]
  --text     faber's kingsraid-data heroes folder for the same version (table-data/sprk/en/heroes): rendered skill text,
             used for names, descriptions and hit counts (the raw tables leave hit counts as {n} placeholders).
  --scaling  faber's kingsraid-data formula-scaling.json: that version's level-scaling tables (SPRK changed type 5).
  --label    data version shown on the page, e.g. "SPRK, data of 2026-12-04".
Damage value in game (OperationData.GetOperationValue + GetOperationLevelValue):
  value[i] + floor(floor(F * LevelFactor(type, skillLevel) / 1000) * StarFactor(hero, star, transcend) / 1000)
where ValueFactor = [type0, F0, type1, F1, ...] per value index.
"""
import sys, json, re, os
from pathlib import Path

import argparse
ap = argparse.ArgumentParser()
ap.add_argument('krtd'); ap.add_argument('out'); ap.add_argument('--text'); ap.add_argument('--scaling'); ap.add_argument('--label', default='')
A = ap.parse_args()
KR = Path(A.krtd); OUT = Path(A.out)
sys.path.insert(0, str(KR))
import hero_tabledata as H  # reviewed: reads decoded tables only

rb = H.HeroTableDataRebuilder(KR / 'output')
TJ = KR / 'output' / 'TableJit'
load = lambda n: json.load(open(TJ / n, encoding='utf-8'))
sv = rb._resolve_string_pool_value
hero_name = lambda i: rb.localization.get(f'CREATURE_NAME_{i}', '')

DMG = {10: 'any', 12: 'phys', 14: 'magic', 16: 'state', 17: 'crit'}
DOT = {21: 'any', 22: 'phys', 23: 'magic'}  # Get*DotR: ratio per tick (permille of ATK); ByMaxHp/ByTargetHp DoTs are not ATK-based, skipped
BOOK_OP = 194  # ModSkillPowerR: [skillIndex, ?, permille]

star = {}
for r in load('CreatureStarGradeStatTable.json'):
    star.setdefault(r['CreatureIndex'], {})[(r['Star'], r['Transcended'])] = r['LevelStatFactor']
lvl = load('SkillLevelFactorTable.json')

def num(x):
    try: return float(x)
    except (TypeError, ValueError): return None

def ops(skill):
    out = []
    for n in range(1, 60):
        op = rb.operation_data.get(f'{skill}_{n}')
        if op: out.append(op)
    return out

used_types = set()
# Damage flags sit in Value[2] as one 'A|B|C' string; the tables spell it both IgnoreDefence and IgnoreDefense.
ignores_def = lambda vals: any(f in ('IgnoreDefence', 'IgnoreDefense') for v in vals[2:3] if isinstance(v, str) for f in v.split('|'))
def damage_ops(skill):
    res = []
    for op in ops(skill):
        if op['Type'] not in DMG: continue
        vals = [sv(v) for v in (op.get('Value') or [])]
        ratio, flat = num(vals[0] if vals else None), num(vals[1] if len(vals) > 1 else None)
        if ratio is None: continue
        # State damage (Type 16): Value = [ratio, flat, flags, stack source, ratio per stack]. The game text writes it
        # ((ratio + perStack * Stacks) / 10)% of ATK; the source is a state name or a skill index (own stacks).
        ps = num(vals[4]) if op['Type'] == 16 and len(vals) > 4 else None
        if not ratio and not flat and not ps: continue  # not ATK-based (% of max HP...): nothing to compute
        vf = op.get('ValueFactor') or []
        fac = lambda i: [vf[2 * i], vf[2 * i + 1]] if len(vf) > 2 * i + 1 and vf[2 * i + 1] else None
        rf, ff = fac(0), fac(1)
        for f in (rf, ff):
            if f and f[0] != 9999: used_types.add(f[0])
        d = {'skill': skill, 'op': op['OperationNo'], 'kind': DMG[op['Type']], 'r': ratio, 'rf': rf, 'f': flat or 0, 'ff': ff}
        if ignores_def(vals): d['ign'] = 1   # the hit skips DEF (damage flag in the operation's values)
        if op.get('ConditionType'): d['cond'] = 1      # only fires while a condition holds (marks, HP, enemy count...)
        if 7 in (op.get('Flags') or []): d['off'] = 1   # OperationFlag.Disabled: off until a perk/UT switches it on
        if ps:
            d['ps'] = ps; src = str(vals[3])
            d['st'] = 'self' if src == str(skill) else src   # self: each hit of this part adds a stack (Laudia's blades)
            if not ratio and not flat: d['_late'] = 1         # new in this build: listed last so saved part numbers hold
        res.append(d)
    return res

def dot_ops(skill):
    """Damage over time: ratio per tick, ticks = duration / tick time (permanent auras: ticks unknown, 'perm')."""
    res = []
    for op in ops(skill):
        if op['Type'] not in DOT: continue
        vals = [sv(v) for v in (op.get('Value') or [])]
        ratio, flat = num(vals[0] if vals else None), num(vals[1] if len(vals) > 1 else None)
        if not ratio: continue
        dur, tick = op.get('DurationMs') or 0, op.get('TickTimeMs') or 0
        d = {'skill': skill, 'op': op['OperationNo'], 'kind': DOT[op['Type']], 'r': ratio, 'rf': None, 'f': flat or 0, 'ff': None, 'dot': 1, 'tickMs': tick}
        if tick and 0 < dur < 999999: d['n'] = d['ticks'] = dur // tick
        else: d['perm'] = 1; d['n'] = 1
        if ignores_def(vals): d['ign'] = 1
        if op.get('ConditionType'): d['cond'] = 1
        if 7 in (op.get('Flags') or []): d['off'] = 1
        twin = next((x for x in res if (x['r'], x['f'], x.get('n'), x['kind'], x.get('ign')) == (d['r'], d['f'], d.get('n'), d['kind'], d.get('ign'))), None)
        if twin: twin.setdefault('same', []).append(d['op'])  # an identical copy (e.g. one for bosses): perks aimed at it count too
        else: res.append(d)
    return res

BOOK_AUDIT = [] if os.environ.get('KR_BOOK_AUDIT') else None

def books(tiers, skill):
    out = []
    for b in tiers or []:
        # one entry per operation it boosts ([skill, op, permille]); copies of the same effect each get one, so take the largest, not the sum
        v = max([num(sv(op['Value'][2])) or 0 for op in ops(b)
                 if op['Type'] == BOOK_OP and op.get('Value') and len(op['Value']) > 2 and num(sv(op['Value'][0])) == skill] or [0])
        out.append(v / 1000)
    return out

hero_files = {p.stem: json.load(open(p, encoding='utf-8')) for p in (KR / 'output' / 'heroes').glob('*.json')}
text_files = {p.stem: json.load(open(p, encoding='utf-8')) for p in Path(A.text).glob('*.json')} if A.text else {}
TAGS = re.compile(r'\[[0-9a-fA-F]{6}\]|\[-\]')

# The flat must start a term ("(156 + 156 * ..."), not end one ("P.DEF / 1000 + 169 * ..." is Clause's DEF-based damage).
FORMULA = re.compile(r'(?<![\d.])(?<![*/] )(\d+(?:\.\d+)?) \+ (\d+(?:\.\d+)?) \* Level Scaling\(Skill Level\) \* Awakening Coefficient \+ (\d+(?:\.\d+)?)% of (?:P\.|M\.)?(?:ATK|P\.ATK|M\.ATK)')
RECON = {'same': 0, 'fromText': 0, 'variant': 0, 'sidePart': 0, 'flagged': 0}

def reconcile(dmg, desc):
    """SPRK's public tables stop at 2026-11-27; faber's SPRK text carries later rebalances. For each damage part:
    the text has the same flat/F/ratio -> keep; the only unmatched text formula and the only unmatched value group -> take
    the text's numbers and mark 'fromText'; anything else -> keep the table value and record the text in 'textSays'."""
    found = [(m, (float(m.group(1)), float(m.group(2)), float(m.group(3)))) for m in FORMULA.finditer(desc)]
    text = list(dict.fromkeys(t for _, t in found))
    if not text: return
    # Per-part hit count: "3 * (formula)" before it, or "(formula) * 10" after it.
    mult = {}
    for m, t in found:
        b = re.search(r'(?<![\d.])(\d+) \* \($', desc[:m.start()]); a = re.match(r'\)\s*\*\s*(\d+)(?![\d.%])', desc[m.end():])
        if b or a: mult.setdefault(t, int((b or a).group(1)))
    key = lambda o: (float(o['f']), float(o['ff'][1]) if o['ff'] else 0.0, round(o['r'] / 10, 1))
    parts = [o for o in dmg if o['r']]
    unmatched = [o for o in parts if key(o) not in text]
    RECON['same'] += len(parts) - len(unmatched)
    left = [t for t in text if t not in {key(o) for o in parts}]
    groups = list(dict.fromkeys(key(o) for o in unmatched))
    for o in unmatched:
        if len(groups) == 1 and len(left) == 1:
            fl, F, r = left[0]
            o.update({'r': round(r * 10), 'f': fl, 'fromText': 1}); o['ff'] = [o['ff'][0] if o['ff'] else 5, F] if F else None
            RECON['fromText'] += 1
        elif any(t[2] and abs(o['r'] / 10 / t[2] - round(o['r'] / 10 / t[2])) < .01 and round(o['r'] / 10 / t[2]) >= 2 for t in text):
            o['variant'] = 1; RECON['variant'] += 1  # 2x/3x a text formula: a doubled/tripled version (May's 10% double, Ezekiel's Fury)
        elif not o['f'] and not o['ff']:
            o['sidePart'] = 1; RECON['sidePart'] += 1  # plain % of ATK, no flat: a summon/enhanced attack the text gives no formula for
        else:
            o['textSays'] = ', '.join(f'{r:g}% + {fl:g} (F {F:g})' for fl, F, r in text); RECON['flagged'] += 1
    for o in parts:  # a formula with no multiplier lands once only when another formula has one; else the skill's count applies
        k = key(o)
        if k in mult: o['n'] = mult[k]
        elif k in text and mult: o['n'] = 1   # another formula carries the multiplier, so this one lands once

HIT_VERB = r'(?:attack|hit|strike|shoot|fire|slash|stab|deal|launch|throw|swing|smash|bombard|summon)'

def hit_count(desc):
    """Hits from the skill's first sentence of damage text, never from stack wording ("stacks up to 5 times").
    Tried in order: 'over 10 times', a '3 * (...)' or '(...) * 10' total, or an attack verb followed by 'N times'.
    None when the text gives no number (a single hit, or a count the text doesn't state)."""
    first = re.split(r'(?<=\.)\s', desc, 1)[0]
    for text in (first, desc):
        for pat in (r'over (\d+) (?:times|hits|attacks)', r'(?<![\d.])(\d+) \* \(\d+(?:\.\d+)? \+ \d+(?:\.\d+)? \* Level', r'\)\s*\*\s*(\d+)(?![\d.%])',
                    HIT_VERB + r'\w*[^.]{0,60}?(?<!up to )(?<!max )(\d+) times'):
            m = re.search(pat, text, re.I)
            if m and int(m.group(1)) > 0: return int(m.group(1))
    return None
sys.path.insert(0, str(Path(__file__).resolve().parent)); from hero_mods import Mods  # our own module, next to this file
_ops_src = open(KR / 'dlls/Assembly-CSharp/Assembly-CSharp/NShared/OperationType.cs', encoding='utf-8-sig').read()
OPN, _n = {}, -1
for _l in _ops_src[_ops_src.index('enum OperationType'):].splitlines()[2:]:
    _m = re.match(r'\s*([A-Za-z_]\w*)\s*(?:=\s*(\d+))?\s*,?\s*$', _l)
    if _m: _n = int(_m.group(2)) if _m.group(2) else _n + 1; OPN[_n] = _m.group(1)
    if _l.strip() == '}': break
_st = load('SkillTable.json'); MODS = Mods(rb, OPN, _st if isinstance(_st, list) else list(_st.values()))
shared = {}
if A.text:
    for cl in (json.load(open(Path(A.text).parent / 'shared.json', encoding='utf-8')).get('classes') or {}).values():
        for tier in (cl.get('perks') or {}).values(): shared.update(tier)
STACK = re.compile(r'by (\d+(?:\.\d+)?)% (?:per|for) (?:every |each )?(?:stack|charge) of \[([^\]]+)\]', re.I)
MAXST = re.compile(r'(?:stack(?:ed|s)?|charge[sd]?) up to (?:a )?max(?:imum)?(?: of)? (\d+)', re.I)

ICON_NAME = {'Amplified Gunpower': 'Amplified Gunpowder'}  # faber's icon file names, where the game's spelling differs
PERKINFO = {}  # T1/T2 perks are shared by class: text and icon once, heroes list names
def hero_board(c, tf, cls):
    """Every perk as the game's perk screen shows it (T1, T2, T3 per skill, T5): name/text and faber's icon path."""
    loc = lambda s: TAGS.sub('', rb.localization.get(f'SKILL_DESC_{s}', ''))
    perks, b = (tf.get('perks') or {}), {}
    for k in (1, 2):
        row = []
        for s in c.get(f'TranscendSkill{k}') or []:
            nm = rb.localization.get(f'SKILL_NAME_{s}', '') or f'T{k} perk'
            PERKINFO.setdefault(nm, {'text': shared.get(nm) or loc(s),
                                     'icon': f'perks/t1/{nm}.png' if k == 1 else f'perks/t2/{cls.lower()}/{ICON_NAME.get(nm, nm)}.png'})
            row.append(nm)
        if row: b[f't{k}'] = row
    t3 = {}
    for i, s in enumerate(c.get('TranscendSkill3') or []):
        slot, side = i // 2 + 1, ('light', 'dark')[i % 2]
        pk = ((perks.get('t3') or {}).get(str(slot)) or {}).get(side) or {}
        t3.setdefault(str(slot), {})[side[0]] = {'text': pk.get('effect') or loc(s), 'icon': pk.get('thumbnail', '')}
    if t3: b['t3'] = t3
    t5 = {}
    for i, s in enumerate(c.get('TranscendSkill5') or []):
        side = ('light', 'dark')[i]; pk = (perks.get('t5') or {}).get(side) or {}
        t5[side[0]] = {'text': pk.get('effect') or loc(s), 'icon': pk.get('thumbnail', '')}
    if t5: b['t5'] = t5
    return b

# Stacking effects, checked one by one against the skill text (2026-12-09). Key: a passive's skill id, or 'uw'/'utN'.
# stk = {effect kind: stack cap}; only those kinds multiply with the stack count, the mod's other effects count once.
# by = gear that changes the cap: set = the new cap (a list = by the gear's star, 0★..5★), add = extra stacks.
# vs = star values the tables lack (from the item's text); vsFrom = the gear whose star picks them (Reina, Rehartna UT4:
# SetSkill on the S4 part in the client tables). The Lilia UT3 cap of 30 is from the user (not in the text).
_V = [0.02, 0.024, 0.029, 0.035, 0.042, 0.05]
STACKS = {
    'Laudia': {5840: {'stk': {'pen': 10}, 'by': [{'src': 'uw', 'set': [14, 15, 16, 17, 18, 20]}]}},
    'Lilia': {'ut3': {'stk': {'cdmg': 30}, 'vs': {'cdmg': _V}, 'one': ['cdmg']}},
    'Gau': {540: {'stk': {'atkFlat': 20, 'nonHero': 20}, 'by': [{'src': 'ut4', 'set': 30}]}},
    'Selene': {1020: {'stk': {'atkFlat': 3}}},
    'Reina': {1840: {'stk': {'atkFlat': 8, 'cdmg': 8}, 'by': [{'src': 'ut4', 'add': 2}], 'vs': {'cdmg': _V}, 'vsFrom': 'ut4'}, 'uw': {'stk': {'cdmg': 5}}},
    'Aisha': {2634: {'stk': {'defDown': 10}}, 2648: {'stk': {'cdmg': 10}}},
    'Theo': {4014: {'stk': {'cdmg': 30}}},
    'Lavril': {5434: {'stk': {'mweak': 10}, 'by': [{'src': 'ut3', 'add': 2}]}},
    'Seria': {5540: {'stk': {'cdmg': 15, 'nonHero': 15}}, 5545: {'stk': {'cdmg': 15, 'nonHero': 15}}},
    'Erze': {5640: {'stk': {'atkFlat': 25, 'nonHero': 25}}},
    'Isolet': {8225: {'stk': {'atk': 15}}},
    'Talisha': {9940: {'stk': {'atkFlat': 60, 'nonHero': 60}}},
    # Hanus: S1/S3 use (9751), S2 use with UT2 (9752) and T3 S4 dark (every 10 s) all add to ONE counter
    # (states Hanus_AttackPower / Hanus_PiercePower), capped at 15: one row, the other sources only fill it faster
    'Hanus': {9751: {'stk': {'atk': 15, 'pen': 15}, 'label': 'S4 Ammo stacks (from S1/S3, S2 with UT2, T3 S4 dark)'},
              9752: {'drop': 1}, 't3s4d': {'strip': ['atk', 'pen']},
              # UW: Crit DMG counts once; only the missile's boss DMG stacks (12), 1-2.5% by star. 9746 is that missile,
              # already on the UW row. UT2: ATK 1.6-4% by star a stack, 50 stacks (its two value ops counted both).
              9746: {'drop': 1}, 'uw': {'stk': {'boss': 12}, 'vs': {'boss': [.01, .012, .014, .017, .021, .025]}},
              'ut2': {'stk': {'atk': 50}, 'fx': [{'k': 'atk', 'who': 'self', 'v': .04, 'at': '9720:7', 'vs': [.016, .02, .024, .028, .034, .04]}]}},
    'May': {9014: {'stk': {'atkFlat': 8, 'pen': 8, 'nonHero': 10}}, 9015: {'stk': {'atkFlat': 8}}},
    'Valance': {k: {'stk': {'weak': 7}} for k in [*range(11134, 11140), *range(11155, 11159)]},
    'Esker': {6940: {'stk': {'atkFlat': 13, 'nonHero': 13}}, 6939: {'stk': {'sp': 10}}},
    'Artemia': {k: {'stk': {'atkFlat': 10, 'nonHero': 10}} for k in (6440, 6444, 6445, 6446)},
    'Bernheim': {7840: {'stk': {'atkFlat': 50}}},
    'Yuria': {4744: {'stk': {'mweak': 15}, 'by': [{'src': 'ut4', 'add': 10}]}},
    'Epis': {920: {'stk': {'atkFlat': 100}}, 'uw': {'stk': {'atk': 5}}},
    'Nia': {k: {'stk': {'atkFlat': 5}} for k in (6819, 6829, 6839, 6840, 6845)},
    'Scarlet': {6245: {'stk': {'pweak': 10}}},
    'Shakmeh': {8024: {'stk': {'pweak': 5}, 'by': [{'src': 'ut2', 'set': [6, 7, 8, 9, 10, 12]}]}},
    'Gremory': {8634: {'stk': {'mweak': 10}}},
    'Lewisia': {3240: {'stk': {'atk': 0}, 'by': [{'src': 'ut4', 'set': [10, 12, 14, 17, 20, 25]}]}},
    'Jane': {2524: {'stk': {'atk': 8, 'cdmg': 8}}, 'ut2': {'stk': {'atk': 8, 'cdmg': 8}, 'vs': {'cdmg': [.1, .12, .14, .17, .21, .25]}}},
    'Nyx': {'ut2': {'stk': {'cdmg': 5}, 'vs': {'cdmg': [.1, .12, .14, .17, .21, .25]}}},
    'Gladi': {'uw': {'stk': {'cdmg': 10}, 'vs': {'cdmg': [.2, .24, .29, .35, .42, .5]}}},
    'Baudouin': {'uw': {'stk': {'atk': 7}, 'vs': {'atk': _V}}},
    'Kara': {'uw': {'stk': {'atk': 40}, 'by': [{'src': 'uw', 'set': [15, 20, 25, 30, 35, 40]}]},
             'ut3': {'stk': {'defDown': 50}, 'by': [{'src': 'ut3', 'set': [20, 24, 29, 35, 42, 50]}]}},
    'Zafir': {4610: {'stk': {'cdmg': 18}}},
    'Naila': {2124: {'stk': {'cdmg': 10}}},
    'Glenwys': {'uw': {'stk': {'atk': 4, 'cdmg': 4}, 'dbl': 1, 'vs': {'atk': [.01, .012, .014, .017, .02, .025], 'cdmg': [.02, .024, .028, .034, .042, .05]}}, 8710: {'stk': {'pweak': 7}}},
    # Phillop: S4 lowers P.DEF by a flat amount, 5 stacks. Skill 645 is his UW's Dragon Rage (ATK +0.8-2% by star, 100
    # stacks), already on the UW row: the copy listed as an S4 passive is dropped so it can't count twice.
    'Phillop': {640: {'stk': {'defFlat': 5}}, 645: {'drop': 1}, 'uw': {'stk': {'atk': 100}, 'vs': {'atk': [.008, .01, .012, .014, .017, .02]}}},
    # Hilda: skill 8146 is her UW's ATK (already on the UW row, 20-50% by star) and 8150 is her T3 S4 dark's normal-attack
    # boost (already on that perk's row): the copies listed as S4 passives are dropped so they can't count twice.
    'Hilda': {8146: {'drop': 1}, 8150: {'drop': 1}, 'uw': {'vs': {'atk': [.2, .24, .29, .35, .42, .5]}},
              8144: {'vs': {'atk': [.2, .24, .29, .35, .42, .5]}, 'vsFrom': 'ut4'}},  # [Void Frenzy] ATK, switched on by UT4
    'Rehartna': {4840: {'stk': {'boss': 3, 'cdmg': 3}, 'by': [{'src': 'ut4', 'set': 6}], 'vs': {'boss': [.03, .036, .043, .052, .062, .075]}, 'vsFrom': 'ut4'}},
}

# Active-skill ops that stack a buff or mark, not listed with the passives: skill id -> op numbers (None = all).
# Zafir S1 Crit DMG per use; Naila S2 [Wind Reading] Crit DMG on dodge (passive 2124); Glenwys S1 P.DMG taken.
SKILL_BUFFS = {4610: [3], 2124: None, 8710: [2]}

def apply_stacks(name, mods, tf):
    # gear that only raises a cap has no damage effect of its own, so it isn't listed yet: add it, to set its star
    for rule in (STACKS.get(name) or {}).values():
        for b in rule.get('by', []):
            if not any(m['src'] == b['src'] for m in mods):
                info = (tf.get('uw') if b['src'] == 'uw' else (tf.get('uts') or {}).get(b['src'][2:])) or {}
                desc = re.sub(r'\[[0-9a-fA-F]{6}\]|\[-\]', '', info.get('description', ''))
                mods.append({'src': b['src'], 'fx': [], 'label': f"{b['src'].upper()} {info.get('name', '')}: {desc}", 'raisesCap': 1})
    # 'disable' (a skill switching another passive off): a skill switching itself off after it fires means nothing for one
    # hit, and an 'on' that only switches something off has no value; a passive row left with nothing else is dropped
    own = lambda e: int(e['at'].split(':')[0])
    for m in mods:
        mine = re.search(r'\(skill (\d+)\)$', m['label'])
        m['fx'] = [e for e in m['fx'] if not (e['k'] == 'disable' and (e['skill'] == own(e) or mine and e['skill'] == int(mine.group(1))))
                   and not (e['k'] == 'on' and e.get('gives') and all(g['k'] == 'disable' for g in e['gives']))]
    # keep a switch-off only if another row counts something from that skill; drop rows left empty
    for m in mods:
        m['fx'] = [e for e in m['fx'] if e['k'] != 'disable'
                   or any(own(x) == e['skill'] for o in mods if o is not m for x in o['fx'] if x['k'] != 'disable')]
    mods[:] = [m for m in mods if m.get('raisesCap') or (m['fx'] and any(e['k'] != 'disable' for e in m['fx'])) or m['src'] != 'passive' and m['fx']]
    for key, rule in (STACKS.get(name) or {}).items():
        hit = [m for m in mods if (m['src'] == key if isinstance(key, str) else m['src'] == 'passive' and m['label'].endswith(f'(skill {key})'))]
        assert hit, (name, key)
        for m in hit:
            if rule.get('label'): m['label'] = f"{rule['label']} (skill {key})"
            if rule.get('strip'): m['fx'] = [e for e in m['fx'] if e['k'] not in rule['strip']]
            if rule.get('fx'): m['fx'] = [dict(e) for e in rule['fx']]  # the effects, written out by hand
        if rule.get('drop'):
            mods[:] = [m for m in mods if m not in hit]; continue
        for m in hit:
            for k, vs in (rule.get('vs') or {}).items():
                for e in m['fx']:
                    if e['k'] == k:
                        e['vs'] = vs
                        if rule.get('vsFrom'): e['vsFrom'] = rule['vsFrom']  # a passive's value set by a UT's star
            for k in rule.get('one') or []:  # the same effect listed twice (two linked skills): keep one
                first = next(i for i, e in enumerate(m['fx']) if e['k'] == k)
                m['fx'] = [e for i, e in enumerate(m['fx']) if e['k'] != k or i == first]
            if 'stk' not in rule: continue  # a value fix only (Hilda UW by star)
            m['stk'] = dict(rule['stk'])
            if rule.get('by'): m['capBy'] = rule['by']
            if rule.get('dbl'): m['dblAtMax'] = 1  # 'all effects are doubled at max stack'
            caps = [*m['stk'].values()] + [b['add'] + max(m['stk'].values()) for b in rule.get('by', []) if 'add' in b] \
                + [max(b['set']) if isinstance(b['set'], list) else b['set'] for b in rule.get('by', []) if 'set' in b]
            m['max'] = max(caps)
    return mods

def hero_mods(idx, c, tf, skills):
    """Every damage-relevant modifier of one hero, with what it does in engine terms (see hero_mods.py)."""
    fam = {}
    for slot in range(1, 5):
        si = c.get(f'SkillIndex{slot}')
        if si: fam[si // 10] = slot
    sw = c.get('SoulWeaponBasicSkillIndex')
    slot_of = lambda s: fam.get(s // 10) or ('sw' if sw and s // 100 == sw // 100 else None)
    texts = {s['slot']: s['desc'] for s in skills}
    for k, sk in (tf.get('skills') or {}).items():  # skills with no damage parts (S4 passives) still describe stacks
        if str(k).isdigit(): texts.setdefault(int(k), TAGS.sub('', sk.get('description', '')))
    loc = lambda s: TAGS.sub('', rb.localization.get(f'SKILL_DESC_{s}', ''))
    perks = (tf.get('perks') or {})
    out = []

    dmg_parts = {(o['skill'], o['op']) for s in skills for o in s['ops']}
    def keep(e):  # a switched-on part matters only if it is a damage part or does something we model
        return e['k'] != 'on' or e.get('gives') or (e.get('skill'), e.get('part')) in dmg_parts

    def add(src, label, ids, group=None):
        per = [[e for e in MODS.effects(s, slot_of) if keep(e)] if s else [] for s in ids]
        base = per[-1]
        if not base: return
        if len(per) > 1 and len(per[0]) == len(base):  # UT/UW: keep each star's value
            for i, e in enumerate(base):
                vs = [p[i].get('v') if i < len(p) else None for p in per]
                if 'v' in e and len(set(vs)) > 1: e['vs'] = vs
        m = {'src': src, 'label': label, 'fx': base}
        if group: m['group'] = group
        mx = re.search(r'stack(?:ed|s)? up to (?:a )?max(?:imum)?(?: of)? (\d+)', label, re.I)  # 'increases DMG by 4% upon every use, up to max 5'
        if mx and src in ('uw', 'ut1', 'ut2', 'ut3', 'ut4'): m['max'] = int(mx.group(1)); m['stack'] = 1
        out.append(m)

    for k in (1, 2):
        for s in c.get(f'TranscendSkill{k}') or []:
            nm = rb.localization.get(f'SKILL_NAME_{s}', '') or f'T{k} perk'
            add(f't{k}', nm, [s])  # the perk board (hero_board) carries the text
    for i, s in enumerate(c.get('TranscendSkill3') or []):
        slot, side = i // 2 + 1, ('light', 'dark')[i % 2]
        add(f't3s{slot}{side[0]}', f'T3 S{slot} {side}', [s], group=f't3s{slot}')
    for i, s in enumerate(c.get('TranscendSkill5') or []):
        side = ('light', 'dark')[i]
        add(f't5{side[0]}', f'T5 {side}', [s], group='t5')
    for e in rb.equips_by_hero.get(idx, []):
        st = e.get('SubType')
        tag = 'uw' if st == 0 and e.get('IsOpenSoulWeapon') else (f'ut{st - 14}' if 15 <= st <= 18 else None)
        if not tag or any(m['src'] == tag for m in out): continue
        eo = rb.equip_option_table.get(str(e.get('FixedOptionIndex1', 0))) or {}
        ids = [eo.get(f'OptionValueMin{k}', 0) for k in range(6)]
        info = (tf.get('uw') if tag == 'uw' else (tf.get('uts') or {}).get(tag[2:])) or {}
        add(tag, f'{tag.upper()} {info.get("name", "")}: {info.get("description", "") or loc(ids[-1])}', ids)
    # passives and hidden skills (S4 and extra skills): label from the skill text they modify
    alltext = ' '.join(texts.values())
    sentences = re.split(r'(?<=[.!])\s+', alltext)
    for s in dict.fromkeys([c.get('SkillIndex4')] + (c.get('ExtraSkill') or [])):
        if not s: continue
        slot = slot_of(s)
        # a hidden skill of a slot deals that slot's own damage parts, already listed under the skill
        fx = [e for e in MODS.effects(s, slot_of) if keep(e) and not (e['k'] == 'extraHit' and slot)]
        if not fx: continue
        stack = None
        for e in fx:  # "by 15% per every stack of [Mana Charge]" next to the part it raises
            if e['k'] == 'sp' and e.get('slot') in texts:
                m = next((m for m in STACK.finditer(texts[e['slot']]) if abs(float(m.group(1)) - e['v'] * 100) < .05), None)
                if m: stack = m.group(2); break
        if not stack:  # "Each [Mana Charge] stack increases ... by 2% and ATK by 10%"
            vals = {f"{e['v'] * 100:g}%" for e in fx if isinstance(e.get('v'), float) and not e.get('off') and e['k'] in ('atk', 'amp', 'cdmg', 'pen', 'nonHero', 'boss')}
            for sen in sentences:
                m = re.search(r'\[([^\]]+)\] stack', sen)
                if m and vals and all(v in sen for v in vals): stack = m.group(1); break
        mod = {'src': 'passive', 'fx': fx}
        if stack:
            mod['stack'] = stack
            mx = re.search(r'\[' + re.escape(stack) + r'\][^.]*?up to (?:a )?max(?:imum)?(?: of)? (\d+)', alltext, re.I)
            if mx: mod['max'] = int(mx.group(1))
        mod['label'] = (f'[{stack}] per stack' if stack else f'S{slot} passive effect' if slot else 'Hidden effect') + f' (skill {s})'
        out.append(mod)
    # stacking buffs and marks that an active skill applies itself, found in the client tables (see STACKS)
    for s, wanted in SKILL_BUFFS.items():
        if not slot_of(s) or any(m['label'].endswith(f'(skill {s})') for m in out): continue
        fx = [e for e in MODS.effects(s, slot_of) if keep(e) and e['k'] != 'extraHit' and (wanted is None or int(e['at'].split(':')[1]) in wanted)]
        if fx: out.append({'src': 'passive', 'fx': fx, 'label': f'S{slot_of(s)} skill effect (skill {s})'})
    return out

heroes = []
for idx, c in sorted(rb.creatures_by_index.items()):
    if idx >= 1000 or not c.get('SkillIndex1'): continue
    name = hero_name(idx)
    if not name or name not in hero_files: continue
    hj = hero_files[name]
    sf = star.get(idx, {})
    stars = [max(v for (s, t), v in sf.items() if s == k) if any(s == k for (s, t) in sf) else 1000 for k in range(1, 6)]
    skills = []
    for slot in range(1, 5):
        si = c.get(f'SkillIndex{slot}')
        if not si: continue
        family = [si] + [x for x in (c.get('ExtraSkill') or []) + sum([c.get(f'LinkedSkillIndex{k}') or [] for k in range(1, 6)], [])
                         if x // 10 == si // 10 and x != si]
        dmg = [d for s in dict.fromkeys(family) for d in damage_ops(s)]
        dots = [d for s in dict.fromkeys(family) for d in dot_ops(s)]
        if not dmg and not dots: continue
        sk = (text_files.get(name) or {}).get('skills', {}).get(str(slot)) or hj.get('skills', {}).get(str(slot), {})
        desc = TAGS.sub('', sk.get('description', ''))
        hits = hit_count(desc)
        if text_files: reconcile(dmg, desc)
        # A plain hit worth exactly a stacking part's per-stack ratio is the skill text's "{3}" number, not a hit (Laudia S3).
        per = {o['ps'] for o in dmg if o.get('ps')}
        dmg = [o for o in dmg if not (o['kind'] != 'state' and not o['f'] and not o['ff'] and o['r'] in per and not o.get('ps'))]
        late = [o for o in dmg if o.pop('_late', None)]
        dmg = [o for o in dmg if o not in late] + dots + late  # after the direct parts, so saved part indices keep pointing at the same parts
        bk = books(c.get(f'SkillExtend{slot}'), si)
        # Books per part: each book entry is [skill, part, permille]; part 0 = every part of that skill. A part gets the
        # largest matching entry in each tier (copies of one effect), and the cumulative total like the skill's list.
        tiers = [[(int(num(sv(op['Value'][0])) or 0), int(num(sv(op['Value'][1])) or 0), num(sv(op['Value'][2])) or 0)
                  for op in ops(b) if op['Type'] == BOOK_OP and op.get('Value') and len(op['Value']) > 2]
                 for b in c.get(f'SkillExtend{slot}') or []]
        for o in dmg:
            mine = lambda sk, part: sk == o['skill'] and (part == 0 or part == o['op'] or part in (o.get('same') or []))
            per = [max([v for sk, part, v in t if mine(sk, part)] or [0]) / 1000 for t in tiers]
            o['bk'] = [round(sum(per[:i + 1]), 4) for i in range(len(per))]
        if BOOK_AUDIT is not None:
            tiers = []
            for b in c.get(f'SkillExtend{slot}') or []:
                tiers.append([(int(num(sv(op['Value'][0])) or 0), int(num(sv(op['Value'][1])) or 0), num(sv(op['Value'][2])) or 0)
                              for op in ops(b) if op['Type'] == BOOK_OP and op.get('Value') and len(op['Value']) > 2])
            BOOK_AUDIT.append({'hero': name, 'slot': slot, 'si': si, 'family': list(dict.fromkeys(family)), 'tiers': tiers,
                               'parts': [[o['skill'], o['op'], o['kind'], o.get('dot', 0)] for o in dmg]})
        skills.append({'slot': slot, 'name': sk.get('name', f'S{slot}'), 'hits': hits or 1, **({'hitsUnknown': 1} if not hits and 'times' in desc else {}),
                       'books': [round(sum(bk[:i + 1]), 4) for i in range(len(bk))], 'ops': dmg, 'desc': desc[:600]})
    if skills:
        cls = rb.get_hero_class_name(c.get('TagType', 0))
        heroes.append({'id': idx, 'name': name, 'class': cls, 'stars': stars, 'skills': skills,
                       'mods': apply_stacks(name, hero_mods(idx, c, text_files.get(name) or hj, skills), text_files.get(name) or hj),
                       'perks': hero_board(c, text_files.get(name) or hj, cls)})

factors = {str(t): [0] + [r.get(f'Factor{t}', 0) for r in sorted(lvl, key=lambda r: r['Level'])] for t in sorted(used_types)}
if A.scaling:  # that version's own level scaling (multipliers; ×1000 to match the table's permille)
    sc = json.load(open(A.scaling, encoding='utf-8'))['level_scaling']
    factors = {str(t): [0] + [round(sc[str(t)][str(L)] * 1000) for L in range(1, 201)] for t in sorted(used_types)}
data = {'source': 'faberuser/kingsraid-table-data decoder' + (', SPRK tables (faberuser/sprk) and text (faberuser/kingsraid-data)' if A.text else ''),
        'version': A.label, 'factors': factors, 'perkInfo': PERKINFO, 'heroes': heroes}
OUT.write_text('window.KR_HEROES=' + json.dumps(data, separators=(',', ':'), ensure_ascii=True) + ';\n', encoding='utf-8')
print(RECON)
if BOOK_AUDIT is not None: json.dump(BOOK_AUDIT, open(os.environ['KR_BOOK_AUDIT'], 'w'))
print(end=''); print(f'{len(heroes)} heroes, {sum(len(h["skills"]) for h in heroes)} damage skills, factor types {sorted(used_types)}, {OUT.stat().st_size} bytes')
