#!/usr/bin/env python3
"""Bake tileable PBR textures with nothing but numpy, scipy and Pillow.

  python3 make_textures.py OUT_DIR [--size 1024] [--seed 7]

Writes <name>_col.jpg, _rgh.jpg, _nor.jpg for asphalt, ground, rock, rust, concrete, plus
surface.png: R = cracks, G = broad tone variation, B = puddle height. The shaders lean on
surface.png for wear, dirt, rust masks and wetness, so it is always needed. The five colour
sets are stand-ins: scanned sets (see references/assets.md) look better and use the same names.
"""
import argparse, os
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('out'); ap.add_argument('--size', type=int, default=1024); ap.add_argument('--seed', type=int, default=7)
a = ap.parse_args(); os.makedirs(a.out, exist_ok=True); N = a.size; SD = a.seed


def fbm(n, beta, seed, lo=1, stretch=(1, 1)):
    """Seamless fractal noise in 0..1 (random phases with a power-law spectrum)."""
    r = np.random.default_rng(SD * 1000 + seed); f = np.fft.fftfreq(n) * n
    k = np.hypot(f[None, :] * stretch[0], f[:, None] * stretch[1]); k[0, 0] = 1
    s = np.fft.fft2(r.standard_normal((n, n))) * k ** -beta * (k >= lo); s[0, 0] = 0
    x = np.real(np.fft.ifft2(s)); return np.clip(.5 + (x - x.mean()) / x.std() * .2, 0, 1)


def cells(n, count, seed, warp=0.):
    """Seamless Voronoi: nearest distance, gap to the second nearest, and the cell id."""
    yy, xx = np.mgrid[0:n, 0:n] / n
    if warp: xx = xx + (fbm(n, 1.7, seed + 50) - .5) * warp; yy = yy + (fbm(n, 1.7, seed + 51) - .5) * warp
    s = np.random.default_rng(SD * 1000 + seed).random((count, 2)); S = np.concatenate([s + [i, j] for i in (-1, 0, 1) for j in (-1, 0, 1)])
    d, i = cKDTree(S).query(np.stack([xx % 1, yy % 1], -1).reshape(-1, 2), k=2, workers=-1)
    return d[:, 0].reshape(n, n), (d[:, 1] - d[:, 0]).reshape(n, n), (i[:, 0] % count).reshape(n, n)


def normal(h, strength):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * strength * N / 1024; dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * strength * N / 1024
    v = np.stack([-dx, dy, np.ones_like(h)], -1); return v / np.linalg.norm(v, axis=-1, keepdims=True) * .5 + .5


def save(name, col, rough, h, strength):
    im = lambda x: Image.fromarray((np.clip(x, 0, 1) * 255).astype('uint8'))
    im(col).save(f'{a.out}/{name}_col.jpg', quality=93); im(np.repeat(rough[..., None], 3, -1)).save(f'{a.out}/{name}_rgh.jpg', quality=92); im(normal(h, strength)).save(f'{a.out}/{name}_nor.jpg', quality=94)


ramp = lambda t, *c: np.stack([np.interp(t, np.linspace(0, 1, len(c)), [x[i] for x in c]) for i in range(3)], -1)
rnd = lambda ids, seed: np.random.default_rng(seed).random(ids.max() + 1)[ids]

# --- surface.png: cracks / tone / puddles
M = N * 2; _, e1, _ = cells(M, 1500, 1, .05); _, e2, _ = cells(M, 26, 2, .05)
crack = np.maximum(np.clip(1 - e1 / .0040, 0, 1) * np.clip((fbm(M, 1.5, 5) - .56) * 9, 0, 1), np.clip(1 - e2 / .0032, 0, 1) * np.clip((fbm(M, 1.1, 6) - .36) * 7, 0, 1))
crack = np.clip(gaussian_filter(crack, .8, mode='wrap') * 1.35, 0, 1)
Image.fromarray((np.stack([crack, fbm(M, 1.35, 7), fbm(M, 1.9, 8)], -1) * 255).astype('uint8')).save(f'{a.out}/surface.png')

# --- asphalt: stones set in dark binder
d, e, i = cells(N, 5200, 11); d2, e_, i2 = cells(N, 15000, 12); st = np.clip(e / .006, 0, 1) * (rnd(i, 1) > .35); s2 = np.clip(e_ / .004, 0, 1) * (rnd(i2, 2) > .5) * .55
h = np.maximum(st * (.5 + .5 * rnd(i, 3)), s2) + .25 * fbm(N, 1., 13); t = np.clip(.18 + .42 * np.maximum(st * rnd(i, 4), s2 * rnd(i2, 5)) + .22 * (fbm(N, 1.1, 14) - .5), 0, 1)
save('asphalt', ramp(t, (.07, .07, .075), (.21, .21, .215), (.42, .41, .39)), .88 - .22 * st, h, 2.6)
# --- ground: moss, grass litter, soil showing through
f1, f2 = fbm(N, 1.15, 21), fbm(N, .75, 22); bl = sum(np.clip(fbm(N, .6, 23 + q, stretch=s) - .62, 0, 1) for q, s in enumerate([(1, 6), (6, 1), (3, 5)])) * 3
t = np.clip(.55 * f1 + .45 * f2 + .30 * bl, 0, 1); soil = np.clip((fbm(N, 1.5, 27) - .60) * 6, 0, 1)[..., None]
save('ground', ramp(t, (.05, .06, .02), (.17, .20, .06), (.42, .41, .16)) * (1 - soil) + ramp(f2, (.10, .07, .05), (.28, .21, .15)) * soil, .92 - .12 * bl, f1 * .7 + f2 * .7 + bl, 3.0)
# --- rock: cracked, layered faces
_, ed, ic = cells(N, 90, 31, .16); r1 = 1 - np.abs(fbm(N, 1.25, 32, stretch=(1, 2.2)) - .5) * 2; hh = .55 * r1 + .35 * fbm(N, 1.0, 33) + .35 * rnd(ic, 9) - .5 * np.clip(1 - ed / .010, 0, 1)
save('rock', ramp(np.clip(hh * .75, 0, 1), (.13, .12, .12), (.38, .36, .35), (.64, .60, .56)) * (1 + .22 * (fbm(N, 1.6, 34) - .5))[..., None], .74 + .16 * fbm(N, .9, 35), hh, 5.0)
# --- rust: flaking, layered oxide
fl, _, _ = cells(N, 900, 41, .08); b = fbm(N, 1.3, 42); hh = b + .5 * fbm(N, .8, 43) + 5 * fl; t = np.clip(.5 * b + .5 * fbm(N, .9, 44) + 2.2 * (fl - .015), 0, 1)
save('rust', ramp(t, (.13, .05, .03), (.36, .13, .05), (.56, .25, .09), (.66, .38, .18)), .80 + .16 * fbm(N, 1., 45), hh, 2.6)
# --- concrete: form marks, stains, pores
po, _, ip = cells(N, 700, 51); pore = np.clip(1 - po / .0035, 0, 1) * (rnd(ip, 6) > .6); t = np.clip(.45 * fbm(N, 1.6, 52) + .35 * fbm(N, .9, 53) + .2 * fbm(N, 1.2, 54, stretch=(1, 8)), 0, 1)
save('concrete', ramp(t, (.30, .30, .29), (.50, .50, .48), (.66, .65, .62)) * (1 - .6 * pore)[..., None], .84 + .1 * (1 - t), t - pore, 1.8)
print('textures written to', a.out)
