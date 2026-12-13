"""Build runes.js for the calculator's Runehenge card from the decoded game client.
Usage: python -I extract_runes.py <client folder> <out.js> [--label <source text>]
  <client folder>: a decoded client with output/TableJit/*.json, output/LocalizationJit/ and
  dlls/Assembly-CSharp/Assembly-CSharp/NShared/ (StatData.cs, StatType.cs), e.g. the SPRK client build.

What the game does (StatCalculator, live client): the hero's applied rune page gives, for each rune,
  - a normal / legendary / Velkazar rune (ItemType.Rune): RuneItemTable's StatData, added to the hero's stats;
  - a Rune of Blasphemy (ItemType.PunishmentRune): its rolled MainOptionValue on each stat of
    PunishmentRuneOptionTable[MainOptionIndex].StatTypes,
before the gear options. Rune %ATK therefore joins the same pool as gear %ATK lines.

Units: *R stats (ATK%, DEF%, HP%, mana recovery %), Crit and Crit DMG are tenths of a percent
(RUNE_FIERCE_5 = 250 = +25% ATK); everything else is the stat page's own points (Penetration 110 = +110).
A Rune of Blasphemy rolls its main option between OptionValueMin0 and OptionValueMax0 in steps of 1
(the in-game tooltip shows e.g. ATK +29.3%).

Additional Skills of a Rune of Blasphemy: ExtraSkillIndex1/2/3 apply when the rune sits on a
Knight/Warrior, an Assassin/Mechanic/Archer, or a Wizard/Priest (order as the in-game tooltip lists them).
{1} in the text is the rolled ExtraSkillValue / ExtraSkillFraction; {2}... are the skill's DescParam.
"""
import argparse, csv, json, os, re

SLOTS = ['Doh', 'Laz', 'Geb', 'Oth', 'Ans']           # RuneSlotType 1..5: weapon x3, armor, secondary gear
COLORS = ['', 'Red', 'Blue', 'Yellow', 'Green']        # RuneColorType
CLASS_GROUPS = [['Knight', 'Warrior'], ['Assassin', 'Mechanic', 'Archer'], ['Wizard', 'Priest']]
PCT = re.compile(r'^Add\w+R$|CriticalPower$|CriticalChance$')  # stats in tenths of a percent (Crit: StatUtility.IsPercentageStat)


def h(s):
    """The game's localization key hash (JitOption.StringToHashCode)."""
    a = b = 5381
    i, n = 0, len(s)
    while i < n:
        a = (((a << 5) + a) ^ ord(s[i])) & 0xFFFFFFFF; i += 1
        if i >= n: break
        b = (((b << 5) + b) ^ ord(s[i])) & 0xFFFFFFFF; i += 1
    r = (a + b * 1566083941) & 0xFFFFFFFF
    return r - 0x100000000 if r > 0x7FFFFFFF else r


def load(path):
    with open(path, encoding='utf-8') as fh:
        d = json.load(fh)
    return d if isinstance(d, list) else list(d.values())


def stat_key(name):
    """PhysicalCriticalPower + MagicalCriticalPower -> CriticalPower; AddPhysicalAttackR -> AddAttackR."""
    return re.sub(r'Physical|Magical', '', name)


def merge_pm(stats):
    """Fold equal Physical/Magical pairs into one key; keep a lone side as P:/M: so nothing is lost."""
    out, seen = {}, set()
    for k, v in stats.items():
        if k in seen: continue
        if 'Physical' in k or 'Magical' in k:
            other = k.replace('Physical', '\0').replace('Magical', 'Physical').replace('\0', 'Magical')
            if stats.get(other) == v:
                out[stat_key(k)] = v; seen |= {k, other}; continue
            out[('P:' if 'Physical' in k else 'M:') + stat_key(k)] = v
        else:
            out[k] = v
        seen.add(k)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('client'); ap.add_argument('out'); ap.add_argument('--label', default='')
    a = ap.parse_args()
    T = os.path.join(a.client, 'output', 'TableJit')
    ns = os.path.join(a.client, 'dlls', 'Assembly-CSharp', 'Assembly-CSharp', 'NShared')

    L = {}
    with open(os.path.join(a.client, 'output', 'LocalizationJit', 'LocalizationAll_English.csv'), encoding='utf-8', errors='replace') as fh:
        r = csv.reader(fh); next(r)
        for row in r:
            if len(row) >= 2:
                try: L[int(row[0])] = row[1]
                except ValueError: pass
    loc = lambda k: L.get(h(k))

    # StatData MessagePack keys -> names (RuneItemTable's field_N), and the StatType enum (option tables).
    with open(os.path.join(ns, 'StatData.cs'), encoding='utf-8-sig') as fh:
        src = fh.read()
    K = {int(m[1]): m[2] for m in re.finditer(r'\[Key\((\d+)\)\]\s*public \w+ (\w+)', src)}
    with open(os.path.join(ns, 'StatType.cs'), encoding='utf-8-sig') as fh:
        ST = [m[1] for m in re.finditer(r'^\s*(\w+)\s*,?\s*$', fh.read(), re.M) if m[1] not in ('public', 'enum')]

    # RuneItemTable codes are indices into the table's own string pool (printable strings from LEGEND_RUNE on).
    with open(os.path.join(a.client, 'data', 'TableJit', 'RuneItemTable.jit'), 'rb') as fh:
        ss = [s.decode() for s in re.findall(rb'[ -~]{4,}', fh.read())]
    pool = [''] + ss[ss.index('LEGEND_RUNE'):]
    isp = load(os.path.join(T, 'ItemTableStringPool.json'))
    items = load(os.path.join(T, 'ItemTable.json'))
    by_code = {isp[r['Code']]: r['Index'] for r in items if r.get('Type') == 2}
    sp = load(os.path.join(T, 'StringPool.json'))
    skills = {}                                        # a skill has several rows: keep the one with its text
    for r in load(os.path.join(T, 'SkillTable.json')):
        if r.get('ReplaceDescKey') is not None: skills.setdefault(r['Index'], r)

    runes = []
    for r in load(os.path.join(T, 'RuneItemTable.json')):
        code = pool[r['ItemCode']]
        idx = by_code[code]
        stats = {K[int(k[6:])]: v for k, v in r.items() if k.startswith('field_') and v and int(k[6:]) in K}
        tags = [pool[t] for t in r.get('Tag') or []]
        runes.append({'id': idx, 'name': loc(f'ITEM_NAME_{idx}') or code, 'code': code, 'color': COLORS[r['ColorType']],
                      'slots': sorted(r['SlotTypes']), 'kind': 'legend' if 'LEGEND_RUNE' in tags else 'velkazar' if 'VELKAZAR_RUNE' in tags else '',
                      'stats': merge_pm(stats)})

    opts = {r['Index']: r for r in load(os.path.join(T, 'PunishmentRuneOptionTable.json'))}

    def skill_text(sid, lo, hi, frac):
        s = skills.get(sid, {})
        t = loc(sp[s['ReplaceDescKey']]) if 'ReplaceDescKey' in s else loc(f'SKILL_DESC_{sid}')
        if not t: return None
        t = re.sub(r'\[[0-9a-fA-F]{6}\]|\[-\]', '', t)
        rng = f'{lo / frac:g}–{hi / frac:g}' if lo != hi else f'{lo / frac:g}'
        t = t.replace('{1}', rng)
        for i, p in enumerate(s.get('DescParam') or [], 2):
            t = t.replace('{%d}' % i, str(sp[p]))
        return t.strip()

    for r in load(os.path.join(T, 'PunishmentRuneTable.json')):
        idx = r['PunishmentRuneIndex']
        o = opts[r['MainOptionIndex']]
        st = {ST[s]: [o['OptionValueMin0'], o['OptionValueMax0']] for s in o['StatTypes']}
        main = merge_pm({k: tuple(v) for k, v in st.items()})
        extra = []
        for n, cls in enumerate(CLASS_GROUPS, 1):
            sid = r.get(f'ExtraSkillIndex{n}')
            if sid:
                t = skill_text(sid, r.get(f'ExtraSkillValue{n}Min', 0), r.get(f'ExtraSkillValue{n}Max', 0), r.get('ExtraSkillFraction') or 1)
                if t: extra.append([cls, t])
        runes.append({'id': idx, 'name': loc(f'ITEM_NAME_{idx}') or str(idx), 'color': COLORS[r['ColorType']],
                      'slots': sorted(r['SlotTypes']), 'kind': 'blasphemy', 'roll': {k: list(v) for k, v in main.items()}, 'skills': extra})

    for x in runes:
        x['name'] = re.sub(r'\s+', ' ', x['name']).strip()
    kinds = {'blasphemy': 0, 'velkazar': 1, 'legend': 2, '': 3}
    family = lambda x: x['name'].split(':')[0]          # 'Rune of Fierce Attack: Rare' -> grades together, weakest first
    runes.sort(key=lambda x: (kinds[x['kind']], family(x), x['name'] if x['kind'] == 'blasphemy' else max(x['stats'].values())))
    pct = sorted({k for x in runes for k in list(x.get('stats', {})) + list(x.get('roll', {})) if PCT.search(k.split(':')[-1])})
    data = {'source': 'King\u2019s Raid game client tables (RuneItemTable, PunishmentRuneTable, PunishmentRuneOptionTable)',
            'version': a.label, 'slots': SLOTS, 'pct': pct, 'runes': runes}
    with open(a.out, 'w', encoding='utf-8', newline='') as fh:
        fh.write('window.KR_RUNES=' + json.dumps(data, ensure_ascii=False, separators=(',', ':')) + ';\r\n')
    print(len(runes), 'runes:', {k: sum(x['kind'] == k for x in runes) for k in kinds}, '| percent stats:', pct)


if __name__ == '__main__':
    main()
