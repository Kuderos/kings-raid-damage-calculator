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

## Hero picker (optional)

The hero picker fills in a skill's ratio and flat damage from the game's skill
tables. Its data file, `heroes.js`, is not in this repository because it is
datamined game data. To build it yourself:

1. Clone [faberuser/kingsraid-table-data](https://github.com/faberuser/kingsraid-table-data)
   and run its decoders so that `output/` exists.
2. Run `python tools/extract_heroes.py <path to kingsraid-table-data> heroes.js`.
3. Put `heroes.js` next to `index.html`.

Without `heroes.js`, the calculator still works: type the skill values in under
"Fine-tune values".

## Credits

- Dunavin, for the original v1.3 calculator sheet.
- faber ([faberuser](https://github.com/faberuser)), for the damage formula
  research and the decoded game tables.
