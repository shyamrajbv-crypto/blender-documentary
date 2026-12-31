#!/usr/bin/env python3
"""Contact sheet of rendered frames:  python3 sheet.py FRAMES_DIR OUT.png [--cols 3] [--every 1] [--width 2000]"""
import argparse, glob
from PIL import Image
ap = argparse.ArgumentParser(); ap.add_argument('dir'); ap.add_argument('out'); ap.add_argument('--cols', type=int, default=3); ap.add_argument('--every', type=int, default=1); ap.add_argument('--width', type=int, default=2000)
a = ap.parse_args(); fs = sorted(glob.glob(a.dir + '/*.png'))[::a.every]; assert fs, 'no frames in ' + a.dir
w0, h0 = Image.open(fs[0]).size; w = a.width // a.cols; h = round(w * h0 / w0); s = Image.new('RGB', (w * a.cols, h * -(-len(fs) // a.cols)))
for i, f in enumerate(fs): s.paste(Image.open(f).convert('RGB').resize((w - 4, h - 4), Image.LANCZOS), (i % a.cols * w, i // a.cols * h))
s.save(a.out); print(len(fs), 'frames ->', a.out)
