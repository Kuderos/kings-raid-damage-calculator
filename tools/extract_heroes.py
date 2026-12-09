"""Build heroes.js for the calculator from faber's decoded King's Raid tables.
Usage: python -I extract_heroes.py <krtd folder> <out.js>
Damage value in game (OperationData.GetOperationValue + GetOperationLevelValue):
  value[i] + floor(floor(F * LevelFactor(type, skillLevel) / 1000) * StarFactor(hero, star, transcend) / 1000)
where ValueFactor = [type0, F0, type1, F1, ...] per value index.
"""
import sys, json, re
from pathlib import Path

KR = Path(sys.argv[1]); OUT = Path(sys.argv[2])
sys.path.insert(0, str(KR))
import hero_tabledata as H  # reviewed: reads decoded tables only

rb = H.HeroTableDataRebuilder(KR / 'output')
TJ = KR / 'output' / 'TableJit'
load = lambda n: json.load(open(TJ / n, encoding='utf-8'))
sv = rb._resolve_string_pool_value
hero_name = lambda i: rb.localization.get(f'CREATURE_NAME_{i}', '')

DMG = {10: 'any', 12: 'phys', 14: 'magic', 16: 'state', 17: 'crit'}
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
def damage_ops(skill):
    res = []
    for op in ops(skill):
        if op['Type'] not in DMG: continue
        vals = [sv(v) for v in (op.get('Value') or [])]
        ratio, flat = num(vals[0] if vals else None), num(vals[1] if len(vals) > 1 else None)
        if ratio is None: continue
        vf = op.get('ValueFactor') or []
        fac = lambda i: [vf[2 * i], vf[2 * i + 1]] if len(vf) > 2 * i + 1 and vf[2 * i + 1] else None
        rf, ff = fac(0), fac(1)
        for f in (rf, ff):
            if f and f[0] != 9999: used_types.add(f[0])
        res.append({'skill': skill, 'op': op['OperationNo'], 'kind': DMG[op['Type']], 'r': ratio, 'rf': rf, 'f': flat or 0, 'ff': ff})
    return res

def books(tiers, skill):
    out = []
    for b in tiers or []:
        v = sum(num(sv(op['Value'][2])) or 0 for op in ops(b)
                if op['Type'] == BOOK_OP and op.get('Value') and len(op['Value']) > 2 and num(sv(op['Value'][0])) == skill)
        out.append(v / 1000)
    return out

hero_files = {p.stem: json.load(open(p, encoding='utf-8')) for p in (KR / 'output' / 'heroes').glob('*.json')}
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
        if not dmg: continue
        sk = hj.get('skills', {}).get(str(slot), {})
        desc = re.sub(r'\[[0-9a-f]{6}\]|\[-\]', '', sk.get('description', ''))
        m = re.search(r'(\d+) times', desc)
        bk = books(c.get(f'SkillExtend{slot}'), si)
        skills.append({'slot': slot, 'name': sk.get('name', f'S{slot}'), 'hits': int(m.group(1)) if m else 1,
                       'books': [round(sum(bk[:i + 1]), 4) for i in range(len(bk))], 'ops': dmg, 'desc': desc[:400]})
    if skills:
        cls = rb.get_hero_class_name(c.get('TagType', 0))
        heroes.append({'id': idx, 'name': name, 'class': cls, 'stars': stars, 'skills': skills})

factors = {str(t): [0] + [r.get(f'Factor{t}', 0) for r in sorted(lvl, key=lambda r: r['Level'])] for t in sorted(used_types)}
data = {'source': 'faberuser/kingsraid-table-data (decoded game tables)', 'factors': factors, 'heroes': heroes}
OUT.write_text('window.KR_HEROES=' + json.dumps(data, separators=(',', ':'), ensure_ascii=True) + ';\n', encoding='utf-8')
print(f'{len(heroes)} heroes, {sum(len(h["skills"]) for h in heroes)} damage skills, factor types {sorted(used_types)}, {OUT.stat().st_size} bytes')
