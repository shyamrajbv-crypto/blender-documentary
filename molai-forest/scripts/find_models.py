#!/usr/bin/env python3
"""Find and fetch free, openly licensed 3D models and scanned textures (Objaverse 1.0, on Hugging Face).

  find_models.py search 'motorcycle|motorbike' [--faces 3000-150000] [--textures 1] [--top 25] [--by USER]
  find_models.py get NAME=UID [NAME=UID ...] [--out models]
  find_models.py textures NAME=UID [...] [--out textures]     unpack a scanned texture set for the engine

The first search downloads a catalogue of about 550 MB, kept in ~/.cache/objaverse-catalogue.
Only 'by' and 'cc0' models are listed, because those may be used in published films. 'by' means
the maker must be credited: `get` keeps models/CREDITS.txt up to date, so publish it with the film.
"""
import argparse, gzip, json, os, re, struct, sys, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
BASE = 'https://huggingface.co/datasets/allenai/objaverse/resolve/main/'
C = os.path.expanduser('~/.cache/objaverse-catalogue')


def fetch(rel, dest):
    if os.path.exists(dest): return dest
    os.makedirs(os.path.dirname(dest) or '.', exist_ok=True)
    for wait in (5, 15, 30, 60, 0):
        try: urllib.request.urlretrieve(BASE + rel, dest + '.part'); os.replace(dest + '.part', dest); return dest
        except urllib.error.HTTPError as e:
            err = e
            if e.code not in (429, 500, 502, 503, 504): break
            after = e.headers.get('Retry-After', ''); time.sleep(min(int(after), 300) if after.isdigit() else wait)  # wait as long as the server asks
        except Exception as e: err = e; time.sleep(min(wait, 5))
    sys.exit(f'Could not download {rel}: {err}\nIf this host is blocked, use the built-in textures and procedural props instead.')


def shard(i):
    p = fetch(f'metadata/000-{i:03d}.json.gz', f'{C}/000-{i:03d}.json.gz')
    with gzip.open(p) as f: return json.load(f)


def slim(i):
    s = f'{C}/slim-{i:03d}.json'
    if not os.path.exists(s):
        rows = [[u, m['name'], m['user']['displayName'], m['user']['username'], m.get('license'), m.get('faceCount') or 0, m.get('likeCount') or 0, m.get('animationCount') or 0, (m.get('archives') or {}).get('glb', {}).get('textureCount') or 0] for u, m in shard(i).items()]
        json.dump(rows, open(s, 'w'))
    return json.load(open(s))


def catalogue():
    with ThreadPoolExecutor(4) as ex: return [r for rows in ex.map(slim, range(160)) for r in rows]


def download(pairs, out):
    paths = json.load(gzip.open(fetch('object-paths.json.gz', f'{C}/object-paths.json.gz'))); info = {r[0]: r for r in catalogue()}; got = []
    for p in pairs:
        name, uid = p.split('=', 1)
        if uid not in paths: sys.exit(f'unknown id {uid}')
        r = info[uid]
        if r[4] not in ('by', 'cc0'): sys.exit(f'{name}: licence is {r[4]}, not usable in a published film')
        f = fetch(paths[uid], f'{out}/{name}.glb'); got.append((name, f, r)); print(f'{f}  {os.path.getsize(f) / 1e6:.1f} MB  "{r[1]}" by {r[2]} ({r[4]})')
    c = f'{out}/CREDITS.txt'; old = open(c).read() if os.path.exists(c) else ''
    with open(c, 'a') as fh:
        for name, _, r in got:
            line = f'"{r[1]}" by {r[2]} (https://sketchfab.com/3d-models/{r[0]}), {"CC BY 4.0" if r[4] == "by" else "CC0"}\n'
            if line not in old: fh.write(line)
    return got


ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); sp = ap.add_subparsers(dest='cmd', required=True)
s = sp.add_parser('search'); s.add_argument('pattern'); s.add_argument('--faces', default='500-400000'); s.add_argument('--textures', type=int, default=0); s.add_argument('--top', type=int, default=25); s.add_argument('--by', default='')
for n, d in (('get', 'models'), ('textures', 'textures')): g = sp.add_parser(n); g.add_argument('pairs', nargs='+'); g.add_argument('--out', default=d)
a = ap.parse_args()
if a.cmd == 'search':
    lo, hi = map(int, a.faces.split('-')); rx = re.compile(a.pattern, re.I)
    hits = [r for r in catalogue() if r[4] in ('by', 'cc0') and lo <= r[5] <= hi and r[8] >= a.textures and rx.search(r[1] or '') and (not a.by or a.by.lower() == r[3].lower())]
    for r in sorted(hits, key=lambda r: -r[6])[:a.top]: print(f'{r[0]}  {r[1][:52]:52s} faces {r[5]:>7} tex {r[8]:>2} anim {r[7]} likes {r[6]:>4}  {r[2]}')
    print(len(hits), 'matches')
elif a.cmd == 'get': download(a.pairs, a.out)
else:
    import io
    from PIL import Image
    for name, f, _ in download(a.pairs, '.texture-sources'):
        b = open(f, 'rb').read(); n = struct.unpack('<I', b[12:16])[0]; j = json.loads(b[20:20 + n]); o = 28 + n; m = j['materials'][0]
        def image(slot):
            v = j['bufferViews'][j['images'][j['textures'][slot['index']]['source']]['bufferView']]; q = o + v.get('byteOffset', 0); return Image.open(io.BytesIO(b[q:q + v['byteLength']])).convert('RGB')
        os.makedirs(a.out, exist_ok=True); p = m['pbrMetallicRoughness']; image(p['baseColorTexture']).save(f'{a.out}/{name}_col.jpg', quality=94); image(m['normalTexture']).save(f'{a.out}/{name}_nor.jpg', quality=94)
        g = image(p['metallicRoughnessTexture']).split()[1] if 'metallicRoughnessTexture' in p else Image.new('L', (8, 8), 200); Image.merge('RGB', (g, g, g)).save(f'{a.out}/{name}_rgh.jpg', quality=92); print('  ->', f'{a.out}/{name}_col|nor|rgh.jpg')
    if os.path.exists('.texture-sources/CREDITS.txt'): open(f'{a.out}/CREDITS.txt', 'w').write(open('.texture-sources/CREDITS.txt').read())
