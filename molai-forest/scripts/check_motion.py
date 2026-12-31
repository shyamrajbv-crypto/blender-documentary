#!/usr/bin/env python3
"""Find motion faults that stills hide:  python3 check_motion.py FRAMES_DIR [--cuts 3.92,6.92] [--fps 30]

Reports brightness pulsing, single bad frames and sudden jumps. Run it on the small preview.
A jump at a cut is expected, so list the cuts."""
import argparse, glob
import numpy as np
from PIL import Image
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('dir'); ap.add_argument('--cuts', default=''); ap.add_argument('--fps', type=float, default=30)
a = ap.parse_args(); fs = sorted(glob.glob(a.dir + '/*.png')); assert len(fs) > 8, 'need consecutive frames'
F = np.stack([np.asarray(Image.open(f).convert('L').resize((160, 100), Image.BOX), float) for f in fs]); m = F.mean((1, 2)); cuts = {round(float(c) * a.fps) for c in a.cuts.split(',') if c}
cut = lambda i: any(abs(i - c) <= 1 for c in cuts); bad = 0
for i in range(1, len(fs) - 1):  # a frame unlike both neighbours
    d0, d1, n = np.abs(F[i] - F[i - 1]).mean(), np.abs(F[i + 1] - F[i]).mean(), np.abs(F[i + 1] - F[i - 1]).mean()
    if min(d0, d1) > 2.5 * n + 2 and not cut(i): print(f'frame {i} ({i / a.fps:.2f} s) differs from both neighbours: look at it'); bad += 1
edges = [0, *sorted(cuts), len(fs)]
for s, e in zip(edges, edges[1:]):
    x = m[s + 1:e - 1]
    if len(x) < 12: continue
    k = np.ones(15) / 15; p = np.pad(x, 7, mode='edge'); r = x - np.convolve(p, k, 'valid'); st = np.abs(np.diff(x)).max(); turns = int((np.diff(np.sign(r[np.abs(r) > 2.2])) != 0).sum())
    print(f'{s / a.fps:5.2f}-{e / a.fps:.2f} s  brightness {x.min():.0f}-{x.max():.0f}, biggest step {st:.1f}, pulses {turns}')
    if st > 4: print('   sudden brightness step: a light switching on, or a beam crossing the lens'); bad += 1
    if turns >= 4: print('   pulsing: usually mist or beam density changing too fast around a moving camera'); bad += 1
print('looks steady' if not bad else f'{bad} thing(s) to look at')
