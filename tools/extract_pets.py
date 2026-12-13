"""Build pets.js for the calculator's Pet and Raider Growth cards from the decoded game client.
Usage: python -I extract_pets.py <client folder> <out.js> [--label <source text>]
  <client folder>: a decoded client with output/TableJit/*.json, output/LocalizationJit/ and data/TableJit/*.jit,
  e.g. the SPRK client build.

Two systems, read from separate tables:

Lil' Raiders (pets). CreatureTable rows with PetOptionIndices: 91 pets in four grades (3 Rare, 4 Heroic, 5 Ancient,
6 Legendary), each with one option from PetOptionTable; OptionValue0..5 is its value at 0..5 stars (only Legendary
values grow with stars). Only the avatar pet counts in battle: PetManager.GetPetStatDataBaseList and
GetPetContentsStatDataBaseList read the pet at PetMiscType.AvatarPetIndex, and the battle setup
(CampaignContext.GetMyBuffStatInfo, BattleSimulationFacade) adds that list to the heroes' extra stats. The SPRK
server does the same for Guild Conquest (server/src/api/community/conquest.rs) and sends no extra stats for Eclipse.
A pet option with a ConditionType counts only in one kind of content (its ContentsOptionDescKey text names it).
PetBonusIndices (PetBonusTable) are economy bonuses (gold, stamina, raid points), not battle stats.

Raider Growth (team level buff). TeamLevelTable gives a TeamLevelBuffOptionIndex at some team levels; each is a node of
TeamLevelBuffOptionTable with its own OptionValue list (the value at each reinforce step: unlocked at the first, raised
with gold to the last). The same node can open at several levels, and each opening is its own node, so they add up.
The game's "Total Applied Buffs" popup (TeamLevelTotalBuffPopup) sums them. TeamLevelBuffBonusOptionIndex
(TeamLevelBonusBuffOptionTable) holds economy bonuses, like the pets' bonus table.

Units: *R options (ModPowerR, ModMaxHpR, ...) and ModAttackPower are tenths of a percent (50 = 5%); the rest are points.
"""
import argparse, csv, json, os, re, struct

GRADES = {3: 'Rare', 4: 'Heroic', 5: 'Ancient', 6: 'Legendary'}
# OptionType (OperationType enum) -> the calculator's key. atk/hp/pdef/mdef/amp are %, the rest points.
KEYS = {45: 'atk', 42: 'flat', 57: 'pen', 105: 'aspd', 133: 'amp',
        31: 'hp', 30: 'hpFlat', 40: 'pdef', 35: 'pdefFlat', 41: 'mdef', 36: 'mdefFlat', 109: 'tough', 110: 'mtough'}
PCT = {'atk', 'hp', 'pdef', 'mdef', 'amp'}
# ContentsOptionDescKey text (PET_OPTION_*) -> the calculator's content key (index.html raiderContent)
CONTENT = {'PET_OPTION_WORLDBOSS_1': 'wb1', 'PET_OPTION_WORLDBOSS_2': 'wb2', 'PET_OPTION_WORLDBOSS_3': 'wb3',
           'PET_OPTION_GUILDSUPPRESS': 'guild', 'PET_OPTION_ECLIPSE': 'eclipse', 'PET_OPTION_SHAKMEH': 'shakmeh',
           'PET_OPTION_RAID_1': 'dragon', 'PET_OPTION_RAID_2': 'field', 'PET_OPTION_RAID_3': 'tm',
           'PET_OPTION_ARENA_ATTACK_1': 'lov', 'PET_OPTION_ARENA_HP_1': 'lov', 'PET_OPTION_ARENA_ATTACK_2': 'loh',
           'PET_OPTION_ARENA_HP_2': 'loh', 'PET_OPTION_ARENA_ATTACK_3': 'gw', 'PET_OPTION_ARENA_HP_3': 'gw'}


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


def jit_pool(path):
    """A table's own string pool: the .jit's last container (count, offsets, then msgpack strings)."""
    with open(path, 'rb') as fh:
        d = fh.read()
    o = 0
    for _ in range(2):  # code MD5, table MD5
        n = struct.unpack_from('<i', d, o)[0]; o += 4 + n
    cc = struct.unpack_from('<i', d, o)[0]; o += 4
    offs = struct.unpack_from(f'<{cc}i', d, o); o += 4 * cc
    c = d[o + offs[-1]:]
    cnt = struct.unpack_from('<I', c, 0)[0]; base = 4 + 4 * cnt
    out = []
    for i in range(cnt):
        p = base + struct.unpack_from('<I', c, 4 + 4 * i)[0]
        t = c[p] if p < len(c) else None
        if t is None: out.append(''); continue
        if 0xa0 <= t <= 0xbf: n, p = t & 0x1f, p + 1
        elif t == 0xd9: n, p = c[p + 1], p + 2
        elif t == 0xda: n, p = struct.unpack_from('>H', c, p + 1)[0], p + 3
        elif t == 0xdb: n, p = struct.unpack_from('>I', c, p + 1)[0], p + 5
        else: out.append(''); continue
        out.append(c[p:p + n].decode('utf-8', 'replace'))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('client'); ap.add_argument('out'); ap.add_argument('--label', default='')
    a = ap.parse_args()
    T = os.path.join(a.client, 'output', 'TableJit')
    J = os.path.join(a.client, 'data', 'TableJit')
    L = {}
    with open(os.path.join(a.client, 'output', 'LocalizationJit', 'LocalizationAll_English.csv'), encoding='utf-8', errors='replace') as fh:
        r = csv.reader(fh); next(r)
        for row in r:
            if len(row) >= 2:
                try: L[int(row[0])] = row[1]
                except ValueError: pass
    tr = lambda k: L.get(h(k), '')

    def value(key, v):
        return v / 1000 if key in PCT else v

    # pet options, with their content from the option table's own pool
    opool = jit_pool(os.path.join(J, 'PetOptionTable.jit'))
    opts = {}
    for o in load(os.path.join(T, 'PetOptionTable.json')):
        k = KEYS.get(o['OptionType'])
        if not k: raise SystemExit(f"PetOptionTable {o['Index']}: unknown OptionType {o['OptionType']}")
        e = {'k': k, 'v': [value(k, o[f'OptionValue{i}']) for i in range(6)]}
        if o.get('ConditionType'):
            desc = opool[o['ContentsOptionDescKey']]
            if desc not in CONTENT: raise SystemExit(f'PetOptionTable {o["Index"]}: unknown content {desc!r}')
            e['content'] = CONTENT[desc]
            e['where'] = re.sub(r'^\{1\}\s*', '', tr(desc))
        opts[o['Index']] = e

    cpool = jit_pool(os.path.join(J, 'CreatureTable.jit'))
    pets = []
    for c in load(os.path.join(T, 'CreatureTable.json')):
        if not c.get('PetOptionIndices'): continue
        if len(c['PetOptionIndices']) != 1: raise SystemExit(f"pet {c['Index']}: {len(c['PetOptionIndices'])} options")
        name = tr(cpool[c['ReplaceNameKey']]) or cpool[c['ReplaceNameKey']]
        title = tr(cpool[c['ReplaceTitleKey']]) if c.get('ReplaceTitleKey') else ''
        pets.append({'id': c['Index'], 'name': name.strip(), 'title': title.strip(), 'grade': GRADES[c['Grade']],
                     **opts[c['PetOptionIndices'][0]]})
    order = {'Legendary': 0, 'Ancient': 1, 'Heroic': 2, 'Rare': 3}
    keyo = list(KEYS.values())
    pets.sort(key=lambda p: (order[p['grade']], keyo.index(p['k']), p.get('content', ''), -p['v'][5], p['name']))

    # Raider Growth: every node a team level opens, start and max value, summed by option (and content)
    nodes = {o['Index']: o for o in load(os.path.join(T, 'TeamLevelBuffOptionTable.json'))}
    tpool = jit_pool(os.path.join(J, 'TeamLevelBuffOptionTable.jit'))
    tot, cont = {}, {}
    for lv in load(os.path.join(T, 'TeamLevelTable.json')):
        i = lv.get('TeamLevelBuffOptionIndex')
        if not i: continue
        o = nodes[i]; k = KEYS[o['OptionType']]
        lo, hi = value(k, o['OptionValue'][0]), value(k, o['OptionValue'][-1])
        if o.get('ConditionType'):
            ck = CONTENT[tpool[o['ContentsOptionDescKey']]]
            d = cont.setdefault(ck + ':' + k, {'k': k, 'content': ck, 'where': re.sub(r'^\{1\}\s*', '', tr(tpool[o['ContentsOptionDescKey']])), 'v': [0, 0], 'levels': []})
            d['steps'] = [round(value(k, x), 4) for x in o['OptionValue']]  # unlocked, then each enhance (one node per content)
        else:
            d = tot.setdefault(k, {'k': k, 'v': [0, 0], 'levels': []})
        d['v'][0] += lo; d['v'][1] += hi; d['levels'].append(lv['Level'])
    rnd = lambda x: round(x, 4)
    for d in list(tot.values()) + list(cont.values()): d['v'] = [rnd(x) for x in d['v']]

    out = {'source': a.label, 'grades': list(order), 'pets': pets,
           'raider': {'stats': list(tot.values()), 'content': list(cont.values())}}
    with open(a.out, 'wb') as fh:
        fh.write(('window.KR_PETS=' + json.dumps(out, ensure_ascii=False, separators=(',', ':')) + ';\r\n').encode('utf-8'))
    print(len(pets), 'pets;', ', '.join(f"{k} {sum(1 for p in pets if p['grade'] == k)}" for k in order))
    for d in tot.values(): print('raider', d['k'], d['v'], len(d['levels']), 'nodes')
    for d in cont.values(): print('raider', d['content'], d['k'], d['v'], d['levels'])


if __name__ == '__main__':
    main()
