import sys, json, re
from pathlib import Path
from PIL import Image
lst, dl, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
paths = [l for l in lst.read_text(encoding='utf-8').splitlines() if l.strip()]
groups = {}
for p in paths:  # one sheet per hero; shared T1/T2 perks in one sheet
    key = re.sub(r'[^A-Za-z0-9]+', '-', p.split('/')[1]).strip('-') if p.startswith('heroes/') else 'perks'
    groups.setdefault(key, []).append(p)
out.mkdir(parents=True, exist_ok=True); index = {}
for key, ps in groups.items():
    sheet = Image.new('RGBA', (64 * len(ps), 64), (0, 0, 0, 0))
    for i, p in enumerate(ps):
        im = Image.open(dl / p).convert('RGBA'); im.thumbnail((64, 64), Image.LANCZOS)
        sheet.paste(im, (64 * i + (64 - im.width) // 2, (64 - im.height) // 2)); index[p] = [key, i, len(ps)]
    sheet.save(out / f'{key}.webp', 'WEBP', quality=85, method=6)
(out / 'index.js').write_text('window.KR_ICONS=' + json.dumps(index, separators=(',', ':')) + ';\n', encoding='utf-8')
print(len(groups), 'sheets,', len(index), 'icons')
