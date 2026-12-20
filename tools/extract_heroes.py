"""Build heroes.js for the calculator from faber's decoded King's Raid tables.
Usage: python -I extract_heroes.py <krtd folder> <out.js> [--text <hero text dir>] [--scaling <formula-scaling.json>] [--label <data version>]
  --text     faber's kingsraid-data heroes folder for the same version (table-data/sprk/en/heroes): rendered skill text,
             used for names, descriptions and hit counts (the raw tables leave hit counts as {n} placeholders).
  --scaling  faber's kingsraid-data formula-scaling.json: that version's level-scaling tables (SPRK changed type 5).
  --label    data version shown on the page, e.g. "SPRK, data of 2026-12-04".
  --states   the client's raw TableJit/StateTable.jit: its string pool names each state, so a stacking part gets its
             state's MaxStack (the decoded StateTable.json has the caps but not the names).
Damage value in game (OperationData.GetOperationValue + GetOperationLevelValue):
  value[i] + floor(floor(F * LevelFactor(type, skillLevel) / 1000) * StarFactor(hero, star, transcend) / 1000)
where ValueFactor = [type0, F0, type1, F1, ...] per value index.
"""
import sys, json, re, os
from pathlib import Path

import argparse
ap = argparse.ArgumentParser()
ap.add_argument('krtd'); ap.add_argument('out'); ap.add_argument('--text'); ap.add_argument('--scaling'); ap.add_argument('--label', default='')
ap.add_argument('--order-from', help='an earlier heroes.js: modifier rows keep their positions from it')
ap.add_argument('--states', help="the client's raw StateTable.jit, for stack caps")
ap.add_argument('--changed-since', help='an older decoded client: a damage op whose values changed since then is newer than '
                'the SPRK text, so its table numbers stay and the text only gives the hit count')
A = ap.parse_args()
KR = Path(A.krtd); OUT = Path(A.out)
sys.path.insert(0, str(KR))
import hero_tabledata as H  # reviewed: reads decoded tables only

rb = H.HeroTableDataRebuilder(KR / 'output')
TJ = KR / 'output' / 'TableJit'
load = lambda n: json.load(open(TJ / n, encoding='utf-8'))
sv = rb._resolve_string_pool_value
# --changed-since: ops whose Value differs from the older build (string-pool entries resolved in each build's own pool)
CHANGED = set()
if A.changed_since:
    _od = Path(A.changed_since) / 'output' / 'TableJit'
    _oo, _op = (json.load(open(_od / n, encoding='utf-8')) for n in ('OperationData.json', 'StringPool.json'))
    _osv = lambda v: _op[v] if isinstance(v, int) and 0 <= v < len(_op) else v
    for _k, _o in rb.operation_data.items():
        _p = _oo.get(_k)
        if _p is None or [str(_osv(v)) for v in (_p.get('Value') or [])] != [str(sv(v)) for v in (_o.get('Value') or [])]: CHANGED.add(_k)
hero_name = lambda i: rb.localization.get(f'CREATURE_NAME_{i}', '')

DMG = {10: 'any', 12: 'phys', 14: 'magic', 16: 'state', 17: 'crit'}
DOT = {21: 'any', 22: 'phys', 23: 'magic'}  # Get*DotR: ratio per tick (permille of ATK); ByMaxHp/ByTargetHp DoTs are not ATK-based, skipped
BOOK_OP = 194  # ModSkillPowerR: [skillIndex, ?, permille]

star = {}
for r in load('CreatureStarGradeStatTable.json'):
    star.setdefault(r['CreatureIndex'], {})[(r['Star'], r['Transcended'])] = r['LevelStatFactor']
lvl = load('SkillLevelFactorTable.json')

def state_caps(jit):
    """State name -> MaxStack. The raw table ends in a MessagePack string pool ('' first); StateType is an index into it.
    Checked: Lorraine's 'Lpoison' 5 (text: max 5), the TM Galgoria ramp 'TechSet_50' 50, Laudia's S3 blades '5834' 30."""
    b = open(jit, 'rb').read(); N = len(b)
    def parse(o):
        out = []
        while o < N:
            t = b[o]
            if 0xa0 <= t <= 0xbf: l = t - 0xa0; o += 1
            elif t == 0xd9: l = b[o + 1]; o += 2
            elif t == 0xda: l = int.from_bytes(b[o + 1:o + 3], 'big'); o += 3
            else: return None
            if o + l > N: return None
            try: out.append(b[o:o + l].decode('utf-8'))
            except UnicodeDecodeError: return None
            o += l
        return out
    pool = None
    for o in range(N - 1, 0, -1):   # the longest run of strings that ends exactly at the end of the file
        if b[o] == 0xa0:
            p = parse(o)
            if p is not None and len(p) > 1000: pool = p
    caps = {}
    for r in load('StateTable.json'):
        i = r.get('StateType')
        if pool and isinstance(i, int) and i < len(pool): caps[pool[i]] = r.get('MaxStack')
    for k, v in (('Lpoison', 5), ('TechSet_50', 50), ('5834', 30)):
        assert caps.get(k) == v, f'state pool check failed: {k} {caps.get(k)} != {v}'
    return caps
STATE_CAP = state_caps(A.states) if A.states else {}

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
# Damage worth a share of the hero's own stat: $ByMaxHp(50) is 5% of Max HP, $ByPhysicalDefense(1000) 100% of P.DEF,
# $ByMagicalDefense(2000) 200% of M.DEF (per thousand; checked against Clause S2, Jane S4, Nicky S2, Ricardo T3 S1 text).
STAT_DMG = {'MaxHp': 'hp', 'PhysicalDefense': 'pdef', 'MagicalDefense': 'mdef', 'Defense': 'adef'}
# $ByDefense (only Neraxis's soul weapon) is read as fabeR's text writes it: 30 * (M.DEF + P.DEF) / 2, a plain
# multiplier of average DEF rather than per thousand (user's call, 2026-12-09; unverified in game).
def stat_term(v):
    m = re.fullmatch(r'\$By(MaxHp|PhysicalDefense|MagicalDefense|Defense)\((\d+)\)', str(v or ''))
    return (STAT_DMG[m.group(1)], int(m.group(2)) / (1 if m.group(1) == 'Defense' else 1000)) if m else None
STAT_HITS = {('Jane', 2546): 5}
# Parts left out of the default whole-skill total (conditional): Viska's S4 Soul-loss hit, listed once per S1 form
# (4314-4316) though one fires and only on a target with a Soul; Dimael S2's second hit on the ground area (1720:3),
# which the text doesn't describe (open question).
# Block hits that belong to another form of the skill: picked on their own, left out of the whole-skill total.
FORM_SKILLS = {('Kasel', 116), ('Kasel', 149)}
# Parts the tables gate on a condition that always holds: Erze S2's first hit needs 1 [Soaking Blood] stack, which S2 itself
# inflicts (the 2nd and 3rd hits need 3 and 6 stacks, and stay conditional)
ALWAYS_PARTS = {('Erze', 5627, 2)}
COND_PARTS = {('Viska', 4314, 4), ('Viska', 4315, 4), ('Viska', 4316, 4), ('Dimael', 1720, 3)}  # Jane S4 coffin: 5% of Max HP every sec for 5 sec
FIXED_DMG = {8: 'phys', 9: 'magic'}  # Get*Damage: one fixed amount, here only when it's a stat share
def damage_ops(skill):
    res = []
    for op in ops(skill):
        vals = [sv(v) for v in (op.get('Value') or [])]
        if op['Type'] in FIXED_DMG:
            st = stat_term(vals[0] if vals else None)
            if not st: continue
            ratio, flat = 0, 0
        elif op['Type'] not in DMG: continue
        else:
            # $ByTargetDistanceMm(x): x × (49,000,000 + distance²) / 49,000,000 (Luna S1/S2), read at point-blank range
            dist = [re.fullmatch(r'\$ByTargetDistanceMm\((\d+)\)', str(v or '')) for v in vals[:2]]
            ratio, flat = [num(dist[i].group(1)) if i < len(dist) and dist[i] else num(vals[i] if len(vals) > i else None) for i in (0, 1)]
            st = stat_term(vals[1] if len(vals) > 1 else None)
        if ratio is None: continue
        # State damage (Type 16): Value = [ratio, flat, flags, stack source, ratio per stack]. The game text writes it
        # ((ratio + perStack * Stacks) / 10)% of ATK; the source is a state name or a skill index (own stacks).
        ps = num(vals[4]) if op['Type'] == 16 and len(vals) > 4 else None
        if not ratio and not flat and not ps and not st: continue  # not ATK- or stat-based (% of target HP...)
        vf = op.get('ValueFactor') or []
        fac = lambda i: [vf[2 * i], vf[2 * i + 1]] if len(vf) > 2 * i + 1 and vf[2 * i + 1] else None
        rf, ff = fac(0), fac(1)
        for f in (rf, ff):
            if f and f[0] != 9999: used_types.add(f[0])
        d = {'skill': skill, 'op': op['OperationNo'], 'kind': FIXED_DMG.get(op['Type']) or DMG[op['Type']], 'r': ratio, 'rf': rf, 'f': flat or 0, 'ff': ff}
        if op['Type'] not in FIXED_DMG and any(dist): d['dist'] = 1  # grows with distance to the target: ×2 at 7 m
        if st:
            d['stat'], d['sr'] = st
            if not ratio and not ff: d['_late'] = 1  # new in this build: listed last so saved part numbers hold
        if any('NoCritical' in str(v).split('|') for v in vals[1:4]): d['nc'] = 1
        if ignores_def(vals): d['ign'] = 1   # the hit skips DEF (damage flag in the operation's values)
        if op.get('ConditionType') == 19:  # only against a race: 'Dragon', or '!Hero' (any non-Hero enemy, so every raid boss)
            d['race'] = ('!' if op.get('ConditionReverseCheck') else '') + '|'.join(str(sv(x)) for x in (op.get('ConditionValue') or []))
        elif op.get('ConditionType'): d['cond'] = 1    # only fires while a condition holds (marks, HP, enemy count...)
        if 7 in (op.get('Flags') or []): d['off'] = 1   # OperationFlag.Disabled: off until a perk/UT switches it on
        if ps:
            d['ps'] = ps; src = str(vals[3])
            d['st'] = 'self' if src == str(skill) else src   # self: each hit of this part adds a stack (Laudia's blades)
            if STATE_CAP.get(src): d['stCap'] = STATE_CAP[src]   # the state's MaxStack (StateTable)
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
# --changed-since: text the patch changed (the older client's own text vs this one's) replaces faber's, where faber's still
# reads like the older client's (gear, perks, soul weapon; skill texts carry faber's formulas, so they stay)
if A.changed_since and text_files:
    _tg = lambda x: re.sub(r'\[[0-9a-fA-F]{6}\]|\[-\]', '', str(x))
    def _patch_text(f, old, new, path=()):
        for k in set(old) & set(new) & set(f):
            if isinstance(f[k], dict) and isinstance(old[k], dict) and isinstance(new[k], dict): _patch_text(f[k], old[k], new[k], path + (k,))
            elif _tg(old[k]) == _tg(new[k]): continue
            elif _tg(f[k]) == _tg(old[k]) or path[:1] in (('uw',), ('uts',), ('sw',)): f[k] = new[k]  # gear text: the patch's wording wins
            else: print(f"text: {_n} {'.'.join(path + (k,))} changed in the client; faber's text (formulas) kept", file=sys.stderr)
    for _n, _f in text_files.items():
        _po, _pn = (Path(d) / 'output' / 'heroes' / f'{_n}.json' for d in (A.changed_since, A.krtd))
        if _po.exists() and _pn.exists(): _patch_text(_f, json.load(open(_po, encoding='utf-8')), json.load(open(_pn, encoding='utf-8')))
TAGS = re.compile(r'\[[0-9a-fA-F]{6}\]|\[-\]')

# The flat must start a term ("(156 + 156 * ..."), not end one ("P.DEF / 1000 + 169 * ..." is Clause's DEF-based damage).
FORMULA = re.compile(r'(?<![\d.])(?<![*/] )(\d+(?:\.\d+)?) \+ (\d+(?:\.\d+)?) \* Level Scaling\(Skill Level\) \* Awakening Coefficient \+ (\d+(?:\.\d+)?)% of (?:P\.|M\.)?(?:ATK|P\.ATK|M\.ATK)')
RECON = {'same': 0, 'fromText': 0, 'tableNewer': 0, 'variant': 0, 'sidePart': 0, 'flagged': 0}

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
    # Parts changed in the tables after the text was written (--changed-since): pair each value group with a text formula,
    # by size, when the counts match and every pair moved by about the same factor (a rebalance, not a new formula).
    pair = {}
    if unmatched and len(groups) == len(left) and all(f"{o['skill']}_{o['op']}" in CHANGED for o in unmatched):
        gs, ts = sorted(groups, key=lambda g: -g[2]), sorted(left, key=lambda t: -t[2])
        fac = [g[2] / t[2] for g, t in zip(gs, ts) if t[2]]
        if len(fac) == len(gs) and max(fac) / min(fac) < 1.1:
            m = dict(zip(gs, ts)); pair = {id(o): m[key(o)] for o in unmatched}
    for o in unmatched:
        if id(o) in pair:
            o['_tk'] = pair[id(o)]; o['tableNewer'] = 1; RECON['tableNewer'] += 1
            o['textSays'] = '{:g}% + {:g} (F {:g})'.format(pair[id(o)][2], pair[id(o)][0], pair[id(o)][1])
        elif len(groups) == 1 and len(left) == 1:
            fl, F, r = left[0]
            o.update({'r': round(r * 10), 'f': fl, 'fromText': 1}); o['ff'] = [o['ff'][0] if o['ff'] else 5, F] if F else None
            RECON['fromText'] += 1
        elif any(t[2] and abs(o['r'] / 10 / t[2] - round(o['r'] / 10 / t[2])) < .01 and round(o['r'] / 10 / t[2]) >= 2 for t in text):
            o['variant'] = 1; RECON['variant'] += 1  # 2x/3x a text formula: a doubled/tripled version (May's 10% double, Ezekiel's Fury)
        elif not o['f'] and not o['ff']:
            o['sidePart'] = 1; RECON['sidePart'] += 1  # plain % of ATK, no flat: a summon/enhanced attack the text gives no formula for
        else:
            o['textSays'] = ', '.join(f'{r:g}% + {fl:g} (F {F:g})' for fl, F, r in text); RECON['flagged'] += 1
    tk = lambda o: o.get('_tk') or key(o)
    for o in parts:  # a formula with no multiplier lands once only when another formula has one; else the skill's count applies
        k = tk(o)
        grp = [x for x in parts if tk(x) == k and not x.get('off')]
        # one part per hit: as many parts as the multiplier, in one skill (Gau S1 520:1/2) or in a skill's hit chain
        # (Roi S1 434/435/436); not copies across forms (Dark Lord Kasel 8410 / 8419 [Dark Lord], each 2 hits)
        if k in mult and len(grp) == mult[k] > 1 and (len({x['skill'] for x in grp}) == 1 or all(x.get('_blk') for x in grp)): o['n'] = 1
        elif k in mult: o['n'] = mult[k]
        elif k in text and mult: o['n'] = 1   # another formula carries the multiplier, so this one lands once
    for o in parts: o.pop('_tk', None)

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
_OPS = load('OperationData.json')
def star_factors(at):
    """The six star values of a UW/UT op, as factors of its 5-star value; None if it doesn't change by star."""
    try: oid, part = at.split(':'); oid = int(oid)
    except ValueError: return None
    if not (90000000 <= oid < 92000000) or oid % 10 != 5: return None
    rows = [_OPS.get(f'{oid - 5 + k}_{part}') for k in range(6)]
    if not all(rows): return None
    args = [[num(rb._resolve_string_pool_value(v)) for v in (r.get('Value') or [])] for r in rows]
    if len({len(a) for a in args}) != 1: return None
    pos = [p for p in range(len(args[5])) if isinstance(args[5][p], (int, float)) and any(a[p] != args[5][p] for a in args[:5])]
    if len(pos) != 1 or not args[5][pos[0]]: return None
    return [a[pos[0]] / args[5][pos[0]] for a in args]
def gear_ops(idx, src):
    """The six star ops of one UW/UT (0-5 star), as lists of (type name, resolved args)."""
    base = 90000000 + idx * 10 if src == 'uw' else 91000000 + idx * 100 + int(src[2:]) * 10
    out = []
    for k in range(6):
        ops, part = [], 1
        while part < 40:
            r = _OPS.get(f'{base + k}_{part}')
            if r: ops.append((OPN.get(r['Type'], ''), [rb._resolve_string_pool_value(v) for v in (r.get('Value') or [])]))
            elif part > 12: break
            part += 1
        out.append(ops)
    return out

def star_raw(idx, src, skill, part):
    """Per-star raw values {value index: [6 values]} a UW/UT writes into skill:part (set, or added to the base)."""
    base = [num(rb._resolve_string_pool_value(v)) for v in ((_OPS.get(f'{skill}_{part}') or {}).get('Value') or [])]
    res = {}
    for k, ops in enumerate(gear_ops(idx, src)):
        for t, a in ops:
            if len(a) < 4 or num(a[0]) != skill or num(a[1]) != part: continue
            if t in ('SetSkill', 'ModSkill'):
                if a[2] != 'Value': continue
                i, v = (int(num(a[4])) if len(a) > 4 and num(a[4]) is not None else 0), num(a[3])
            elif t in ('SetSkillValue', 'ModSkillValue'): i, v = int(num(a[2]) or 0), num(a[3])
            else: continue
            if not isinstance(v, (int, float)) or i >= len(base) or not isinstance(base[i], (int, float)): continue
            row = res.setdefault(i, [None] * 6)
            row[k] = v if t.startswith('Set') else (row[k] if row[k] is not None else base[i]) + v
    return {i: [x if x is not None else base[i] for x in row] for i, row in res.items()}, base

_st = load('SkillTable.json'); MODS = Mods(rb, OPN, _st if isinstance(_st, list) else list(_st.values()))
# passives that are switched off until something (usually a UW/UT) switches them on
_swt = load('SoulWeaponSkillTable.json')
# passives a T3/T5 perk switches on (EnablePassiveSkill .., True from a 60xxxxxx perk skill). As a hero's ExtraSkill such a
# passive is not always on: the perk's own row counts it (Veronica 9224 only with T3 S2 light, Seria 5544 with T3 S4 dark).
# Gear (93xxxxxx) and 90xxxxxx enablers are left as they were: nothing else reads those (Nyx 3304, Neraxis 6191).
PERK_ON = set()
for _k, _o in rb.operation_data.items():
    if not 60000000 <= int(_k.split('_')[0]) < 70000000 or OPN.get(_o['Type']) not in ('EnablePassiveSkill', 'UseSkill'): continue
    _v = _o.get('Value') or []
    # UseSkill: a perk that fires another perk-range skill (Valance T5 dark 60011151 -> 60011152, the 2.5% per Technomagic
    # gear debuff): that skill belongs to the perk's row, not a passive row of its own
    if OPN.get(_o['Type']) == 'UseSkill':
        if _v and 60000000 <= (num(MODS.sv(_v[0])) or 0) < 70000000: PERK_ON.add(int(num(MODS.sv(_v[0]))))
        continue
    if len(_v) > 1 and str(MODS.sv(_v[1])).lower() == 'true' and num(MODS.sv(_v[0])): PERK_ON.add(int(num(MODS.sv(_v[0]))))
SW_TABLE = {r['BasicSkillIndex']: r for r in (_swt if isinstance(_swt, list) else _swt.values()) if r.get('BasicSkillIndex')}
OFF_BY_DEFAULT = {r['Index'] for r in (_st if isinstance(_st, list) else _st.values()) if r.get('TriggerType') and r.get('TriggerDisabled') is True}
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
# Effects the parser can't read from an op's form, written out from the text and the op (checked 2026-12-10):
#   Veronica T3 S3 dark 60009231: SetSkill 9230:3 'Type' ModWeakness, "Target takes increased M.DMG and P.DMG": her S3
#   debuff (M.DMG taken +30%, 10 s, on the S3 skill row) becomes all DMG taken; the P.DMG half is added here.
HAND_FX = {('Veronica', 't3s3d'): [{'k': 'pweak', 'v': 0.3, 'dur': 10, 'at': '60009231:1'}]}
# Skill rows (a skill's own buffs) that stack, from the skill text: Talisha S3 "ATK by 5% ... stacked up to max 10 times"
SKILL_STK = {('Talisha', 3): {'atk': 10},
             # Morrah S1 (patch 2026-12-11): each Flame stack +0.5% M.DMG taken (state MorrahBurn_3, max 120), from S1, its auto
             # attacks (2314) and S4 (2340): one count, kept on the S1 row; the 2314/2340 copies are dropped (STACKS)
             ('Morrah', 1): {'mweak': 120},
             # Esker S2: ATK and Crit DMG "stacked up to max 10 times"; the DMG/DEF Pen part (10+ S4 stacks) also up to 10
             # ("DMG dealt of all allies by 1.5%": ModAttackByRace vs all races, 6926:1, read as 'nonHero' since 2026-12-19)
             ('Esker', 2): {'atkFlat': 10, 'cdmg': 10, 'pen': 10, 'nonHero': 10},
             # May S1 [Take Anything!]: "All effects excluding Mana Recovery can be stacked up to max 8 times"
             ('May', 1): {'atkFlat': 8, 'pen': 8},
             # Annette S1: M.DMG taken +25% (state 380); used in [Overcharge] its extra hit (3410:3, off otherwise) adds
             # "additionally ... 25%" (3410:4, state 9020, its own state): 2 = during Overcharge
             ('Annette', 1): {'mweak': 2}}
# A skill row that another row replaces: it doesn't count while that passive is on (May's S1 becomes skill 9014,
# [Only the Best of the Best!!], after 20 uses; that skill has all of S1's effects plus its own).
SKILL_UNLESS = {('May', 1): 9014}
SKILL_LABEL = {('Morrah', 1): 'S1 Flame stacks on the target: M.DMG taken +0.5% each (S1, its auto attacks and S4 add them)',
               ('Annette', 1): 'S1 debuff: 1 = normal, 2 = used during [Overcharge] (a second M.DMG taken +25%)'}
_V = [0.02, 0.024, 0.029, 0.035, 0.042, 0.05]
STACKS = {
    'Laudia': {5840: {'stk': {'pen': 10}, 'by': [{'src': 'uw', 'set': [14, 15, 16, 17, 18, 20]}]}},
    'Lilia': {'ut3': {'stk': {'cdmg': 30}, 'vs': {'cdmg': _V}, 'one': ['cdmg']}, 't3s1d': {'per': {'sp': ('T3 S1 dark', 15)}}},
    'Gau': {540: {'stk': {'atkFlat': 20, 'nonHero': 20}, 'by': [{'src': 'ut4', 'set': 30}]}, 't3s1d': {'per': {'sp': ('T3 S1 dark', 10)}}},
    'Selene': {1020: {'stk': {'atkFlat': 3, 'nonHero': 3}, 'by': [{'src': 't3s4l', 'set': 5}]},  # T3 S4 light: max 5; UT4's non-Hero DMG is per stack
               't3s4d': {'per': {'atk': ('T3 S4 dark', 10)}}},  # +5% ATK each battle, 10 stacks (its boss DMG at 10 counts once)
    'Roi': {'t3s1d': {'strip': ['pweak']}},
    'Xerah': {7744: {'label': '[Darkness Awakened] state', 'nomax': 1}, 't5d': {'per': {'mweak': ('T5 dark', 10)}}},  # on for 10 s after 4 [Darkness]; not per stack  # T3 S1 dark only adds hits: its P.DMG taken is S1's own, on S1's skill row
    'Reina': {1840: {'stk': {'atkFlat': 8, 'cdmg': 8}, 'by': [{'src': 'ut4', 'add': 2}], 'vs': {'cdmg': _V}, 'vsFrom': 'ut4'}, 'uw': {'stk': {'cdmg': 5}},
              't3s4l': {'per': {'nonHero': ('T3 S4 light', 8)}}, 't5d': {'per': {'cdmg': ('T5 dark', 10)}}},
    'Aisha': {2634: {'stk': {'defDown': 10}}, 2648: {'stk': {'cdmg': 10}}},
    'Theo': {4014: {'stk': {'cdmg': 30}}, 't5d': {'per': {'nonHero': ('T5 dark', 20)}}},
    'Lavril': {5434: {'stk': {'mweak': 10}, 'by': [{'src': 'ut3', 'add': 2}]},
               # 2026-12-17, caps from StateTable MaxStack: T5 dark +3% ATK per stack (state 60005451, 20). Soul Mischief
               # (Lavril_SoulWeapon_Debuff, 3): the cast (93005400:3) and each later skill (93005411:2) add to one state, so
               # one copy counts, x3; Advancement 2 sets both to 12%, and its setter for the dropped copy goes too.
               't5d': {'per': {'atk': ('T5 dark', 20)}}, 'sw': {'stk': {'mweak': 3}, 'one': ['mweak']},
               'sw2': {'_drop_at': ['93005400:']}},
    'Seria': {5540: {'stk': {'cdmg': 15, 'nonHero': 15}}, 5545: {'stk': {'cdmg': 15, 'nonHero': 15}}, 't3s3d': {'per': {'sp': ('T3 S3 dark', 10)}}},
    'Erze': {5640: {'stk': {'atkFlat': 25, 'nonHero': 25}, 'label': 'S4 [Life Drinker] per kill'},
             # UW: each Skill hit +0.5% ATK for 30 sec (skill 5649, switched on by the UW), up to {0} stacks: 80..200 by star
             5649: {'stk': {'atk': 0}, 'by': [{'src': 'uw', 'set': [80, 90, 110, 130, 160, 200]}], 'label': 'UW: ATK per Skill hit'},
             # S2's [Eternal Thirst]: one 15 s state (DMG +25%, S3's non-Hero hits on), not a [Soaking Blood] stack
             5650: {'label': 'S2 [Eternal Thirst] state, 15 s', 'nomax': 1},
             # T3 S1 dark: each S1 use +DMG on both S1 hits (5610_5/6, state ErzeSkill1_Dark1), up to 30 stacks; the % from the op
             # (10% until the 2026-12-19 live tables, then 12%)
             't3s1d': {'fx': [{'k': 'sp', 'slot': 1, 'skill': 5610, 'part': p, 'perStack': int(sv(rb.operation_data[f'5610_{p + 4}']['Value'][2])) / 1000, 'stack': 'S1 uses (T3 S1 dark)', 'cap': 30,
                               'at': f'5610:{p + 4}'} for p in (1, 2)]},
             # soul weapon: +2% DMG per Essence of Greed stack (93005611_1, 4% with Advancement 1), 15 stacks, 30 with Advancement 2
             'sw': {'stk': {'sp': 15}, 'by': [{'src': 'sw2', 'set': 30}]},
             # Advancement 2's +200% at max stacks (93005612_5, switched on by it): counts with that row, no tick of its own
             93005612: {'label': 'Max-stack bonus (Advancement 2): DMG +200%', 'with': 'sw2'}},
    'Isolet': {8225: {'stk': {'atk': 15, 'nonHero': 15}, 'by': [{'src': 'ut4', 'set': [20, 21, 22, 23, 24, 25]}]}},  # UT4: max +5-10
    'Talisha': {9940: {'stk': {'atkFlat': 60, 'nonHero': 60}, 'by': [{'src': 'ut4', 'set': [72, 74, 77, 81, 85, 90]}]},  # UT4: max 72-90
                't3s1d': {'per': {'sp': ('T3 S1 dark', 20)}}, 't3s3d': {'per': {'boss': ('T3 S3 dark', 10)}}},
    # Hanus: S1/S3 use (9751), S2 use with UT2 (9752) and T3 S4 dark (every 10 s) all add to ONE counter
    # (states Hanus_AttackPower / Hanus_PiercePower), capped at 15: one row, the other sources only fill it faster
    'Hanus': {9751: {'stk': {'atk': 15, 'pen': 15}, 'label': 'S4 Ammo stacks (from S1/S3, S2 with UT2, T3 S4 dark)'},
              # soul weapon: in Guild battles its Crit DMG +30% stacks 7 times (Advancement 1 ATK +6%, 2 DMG +3% per stack)
              'sw': {'stk': {'cdmg': 7, 'atk': 7, 'amp': 7}, '_drop_at': ['93009713:']},  # 93009713: its own row (7 stacks)
              9752: {'drop': 1}, 't3s4d': {'strip': ['atk', 'pen']},
              # UW: Crit DMG counts once; only the missile's boss DMG stacks (12), 1-2.5% by star. 9746 is that missile,
              # already on the UW row. UT2: ATK 1.6-4% by star a stack, 50 stacks (its two value ops counted both).
              9746: {'drop': 1}, 'uw': {'stk': {'boss': 12}, 'vs': {'boss': [.01, .012, .014, .017, .021, .025]}},
              'ut2': {'stk': {'atk': 50}, 'fx': [{'k': 'atk', 'who': 'self', 'v': .04, 'at': '9720:7', 'vs': [.016, .02, .024, .028, .034, .04]}]}},
    # May (2026-12-13 review). S1 after 20 uses: all S1 effects (8 stacks) plus non-Hero DMG +2% (10 stacks, 15 with
    # T3 S1 dark: 'k' = the one kind that cap is for). 9015: the ally with the highest ATK gets the ATK twice more (x3).
    # T3 S4 dark: S4's M.DMG taken +3% per S1 use, 10 stacks (ModSkillPowerR +12% of the 25% each).
    # Soul weapon: ATK +4% per stack to the ally with the highest ATK, 20 stacks; Advancement 2: boss DMG +1% per stack.
    # Its parts 2 and 4 are the 'stack twice at once' copies of parts 1 and 3: one copy each.
    'May': {9014: {'stk': {'atkFlat': 8, 'pen': 8, 'nonHero': 10}, 'by': [{'src': 't3s1d', 'set': 15, 'k': 'nonHero'}],
                   'label': 'S1 [Only the Best of the Best!!] (after 20 uses, replaces S1): ATK, DEF Pen and non-Hero DMG per stack'},
            9015: {'stk': {'atkFlat': 8}, 'label': 'S1 bonus for the ally with the highest ATK: its ATK Boost twice more (x3 in all), per stack'},
            9040: {'label': 'S4 [Take this!]: M.DMG taken +25% on 5 enemies (every 15 s, 10 s)'},
            't3s4d': {'per': {'sp': ('T3 S4 dark', 10)}},
            'sw': {'stk': {'atk': 20, 'boss': 20}, 'one': ['atk', 'boss']},
            # Advancement 2 switches on parts 3 and 4; part 4 (the double-stack copy) is gone from the soul weapon row
            'sw2': {'fx': [{'k': 'on', 'slot': 'sw', 'part': 3, 'skill': 93009011, 'at': '93009002:1',
                            'gives': [{'k': 'boss', 'who': 'team', 'v': 0.01, 'dur': 120, 'at': '93009011:3'}]}]}},
    'Valance': {k: {'stk': {'weak': 7}, 'by': [{'src': 'ut3', 'set': 10}]} for k in [*range(11134, 11140), *range(11155, 11159)]},
    # Esker (patch 2026-12-11): S4 max 7 stacks, 13 with T3 S4 dark; S3's DMG stacks max 10, 5 with T3 S3 dark, whose
    # kill-reset stack (6935) is the same stack, so its own copy is stripped; SW ATK +12% (and Crit DMG +20% with
    # Advancement 1) per stack, max 5, 7 with Advancement 1
    'Esker': {6940: {'stk': {'atkFlat': 7, 'nonHero': 7}, 'by': [{'src': 't3s4d', 'set': 13}]},
              6939: {'stk': {'sp': 10}, 'by': [{'src': 't3s3d', 'set': 5}]}, 't3s3d': {'strip': ['sp']}, 6935: {'drop': 1},
              'sw': {'stk': {'atk': 5, 'cdmg': 5}, 'by': [{'src': 'sw1', 'set': 7}]}},
    'Morrah': {2314: {'drop': 1}, 2340: {'drop': 1}},
    'Bernheim': {7840: {'stk': {'atkFlat': 50}, 'by': [{'src': 'ut4', 'set': [70, 74, 79, 85, 92, 100]}]},  # UT4: max +20-50
                 93007812: {'stk': {'amp': 15}, 'by': [{'src': 'sw2', 'set': 30}]}},  # soul weapon DMG +2%: SW Advancement 2 max 30
    'Yuria': {4744: {'stk': {'mweak': 15}, 'by': [{'src': 'ut4', 'add': 10}]}},
    'Epis': {920: {'stk': {'atkFlat': 100}}, 'uw': {'stk': {'atk': 5}}},
    'Nia': {k: {'stk': {'atkFlat': 5}} for k in (6819, 6829, 6839, 6840, 6845)},
    'Scarlet': {6245: {'stk': {'pweak': 10}}},
    'Shakmeh': {8024: {'stk': {'pweak': 5}, 'by': [{'src': 'ut2', 'set': [6, 7, 8, 9, 10, 12]}]}},
    'Gremory': {8634: {'stk': {'mweak': 10}},
                # [Mana Charge]: max 5, SW Advancement 2 +2 (8649: the same stacks' skill power on S1 and the soul weapon)
                8645: {'stk': {'amp': 5, 'atk': 5, 'cdmg': 5}, 'by': [{'src': 'sw2', 'add': 2}]},
                8649: {'stk': {'sp': 5}, 'by': [{'src': 'sw2', 'add': 2}]}},
    'Lewisia': {3240: {'stk': {'atk': 0}, 'by': [{'src': 'ut4', 'set': [10, 12, 14, 17, 20, 25]}]}},
    'Jane': {2524: {'drop': 1}, 'ut2': {'stk': {'atk': 8, 'cdmg': 8}, 'vs': {'cdmg': [.1, .12, .14, .17, .21, .25]}}},
    'Nyx': {'ut2': {'stk': {'cdmg': 5}, 'vs': {'cdmg': [.1, .12, .14, .17, .21, .25]}}, 't5d': {'per': {'nonHero': ('T5 dark', 5)}},
            3307: {'per': {'sp': ('Blade', 5)}}},  # UW: normal attacks +1% DMG per Blade stack (states NicxPower2-5, max 5)
    'Gladi': {'uw': {'stk': {'cdmg': 10}, 'vs': {'cdmg': [.2, .24, .29, .35, .42, .5]}}},
    'Baudouin': {'uw': {'stk': {'atk': 7}, 'vs': {'atk': _V}}},
    'Kara': {'uw': {'stk': {'atk': 40}, 'by': [{'src': 'uw', 'set': [15, 20, 25, 30, 35, 40]}]},
             'ut3': {'stk': {'defDown': 50}, 'by': [{'src': 'ut3', 'set': [20, 24, 29, 35, 42, 50]}]}},
    'Zafir': {4610: {'stk': {'cdmg': 18}}},
    # 2026-12-13 audit: effects that stack in the game (the state's MaxStack) but sat on an on/off row, so they counted
    # once. On a perk row the effect counts per stack of a counter typed on the card ('per': kind -> (counter, cap));
    # on a passive or soul weapon row the row takes a stack count ('stk').
    'Maria': {'t3s4l': {'per': {'atk': ('T3 S4 light', 5)}}},  # +10% ATK per target with [Curse of Lea], 5
    'Miruru': {'t3s4l': {'per': {'atk': ('T3 S4 light', 100)}}},  # +0.5% ATK per Crit, 100
    'Lorraine': {'t5d': {'per': {'nonHero': ('T5 dark', 5)}}},  # +20% non-Hero DMG each battle, 5
    'Cecilia': {'t5d': {'per': {'atk': ('T5 dark', 200)}}},
    'Chase': {'t5d': {'per': {'nonHero': ('T5 dark', 60)}}},
    'Rebel Clause': {'t5d': {'per': {'nonHero': ('T5 dark', 5)}}},
    'Dark Lord Kasel': {'t5d': {'per': {'atk': ('T5 dark', 30), 'boss': ('T5 dark', 30)}}},
    'Ripine': {'t5d': {'per': {'boss': ('T5 dark', 5)}}},
    'Lucikiel': {'t5d': {'per': {'amp': ('T5 dark', 10)}}},
    'Mitra': {'t5d': {'per': {'cdmg': ('T5 dark', 120)}}},
    # Cain: [King of the Desert] (state 9840, 5 stacks) gives ATK and S4 DMG per stack; T3 S2 light +30% S2 DMG per stack
    'Cain': {9840: {'stk': {'atkFlat': 5, 'sp': 5}}, 't3s2l': {'per': {'sp': ('King of the Desert', 5)}}},
    # Veronica: [Top Financier's Knowledge] stacks 5 times: Crit DMG +30% and her skills +10% each stack
    'Veronica': {**{k: {'per': {'sp': ("Top Financier's Knowledge", 5)}} for k in (9245, 9246, 9247)},
                 9249: {'per': {'cdmg': ("Top Financier's Knowledge", 5)}}},
    'Dakaris': {7514: {'stk': {'sp': 2}}},  # [Will of Resistance]: S1 +25% per stack, 2
    'Pansirone': {7245: {'stk': {'atk': 20}}},  # T5 dark: ATK +5% every 10 s, 20 stacks
    'Tanya': {'sw': {'stk': {'defDown': 10}}},  # P.DEF -5% (7% with Advancement 2) per hit, 10 stacks
    # Hanus soul weapon: in Guild battles Crit DMG +30% stacks 7 times (Advancement 1: ATK +6%, 2: DMG +3% per stack)
    'Nicky': {'sw': {'stk': {'pweak': 15}}},  # [Grudge of Hartnon]: P.DMG taken +2% per stack (bosses 4%), 15
    'Riheet': {93008813: {'stk': {'amp': 3}, 'by': [{'src': 'sw2', 'add': 2}]}},  # [Black Moon Force]: DMG +5% per stack, 3 (5 with Advancement 2)
    'Naila': {2124: {'stk': {'cdmg': 10}, 'by': [{'src': 't3s2d', 'set': 20}]}, 't5d': {'per': {'atk': ('T5 dark', 10)}}},  # T3 S2 dark: max 20
    'Glenwys': {'uw': {'stk': {'atk': 4, 'cdmg': 4}, 'dbl': 1, 'vs': {'atk': [.01, .012, .014, .017, .02, .025], 'cdmg': [.02, .024, .028, .034, .042, .05]}}, 8710: {'stk': {'pweak': 7}},
                # UT4 casts 8747 (self) and 8748 (the ally with the highest ATK); nothing else does. Count both on the UT4
                # row (the S4 rows counted 60% Crit DMG without the UT4): 8747 for Glenwys herself, 8748 as a team buff for
                # the highest-ATK ally only (one 'p', ex). Until 2026-12-19 8747 was read as a buff for every ally, 8748 dropped.
                8747: {'drop': 1}, 8748: {'drop': 1}},
    # Phillop: S4 lowers P.DEF by a flat amount, 5 stacks. Skill 645 is his UW's Dragon Rage (ATK +0.8-2% by star, 100
    # stacks), already on the UW row: the copy listed as an S4 passive is dropped so it can't count twice.
    'Phillop': {640: {'stk': {'defFlat': 5}}, 645: {'drop': 1}, 'uw': {'stk': {'atk': 100}, 'vs': {'atk': [.008, .01, .012, .014, .017, .02]}}},
    # Hilda: skill 8146 is her UW's ATK (already on the UW row, 20-50% by star) and 8150 is her T3 S4 dark's normal-attack
    # boost (already on that perk's row): the copies listed as S4 passives are dropped so they can't count twice.
    'Hilda': {8146: {'drop': 1}, 8150: {'drop': 1}, 'uw': {'vs': {'atk': [.2, .24, .29, .35, .42, .5]}},
              't3s4l': {'per': {'mweak': ('Void', 40)}},  # M.DMG taken +2% per [Void] stack (20, 40 with UT3)
              8144: {'vs': {'atk': [.2, .24, .29, .35, .42, .5]}, 'vsFrom': 'ut4'}},  # [Void Frenzy] ATK, switched on by UT4
    'Rehartna': {4840: {'stk': {'boss': 3, 'cdmg': 3}, 'by': [{'src': 'ut4', 'set': 6}], 'vs': {'boss': [.03, .036, .043, .052, .062, .075]}, 'vsFrom': 'ut4'}},
    # 2026-12-17 support audit, caps from StateTable MaxStack (the state names are the op's own):
    'Mediana': {'t5d': {'per': {'atk': ('T5 dark', 20)}}},  # +2% ATK per stack to all allies, state 60004151, 20 (40%)
    'Sonia': {'t5d': {'per': {'mweak': ('T5 dark', 30)}}},  # M.DMG taken +0.5% per stack, state 6340, 30 (15%)
    # Judgment of Ignisius: M.DMG taken +2% (3% with Advancement 2) and, with Advancement 1, M.DEF -2% per stack, 20;
    # the cast's ATK +30% for all allies counts once
    'Aselica': {'sw': {'stk': {'mweak': 20, 'defDown': 20}}},
}

# T2 perks that stack: kind -> (counter, cap). Concentration: Crit DMG +4% every 5 s, 25 stacks.
T2_PER = {'Concentration': {'cdmg': ('Concentration', 25)}}

# Active-skill ops that stack a buff or mark, not listed with the passives: skill id -> op numbers (None = all).
# Zafir S1 Crit DMG per use; Naila S2 [Wind Reading] Crit DMG on dodge (passive 2124); Glenwys S1 P.DMG taken.
SKILL_BUFFS = {4610: [3], 2124: None, 8710: [2], 4730: [3]}  # 4730: Yuria S3, M.DMG taken +30% (UT3 adds to it)

# Stacking UW/UT rows (2026-12-09 audit). The engine multiplies every effect on a gear row by its stack count, so each row
# says, from its text, which effects stack (stk), their star values (vs), and copies to keep once (one). 'norm' first
# flattens the row: value-setting ops (SetSkill, the 5-star number) are replaced by the effect itself, valued by star.
# 'nomax': nothing that stacks is modelled (ATK Spd, Heal Rate), so the row counts once.
_P = lambda *v: list(v)
def _viska_ut4():
    """Viska UT4 per Soul, by star, from its SetSkill on 4348:1-5 (value index 1); each count must be n x the 1-Soul value."""
    rows = {p: star_raw(43, 'ut4', 4348, p)[0].get(1) for p in range(1, 6)}
    assert all(rows.values()) and all(abs(rows[p][k] - p * rows[1][k]) < 1e-9 for p in rows for k in range(6)), rows
    return [round(v / 1000, 6) for v in rows[1]]
_VISKA_UT4 = _viska_ut4()
GEAR = {
    'Kasel': {'ut1': {'norm': 1, 'stk': {'sp': 10}, 'vs': {'sp': _P(.04, .048, .058, .07, .084, .1)}}},
    'Cleo': {'ut1': {'norm': 1, 'stk': {'sp': 10}},  # +10% a use, no star value
             # S4 Ember: 12 stacks; T3 S4 light (M.DEF -2.5%) and UT4 (M.DMG taken +1-2.5%) are per stack (320:4, 320:2)
             320: {'stk': {'defDown': 12, 'mweak': 12}, 'addfx': [{'k': 'mweak', 'v': .025, 'dur': 20, 'at': '320:2', 'off': 1}]},
             # UT4 also sets the same Ember debuff inside T5 dark's and S2's skills (60000351:2, 340:6): counted once, on the S4 row above
             'ut4': {'_drop_at': ['60000351:', '340:']}},
    'Lakrak': {'uw': {'norm': 1, 'stk': {'atk': 4, 'nonHero': 4}, 'vs': {'atk': _P(.06, .072, .086, .105, .125, .15), 'nonHero': _P(.06, .072, .086, .105, .125, .15)}}},
    'Epis': {'ut1': {'norm': 1, 'stk': {'cdmg': 3}}, 'ut4': {'norm': 1, 'nomax': 1}},  # Crit DMG +40% a kill, x3; UT4 stacks ATK Spd
    'Maria': {'uw': {'norm': 1, 'stk': {'cdmg': 20}},
              'ut4': {'norm': 1, 'stk': {'atk': 10}, 'vs': {'atk': _P(.02, .024, .029, .035, .042, .05)}}},
    'Miruru': {'ut2': {'norm': 1, 'stk': {'sp': 10}, 'vs': {'sp': _P(.04, .048, .058, .07, .084, .1)}}},
    'Dimael': {'ut4': {'norm': 1, 'stk': {'sp': 10}, 'vs': {'sp': _P(.02, .024, .029, .035, .042, .05)}}},
    'Naila': {'uw': {'norm': 1, 'stk': {'boss': 10}}},  # P.DMG taken counts once
    'Rodina': {'ut1': {'norm': 1, 'stk': {'atk': 4}, 'vs': {'atk': _P(.1, .12, .14, .17, .21, .25)}}},
    'Jane': {'ut3': {'norm': 1, 'stk': {'defDown': 10}}},  # DMG +20-50% once; the M.DEF -5% stacks
    # 2026-12-19 live tables: UT4 is now DMG +20-50% by star and a flat own Crit DMG +40%; passive 2647 (the old Crit DMG stacks) is enabled by nothing
    'Aisha': {'ut4': {'norm': 1}, 2647: {'drop': 1}},
    'Fluss': {'ut1': {'norm': 1, 'stk': {'sp': 10}, 'vs': {'sp': _P(.04, .048, .058, .07, .084, .1)}}},
    'Nyx': {'ut4': {'norm': 1, 'stk': {'cdmg': 20}, 'vs': {'cdmg': _P(.01, .012, .014, .017, .021, .025)}}},
    'Mitra': {'ut4': {'norm': 1, 'stk': {'cdmg': 25}, 'one': ['cdmg']}, 3540: {'drop': 1}, 3544: {'drop': 1}, 3545: {'drop': 1},
              'uw': {'norm': 1, 'stk': {'pen': 30}}},
    'Zafir': {'uw': {'norm': 1, 'stk': {'atk': 8, 'cdmg': 8}},
              'ut1': {'norm': 1, 'stk': {'sp': 20}, 'vs': {'sp': _P(.02, .024, .029, .035, .042, .05)}}},
    'Yuria': {'uw': {'norm': 1, 'stk': {'atk': 20, 'cdmg': 20}, 'vs': {'atk': _P(.01, .012, .014, .017, .021, .025), 'cdmg': _P(.01, .012, .014, .017, .021, .025)}}},
    'Seria': {'uw': {'norm': 1, 'nomax': 1}},
    'Erze': {'ut1': {'norm': 1, 'stk': {'pweak': 10}, 'vs': {'pweak': _P(.01, .012, .014, .017, .021, .025)}}},
    # Chrisha UT4: one ATK +3% / non-hero DMG buff (listed once per skill), x10; her S1-S3 passive copies are dropped
    'Chrisha': {'ut4': {'norm': 1, 'stk': {'atk': 10, 'nonHero': 10}, 'one': ['atk', 'nonHero'], 'vs': {'nonHero': _P(.012, .014, .017, .021, .025, .03)}},
                6016: {'drop': 1}, 6025: {'drop': 1}, 6035: {'drop': 1}},
    'Cecilia': {'ut3': {'norm': 1, 'stk': {'boss': 10}, 'vs': {'boss': _P(.04, .048, .058, .07, .084, .1)}}},
    'Pansirone': {'ut3': {'norm': 1, 'stk': {'cdmg': 20}, 'vs': {'cdmg': _P(.02, .024, .029, .035, .042, .05)}},
                  'uw': {'norm': 1, 'stk': {'atk': 20, 'sp': 20}}},
    # Kibera UW: Night Sky (normal attacks +20-50%, once) or Veil (ATK and Crit DMG +10-25%, x3); the six per-star rows,
    # the base rows and copies in other rows are dropped. UT1: DMG +50% once, Crit DMG 1-2.5% a hit, x100.
    'Kibera': {'uw': {'norm': 1, 'stk': {'atk': 3, 'cdmg': 3},
                      # you equip one of three swords: Night Sky (skill 7451), Dark Shadow (mana only), Veil (7453)
                      'choices': [{'name': 'Night Sky: normal attacks +20-50% DMG (not counted: no normal attacks here)', 'skills': [7451]},
                                  {'name': 'Dark Shadow: Mana recovery (no DMG)', 'skills': []},
                                  {'name': 'Veil: ATK and Crit DMG +10-25%, x3', 'skills': [7453]}], 'choice': 2, 'vs': {'sp': _P(.2, .24, .29, .35, .42, .5), 'atk': _P(.1, .12, .14, .17, .21, .25), 'cdmg': _P(.1, .12, .14, .17, .21, .25)}},
               **{k: {'drop': 1} for k in (7458, 7459, 7460, 7461, 7462, 7463, 7415)},
               '_stripAt': ['7451', '7453'],
               'ut1': {'norm': 1, 'stk': {'cdmg': 100}, 'vs': {'cdmg': _P(.01, .012, .014, .017, .021, .025)}}},
    'Bernheim': {'uw': {'norm': 1, 'stk': {'atk': 4}}},
    'Shakmeh': {'uw': {'norm': 1, 'nomax': 1, 'vs': {'pweak': _P(.2, .24, .29, .35, .42, .5)}}},  # at 10 stacks, once
    'Isolet': {'uw': {'norm': 1, 'stk': {'amp': 6}}},
    'Rebel Clause': {'uw': {'norm': 1, 'stk': {'amp': 5}, 'vs': {'amp': _P(.02, .024, .029, .035, .042, .05), 'pen': _P(.2, .24, .29, .35, .42, .5)}}},
    'Dark Lord Kasel': {'uw': {'norm': 1, 'nomax': 1}},
    'Riheet': {'ut4': {'norm': 1, 'stk': {'mweak': 30}, 'one': ['mweak'], 'vs': {'mweak': _P(.005, .006, .007, .008, .009, .01)}}},
    'Gladi': {'ut4': {'norm': 1, 'stk': {'pweak': 10}, 'vs': {'pweak': _P(.02, .024, .029, .035, .042, .05)}},
              'ut3': {'norm': 1, 'stk': {'sp': 15}}},  # S3 DMG +8-20% per use, 15 stacks
    'Veronica': {'ut1': {'norm': 1, 'stk': {'boss': 10}, 'vs': {'boss': _P(.02, .024, .029, .035, .042, .05)}}},
    'Nicky': {'ut3': {'norm': 1, 'stk': {'boss': 10}, 'vs': {'boss': _P(.04, .048, .058, .07, .084, .1)}}, 'uw': {'norm': 1, 'nomax': 1}},
    'Lucikiel': {'uw': {'norm': 1, 'stk': {'atk': 10}, 'vs': {'atk': _P(.04, .048, .058, .07, .084, .1)}}},
    # Artemia: S4 Blessings of Light comes from normal attacks and S1-S3 (6440, 6444-6446), all one state (ArtemiaLight)
    # capped at 10: one row. Priscilla T3 S2 dark: target takes 30% more DMG (the per-form copies and the 15% parts summed
    # to 120%).
    # Viska UT4: S4 parts 1-5 are the alternatives for 1-5 stacked Souls (5% per Soul at 5 stars); they were summed.
    # Viska UW: the Soul debuff (M.DMG taken 25-60%) is also listed under skill 4346, set off by an S4 perk op with one
    # op per UW star; the UW text describes one debuff, so it counts once.
    'Viska': {'t3s3d': {'per': {'sp': ('T3 S3 dark', 10)}},  # S3 +10% per use, 10 stacks
              # Advancement 2: each soul weapon use adds +75% to S3 for good (state 93004302, 99 stacks)
              'sw': {'per': {'sp': ('SW Advancement 2', 99)}}, 'sw2': {'per': {'sp': ('SW Advancement 2', 99)}},
              # UT4: 4348:n runs at exactly n Souls with n x the 1-Soul value (SetSkill by star: 2-5% at 1 Soul, 10-25% at 5),
              # so one row with the Soul count as its stacks is exact. The star values come from the tables, checked linear.
              'uw': {'_drop_at': ['4346:']}, 'ut4': {'fx': [{'k': 'nonHero', 'who': 'self', 'v': .05, 'vs': _VISKA_UT4, 'at': '4348:1'}],
                      'stk': {'nonHero': 5}, 'label': 'UT4 Symbol of Gluttony: [Yummy Souls!] DMG to Non-Hero enemies per stacked Soul, up to 5'}},
    'Artemia': {6440: {'stk': {'atkFlat': 10, 'nonHero': 10}, 'label': 'S4 Blessings of Light stacks (normal attacks, S1-S3)'},
                6444: {'drop': 1}, 6445: {'drop': 1}, 6446: {'drop': 1}},
    'Priscilla': {'t3s2d': {'fx': [{'k': 'weak', 'v': .3, 'dur': 10, 'at': '4400:4'}]}},
    # Nia UT2: the Hunt Marks' P.DMG taken +8-20% (ModSkillValue on 6820:4 and 6829:4), which the star pass misses because
    # the marks sit on S2's passive row. Its own effect, so it only counts with the UT2 owned.
    'Nia': {'ut2': {'addfx': [{'k': 'pweak', 'v': .2, 'vs': [.08, .1, .12, .14, .17, .2], 'dur': 12, 'cond': 'while a state is on', 'at': '91006825:4'}]}},
    # Maya UW: enemies with Bleed take 10-25% more DMG (ModDamageByState, which hero_mods doesn't map).
    'Maya': {'uw': {'addfx': [{'k': 'weak', 'v': .25, 'vs': [.1, .12, .14, .17, .21, .25], 'dur': 10, 'cond': 'while a state is on', 'at': '90000145:2'}]}},
}
for _h, _r in GEAR.items():
    _t = STACKS.setdefault(_h, {})
    assert not set(_t) & set(_r), (_h, set(_t) & set(_r))
    _t.update(_r)

STAR_SET = []; FORMS_GONE = []
def apply_stacks(name, mods, tf, idx=None):
    # gear that only raises a cap has no damage effect of its own, so it isn't listed yet: add it, to set its star
    for rule in (STACKS.get(name) or {}).values():
        for b in (rule.get('by', []) if isinstance(rule, dict) else []):
            if not any(m['src'] == b['src'] for m in mods):
                info = (tf.get('uw') if b['src'] == 'uw' else (tf.get('uts') or {}).get(b['src'][2:])) or {}
                desc = re.sub(r'\[[0-9a-fA-F]{6}\]|\[-\]', '', info.get('description', ''))
                t3 = re.match(r't3s(\d)([ld])$', b['src'])  # a T3 perk: named as the perk board names it
                adv = re.match(r'sw(\d)$', b['src'])  # a soul weapon advancement
                if adv: desc = re.sub(r'\[[0-9a-fA-F]{6}\]|\[-\]', '', str(((tf.get('sw') or {}).get('advancement') or {}).get(adv[1], '')))
                mods.append({'src': b['src'], 'fx': [], 'raisesCap': 1, **({'label': f"T3 S{t3[1]} {'light' if t3[2] == 'l' else 'dark'}", 'group': f't3s{t3[1]}'} if t3 else
                             {'label': f"SW Advancement {adv[1]}: {desc}"} if adv else {'label': f"{b['src'].upper()} {info.get('name', '')}: {desc}"})})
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
    # a hidden passive (off by default) that a UW/UT switches on is listed on the gear row AND as its own passive row: ticking both
    # counted it twice, and without the gear it isn't active at all. The gear row keeps it.
    geared = {e['at'] for m in mods if re.match(r'(uw|ut\d)$', m['src']) for e in m['fx'] if e['k'] not in ('on', 'disable') and not e.get('off')}
    for m in mods:
        if m['src'] == 'passive': m['fx'] = [e for e in m['fx'] if e['at'] not in geared or int(e['at'].split(':')[0]) not in OFF_BY_DEFAULT]
    for pre in (STACKS.get(name) or {}).get('_stripAt', []):  # copies of an item's effect pulled into other rows
        for m in mods:
            if m['src'] != 'uw': m['fx'] = [e for e in m['fx'] if not e['at'].startswith(pre + ':')]
    mods[:] = [m for m in mods if m['fx'] or m.get('raisesCap') or m['src'] != 'passive']
    for key, rule in (STACKS.get(name) or {}).items():
        if key == '_stripAt': continue
        hit = [m for m in mods if (m['src'] == key if isinstance(key, str) else m['src'] == 'passive' and m['label'].endswith(f'(skill {key})'))]
        if not hit and rule.get('drop'): continue  # already gone (a gear copy, dropped above)
        assert hit, (name, key)
        for m in hit:
            if rule.get('label'): m['label'] = f"{rule['label']} (skill {key})"
            if rule.get('strip'): m['fx'] = [e for e in m['fx'] if e['k'] not in rule['strip']]
            if rule.get('_drop_at'):
                m['fx'] = [e for e in m['fx'] if not any(e['at'].startswith(x) or (e['k'] == 'on' and f"{e.get('skill')}:".startswith(x)) for x in rule['_drop_at'])]
            if rule.get('fx'): m['fx'] = [dict(e) for e in rule['fx']]  # the effects, written out by hand
            if rule.get('addfx'): m['fx'] = m['fx'] + [dict(e) for e in rule['addfx']]  # effects the tables carry in a form hero_mods skips
            if rule.get('norm'):  # one effect per target part: the plain effect if listed, else what the switch gives
                tm = {}
                for e in m['fx']:
                    if e['k'] != 'on': tm.setdefault(e['at'], dict(e))
                for e in m['fx']:
                    for g in (e.get('gives') or []) if e['k'] == 'on' else []: tm.setdefault(g['at'], dict(g))
                m['fx'] = [{k: v for k, v in e.items() if k != 'off'} for e in tm.values()]
            if rule.get('nomax'): m.pop('max', None); m.pop('stack', None)
            if rule.get('with'): m['with'] = rule['with']  # on whenever that row is: no control of its own
            if rule.get('choices'): m['choices'] = rule['choices']; m['choice'] = rule.get('choice', 0)  # pick one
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
                # and its value-setters: the kept copy already takes its value by star
                m['fx'] = [e for e in m['fx'] if not (e['k'] == 'on' and e.get('gives') and all(g['k'] == k for g in e['gives']))]
            if 'stk' not in rule: continue  # a value fix only (Hilda UW by star)
            m['stk'] = dict(rule['stk'])
            if rule.get('by'): m['capBy'] = rule['by']
            if rule.get('dbl'): m['dblAtMax'] = 1  # 'all effects are doubled at max stack'
            caps = [*m['stk'].values()] + [b['add'] + max(m['stk'].values()) for b in rule.get('by', []) if 'add' in b] \
                + [max(b['set']) if isinstance(b['set'], list) else b['set'] for b in rule.get('by', []) if 'set' in b]
            m['max'] = max(caps)
    # Effects gated on a UW/UT star (condition 'skill level' = that gear's op for one star): six ops, one per star, of
    # which one applies. They were counted all at once, with or without the gear (Kasel S4: 30% x6 = 180% non-hero
    # DMG). Merge each set into one effect on the gear row, valued by the gear's star.
    for m in mods:
        keep, sets = [], {}
        for e in m['fx']:
            if not e.get('gear') or e['k'] in ('on', 'disable'): keep.append(e); continue
            key = (e['gear'][0], e['k'], e.get('slot'), e.get('skill'), e.get('part'), e.get('type'), e.get('who'))
            sets.setdefault(key, []).append(e)
        m['fx'] = keep
        for (src, *_), es in sets.items():
            by = {x['gear'][1]: x for x in es}
            base = dict(by[max(by)]); base.pop('gear', None); base.pop('cond', None)
            base['vs'] = [by[k]['v'] if k in by else 0 for k in range(6)]
            if any(base['at'].startswith(x) for x in ((STACKS.get(name) or {}).get(src) or {}).get('_drop_at', [])): continue
            g = next((x for x in mods if x['src'] == src), None)
            if g is None:
                info = (tf.get('uw') if src == 'uw' else (tf.get('uts') or {}).get(src[2:])) or {}
                g = {'src': src, 'fx': [], 'label': f"{src.upper()} {info.get('name', '')}: {re.sub(r'\[[0-9a-fA-F]{6}\]|\[-\]', '', info.get('description', ''))}"}
                mods.append(g)
            g['fx'].append(base)
    mods[:] = [m for m in mods if m['fx'] or m.get('raisesCap') or m['src'] != 'passive']
    # One debuff switched on once per skill or form (Hilda T3 S4 light: M.DMG taken +2% per [Void] stack, from three skills)
    # is one effect: identical switched-on values in one row count once.
    held = {e['at'] for m in mods for e in m['fx'] if e['k'] != 'on'}
    for m in mods:
        seen, fx = set(), []
        for e in m['fx']:
            if e['k'] == 'on' and e.get('gives') and not any(g['at'] in held for g in e['gives']):
                key = tuple((g['k'], g.get('v'), g.get('type'), g.get('who')) for g in e['gives'])
                if key in seen and all(g.get('v') for g in e['gives']): continue
                seen.add(key)
            fx.append(e)
        m['fx'] = fx
    # One row per effect. A skill that links another copies its effects, and the linked skill has its own row too,
    # so ticking every row counted some buffs twice or more. Keep each effect on one row: the row that stacks it, a
    # hand-checked gear row, the skill's own row when it is on by default, a perk or gear row, its own row, the first.
    own_no = lambda m: (lambda x: int(x.group(1)) if x else None)(re.search(r'\(skill (\d+)\)$', m['label']))
    def rank(m, e):
        sk = int(e['at'].split(':')[0])
        if e['k'] in (m.get('stk') or {}): return 0
        if re.match(r'(uw|ut\d)$', m['src']) and (STACKS.get(name) or {}).get(m['src'], {}).get('norm'): return 1
        if m['src'] == 'passive' and own_no(m) == sk and sk not in OFF_BY_DEFAULT: return 2
        if m['src'] != 'passive': return 3
        if own_no(m) == sk: return 4
        return 5
    best = {}
    for mi, m in enumerate(mods):
        for e in m['fx']:
            if e['k'] in ('on', 'disable') or e.get('off'): continue
            key = (e['at'], e['k'])
            r = (rank(m, e), mi)
            if key not in best or r < best[key]: best[key] = r
    for mi, m in enumerate(mods):
        m['fx'] = [e for e in m['fx'] if e['k'] in ('on', 'disable') or e.get('off') or best[(e['at'], e['k'])][1] == mi]
    mods[:] = [m for m in mods if m.get('raisesCap') or m['src'] != 'passive' or any(e['k'] not in ('disable',) for e in m['fx'])]
    # Parts switched off until gear (or a perk) switches them on were copied onto every row linking them, so switching
    # one on counted it on each (Ezekiel S1 Crit DMG on four rows). Keep one copy: the skill's own row if it has it.
    own, seen = {}, {}
    for mi, m in enumerate(mods):
        for e in m['fx']:
            if not e.get('off') or e['k'] in ('on', 'disable'): continue
            key = (e['at'], e['k']); sk = e['at'].split(':')[0]
            if key not in own or (m['label'].endswith(f'(skill {sk})') and not mods[own[key]]['label'].endswith(f'(skill {sk})')): own[key] = mi
    live = {(e['at'], e['k']) for m in mods for e in m['fx'] if not e.get('off') and e['k'] not in ('on', 'disable')}
    # one debuff that each form of a skill switches on (Viska S1 forms 4314-4316: the Soul debuff): count it once
    forms = {}
    for mi, m in enumerate(mods):
        for e in m['fx']:
            if e.get('off') and e['k'] not in ('on', 'disable') and own.get((e['at'], e['k'])) == mi:
                key = (int(e['at'].split(':')[0]) // 10, e['at'].split(':')[1], e['k'], e.get('v'), str(e.get('vs')), e.get('dur'), e.get('who'), e.get('type'))
                forms.setdefault(key, (e['at'], e['k']))
    first = set(forms.values())
    gone_forms = {(e['at'], e['k']) for mi, m in enumerate(mods) for e in m['fx'] if e.get('off') and e['k'] not in ('on', 'disable')
                  and own[(e['at'], e['k'])] == mi and (e['at'], e['k']) not in live and (e['at'], e['k']) not in first}
    if gone_forms: FORMS_GONE.append((name, sorted(gone_forms)))
    for m in mods:  # and the switches that turn those copies on count nothing either
        for e in m['fx']:
            if e['k'] == 'on' and e.get('gives'): e['gives'] = [g for g in e['gives'] if (g.get('at'), g['k']) not in gone_forms]
    for mi, m in enumerate(mods):
        m['fx'] = [e for e in m['fx'] if not e.get('off') or e['k'] in ('on', 'disable')
                   or (own[(e['at'], e['k'])] == mi and (e['at'], e['k']) not in live and (e['at'], e['k']) in first)]
    # a switch on one part listed on two rows (Annette S4 3446 also on 3440's row): keep the switch's own row
    on_own = {}
    for mi, m in enumerate(mods):
        for e in m['fx']:
            if e['k'] != 'on' or e.get('set') or m['src'] != 'passive': continue
            sk = e['at'].split(':')[0]
            if e['at'] not in on_own or m['label'].endswith(f'(skill {sk})'): on_own[e['at']] = mi
    for mi, m in enumerate(mods):
        if m['src'] == 'passive': m['fx'] = [e for e in m['fx'] if e['k'] != 'on' or e.get('set') or on_own.get(e['at'], mi) == mi]
        seen_fx, fx = set(), []  # the same effect twice in one row (Jane UW, Isaiah UT4)
        for e in m['fx']:
            j = json.dumps(e, sort_keys=True)
            if j not in seen_fx: seen_fx.add(j); fx.append(e)
        m['fx'] = fx
    mods[:] = [m for m in mods if m.get('raisesCap') or m['src'] != 'passive' or any(e['k'] != 'disable' for e in m['fx'])]
    # Gear values by star. A UW/UT has one op per star (91002510..91002515); the effects are read from the 5-star op.
    # Where the op's one changing number differs by star, the effect takes those six values (Gau UT2 Crit DMG 20-50%).
    for m in mods:
        if not re.match(r'(uw|ut\d)$', m['src']): continue
        for x in m['fx']:
            f = star_factors(x['at'])
            if not f: continue
            for e in [x] + list(x.get('gives') or []) if x['k'] == 'on' else [x]:
                if e['k'] == 'extraHit' and e.get('r') and 'rs' not in e: e['rs'] = [round(e['r'] * k) for k in f]  # hit ratio by star
                if 'vs' in e or not isinstance(e.get('v'), (int, float)) or not e['v'] or e['k'] in ('on', 'extraHit', 'disable'): continue
                e['vs'] = [round(e['v'] * k, 6) for k in f]
    # Gear that writes a skill part's value per star (SetSkillValue replaces it, ModSkill/ModSkillValue add to it):
    # Isolet UT3 P.DMG taken 10% -> 25%, Crow UW ATK 30% + 45% at 5 stars. The effect kept the skill's own value.
    if idx is not None:
        for m in mods:
            if not re.match(r'(uw|ut\d)$', m['src']): continue
            for x in m['fx']:
                for e in [x] + list(x.get('gives') or []) if x['k'] == 'on' else [x]:
                    # an extra hit whose ratio the gear writes (Chase UW 300% -> 750%, Hanus UW, Theo UT3, Crow UW)
                    if e['k'] == 'extraHit' and e.get('r') and int(e['at'].split(':')[0]) < 90000000:
                        raw, base = star_raw(idx, m['src'], *map(int, e['at'].split(':')))
                        if 0 in raw and raw[0][5] != e['r']:
                            STAR_SET.append((name, m['src'], 'r', e['at'], raw[0], e['r'])); e['rs'] = [int(v) for v in raw[0]]; e['r'] = e['rs'][5]
                        continue
                    if 'vs' in e or e.get('vf') or not isinstance(e.get('v'), (int, float)) or not e['v'] or e['k'] in ('on', 'extraHit', 'disable'): continue
                    try: sk, pt = map(int, e['at'].split(':'))
                    except (ValueError, KeyError): continue
                    if 90000000 <= sk: continue
                    raw, base = star_raw(idx, m['src'], sk, pt)
                    for i, vals in raw.items():
                        if not base[i] or len(set(vals)) == 1: continue
                        sc = e['v'] / base[i]
                        if not any(abs(sc - u) < 1e-9 for u in (1, .1, .01, .001, .0001)): continue
                        e['vs'] = [round(v * sc, 6) for v in vals]; e['v'] = e['vs'][5]; STAR_SET.append((name, m['src'], e['k'], e['at'], e['vs']))
                        break
    # A switch whose effects the same row already lists counts nothing (the engine counts the listed copy): drop it,
    # so the row doesn't show the effect twice (Glenwys UT4).
    for m in mods:
        plain = {(e['at'], e['k']) for e in m['fx'] if e['k'] not in ('on', 'disable') and not e.get('off')}
        m['fx'] = [e for e in m['fx'] if not (e['k'] == 'on' and e.get('gives') and all(g.get('v') for g in e['gives'])
                                               and all((g.get('at'), g['k']) in plain for g in e['gives']))]
    # ... and across rows: a switch (not a value-setter) whose effects another row counts as plain effects counts nothing
    # (Erze UW switches on four parts that each fire [5649] +0.5% ATK, the stack row its UW cap belongs to)
    for m in mods:
        others = {(e['at'], e['k']) for o in mods if o is not m for e in o['fx'] if e['k'] not in ('on', 'disable') and not e.get('off')}
        m['fx'] = [e for e in m['fx'] if not (e['k'] == 'on' and not e.get('set') and e.get('gives')
                                               and all((g.get('at'), g['k']) in others for g in e['gives']))]
    # A part the gear switches on is often counted on the skill's own passive row (it stacks there), which kept the
    # skill's base value (Isolet S3: P.DMG taken 10% at any UT3 star). That copy follows the gear's star now.
    gv = {}
    for m in mods:
        if not re.match(r'(uw|ut\d)$', m['src']): continue
        for x in m['fx']:
            for e in [x] + list(x.get('gives') or []) if x['k'] == 'on' else [x]:
                if e.get('vs') and e.get('at'): gv.setdefault((e['at'], e['k']), (m['src'], e['vs']))
    for m in mods:
        if re.match(r'(uw|ut\d)$', m['src']): continue
        for x in m['fx']:
            for e in [x] + list(x.get('gives') or []) if x['k'] == 'on' else [x]:
                hit = gv.get((e.get('at'), e['k']))
                if not hit or 'vs' in e or e.get('vsFrom') or e.get('vf') or not isinstance(e.get('v'), (int, float)): continue
                e['vs'], e['vsFrom'] = list(hit[1]), hit[0]; STAR_SET.append((name, m['src'] + '<' + hit[0], e['k'], e['at'], e['vs'], e['v']))
    # Effects that stack on a row that is only on or off (a perk; 'per' in STACKS, T2_PER): each counts per stack of a
    # named counter typed on the card. Done last, so the merges above still see plain values.
    for m in mods:
        per = dict(T2_PER.get(m['label'], {})) if m['src'] == 't2' else {}
        for key, rule in (STACKS.get(name) or {}).items():
            if isinstance(rule, dict) and rule.get('per') and (m['src'] == key if isinstance(key, str) else m['src'] == 'passive' and m['label'].endswith(f'(skill {key})')):
                per.update(rule['per'])
        for x in m['fx']:
            for e in [x] + list(x.get('gives') or []) if x['k'] == 'on' else [x]:
                if e['k'] in per and isinstance(e.get('v'), (int, float)) and 'perStack' not in e:
                    e['perStack'] = e.pop('v'); e.pop('vs', None); e.pop('vsFrom', None); e.pop('vf', None)
                    e['stack'], e['cap'] = per[e['k']]
    return mods

# CreaturePositionType (NShared): the line a hero stands in. Set bonuses that favour 'ranged' or 'melee' heroes test it.
POS = {30: 'front', 20: 'middle', 10: 'rear'}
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
        # the whole text: a damage skill's 'desc' is cut at 600 characters (Isaiah S3's "takes 20% increased All DMG"
        # sits past it, so the effect was dropped as a copy of her UW's 20%; 2026-12-19)
        if str(k).isdigit() and sk.get('description'): texts[int(k)] = TAGS.sub('', sk['description'])
    loc = lambda s: TAGS.sub('', rb.localization.get(f'SKILL_DESC_{s}', ''))
    perks = (tf.get('perks') or {})
    out = []

    dmg_parts = {(o['skill'], o['op']) for s in skills for o in s['ops']}
    def keep(e):  # a switched-on part matters only if it is a damage part or does something we model
        return e['k'] != 'on' or e.get('gives') or (e.get('skill'), e.get('part')) in dmg_parts

    def add(src, label, ids, group=None):
        per = [[e for e in MODS.effects(s, slot_of) if keep(e)] if s else [] for s in ids]
        base = per[-1] or [dict(e) for e in HAND_FX.get((name, src), [])]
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
        if not s or (s != c.get('SkillIndex4') and s in PERK_ON): continue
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
    # A skill's own buffs and debuffs (Kasel S2: P.DMG taken +25%; Roi S2: ATK of all allies): one on/off row per skill,
    # src 'skill' (user's call 2026-12-10; until then they went in the Team buffs table by hand). The skill's other forms
    # (Proxy of God, S4 forms) and level variants carry the same effect, so each effect counts once: the first form's
    # copy, at the highest value. Effects a row above already holds, by op or by kind and value, are left out.
    # a switch that only sets a value (Veronica T3 S2 light: boss DMG 15% -> 25%) does not hold the skill's own effect
    # unless a passive row holds the same effect (Lavril S3: her stacking [Leave Me Alone] row already counts it)
    held = {e['at'] for m in out for e in m['fx']} | {g['at'] for m in out for e in m['fx'] if not e.get('set') for g in e.get('gives') or []}
    set_held = {g['at'] for m in out for e in m['fx'] if e.get('set') for g in e.get('gives') or []} - held
    # S4 forms repeat the passive row's effects under other ops: for S4, an effect a passive row has (kind, value) is held
    held_kv = {(e['k'], e.get('v'), e.get('who')) for m in out if m['src'] == 'passive' for e in m['fx']}
    tnames = {int(k): v.get('name', '') for k, v in (tf.get('skills') or {}).items() if str(k).isdigit()}
    for x in skills: tnames[x['slot']] = tnames.get(x['slot']) or x.get('name', '')
    for k in range(1, 5): tnames[k] = tnames.get(k) or TAGS.sub('', rb.localization.get(f"SKILL_NAME_{c.get(f'SkillIndex{k}')}", ''))
    # Not counted here: skill books (SkillExtend: Isolet S4 book IV Crit DMG +25%), and skills that only a perk, gear or
    # soul weapon fires (Miruru 1245 is T3 S4 light's ATK stack). A skill the hero's own skills or books name stays.
    books = {b for k in range(1, 5) for b in c.get(f'SkillExtend{k}') or []}
    fams = {c.get(f'SkillIndex{k}') // 10 for k in range(1, 5) if c.get(f'SkillIndex{k}')}
    def refs(roots):
        found = set()
        for sk in roots:
            for n in range(1, 60):
                op = rb.operation_data.get(f'{sk}_{n}')
                if not op: continue
                for v in op.get('Value') or []:
                    x = num(rb._resolve_string_pool_value(v))
                    if x and x == int(x) and int(x) // 10 in fams: found.add(int(x))
        return found
    own_ref = refs([f * 10 + k for f in fams for k in range(10)])
    other_ref = refs({int(e['at'].split(':')[0]) for m in out for e in m['fx']} - {f * 10 + k for f in fams for k in range(10)})
    not_own = books | (other_ref - own_ref)
    # the same effect (kind, value, duration) a perk or gear row already counts (Miruru 1245 = T3 S4 light, by another op)
    perk_kvd = {(g['k'], g.get('v'), g.get('dur')) for m in out if re.match(r'(t\d|uw|ut\d|sw)', m['src'])
                for e in m['fx'] for g in [e] + list(e.get('gives') or []) if g['k'] not in ('on', 'sp', 'extraHit', 'disable')}
    dmg_parts = {(o['skill'], q) for x in skills for o in x['ops'] for q in [o['op'], *(o.get('same') or [])]}
    row_at = lambda: {e['at'] for m in out for e in m['fx'] if e['k'] not in ('on', 'sp')} \
        | {g['at'] for m in out for e in m['fx'] for g in e.get('gives') or [] if g['k'] != 'sp'}
    for slot in range(1, 5):
        si = c.get(f'SkillIndex{slot}')
        if not si: continue
        best = {}
        for sk in range(si // 10 * 10, si // 10 * 10 + 10):
            if not rb.operation_data.get(f'{sk}_1') or sk in not_own: continue
            for e in MODS.effects(sk, slot_of):
                # skill power aimed at a buff or debuff a row already holds, not at a damage part: it scales that effect
                # while this skill's row is on (Requina S3 "the effect of [Tears of Mr. Python] is doubled", 5030:2 on
                # 5010:2, S1's DMG taken +30%). 2026-12-19: these were dropped with the damage-part skill power.
                if e['k'] == 'sp' and not e.get('off') and e.get('part') and e['at'] not in held \
                        and (e['skill'], e['part']) not in dmg_parts and f"{e['skill']}:{e['part']}" in row_at(): e = {**e, 'buff': 1}
                elif e['k'] in ('sp', 'disable', 'extraHit') or e['at'] in held: continue
                if e['k'] == 'on' and not any(g['k'] not in ('extraHit', 'disable', 'sp') for g in e.get('gives') or []): continue
                if (slot == 4 or e['at'] in set_held) and e['k'] != 'on' and (e['k'], e.get('v'), e.get('who')) in held_kv: continue
                if e['k'] != 'on' and (e['k'], e.get('v'), e.get('dur')) in perk_kvd \
                        and f"{e['v'] * 100:g}%" not in (texts.get(slot) or ''): continue  # not in the skill's own text
                # 'stack': a per-stack effect is its own line, not a variant of a flat one (Shakmeh S3: P.DMG taken +20%,
                # and +1% per [Dark Spirit]; 2026-12-19, the per-stack ops were dropped as the smaller copy)
                key = (e['k'], e.get('who'), e.get('race'), e.get('byStat'), e.get('stack'), e.get('skill'), e.get('part'),
                       tuple((g['k'], g.get('who')) for g in e.get('gives') or []))
                old = best.get(key)
                if old is None or (isinstance(e.get('v'), (int, float)) and isinstance(old.get('v'), (int, float)) and e['v'] > old['v']):
                    if old is not None: e = {**old, 'v': e['v'], 'vf': e.get('vf', old.get('vf'))}  # keep the first form's op
                    best[key] = e
        nolvl = lambda e: {k: ([nolvl(g) for g in v] if k == 'gives' else v) for k, v in e.items() if not (k == 'cond' and v == 'skill level')}
        fx = [nolvl(e) for e in best.values()]
        # an effect switched on by another op of the same skill: the row's toggle is the switch, so keep it once, on
        inner = {g['at'] for e in fx if e['k'] == 'on' for g in e.get('gives') or []}
        if inner:
            fx = [e for e in fx if not (e['k'] == 'on' and all(g['at'] in {x['at'] for x in fx} for g in e.get('gives') or []))]
            fx = [{k: v for k, v in e.items() if k != 'off'} if e['at'] in inner else e for e in fx]
        # still off: something else switches it on (a UW, UT, perk or the soul weapon), and that row counts it
        fx = [e for e in fx if not e.get('off')]
        if fx:
            row = {'src': 'skill', 'fx': fx, 'label': SKILL_LABEL.get((name, slot)) or f"S{slot} {tnames.get(slot, '')}: skill effects"}
            st = SKILL_STK.get((name, slot))
            if st: row['stk'] = dict(st); row['max'] = max(st.values()); row['stack'] = 1
            if (name, slot) in SKILL_UNLESS: row['unless'] = SKILL_UNLESS[(name, slot)]
            out.append(row)
    # Skill books, counted as all learned (user's call 2026-12-10). "DMG +x%" books on a damage part are the skills'
    # 'books' list. Every other book effect goes where it acts:
    #  - on an effect a row holds (ModSkill/ModSkillValue: Rodina S1 "DMG +10%" raises her S1 passive's 50% to 55%;
    #    ModSkillEnabled: Selene S4 book IV switches on the S4 stack's Crit DMG): it counts with that row;
    #  - skill power on a buff ("ATK Boost +10%", Roi S2): scales that buff wherever it counts;
    #  - a timed buff or debuff the book adds (Dimael S2 IV: M.DMG taken +30%, 6 s): on the skill's own row;
    #  - a lasting one (Isolet S4: Crit DMG +10/15/25%; Riheet S4: DMG +5% each): one 'book' row that always counts.
    dmg_at = {(o['skill'], o['op']) for x in skills for o in x['ops']} | {(o['skill'], q) for x in skills for o in x['ops'] for q in o.get('same') or []}
    dmg_sk = {sk for sk, _ in dmg_at}
    held_at = {e['at'] for m in out for e in m['fx']} | {g['at'] for m in out for e in m['fx'] for g in e.get('gives') or []}
    always, timed = [], {}
    for slot in range(1, 5):
        for b in c.get(f'SkillExtend{slot}') or []:
            for e in MODS.effects(b, slot_of):
                if e['k'] == 'disable': continue
                if e.get('base'):  # raises an effect a row holds; counts with it
                    if e['base'] in held_at: e.pop('off', None); always.append(e)
                    continue
                if e['k'] == 'sp' and (e['skill'], e['part']) in dmg_at | ({(e['skill'], 0)} if e['skill'] in dmg_sk else set()): continue
                if e['k'] == 'sp' and e['part'] == 0: continue  # every part of a skill: the books list has it
                if e['k'] == 'sp' and f"{e['skill']}:{e['part']}" not in held_at: continue  # aimed at nothing modelled
                if e['k'] == 'sp': e['buff'] = 1  # "ATK Boost +10%": makes the buff at that op stronger (or an extra hit's DMG)
                if e['k'] == 'on':
                    if f"{e['skill']}:{e['part']}" in held_at: always.append({k: v for k, v in e.items() if k != 'gives'}); continue
                    if not e.get('gives'): continue
                    timed.setdefault(slot, []).extend(g for g in e['gives'] if g['k'] not in ('extraHit', 'sp', 'ign')); continue
                e.pop('off', None)
                (timed.setdefault(slot, []) if e.get('dur') and not e.get('base') and e['k'] != 'sp' else always).append(e)
    for slot, fx in timed.items():
        uniq = {}
        for e in fx: uniq.setdefault((e['k'], e.get('v'), e.get('who'), e.get('type')), {k: v for k, v in e.items() if k != 'off'})
        row = next((m for m in out if m['src'] == 'skill' and m['label'].startswith(f'S{slot} ')), None)
        if row: row['fx'] += list(uniq.values())
        else: out.append({'src': 'skill', 'fx': list(uniq.values()), 'label': f"S{slot} {tnames.get(slot, '')}: skill effects"})
    merged = {}  # books II, III and IV of one effect: one line with their sum
    for e in always:
        key = (e['k'], e.get('skill'), e.get('part'), e.get('base'), e.get('who'), e.get('onPart'), e.get('dur'), 'v' in e)
        if key in merged and 'v' in e: merged[key]['v'] = round(merged[key]['v'] + e['v'], 4)
        else: merged.setdefault(key, dict(e))
    if merged: out.append({'src': 'book', 'fx': list(merged.values()), 'label': 'Skill books (all learned)'})
    # Soul weapon: the cast (its buffs and debuffs for its duration) and the two advancements, one row each (sw, sw1,
    # sw2). Skills an 'Ssw passive' row already lists are left out, so nothing counts twice.
    swr = SW_TABLE.get(sw) if sw else None
    if swr:
        have = {int(x) for m in out for x in re.findall(r'\(skill (\d+)\)', m['label'])}
        swt = tf.get('sw') or {}
        adv = swt.get('advancement') or {}
        for src, s, text in (('sw', swr['BasicSkillIndex'], swt.get('description', '')),
                             ('sw1', swr.get('AddSkillIndex1'), adv.get('1', '')), ('sw2', swr.get('AddSkillIndex2'), adv.get('2', ''))):
            if not s or s in have: continue
            nm = 'Soul Weapon' if src == 'sw' else f'SW Advancement {src[2]}'
            add(src, f"{nm}: {TAGS.sub('', text)}", [s])
        # what charges it can also carry effects (Cleo: +25 DEF Penetration per SW hit, up to 20 stacks): a stack row
        mx = re.search(r'stacks? up to (?:max )?(\d+) times', TAGS.sub('', swt.get('description', '')))
        for s in swr.get('ActiveConditionSkillIndices') or []:
            if s in have: continue
            n0 = len(out); add('passive', f'Soul Weapon effect (skill {s})', [s])
            if len(out) > n0 and mx: out[-1].update({'stack': 1, 'max': int(mx.group(1))})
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
        # Hits in the slot's own block of ten that no list names (Kasel S1 114/116, S2 144/149; Epis S2 915): the
        # skill reaches them through NextIndex or a trigger. Books (SkillExtend) and indices other slots claim stay out.
        taken = set(sum([c.get(f'SkillExtend{k}') or [] for k in range(1, 6)], [])) | {c.get(f'SkillIndex{k}') for k in range(1, 6)}
        had = bool(dmg)
        for s in range(si // 10 * 10, si // 10 * 10 + 10):
            if s in family or s in taken: continue
            for d in damage_ops(s):
                twin = next((x for x in dmg if x['skill'] == s and all(x.get(k) == d.get(k) for k in ('r', 'f', 'kind', 'ign', 'off', 'race', 'cond'))), None) if not had else None
                if twin: twin.setdefault('same', []).append(d['op']); continue  # one hit listed twice in one skill (Kasel S1 114:1/2)
                d['_late'] = 1; d['_blk'] = 1
                if had or (name, s) in FORM_SKILLS: d['_variant'] = 1  # not every cast: a form or follow-up (Kasel's [Proxy of God])
                dmg.append(d)
        # T3 perks that add a hit worth a share of a stat (Ricardo T3 S1 dark: +200% of M.DEF): ops 600HHS0 (light), 600HHS1 (dark)
        for k, side in ((0, 'light'), (1, 'dark')):
            for d in damage_ops(60000000 + idx * 100 + slot * 10 + k):
                if d.get('stat'): d.update({'perk': f'T3 S{slot} {side}', 'cond': 1, '_late': 1}); dmg.append(d)
        dots = [d for s in dict.fromkeys(family) for d in dot_ops(s)]
        # DoTs in those same block-of-ten skills (Roi S1 434-436: each hit leaves a [Mortal Wound] stack). Listed after
        # every other part so saved part numbers hold; like the family's DoTs they skip the text reconcile.
        blk_dots = []
        for s in range(si // 10 * 10, si // 10 * 10 + 10):
            if s in family or s in taken: continue
            for d in dot_ops(s):
                if had or (name, s) in FORM_SKILLS: d['variant'] = 1
                blk_dots.append(d)
        if not dmg and not dots and not blk_dots: continue
        sk = (text_files.get(name) or {}).get('skills', {}).get(str(slot)) or hj.get('skills', {}).get(str(slot), {})
        desc = TAGS.sub('', sk.get('description', ''))
        hits = hit_count(desc)
        if text_files: reconcile(dmg, desc)
        # A plain hit worth exactly a stacking part's per-stack ratio is the skill text's "{3}" number, not a hit (Laudia S3).
        per = {o['ps'] for o in dmg if o.get('ps')}
        dmg = [o for o in dmg if not (o['kind'] != 'state' and not o['f'] and not o['ff'] and o['r'] in per and not o.get('ps'))]
        for o in dmg:
            if o.get('stat') and o.get('off') and 'perk' not in o:  # switched on by a T3 perk (Morrah S2: T3 S2 dark)
                for k, side in ((0, 'light'), (1, 'dark')):
                    pid = 60000000 + idx * 100 + slot * 10 + k
                    if any(OPN.get(x['Type']) == 'ModSkillEnabled' and [num(sv(v)) for v in (x.get('Value') or [])[:2]] == [o['skill'], o['op']] for x in ops(pid)):
                        o['perk'] = f'T3 S{slot} {side}'; o['cond'] = 1
            if o.get('stat') and (name, o['skill']) in STAT_HITS: o['n'] = STAT_HITS[(name, o['skill'])]
            if (name, o['skill'], o['op']) in COND_PARTS: o['cond'] = 1
            if (name, o['skill'], o['op']) in ALWAYS_PARTS: o.pop('cond', None)
        for o in dmg:
            o.pop('_blk', None)
            if o.pop('_variant', None): o['variant'] = 1
        late = [o for o in dmg if o.pop('_late', None)]
        dmg = [o for o in dmg if o not in late] + dots + late + blk_dots  # after the direct parts, so saved part indices keep pointing at the same parts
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
    # Hits outside S1-S4 that are worth a share of a stat: the T5 dark perk's proc (Sonia, Phillop) and the soul
    # weapon (Phillop, Sonia, Shakmeh, Neraxis). Listed after S1-S4 as slots 5 and 6 (only when such a hit exists),
    # with every damage part of that perk or soul weapon.
    if skills:
        tx = text_files.get(name) or hj
        t5 = damage_ops(60000000 + idx * 100 + 51)
        if any(d.get('stat') for d in t5):
            for d in t5: d.pop('_late', None); d['cond'] = 1  # a chance on attack
            skills.append({'slot': 5, 'name': 'T5 dark perk', 'hits': 1, 'books': [], 'ops': t5,
                           'desc': TAGS.sub('', ((tx.get('perks') or {}).get('t5') or {}).get('dark', {}).get('effect', ''))[:600]})
        swi = c.get('SoulWeaponBasicSkillIndex')
        swd = [d for s in range(swi // 100 * 100, swi // 100 * 100 + 100) for d in damage_ops(s)] if swi else []
        if swd:  # every soul weapon hit (until 2026-12-09 only the stat-based ones: Phillop, Sonia, Shakmeh, Neraxis)
            for d in swd: d.pop('_late', None)
            sw = tx.get('sw') or {}
            desc = TAGS.sub('', sw.get('description', '')) + ''.join(f' Advancement {k}: {v}' for k, v in (sw.get('advancement') or {}).items())
            skills.append({'slot': 6, 'name': 'Soul Weapon', 'hits': 1, 'books': [], 'ops': swd, 'desc': desc[:900]})
    if skills:
        cls = rb.get_hero_class_name(c.get('TagType', 0))
        heroes.append({'id': idx, 'name': name, 'class': cls, 'pos': POS.get(c.get('PositionType')),
                       # damage type (CreatureTable AttrType 1/2): what a GetStateDamageR part deals (StatController.GetDefaultDamageFlag)
                       'dmg': {1: 'phys', 2: 'magic'}.get((c.get('AttrType') or [0])[0]), 'stars': stars, 'skills': skills,
                       'mods': apply_stacks(name, hero_mods(idx, c, text_files.get(name) or hj, skills), text_files.get(name) or hj, idx),
                       'perks': hero_board(c, text_files.get(name) or hj, cls)})

# Rows added after builds were saved go last: saved builds tick modifier rows by position (Yanne's Dragon rows, 2026-12-09).
# --order-from: an earlier heroes.js. Saved builds tick modifier rows by position, so rows keep the position they had
# there and new rows go last, in their own order.
# An add-on (base) to a form of a skill no row holds, while a row holds the same part of another form of that skill
# (Artemia S4 6440/6444/6445/6446, one stack between them): only one form is up, so the add-on to the held form is enough
for h in heroes:
    held = {f"{e['at']}|{e['k']}" for m in h['mods'] for e in m['fx'] if not e.get('base')}
    held |= {f"{g['at']}|{g['k']}" for m in h['mods'] for e in m['fx'] for g in e.get('gives') or []}
    forms = [{o['skill'] for o in s['ops']} for s in h['skills'] if s['slot'] in (1, 2, 3, 4)]
    def sibling(base, k):
        sk, part = base.split(':')
        return any(int(sk) in f and any(f"{x}:{part}|{k}" in held for x in f if x != int(sk)) for f in forms)
    for m in h['mods']:
        m['fx'] = [e for e in m['fx'] if not (e.get('base') and f"{e['base']}|{e['k']}" not in held and sibling(e['base'], e['k']))]
if A.order_from:
    _t = open(A.order_from, encoding='utf-8').read(); _old = json.loads(_t[_t.index('{'):_t.rindex('}') + 1])
    # a row whose label names its skill ("... (skill 5650)") is matched by that skill, so renaming it keeps its place
    # '(skill N)' at the end, or before an empty row's ': why' (so a rebuild keeps the empty row's wording)
    _key = lambda m: (m['src'], (re.search(r'\(skill (\d+)\)(?:: [^:]*)?$', m['label']) or [None, m['label']])[1])
    _pos = {h['name']: {_key(m): i for i, m in enumerate(h['mods'])} for h in _old['heroes']}
    for h in heroes:
        p = _pos.get(h['name'])
        if not p: continue
        # a row whose text changed in a patch: if it is the only unmatched row of its source on both sides, it takes the old row's place
        got = {_key(m) for m in h['mods']}
        for src in {m['src'] for m in h['mods']}:
            olds = [k for k in p if k[0] == src and k not in got]
            news = [m for m in h['mods'] if m['src'] == src and _key(m) not in p]
            if len(olds) == 1 and len(news) == 1:
                print(f"order-from: {h['name']} {src} row {p[olds[0]]} matched by source (text changed)")
                p = dict(p); p[_key(news[0])] = p.pop(olds[0])
        keep = sorted([m for m in h['mods'] if _key(m) in p], key=lambda m: p[_key(m)])
        # a row the new tables no longer make keeps its slot as an empty row, so later rows keep their positions
        at = {p[_key(m)]: m for m in keep}
        olds = {i: k for k, i in p.items()}
        for i in range(max(at, default=-1) + 1):
            if i not in at:
                src, lab = olds[i]
                print(f"order-from: {h['name']} row {i} ({src}) no longer in the tables: kept as an empty row")
                g = re.match(r't3s\d|t5', src)  # a perk keeps its place on the perk board
                why = 'counted on the perk that switches it on' if lab.isdigit() and int(lab) in PERK_ON else 'no damage effect since a game patch'
                at[i] = {'src': src, 'label': (lab if not lab.isdigit() else f'{src} (skill {lab})').split(':')[0] + ': ' + why,
                         'fx': [], **({'group': g[0]} if g else {})}
        h['mods'] = [at[i] for i in sorted(at)] + [m for m in h['mods'] if _key(m) not in p]

# (Yanne's Dragon rows, added 2026-12-09, were kept last by hand; --order-from now keeps every hero's rows in place.)

# Extra hits (UW, UT, perk and passive procs: "deals additional P.DMG equal to 400% of ATK") as slot 7, one part per
# hit, so their damage can be worked out like any hit. Each part names its modifier row (xh): a UW/UT hit takes the
# ratio of the star picked on that row (rs). Procs and conditional, so whole-skill totals leave them out.
def gear_row(h, src):
    """The index of the hero's row for a UW/UT; added last (empty, to set its star) when the gear changes only a part."""
    i = next((k for k, m in enumerate(h['mods']) if m['src'] == src), None)
    if i is not None: return i
    tf = text_files.get(h['name']) or {}
    info = (tf.get('uw') if src == 'uw' else (tf.get('uts') or {}).get(src[2:])) or {}
    desc = TAGS.sub('', info.get('description', ''))
    for k, v in (info.get('value') or {}).items():  # {0}: the 0★-5★ values, as 'from-to'
        vs = [v[x] for x in sorted(v, key=int)] if isinstance(v, dict) else []
        if vs: desc = desc.replace('{' + k + '}', f'{vs[0]}-{vs[-1]}')
    h['mods'].append({'src': src, 'fx': [], 'label': f"{src.upper()} {info.get('name', '')}: {desc}", 'raisesCap': 1})
    return len(h['mods']) - 1
XHIT = {'GetPhysicalDamageR': 'phys', 'GetMagicalDamageR': 'magic', 'GetDamageR': 'any'}
# Star values the tables set elsewhere (SetSkill from each star's op), from the item text ×10:
# Chase UT2 sets the per-second hit (7327:1, an S2 side part) to 40-100% of ATK. Wherever that part is, it takes the
# value of the star picked on the gear's row; while the gear is not owned the part keeps its table value.
XHIT_RS = {('Chase', '7327:1'): ('ut2', [400, 480, 580, 700, 840, 1000])}
for h in heroes:
    for s in h['skills']:
        for o in s['ops']:
            g = XHIT_RS.get((h['name'], f"{o['skill']}:{o['op']}"))
            if g: o['gs'] = {'xh': gear_row(h, g[0]), 'vs': g[1]}
# A soul weapon advancement that writes a soul weapon hit's ratio (SetSkill/ModSkill 'Value' 0): Kasel SW Advancement 2
# sets the per-second hit 93000111:3 from 150% to 300% of ATK. The part takes it while that advancement's row is on;
# a row is added (no effects of its own) when the advancement has nothing else the card counts.
CRE = {c['Index']: c for c in (rb.creature_table.values() if isinstance(rb.creature_table, dict) else rb.creature_table)}
SW_HITSET = []
for h in heroes:
    swr = SW_TABLE.get(CRE.get(h['id'], {}).get('SoulWeaponBasicSkillIndex'))
    s6 = next((s for s in h['skills'] if s['slot'] == 6), None)
    if not swr or not s6: continue
    for src in ('sw1', 'sw2'):
        adv = swr.get(f'AddSkillIndex{src[2]}')
        for op in ops(adv) if adv else []:
            t, a = OPN.get(op['Type'], ''), [sv(v) for v in op.get('Value') or []]
            if t not in ('SetSkill', 'ModSkill') or len(a) < 4 or a[2] != 'Value' or (len(a) > 4 and num(a[4])): continue
            for o in s6['ops']:
                if (o['skill'], o['op']) != (num(a[0]), num(a[1])): continue
                v = num(a[3]) if t == 'SetSkill' else o['r'] + num(a[3])
                i = next((k for k, m in enumerate(h['mods']) if m['src'] == src), None)
                if i is None:
                    txt = ((text_files.get(h['name']) or {}).get('sw') or {}).get('advancement') or {}
                    h['mods'].append({'src': src, 'fx': [], 'label': f"SW Advancement {src[2]}: {TAGS.sub('', txt.get(src[2], ''))}"})
                    i = len(h['mods']) - 1
                o['gs'] = {'xh': i, 'vs': [int(v)] * 6}; SW_HITSET.append((h['name'], src, o['skill'], o['op'], o['r'], v))
print('soul weapon hits an advancement sets:', SW_HITSET)
# A per-stack ratio a gear adds to damage parts (SetSkill on the part's per-stack value): Cleo UW, +3-7.5% of ATK per
# stack of Ember (CleoBurn) on the target, on S1 (310), S2 (340) and S3 (330). Counted only while the UW is owned, so the
# hero needs a row for that gear (set its star there): added, last, when nothing else made one.
GEAR_PS = {'Cleo': ('uw', 'CleoBurn', [(310, 1), (330, 1), (340, 1), (340, 2)], [30, 36, 43, 52, 63, 75])}
for h in heroes:
    g = GEAR_PS.get(h['name'])
    if not g: continue
    gear_row(h, g[0])
    for s in h['skills']:
        for o in s['ops']:
            if (o['skill'], o['op']) in g[2]: o['psG'] = {'src': g[0], 'st': g[1], 'vs': g[3]}
for h in heroes:
    parts, seen = [], set()
    def walk(fx, i, m):
        for e in fx:
            if e['k'] == 'on': walk(e.get('gives') or [], i, m)
            if e['k'] != 'extraHit' or e.get('kind') not in XHIT or not e.get('r') or e['at'] in seen: continue
            if 93000000 <= int(e['at'].split(':')[0]) < 94000000: continue  # soul weapon hits are slot 6
            seen.add(e['at']); sk, op = map(int, e['at'].split(':'))
            d = {'skill': sk, 'op': op, 'kind': XHIT[e['kind']], 'r': e['r'], 'rf': None, 'f': 0, 'ff': None, 'cond': 1, 'xh': i,
                 'perk': m['label'].split(':')[0][:60]}
            if e.get('rs') and len(set(e['rs'])) > 1: d['rs'] = e['rs']
            if e.get('race'): d['race'] = e['race']
            # the op's own flat (it grows with level like a skill's) and its DEF-ignore / no-crit flags
            src = next((x for x in damage_ops(sk) if x['op'] == op), None)
            if src:
                d['f'], d['ff'] = src['f'], src['ff']
                for k in ('ign', 'nc'):
                    if src.get(k): d[k] = 1
            parts.append(d)
    for i, m in enumerate(h['mods']): walk(m['fx'], i, m)
    # The same hit listed in its own skill (Hanus S4 9746, Kirze S4 7145, Arch S4 3147...) is the gear's hit: there it takes
    # the star picked on the gear's row too (checked against KR Meter logs, 2026-12-19), not the table's lowest value
    rsby = {(d['skill'], d['op']): d for d in parts if d.get('rs')}
    for s in h['skills']:
        for o in s['ops']:
            d = rsby.get((o['skill'], o['op']))
            if d and o.get('xh') is None and not o.get('gs'): o['gs'] = {'xh': d['xh'], 'vs': d['rs']}
    if parts:
        h['skills'].append({'slot': 7, 'name': 'Extra hits', 'hits': 1, 'books': [], 'ops': parts,
                            'desc': 'Extra hits from the unique weapon, treasures, perks and passives. Each part is one proc; tick its source under Hero modifiers.'})

# Summons that fight with the summoner's stats (SPRK: SpawnCreature.SprkInheritSummonerStats, in faberuser/sprk and the
# installed client DLL): a summoned creature with no stat rows of its own (only Maya's wolf Seves, creature 25004, summoned
# by S2 1420_1 and SW Advancement 2 93001400_6) takes the summoner's final battle stats at the moment of the summon, her
# buffs included, as his BASE stats; his own buffs multiply on top. Every summon (S2 cast) takes a fresh copy.
# Slot 8 lists his damage, each part flagged sm (the engine uses his ATK); 'satk' effects are his own ATK % (ModPowerR on
# a skill Maya makes him use, UseSommoneeSkill), put on the row that switches it on (ops cited per entry).
_SKROW = {}
for _r in (_st if isinstance(_st, list) else _st.values()):
    if 'DurationTimeMs' in _r and _r.get('Index') not in _SKROW: _SKROW[_r['Index']] = _r
def tick_count(skill, op):
    """How many times one cast runs op: TickTimeValue lists 'ms' (every op) or 'ms[a,b]' (those ops only); none = once."""
    ticks = [str(sv(t)) for t in (_SKROW.get(skill, {}).get('TickTimeValue') or [])]
    if not ticks: return 1
    n = 0
    for t in ticks:
        m = re.fullmatch(r'\s*\d+\s*(?:\[([\d,\s]+)\])?\s*', t)
        if m and (not m.group(1) or op in [int(x) for x in m.group(1).split(',')]): n += 1
    return n
def mod_power_r(skill):
    """Value of the skill's ModPowerR op, as a fraction (1000 = +100%)."""
    o = next((o for o in ops(skill) if OPN.get(o['Type']) == 'ModPowerR'), None)
    return num(sv((o.get('Value') or [None])[0])) / 1000 if o else None
SUMMONS = {'Maya': {'creature': 25004, 'name': 'Seves',
    # (row src, row label if a new row is needed, Seves skill(s) holding the ModPowerR, duration in s, 'at': Maya's op)
    'atk': [('t5d', None, [2500455], 0, '1420:7'), ('sw', None, [2500470], 12, '93001400:2'),
            ('ut2', None, [2500460, 2500461, 2500462, 2500463, 2500464, 2500465], 15, '1465:1'),
            ('skill', 'S2 Start Hunting book IV: Seves ATK +30% for 10 sec after each summon', [2500451], 10, '1420:3')],
    'parts': {2500400: 'Seves auto attack', 2500410: 'Seves skill 1 (every 7 s)', 2500420: 'Seves skill 2 (every 25 s)',
              2500430: 'Seves dash on Maya\'s S3', 2500435: 'Seves dash on Maya\'s S3 (T3 S3 dark)',
              2500440: 'Seves, each of his hits on a Bleeding target'}}}
SUMMON_LOG = []
for h in heroes:
    cf = SUMMONS.get(h['name'])
    if not cf: continue
    cr = CRE.get(cf['creature']) or {}
    roots = [cr.get('BaseSkillIndex')] + [cr.get(f'SkillIndex{i}') for i in range(1, 6)] + list(cr.get('ExtraSkill') or [])
    parts, seen = [], set()
    for root in [x for x in roots if x]:
        sk, chain = root, []
        while sk and sk not in chain: chain.append(sk); sk = _SKROW.get(sk, {}).get('NextIndex')   # a chain (NextIndex) is one cast
        for sk in chain:
            for d in damage_ops(sk):
                if (d['skill'], d['op']) in seen: continue
                n = tick_count(d['skill'], d['op'])
                if not n: continue   # a tick list that never runs this op (2500430's 110% hit: its one tick is '0[2]', the dash)
                seen.add((d['skill'], d['op']))
                d = {**d, 'sm': 1, 'perk': cf['parts'].get(root, cf['name']) + (f' ({chain.index(sk) + 1}/{len(chain)} of the chain)' if len(chain) > 1 else '')}
                if n > 1: d['n'] = n
                d.pop('cond', None)
                if root == 2500440: d['cond'] = 1
                parts.append(d); SUMMON_LOG.append((sk, d['op'], d['r'], n))
    if parts:
        h['skills'].append({'slot': 8, 'name': cf['name'], 'hits': 1, 'books': [], 'ops': parts,
                            'desc': f"{cf['name']} fights with Maya's stats as they are when S2 summons him (her buffs included); his own ATK buffs multiply on top. Each S2 cast takes a fresh copy."})
    for src, label, sks, dur, at in cf['atk']:
        vs = [mod_power_r(s) for s in sks]
        if None in vs: raise SystemExit(f'summon ATK: no ModPowerR in {sks}')
        e = {'k': 'satk', 'who': 'summon', 'v': vs[-1], 'at': at}
        if dur: e['dur'] = dur
        if len(vs) > 1: e['vs'] = vs
        if label: h['mods'].append({'src': src, 'label': label, 'fx': [e]}); continue
        i = gear_row(h, src) if src.startswith('ut') else next((k for k, m in enumerate(h['mods']) if m['src'] == src), None)
        if i is None: raise SystemExit(f'summon ATK: no {src} row on {h["name"]}')
        h['mods'][i]['fx'].append(e)
    # Soul weapon: each pounce puts P.Weakness on every Bleeding enemy near Maya for 3 s (93001411_2, ModPhysicalWeakness)
    o = next((o for o in ops(93001411) if o['OperationNo'] == 2 and OPN.get(o['Type']) == 'ModPhysicalWeakness'), None)
    i = next((k for k, m in enumerate(h['mods']) if m['src'] == 'sw'), None)
    if o and i is not None and not any(x.get('at') == '93001411:2' for x in h['mods'][i]['fx']):
        h['mods'][i]['fx'].append({'k': 'pweak', 'v': num(sv(o['Value'][0])) / 1000, 'dur': 3, 'cond': 'while a state is on', 'at': '93001411:2'})
print('summon parts (skill, op, ratio, hits):', SUMMON_LOG)
# Normal attacks (slot 9; checked against KR Meter logs 2026-12-19, where they were 20-46% of several heroes' damage).
# A hero's normal attacks are the skills from its BaseSkillIndex up to +9 that deal damage, minus its S1-S5 / extra skills
# and skills that gear or a perk switches on (EnablePassiveSkill: Gladi UW 9104 is a proc, listed under Extra hits).
# Runs of skills with the same damage ops are one set, labelled by its skill ids. Several sets are usually one combo
# (Gladi 9100-9102 at 67%, then 9103 at 100%; Roi hits x3, x2, x1) and sometimes a form or gear's own attacks
# (Hilda 8103-8106, which her UT boosts); the tables don't say which, so no set is named.
ENABLED = set()
for _k, _o in rb.operation_data.items():
    if OPN.get(_o['Type']) != 'EnablePassiveSkill': continue
    _v = _o.get('Value') or []
    if _v and num(sv(_v[0])): ENABLED.add(int(num(sv(_v[0]))))
AA_LOG = []
for h in heroes:
    cr = CRE.get(h['id']) or {}
    base = cr.get('BaseSkillIndex')
    if not base: continue
    own = {cr.get(f'SkillIndex{i}') for i in range(1, 6)} | set(cr.get('ExtraSkill') or [])
    sets = []
    for sk in range(base, base + 10):
        if sk in own or sk in ENABLED: continue
        ds = [d for d in damage_ops(sk) if not d.get('off')]
        if not ds: continue
        for d in ds:
            n = tick_count(sk, d['op'])
            if n > 1: d['n'] = n
        sig = tuple((d['kind'], d['r'], d['f'], d.get('n', 1), d.get('cond', 0)) for d in ds)
        if sets and sets[-1]['sig'] == sig: sets[-1]['skills'].append(sk)
        else: sets.append({'sig': sig, 'skills': [sk], 'ops': ds})
    parts = []
    for k, st in enumerate(sets):
        rng = f"{st['skills'][0]}" + (f"-{st['skills'][-1]}" if len(st['skills']) > 1 else '')
        for d in st['ops']:
            d = {kk: v for kk, v in d.items() if not kk.startswith('_')}
            d['aa'] = 1
            d['aaSet'] = ('skill ' if '-' not in rng else 'skills ') + rng
            parts.append(d)
        AA_LOG.append((h['name'], rng, [(d['kind'], d['r'], d.get('n', 1)) for d in st['ops']]))
    if parts:
        h['skills'].append({'slot': 9, 'name': 'Normal attack', 'hits': 1, 'books': [], 'ops': parts,
                            'desc': 'Normal attacks: each part is one hit of one attack. Skill power and books don\'t count on them; '
                                    'normal-attack DMG buffs do (Hit type is set to Normal attack). Each part names its skill ids: a hero with '
                                    'several sets attacks with them in a combo, or in a form or with gear; the tables don\'t say which.'})
print('normal attack sets:', len(AA_LOG), 'heroes with several sets:', len({n for n, *_ in AA_LOG if [x[0] for x in AA_LOG].count(n) > 1}))
factors = {str(t): [0] + [r.get(f'Factor{t}', 0) for r in sorted(lvl, key=lambda r: r['Level'])] for t in sorted(used_types)}
if A.scaling:  # that version's own level scaling (multipliers; ×1000 to match the table's permille)
    sc = json.load(open(A.scaling, encoding='utf-8'))['level_scaling']
    factors = {str(t): [0] + [round(sc[str(t)][str(L)] * 1000) for L in range(1, 201)] for t in sorted(used_types)}
# Row cleanup (tools/row_cleanup.py): hide rows that repeat another row's state, mark rows with no damage effect,
# name 'Hidden effect' rows. Runs last, after --order-from and every row-index user (xh): no row moves.
from row_cleanup import cleanup
_txt = lambda h: {int(k): TAGS.sub('', v.get('description', '')) for k, v in ((text_files.get(h['name']) or hero_files[h['name']]).get('skills') or {}).items() if str(k).isdigit()}
cleanup(heroes, rb.operation_data, sv, lambda h: rb.creatures_by_index.get(h['id'], {}), _txt, STATE_CAP.get)
data = {'source': 'faberuser/kingsraid-table-data decoder' + (', SPRK tables (faberuser/sprk) and text (faberuser/kingsraid-data)' if A.text else ''),
        'version': A.label, 'factors': factors, 'perkInfo': PERKINFO, 'heroes': heroes}
OUT.write_text('window.KR_HEROES=' + json.dumps(data, separators=(',', ':'), ensure_ascii=True) + ';\n', encoding='utf-8')
print(RECON)
if BOOK_AUDIT is not None: json.dump(BOOK_AUDIT, open(os.environ['KR_BOOK_AUDIT'], 'w'))
if os.environ.get('KR_STAR_SET'): Path(os.environ['KR_STAR_SET']).write_text(chr(10).join(map(str, STAR_SET + ['FORMS'] + FORMS_GONE)), encoding='utf-8')
print(end=''); print(f'{len(heroes)} heroes, {sum(len(h["skills"]) for h in heroes)} damage skills, factor types {sorted(used_types)}, {OUT.stat().st_size} bytes')
