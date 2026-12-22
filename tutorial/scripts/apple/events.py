"""Sound-design event sheet taken from the same timeline the renderer uses.

Usage: python events.py events.json
Every frame number here is computed from the scene specs, so a sound lands on the
exact frame the picture does (all scene changes and steps sit on the 15-frame beat grid).
"""
import json
import sys

import timeline as TL

specs, total = TL.build()
objs = [TL.make(s) for s in specs]

ev = dict(fps=TL.FPS, transitions=[], steps=[], pops=[], ticks=[], sparkle=[], swell=[], wipe=[])
d = 1
for sp, o in zip(specs[1:], objs[1:]):
    t = dict(frame=sp["start"], kind=o.trans, cls=sp["cls"])
    if o.trans == "slide":  # same alternation as render.Engine: d=+1 -> picture moves right-to-left
        t["dir"] = d
        d = -d
    ev["transitions"].append(t)

for sp in specs:
    c, s0 = sp["cls"], sp["start"]
    if c == "Shot":
        for s in sp["steps"][1:]:
            ev["steps"].append(s0 + s["start"])
        wipe = sp.get("args", {}).get("wipe")
        if wipe:
            k = wipe[0]
            ev["wipe"].append(dict(frame=s0 + sp["steps"][k]["start"] + 22, dur=28))
    elif c == "Bento":  # tile i pops in at step i+1
        for i, s in enumerate(sp["steps"][1:]):
            ev["pops"].append(dict(frame=s0 + s["start"], idx=i))
    elif c == "Verify":  # five pills on the beats after the start, then "5/5 lolos."
        for i in range(5):
            ev["pops"].append(dict(frame=s0 + 15 * (i + 1), idx=i))
        ev["sparkle"].append(s0 + 90)
    elif c == "Numbers":  # counter 5939 -> 522 over frames 10..56, eased 1-(1-t)^4
        for u in range(5939 - 400, 522, -400):
            e = (5939 - u) / (5939 - 522)
            t = 1 - (1 - e) ** 0.25
            ev["ticks"].append(round(s0 + 10 + 46 * t, 2))
        ev["sparkle"].append(s0 + 60)
    elif c == "Intro":
        ev["swell"].append(s0 + 30)

json.dump(ev, open(sys.argv[1], "w"), indent=1)
print({k: len(v) for k, v in ev.items() if isinstance(v, list)})
