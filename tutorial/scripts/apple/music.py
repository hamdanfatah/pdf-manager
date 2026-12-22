"""Original 120 BPM score + sound design, synthesised from the cue sheets so every cut, riser,
impact and whoosh lands on the frame the picture does.

Usage: python music.py cues.json events.json out_dir
Writes three stems (float WAV, 48 kHz stereo, one common scale) for mix.py:
  bed.wav   the music itself (ducked under the voice by mix.py)
  hits.wav  risers, impacts and accents that mark the big transitions
  sfx.wav   whooshes, pops and ticks synced to on-screen motion
"""
import json
import math
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.io import wavfile

SR = 48000
cues = json.load(open(sys.argv[1]))
events = json.load(open(sys.argv[2]))
OUT = Path(sys.argv[3])
FPS = cues["fps"]
BEAT_S = 0.5
BAR_S = 2.0
N = int((cues["total"] / FPS + 5.0) * SR)
rng = np.random.default_rng(11)
f32 = np.float32


def at(sec):
    return int(round(sec * SR))


def fr(frames):
    return frames / FPS


def mtof(m):
    return 440.0 * 2 ** ((m - 69) / 12)


class Bus:
    def __init__(self):
        self.l = np.zeros(N, f32)
        self.r = np.zeros(N, f32)

    def add(self, x, i0, gain=1.0, pan=0.0):
        """x: mono (n,) or stereo (2, n)."""
        if i0 >= N:
            return
        if x.ndim == 1:
            a = (pan + 1) * math.pi / 4
            xl, xr = x * (gain * math.cos(a) * 1.414), x * (gain * math.sin(a) * 1.414)
        else:
            xl, xr = x[0] * gain, x[1] * gain
        if i0 < 0:
            xl, xr, i0 = xl[-i0:], xr[-i0:], 0
        n = min(len(xl), N - i0)
        self.l[i0:i0 + n] += xl[:n]
        self.r[i0:i0 + n] += xr[:n]


DRY, SIDE, VERB, ARP = Bus(), Bus(), Bus(), Bus()
HITS, HVERB, SFX, SVERB = Bus(), Bus(), Bus(), Bus()
SC = np.ones(N, f32)


def sos(kind, f, order=2):
    return signal.butter(order, f, kind, fs=SR, output="sos")


def filt(x, kind, f, order=2):
    return signal.sosfilt(sos(kind, f, order), x).astype(f32)


def saw(freq, n, ph0=0.0):
    dt = freq / SR
    ph = (ph0 + dt * np.arange(n, dtype=np.float64)) % 1.0
    y = 2 * ph - 1
    m = ph < dt
    t = ph[m] / dt
    y[m] -= t + t - t * t - 1
    m = ph > 1 - dt
    t = (ph[m] - 1) / dt
    y[m] -= t * t + t + t + 1
    return y.astype(f32)


def adsr(n, a, d, s, r, hold):
    t = np.arange(n, dtype=np.float32) / SR
    e = np.where(t < a, t / max(a, 1e-4), s + (1 - s) * np.exp(-(t - a) / max(d, 1e-4)))
    e = np.where(t >= hold, e * np.exp(-(t - hold) / max(r, 1e-4)), e)
    return e.astype(f32)


def noise(n):
    return rng.standard_normal(n).astype(f32)


# ------------------------------------------------------------------ one-shots
def make_kick(soft=False):
    n = at(0.5)
    t = np.arange(n) / SR
    f = 47 + 128 * np.exp(-t / 0.026) + 22 * np.exp(-t / 0.12)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / (0.20 if soft else 0.30))
    click = filt(noise(n), "high", 2500) * np.exp(-t / 0.003) * (0.06 if soft else 0.2)
    k = np.tanh(1.7 * (body + click)) / np.tanh(1.7)
    k[:48] *= np.linspace(0, 1, 48)
    if soft:
        k = filt(k, "low", 2500)
    return k.astype(f32)


def make_clap():
    n = at(0.42)
    t = np.arange(n) / SR
    e = np.zeros(n)
    for t0 in (0.0, 0.010, 0.021):
        m = t >= t0
        e[m] += np.exp(-(t[m] - t0) / 0.0065)
    m = t >= 0.021
    e[m] += 0.6 * np.exp(-(t[m] - 0.021) / 0.12)
    x = filt(noise(n), "band", [900, 6500]) * e
    return (x / np.abs(x).max()).astype(f32)


def make_hat(open_=False):
    n = at(0.5 if open_ else 0.12)
    t = np.arange(n) / SR
    metal = sum(np.sign(np.sin(2 * np.pi * f0 * t)) for f0 in (317, 461, 587, 823, 1013, 1289))
    x = filt(noise(n) * 0.7 + metal.astype(f32) * 0.18, "high", 7200, 4)
    x *= np.exp(-t / (0.17 if open_ else 0.03))
    return (x / np.abs(x).max()).astype(f32)


def make_shaker():
    n = at(0.12)
    t = np.arange(n) / SR
    x = filt(noise(n), "band", [4500, 11000]) * np.minimum(1, t / 0.008) * np.exp(-t / 0.045)
    return (x / np.abs(x).max()).astype(f32)


def make_crash(dur=2.6):
    n = at(dur)
    t = np.arange(n) / SR
    x = filt(noise(n), "high", 3800, 2) * np.exp(-t / 0.9)
    x += filt(noise(n), "band", [6000, 12000]) * np.exp(-t / 0.35) * 0.5
    x[:24] *= np.linspace(0, 1, 24)
    return (x / np.abs(x).max()).astype(f32)


def make_boom():
    n = at(2.6)
    t = np.arange(n) / SR
    f = 34 + 40 * np.exp(-t / 0.25)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.75)
    x += filt(noise(n), "low", 1800) * np.exp(-t / 0.07) * 0.6
    x = np.tanh(1.5 * x) / np.tanh(1.5)
    x[:48] *= np.linspace(0, 1, 48)
    return x.astype(f32)


def make_riser(dur):
    n = at(dur)
    t = np.arange(n) / SR
    u = t / dur
    x = np.zeros(n, f32)
    nz = noise(n)
    centers = np.geomspace(300, 9000, 10)
    for i, c in enumerate(centers):
        band = filt(nz, "band", [c / 1.35, min(c * 1.35, 20000)])
        pos = i / (len(centers) - 1)
        x += band * np.exp(-((u - pos) / 0.16) ** 2)
    x *= (u ** 2.2) * 0.9
    tone = np.sin(2 * np.pi * np.cumsum(300 * (5 ** u)) / SR) * (u ** 3) * 0.12
    y = x / (np.abs(x).max() + 1e-6) + tone
    return y.astype(f32)


KICK, KICK_S, CLAP = make_kick(), make_kick(True), make_clap()
HAT, OHAT, SHAKER = make_hat(), make_hat(True), make_shaker()
CRASH, BOOM = make_crash(), make_boom()
REV_CRASH = make_crash(1.4)[::-1].copy()


# ------------------------------------------------------------------ tonal voices
def pad(notes, dur, cutoff, gain, a=0.3):
    return _pad(tuple(notes), dur, cutoff, a) * gain


@lru_cache(maxsize=None)
def _pad(notes, dur, cutoff, a):
    gain = 1.0
    n = at(dur + 1.0)
    l = np.zeros(n, f32)
    r = np.zeros(n, f32)
    for i, m in enumerate(notes):
        f0 = mtof(m)
        for j, det in enumerate((-0.11, 0.0, 0.12)):
            x = saw(f0 * 2 ** (det / 12), n, rng.random())
            pan = (-0.75, 0.0, 0.75)[j] * (0.55 + 0.45 * (i % 2))
            ang = (pan + 1) * math.pi / 4
            l += x * math.cos(ang)
            r += x * math.sin(ang)
    e = adsr(n, a, 0.8, 0.8, 0.55, dur)
    s = sos("low", cutoff)
    l = signal.sosfilt(s, l * e).astype(f32)
    r = signal.sosfilt(s, r * e).astype(f32)
    g = gain / (len(notes) * 2.2)
    return np.stack([l * g, r * g])


def bass(m, dur, gain, bright=650):
    return _bass(m, dur, bright) * gain


@lru_cache(maxsize=None)
def _bass(m, dur, bright):
    gain = 1.0
    n = at(dur + 0.15)
    t = np.arange(n) / SR
    f = mtof(m)
    x = 0.75 * np.sin(2 * np.pi * f * t) + 0.45 * np.sin(2 * np.pi * f / 2 * t)
    x = x.astype(f32) + 0.35 * filt(saw(f, n), "low", bright)
    return x * adsr(n, 0.006, 0.12, 0.75, 0.05, dur) * gain


def pluck(m, gain, dur=0.6, bright=1.0):
    return _pluck(m, dur, round(bright, 3)) * gain


@lru_cache(maxsize=None)
def _pluck(m, dur, bright):
    gain = 1.0
    n = at(dur)
    t = np.arange(n) / SR
    f = mtof(m)
    x = np.zeros(n)
    for k in range(1, 8):
        if f * k > 15000:
            break
        x += (1 / k ** 1.15) * np.exp(-t * (3.5 + 7.0 * k / bright)) * np.sin(2 * np.pi * f * k * t + k)
    x *= np.minimum(1, t / 0.003)
    return (x * gain * 0.6).astype(f32)


def bell(m, gain, dur=2.2):
    return _bell(m, round(dur, 3)) * gain


@lru_cache(maxsize=None)
def _bell(m, dur):
    gain = 1.0
    n = at(dur)
    t = np.arange(n) / SR
    f = mtof(m)
    x = np.zeros(n)
    for ratio, amp, rate in ((1, 1.0, 1.3), (2.0, 0.42, 2.4), (3.01, 0.26, 3.6), (4.2, 0.16, 5.0),
                             (5.43, 0.10, 6.5), (6.8, 0.05, 8.5)):
        x += amp * np.exp(-t * rate) * np.sin(2 * np.pi * f * ratio * t * (1 + 0.0015 * np.sin(2 * np.pi * 5 * t)))
    x *= np.minimum(1, t / 0.004)
    return (x * gain * 0.5).astype(f32)


VOICE = {"Am7": [57, 60, 64, 67], "Fmaj7": [53, 57, 60, 64], "C": [55, 60, 64, 67], "G": [55, 59, 62, 67],
         "Dm7": [53, 57, 60, 62], "Em7": [52, 55, 59, 62], "Am": [57, 60, 64, 69]}
ROOT = {"Am7": 45, "Am": 45, "Fmaj7": 41, "C": 36, "G": 43, "Dm7": 38, "Em7": 40}
PROG = {"hi": ["Am7", "Fmaj7", "C", "G"], "bedA": ["Fmaj7", "C", "Dm7", "G"], "bedB": ["Am7", "Fmaj7", "C", "G"],
        "lock": ["Fmaj7", "G", "Am7", "Em7", "Fmaj7"], "intro": ["Fmaj7", "G"]}
MOTIF = [  # per chord bar of "hi": (8th-step, midi, length in 8ths)
    [(0, 76, 2), (2, 81, 1), (3, 79, 1), (4, 76, 2), (6, 72, 2)],
    [(0, 77, 2), (2, 76, 1), (3, 72, 1), (4, 69, 4)],
    [(0, 79, 2), (2, 76, 1), (3, 72, 1), (4, 76, 2), (6, 79, 2)],
    [(0, 74, 2), (2, 71, 1), (3, 74, 1), (4, 79, 4)],
]


def kick_at(sec, gain, depth, soft=False):
    i0 = at(sec)
    DRY.add(KICK_S if soft else KICK, i0, gain)
    n = at(0.5)
    t = np.arange(n) / SR
    g = 1 - depth * np.exp(-t / 0.13) * np.minimum(1, t / 0.004 + 0.0)
    g = np.where(t < 0.004, 1 - depth * t / 0.004, g).astype(f32)
    seg = SC[i0:i0 + n]
    np.minimum(seg, g[:len(seg)], out=seg)


def arp_line(chord, t0, step, count, gain, octave=12, bright=1.0, pattern=(0, 1, 2, 3, 2, 1, 2, 3)):
    tones = sorted(VOICE[chord])
    for i in range(count):
        m = tones[pattern[i % len(pattern)] % len(tones)] + octave
        ARP.add(pluck(m, gain * (1.0 if i % 2 == 0 else 0.8), bright=bright), at(t0 + i * step),
                pan=0.25 * math.sin(i * 1.3))


# ------------------------------------------------------------------ arrangement
secs = [dict(s, b0=s["start"] // 60, b1=s["end"] // 60) for s in cues["sections"]]
final_s = fr(cues["final"])
nbars = max(s["b1"] for s in secs)
for s in secs:
    for b in range(s["b0"], s["b1"]):
        t0 = b * BAR_S
        if t0 >= final_s - 1e-6:
            continue
        typ, bi = s["type"], b - s["b0"]
        if typ == "intro":
            ch = PROG["intro"][bi % 2]
            SIDE.add(pad(VOICE[ch], BAR_S, 700 if bi == 0 else 2400, 0.16, a=0.6), at(t0))
            arp_line(ch, t0, 0.25, 8, 0.05 + 0.03 * bi, bright=0.6 + 0.4 * bi)
            continue
        if typ in ("drop", "chapter", "outro"):
            ch = PROG["hi"][bi % 4]
            x = pad(VOICE[ch], BAR_S, 3600, 0.15, a=0.02)
            SIDE.add(x, at(t0))
            VERB.add(x, at(t0), 0.33)
            for k in range(8):
                SIDE.add(bass(ROOT[ch], 0.21, 0.30 if k % 2 else 0.24), at(t0 + k * 0.25))
            for k in range(4):
                kick_at(t0 + k * BEAT_S, 0.92, 0.62)
            for k in (1, 3):
                DRY.add(CLAP, at(t0 + k * BEAT_S), 0.32)
                VERB.add(CLAP, at(t0 + k * BEAT_S), 0.10)
            for k in range(16):
                g = 0.085 if k % 4 == 2 else 0.035
                DRY.add(HAT, at(t0 + k * 0.125), g, pan=0.3)
            if typ == "drop":
                for k in range(4):
                    DRY.add(OHAT, at(t0 + k * BEAT_S + 0.25), 0.045, pan=-0.2)
            arp_line(ch, t0, 0.125, 16, 0.075, bright=1.2)
            if (typ == "drop" and (bi < 4 or 8 <= bi < 12)) or (typ == "outro" and bi < 4):
                for st, m, ln in MOTIF[bi % 4]:
                    x = bell(m, 0.17, dur=max(1.2, ln * 0.25 + 0.9))
                    DRY.add(x, at(t0 + st * 0.25), 1.0, pan=0.1)
                    VERB.add(x, at(t0 + st * 0.25), 0.35)
            if typ == "drop" and bi == s["b1"] - s["b0"] - 1:
                for k in range(8):  # clap roll into the lockup
                    DRY.add(CLAP, at(t0 + 1.0 + k * 0.125), 0.08 + 0.03 * k)
            continue
        if typ == "lockup":
            ch = PROG["lock"][bi % len(PROG["lock"])]
            x = pad(VOICE[ch], BAR_S, 2300, 0.16, a=0.15)
            SIDE.add(x, at(t0))
            VERB.add(x, at(t0), 0.4)
            SIDE.add(bass(ROOT[ch], 1.9, 0.17, 400), at(t0))
            kick_at(t0, 0.5, 0.25, soft=True)
            tones = sorted(VOICE[ch])
            for k, idx in enumerate((3, 2, 1, 2)):
                x = bell(tones[idx] + 12, 0.10, 1.8)
                DRY.add(x, at(t0 + k * BEAT_S), 1.0, pan=-0.15 + 0.1 * k)
                VERB.add(x, at(t0 + k * BEAT_S), 0.4)
            continue
        # ---- beds
        if typ == "bed1":
            prog = PROG["bedA"]
        elif typ == "bed2":
            prog = PROG["bedB"]
        else:
            prog = PROG["bedA"] if (bi // 8) % 2 == 0 else PROG["bedB"]
        ch = prog[bi % 4]
        phrase = (bi // 8) % 4
        calm = typ == "bed2"
        # beds sit under the narration: lighter bass, brighter pad + plucks so the music still
        # reads on laptop speakers after mix.py ducks it (measured: bass-heavy beds vanished there)
        x = pad(VOICE[ch], BAR_S, 1900 if calm else 2400, 0.30, a=0.25)
        SIDE.add(x, at(t0))
        VERB.add(x, at(t0), 0.33)
        SIDE.add(bass(ROOT[ch], 1.85, 0.12 if calm else 0.15, 380), at(t0))
        for k in ((0, 2) if calm else (0, 1, 2, 3)):
            kick_at(t0 + k * BEAT_S, 0.36, 0.28, soft=True)
        if not calm and phrase >= 1:
            for k in range(4):
                DRY.add(HAT, at(t0 + k * BEAT_S + 0.25), 0.04, pan=0.3)
        if phrase >= 2:
            for k in range(16):
                DRY.add(SHAKER, at(t0 + k * 0.125), 0.028 if k % 2 == 0 else 0.016, pan=-0.35)
        if calm or phrase == 0:
            arp_line(ch, t0, 0.5, 4, 0.17, bright=0.8, pattern=(3, 1, 2, 0))
        elif phrase in (1, 3):
            arp_line(ch, t0, 0.25, 8, 0.17, bright=0.9)
        elif phrase == 2:
            arp_line(ch, t0, 0.125, 16, 0.13, bright=1.0)
        if typ == "bed3" and bi % 16 == 15:
            DRY.add(REV_CRASH, at(t0 + BAR_S) - len(REV_CRASH), 0.05)

# ------------------------------------------------------------------ transitions & accents
for fimp in cues["impacts"]:
    T = fr(fimp)
    dur = 4.0 if fimp == cues["impacts"][0] else 2.0
    HITS.add(make_riser(dur), at(T - dur), 0.16)
    HITS.add(REV_CRASH, at(T) - len(REV_CRASH), 0.12)
    HITS.add(BOOM, at(T), 0.62)
    HITS.add(CRASH, at(T), 0.16)
    HVERB.add(CRASH, at(T), 0.10)
    HVERB.add(BOOM, at(T), 0.12)
for fh in cues["hits"]:
    HITS.add(CRASH, at(fr(fh)), 0.12)
    HITS.add(BOOM, at(fr(fh)), 0.25)
cuts = [t["frame"] for t in events["transitions"] if t["kind"] == "cut"]  # montage start
for fa in sorted(set(cues["accents"]) | set(cuts)):
    HITS.add(CRASH[:at(0.5)] * np.linspace(1, 0, at(0.5)).astype(f32), at(fr(fa)), 0.06)
# final chord
T = final_s
DRY.add(pad(VOICE["Am"], 3.0, 2600, 0.2, a=0.005), at(T))
VERB.add(pad(VOICE["Am"], 3.0, 2600, 0.2, a=0.005), at(T), 0.4)
DRY.add(bass(45, 2.5, 0.25, 500), at(T))
DRY.add(bell(81, 0.2, 3.0), at(T))
VERB.add(bell(81, 0.2, 3.0), at(T), 0.5)
DRY.add(BOOM, at(T), 0.7)
DRY.add(CRASH, at(T), 0.2)
VERB.add(CRASH, at(T), 0.2)
DRY.add(KICK, at(T), 0.9)


# ------------------------------------------------------------------ sound design (sfx stem)
def shaped_noise(n, fc, width_oct, seed):
    """Noise whose spectrum is a log-gaussian band centred on fc(t) Hz (t in seconds, vectorised)."""
    nper, hop = 1024, 256
    nfr = n // hop + 6
    tt = np.arange(nfr) * hop / SR
    fq = np.fft.rfftfreq(nper, 1 / SR)
    lf = np.log2(np.maximum(fq, 20.0))
    mag = np.exp(-0.5 * ((lf[:, None] - np.log2(fc(tt))[None, :]) / width_oct) ** 2)
    ph = np.random.default_rng(seed).uniform(0, 2 * np.pi, mag.shape)
    _, x = signal.istft(mag * np.exp(1j * ph), SR, nperseg=nper, noverlap=nper - hop)
    x = np.asarray(x, np.float64)[:n]
    x = np.pad(x, (0, n - len(x)))
    return (x / (np.abs(x).max() + 1e-9)).astype(f32)


def whoosh(pre, post, f0, f1, f2, width, seed, rise=2.4, tail=0.12):
    """Swelling noise band that peaks `pre` seconds in: place that point on the beat."""
    n = at(pre + post)

    def fc(t):
        up = f0 * (f1 / f0) ** np.clip(t / pre, 0, 1)
        dn = f1 * (f2 / f1) ** np.clip((t - pre) / post, 0, 1)
        return np.where(t < pre, up, dn)

    x = shaped_noise(n, fc, width, seed)
    t = np.arange(n) / SR
    env = np.where(t < pre, (t / pre) ** rise, np.exp(-(t - pre) / tail))
    env *= np.clip((pre + post - t) / 0.06, 0, 1)
    return (x * env).astype(f32)


def thump():
    n = at(0.4)
    t = np.arange(n) / SR
    f = 44 + 60 * np.exp(-t / 0.045)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.12) * np.minimum(1, t / 0.003)
    return x.astype(f32)


def pan_sweep(x, p0, p1):
    u = np.linspace(0, 1, len(x))
    u = u * u * (3 - 2 * u)
    a = (p0 + (p1 - p0) * u + 1) * math.pi / 4
    return np.stack([x * np.cos(a) * 1.414, x * np.sin(a) * 1.414]).astype(f32)


def pop(m):
    n = at(0.35)
    t = np.arange(n) / SR
    f = mtof(m) * (1 + 0.6 * np.exp(-t / 0.012))
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.07)
    x += 0.35 * np.sin(2 * np.pi * np.cumsum(2 * f) / SR) * np.exp(-t / 0.03)
    x += filt(noise(n), "high", 3000) * np.exp(-t / 0.004) * 0.25
    return (x * np.minimum(1, t / 0.0015)).astype(f32)


def tick():
    n = at(0.05)
    t = np.arange(n) / SR
    x = np.sin(2 * np.pi * 3200 * t) * np.exp(-t / 0.006)
    x += filt(noise(n), "high", 5000) * np.exp(-t / 0.002) * 0.5
    return (x * np.minimum(1, t / 0.0005)).astype(f32)


def sparkle():
    n = at(2.0)
    x = np.zeros(n, f32)
    for k, m in enumerate((88, 93, 96, 100)):
        b = bell(m, 1.0, 1.6)[: n - at(0.055 * k)]
        x[at(0.055 * k): at(0.055 * k) + len(b)] += b * (1 - 0.12 * k)
    return x


def wipe_sweep(D):
    n = at(D + 0.5)

    def fc(t):
        u = np.clip(t / D, 0, 1)
        e = np.where(u < 0.5, 4 * u ** 3, 1 - (-2 * u + 2) ** 3 / 2)
        return 1500 * (7000 / 1500) ** e

    x = shaped_noise(n, fc, 0.45, 505)
    t = np.arange(n) / SR
    env = np.where(t < D, np.sin(np.pi * np.clip(t / D, 0, 1)) ** 1.2, 0) + np.exp(-np.abs(t - D / 2) / 0.25) * 0.3
    return (x * env).astype(f32)


import pyloudnorm as pyln  # noqa: E402

_METER = pyln.Meter(SR, block_size=0.4)


def lufs_m(x):
    x = np.asarray(x, np.float64)
    if x.ndim == 2:
        x = x.T
    n, step = at(0.4), at(0.05)
    if len(x) < n:
        x = np.concatenate([x, np.zeros((n - len(x),) + x.shape[1:])])
    best = -120.0
    for i in range(0, len(x) - n + 1, step):
        v = _METER.integrated_loudness(x[i:i + n])
        if np.isfinite(v):
            best = max(best, v)
    return best


def level(x, rel):
    """Scale a one-shot so its loudest 400 ms sits `rel` LU from the reference (-20 LUFS)."""
    return (x * 10 ** ((-20.0 + rel - lufs_m(x)) / 20)).astype(f32)


hook_end = fr(next(s["end"] for s in cues["sections"] if s["type"] == "drop"))
REL = dict(slide=0.0, push=-1.0, thump=-9.0, step=-6.0, pop=-3.0, ticks=-6.0, sparkle=-4.0, swell=-8.0, wipe=-4.0)
HOOK_BOOST = 8.0  # dB: the hook has no voice and the music is not ducked there
W_SLIDE = level(whoosh(0.40, 0.45, 520, 3000, 1100, 0.55, 101), REL["slide"])
_pl, _pr = whoosh(0.45, 0.60, 320, 1900, 800, 0.75, 202, 2.0, 0.18), whoosh(0.45, 0.60, 320, 1900, 800, 0.75, 203, 2.0, 0.18)
_k = 10 ** ((-20.0 + REL["push"] - lufs_m(np.stack([_pl, _pr]))) / 20)
W_PUSH = (np.stack([_pl, _pr]) * _k).astype(f32)
W_STEP = level(whoosh(0.36, 0.50, 800, 2800, 1500, 0.5, 303, 1.8, 0.16), REL["step"])
THUMP = level(thump(), REL["thump"])
PENTA = [81, 84, 86, 88, 91]
POPS = [level(pop(m), REL["pop"]) for m in PENTA]
TICK = tick()
_seq = np.zeros(at(1.0), f32)
for f in events["ticks"]:
    i = at(fr(f) - fr(events["ticks"][0]))
    _seq[i:i + len(TICK)] += TICK
TICK = (TICK * 10 ** ((-20.0 + REL["ticks"] - lufs_m(_seq)) / 20)).astype(f32)
SPARK = level(sparkle(), REL["sparkle"])
SWELL = level(whoosh(0.9, 1.4, 2500, 7000, 5000, 0.6, 404, 2.0, 0.45), REL["swell"])


def boost(T):
    return 10 ** (HOOK_BOOST / 20) if T < hook_end else 1.0


for tr in events["transitions"]:
    T = fr(tr["frame"])
    if tr["kind"] == "slide":  # picture moves right-to-left when dir=+1
        d = tr["dir"]
        SFX.add(pan_sweep(W_SLIDE, 0.75 * d, -0.75 * d), at(T - 0.40), boost(T))
        SVERB.add(W_SLIDE, at(T - 0.40), 0.25 * boost(T))
        SFX.add(THUMP, at(T), boost(T))
    elif tr["kind"] == "push":
        SFX.add(W_PUSH, at(T - 0.45), boost(T))
        SVERB.add(W_PUSH, at(T - 0.45), 0.25 * boost(T))
        SFX.add(THUMP, at(T), boost(T))
for f in events["steps"]:  # camera move that starts on this beat
    T = fr(f)
    SFX.add(W_STEP, at(T), boost(T))
for p in events["pops"]:
    T = fr(p["frame"])
    x = POPS[p["idx"] % len(POPS)]
    SFX.add(x, at(T), boost(T), pan=-0.3 + 0.15 * p["idx"])
    SVERB.add(x, at(T), 0.35 * boost(T))
for f in events["ticks"]:
    T = fr(f)
    SFX.add(TICK, at(T), boost(T), pan=0.1)
for f in events["sparkle"]:
    T = fr(f)
    SFX.add(SPARK, at(T), boost(T), pan=0.05)
    SVERB.add(SPARK, at(T), 0.5 * boost(T))
for f in events["swell"]:
    T = fr(f)
    SFX.add(SWELL, at(T), boost(T))
    SVERB.add(SWELL, at(T), 0.4 * boost(T))
for wv in events["wipe"]:
    T, D = fr(wv["frame"]), wv["dur"] / FPS
    x = level(wipe_sweep(D), REL["wipe"])
    SFX.add(pan_sweep(x, -0.6, 0.6), at(T), boost(T))
    SVERB.add(x, at(T), 0.3 * boost(T))
    b = level(bell(93, 1.0, 2.0), REL["wipe"] - 3)
    SFX.add(b, at(T + D / 2), boost(T), pan=0.1)
    SVERB.add(b, at(T + D / 2), 0.4 * boost(T))

# ------------------------------------------------------------------ effects & master
def delay_pingpong(bus, d=0.375, fb=0.34, taps=5, mix=0.35):
    D = at(d)
    l, r = bus.l.copy(), bus.r.copy()
    mono = (bus.l + bus.r) * 0.5
    for k in range(1, taps + 1):
        g = mix * fb ** (k - 1)
        tgt = r if k % 2 else l
        tgt[k * D:] += g * mono[:N - k * D]
    return l, r


al, ar = delay_pingpong(ARP)
SIDE.l += al
SIDE.r += ar
VERB.l += 0.35 * ARP.l
VERB.r += 0.35 * ARP.r


def reverb_ir(sec=2.6, decay=0.62):
    n = at(sec)
    t = np.arange(n) / SR
    env = np.exp(-t / decay * 3.0) * np.minimum(1, t / 0.02)
    out = []
    for _ in range(2):
        x = noise(n) * env
        x = filt(x, "low", 5200)
        out.append(x / np.sqrt(np.sum(x ** 2)))
    pre = at(0.018)
    return [np.concatenate([np.zeros(pre, f32), o]).astype(f32) for o in out]


IRL, IRR = reverb_ir()


def wet(bus):
    return (signal.oaconvolve(bus.l, IRL)[:N].astype(f32), signal.oaconvolve(bus.r, IRR)[:N].astype(f32))


hp = sos("high", 28, 2)
stems = {}
for name, dry, side, verb in (("bed", DRY, SIDE, VERB), ("hits", HITS, None, HVERB), ("sfx", SFX, None, SVERB)):
    wl, wr = wet(verb)
    L = dry.l + (side.l * SC if side else 0) + 0.55 * wl
    R = dry.r + (side.r * SC if side else 0) + 0.55 * wr
    stems[name] = [signal.sosfilt(hp, L).astype(f32), signal.sosfilt(hp, R).astype(f32)]
end = at(cues["total"] / FPS)
fade = np.linspace(1, 0, at(1.2)).astype(f32)
peak = max(np.abs(stems["bed"][c] + stems["hits"][c]).max() for c in (0, 1))
OUT.mkdir(parents=True, exist_ok=True)
for name, (L, R) in stems.items():
    st = np.stack([L[:end], R[:end]], 1) * (0.9 / peak)
    st[-len(fade):] *= fade[:, None]
    wavfile.write(OUT / f"{name}.wav", SR, st.astype(np.float32))
    print(name, round(len(st) / SR, 1), "s peak", round(float(np.abs(st).max()), 3))
