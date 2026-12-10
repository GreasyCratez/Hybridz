#!/usr/bin/env python3
"""Hybridz content generator (GreasyCratez, MIT). Everything is synthesized here from code with fixed seeds:
nothing is sampled or copied from anywhere.  Needs Python 3 + numpy (Pillow only for --sheet).

  python tools/make_content.py            -> Content/Waves, Content/Tables, Content/Samples, user folders
  python tools/make_content.py --sheet    -> also build/content-sheet.png (eyeball sheet)
"""
import os, re, sys, wave, argparse
import numpy as np

SR = 48000
F0 = 440.0 * 2 ** (-9 / 12)          # C4 = 261.6256 Hz
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CONTENT = os.path.join(ROOT, 'Content')
TAU = 2 * np.pi


def write_wav(path, x):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    d = np.round(np.clip(x, -1, 1) * 32767).astype('<i2')
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(d.tobytes())


def read_wav(path):
    with wave.open(path, 'rb') as w:
        assert w.getnchannels() == 1 and w.getsampwidth() == 2 and w.getframerate() == SR
        return np.frombuffer(w.readframes(w.getnframes()), '<i2').astype(float) / 32767


# ----------------------------------------------------------------- cycle / spectrum helpers
def from_c(c, N):
    """x = Re sum_k c_k e^{ik theta}, k=1..len(c), N samples per cycle."""
    s = np.zeros(N // 2 + 1, complex); s[1:len(c) + 1] = c
    return np.fft.irfft(s * (N / 2), N)


def to_c(x, K):
    return 2 * np.fft.rfft(x)[1:K + 1] / len(x)


def S(a):                      # sine-series amplitudes -> complex coefficients
    return -1j * np.asarray(a, float)


def lz(K):                     # Lanczos sigma
    return np.sinc(np.arange(1, K + 1) / (K + 1))


def kk(K):
    return np.arange(1, K + 1)


def norm_frame(x, rms=0.30, peak=0.98):
    x = np.asarray(x, float); x = x - x.mean()
    r = np.sqrt(np.mean(x * x))
    if r < 1e-12:
        return np.zeros_like(x)
    x = x * (rms / r)
    pk = np.abs(x).max()
    if pk > peak:
        x *= peak / pk
    return x


def hs(d, K):
    a = np.zeros(K)
    for k, v in d.items():
        if k <= K: a[k - 1] = v
    return S(a)


def vowel(f0, forms, bws, K, w=(1.0, 0.6, 0.35), tilt=1.0):
    k = kk(K); f = k * f0; g = np.full(K, 0.02)
    for F, B, wt in zip(forms, bws, w):
        g = g + wt / (1 + ((f - F) / B) ** 2)
    return g / k ** tilt


def pulse_c(d, K):
    k = kk(K)
    return (2 / (np.pi * k)) * np.sin(np.pi * k * d) * np.exp(-1j * k * np.pi * d) * lz(K)


# ----------------------------------------------------------------- 1. basic waves
def basic_waves():
    N = 2048; K = 300; k = kk(K); sg = lz(K); out = []
    odd = (k % 2 == 1)
    out.append(from_c(S(sg / k), N))                                            # 1 saw
    out.append(from_c(S(np.where(odd, sg / k, 0)), N))                          # 2 square
    out.append(from_c(S(np.where(odd, sg / k ** 2 * (-1.0) ** ((k - 1) // 2), 0)), N))  # 3 triangle
    out.append(from_c(hs({1: 1}, K), N))                                        # 4 sine
    out.append(from_c(pulse_c(0.25, K), N))                                     # 5 pulse 25
    out.append(from_c(pulse_c(0.125, K), N))                                    # 6 pulse 12.5
    i = np.arange(32)
    def st(v): return np.repeat(np.asarray(v, float), N // 32)
    out.append(st(np.minimum(i, 31 - i)))                                       # 7 4-bit triangle
    v = np.array([15.0] * 8 + [0.0] * 24); v[8] = 8; v[24] = 3                   # 8 pulse w/ glitch
    out.append(st(v))
    out.append(st(i // 2))                                                      # 9 4-bit saw
    sq = (i < 16).astype(float); sq2 = ((i % 16) < 8).astype(float)             # 10 square + octave
    out.append(st(np.round(15 * (0.6 * sq + 0.4 * sq2))))
    out.append(st(np.random.default_rng(11).integers(0, 16, 32)))               # 11 chip buzz
    out.append(from_c(hs({1: 1, 2: 1, 3: .9, 4: .2, 6: .1, 8: .1}, K), N))      # 12 organ1
    out.append(from_c(hs({1: 1, 3: .8, 4: .8, 8: .3}, K), N))                   # 13 organ2 hollow
    out.append(from_c(hs({1: .8, 2: .6, 3: .8, 6: .3, 8: .7}, K), N))           # 14 organ3 bright
    out.append(from_c(hs({1: 1, 2: .18, 3: .06, 4: .04, 7: .32, 14: .2}, K), N))  # 15 e.piano
    out.append(from_c(S(np.where(odd, 1 / k / np.sqrt(1 + (k / 5.0) ** 4), 0)), N))  # 16 dull square
    out.append(from_c(S(vowel(130, (730, 1090, 2440), (80, 90, 120), K)), N))   # 17 ah
    out.append(from_c(S(vowel(130, (530, 1840, 2480), (80, 90, 120), K)), N))   # 18 eh
    a = np.zeros(K)
    for p in range(0, 9):
        for q in range(0, 6):
            h = 2 ** p * 3 ** q
            if h <= K: a[h - 1] += 0.72 ** (p + q)
    out.append(from_c(S(a), N))                                                 # 19 fractal
    out.append(np.repeat(np.random.default_rng(20).uniform(-1, 1, 32), N // 32))  # 20 bit noise
    return [norm_frame(x) for x in out]


# ----------------------------------------------------------------- 2. morphing tables (64 frames x 256)
NF, FN = 64, 256
T = np.linspace(0, 1, NF)
K1 = 100
kh = kk(K1); sg1 = lz(K1)
odd1 = (kh % 2 == 1)
SAW = S(sg1 / kh)
SQR = S(np.where(odd1, sg1 / kh, 0))
TRI = S(np.where(odd1, sg1 / kh ** 2 * (-1.0) ** ((kh - 1) // 2), 0))
SIN = hs({1: 1}, K1)
def ss(x): x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)
def lp2(w, Q=0.707): return 1 / (1 - w ** 2 + 1j * w / Q)
def hp2(w, Q=0.707): return -w ** 2 / (1 - w ** 2 + 1j * w / Q)
def notch(w, Q): return (1 - w ** 2) / (1 - w ** 2 + 1j * w / Q)
def fr(c): return from_c(c, FN)
def band(x): return from_c(to_c(x, K1), FN)
def fine(c, M=2048): return from_c(c, M)
TH = lambda M: np.arange(M) * TAU / M


def tables():
    R = {}
    # 21 BASIC
    segs = [SIN, TRI, SAW, SQR]; fs = []
    for t in T:
        u = t * 3; i = min(int(u), 2); f = u - i
        fs.append(fr(segs[i] * (1 - f) + segs[i + 1] * f))
    R[21] = fs
    R[22] = [fr(pulse_c(0.5 + (0.03 - 0.5) * t, K1)) for t in T]
    R[23] = [band(np.sin(TH(2048) + 8 * t * np.sin(TH(2048)))) for t in T]
    n = np.arange(FN) / FN
    fs = []
    for t in T:
        L = 2 ** (8 - 7 * t)
        fs.append((np.floor(n * L) + 0.5) / L * 2 - 1)
    R[24] = fs
    R[25] = [fr(S(sg1 / kh * np.where(kh % 3 == 0, 1 + 3 * t, 1))) for t in T]
    R[26] = [fr(SAW * (1 + np.exp(1j * kh * TAU * t))) for t in T]
    P30 = pulse_c(0.3, K1)
    R[27] = [fr(P30 * (1 + np.exp(1j * kh * TAU * t))) for t in T]
    def fb(t):
        M = 1024; y = np.zeros(3 * M); th = np.arange(3 * M) * TAU / M; b = 1.6 * t; p = 0.0
        for i in range(3 * M):
            p = np.sin(th[i] + b * p); y[i] = p
        return band(y[2 * M:])
    R[28] = [fb(t) for t in T]
    def fold(x): return 2 * np.abs(2 * ((x / 4 + 0.25) % 1) - 1) - 1
    R[29] = [band(fold((1 + 7 * t) * np.sin(TH(2048)))) for t in T]
    fcs = 100.0 ** T
    R[30] = [fr(SAW * lp2(kh / fc)) for fc in fcs]
    def df(fc):
        x = fine(SAW * lp2(kh / fc), 1024); x = x / (np.abs(x).max() + 1e-9); return band(np.tanh(4 * x))
    R[31] = [df(fc) for fc in fcs]
    R[32] = [fr(SAW * lp2(kh / (2 * 20.0 ** t), 8)) for t in T]
    R[33] = [fr(SQR * hp2(kh / (3 * 10.0 ** t), 6) * notch(kh / (3 * 10.0 ** t * 1.7), 3)) for t in T]
    fs = []
    for t in T:
        a = np.zeros(K1); a[0] = 1
        for j, h in enumerate((4, 5, 6)): a[h - 1] = 0.8 * ss((t - 0.12 * j) / 0.55)
        fs.append(fr(S(a)))
    R[34] = fs
    chords = [(4, 5, 6), (10, 12, 15), (4, 5, 6, 7), (8, 10, 12, 15)]
    def cvec(ch):
        a = np.zeros(K1); a[0] = 0.25
        for h in ch: a[h - 1] = 1
        return a
    fs = []
    for i in range(NF):
        s, j = divmod(i, 16); a = cvec(chords[s])
        if j >= 14 and s < 3: w = (j - 13) / 3.0; a = a * (1 - w) + cvec(chords[s + 1]) * w
        fs.append(fr(S(a)))
    R[35] = fs
    regs = [(1, 0, 0, 0, 0, 0), (1, .9, .8, .2, .1, .1), (1, 0, .8, .8, 0, .3), (.8, .6, .8, 0, .3, .7),
            (.3, 1, .4, .9, .9, .5), (1, 1, 1, 1, .8, .6)]
    hh = (1, 2, 3, 4, 6, 8); fs = []
    for t in T:
        u = t * 5; i = min(int(u), 4); f = u - i
        r = np.array(regs[i]) * (1 - f) + np.array(regs[i + 1]) * f
        fs.append(fr(hs(dict(zip(hh, r)), K1)))
    R[36] = fs
    rng = np.random.default_rng(37); keys = rng.uniform(0, 1, (9, 16)) ** 1.5; keys[:, 0] = np.maximum(keys[:, 0], .5)
    fs = []
    for t in T:
        u = t * 8; i = min(int(u), 7); f = u - i
        a = keys[i] * (1 - f) + keys[i + 1] * f
        a = np.maximum(np.round(a * 7) / 7, 0); a[0] = max(a[0], 1 / 7)
        fs.append(fr(S(np.pad(a, (0, K1 - 16)))))
    R[37] = fs
    mets = [7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59]
    fs = []
    for t in T:
        a = np.zeros(K1); a[0] = 0.6 * (1 - 0.5 * t)
        for j, h in enumerate(mets): a[h - 1] = 0.9 * ss((t * 1.6 - j * 0.09) / 0.4) / (1 + 0.04 * j)
        fs.append(fr(S(a)))
    R[38] = fs
    rng = np.random.default_rng(39); K = 40
    keys = rng.normal(0, 1.1, (9, K)); ph = np.exp(1j * rng.uniform(0, TAU, K)); tilt = kk(K) ** -0.8
    fs = []
    for t in T:
        u = t * 8; i = min(int(u), 7); f = (1 - np.cos(np.pi * (u - i))) / 2
        a = np.exp(keys[i] * (1 - f) + keys[i + 1] * f) * tilt
        fs.append(fr(np.pad(a * ph, (0, K1 - K))))
    R[39] = fs
    OO = ((300, 870, 2240), (70, 80, 120)); AH = ((730, 1090, 2440), (80, 90, 120)); EE = ((270, 2290, 3010), (60, 100, 150))
    fs = []
    for t in T:
        u = t * 2; a, b, f = (OO, AH, u) if u < 1 else (AH, EE, u - 1)
        forms = np.array(a[0]) * (1 - f) + np.array(b[0]) * f; bws = np.array(a[1]) * (1 - f) + np.array(b[1]) * f
        fs.append(fr(S(vowel(130, forms, bws, K1))))
    R[40] = fs
    jb = np.sin(np.pi * kh * 0.2) / kh * sg1
    R[41] = [fr(S(jb * (1 + 7 / (1 + ((kh - (6 + 14 * t)) / 0.7) ** 2)))) for t in T]
    rng = np.random.default_rng(42); rasp = 1 + 0.3 * rng.uniform(-1, 1, K1)
    fs = []
    for t in T:
        F = 300 + 900 * t
        a = kh ** -0.7 * (0.15 + 2.5 / (1 + ((65 * kh - F) / 180) ** 2)) * np.where(odd1, 1, 0.45) * rasp
        fs.append(fr(S(a)))
    R[42] = fs
    fs = []
    for t in T:
        p = 6 + 6 * t
        a = kh ** -1.4 + 2.5 * np.exp(-((kh - p) / 0.8) ** 2); a[0] += 0.5
        fs.append(fr(S(a)))
    R[43] = fs
    base = fine(pulse_c(0.1, K1), 1024); th = TH(1024); fs = []
    for t in T:
        m = 1 + 11 * t; i = int(m); f = m - i
        fs.append(band(base * ((1 - f) * np.cos(i * th) + f * np.cos((i + 1) * th))))
    R[44] = fs
    def sp(h, duty):
        ph = (np.arange(FN) / FN * h) % 1; hi = ph < duty
        v = np.where(hi, 1 - 0.4 * np.floor(ph / np.maximum(duty, 1e-9) * 4) / 3, 0.0)
        return np.round(v * 15) / 15
    for key, hs_ in ((45, (1, 2, 3, 4)), (46, (4, 5, 6, 8))):
        fs = []
        for i in range(NF):
            s, j = divmod(i, 16); fs.append(sp(hs_[s], 0.125 + 0.25 * j / 15))
        R[key] = fs
    fs = []; n = np.arange(FN)
    for t in T:
        Sx = 256 * (4 / 256) ** t; idx = np.minimum(np.floor(np.floor(n * Sx / FN) * FN / Sx), FN - 1)
        fs.append(idx / FN * 2 - 1)
    R[47] = fs
    rng = np.random.default_rng(48); nz = rng.normal(size=K1) + 1j * rng.normal(size=K1)
    R[48] = [fr(nz / (1 + (kh / (100 * (0.02) ** t)) ** 2)) for t in T]
    r = np.random.default_rng(49).uniform(-1, 1, 64); fs = []
    for t in T:
        Sx = int(round(64 * (2 / 64) ** t)); fs.append(r[np.minimum(np.floor(n * Sx / FN).astype(int), Sx - 1)])
    R[49] = fs
    rng = np.random.default_rng(50); nz = (rng.normal(size=K1) + 1j * rng.normal(size=K1)) / 1.4 * (0.5 + 0.5 * kh ** -0.3)
    R[50] = [fr(SIN * (1 - t) * 2.0 + nz * t) for t in T]
    return {k: [norm_frame(f) for f in v] for k, v in R.items()}


# ----------------------------------------------------------------- 3. samples
def Tn(d): return np.arange(int(d * SR)) / SR
def att(t, a): return ss(t / a)
def noise(n, seed): return np.random.default_rng(seed).normal(size=n)
def fft_filt(x, fn):
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR); return np.fft.irfft(X * fn(f), len(x))
def amps(K, fn):
    k = kk(K); f = k * F0; a = np.asarray(fn(k, f), float); a = np.where(f > 16000, 0, a); return a
def sine(t, f, ph=0.0): return np.sin(TAU * f * t + ph)


def stack(t, cents, am, vib=None, seed=0, a=0.05, jit=False):
    rng = np.random.default_rng(seed); x = np.zeros_like(t)
    for c in cents:
        f = F0 * 2 ** (c / 1200)
        if vib:
            rate, dep, onset = vib; r = rate * (1 + 0.15 * (rng.random() * 2 - 1) * jit)
            fi = f * (1 + dep * np.sin(TAU * r * t + rng.uniform(0, TAU)) * np.clip((t - onset) / 0.5, 0, 1))
            ph = TAU * np.cumsum(fi) / SR
        else:
            ph = TAU * f * t
        ph = ph + rng.uniform(0, TAU)
        for k, am_ in enumerate(am, 1):
            if am_ > 1e-4: x += am_ * np.sin(k * ph)
    return x / len(cents) * att(t, a)


def ks(f, n, g, exc):
    D = SR / f - 0.5; Di = int(D); fr_ = D - Di; y = [0.0] * n; L = len(exc); e = list(exc)
    for i in range(n):
        s = e[i] if i < L else 0.0
        j = i - Di
        if j >= 2:
            s += g * 0.5 * (y[j] * (1 - fr_) + y[j - 1] * fr_ + y[j - 1] * (1 - fr_) + y[j - 2] * fr_)
        y[i] = s
    return np.array(y)


def pluck_exc(f, seed, color=0.5):
    D = int(SR / f); n = noise(D, seed)
    n = n - np.convolve(n, np.ones(3) / 3, 'same') * color
    return n * np.hanning(D) ** 0.5


def finish(x, hiss=False, seed=0):
    x = np.asarray(x, float).copy(); n = len(x); fd = int(0.02 * SR)
    x[-fd:] *= 0.5 * (1 + np.cos(np.linspace(0, np.pi, fd)))
    x -= x.mean()
    w = int(0.3 * SR); c = np.concatenate([[0], np.cumsum(x * x)]); e = (c[w:] - c[:-w]) / w
    x *= 10 ** (-16 / 20) / np.sqrt(e.max())
    if hiss: x += 10 ** (-50 / 20) * np.random.default_rng(seed + 999).normal(size=n)
    lim = 10 ** (-1 / 20)
    if np.abs(x).max() > lim: x = lim * np.tanh(x / lim) * 0.999
    return x


def tape(x):
    n = len(x); t = np.arange(n) / SR
    warp = 0.00048 * np.sin(TAU * 0.5 * t + 1.0) + 2.65e-5 * np.sin(TAU * 6 * t + 0.3)
    y = np.interp(t + warp, t, x)
    y = y / np.abs(y).max() * 0.7; y = np.tanh(1.8 * y) / 1.8
    return fft_filt(y, lambda f: 1 / (1 + (f / 9000.0) ** 8))


def S51():
    t = Tn(3.0); x = np.zeros_like(t); rng = np.random.default_rng(51); B = 0.0004
    for n in range(1, 41):
        f = F0 * n * np.sqrt(1 + B * n * n)
        if f > 16000: break
        a = (abs(np.sin(np.pi * n / 8)) * 0.9 + 0.1) / n ** 0.8 / (1 + (n / 12) ** 2)
        env = 0.65 * np.exp(-t / (0.5 / (1 + .12 * n))) + 0.35 * np.exp(-t / (2.4 / (1 + .25 * n)))
        p = rng.uniform(0, TAU)
        for d in (-1, 1): x += 0.5 * a * env * np.sin(TAU * f * (1 + d * 0.00018) * t + p)
    th = fft_filt(noise(len(t), 5100), lambda f: 1 / (1 + (f / 400.0) ** 4)) * np.exp(-t / 0.02)
    return (x + 6 * th) * np.clip(t / 0.002, 0, 1)


def S52():
    t = Tn(3.0); ph = TAU * F0 * t
    I1 = 0.3 + 2.2 * np.exp(-t / 0.5); I2 = 1.0 * np.exp(-t / 0.06)
    x = np.sin(ph + I1 * np.sin(ph) + I2 * np.sin(14 * ph)) * (0.8 * np.exp(-t / 1.5) + 0.2 * np.exp(-t / 0.15))
    x += 0.12 * np.sin(14 * ph) * np.exp(-t / 0.12)
    return x * np.clip(t / 0.003, 0, 1)


def S53():
    t = Tn(2.0); x = 0
    for r, a, d in ((1, 1, 0.9), (5.2, .35, .25), (13.1, .12, .05)): x = x + a * np.exp(-t / d) * sine(t, F0 * r)
    c = fft_filt(noise(len(t), 53), lambda f: 1 / (1 + (f / 2500.0) ** 2)) * np.exp(-t / 0.006)
    return (x + 1.5 * c) * np.clip(t / 0.001, 0, 1)


def S54():
    t = Tn(3.0); n = len(t); y = ks(F0, n, 0.9988, pluck_exc(F0, 54, 0.3)); y = y / np.abs(y).max()
    x = np.tanh((1.2 + 5 * np.exp(-t / 0.5)) * y)
    for r, a in ((1.5, .06), (2, .08), (3, .05)):
        x = x + a * sine(t, F0 * r * 1.0008) * (1 - np.exp(-t / .3)) * np.exp(-t / 2.5)
    return x


def S55():
    t = Tn(3.0); x = 0
    for r, a, d in ((1, 1, 3.0), (2.76, .6, 1.8), (5.40, .35, 1.0), (8.93, .2, .6), (11.34, .1, .35)):
        x = x + a * np.exp(-t / d) * sine(t, F0 * r)
    return x * np.clip(t / 0.002, 0, 1)


def S56():
    t = Tn(3.0); x = 0
    for r, a, d in ((1, 1, 2.6), (0.8, .5, 2.2), (1.2, .6, 2.0), (2.0, .5, 1.6), (2.8, .35, 1.0), (3.9, .25, .7), (5.1, .18, .45), (6.4, .1, .3)):
        x = x + a * np.exp(-t / d) * sine(t, F0 * r)
    return (x + 0.4 * fft_filt(noise(len(t), 56), lambda f: 1 / (1 + (f / 3000.0) ** 2)) * np.exp(-t / .01)) * np.clip(t / .002, 0, 1)


def S57():
    t = Tn(1.5); y = ks(F0, len(t), 0.9945, pluck_exc(F0, 57, 0.6))
    return fft_filt(y, lambda f: 1 + 2 / (1 + ((f - 270) / 40) ** 2) + 1.5 / (1 + ((f - 520) / 80) ** 2))


def S58():
    t = Tn(2.5); am = amps(40, lambda k, f: 1 / k ** 1.2)
    x = stack(t, (-12, -5, 0, 5, 12), am, seed=58, a=0.05)
    return x * (0.65 + 0.35 * np.sin(TAU * 12 * t))


def S59():
    t = Tn(2.0); x = np.zeros_like(t); rng = np.random.default_rng(59)
    for i in range(17):
        s = max(int((i / 14 + rng.uniform(-.003, .003)) * SR), 0); a = rng.uniform(.6, 1) * (1.4 if i == 16 else 1)
        tt = np.arange(len(t) - s) / SR
        e = np.exp(-tt / 0.12) * np.clip(tt / 0.001, 0, 1)
        seg = e * (sine(tt, F0) + 0.7 * sine(tt, 2 * F0 * 1.003) + .15 * sine(tt, 3.1 * F0))
        seg += 0.5 * fft_filt(noise(len(tt), 590 + i), lambda f: 1 / (1 + (f / 3000.0) ** 2)) * np.exp(-tt / 0.004)
        x[s:] += a * seg
    return x


def S60():
    t = Tn(3.0); x = 0; rng = np.random.default_rng(60)
    for i, (r, a) in enumerate(((1, 1), (2.32, .45), (4.25, .2), (6.63, .08))):
        bt = 0.7 + 0.5 * i
        for s in (-1, 1): x = x + a * 0.5 * sine(t, F0 * r + s * bt / 2, rng.uniform(0, TAU))
    return x * ss(t / 0.9)


def S61():
    t = Tn(3.0); x = 0
    for r, a in ((1, 1), (4, .5), (10, .18)): x = x + a * sine(t, F0 * r)
    x = x * (1 + 0.1 * np.sin(TAU * 4.2 * t))
    x = x + 0.03 * fft_filt(noise(len(t), 61), lambda f: np.exp(-((f - 3000) / 1200.0) ** 2))
    return x * ss(t / 0.7)


def S62():
    t = Tn(2.5); fi = F0 * (1 + 0.003 * np.sin(TAU * 5 * t) * np.clip((t - .4) / .5, 0, 1)); ph = TAU * np.cumsum(fi) / SR
    x = np.sin(ph) + .08 * np.sin(2 * ph) + .03 * np.sin(3 * ph)
    b = fft_filt(noise(len(t), 62), lambda f: np.exp(-((f - 3000) / 1500.0) ** 2))
    return (x + 0.35 * b) * ss(t / 0.12)


def S63():
    t = Tn(2.5); d = 0.15
    am = amps(60, lambda k, f: np.abs(np.sin(np.pi * k * d)) / k * (0.05 + 1 / (1 + ((f - 440) / 110) ** 2) + .6 / (1 + ((f - 1180) / 200) ** 2)))
    return stack(t, (0,), am, vib=(4.5, .002, .3), seed=63, a=0.08)


def S64():
    t = Tn(3.0); x = 0; F = 900 + 500 * np.sin(TAU * 0.6 * t); ph = TAU * F0 * t
    for k in range(1, 31):
        f = k * F0
        if f > 16000: break
        a = k ** -0.8 * (0.2 + 3 / (1 + ((f - F) / 250) ** 2)) * (1 if k % 2 else .6)
        x = x + a * np.sin(k * ph)
    x = x * (1 + 0.35 * np.sin(TAU * 24 * t)) + 0.2 * fft_filt(noise(len(t), 64), lambda f: 1 / (1 + (f / 1500.0) ** 2))
    return x * ss(t / 0.15)


def S65():
    t = Tn(2.5); am = amps(40, lambda k, f: 1 / k * (1 + 2.5 / (1 + ((f - 3000) / 700) ** 2) + 1.5 / (1 + ((f - 500) / 150) ** 2)))
    x = stack(t, (-3, 3), am, vib=(5.5, .004, .3), seed=65, a=.1)
    return x + 0.02 * fft_filt(noise(len(t), 650), lambda f: np.exp(-((f - 4000) / 2000.0) ** 2)) * ss(t / .1)
def S66():
    t = Tn(2.5); am = amps(40, lambda k, f: k ** -0.9 * (1 + 2 / (1 + ((f - 700) / 200) ** 2)) / (1 + (f / 2500.0) ** 2))
    return stack(t, (0,), am, vib=(5, .003, .3), seed=66, a=.12)
def S67():
    t = Tn(3.0); am = amps(40, lambda k, f: 1 / k / (1 + (f / 3500.0) ** 2))
    return stack(t, (-10, -6, -2, 2, 6, 10), am, vib=(5, .002, .4), seed=67, a=.3, jit=True)
def S68():
    t = Tn(2.5); x = stack(t, (0,), amps(4, lambda k, f: np.array([1, .25, .08, .03])[k - 1]), vib=(5, .004, .3), seed=68, a=.1)
    return x + 0.3 * fft_filt(noise(len(t), 68), lambda f: np.exp(-((f - 2800) / 1400.0) ** 2)) * ss(t / .1)
def S69():
    t = Tn(2.5); am = amps(40, lambda k, f: np.where(k % 2 == 1, 1.0, 0.1) / k * (0.2 + 1.5 / (1 + ((f - 1500) / 500) ** 2)))
    return stack(t, (0,), am, vib=(5, .002, .3), seed=69, a=.08)
def S70():
    t = Tn(3.0); am = amps(40, lambda k, f: vowel(F0, (730, 1090, 2440), (120, 140, 180), 40)[k - 1])
    x = stack(t, (-9, -4, 0, 5, 10), am, vib=(5.1, .003, .3), seed=70, a=.3, jit=True)
    return x + 0.01 * fft_filt(noise(len(t), 700), lambda f: np.exp(-((f - 2500) / 1500.0) ** 2))


def S71():
    t = Tn(3.0); am = amps(40, lambda k, f: 1 / k / (1 + (f / 900.0) ** 2))
    return stack(t, (-9, 0, 8), am, seed=71, a=.4)


def S72():
    t = Tn(2.0); n = len(t)
    f_ = fft_filt(noise(n, 72), lambda f: (f / 3000.0) ** 2 / (1 + (f / 3000.0) ** 2) / (1 + (f / 9000.0) ** 2))
    f_ = f_ * ss(t / 0.02) * np.clip(1 - (t - 0.08) / 0.07, 0, 1) * 0.9
    am = amps(40, lambda k, f: vowel(F0, (730, 1090, 2440), (120, 140, 180), 40)[k - 1])
    v = stack(t, (0,), am, vib=(5, .003, .5), seed=72, a=0.06) * ss((t - 0.09) / 0.08)
    return (f_ * 0.8 + v) * np.clip((2.0 - t) / 0.3, 0, 1)


def S73():
    t = Tn(2.5); f = F0 + 3 * F0 * np.exp(-t / 0.04); ph = TAU * np.cumsum(f) / SR
    x = np.tanh(1.6 * np.sin(ph)) * np.exp(-t / 0.9)
    x = x + 0.5 * fft_filt(noise(len(t), 73), lambda f_: 1 / (1 + (f_ / 3000.0) ** 2)) * np.exp(-t / 0.004)
    return x * np.clip(t / 0.001, 0, 1)


def S74():
    t = Tn(3.0); n = len(t)
    def g(f):
        r = 0
        for k in range(1, 21): r = r + k ** -0.5 / (1 + ((f - k * F0) / (k * F0 * 0.004 + 1.5)) ** 2)
        return r
    return fft_filt(noise(n, 74), g) * ss(t / 0.3)


def S75():
    t = Tn(3.0); x = np.zeros_like(t)
    for i in range(8):
        s = int(i * 0.32 * SR); tt = np.arange(len(t) - s) / SR
        x[s:] += 0.58 ** i * np.exp(-tt / 0.06) * np.clip(tt / .002, 0, 1) * (sine(tt, F0) + .3 * 0.5 ** i * sine(tt, 2 * F0))
    return x


def S76():
    t = Tn(2.0); x = 0
    for st in (0, 5, 10, 15):
        f = F0 * 2 ** (st / 12)
        for k in range(1, 50):
            if k * f > 14000: break
            for c in (-6, 6):
                x = x + (1 / k) * np.exp(-t * (1.2 + 0.4 * k)) * np.sin(TAU * k * f * 2 ** (c / 1200) * t + st) * 0.5
    return x * np.clip(t / 0.003, 0, 1)


def S77():
    t = Tn(2.6); x = np.zeros_like(t); tm = 0.0; d = 0.55; i = 0
    while d > 0.012 and tm < 2.4:
        s = int(tm * SR); tt = np.arange(len(t) - s) / SR
        f = F0 * (1 + 0.25 * np.exp(-tt / 0.015)); ph = TAU * np.cumsum(f) / SR
        x[s:] += 0.8 ** i * np.exp(-tt / 0.06) * np.clip(tt / 0.001, 0, 1) * (np.sin(ph) + 0.2 * np.sin(2 * ph))
        tm += d; d *= 0.72; i += 1
    return x


def S78():
    t = Tn(3.0); x = np.zeros_like(t); rng = np.random.default_rng(78); deg = [0, 2, 4, 7, 9, 12, 14, 16, 19]
    tm = 0.0; pitches = [0] + [int(rng.choice(deg)) for _ in range(13)]
    for p in pitches:
        s = int(tm * SR)
        if s >= len(t): break
        tt = np.arange(len(t) - s) / SR; f = F0 * 2 ** (p / 12)
        x[s:] += (rng.uniform(.6, 1)) * np.clip(tt / .001, 0, 1) * (np.exp(-tt / .7) * sine(tt, f) + .35 * np.exp(-tt / .2) * sine(tt, 3.98 * f) + .1 * np.exp(-tt / .07) * sine(tt, 9.9 * f))
        tm += rng.choice([0.15, 0.2, 0.2, 0.25, 0.3])
    return x


def note_saw(f, d, tt):
    x = 0
    for k in range(1, 40):
        if k * f > 12000: break
        x = x + (1 / k) * np.exp(-tt * (0.3 + 1.2 * (k - 1) / 6)) * np.sin(TAU * k * f * tt)
    return x * np.clip(tt / .004, 0, 1)


def S79():
    t = Tn(3.0); x = np.zeros_like(t)
    notes = [(0, .3), (4, .3), (7, .3), (9, .3), (7, .3), (4, .3), (2, .3), (0, .9)]; tm = 0.0
    for st, d in notes:
        s = int(tm * SR); L = min(int((d + 0.25) * SR), len(t) - s); tt = np.arange(L) / SR
        f = F0 * 2 ** (st / 12)
        x[s:s + L] += note_saw(f, d, tt) * np.clip((d + .2 - tt) / .2, 0, 1)
        tm += d
    return x


def S80():
    t = Tn(3.0); x = np.zeros_like(t); rng = np.random.default_rng(80); n = len(t)
    for tm, fb in ((0.0, 1046.5), (0.35, 1568.0), (0.8, 1318.5), (1.3, 2093.0), (1.9, 1568.0), (2.3, 2637.0)):
        s = int(tm * SR); tt = np.arange(n - s) / SR
        x[s:] += 0.5 * sum(a * np.exp(-tt / d) * sine(tt, fb * r) for r, a, d in ((1, 1, 1.2), (2.76, .4, .6), (5.4, .2, .3))) * np.clip(tt / .001, 0, 1)
    for _ in range(12):
        s = int(rng.uniform(0, 2.4) * SR); tt = np.arange(n - s) / SR; fd = rng.uniform(1500, 3500)
        f = fd * (1 + 1.5 * (1 - np.exp(-tt / 0.02)))
        x[s:] += 0.3 * np.exp(-tt / 0.04) * np.sin(TAU * np.cumsum(f) / SR) * np.clip(tt / .001, 0, 1)
    return x


SAMPLES = {51: S51, 52: S52, 53: S53, 54: S54, 55: S55, 56: S56, 57: S57, 58: S58, 59: S59, 60: S60, 61: S61, 62: S62,
           63: S63, 64: S64, 65: S65, 66: S66, 67: S67, 68: S68, 69: S69, 70: S70, 71: S71, 72: S72, 73: S73, 74: S74,
           75: S75, 76: S76, 77: S77, 78: S78, 79: S79, 80: S80}
TAPE = {65, 66, 67, 68, 69, 70}
NOPITCH = {78, 79, 80}


# ----------------------------------------------------------------- user folders
def user_folders():
    for i in range(1, 11):
        d = os.path.join(CONTENT, 'User Tables', 'TABLE%d' % i); os.makedirs(d, exist_ok=True)
        open(os.path.join(d, 'README.txt'), 'w').write(
            "Hybridz user table slot %d.\nDrop one mono or stereo WAV here: it becomes OSC A wave %d "
            "(user table: 128 or 256 samples x 64 frames, one cycle per frame, frame 1 first).\n" % (i, 80 + i))
        d = os.path.join(CONTENT, 'User Samples', 'SAMPLE%d' % i); os.makedirs(d, exist_ok=True)
        open(os.path.join(d, 'README.txt'), 'w').write(
            "Hybridz user sample slot %d.\nDrop one mono or stereo WAV here: it becomes OSC A wave %d "
            "(user sample, at most 7.6 s; tune it with A Pitch).\n" % (i, 90 + i))


def generate():
    write_wav(os.path.join(CONTENT, 'Waves', 'basic.wav'), np.concatenate(basic_waves()))
    for k, fs in tables().items():
        write_wav(os.path.join(CONTENT, 'Tables', 'T%d.wav' % k), np.concatenate(fs))
    for k, fn in SAMPLES.items():
        x = fn()
        if k in TAPE: x = tape(x)
        write_wav(os.path.join(CONTENT, 'Samples', 'S%d.wav' % k), finish(x, hiss=k in TAPE, seed=k))
    user_folders()


# ----------------------------------------------------------------- verification
def cents_of(x):
    a = int(0.1 * SR); b = min(len(x) - int(0.05 * SR), int(1.6 * SR)); seg = x[a:b] * np.hanning(b - a)
    NF_ = 1 << 20; X = np.abs(np.fft.rfft(seg, NF_)); f = np.fft.rfftfreq(NF_, 1 / SR)
    m = (f > F0 / 2 ** (1 / 12)) & (f < F0 * 2 ** (1 / 12)); i = np.where(m)[0]; j = i[np.argmax(X[i])]
    return 1200 * np.log2(f[j] / F0)


def verify():
    ok = True
    b = read_wav(os.path.join(CONTENT, 'Waves', 'basic.wav')); print('basic.wav', len(b), 'samples (want 40960)'); ok &= len(b) == 40960
    cy = b.reshape(20, 2048)
    print('  cycle rms %.3f..%.3f  peak max %.3f  |dc| max %.4f' % (np.sqrt((cy ** 2).mean(1)).min(), np.sqrt((cy ** 2).mean(1)).max(), np.abs(cy).max(), np.abs(cy.mean(1)).max()))
    rmin, rmax, pk, dc, nlim = 9, 0, 0, 0, 0
    for k in range(21, 51):
        x = read_wav(os.path.join(CONTENT, 'Tables', 'T%d.wav' % k))
        if len(x) != 64 * 256: print('  BAD LEN T%d' % k); ok = False
        fr_ = x.reshape(64, 256); r = np.sqrt((fr_ ** 2).mean(1)); rmin = min(rmin, r.min()); rmax = max(rmax, r.max())
        pk = max(pk, np.abs(fr_).max()); dc = max(dc, np.abs(fr_.mean(1)).max()); nlim += int((r < 0.299).sum())
    print('tables T21-T50: frame rms %.3f..%.3f (%d frames peak-limited below 0.30), peak max %.3f, |dc| max %.4f' % (rmin, rmax, nlim, pk, dc))
    print('samples: id  secs  rmsdB(300ms)  peakdB  cents')
    for k in range(51, 81):
        x = read_wav(os.path.join(CONTENT, 'Samples', 'S%d.wav' % k)); w = int(.3 * SR)
        c = np.concatenate([[0], np.cumsum(x * x)]); e = ((c[w:] - c[:-w]) / w).max()
        rd = 10 * np.log10(e); pd = 20 * np.log10(np.abs(x).max()); cs = cents_of(x)
        flag = ''
        if abs(rd + 16) > 1.5 or pd > -0.95 or abs(x.mean()) > 0.003 or len(x) > 3.0 * SR + 1: flag += ' LEVEL?'
        if k not in NOPITCH and abs(cs) > 10: flag += ' PITCH?'
        print('  S%d %.2f %6.1f %6.1f %6.1f%s' % (k, len(x) / SR, rd, pd, cs, flag))
    tot = sum(os.path.getsize(os.path.join(dp, f)) for dp, _, fs in os.walk(CONTENT) for f in fs)
    print('Content total %.2f MB' % (tot / 1e6)); ok &= tot < 10e6
    return ok


# ----------------------------------------------------------------- sheet
def sheet():
    try:
        from PIL import Image, ImageDraw
    except Exception:
        print('Pillow missing: skipping --sheet'); return
    names = {}
    try:
        txt = open(os.path.join(ROOT, 'src', 'hbz_names.h'), encoding='utf-8').read()
        lst = re.findall(r'"([^"]*)"', txt[txt.index('kWaveNames'):]); names = {i + 1: n for i, n in enumerate(lst[:80])}
    except Exception:
        pass
    CW, CH1, CH2, CH3 = 380, 80, 150, 80
    W = CW * 5; H = 16 + 4 * CH1 + 14 + 6 * CH2 + 14 + 6 * CH3 + 10
    im = Image.new('RGB', (W, H), (18, 18, 22)); d = ImageDraw.Draw(im)
    b = read_wav(os.path.join(CONTENT, 'Waves', 'basic.wav')).reshape(20, 2048)
    d.text((6, 2), 'BASIC (waves 1-20)', fill=(255, 200, 80))
    for i in range(20):
        cx, cy = (i % 5) * CW, 16 + (i // 5) * CH1; mid = cy + CH1 // 2 + 4
        d.text((cx + 4, cy), '%d %s' % (i + 1, names.get(i + 1, '')), fill=(200, 200, 200))
        d.line([(cx + 8 + j * (CW - 16) / 2047, mid - b[i][j] * (CH1 / 2 - 14)) for j in range(0, 2048, 6)], fill=(120, 220, 255))
    y0 = 16 + 4 * CH1; d.text((6, y0), 'TABLES 21-50 (frames 1,10,19,...,64 top to bottom)', fill=(255, 200, 80)); y0 += 14
    for n_, k in enumerate(range(21, 51)):
        x = read_wav(os.path.join(CONTENT, 'Tables', 'T%d.wav' % k)).reshape(64, 256)
        cx, cy = (n_ % 5) * CW, y0 + (n_ // 5) * CH2
        d.text((cx + 4, cy), '%d %s' % (k, names.get(k, '')), fill=(200, 200, 200))
        for s, fi in enumerate((0, 9, 18, 27, 36, 45, 54, 63)):
            base = cy + 28 + s * 15; col = (int(80 + 22 * s), int(200 - 15 * s), int(255 - 30 * s))
            d.line([(cx + 8 + j * (CW - 16) / 255, base - x[fi][j] * 12) for j in range(256)], fill=col)
    y0 += 6 * CH2; d.text((6, y0), 'SAMPLES 51-80 (envelope)', fill=(255, 200, 80)); y0 += 14
    for n_, k in enumerate(range(51, 81)):
        x = read_wav(os.path.join(CONTENT, 'Samples', 'S%d.wav' % k)); cx, cy = (n_ % 5) * CW, y0 + (n_ // 5) * CH3; mid = cy + 44
        d.text((cx + 4, cy), '%d %s (%.1fs)' % (k, names.get(k, ''), len(x) / SR), fill=(200, 200, 200))
        nb = CW - 16; blk = len(x) // nb
        for j in range(nb):
            a = np.abs(x[j * blk:(j + 1) * blk]).max() * 30
            d.line([(cx + 8 + j, mid - a), (cx + 8 + j, mid + a)], fill=(255, 150, 90))
    os.makedirs(os.path.join(ROOT, 'build'), exist_ok=True)
    im.save(os.path.join(ROOT, 'build', 'content-sheet.png')); print('wrote build/content-sheet.png')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--sheet', action='store_true'); ap.add_argument('--verify-only', action='store_true')
    a = ap.parse_args()
    if not a.verify_only: generate()
    verify()
    if a.sheet: sheet()
