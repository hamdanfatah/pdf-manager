"""Spectrogram + loudness strip for a time window of a WAV. Usage: analyze.py in.wav out.png t0 t1 [marks...]"""
import sys
import numpy as np
from PIL import Image, ImageDraw
from scipy import signal
from scipy.io import wavfile

sr, x = wavfile.read(sys.argv[1])
x = x.astype(np.float32)
if x.ndim == 2:
    x = x.mean(1)
t0, t1 = float(sys.argv[3]), float(sys.argv[4])
marks = [float(m) for m in sys.argv[5:]]
seg = x[int(t0 * sr):int(t1 * sr)]
f, t, Z = signal.stft(seg, sr, nperseg=2048, noverlap=2048 - 480)
S = 20 * np.log10(np.abs(Z) + 1e-7)
fmax = 12000
keep = f <= fmax
S = S[keep][::-1]
fl = f[keep]
# log-frequency remap
H = 360
ys = np.geomspace(30, fmax, H)[::-1]
idx = np.clip(np.searchsorted(fl, ys), 0, len(fl) - 1)
S = np.abs(Z[keep])[idx]
S = 20 * np.log10(S + 1e-7)
img = np.clip((S + 90) / 80, 0, 1)
Wd = 1600
img = (np.asarray(Image.fromarray((img * 255).astype(np.uint8)).resize((Wd, H))) )
rgb = np.stack([img, (img * 0.7).astype(np.uint8), (255 - img) // 3], -1)
# loudness strip (RMS per 100 ms)
hop = int(0.1 * sr)
rms = np.array([np.sqrt(np.mean(seg[i:i + hop] ** 2) + 1e-12) for i in range(0, len(seg) - hop, hop)])
db = 20 * np.log10(rms + 1e-9)
strip = Image.new("RGB", (Wd, 160), (18, 18, 20))
d = ImageDraw.Draw(strip)
for i, v in enumerate(db):
    xx = int(i / len(db) * Wd)
    yy = int(np.clip((-v) / 60 * 160, 0, 159))
    d.line([xx, 159, xx, yy], fill=(80, 170, 255))
for y_db in (-10, -20, -30, -40):
    yy = int(-y_db / 60 * 160)
    d.line([0, yy, Wd, yy], fill=(70, 70, 70))
    d.text((4, yy - 12), f"{y_db} dB", fill=(160, 160, 160))
out = Image.new("RGB", (Wd, H + 160 + 20), (0, 0, 0))
out.paste(Image.fromarray(rgb), (0, 0))
out.paste(strip, (0, H))
d = ImageDraw.Draw(out)
for m in marks:
    xx = int((m - t0) / (t1 - t0) * Wd)
    d.line([xx, 0, xx, H + 160], fill=(255, 255, 255))
for s in range(int(t0), int(t1) + 1, max(1, int((t1 - t0) / 16))):
    xx = int((s - t0) / (t1 - t0) * Wd)
    d.text((xx + 2, H + 162), f"{s}s", fill=(200, 200, 200))
out.save(sys.argv[2])
print("ok", round(float(db.max()), 1), "dB max RMS")
