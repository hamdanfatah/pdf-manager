"""Draw the application icon (ui/pdfmanager.ico) to match the brand mark in the sidebar.

The brand mark is a blue rounded square with "PDF" in white. Below 32 px the letters are
unreadable, so the small sizes show a white page with a folded corner instead.

Usage:  .venv\\Scripts\\python installer\\make_icon.py
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
ACCENT = (15, 108, 189, 255)      # --accent in ui/app.css
WHITE = (255, 255, 255, 255)
FONT = ROOT / "pdfm" / "fonts" / "LiberationSans-Bold.ttf"
SIZES = (16, 20, 24, 32, 40, 48, 64, 96, 128, 256)


def draw(size: int) -> Image.Image:
    scale = 4                                   # draw large, then downsample for clean edges
    s = size * scale
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    pad = round(s * 0.04)
    d.rounded_rectangle((pad, pad, s - pad, s - pad), radius=round(s * 0.2), fill=ACCENT)
    if size >= 32:
        font = ImageFont.truetype(str(FONT), round(s * 0.36))
        box = d.textbbox((0, 0), "PDF", font=font)
        w, h = box[2] - box[0], box[3] - box[1]
        d.text(((s - w) / 2 - box[0], (s - h) / 2 - box[1]), "PDF", font=font, fill=WHITE)
    else:
        x0, y0, x1, y1 = s * 0.28, s * 0.2, s * 0.72, s * 0.8
        fold = s * 0.16
        d.polygon([(x0, y0), (x1 - fold, y0), (x1, y0 + fold), (x1, y1), (x0, y1)], fill=WHITE)
        d.polygon([(x1 - fold, y0), (x1 - fold, y0 + fold), (x1, y0 + fold)], fill=(190, 215, 240, 255))
    return im.resize((size, size), Image.LANCZOS)


def main() -> None:
    out = ROOT / "ui" / "pdfmanager.ico"
    images = [draw(n) for n in SIZES]
    images[-1].save(out, format="ICO", sizes=[(n, n) for n in SIZES], append_images=images[:-1])
    images[-1].save(ROOT / "installer" / "icon-preview.png")
    print(out, out.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
