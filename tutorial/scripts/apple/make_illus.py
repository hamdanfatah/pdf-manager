"""Illustrations (installer steps that cannot be screenshotted safely). Writes illus/*.png and illus/rects.json."""
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).parent / "illus"
OUT.mkdir(exist_ok=True)
FD = Path(r"C:\Windows\Fonts")
S = 2  # draw at 2x, store at 1x for crisp anti-aliasing


def F(size, w="r"):
    return ImageFont.truetype(str(FD / {"r": "segoeui.ttf", "b": "segoeuib.ttf", "sb": "seguisb.ttf",
                                         "l": "segoeuil.ttf"}[w]), int(size * S))


def canvas(w, h, color):
    im = Image.new("RGB", (w * S, h * S), color)
    return im, ImageDraw.Draw(im)


def save(im, name):
    im.resize((im.width // S, im.height // S), Image.LANCZOS).save(OUT / name)


def R(*v):
    return [x * S for x in v]


rects = {}
WW, HH = 1600, 1000

# ---- smart_0: files received (dark panel)
im, d = canvas(WW, HH, (22, 22, 24))
d.text(R(90, 80), "File yang Anda terima", font=F(54, "b"), fill=(245, 245, 247))
d.text(R(92, 160), "Satu installer, ditambah dua file teks pendamping.", font=F(30), fill=(161, 161, 166))
rows = [("EXE", "PDF-Manager-1.0.0-setup.exe", "Installer · 129 MB", (41, 151, 255)),
        ("TXT", "SHA256SUMS.txt", "Kode untuk cek keaslian (opsional)", (72, 72, 78)),
        ("TXT", "CARA-MEMASANG.txt", "Panduan singkat", (72, 72, 78))]
for i, (tag, name, desc, col) in enumerate(rows):
    y = 280 + i * 210
    d.rounded_rectangle(R(90, y, WW - 90, y + 170), 28 * S, fill=(32, 32, 35))
    d.rounded_rectangle(R(130, y + 30, 240, y + 140), 22 * S, fill=col)
    tw = d.textlength(tag, font=F(32, "b"))
    d.text((185 * S - tw / 2, (y + 63) * S), tag, font=F(32, "b"), fill=(255, 255, 255))
    d.text(R(280, y + 32), name, font=F(44, "sb"), fill=(245, 245, 247))
    d.text(R(282, y + 98), desc, font=F(30), fill=(161, 161, 166))
save(im, "smart_0.png")
rects["smart_0"] = [90, 280, WW - 90, 450]

# ---- smart_1 / smart_2: SmartScreen (illustration)
for k in (1, 2):
    im, d = canvas(WW, HH, (0, 99, 177))
    d.text(R(110, 110), "Windows protected your PC", font=F(76, "l"), fill=(255, 255, 255))
    d.text(R(112, 260), "Microsoft Defender SmartScreen prevented an unrecognized app from", font=F(36), fill=(255, 255, 255))
    d.text(R(112, 312), "starting. Running this app might put your PC at risk.", font=F(36), fill=(255, 255, 255))
    if k == 1:
        d.text(R(112, 400), "More info", font=F(36, "sb"), fill=(255, 255, 255))
        d.line(R(112, 448, 268, 448), fill=(255, 255, 255), width=3 * S)
        rects["smart_1"] = [100, 392, 282, 458]
    else:
        d.text(R(112, 400), "App:", font=F(36), fill=(255, 255, 255))
        d.text(R(330, 400), "PDF-Manager-1.0.0-setup.exe", font=F(36), fill=(255, 255, 255))
        d.text(R(112, 456), "Publisher:", font=F(36), fill=(255, 255, 255))
        d.text(R(330, 456), "Unknown publisher", font=F(36), fill=(255, 255, 255))
        rects["smart_2"] = [WW - 700, HH - 170, WW - 380, HH - 70]
    d.line(R(0, HH - 210, WW, HH - 210), fill=(60, 140, 205), width=2 * S)
    if k == 2:
        d.rectangle(R(WW - 700, HH - 170, WW - 380, HH - 70), outline=(255, 255, 255), width=3 * S)
        tw = d.textlength("Run anyway", font=F(36))
        d.text(((WW - 540) * S - tw / 2, (HH - 144) * S), "Run anyway", font=F(36), fill=(255, 255, 255))
    d.rectangle(R(WW - 350, HH - 170, WW - 60, HH - 70), fill=(255, 255, 255))
    tw = d.textlength("Don't run", font=F(36))
    d.text(((WW - 205) * S - tw / 2, (HH - 144) * S), "Don't run", font=F(36), fill=(30, 30, 30))
    save(im, f"smart_{k}.png")

# ---- finish_0..2: last installer page (illustration)
FW, FH = 1400, 980
for k in range(3):
    im, d = canvas(FW, FH, (255, 255, 255))
    d.rectangle(R(0, 0, FW, 70), fill=(243, 243, 243))
    d.text(R(28, 16), "Instalasi Program PDF Manager 1.0.0", font=F(30), fill=(20, 20, 20))
    d.rectangle(R(0, 70, 430, FH - 130), fill=(20, 40, 120))
    d.text(R(480, 120), "Menyelesaikan instalasi", font=F(48, "b"), fill=(20, 20, 20))
    d.text(R(480, 186), "PDF Manager 1.0.0", font=F(48, "b"), fill=(20, 20, 20))
    d.text(R(482, 290), "PDF Manager 1.0.0 sudah terpasang di komputer ini.", font=F(32), fill=(30, 30, 30))
    for i, (lbl, on) in enumerate([("Buka PDF Manager sekarang", True), ("Buat shortcut di Desktop", True)]):
        y = 400 + i * 80
        d.rectangle(R(482, y, 522, y + 40), fill=(255, 255, 255), outline=(110, 110, 110), width=2 * S)
        if on:
            d.line(R(490, y + 20, 502, y + 32, 516, y + 8), fill=(0, 103, 192), width=5 * S)
        d.text(R(540, y - 2), lbl, font=F(34), fill=(20, 20, 20))
    d.line(R(0, FH - 130, FW, FH - 130), fill=(222, 222, 222), width=2 * S)
    d.rectangle(R(FW - 270, FH - 96, FW - 50, FH - 36), fill=(245, 246, 248), outline=(0, 103, 192), width=2 * S)
    tw = d.textlength("Selesai", font=F(34))
    d.text(((FW - 160) * S - tw / 2, (FH - 88) * S), "Selesai", font=F(34), fill=(20, 20, 20))
    if k == 2:
        d.rounded_rectangle(R(220, 190, FW - 220, 760), 28 * S, fill=(32, 34, 40))
        d.text(R(290, 240), "Menu Start", font=F(34, "sb"), fill=(205, 208, 215))
        d.rounded_rectangle(R(290, 320, FW - 290, 410), 16 * S, fill=(52, 56, 66))
        d.text(R(330, 340), "Cari: PDF Manager", font=F(34), fill=(220, 224, 230))
        d.rounded_rectangle(R(290, 470, 420, 600), 26 * S, fill=(41, 151, 255))
        tw = d.textlength("PDF", font=F(40, "b"))
        d.text((355 * S - tw / 2, 510 * S), "PDF", font=F(40, "b"), fill=(255, 255, 255))
        d.text(R(450, 505), "PDF Manager", font=F(44, "sb"), fill=(255, 255, 255))
    save(im, f"finish_{k}.png")
rects["finish_0"] = [472, 470, 900, 530]
rects["finish_1"] = [FW - 280, FH - 106, FW - 40, FH - 26]
rects["finish_2"] = [280, 460, 820, 610]
(OUT / "rects.json").write_text(json.dumps(rects, indent=1))
print("ok", sorted(p.name for p in OUT.glob("*.png")))
