import sys, urllib.request, urllib.parse, io
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
lst, dl, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
BASE = 'https://raw.githubusercontent.com/faberuser/kingsraid-data/main/assets/'
def one(p):
    raw = dl / p
    try:
        if not raw.exists():
            raw.parent.mkdir(parents=True, exist_ok=True)
            req = urllib.request.Request(BASE + urllib.parse.quote(p), headers={'User-Agent': 'icon-fetch'})
            raw.write_bytes(urllib.request.urlopen(req, timeout=60).read())
        dst = (out / p).with_suffix('.webp'); dst.parent.mkdir(parents=True, exist_ok=True)
        im = Image.open(io.BytesIO(raw.read_bytes())).convert('RGBA'); im.thumbnail((64, 64), Image.LANCZOS)
        im.save(dst, 'WEBP', quality=85, method=6); return None
    except Exception as e: return f'{p}: {e}'
paths = [l for l in lst.read_text(encoding='utf-8').splitlines() if l.strip()]
with ThreadPoolExecutor(8) as ex: errs = [e for e in ex.map(one, paths) if e]
print(len(paths), 'icons,', len(errs), 'failed'); print('\n'.join(errs[:10]))
