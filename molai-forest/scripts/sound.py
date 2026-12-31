#!/usr/bin/env python3
"""Synthesised film sound: weather beds, engines, pass-bys, and quiet music. Royalty-free by construction.

As a library (see starter/soundtrack.py):
    from sound import *
    F = Film(10.0, cuts=[3.92, 6.92], seed=7)
    F.add('rain', F.rain(), -26)
    F.add('music', F.music(chords=[...], melody=[...]), -23.5)
    F.write('mix.wav')
Every builder returns a stereo array of the film's length. `add` sets the level in dBFS RMS,
so balancing is one number per sound.
"""
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, fftconvolve, lfilter, sosfilt

SR = 48000
bp = lambda x, a, b, o=2: sosfilt(butter(o, [a, b], 'band', fs=SR, output='sos'), x)
lp = lambda x, f, o=2: sosfilt(butter(o, f, 'low', fs=SR, output='sos'), x)
hp = lambda x, f, o=2: sosfilt(butter(o, f, 'high', fs=SR, output='sos'), x)
rms1 = lambda x: x / (np.sqrt(np.mean(np.square(x))) + 1e-12)
db = lambda d: 10 ** (d / 20)
midi = lambda m: 440 * 2 ** ((m - 69) / 12)


def pan(x, p):
    """p: -1 left .. 1 right, a number or an array."""
    a = (np.clip(p, -1, 1) + 1) * np.pi / 4; return np.stack([x * np.cos(a), x * np.sin(a)]) * 1.414


def put(buf, x, at, gain=1.):
    i = max(0, int(at * SR)); e = min(buf.shape[-1], i + x.shape[-1])
    if i < e: buf[..., i:e] += x[..., :e - i] * gain


def reverb(x, seconds=1.2, bright=4000, pre=.03, seed=1):
    r = np.random.default_rng(seed); n = int(seconds * SR); env = np.exp(-6.9 * np.arange(n) / n); out = []
    for c in range(2):
        h = np.concatenate([np.zeros(int(pre * SR)), lp(r.standard_normal(n) * env, bright)]); h /= np.sqrt(np.sum(h ** 2)); y = x if x.ndim == 1 else x[c]; out.append(fftconvolve(y, h)[:y.size])
    return np.stack(out)


class Film:
    def __init__(self, seconds, cuts=(), seed=7):
        self.D = seconds; self.N = int(SR * seconds); self.t = np.arange(self.N) / SR; self.cuts = list(cuts); self.R = np.random.default_rng(seed); self.stems = {}

    noise = lambda s, n=None: s.R.standard_normal(n or s.N)

    def curve(s, *points):
        """Automation from (time, value) pairs."""
        return np.interp(s.t, [p[0] for p in points], [p[1] for p in points])

    def drift(s, hz, lo=0., hi=1.):
        k = int(s.D * hz) + 4; return np.interp(s.t * hz, np.arange(k), s.R.random(k)) * (hi - lo) + lo

    def by_shot(s, *values):
        """One value per shot, switching at the cuts. Changing level and tone here is what makes a cut feel real."""
        out = np.full(s.N, float(values[0]))
        for c, a, b in zip(s.cuts, values, values[1:]): out += (b - a) / (1 + np.exp(np.clip(-(s.t - c) / .005, -60, 60)))
        return out

    # ---- weather and place
    def rain(s, drops=210, plips=12):
        bed = np.stack([.62 * rms1(bp(s.noise(), 700, 9500, 1)) + .38 * rms1(bp(s.noise(), 2600, 13500, 1)) for _ in range(2)]) * s.drift(.8, .88, 1.04); d = np.zeros((2, s.N))
        for _ in range(int(drops * s.D)):
            n = int(s.R.uniform(.004, .016) * SR); v = np.arange(n) / SR; x = np.sin(2 * np.pi * s.R.uniform(1500, 7200) * v) * np.exp(-v * s.R.uniform(350, 900)) + .5 * s.R.standard_normal(n) * np.exp(-v * 1200); put(d, pan(x, s.R.uniform(-1, 1)), s.R.random() * s.D, s.R.random() ** 3)
        for _ in range(int(plips * s.D)):
            n = int(.05 * SR); v = np.arange(n) / SR; f = s.R.uniform(650, 1500); put(d, pan(np.sin(2 * np.pi * (f * v + f * 3.2 * v * v)) * np.exp(-v * 95), s.R.uniform(-.9, .9)), s.R.random() * s.D, .9 * s.R.random() ** 2)
        return bed + d * 1.9

    def wind(s, lo=90, hi=620): return np.stack([rms1(bp(s.noise(), lo, hi)) * s.drift(1.6, .5, 1.2) for _ in range(2)])
    def wet_tyres(s): return pan(rms1(bp(s.noise(), 1300, 7200)) * s.drift(9, .75, 1.15), 0) + .35 * np.stack([rms1(bp(s.noise(), 900, 4200)) for _ in range(2)])
    def crickets(s, f=4300, rate=2.3):
        g = (np.sin(2 * np.pi * rate * s.t) > .2) * (.5 + .5 * np.sin(2 * np.pi * 42 * s.t)); x = np.sin(2 * np.pi * f * s.t) * lp(g, 160); return pan(x, -.5) + pan(np.roll(x, int(.21 * SR)) * .7, .6)
    def bird(s, at, notes=((2350, 2600, .16), (2900, 2750, .12), (2450, 2300, .22)), where=-.55):
        b = np.zeros(s.N)
        for f0, f1, d in notes:
            n = int(d * SR); v = np.linspace(0, 1, n); f = f0 + (f1 - f0) * v + 18 * np.sin(2 * np.pi * 6 * v * d); put(b, np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * v) ** .7, at); at += d + .03
        return pan(b, where) * .35 + reverb(b, 1.6, 6000, .05, 20) * .8
    def hum(s, f=50): return pan(sum(np.sin(2 * np.pi * f * k * s.t) / k for k in (2, 3, 4, 6, 8)), 0)

    # ---- machines
    def engine(s, firing, load=None, body=((62, 26, 1.), (98, 34, 1.05), (171, 46, .75), (262, 62, .52), (415, 90, .32), (690, 130, .17), (1150, 190, .08))):
        """One pulse per firing stroke through exhaust resonances. firing: Hz curve.
        ~22 = slow single-cylinder thump, 40 = small bike, 80+ = car. body: (Hz, damping, gain)."""
        f = np.broadcast_to(np.asarray(firing, float), (s.N,)); l = np.broadcast_to(np.asarray(1. if load is None else load, float), (s.N,)); e = np.zeros(s.N + SR); k = np.zeros(s.N + SR); tm = 0.
        while tm < s.D:
            i = min(int(tm * SR), s.N - 1); n = int(.075 * SR); u = np.arange(n) / SR; p = sum(g * np.sin(2 * np.pi * fr * (1 + .012 * s.R.standard_normal()) * u + s.R.random() * .35) * np.exp(-dc * u) for fr, dc, g in body)
            put(e, (p + lp(s.R.standard_normal(n), 1700) * np.exp(-95 * u) * .55) * np.minimum(1, u * 900), tm, l[i] * (1 + .13 * s.R.standard_normal()))
            for q in (.21, .46, .71): m = int(.012 * SR); put(k, bp(s.R.standard_normal(m), 2300, 6200) * np.exp(-480 * np.arange(m) / SR), tm + q / f[i], s.R.uniform(.5, 1))
            tm += 1 / f[i] * (1 + .018 * s.R.standard_normal())   # the unevenness is what stops it sounding like a synth
        return rms1(np.tanh(rms1(e[:s.N]) * .85)) + .10 * rms1(k[:s.N])

    def pass_by(s, at, speed=20., closest=2.3, side=1, firing=38., until=None):
        """A vehicle going past the camera at time `at` (s), closing at `speed` (m/s): Doppler, 1/r level, wet whoosh."""
        z = speed * (s.t - at); r = np.sqrt(z ** 2 + closest ** 2); dop = 343 / (343 + np.gradient(r) * SR); ph = 2 * np.pi * np.cumsum(dop * firing) / SR
        eng = sum(a * np.sin(k * ph + p) for k, a, p in [(1, .9, 0), (2, 1, 1.1), (3, .7, .4), (4, .5, 2.), (6, .35, .8), (8, .2, .1), (.5, .5, .3)]) * (1 + .25 * np.sin(ph / 3)) + .6 * lp(s.noise(), 700)
        wh = rms1(bp(s.noise(), 350, 5200, 1)) * (closest / r) ** 1.7 + .8 * rms1(lp(s.noise(), 240)) * np.exp(-((s.t - at - .05) / .16) ** 2); m = rms1(eng) * (closest / r) ** 1.05 * .9 + wh * 1.25
        if until: m = m * np.clip((until - s.t) / .02, .12, 1)
        return pan(m, side * np.clip(np.where(z < 0, .25 + .75 * np.exp(np.minimum(z, 0) / 9), .95), -1, 1)) + reverb(m, .7, 2400, .05, 8) * .2

    def horn(s, blasts, chord=(349.2, 440., 523.3), where=.35, echo=True):
        x = np.zeros(s.N); ph = 2 * np.pi * s.t
        for a, b in blasts: x += np.clip((s.t - a) / .018, 0, 1) * np.clip((b - s.t) / .05, 0, 1) * sum(np.sin(k * f * ph * (1 + .0012 * (k % 3))) / k ** 1.05 for f in chord for k in range(1, 9))
        x = lp(np.tanh(x * .45), 2700); x /= np.max(np.abs(x)) + 1e-9; o = pan(x, where) * .55 + reverb(x, 1.7, 2200, .09, 12) * .75
        if echo:
            for d, g in ((.31, .2), (.58, .11)): q = np.zeros(s.N); put(q, lp(x, 1500), d); o += pan(q, -.5) * g
        return o

    def hit(s, at, f=36.7, decay=1.6):
        """Riser into a soft sub drop: marks a cut or reveal."""
        up = rms1(lp(s.noise(), 150)) * np.exp(-np.clip(at - s.t, 0, 99) / .35) * (s.t < at) * .18; q = np.clip(s.t - at, 0, None); return pan(up + (s.t >= at) * np.sin(2 * np.pi * f * q) * np.exp(-q * decay), 0)

    # ---- music
    def pluck(s, m, d=2.6):
        f = midi(m); P = int(SR / f - .5); x = lp(s.R.standard_normal(P), 3800 if m > 60 else 2600, 1); n = int(d * SR); e = np.zeros(n); e[:P] = x - x.mean(); c = .9975 if m < 60 else .9955; a = np.zeros(P + 2); a[0] = 1; a[P] = a[P + 1] = -c * .5
        y = lfilter([1.], a, e); return hp(y / np.max(np.abs(y)) * np.minimum(1, np.arange(n) / 60) * np.clip((n - np.arange(n)) / (SR * .4), 0, 1), 90, 1)

    def pad(s, m, d):
        n = int((d + .9) * SR); v = np.arange(n) / SR; return np.stack([sum(np.sin(2 * np.pi * k * midi(m + dt * (1 if c else -1)) * v + c + dt * 40) / k ** 1.9 for dt in (-.055, 0., .06) for k in range(1, 6)) for c in range(2)]) * np.minimum(1, v / .75) * np.clip((d + .9 - v) / .9, 0, 1)

    def flute(s, m, d, slide=None):
        n = int((d + .12) * SR); v = np.arange(n) / SR; f = midi(m) + ((midi(slide) - midi(m)) * np.exp(-v / .045) if slide else 0); late = np.clip((v - .22) / .35, 0, 1); p = 2 * np.pi * np.cumsum(f * (1 + late * .0075 * np.sin(2 * np.pi * 5.1 * v))) / SR
        x = np.sin(p) + .30 * np.sin(2 * p) + .11 * np.sin(3 * p) + .035 * np.sin(4 * p) + bp(s.R.standard_normal(n), 1400, 5200, 1) * .10 + .25 * bp(s.R.standard_normal(n), midi(m) * .92, midi(m) * 1.08)
        return x * np.minimum(1, v / .07) * np.clip((d + .12 - v) / .14, 0, 1) * (1 + .1 * late * np.sin(2 * np.pi * 5.1 * v + .6))

    def music(s, chords, melody=(), beat=.375, plucks=True):
        """chords: [(start, end, [midi, ...])], one per shot works well. melody: [(time, midi, seconds, gain, slide_from)].
        Pick `beat` so notes land on the cuts: (cut2 - cut1) / 8."""
        b = np.zeros((2, s.N + 4 * SR))
        for a, e, ns in chords:
            for m in ns: put(b, s.pad(m, e - max(0, a - .25)), max(0, a - .25), .065)
            up = sorted(ns)[1:] or list(ns); pat = [sorted(ns)[0], *up, *up[-2:0:-1]]
            if plucks:
                for j in range(int(np.ceil((e - a) / beat - 1e-6))): put(b, pan(s.pluck(pat[j % len(pat)]), (-.3, .3)[j % 2]), max(0, a + j * beat + s.R.normal(0, .004)), .95 if j % 8 == 0 else .62)
                put(b, pan(s.pluck(sorted(ns)[0] - 12, 3.4), 0), a, .85)
        for n in melody: at, m, d, g, sl = (*n, *(1., None))[:5] if len(n) < 5 else n; put(b, pan(s.flute(m, d, sl), .12), at, .30 * g)
        b = b[:, :s.N]; return b + reverb(b, 2.3, 4800, .03, 40) * .42

    # ---- mix
    def add(s, name, x, level, gain=1.):
        """level: dBFS RMS. gain: number or automation curve applied after levelling."""
        s.stems[name] = rms1(x if x.ndim == 2 else pan(x, 0)) * db(level) * gain; return s

    def write(s, path, drive=1.28, fade=.75):
        m = sum(s.stems.values()) * np.minimum(1, s.t / .12) * np.clip((s.D - s.t) / fade, 0, 1) ** .8; m = hp(m, 28); pk = np.max(np.abs(m)); m = np.tanh(m * drive) / 1.12
        wavfile.write(path, SR, (np.clip(m, -1, 1).T * 32767).astype(np.int16)); print(f'{path}: peak before limiting {pk:.2f}' + ('  <- too hot, lower the loudest stem' if pk > 1.6 else ''))
        for k, v in s.stems.items(): e = np.sqrt(np.mean(v ** 2, 0)); w = SR // 10; q = [np.sqrt(np.mean(e[i:i + w] ** 2)) for i in range(0, s.N - w + 1, w)]; print(f'  {k:10s} {20 * np.log10(np.sqrt(np.mean(v ** 2)) + 1e-9):6.1f} dB   loudest at {np.argmax(q) / 10:.1f} s')
