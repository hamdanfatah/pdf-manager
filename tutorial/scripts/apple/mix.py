"""Final soundtrack: narration over the score, two-band auto-ducking, loudness normalisation.

Usage: python mix.py cues.json events.json stems_dir clips_dir out.wav

* The voice is set to -16 LUFS (narration alone, gated).
* While the voice talks, the music is split at 200 Hz: the part above (pads, arps, claps - what
  masks speech) is pulled down to 16 LU under the voice, the part below (kick, bass) only to
  12 LU under it, so the beat keeps going under the narration.
* Gaps in the voice shorter than 1.6 s keep the music down (no pumping between sentences).
* The whole mix is normalised to -16 LUFS integrated with true peak <= -1 dBTP.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pyloudnorm as pyln
from scipy import signal
from scipy.io import wavfile
from scipy.ndimage import minimum_filter1d, uniform_filter1d

SR = 48000
SPEECH = -16.0  # LUFS, narration alone
HOOK = -15.0  # LUFS, the music-only hook (bed + hits over the 'drop' section)
HIGH_UNDER, LOW_UNDER = -16.0, -12.0  # LU relative to the voice, while it talks
HITS_DUCK, SFX_DUCK = -3.0, -2.0  # dB while the voice talks
SFX_REF = -22.0  # LUFS: loudest 400 ms of a slide whoosh in the final mix
MERGE = 1.6  # s
ATTACK, PRE, HOLD, RELEASE = 0.20, 0.03, 0.15, 0.70  # s
TARGET, CEIL_DB = -16.0, -1.5  # -1.5 in the WAV leaves room for AAC overshoot (<= -1 dBTP after encoding)
XOVER = 200.0

cues = json.load(open(sys.argv[1]))
events = json.load(open(sys.argv[2]))
stems_dir, clips_dir, out_path = Path(sys.argv[3]), Path(sys.argv[4]), Path(sys.argv[5])
FPS = cues["fps"]
meter = pyln.Meter(SR)


def load(p):
    sr, x = wavfile.read(p)
    assert sr == SR, (p, sr)
    return x.astype(np.float32)


def lufs(x):
    v = meter.integrated_loudness(np.asarray(x, np.float64))
    return v if np.isfinite(v) else -120.0


def sec(s):
    return int(round(s * SR))


bed, hits, sfx = (load(stems_dir / f"{n}.wav") for n in ("bed", "hits", "sfx"))
N = len(bed)

# ---------------------------------------------------------------- voice track
voice = np.zeros(N, np.float32)
iv = []
for n in cues["narration"]:
    c = load(clips_dir / f"{n['clip']}.wav")
    i0 = sec(n["frame"] / FPS)
    voice[i0:i0 + len(c)] += c[:N - i0]
    iv.append((i0, i0 + len(c), n["clip"]))
iv.sort()
over = [(a[2], b[2]) for a, b in zip(iv, iv[1:]) if b[0] < a[1]]
assert not over, f"overlapping narration: {over}"
voice = signal.sosfilt(signal.butter(2, 70, "high", fs=SR, output="sos"), voice).astype(np.float32)
V = np.stack([voice, voice], 1)
g_voice = 10 ** ((SPEECH - lufs(V)) / 20)
V *= g_voice

# ---------------------------------------------------------------- music level from the hook
drop = next(s for s in cues["sections"] if s["type"] == "drop")
a, b = sec(drop["start"] / FPS), sec(drop["end"] / FPS)
g_music = 10 ** ((HOOK - lufs(bed[a:b] + hits[a:b])) / 20)
bed *= g_music
hits *= g_music

# sfx stem: calibrate on the first slide whoosh (window centred on its beat)
T = next(t["frame"] for t in events["transitions"] if t["kind"] == "slide") / FPS
w = sfx[sec(T - 0.35):sec(T + 0.05)]
g_sfx = 10 ** ((SFX_REF - lufs(w)) / 20)
sfx *= g_sfx

# ---------------------------------------------------------------- split the bed at 200 Hz (linear phase)
h = signal.firwin(4001, XOVER, fs=SR).astype(np.float32)
low = np.stack([signal.oaconvolve(bed[:, c], h, mode="same") for c in (0, 1)], 1).astype(np.float32)
high = bed - low
del bed

# ---------------------------------------------------------------- duck regions
regions = []
for s0, s1, _ in iv:
    if regions and s0 - regions[-1][1] < sec(MERGE):
        regions[-1][1] = max(regions[-1][1], s1)
    else:
        regions.append([s0, s1])
bounds = sorted({sec(s["start"] / FPS) for s in cues["sections"]})


def pieces(r0, r1):
    cuts = [r0] + [x for x in bounds if r0 < x < r1] + [r1]
    return list(zip(cuts, cuts[1:]))


act = np.zeros(N, np.float32)  # 0..1, how much the voice is "on"
Dh = np.zeros(N, np.float32)  # duck depth in dB for the bands
Dl = np.zeros(N, np.float32)
log = []
for r0, r1 in regions:
    ps = []
    for p0, p1 in pieces(r0, r1):
        if p1 - p0 < sec(0.5) and ps:
            ps[-1] = (ps[-1][0], p1, ps[-1][2], ps[-1][3])
            continue
        lh, ll = lufs(high[p0:p1]), lufs(low[p0:p1])
        gh = float(np.clip(SPEECH + HIGH_UNDER - lh, -24, -1))
        gl = float(np.clip(SPEECH + LOW_UNDER - ll, -15, -2))
        ps.append((p0, p1, gh, gl))
        log.append((p0 / SR, p1 / SR, round(lh, 1), round(ll, 1), round(gh, 1), round(gl, 1)))
    u0, u1 = r0 - sec(PRE + ATTACK), r0 - sec(PRE)
    d0, d1 = r1 + sec(HOLD), r1 + sec(HOLD + RELEASE)
    u0c, d1c = max(u0, 0), min(d1, N)
    ramp_up = 0.5 - 0.5 * np.cos(np.pi * np.clip((np.arange(u0c, u1) - u0) / (u1 - u0), 0, 1))
    act[u0c:u1] = np.maximum(act[u0c:u1], ramp_up)
    act[u1:d0] = 1.0
    ramp_dn = 0.5 + 0.5 * np.cos(np.pi * np.clip((np.arange(d0, d1c) - d0) / (d1 - d0), 0, 1))
    act[d0:d1c] = np.maximum(act[d0:d1c], ramp_dn)
    Dh[u0c:r0], Dl[u0c:r0] = ps[0][2], ps[0][3]
    for p0, p1, gh, gl in ps:
        Dh[p0:p1], Dl[p0:p1] = gh, gl
    Dh[r1:d1c], Dl[r1:d1c] = ps[-1][2], ps[-1][3]
Dh = uniform_filter1d(Dh, sec(0.1))
Dl = uniform_filter1d(Dl, sec(0.1))

gh = (10 ** (act * Dh / 20)).astype(np.float32)[:, None]
gl = (10 ** (act * Dl / 20)).astype(np.float32)[:, None]
g_hits = (10 ** (act * HITS_DUCK / 20)).astype(np.float32)[:, None]
g_sfxd = (10 ** (act * SFX_DUCK / 20)).astype(np.float32)[:, None]

parts = dict(high=high * gh, low=low * gl, hits=hits * g_hits, sfx=sfx * g_sfxd)
del high, low, gh, gl
music = parts["high"] + parts["low"] + parts["hits"] + parts["sfx"]
mix = music + V

# ---------------------------------------------------------------- loudness + true-peak limiter
hpf = signal.firwin(48, 0.25 * 0.98) * 4  # BS.1770-4 style 4x oversampling, 12 taps per phase
phases = [hpf[k::4].astype(np.float32) for k in range(4)]


def true_peak_env(x):
    env = np.zeros(len(x), np.float32)
    for c in range(x.shape[1]):
        for ph in phases:
            np.maximum(env, np.abs(np.convolve(x[:, c], ph, mode="same")), out=env)
    return env


ceil = 10 ** (CEIL_DB / 20)
gain_db = TARGET - lufs(mix)
for it in range(3):
    y = mix * np.float32(10 ** (gain_db / 20))
    req = np.minimum(1.0, ceil / np.maximum(true_peak_env(y), 1e-9))
    R = sec(0.025)
    g = uniform_filter1d(minimum_filter1d(req, 2 * R + 1), 2 * R + 1).astype(np.float32)
    y *= g[:, None]
    L = lufs(y)
    gr = -20 * np.log10(np.maximum(g, 1e-9))
    print(f"pass {it}: pre-gain {gain_db:+.2f} dB -> {L:.2f} LUFS, limiter max {gr.max():.2f} dB, "
          f">1 dB on {100 * np.mean(gr > 1):.2f}% of samples")
    if abs(L - TARGET) < 0.15:
        break
    gain_db += TARGET - L
tp = 20 * np.log10(true_peak_env(y).max())
print(f"final {lufs(y):.2f} LUFS integrated, true peak ~{tp:.2f} dBTP")
wavfile.write(out_path, SR, y.astype(np.float32))

# ---------------------------------------------------------------- report
k = np.float32(10 ** (gain_db / 20))
on = act >= 0.999
idx = np.flatnonzero(on)
print(f"voice on {idx.size / SR:.0f} s of {N / SR:.0f} s; regions {len(regions)}")
Vy, My = V * k * g[:, None], music * k * g[:, None]
print(f"while talking: voice {lufs(Vy[on]):.1f} LUFS, music under it {lufs(My[on]):.1f} LUFS")
print("  parts under the voice:", {n: round(lufs((x * k * g[:, None])[on]), 1) for n, x in parts.items()})
for name, s0, s1 in [("lockup", 28.4, 35.8), ("chapter 1", 38.4, 40.9), ("bed1", 45, 110), ("bed2", 125, 215),
                     ("chapter 3", 220.4, 226.0), ("bed3", 240, 540), ("outro", 582.4, 590.1)]:
    i0, i1 = sec(s0), sec(s1)
    print(f"  {name:10s} voice {lufs(Vy[i0:i1]):6.1f}  music {lufs(My[i0:i1]):6.1f}  "
          f"(>200 Hz {lufs((parts['high'] * k * g[:, None])[i0:i1]):6.1f})")
print(f"hook (music only, {drop['start'] / FPS:.0f}-{drop['end'] / FPS:.0f} s): {lufs(y[a:b]):.1f} LUFS")
json.dump(dict(regions=[[r0 / SR, r1 / SR] for r0, r1 in regions], pieces=log, gain_db=gain_db,
               g_voice=float(g_voice), g_music=float(g_music), g_sfx=float(g_sfx)),
          open(out_path.with_suffix(".json"), "w"), indent=1)
