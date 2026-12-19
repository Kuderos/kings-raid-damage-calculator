/* KR Meter fight import: read a KR Meter battle log (the JSON the meter saves) and
   1. build(L, uid): fill the calculator from one hero of the fight (hero, perks, UW/UT stars, gear lines, runes, team, boss);
   2. hits(L, uid): replay each of that hero's logged hits through the calculator's own formula, with the stats the log
      recorded at that hit, and compare with the real damage.
   Read in the browser only: the file never leaves the page. Field meanings: the meter's plugin (Plugin.cs, Gear() and the
   unit/hit writers). Uses window.KR_HEROES / KR_RUNES / KR_BOSSES and KR (engine.js). */
(function (root) {
  'use strict';
  // RaidTable (client tables of 2026-12-19): chapter -> dungeon -> stage number, for bosses whose variants are "Stage N"
  const RAID_LV = {"901":{"7":7,"8":8,"9":9,"10":10,"11":11,"12":12,"13":13,"14":14,"15":15,"16":16,"17":17,"18":18,"19":19,"20":20},"10":{"2109":9,"3001":1,"3002":2,"3003":3,"4101":1,"4102":2,"4103":3,"1101":1,"1102":2,"1103":3,"1104":4,"1105":5,"1106":6,"1107":7,"1108":8,"1109":9,"2001":1,"2002":2,"2003":3,"2004":4,"2005":5,"2006":6,"2007":7,"2008":8,"2009":9,"2201":1,"2202":2,"2203":3,"2204":4,"2205":5,"2206":6,"2207":7,"2208":8,"2209":9,"3101":1,"3102":2,"3103":3,"4001":1,"4002":2,"4003":3,"1001":1,"1002":2,"1003":3,"1004":4,"1005":5,"1006":6,"1007":7,"1008":8,"1009":9,"1201":1,"1202":2,"1203":3,"1204":4,"1205":5,"1206":6,"1207":7,"1208":8,"1209":9,"2101":1,"2102":2,"2103":3,"2104":4,"2105":5,"2106":6,"2107":7,"2108":8},"924":{"1":1,"11":2,"21":3,"31":4},"961":{"1":1,"11":2,"21":3,"31":4},"941":{"1":1},"902":{"7":7,"8":8,"9":9,"10":10,"11":11,"12":12,"13":13,"14":14,"15":15,"16":16,"17":17,"18":18,"19":19,"20":20},"926":{"1":1,"11":2,"21":3,"31":4},"962":{"1":1,"11":2,"21":3,"31":4},"9":{"103":1,"113":2,"105":1,"115":2,"101":1,"111":2,"104":1,"114":2,"100":1,"110":2,"102":1,"112":2},"943":{"1":1},"1941":{"1":1},"904":{"7":7,"8":8,"9":9,"10":10,"11":11,"12":12,"13":13,"14":14,"15":15,"16":16,"17":17,"18":18,"19":19,"20":20},"928":{"1":1,"11":2,"21":3,"31":4},"905":{"7":7,"8":8,"9":9,"10":10,"11":11,"12":12,"13":13,"14":14,"15":15,"16":16,"17":17,"18":18,"19":19,"20":20},"963":{"1":1,"11":2,"21":3,"31":4},"945":{"1":1},"907":{"7":7,"8":8,"9":9,"10":10,"11":11,"12":12,"13":13,"14":14,"15":15,"16":16,"17":17,"18":18,"19":19,"20":20},"964":{"1":1,"11":2,"21":3,"31":4},"947":{"1":1},"965":{"1":1,"11":2,"21":3,"31":4},"9901":{"3333":1,"1":1,"333":1},"949":{"1":1},"70000":{"2":1,"4":1,"1":1,"3":1,"5":1},"966":{"1":1,"11":2,"21":3,"31":4},"8":{"100":1,"110":2,"101":1,"111":2},"912":{"1":1,"2":2,"3":3,"4":4,"5":5,"6":6,"7":7,"8":8,"9":9,"10":10},"70101":{"1":1},"967":{"1":1,"11":2,"21":3,"31":4},"914":{"1":1,"2":2,"3":3,"4":4,"5":5,"6":6,"7":7,"8":8,"9":9,"10":10},"70001":{"1":1,"3":1,"2":1},"931":{"1":1,"2":2,"3":3,"4":4,"5":5,"6":6,"7":7,"8":8,"9":9,"10":10},"968":{"1":1,"11":2,"21":3,"31":4},"933":{"1":1,"2":2,"3":3,"4":4,"5":5,"6":6,"7":7,"8":8,"9":9,"10":10},"921":{"1":1,"11":2,"21":3,"31":4},"923":{"1":1,"11":2,"21":3,"31":4},"951":{"1":1,"11":2,"21":3,"31":4},"925":{"1":1,"11":2,"21":3,"31":4},"952":{"1":1,"11":2,"21":3,"31":4},"942":{"1":1},"903":{"7":7,"8":8,"9":9,"10":10,"11":11,"12":12,"13":13,"14":14,"15":15,"16":16,"17":17,"18":18,"19":19,"20":20},"927":{"1":1,"11":2,"21":3,"31":4},"953":{"1":1,"11":2,"21":3,"31":4},"944":{"1":1},"929":{"1":1,"11":2,"21":3,"31":4},"906":{"7":7,"8":8,"9":9,"10":10,"11":11,"12":12,"13":13,"14":14,"15":15,"16":16,"17":17,"18":18,"19":19,"20":20},"954":{"1":1,"11":2,"21":3,"31":4},"946":{"1":1},"908":{"7":7,"8":8,"9":9,"10":10,"11":11,"12":12,"13":13,"14":14,"15":15,"16":16,"17":17,"18":18,"19":19,"20":20},"955":{"1":1,"11":2,"21":3,"31":4},"9900":{"1":1,"2":2,"3":3,"101":101,"102":102,"103":103},"948":{"1":1},"956":{"1":1,"11":2,"21":3,"31":4},"911":{"1":1,"2":2,"3":3,"4":4,"5":5,"6":6,"7":7,"8":8,"9":9,"10":10},"957":{"1":1,"11":2,"21":3,"31":4},"913":{"1":1,"2":2,"3":3,"4":4,"5":5,"6":6,"7":7,"8":8,"9":9,"10":10},"70201":{"1":1},"958":{"1":1,"11":2,"21":3,"31":4},"932":{"1":1,"2":2,"3":3,"4":4,"5":5,"6":6,"7":7,"8":8,"9":9,"10":10},"934":{"1":1,"2":2,"3":3,"4":4,"5":5,"6":6,"7":7,"8":8,"9":9,"10":10},"922":{"1":1,"11":2,"21":3,"31":4}};
  // DamageFlag (NShared/DamageFlag.cs) plus the meter's own base-attack bit
  const F = { Phys: 1, Mag: 2, Crit: 4, NoCrit: 8, Unavoidable: 0x10, Blocked: 0x20, Dodged: 0x40, Dot: 0x80, IgnDef: 0x100,
    Immune: 0x200, IgnBlock: 0x4000, IgnTough: 0x8000, IgnWeak: 0x10000, IgnDefPow: 0x20000, BaseAttack: 0x40000000 };
  const GEARSLOT = { 1: 'weapon', 2: 'a1', 3: 'acc', 4: 'a2', 5: 'artifact', 6: 'orb', 7: 'ut', 8: 'ut', 9: 'ut', 10: 'ut' };
  const idx = cols => Object.fromEntries((cols || []).map((c, i) => [c, i]));
  const D = () => ({ HD: root.KR_HEROES, RD: root.KR_RUNES, BD: root.KR_BOSSES, KR: root.KR });

  function parse(text) {
    const L = JSON.parse(text);
    if (!L || !Array.isArray(L.units) || !Array.isArray(L.hits) || !Array.isArray(L.hitCols)) throw new Error('not a KR Meter log');
    return L;
  }
  const heroOf = (u, HD) => HD.heroes.find(h => h.id === u.hero) || HD.heroes.find(h => h.name === u.name);
  // the player's heroes in the fight, biggest damage first
  function heroes(L) {
    const { HD } = D(), C = idx(L.hitCols), dmg = {};
    for (const x of L.hits) dmg[x[C.src]] = (dmg[x[C.src]] || 0) + (x[C.dmg] > 0 ? x[C.dmg] : 0);
    return L.units.filter(u => u.team === 0 && u.hero > 0 && !u.summoner && u.player)
      .map(u => ({ uid: u.uid, name: u.name, known: !!heroOf(u, HD), dmg: dmg[u.uid] || 0 })).sort((a, b) => b.dmg - a.dmg);
  }

  /* ---------- build: one hero's setup ---------- */
  function perkBoard(L, u, h, notes) {
    const b = { t1: [], t2: [], g: {} }, P = h.perks || {}, p = u.perks || [];
    for (let i = 0; i + 2 < p.length; i += 3) {
      const tier = p[i], k = p[i + 1], sid = p[i + 2];
      if (tier === 1 || tier === 2) {  // (tier, index in the hero's list, perk skill)
        const byIdx = (P['t' + tier] || [])[k], byName = (L.skills || {})[sid];
        const nm = byName && (P['t' + tier] || []).includes(byName) ? byName : byIdx;
        if (nm) b['t' + tier].push(nm); else notes.push(`${h.name}: T${tier} perk ${sid} is not in the hero data`);
      } else if (tier === 3) b.g['t3s' + (Math.floor(k / 2) + 1)] = k % 2 ? 'd' : 'l';
      else if (tier === 5) b.g.t5 = k ? 'd' : 'l';
    }
    return b;
  }
  function lineStat(L, o, v) {
    const t = (L.opts || {})[o + ':' + v] || '';
    if (/^ATK \+[\d.]+%$/.test(t)) return ['atk', v / 1000];
    if (/^Crit DMG \+[\d.]+%$/.test(t)) return ['cdmg', v / 1000];
    if (/^Penetration \+\d+$/.test(t)) return ['pen', v];
    if (/^Crit \+\d+$/.test(t)) return ['crit', v];
    return null;
  }
  function gearOf(L, u, h) {
    const { RD } = D(), g = { atk: {}, crit: {}, pen: 0, critPts: 0, uw: null, ut: {}, sw: null, art: null, runes: [], tm: [], tmItems: [], unmapped: [] };
    const add = (o, k, v) => { o[k] = +((o[k] || 0) + v).toFixed(6); }, items = L.items || {};
    for (const r of u.gear || []) {
      const [slot, item, , star, , swGrade, swRf] = r, trip = [];
      for (let i = 7; i + 2 < r.length; i += 3) trip.push([r[i], r[i + 1], r[i + 2]]);
      if (slot >= 101 && slot <= 105) {  // rune page
        const rd = RD.runes.find(x => x.id === item); let roll = 0;
        if (rd && rd.kind === 'blasphemy') { const k = Object.keys(rd.roll)[0], st = trip.find(t => t[0] === 5); if (st) roll = RD.pct.includes(k) ? st[2] / 10 : st[2]; }
        g.runes[slot - 101] = { id: item, roll, known: !!rd };
        continue;
      }
      const part = GEARSLOT[slot];
      if (part === 'weapon') {
        if (item === 1000 + h.id || item === h.id) g.uw = { star }; else g.unmapped.push(`weapon ${items[item] || item} is not the UW`);
        if (swGrade || swRf) g.sw = { grade: swGrade, reinforce: swRf };
      }
      if (part === 'ut') { const n = Math.floor(item / 1000) - 100; if (n >= 1 && n <= 4 && item % 1000 === h.id) g.ut[n] = { star, item }; else g.unmapped.push(`treasure ${items[item] || item}`); }
      if (part === 'artifact') g.art = { name: items[item], star, item };
      if (['a1', 'a2', 'acc', 'orb'].includes(part) && /Perseverance|Hope|Authority/.test(items[item] || '')) g.tmItems.push(items[item]);
      for (const [kind, o, v] of trip) {
        if (kind === 9 || kind === 0) continue;  // closed lines; fixed options (the UW/UT/artifact effects are the hero board's)
        if (kind === 4) continue;  // a gem socketed in the item
        if (kind === 3) { g.tm.push(v % 1000); continue; }  // TM line: option value = 810P0LL, LL = TM_LINES id
        const s = lineStat(L, o, v); if (!s) continue;
        const [k, val] = s;
        const fld = part === 'ut' ? 'ut' + (Math.floor(item / 1000) - 100) : part === 'weapon' ? null : part + (kind === 2 ? 'Ench' : 'Line');
        if (!fld) continue;
        if (k === 'atk') add(g.atk, fld, val); else if (k === 'cdmg') add(g.crit, fld, val);
        else if (k === 'pen') g.pen += val; else if (k === 'crit') g.critPts += val;
      }
    }
    return g;
  }
  function board(L, u, h, forSup, notes) {
    const pk = perkBoard(L, u, h, notes), g = gearOf(L, u, h), n = {};
    h.mods.forEach((m, i) => {
      if (m.src === 'uw' && g.uw) n[i] = g.uw.star + 1;
      const ut = /^ut(\d)$/.exec(m.src); if (ut && g.ut[ut[1]]) n[i] = g.ut[ut[1]].star + 1;
      if (forSup && m.src === 'skill') n[i] = 1;
    });
    return { pk, g, n };
  }
  // skill books per slot: logged by the meter from 0.1.22 (grow), else the highest book skill the hero cast
  function booksOf(L, u) {
    const b = {};
    if (Array.isArray(u.grow) && u.grow.length >= 6) { for (let s = 1; s <= 4; s++) b[s] = u.grow[1 + s]; return { b, from: 'log' }; }
    const cc = idx(L.castCols || ['ms', 'uid', 'skill', 'slot']), mine = new Set((L.casts || []).filter(c => c[cc.uid] === u.uid).map(c => c[cc.skill]));
    for (let s = 1; s <= 4; s++) { const base = u.slots && u.slots[s]; if (!base) continue; let k = 0; for (let j = 1; j <= 3; j++) if (mine.has(base + j)) k = j; b[s] = k; }
    return { b, from: 'casts' };
  }
  const bossOf = L => L.units.find(u => u.boss && u.team !== 0);
  function bossVariant(L, notes) {
    const { BD } = D(), boss = bossOf(L); if (!boss) return {};
    const b = BD.bosses.find(x => x.name === boss.name) || BD.bosses.find(x => x.name.startsWith(boss.name + ' ') || boss.name.includes(x.name));
    if (!b) { notes.push(`boss ${boss.name} is not in the calculator's boss list`); return { boss }; }
    const ac = idx(L.ampCols), a0 = ((L.amps || {})[boss.uid] || [])[0];
    const lv = (RAID_LV[L.chapter] || {})[L.dungeon];
    let v = lv && b.variants.find(x => x.label === 'Stage ' + lv);
    if (!v && b.variants.length === 1) v = b.variants[0];
    if (!v && a0) v = b.variants.find(x => x.level === boss.level && (x.pdef === a0[1 + ac.pdef] || x.mdef === a0[1 + ac.mdef]));
    if (!v) v = b.variants.find(x => x.level === boss.level);
    if (!v) notes.push(`boss ${b.name}: no variant matched (level ${boss.level}); pick it on the Bosses tab`);
    return { boss, b, v };
  }
  const raiderContent = b => {
    if (!b) return '';
    if (b.group === 'World Boss') return { 'Mountain Fortress': 'wb1', Protianus: 'wb2', Xanadus: 'wb3' }[b.name] || '';
    if (b.group === 'Shakmeh') return 'shakmeh'; if (b.group === 'Dragon Raid') return 'dragon';
    if (b.group === 'Raid') return /^(Galgoria|Siegfried|Ascalon) Raid$/.test(b.name) ? 'tm' : '';
    if (b.group === 'Guild Conquest') return 'guild'; if (b.group === 'Field Raid') return 'field';
    return '';
  };
  // the skill part a logged hit belongs to: { slot, op } in the hero data
  function partOf(h, skill, sub) {
    for (const want of [sub, skill]) for (const s of h.skills) { const k = s.ops.findIndex(o => o.skill === want); if (k >= 0) return { slot: s.slot, op: k, s }; }
    return null;
  }

  function build(L, uid) {
    const { HD, RD, KR } = D(), notes = [], me = L.units.find(u => u.uid === uid);
    const h = me && heroOf(me, HD); if (!h) throw new Error('hero not in the calculator');
    const team = L.units.filter(u => u.team === 0 && u.hero > 0 && !u.summoner && u.player);
    const B = board(L, me, h, false, notes), bk = booksOf(L, me), C = idx(L.hitCols);
    // the skill that did the most damage
    const by = {};
    for (const x of L.hits) if (x[C.src] === uid && x[C.dmg] > 0) { const p = partOf(h, x[C.skill], x[C.sub]); if (p) { const k = p.slot + ':' + p.op; by[k] = (by[k] || 0) + x[C.dmg]; } }
    const top = Object.entries(by).sort((a, b) => b[1] - a[1])[0];
    const [slot, op] = top ? top[0].split(':').map(Number) : [h.skills[0].slot, 0];
    const S = {};
    S.pick = { hero: h.name, level: me.level, slot, op, book: slot >= 1 && slot <= 4 ? (bk.b[slot] || 0) : 0, stars: me.star || 5, parts: {} };
    if (!me.star) notes.push('Hero stars: not in this log (meter before 0.1.22), 5★ assumed.');
    if (bk.from === 'casts') notes.push('Skill books: read from the book skills the hero cast (meter before 0.1.22), so a book never used shows as missing.');
    S.mods = { hero: h.name, t1: B.pk.t1, t2: B.pk.t2, g: B.pk.g, n: B.n, c: {} };
    S.atk = { ...B.g.atk }; S.crit = { ...B.g.crit };
    S.def = { pen: B.g.pen }; S.hit = { critStat: B.g.critPts / 1000 };
    S.rh = { id: [0, 1, 2, 3, 4].map(i => (B.g.runes[i] || {}).id || 0), roll: [0, 1, 2, 3, 4].map(i => (B.g.runes[i] || {}).roll || 0) };
    B.g.runes.forEach((r, i) => r && !r.known && notes.push(`Rune ${r.id} in slot ${RD.slots[i]} is not in the rune list.`));
    if (B.g.art) { if (KR.ARTIFACTS.find(a => a.n === B.g.art.name)) S.art = { own: { n: B.g.art.name, s: B.g.art.star } }; else notes.push(`Own artifact "${B.g.art.name}" has no damage effect in the calculator.`); }
    // allies: support boards, allies' team artifacts
    const allies = team.filter(u => u !== me), allyBoards = allies.map(u => { const ah = heroOf(u, HD); return ah ? { u, ah, b: board(L, u, ah, true, notes) } : null; }).filter(Boolean);
    const sc = idx(L.sheetCols), sv = (u, c) => u.sheet && u.sheet.length ? u.sheet[sc[c]] : 0;
    S.sup = allyBoards.slice(0, 7).map(({ u, ah, b }) => ({ hero: ah.name, n: b.n, g: b.pk.g, k: {}, c: {}, t1: b.pk.t1, t2: b.pk.t2, stk: {}, enemies: 1, atk: 0, pdef: sv(u, 'pdef'), mdef: sv(u, 'mdef'), hp: sv(u, 'maxhp') }));
    while (S.sup.length < 7) S.sup.push({ hero: '' });
    const arts = [...new Map(allyBoards.map(x => x.b.g.art).filter(a => a && KR.ART_TEAM.has(a.name)).map(a => [a.name, a])).values()];
    S.art = { ...(S.art || {}), ally: arts.slice(0, 4).map(a => ({ n: a.name, s: a.star })) };
    // TM gear: own set and lines, allies' auras and set buffs
    const own = B.g.tm, cnt = id => own.filter(x => x === id).length, allyTM = allyBoards.flatMap(x => x.b.g.tm);
    const allySet = (cls, w) => allyBoards.filter(x => x.ah.class === cls && x.b.g.tmItems.filter(n => n.includes(w)).length >= 4).length;
    S.galg = { set: B.g.tmItems.filter(n => /Perseverance/.test(n)).length >= 4 ? 'auto' : '0', pieces25: allyTM.filter(x => x === 29).length + cnt(29),
      atkAura: allyTM.filter(x => x === 26).length + cnt(26), cdmgAura: allyTM.filter(x => x === 27).length + cnt(27),
      wizSieg: allySet('Wizard', 'Hope'), archSieg: allySet('Archer', 'Hope'), kniSieg: allySet('Knight', 'Hope'), priAsc: allySet('Priest', 'Authority') };
    S.tm = { pieces: Math.min(4, B.g.tmItems.length) || 4 };
    const col9 = { atk: 0, cdmg: 0, amp: 0 }, other = [];
    for (const id of own) { const t = KR.TM_LINES.find(x => x.id === id); if (!t) continue;
      if (['atk', 'cdmg', 'amp'].includes(t.stat) && !t.ramp && !t.until && (!t.on || id === 6)) col9[t.stat] += t.v; else other.push(t.name); }
    S.team = {};
    for (const [k] of KR.TEAM_ROWS) if (k in col9) S.team[k] = KR.defaults().team[k].map((v, i) => i === 9 ? col9[k] : v);
    if (other.length) notes.push('TM lines left for you to set (they depend on timing or a condition): ' + other.join('; ') + '.');
    // boss
    const { boss, b, v } = bossVariant(L, notes), kind = h.dmg === 'magic' ? 'm' : 'p';
    if (b && v) {
      const m = kind === 'm';
      S.def.target = m ? v.mdef : v.pdef;
      S.target = { boss: b.name, kind, defLv: v.level, atkLv: me.level, dmgRed: m ? v.redm : v.redp, weakness: m ? v.weakm : v.weakp,
        tough: (m ? v.toughm : v.toughp) || 0, race: b.group === 'Dragon Raid' ? 'Dragon' : '', defFlat: v[(m ? 'mdef' : 'pdef') + 'Flat'] || 0 };
      S.raider = { content: raiderContent(b) };
      if (b.name === 'Velkazar' && boss) {  // each break: DEF Power -400 for the rest of the fight
        const ac = idx(L.ampCols), rows = (L.amps || {})[boss.uid] || [], k = 1 + ac[kind + 'defpow'];
        if (rows.length) { const first = rows[0][k], last = Math.min(...rows.map(r => r[k])); S.velk = { breaks: Math.max(0, Math.round((first - last) / 400)), brk: 0, start: 0 };
          notes.push(`Velkazar: ${S.velk.breaks} break(s) by the end of the fight, from his logged DEF Power.`); }
      }
    }
    // ATK before battle: the guild skill's flat ATK is 10% of it
    const srcs = L.srcs || [], st = L.partStride || 3; let g10 = 0;
    for (const x of L.hits) { if (x[C.src] !== uid) continue; const p = x[C.parts]; if (!Array.isArray(p)) continue;
      for (let i = 0; i + 2 < p.length; i += st) { const s = srcs[p[i]]; if (s && s[1] === 70000010 && s[2] === 'ATK') g10 = Math.max(g10, p[i + 2]); } }
    if (g10) {
      S.guildAtk = 0.1;
      const pre = Math.round(g10 / 0.1), runes = KR.runeTotals(S.rh, RD), pct = Object.values(S.atk).reduce((a, x) => a + x, 0) + runes.atk;
      const Ra = { atk: .125, flat: 1200 };
      S.atk.base = Math.round((pre - Ra.flat) / (1 + Ra.atk) / (1 + pct)); S.atk.uw = 0; S.atk.sw = 0; S.atk.accAtk = 0;
      S.raider = { ...(S.raider || {}), atk: Ra.atk, flat: Ra.flat };
      notes.push(`Flat ATK: the log has ATK before battle (${pre.toLocaleString('en-US')}, from the guild buff), not its parts. It is put in Base ATK, with UW/SW/accessory ATK at 0 and Raider Growth at max.`);
    } else notes.push('Flat ATK (base, UW, SW, accessory): not in the log, left as they were set.');
    if (B.g.sw) notes.push(`Soul weapon: advancement ${B.g.sw.grade}, Ether +${B.g.sw.reinforce}. Its battle toggles on Hero modifiers are left for you.`);
    if (B.g.unmapped.length) notes.push('Not used: ' + B.g.unmapped.join('; ') + '.');
    if (sv(me, 'pdef')) Object.assign(S.mods, { pdef: sv(me, 'pdef'), mdef: sv(me, 'mdef'), hp: sv(me, 'maxhp') });
    const ws = team.filter(u => u.sheet && u.sheet.length);
    if (ws.length > 1) S.top = { p: +ws.every(u => sv(u, 'patk') <= sv(me, 'patk')), m: +ws.every(u => sv(u, 'matk') <= sv(me, 'matk')), low: +ws.every(u => sv(u, 'maxhp') >= sv(me, 'maxhp')) };
    return { S, notes, hero: h.name, boss: b ? b.name + (v ? ' ' + v.label : '') : boss ? boss.name : '' };
  }

  /* ---------- hits: replay each logged hit through the calculator ---------- */
  // the log has the attenuated pierce/toughness; the calculator applies the curve itself, so turn it back
  function invAtt(KR, v) {
    if (v <= 450) return v; if (v >= 899.999) return 1e7;
    let lo = 450, hi = 1e7; for (let k = 0; k < 200; k++) { const m = (lo + hi) / 2; if (KR.penCurve(m) * 1000 >= v) hi = m; else lo = m; }
    return hi;
  }
  const rowAt = (rows, ms) => { let r = null; if (rows) for (const x of rows) { if (x[0] <= ms) r = x; else break; } return r; };
  function hitKind(L, C, x, src) {
    const f = x[C.flags];
    if (f & F.BaseAttack) return 'aa';
    if ((f & F.Dot) || x[C.state] !== -1) return 'dot';
    if (src && src.hero && x[C.skill] > 100000 && (f & F.Unavoidable) && (f & F.NoCrit)) return 'xfer';  // Casket / Stone share
    return 'skill';
  }
  const MODLAB = new Set(['DMG vs bosses', 'DMG vs race', 'DMG vs debuffed', 'Next auto DMG', 'DMG modifier', 'DMG dealt+']);
  function partSums(L, C, x) { const p = x[C.parts] || [], st = L.partStride || 3, o = {}; for (let i = 0; i + 1 < p.length; i += st) { const s = L.srcs[p[i]]; if (s) o[s[2]] = (o[s[2]] || 0) + p[i + 1] / 1e6; } return o; }

  function hitInput(L, i, books) {
    const { HD, KR } = D(), C = idx(L.hitCols), x = L.hits[i], units = L._u || (L._u = Object.fromEntries(L.units.map(u => [u.uid, u])));
    const src = units[x[C.src]], tgt = units[x[C.tgt]], flags = x[C.flags], dmg = x[C.dmg], raw = x[C.raw];
    if (!src || !tgt || src.team !== 0 || tgt.team === 0 || !(dmg > 1) || !(raw > 0) || (flags & (F.Dodged | F.Immune))) return null;
    const sc = idx(L.sheetCols), ac = idx(L.ampCols), P = flags & F.Phys ? 'p' : 'm', k = hitKind(L, C, x, src), why = [];
    const series = (L.sheets || {})[src.uid];
    let sh, exact = false;
    if (series && series.length) { const r = rowAt(series, x[C.ms]) || series[0]; sh = r.slice(1); exact = true; } else sh = src.sheet;
    if (!sh || !sh.length) return null;
    const ar = rowAt((L.amps || {})[tgt.uid], x[C.ms]); if (!ar) return null;
    const a = n => ar[1 + ac[P + n]], s = n => sh[sc[n]];
    let cdmg = s(P + 'cdmg'), ap = s(P + 'dmg'), skillMult = s('skilldmg');
    if (!exact) {  // old log: move the end-of-fight stats to this hit with the logged buff shares
      const last = L._last || (L._last = (() => { const m = {}; L.hits.forEach((h, j) => { m[h[C.src]] = j; }); return m; })());
      const ps = partSums(L, C, x), pr = partSums(L, C, L.hits[last[src.uid]]), d = lab => Math.exp((ps[lab] || 0) - (pr[lab] || 0));
      if (flags & F.Crit) cdmg = Math.floor((2000 + cdmg + a('cweak')) * d('Crit DMG') - 2000 - a('cweak'));
      ap = Math.floor((1000 + ap) * d('DMG dealt') - 1000);
      if (k !== 'aa') skillMult = Math.floor((1000 + skillMult) * d('Skill DMG') - 1000);
      why.push('stats from the end of the fight, moved to this hit by its buffs (log before 0.1.22)');
    }
    // damage modifiers: every one that ran on the hit (meter 0.1.23 on), else the buff ones the hit's parts show
    let mods = 0; const ml = C.modln != null ? x[C.modln] : null;
    if (ml != null) mods = ml / 1e6; else { const ps = partSums(L, C, x); for (const lab in ps) if (MODLAB.has(lab)) mods += ps[lab]; if (exact) why.push('damage modifiers: only buffs logged'); }
    // block: × (1000 − min(500 + the target's block power, 1000)) / 1000. DefaultBlockPower 500 is read off logged
    // blocked hits (Tersio: physical ×0.5 with block power 0, magic ×0.131 with 369); MaxBlockPower 1000 is the code's default
    let block = 1;
    if ((flags & F.Blocked) && !(flags & F.IgnBlock) && ac[P + 'block'] != null) block = (1000 - Math.min(500 + Math.max(0, a('block')), 1000)) / 1000;
    const h = heroOf(src, HD), part = h && partOf(h, x[C.skill], x[C.sub]);
    // the skill's own modifiers (books, skill effects) and the stack count: logged from meter 0.1.22, else books from the hero data
    const mr = L.mods && rowAt(L.mods[src.uid + ':' + x[C.sub] + ':' + x[C.op]], x[C.ms]), mc = idx(L.modCols), m = n => mr ? mr[1 + mc[n]] || 0 : 0;
    let book = 0;
    if (mr) book = m('skillR') / 1000;
    else if (part && part.slot >= 1 && part.slot <= 4 && books[part.slot]) { const o = part.s.ops[part.op], bl = o.bk || part.s.books || []; book = bl[books[part.slot] - 1] || 0; }
    if (!mr && exact) why.push('skill modifiers not logged for this part');
    if ((flags & F.Blocked) && block === 1) why.push('blocked (block power not in this log)'); else if (flags & F.Blocked) why.push('blocked');
    if (k === 'dot' && !mr) why.push('damage over time: stacks are not logged');
    if (k === 'xfer') why.push('Casket / Stone share');
    return { x, C, src, tgt, h, part, k, why, exact: exact && !!mr, flags, dmg, raw,
      inp: { crit: !!(flags & F.Crit), ignDef: !!(flags & F.IgnDef), def: ar[1 + ac[P + 'def']], pierce: s(P + 'pierce'), mPierce: m('pierce'), atkLv: src.level, defLv: tgt.level,
        tough: (flags & F.IgnTough) ? 0 : Math.min(a('tough'), L.maxTough || 1000), weak: (flags & F.IgnWeak) ? 0 : a('weak'), cweak: a('cweak'),
        defPow: (flags & F.IgnDefPow) ? 0 : a('defpow'), cdmg: cdmg + m('cdmg'), ap, skillMult, spFlat: m('skillAdd'), idef: s(P + 'idef') + m('idef'), dot: s(P + 'dot') + m('dot'),
        stack: mr ? Math.max(1, m('stack')) : 1, mods: Math.exp(mods) * block, book, atk: x[C.atk] || 1 } };
  }
  // the calculator state for one logged hit: ATK and every stat as logged, skill = the logged base damage
  function hitState(L, i, books) {
    const { KR } = D(), r = hitInput(L, i, books || {}); if (!r) return null;
    const q = r.inp, S = KR.defaults();
    S.raider = { atk: 0, flat: 0, pen: 0, aspd: 0, content: '', step: -1 };
    S.atk.base = q.atk; S.skill = { ...S.skill, name: 'Logged hit', ratio: 0, flat: r.raw };
    S.crit.base = q.cdmg / 1000; // the logged stats go in the TM gear column (9): the page's loader clears columns 0 and 8
    S.team.amp[9] = q.ap / 1000; S.team.dmg[9] = q.mods - 1; S.team.ignoreDef[9] = q.idef / 1000 - 1; S.team.cont[9] = q.dot / 1000 - 1;
    S.def = { ...S.def, target: q.def, pen: invAtt(KR, q.pierce) + q.mPierce, shred: S.def.shred.map(() => 0), flat: 0 };
    S.target = { ...S.target, atkLv: q.atkLv, defLv: q.defLv, defBuff: 0, pctPen: 0, weakness: q.weak / 1000, tough: invAtt(KR, q.tough) / 1000, critTaken: q.cweak / 1000,
      dmgRed: q.defPow / 1000, race: '', defFlat: 0, boss: '', kind: '' };
    S.hit = { ...S.hit, type: r.k === 'aa' ? 'aa' : r.k === 'dot' ? 'dot' : 'skill', crit: q.crit, critAvg: 0, ignoresDef: q.ignDef, stacks: q.stack, skillPower: q.skillMult / 1000, bookPower: q.book, skillPowerFlat: q.spFlat };
    S.rh = { id: [0, 0, 0, 0, 0], roll: [0, 0, 0, 0, 0] };
    // the page needs a picked hero: the logged one, on this part; its hero modifiers stay off (the logged stats hold them)
    S.pick = { ...S.pick, hero: r.h ? r.h.name : S.pick.hero, slot: r.part ? r.part.slot : S.pick.slot, op: r.part ? r.part.op : 0, level: r.src.level, book: 0, hits: 1, stacks: 0, parts: {} };
    S.mods = { ...S.mods, hero: '' }; S.sup = S.sup.map(() => ({ hero: '' }));
    return { S, r };
  }
  function hits(L, uid) {
    const { KR } = D(), C = idx(L.hitCols), me = L.units.find(u => u.uid === uid), books = booksOf(L, me).b, out = [];
    L.hits.forEach((x, i) => {
      if (x[C.src] !== uid) return;
      const st = hitState(L, i, books); if (!st) return;
      const calc = KR.compute(st.S, {}).totalDmg, r = st.r;
      out.push({ i, ms: x[C.ms], skill: x[C.skill], sub: x[C.sub], name: r.k === 'xfer' ? 'Boss share (Casket / Stones)' : r.k === 'aa' ? 'Normal attack' : r.part ? (r.part.slot >= 1 && r.part.slot <= 4 ? 'S' + r.part.slot + ' ' : '') + r.part.s.name : [(L.skills || {})[x[C.sub]], (L.skills || {})[x[C.skill]]].find(s => s && !/^SKILL_NAME_/.test(s)) || 'skill ' + x[C.sub], slot: r.part ? r.part.slot : 0,
        kind: r.k, crit: r.inp.crit, boss: !!r.tgt.boss, tgt: r.tgt.name, dmg: r.dmg, calc, ratio: calc / r.dmg, exact: r.exact, why: r.why });
    });
    return out;
  }
  const api = { parse, heroes, build, hits, hitState, booksOf, F };
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.KR_FIGHT = api;
})(typeof window !== 'undefined' ? window : globalThis);
