"""Modifier-row cleanup, run last in extract_heroes.py (after --order-from, so no row moves).

Saved builds tick rows by POSITION (S.mods.n[i], .k[i], .c[i]; slot-7 parts name their row as xh). So this never
deletes or reorders a row. It only:
  hide/into  a row whose every live effect another row already holds (same game state, kind, value, duration, target):
             the game stacks a state per caster by its state id (StateController.AddModifier: GetStateOfFiredCreature
             (stateType, caster), new count = old + 1 capped at MaxStack), so the skill variants that apply it are ONE
             stack pool (Valance S3's 10 laser variants -> Valance_Skill3_Weakness, MaxStack 7, UT3 10). The page hides
             the row; the engine counts its old tick on the row it went into (old saves keep their value).
  quiet      a row with no effect the engine counts (only extra hits, which are slot-7 parts of their own; skill power on
             a heal; empty): the page lists it under 'No effect on damage' instead of with the live rows.
  label      'Hidden effect (skill N)' named after what fires it (a book, perk, gear or skill), and a merged pool row
             named after its [state] from the skill text. '(skill N)' stays last: --order-from matches rows by it.
"""
import re, json

LIVE_SKIP = {'extraHit'}
# Catch-all state names many unrelated buffs use: not pooled (open question whether the game pools them per caster).
GENERIC_STATES = {'Nothing', 'Positive', 'Negative'}


def _flat(fx):
    for e in fx:
        yield e
        if e['k'] == 'on': yield from _flat(e.get('gives') or [])


def cleanup(heroes, ops, sv, creature_of, texts_of, cap_of=lambda s: None, log=print):
    """ops: OperationData by 'skill_op'; sv: string-pool lookup; creature_of(hero) -> CreatureTable row;
    texts_of(hero) -> {slot: plain skill text}."""
    stats = {'hidden': 0, 'quiet': 0, 'renamed': 0}
    op_of = lambda at: ops.get(at.replace(':', '_')) if at else None
    state_of = lambda o: str(sv(o['State'])) if o.get('State') else ''
    callers = {}
    for key, o in ops.items():
        v = o.get('Value') or []
        x = str(sv(v[0])) if v else ''
        if x.isdigit(): callers.setdefault(int(x), set()).add(int(key.split('_')[0]))
    for h in heroes:
        mods = h['mods']
        dmg = {(o['skill'], o['op']) for s in h['skills'] for o in s['ops']} | \
              {(o['skill'], q) for s in h['skills'] for o in s['ops'] for q in o.get('same') or []}
        dmg_sk = {sk for sk, _ in dmg}
        buff_at = {e['at'] for m in mods for e in _flat(m['fx']) if e['k'] not in ('sp', 'on', 'extraHit', 'disable')}

        def live(e):
            k = e['k']
            if k in LIVE_SKIP or e.get('who') == 'other' or e.get('cond') == 'target is not a boss': return False
            if k == 'sp':
                return (e.get('skill'), e.get('part')) in dmg or (e.get('part') == 0 and e.get('skill') in dmg_sk) \
                    or f"{e.get('skill')}:{e.get('part')}" in buff_at
            if k == 'on':
                return any(live(g) for g in e.get('gives') or []) or (e.get('skill'), e.get('part')) in dmg
            return True

        def sig(e):
            o = op_of(e.get('at', ''))
            st = state_of(o) if o else ''
            if not st: return None
            return (st, e['k'], e.get('v'), tuple(e.get('vs') or ()), e.get('dur'), e.get('who'), e.get('cond'),
                    e.get('one'), e.get('race'), e.get('type'), e.get('perStack'))

        # --- merge rows that only repeat another row's state ---------------------------------------------------
        # strict: same state, kind, value, duration, target, condition. Loose, for a state that holds ONE stack
        # (MaxStack 1): duration and condition may differ (Nicky S2 9520 skill row 99.999 s vs its 9524 form 8 s:
        # only one copy is ever up). A passive row goes into a skill row rather than the other way round.
        cand = [i for i, m in enumerate(mods) if m['src'] in ('passive', 'skill') and not m.get('hide')
                and not m.get('with') and not m.get('choices') and m['fx']]
        sigs, loose = {}, {}
        for i in cand:
            L = [e for e in mods[i]['fx'] if live(e)]
            s = [sig(e) for e in L]
            if L and all(s):
                sigs[i] = set(s)
                loose[i] = {x[:4] + x[5:6] + x[7:] for x in s} if all(cap_of(x[0]) == 1 for x in s) else None
        stackmeta = lambda m: (m.get('stk') and tuple(sorted(m['stk'].items())), m.get('max'),
                               repr(m.get('capBy')), m.get('stack'), m.get('unless'))
        groups = {}
        order = sorted(sigs, key=lambda i: (mods[i]['src'] == 'skill', i))  # passive rows are hidden first
        for j in order:
            if mods[j].get('hide'): continue
            def fits(i):
                if i == j or i not in sigs or mods[i].get('hide') or stackmeta(mods[i]) != stackmeta(mods[j]): return False
                if mods[i]['src'] == mods[j]['src'] and i > j: return False  # same kind of row: the first one stays
                if mods[i]['src'] == 'passive' and mods[j]['src'] == 'skill': return False
                if sigs[j] <= sigs[i]: return True
                return bool(loose[j] and loose[i] and not mods[i].get('stk') and not mods[i].get('max') and loose[j] <= loose[i])
            into = next((i for i in sorted(sigs, key=lambda i: (mods[i]['src'] != 'skill', i)) if fits(i)), None)
            if into is None: continue
            mods[j]['hide'] = 1; mods[j]['into'] = into; stats['hidden'] += 1
            groups.setdefault(into, []).append(j)
            log(f"row-cleanup: {h['name']} row {j} ({mods[j]['label'][:40]}) -> row {into} ({mods[into]['label'][:40]}): same state")
        # a passive row whose every effect another (soul weapon or skill) row lists word for word: Taily's
        # 'Ssw passive' row repeats the soul weapon cast row's switches
        key = lambda e: json.dumps(e, sort_keys=True)
        for j, m in enumerate(mods):
            if m.get('hide') or m['src'] != 'passive' or not m['fx'] or m.get('stk') or m.get('max'): continue
            mine = {key(e) for e in m['fx']}
            into = next((i for i, x in enumerate(mods) if i != j and not x.get('hide') and x['src'] in ('sw', 'sw1', 'sw2', 'skill')
                         and mine <= {key(e) for e in x['fx']}), None)
            if into is not None:
                m['hide'] = 1; m['into'] = into; stats['hidden'] += 1
                log(f"row-cleanup: {h['name']} row {j} ({m['label'][:40]}) -> row {into} ({mods[into]['label'][:40]}): same effects")
        # name the pool row after its [state] in the skill text: "Enemies who are [Manipulated] ... take 7% increased"
        texts = texts_of(h)
        for i, js in groups.items():
            m = mods[i]; sk = re.search(r'\(skill (\d+)\)$', m['label'])
            slot = re.match(r'S(\d) ', m['label'])
            if not (sk and slot): continue
            vals = {f"{e['v'] * 100:g}%" for e in m['fx'] if live(e) and isinstance(e.get('v'), float)}
            name = None
            for sen in re.split(r'(?<=[.!])\s+', texts.get(int(slot.group(1)), '')):
                b = re.search(r'\[([^\]]+)\]', sen)
                if b and vals and all(v in sen for v in vals): name = b.group(1); break
            m['label'] = (f"S{slot.group(1)} [{name}]" + (' stacks' if m.get('stk') or m.get('max') else '') if name else m['label'].split(' (skill')[0]) + f" (skill {sk.group(1)})"
            m['pool'] = len(js) + 1
            stats['renamed'] += 1
            log(f"row-cleanup: {h['name']} row {i} holds rows {js}: {m['label']}")

        # --- empty rows: --order-from tombstones ('...: no damage effect since a game patch', '...: counted on the perk
        # that switches it on') and empty cast rows. Hidden outright (no 'into'), except perk rows (the perk board finds
        # them by src) and a soul weapon cast row its advancements need switched on.
        has_adv = any(re.match(r'sw\d$', m['src']) for m in mods)
        for m in mods:
            if m['fx'] or m.get('raisesCap') or m.get('hide') or m.get('group') or re.match(r't[12]$|uw$|ut\d$', m['src']): continue
            if m['src'] == 'sw' and has_adv: continue
            m['hide'] = 1; stats['hidden'] += 1; stats['empty'] = stats.get('empty', 0) + 1
        # --- quiet rows: nothing the engine counts ------------------------------------------------------------
        for m in mods:
            if m.get('hide') or m.get('raisesCap'): continue
            if not any(live(e) for e in m['fx']):
                m['quiet'] = 1; stats['quiet'] += 1

        # --- 'Hidden effect (skill N)': name it after what fires it -------------------------------------------
        c = creature_of(h)
        for m in mods:
            x = re.match(r'Hidden effect \(skill (\d+)\)$', m['label'])
            if not x: continue
            s = int(x.group(1)); role = _role(s, c, sorted(callers.get(s, ())))
            m['label'] = f"{role} (skill {s})"; stats['renamed'] += 1
    # --- one stack pool per game state -------------------------------------------------------------------------
    # Effects in DIFFERENT shown rows that put the same game state (and stat kind) on the target are one pool in the
    # game (StateController.AddModifier keys the state by its id per caster), so ticking both rows must not add them:
    # 'st' names the pool and the engine (modTotals) counts only the largest row's value for it. Only shared states
    # are tagged, so heroes.js stays small. Cleo's passive + T3 S4 light (CleoBurn_3), Roi's S1 + T3 S1 dark, ...
    stats['pooled'] = 0
    for h in heroes:
        rows_of = {}
        for i, m in enumerate(h['mods']):
            if m.get('hide'): continue
            for e in _flat(m['fx']):
                if e['k'] in ('on', 'sp', 'extraHit', 'disable') or e.get('who') == 'other': continue
                o = op_of(e.get('at', ''))
                st = state_of(o) if o else ''
                if st and st not in GENERIC_STATES: rows_of.setdefault((st, e['k']), {}).setdefault(i, []).append(e)
        for (st, k), by in rows_of.items():
            if len(by) < 2: continue
            for es in by.values():
                for e in es: e['st'] = st
            stats['pooled'] += 1
            log(f"row-cleanup: {h['name']} rows {sorted(by)} share state {st} ({k}): one pool")
    log(f"row-cleanup: {stats}")
    return stats


def _role(s, c, callers):
    roles = []
    for src in callers:
        r = None
        for slot in range(1, 5):
            ext = c.get(f'SkillExtend{slot}') or []
            if src in ext: r = f"S{slot} book {['II', 'III', 'IV'][ext.index(src)] if len(ext) == 3 else ''}".strip()
            si = c.get(f'SkillIndex{slot}')
            if not r and si and src // 10 == si // 10: r = f'S{slot} extra effect'
        t3 = c.get('TranscendSkill3') or []
        if src in t3: i = t3.index(src); r = f"T3 S{i // 2 + 1} {('light', 'dark')[i % 2]}"
        t5 = c.get('TranscendSkill5') or []
        if src in t5: r = f"T5 {('light', 'dark')[t5.index(src)]}"
        if 90000000 <= src < 91000000: r = 'UW'
        if 91000000 <= src < 92000000: r = f'UT{src // 10 % 10}'
        if 93000000 <= src < 94000000: r = 'Soul weapon'
        if r and r not in roles: roles.append(r)
    if not roles: return 'Extra skill effect'
    return ' / '.join(roles[:3]) + ' effect'
