"""Decode narration mp3s, trim long pauses (same filter as the narrated version) and save as 48 kHz mono WAV."""
import json, subprocess, sys
from pathlib import Path
import numpy as np
from scipy.io import wavfile

src, dst = Path(sys.argv[1]), Path(sys.argv[2])
dst.mkdir(parents=True, exist_ok=True)
AF = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05:"
      "stop_periods=-1:stop_duration=0.35:stop_threshold=-45dB:stop_silence=0.35,"
      "areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.1,areverse")
lens = {}
for mp3 in sorted(src.glob("*.mp3")):
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", str(mp3), "-af", AF, "-f", "s16le", "-ac", "1", "-ar", "48000", "-"],
                         capture_output=True, check=True).stdout
    a = np.frombuffer(pcm, np.int16)
    wavfile.write(dst / (mp3.stem + ".wav"), 48000, a)
    lens[mp3.stem] = len(a) / 48000
(dst / "lengths.json").write_text(json.dumps(lens, indent=1))
print(len(lens), "clips,", round(sum(lens.values()), 1), "s")
