"""Render the PDF Manager tutorial video (1920x1080, 30 fps) from real screenshots.

Usage: python render.py <shots_dir> <out.mp4> [--preview]
"""
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

SHOTS = Path(sys.argv[1])
OUT = Path(sys.argv[2])
PREVIEW = "--preview" in sys.argv
W, H, FPS = 1920, 1080, 30
FD = Path(r"C:\Windows\Fonts")

BG = (241, 244, 248)
INK = (22, 30, 44)
MUTED = (92, 102, 118)
FAINT = (150, 158, 170)
BLUE = (26, 103, 210)
BLUE_SOFT = (226, 236, 251)
ORANGE = (245, 140, 20)
GREEN = (22, 140, 80)
WHITE = (255, 255, 255)
NAVY = (14, 32, 66)


def F(size, w="r"):
    name = {"r": "segoeui.ttf", "b": "segoeuib.ttf", "sb": "seguisb.ttf", "l": "segoeuil.ttf"}[w]
    p = FD / name
    if not p.exists():
        p = FD / "segoeuib.ttf"
    return ImageFont.truetype(str(p), size)


def wrap(d, text, font, width):
    words, lines, cur = text.split(), [], ""
    for w_ in words:
        t = (cur + " " + w_).strip()
        if d.textlength(t, font=font) <= width:
            cur = t
        else:
            lines.append(cur)
            cur = w_
    if cur:
        lines.append(cur)
    return lines


def text_block(d, xy, text, font, fill, width, gap=1.32):
    x, y = xy
    lh = int(font.size * gap)
    for ln in wrap(d, text, font, width):
        d.text((x, y), ln, font=font, fill=fill)
        y += lh
    return y


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def shadowed_card(base, img, x, y, radius=18):
    w, h = img.size
    sh = Image.new("L", (w + 80, h + 80), 0)
    ImageDraw.Draw(sh).rounded_rectangle([40, 48, 40 + w, 48 + h], radius, fill=70)
    sh = sh.filter(ImageFilter.GaussianBlur(18))
    base.paste((120, 130, 150), (x - 40, y - 40), sh)
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], radius, fill=255)
    base.paste(img, (x, y), mask)


CHAPTERS = ["Kegunaan", "Cara memasang", "Cara memakai"]


def chrome(img, chapter):
    """Bottom chapter bar shared by all content scenes."""
    d = ImageDraw.Draw(img)
    y = 1020
    x = 40
    d.text((x, y), "PDF Manager · Tutorial", font=F(22, "sb"), fill=MUTED)
    x = 1920 - 40
    for i in reversed(range(len(CHAPTERS))):
        label = f"{i + 1}  {CHAPTERS[i]}"
        f = F(22, "sb")
        tw = d.textlength(label, font=f)
        x0 = x - tw - 36
        active = i == chapter
        d.rounded_rectangle([x0, y - 6, x, y + 32], 19, fill=BLUE if active else (226, 230, 236))
        d.text((x0 + 18, y - 1), label, font=f, fill=WHITE if active else MUTED)
        x = x0 - 12


# ---------------------------------------------------------------------------------------- scenes
class Scene:
    """steps: list of (text, rect_or_None, extra_seconds). Each step has a static image; highlights animate."""

    def __init__(self, steps, statics, rects, durs, badges=True):
        self.statics, self.rects, self.durs, self.badges = statics, rects, durs, badges
        self.starts = [sum(durs[:i]) for i in range(len(durs))]
        self.dur = sum(durs)

    def frame(self, t):
        k = max(i for i, s in enumerate(self.starts) if s <= t + 1e-9)
        lt = t - self.starts[k]
        a = ease(lt / 0.35)
        if k > 0 and a < 1:
            im = Image.blend(self.statics[k - 1], self.statics[k], a)
        else:
            im = self.statics[k].copy()
        r = self.rects[k]
        if r:
            d = ImageDraw.Draw(im)
            g = ease(lt / 0.4)
            inf = int(26 * (1 - g))
            x0, y0, x1, y1 = r[0] - 10 - inf, r[1] - 10 - inf, r[2] + 10 + inf, r[3] + 10 + inf
            if g > 0.05:
                d.rounded_rectangle([x0 - 7, y0 - 7, x1 + 7, y1 + 7], 16, outline=(253, 222, 180), width=7)
                d.rounded_rectangle([x0, y0, x1, y1], 12, outline=ORANGE, width=5)
            if self.badges and g > 0.3:
                n = str(k + 1) if not isinstance(self.badges, list) else str(self.badges[k])
                cx, cy, rr = x0, y0, 22
                d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=ORANGE, outline=WHITE, width=3)
                f = F(26, "b")
                tw = d.textlength(n, font=f)
                d.text((cx - tw / 2, cy - 19), n, font=f, fill=WHITE)
        return im, (k > 0 and a < 1) or (r is not None and lt < 0.45)


def read_time(text):
    return max(3.0, 1.3 + len(text.split()) / 3.0)


def panel(img, kicker, title, items, cur, x=1388, w=492, y=110):
    """Right-hand explanation panel. items: list of texts; cur: index highlighted (or -1)."""
    d = ImageDraw.Draw(img)
    d.text((x, y), kicker.upper(), font=F(22, "b"), fill=BLUE)
    y = text_block(d, (x, y + 38), title, F(40, "b"), INK, w, 1.18) + 18
    for i, it in enumerate(items):
        active = i == cur
        f = F(25, "sb" if active else "r")
        lines = wrap(d, it, f, w - 66)
        hh = len(lines) * int(f.size * 1.34) + 26
        if active:
            d.rounded_rectangle([x - 10, y - 4, x + w, y + hh - 4], 14, fill=WHITE, outline=(250, 200, 140), width=2)
        cx, cy = x + 20, y + 22
        d.ellipse([cx - 17, cy - 17, cx + 17, cy + 17], fill=ORANGE if active else (214, 220, 230))
        n = str(i + 1)
        tw = d.textlength(n, font=F(21, "b"))
        d.text((cx - tw / 2, cy - 15), n, font=F(21, "b"), fill=WHITE if active else MUTED)
        yy = y + 8
        for ln in lines:
            d.text((x + 50, yy), ln, font=f, fill=INK if (active or cur < 0) else MUTED)
            yy += int(f.size * 1.34)
        y += hh + 10
    return y


def shot_scene(shot, chapter, kicker, title, steps, scale_w=1300, note=None, crop=None):
    """steps: list of (text, rect in screenshot px or None)."""
    src = Image.open(SHOTS / f"{shot}.png").convert("RGB")
    if crop:
        src = src.crop(crop)
    s = scale_w / src.width
    sh = int(src.height * s)
    if sh > 880:
        s = 880 / src.height
        sh = 880
    sw = int(src.width * s)
    small = src.resize((sw, sh), Image.LANCZOS)
    ox = 40 + (1300 - sw) // 2
    oy = 70 + (880 - sh) // 2 if sh < 880 else 70
    base = Image.new("RGB", (W, H), BG)
    shadowed_card(base, small, ox, oy, radius=12)
    chrome(base, chapter)
    statics, rects, durs = [], [], []
    texts = [t for t, _ in steps]
    for k, (t, r) in enumerate(steps):
        im = base.copy()
        endy = panel(im, kicker, title, texts, k)
        if note:
            d = ImageDraw.Draw(im)
            text_block(d, (1388, max(endy + 14, 880)), note, F(21), MUTED, 492)
        statics.append(im)
        if r:
            if crop:
                r = (r[0] - crop[0], r[1] - crop[1], r[2] - crop[0], r[3] - crop[1])
            rr = (ox + r[0] * s, oy + r[1] * s, ox + r[2] * s, oy + r[3] * s)
            rr = (max(rr[0], ox + 4), max(rr[1], oy + 4), min(rr[2], ox + sw - 4), min(rr[3], oy + sh - 4))
            rects.append(tuple(int(v) for v in rr))
        else:
            rects.append(None)
        durs.append(read_time(t))
    return Scene(steps, statics, rects, durs)


def card_scene(chapter, kicker, title, items, lead=None, extra=None, dur_first=2.2):
    """Full-width text card; items revealed one by one."""
    statics, durs = [], []
    for k in range(-1, len(items)):
        im = Image.new("RGB", (W, H), BG)
        if chapter is not None:
            chrome(im, chapter)
        d = ImageDraw.Draw(im)
        x, y, w = 200, 120, 1520
        d.text((x, y), kicker.upper(), font=F(26, "b"), fill=BLUE)
        y = text_block(d, (x, y + 44), title, F(64, "b"), INK, w, 1.15) + 10
        if lead:
            y = text_block(d, (x, y), lead, F(32), MUTED, w) + 24
        else:
            y += 24
        for i, it in enumerate(items[: k + 1]):
            cx, cy = x + 26, y + 30
            d.ellipse([cx - 24, cy - 24, cx + 24, cy + 24], fill=BLUE)
            n = str(i + 1)
            tw = d.textlength(n, font=F(28, "b"))
            d.text((cx - tw / 2, cy - 20), n, font=F(28, "b"), fill=WHITE)
            y = text_block(d, (x + 76, y + 6), it, F(34), INK, w - 80, 1.3) + 22
        if extra:
            extra(im, k)
        statics.append(im)
        durs.append(dur_first if k < 0 else read_time(items[k]))
    return Scene(None, statics, [None] * len(statics), durs)


def title_scene():
    im = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(im)
    for i in range(0, 1080, 4):  # soft vertical gradient
        c = tuple(int(NAVY[j] + (30 - 12) * i / 1080) for j in range(3))
        d.line([0, i, 1920, i], fill=c, width=4)
    d.rounded_rectangle([200, 330, 360, 490], 34, fill=BLUE)
    tw = d.textlength("PDF", font=F(62, "b"))
    d.text((280 - tw / 2, 372), "PDF", font=F(62, "b"), fill=WHITE)
    d.text((410, 318), "PDF Manager", font=F(104, "b"), fill=WHITE)
    d.text((414, 452), "Tutorial: kegunaan, cara memasang, dan cara memakai", font=F(40), fill=(200, 214, 238))
    d.text((414, 560), "Versi 1.0.0  ·  Windows 10 / 11  ·  bekerja tanpa internet", font=F(28, "sb"), fill=(140, 165, 205))
    return Scene(None, [im], [None], [5.0])


def chapter_scene(n, name, sub):
    im = Image.new("RGB", (W, H), BLUE)
    d = ImageDraw.Draw(im)
    d.text((200, 360), f"BAGIAN {n}", font=F(36, "b"), fill=(190, 214, 250))
    d.text((196, 410), name, font=F(110, "b"), fill=WHITE)
    d.text((202, 560), sub, font=F(36), fill=(214, 228, 252))
    return Scene(None, [im], [None], [3.2])


# ------------------------------------------------------------------ illustrations (installer bits)
def smartscreen_scene():
    texts = ["Klik dua kali file PDF-Manager-1.0.0-setup.exe.",
             "Jika muncul layar biru “Windows protected your PC” (Windows melindungi PC Anda), klik More info (Info selengkapnya).",
             "Lalu klik Run anyway (Tetap jalankan). Peringatan ini muncul karena installer belum memakai tanda tangan digital berbayar — bukan karena ada masalah."]
    statics, rects, durs = [], [], []
    for k in range(3):
        im = Image.new("RGB", (W, H), BG)
        chrome(im, 1)
        d = ImageDraw.Draw(im)
        bx, by, bw, bh = 60, 120, 1260, 760
        if k == 0:
            d.rounded_rectangle([bx, by, bx + bw, by + bh], 16, fill=(250, 251, 253), outline=(215, 220, 228), width=2)
            d.text((bx + 40, by + 30), "File yang diterima", font=F(30, "b"), fill=INK)
            files = [("PDF-Manager-1.0.0-setup.exe", "Installer · 129 MB"), ("SHA256SUMS.txt", "Kode untuk cek keaslian (opsional)"),
                     ("CARA-MEMASANG.txt", "Panduan singkat")]
            for i, (fn, desc) in enumerate(files):
                y = by + 110 + i * 150
                d.rounded_rectangle([bx + 40, y, bx + 140, y + 120], 10, fill=BLUE if i == 0 else (205, 212, 224))
                d.text((bx + 62, y + 38), "EXE" if i == 0 else "TXT", font=F(30, "b"), fill=WHITE)
                d.text((bx + 170, y + 22), fn, font=F(34, "sb"), fill=INK)
                d.text((bx + 170, y + 70), desc, font=F(26), fill=MUTED)
            rect = (bx + 30, by + 100, bx + 760, by + 240)
        else:
            blue = (0, 99, 177)
            d.rectangle([bx, by, bx + bw, by + bh], fill=blue)
            d.text((bx + 60, by + 70), "Windows protected your PC", font=F(54, "l"), fill=WHITE)
            d.text((bx + 60, by + 170), "Microsoft Defender SmartScreen prevented an unrecognized app from", font=F(28), fill=WHITE)
            d.text((bx + 60, by + 210), "starting. Running this app might put your PC at risk.", font=F(28), fill=WHITE)
            if k == 1:
                d.text((bx + 60, by + 280), "More info", font=F(28, "sb"), fill=WHITE)
                d.line([bx + 60, by + 318, bx + 178, by + 318], fill=WHITE, width=2)
                rect = (bx + 50, by + 274, bx + 190, by + 324)
            else:
                d.text((bx + 60, by + 280), "App:          PDF-Manager-1.0.0-setup.exe", font=F(28), fill=WHITE)
                d.text((bx + 60, by + 322), "Publisher:  Unknown publisher", font=F(28), fill=WHITE)
                rect = (bx + bw - 560, by + bh - 110, bx + bw - 300, by + bh - 40)
            d.line([bx, by + bh - 140, bx + bw, by + bh - 140], fill=(60, 140, 200), width=2)
            if k == 2:
                d.rectangle([bx + bw - 560, by + bh - 110, bx + bw - 300, by + bh - 40], outline=WHITE, width=2)
                d.text((bx + bw - 500, by + bh - 96), "Run anyway", font=F(28), fill=WHITE)
            d.rectangle([bx + bw - 280, by + bh - 110, bx + bw - 40, by + bh - 40], fill=(255, 255, 255))
            d.text((bx + bw - 225, by + bh - 96), "Don't run", font=F(28), fill=INK)
            d.text((bx + 20, by + bh + 16), "Ilustrasi — tampilan di komputer Anda bisa sedikit berbeda (bahasa Indonesia: “Info selengkapnya” → “Tetap jalankan”).",
                   font=F(22), fill=MUTED)
        panel(im, "Memasang · langkah 1", "Jalankan installer", texts, k)
        statics.append(im)
        rects.append(rect)
        durs.append(read_time(texts[k]))
    return Scene(None, statics, rects, durs)


def finish_scene():
    texts = ["Proses memasang selesai dalam beberapa saat. Centang “Buat shortcut di Desktop” bila mau.",
             "Klik Selesai. Dengan “Buka PDF Manager sekarang” tercentang, aplikasi langsung terbuka.",
             "Selanjutnya, buka “PDF Manager” dari menu Start atau shortcut Desktop."]
    statics, rects, durs = [], [], []
    for k in range(3):
        im = Image.new("RGB", (W, H), BG)
        chrome(im, 1)
        d = ImageDraw.Draw(im)
        bx, by, bw, bh = 200, 150, 1000, 700
        d.rectangle([bx, by, bx + bw, by + bh], fill=WHITE, outline=(200, 205, 214), width=2)
        d.rectangle([bx, by, bx + bw, by + 54], fill=(245, 246, 248))
        d.text((bx + 20, by + 12), "Instalasi Program PDF Manager 1.0.0", font=F(24), fill=INK)
        d.rectangle([bx, by + 54, bx + 300, by + bh - 90], fill=(20, 40, 120))
        d.text((bx + 340, by + 90), "Menyelesaikan instalasi", font=F(36, "b"), fill=INK)
        d.text((bx + 340, by + 140), "PDF Manager 1.0.0", font=F(36, "b"), fill=INK)
        d.text((bx + 340, by + 215), "PDF Manager 1.0.0 sudah terpasang di komputer ini.", font=F(24), fill=INK)
        for i, (lbl, on) in enumerate([("Buka PDF Manager sekarang", True), ("Buat shortcut di Desktop", k >= 0)]):
            y = by + 300 + i * 60
            d.rectangle([bx + 340, y, bx + 370, y + 30], fill=WHITE, outline=(110, 110, 110), width=2)
            if on:
                d.line([bx + 346, y + 15, bx + 354, y + 24, bx + 366, y + 6], fill=BLUE, width=4)
            d.text((bx + 385, y - 2), lbl, font=F(26), fill=INK)
        d.line([bx, by + bh - 90, bx + bw, by + bh - 90], fill=(220, 220, 220), width=2)
        d.rectangle([bx + bw - 200, by + bh - 66, bx + bw - 40, by + bh - 22], fill=(245, 246, 248), outline=BLUE, width=2)
        d.text((bx + bw - 158, by + bh - 62), "Selesai", font=F(26), fill=INK)
        d.text((bx, by + bh + 16), "Ilustrasi halaman terakhir installer.", font=F(22), fill=MUTED)
        if k == 2:
            # start-menu hint over the illustration
            d.rounded_rectangle([bx + 180, by + 160, bx + bw - 180, by + 560], 18, fill=(32, 36, 44))
            d.text((bx + 230, by + 200), "Menu Start", font=F(26, "sb"), fill=(200, 205, 215))
            d.rounded_rectangle([bx + 230, by + 260, bx + bw - 230, by + 330], 12, fill=(54, 60, 72))
            d.text((bx + 260, by + 276), "Cari: PDF Manager", font=F(26), fill=(220, 224, 230))
            d.rounded_rectangle([bx + 230, by + 360, bx + 330, by + 460], 18, fill=BLUE)
            d.text((bx + 252, by + 392), "PDF", font=F(30, "b"), fill=WHITE)
            d.text((bx + 350, by + 390), "PDF Manager", font=F(32, "sb"), fill=WHITE)
        rect = [(bx + 330, by + 350, bx + 720, by + 398), (bx + bw - 210, by + bh - 76, bx + bw - 30, by + bh - 12),
                (bx + 220, by + 350, bx + 640, by + 470)][k]
        endy = panel(im, "Memasang · langkah 4", "Selesai", texts, k)
        text_block(d, (1388, max(endy + 20, 760)), "Jika Windows memblokir tanpa tombol “Run anyway”, fitur Smart App Control sedang aktif. Jangan matikan fitur keamanan — hubungi pengirim installer.",
                   F(21), (150, 60, 20), 492)
        statics.append(im)
        rects.append(rect)
        durs.append(read_time(texts[k]))
    return Scene(None, statics, rects, durs)


# ---------------------------------------------------------------------------------------- script
def build():
    S = []
    S.append(title_scene())
    S.append(chapter_scene(1, "Kegunaan", "Apa yang bisa dilakukan PDF Manager"))
    S.append(card_scene(0, "Kegunaan", "Apa itu PDF Manager?", [
        "Kompres PDF menjadi jauh lebih kecil. Setiap hasil diperiksa otomatis agar teks dan angka tetap terbaca.",
        "Gabung, pisah, atur urutan, putar, hapus, dan ambil halaman.",
        "OCR bahasa Indonesia + Inggris, sehingga hasil scan bisa dicari dan disalin. Bisa disimpan sebagai PDF/A untuk arsip.",
        "Kunci dengan password, bersihkan data tersembunyi, tambahkan watermark dan nomor halaman.",
        "Semua berjalan di komputer Anda, tanpa internet. File asli tidak pernah ditimpa.",
    ], lead="Aplikasi Windows untuk mengolah PDF langsung di komputer Anda."))
    S.append(shot_scene("01_home", 0, "Kegunaan", "Satu jendela, semua alat", [
        ("Menu kiri berisi semua alat, dikelompokkan: Kompresi, Halaman, Konversi, OCR & Arsip, Keamanan, Stempel, dan Alat.", (2, 148, 361, 1090)),
        ("Bagian tengah untuk memilih file dan mengatur opsi.", (398, 230, 1000, 1161)),
        ("Kolom Hasil di kanan menampilkan kemajuan, hasil, dan laporan setiap pekerjaan.", (1060, 225, 1880, 430)),
    ]))
    # ---- install
    S.append(chapter_scene(2, "Cara memasang", "Sekali pasang, tanpa hak administrator dan tanpa internet"))
    S.append(card_scene(1, "Memasang", "Sebelum mulai", [
        "Windows 10 atau 11, 64-bit.",
        "Ruang disk kosong sekitar 600 MB (setelah terpasang sekitar 470 MB).",
        "Tidak perlu hak administrator, Python, atau koneksi internet.",
        "Siapkan file installer PDF-Manager-1.0.0-setup.exe yang Anda terima.",
    ]))
    S.append(smartscreen_scene())
    S.append(shot_scene("i1_welcome", 1, "Memasang · langkah 2", "Halaman pembuka", [
        ("Baca ringkasannya, lalu klik Lanjut.", (488, 514, 602, 548)),
    ], scale_w=1150))
    S.append(shot_scene("i2_directory", 1, "Memasang · langkah 3", "Lokasi instalasi", [
        ("Biarkan lokasi bawaan. Aplikasi dipasang di folder pengguna Anda, karena itu tidak perlu hak administrator.", (56, 342, 535, 378)),
        ("Klik Instal, lalu tunggu sampai proses menyalin file selesai.", (487, 513, 602, 548)),
    ], scale_w=1150))
    S.append(finish_scene())
    # ---- usage
    S.append(chapter_scene(3, "Cara memakai", "Contoh nyata dengan dokumen contoh (fiktif)"))
    S.append(shot_scene("02_compress_ready", 2, "Pola dasar", "Tiga langkah untuk semua alat", [
        ("Pilih alat di menu kiri.", (2, 148, 361, 1090)),
        ("Klik “Pilih file PDF” atau seret file ke jendela. File masuk ke daftar.", (398, 278, 1000, 532)),
        ("Atur opsi (bawaannya sudah aman), lalu klik tombol biru di bawah opsi. Hasil muncul di kolom kanan.", (398, 560, 1000, 1161)),
    ]))
    S.append(shot_scene("02_compress_ready", 2, "Kompres PDF", "Pilih tingkat kompresi", [
        ("Aman (lossless): tidak mengubah piksel atau teks sedikit pun. Cocok untuk dokumen resmi.", (398, 655, 1000, 775)),
        ("Seimbang (disarankan): ukuran turun jauh, teks dan angka tetap terbaca.", (398, 787, 1000, 907)),
        ("Maksimal: hasil paling kecil, cocok untuk scan berwarna. Tetap wajib lolos uji OCR.", (398, 919, 1000, 1039)),
        ("Bahasa dokumen dipakai untuk membandingkan hasil OCR sebelum dan sesudah kompresi.", (398, 1065, 1000, 1158)),
    ]))
    S.append(shot_scene("03_compress_running", 2, "Kompres PDF", "Proses berjalan", [
        ("Kemajuan tampil di kolom Hasil. Banyak file sekaligus diproses bergiliran.", (1088, 278, 1865, 503)),
        ("Indikator di kiri bawah menunjukkan proses yang berjalan. Tombol Batalkan menghentikannya; file asli tidak berubah.", (2, 1092, 361, 1161)),
    ]))
    S.append(shot_scene("04_compress_done", 2, "Kompres PDF", "Hasilnya (contoh nyata)", [
        ("Scan 4 halaman: 5,8 MB menjadi 522 KB — 11 kali lebih kecil, hemat 91%.", (1113, 416, 1840, 501)),
        ("5/5 verifikasi lolos: struktur, tampilan, teks, OCR ulang, serta link/bookmark dicek terhadap file asli.", (1113, 519, 1840, 606)),
        ("Klik Buka atau Tampilkan di folder. Hasil disimpan sebagai file baru, misalnya “Laporan (terkompresi).pdf”.", (1113, 624, 1462, 667)),
    ]))
    S.append(shot_scene("05_compress_report", 2, "Kompres PDF", "Detail laporan", [
        ("Klik “Detail laporan” untuk melihat setiap pemeriksaan G1–G5.", (1113, 640, 1825, 1100)),
        ("Contoh G4: halaman yang diubah dibaca ulang dengan 2 model OCR — 64 angka utuh, tidak ada yang hilang.", (1113, 978, 1825, 1095)),
    ]))
    S.append(shot_scene("06_merge_ready", 2, "Gabung PDF", "Menggabungkan beberapa file", [
        ("Masukkan beberapa PDF. Atur urutannya dengan tombol panah atau “Urutkan A–Z”.", (398, 441, 1015, 616)),
        ("Beri nama file hasil bila perlu. Bookmark per file dibuat otomatis.", (398, 750, 1015, 945)),
        ("Klik Gabungkan.", (398, 977, 615, 1042)),
    ]))
    S.append(shot_scene("07_merge_done", 2, "Gabung PDF", "Selesai", [
        ("3 file menjadi 1 PDF. Klik Buka untuk melihat hasilnya.", (1088, 247, 1865, 448)),
    ]))
    S.append(shot_scene("08_split", 2, "Pisah PDF", "Memecah satu PDF", [
        ("Pilih cara memisah: rentang halaman (mis. 1-3, 4-akhir), setiap N halaman, per halaman, per bookmark, atau per ukuran maksimum.", (398, 586, 1015, 829)),
        ("Klik Pisahkan. Hasil disimpan di folder baru “<nama file> (dipisah)”.", (398, 862, 626, 922)),
    ]))
    S.append(shot_scene("09_organize", 2, "Atur Halaman", "Mengatur halaman secara visual", [
        ("Semua halaman tampil sebagai gambar kecil. Klik untuk memilih (Ctrl/Shift untuk banyak), seret untuk mengubah urutan.", (1000, 345, 1268, 668)),
        ("Putar, Duplikat, Halaman kosong, atau Hapus. Tombol Reset mengembalikan semuanya.", (362, 178, 1800, 246)),
        ("Klik “Simpan PDF baru”, atau “Simpan pilihan saja” untuk menyimpan halaman terpilih.", (925, 248, 1395, 304)),
    ]))
    S.append(shot_scene("10_ocr_ready", 2, "OCR", "Membuat hasil scan bisa dicari", [
        ("Pilih bahasa dokumen (Indonesia + Inggris) dan model OCR: Akurat atau Cepat.", (398, 586, 1000, 900)),
        ("Opsi tambahan: luruskan halaman miring, putar otomatis, dan simpan sebagai PDF/A-2b untuk arsip.", (398, 918, 1000, 1100)),
    ]))
    S.append(shot_scene("11_ocr_done", 2, "OCR", "Selesai", [
        ("Tampilan halaman tidak berubah; hanya ditambah lapisan teks tak terlihat sehingga isi PDF bisa dicari dan disalin.", (1088, 247, 1865, 448)),
    ]))
    S.append(shot_scene("12_protect", 2, "Keamanan", "Kunci dengan Password", [
        ("Isi password dua kali, lalu atur izin mencetak, menyalin, dan mengubah. Enkripsi AES-256.", (398, 586, 1000, 1124)),
        ("Password tidak pernah disimpan oleh aplikasi. Catat dan jangan sampai lupa.", (398, 586, 1000, 790)),
    ]))
    S.append(shot_scene("13_watermark", 2, "Stempel", "Watermark", [
        ("Tulis teks (mis. RAHASIA), lalu atur ukuran, kepekatan, sudut, warna, dan halaman.", (398, 586, 1000, 1161)),
    ]))
    S.append(shot_scene("14_page_numbers", 2, "Stempel", "Nomor Halaman", [
        ("Pilih format (mis. “Halaman 1 dari 10” atau nomor Bates), posisi, nomor awal, dan ukuran huruf.", (398, 586, 1000, 1161)),
    ]))
    S.append(shot_scene("15_info", 2, "Alat", "Info & Diagnosa", [
        ("Lihat ringkasan file: ukuran, jumlah halaman, enkripsi, tanda tangan digital, form, dan lainnya.", (414, 421, 1112, 1117)),
        ("Lihat apa yang memakan ukuran, resolusi gambar, dan jenis halaman (scan atau teks digital).", (1137, 421, 1834, 1117)),
    ]))
    S.append(shot_scene("16_history", 2, "Aplikasi", "Riwayat", [
        ("Semua pekerjaan tercatat di sini (tanpa password). Klik untuk membuka laporannya lagi.", (395, 279, 1840, 460)),
    ]))
    S.append(shot_scene("17_settings", 2, "Aplikasi", "Pengaturan", [
        ("Lokasi file hasil: di folder yang sama dengan file asli, atau folder tertentu.", (424, 214, 1107, 526)),
        ("Atur mode kompresi, bahasa dan model OCR bawaan, serta tema terang atau gelap.", (1140, 214, 1836, 704)),
    ]))
    S.append(shot_scene("18_dark", 2, "Aplikasi", "Tema gelap", [
        ("Tampilan yang sama dengan tema gelap, nyaman untuk mata.", None),
    ]))
    S.append(card_scene(2, "Penting diingat", "Tips", [
        "File asli tidak pernah ditimpa. Hasil selalu disimpan sebagai file baru.",
        "PDF bertanda tangan digital ditolak secara bawaan, karena memprosesnya akan membatalkan tanda tangan.",
        "Memperbarui: jalankan installer versi baru. Pengaturan dan riwayat tetap tersimpan.",
        "Menghapus: Settings > Apps > Installed apps > PDF Manager > Uninstall.",
    ]))
    end = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(end)
    d.text((200, 400), "Selamat mencoba!", font=F(96, "b"), fill=WHITE)
    d.text((204, 540), "Ada pertanyaan? Hubungi orang yang mengirimkan aplikasi ini kepada Anda.", font=F(34), fill=(200, 214, 238))
    S.append(Scene(None, [end], [None], [4.5]))
    return S


def main():
    scenes = build()
    total = sum(s.dur for s in scenes)
    print(f"{len(scenes)} scenes, {total:.1f} s")
    if PREVIEW:
        OUT.mkdir(exist_ok=True)
        for i, s in enumerate(scenes):
            for k, st in enumerate(s.starts):
                im, _ = s.frame(st + 0.6)
                im.resize((960, 540)).save(OUT / f"s{i:02d}_{k}.png")
        return
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
           "-i", "-", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-shortest",
           "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-tune", "stillimage", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "64k", "-movflags", "+faststart",
           "-metadata", "title=PDF Manager - Tutorial", str(OUT)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    prev_last = None
    chapters = []
    t_acc = 0.0
    for i, s in enumerate(scenes):
        chapters.append((t_acc, i))
        n = int(round(s.dur * FPS))
        cache = None
        for f in range(n):
            t = f / FPS
            im, animating = s.frame(t)
            if prev_last is not None and t < 0.4:
                im = Image.blend(prev_last, im, ease(t / 0.4))
                animating = True
            if animating or cache is None:
                cache = im.tobytes()
            p.stdin.write(cache)
        prev_last = s.frame(s.dur - 1e-3)[0]
        t_acc += n / FPS
        print(f"scene {i + 1}/{len(scenes)} done", flush=True)
    p.stdin.close()
    p.wait()
    print("encoded", OUT, p.returncode)


if __name__ == "__main__":
    main()
