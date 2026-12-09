# King's Raid Damage Calculator

This is a web version of Dunavin's King's Raid Damage Calculator v1.3 sheet,
updated to use the game's damage formula from
[faber's research](https://github.com/faberuser/sprk/blob/main/docs/damage-formula.md).

- **[AUDIT.md](AUDIT.md)** checks every damage step and the world boss values
  against faber's research and the game's own tables.
- `engine.js` does all the maths. `index.html` is the calculator page.
- The **legacy mode** reproduces the original sheet's numbers exactly.

## Use it

**Open it online: https://kuderos.github.io/kings-raid-damage-calculator/**

Or download the files and open `index.html` in a browser. Nothing needs to be
installed. Your settings are saved in your browser.

## Bosses tab

The **Bosses** tab lists 50 bosses and 223 stages: World Bosses, Galgoria, Siegfried,
Ascalon and ARCDIM raids, Challenge Raid, Shakmeh, Dragon Raids and Guild Raids. For
each stage it shows the level, P.DEF, M.DEF, DMG reduction, weakness, HP and ATK, plus
the boss effects that change your damage and its skill text. "Use" sends a stage's
numbers to the Damage tab.

The data in `bosses.js` comes from the game's tables, decoded with faber's
[kingsraid-table-data](https://github.com/faberuser/kingsraid-table-data), and is
rebuilt with `python tools/extract_bosses.py <path to kingsraid-table-data> bosses.js`.
Each monster has a small per-star stat bonus that is not decoded yet, so treat DEF as
about ±2%. HP and ATK have not been checked against in-game numbers.

## Hero picker

The hero picker fills in a skill's ratio and flat damage from the game's skill
tables: 101 heroes and 284 damage skills, exact for any hero level and star grade.
Its data, `heroes.js`, comes from the game's tables, decoded with faber's
[kingsraid-table-data](https://github.com/faberuser/kingsraid-table-data). To rebuild
it after a data update, run
`python tools/extract_heroes.py <path to kingsraid-table-data> heroes.js`.

Hit counts are read from the skill text where it gives one; skills that don't say
default to 1 hit, so check that field.

## Credits

- Dunavin, for the original v1.3 calculator sheet.
- faber ([faberuser](https://github.com/faberuser)), for the damage formula
  research and the decoded game tables.
