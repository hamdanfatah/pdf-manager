"""Synthesize narration clips with edge-tts (sends the narration text to Microsoft's TTS service).

Usage: python tts.py <speech.json> <audio_dir> [voice]
"""
import asyncio
import json
import subprocess
import sys
from pathlib import Path

import edge_tts

items = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
out = Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
voice = sys.argv[3] if len(sys.argv) > 3 else "id-ID-GadisNeural"
RATE = "+12%"


async def main():
    durs = {}
    for it in items:
        mp3 = out / f"{it['id']}.mp3"
        txt = out / f"{it['id']}.txt"
        if not (mp3.exists() and txt.exists() and txt.read_text(encoding="utf-8") == it["text"] + "|" + voice + "|" + RATE):
            for attempt in range(4):
                try:
                    await edge_tts.Communicate(it["text"], voice, rate=RATE).save(str(mp3))
                    break
                except Exception as e:  # transient network errors
                    print("retry", it["id"], e)
                    await asyncio.sleep(2 + attempt * 3)
            else:
                raise SystemExit(f"failed: {it['id']}")
            txt.write_text(it["text"] + "|" + voice + "|" + RATE, encoding="utf-8")
        d = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp3)],
                           capture_output=True, text=True, check=True).stdout.strip()
        durs[it["id"]] = float(d)
        print(it["id"], round(float(d), 2), flush=True)
    (out / "durations.json").write_text(json.dumps(durs, indent=1))
    print("total speech", round(sum(durs.values()), 1), "s")


asyncio.run(main())
