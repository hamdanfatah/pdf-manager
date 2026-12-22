"""Scene list, beat-quantised timing, narration placement and music cue sheet."""
import json
import math
from pathlib import Path

from common import BAR, BEAT, FPS

HERE = Path(__file__).parent
LEN = json.loads((HERE / "clips" / "lengths.json").read_text())
RECTS = json.loads((HERE / "illus" / "rects.json").read_text())
LEAD_F = 10          # narration starts 10 frames after its step begins
TAIL = 0.42          # seconds of air after each sentence

S = []


def add(cls, music, steps=None, fixed=None, **kw):
    S.append(dict(cls=cls, music=music, steps=steps or [], fixed=fixed, **kw))


def st(clip, text="", rect=None, img=None, stat=None, min_beats=4):
    return dict(clip=clip, text=text, rect=rect, img=img, stat=stat, min_beats=min_beats)


# ------------------------------------------------------------------ hook (music only, 14 bars)
add("Intro", "intro", fixed=120)
add("Reveal", "drop", fixed=120)
add("Montage", "drop", fixed=240)
add("Numbers", "drop", fixed=120)
add("Verify", "drop", fixed=120)
add("Offline", "drop", fixed=120)
add("Lockup", "lockup", [st("00_0", min_beats=16)], bar_len=True)

# ------------------------------------------------------------------ 1. Kegunaan
add("Chapter", "chapter", [st("01_0", min_beats=8)], bar=True, bar_len=True,
    args=dict(num=1, title="Kegunaan", sub="Apa yang bisa dilakukan PDF Manager."))
add("Hero", "bed1", [st("02_0")], trans="push",
    args=dict(eyebrow="Kegunaan", headline="Apa itu *PDF Manager?*",
              body="Aplikasi Windows untuk mengolah PDF langsung di komputer Anda.", img="04_compress_done",
              layout="center"))
add("Hero", "bed1", [st("02_1")], trans="slide",
    args=dict(eyebrow="Kompresi", headline="Jauh lebih kecil. *Tetap terbaca.*",
              body="Setiap hasil diperiksa otomatis agar teks dan angka tetap terbaca.", img="04_compress_done",
              rect=(1088, 278, 1865, 690), layout="left"))
add("Hero", "bed1", [st("02_2")], trans="slide",
    args=dict(eyebrow="Halaman", headline="Gabung. Pisah. *Atur.*",
              body="Gabung, pisah, atur urutan, putar, hapus, dan ambil halaman.", img="09_organize",
              rect=(362, 170, 1901, 700), layout="center"))
add("Hero", "bed1", [st("02_3")], trans="slide",
    args=dict(eyebrow="OCR & arsip", headline="Hasil scan *bisa dicari.*",
              body="OCR bahasa Indonesia dan Inggris. Bisa disimpan sebagai PDF/A untuk arsip.", img="10_ocr_ready",
              rect=(398, 560, 1000, 1110), layout="right"))
add("Hero", "bed1", [st("02_4")], trans="slide",
    args=dict(eyebrow="Keamanan & stempel", headline="Kunci. Bersihkan. *Stempel.*",
              body="Password AES-256, bersihkan data tersembunyi, tambahkan watermark dan nomor halaman.",
              img="12_protect", rect=(398, 560, 1000, 1124), layout="left"))
add("Hero", "bed1", [st("02_5")], trans="slide",
    args=dict(eyebrow="Privasi", headline="Semua di komputer Anda. *Tanpa internet.*",
              body="File asli tidak pernah ditimpa.", img="17_settings", rect=(362, 40, 1901, 205), layout="center"))
add("Shot", "bed1", [
    st("03_0", "Menu kiri berisi semua alat, dikelompokkan: Kompresi, Halaman, Konversi, OCR & Arsip, Keamanan, Stempel, dan Alat.", (2, 148, 361, 1090)),
    st("03_1", "Bagian tengah untuk memilih file dan mengatur opsi.", (398, 230, 1000, 1161)),
    st("03_2", "Kolom Hasil di kanan menampilkan kemajuan, hasil, dan laporan setiap pekerjaan.", (1060, 225, 1880, 430)),
], trans="push", args=dict(eyebrow="Kegunaan", title="Satu jendela, semua alat.", img="01_home"))

# ------------------------------------------------------------------ 2. Cara memasang
add("Chapter", "chapter", [st("04_0", min_beats=8)], bar=True, bar_len=True,
    args=dict(num=2, title="Cara memasang", sub="Sekali pasang. Tanpa hak administrator, tanpa internet."))
add("Bento", "bed2", [st("05_0"), st("05_1"), st("05_2"), st("05_3"), st("05_4")], trans="push",
    args=dict(eyebrow="Memasang", headline="Sebelum *mulai.*",
              tiles=[("Windows 10 / 11", "64-bit."),
                     ("± 600 MB", "Ruang disk kosong. Setelah terpasang sekitar 470 MB."),
                     ("Tanpa admin", "Tidak perlu hak administrator, Python, atau internet."),
                     ("1 installer", "PDF-Manager-1.0.0-setup.exe")]))
add("Shot", "bed2", [
    st("06_0", "Klik dua kali file PDF-Manager-1.0.0-setup.exe.", RECTS["smart_0"], "smart_0"),
    st("06_1", "Jika muncul layar biru “Windows protected your PC”, klik More info (Info selengkapnya).", RECTS["smart_1"], "smart_1"),
    st("06_2", "Klik Run anyway (Tetap jalankan). Peringatan muncul karena installer belum bertanda tangan digital berbayar, bukan karena ada masalah.", RECTS["smart_2"], "smart_2"),
], trans="push", args=dict(eyebrow="Memasang · langkah 1 · ilustrasi", title="Jalankan installer."))
add("Shot", "bed2", [st("07_0", "Baca ringkasannya, lalu klik Lanjut.", (488, 514, 602, 548))],
    args=dict(eyebrow="Memasang · langkah 2", title="Halaman pembuka.", img="i1_welcome"))
add("Shot", "bed2", [
    st("08_0", "Biarkan lokasi bawaan. Aplikasi dipasang di folder pengguna Anda, karena itu tidak perlu hak administrator.", (56, 342, 535, 378)),
    st("08_1", "Klik Instal, lalu tunggu sampai proses menyalin file selesai.", (487, 513, 602, 548)),
], args=dict(eyebrow="Memasang · langkah 3", title="Lokasi instalasi.", img="i2_directory"))
add("Shot", "bed2", [
    st("09_0", "Proses memasang selesai dalam beberapa saat. Centang “Buat shortcut di Desktop” bila mau.", RECTS["finish_0"], "finish_0"),
    st("09_1", "Klik Selesai. Dengan “Buka PDF Manager sekarang” tercentang, aplikasi langsung terbuka.", RECTS["finish_1"], "finish_1"),
    st("09_2", "Buka “PDF Manager” dari menu Start atau shortcut Desktop. Jika Windows memblokir tanpa tombol “Run anyway”, jangan matikan fitur keamanan — hubungi pengirim installer.", RECTS["finish_2"], "finish_2"),
], args=dict(eyebrow="Memasang · langkah 4 · ilustrasi", title="Selesai."))

# ------------------------------------------------------------------ 3. Cara memakai
add("Chapter", "chapter", [st("10_0", min_beats=8)], bar=True, bar_len=True,
    args=dict(num=3, title="Cara memakai", sub="Contoh nyata dengan dokumen fiktif."))
add("Shot", "bed3", [
    st("11_0", "Pilih alat di menu kiri.", (2, 148, 361, 1090)),
    st("11_1", "Klik “Pilih file PDF” atau seret file ke jendela. File masuk ke daftar.", (398, 278, 1000, 532)),
    st("11_2", "Atur opsi (bawaannya sudah aman), lalu klik tombol biru di bawah opsi. Hasil muncul di kolom kanan.", (398, 560, 1000, 1161)),
], trans="push", args=dict(eyebrow="Pola dasar", title="Tiga langkah untuk semua alat.", img="02_compress_ready"))
add("Shot", "bed3", [
    st("12_0", "Aman (lossless): tidak mengubah piksel atau teks sedikit pun. Cocok untuk dokumen resmi.", (398, 655, 1000, 775)),
    st("12_1", "Seimbang (disarankan): ukuran turun jauh, teks dan angka tetap terbaca.", (398, 787, 1000, 907)),
    st("12_2", "Maksimal: hasil paling kecil, cocok untuk scan berwarna. Tetap wajib lolos uji OCR.", (398, 919, 1000, 1039)),
    st("12_3", "Bahasa dokumen dipakai untuk membandingkan hasil OCR sebelum dan sesudah kompresi.", (398, 1065, 1000, 1158)),
], args=dict(eyebrow="Kompres PDF", title="Pilih tingkat kompresi.", img="02_compress_ready"))
add("Shot", "bed3", [
    st("13_0", "Kemajuan tampil di kolom Hasil. Banyak file sekaligus diproses bergiliran.", (1088, 278, 1865, 503)),
    st("13_1", "Indikator kiri bawah menunjukkan proses yang berjalan. Tombol Batalkan menghentikannya; file asli tidak berubah.", (2, 1092, 361, 1161)),
], args=dict(eyebrow="Kompres PDF", title="Proses berjalan.", img="03_compress_running"))
add("Shot", "bed3", [
    st("14_0", "Scan 4 halaman: 5,8 MB menjadi 522 KB.", (1113, 416, 1840, 501), stat=("×11,3", "lebih kecil · hemat 91%")),
    st("14_1", "Struktur, tampilan, teks, OCR ulang, serta link dan bookmark dicek terhadap file asli.", (1113, 519, 1840, 606), stat=("5/5", "verifikasi lolos")),
    st("14_2", "Klik Buka atau Tampilkan di folder. Hasil disimpan sebagai file baru, misalnya “Laporan (terkompresi).pdf”.", (1113, 624, 1462, 667)),
], args=dict(eyebrow="Kompres PDF", title="Hasilnya, contoh nyata.", img="04_compress_done"))
add("Shot", "bed3", [
    st("15_0", "Klik “Detail laporan” untuk melihat setiap pemeriksaan G1–G5.", (1113, 640, 1825, 1100)),
    st("15_1", "G4: halaman yang diubah dibaca ulang dengan 2 model OCR. Tidak ada angka yang hilang.", (1113, 978, 1825, 1095), stat=("64", "angka utuh")),
], args=dict(eyebrow="Kompres PDF", title="Detail laporan.", img="05_compress_report"))
add("Shot", "bed3", [
    st("16_0", "Masukkan beberapa PDF. Atur urutan dengan tombol panah atau “Urutkan A–Z”.", (398, 441, 1015, 616)),
    st("16_1", "Beri nama file hasil bila perlu. Bookmark per file dibuat otomatis.", (398, 750, 1015, 945)),
    st("16_2", "Klik Gabungkan.", (398, 977, 615, 1042)),
], args=dict(eyebrow="Gabung PDF", title="Menggabungkan beberapa file.", img="06_merge_ready"))
add("Shot", "bed3", [st("17_0", "3 file menjadi 1 PDF. Klik Buka untuk melihat hasilnya.", (1088, 247, 1865, 448))],
    args=dict(eyebrow="Gabung PDF", title="Selesai.", img="07_merge_done"))
add("Shot", "bed3", [
    st("18_0", "Pilih cara memisah: rentang halaman (mis. 1-3, 4-akhir), setiap N halaman, per halaman, per bookmark, atau per ukuran maksimum.", (398, 586, 1015, 829)),
    st("18_1", "Klik Pisahkan. Hasil disimpan di folder baru “<nama file> (dipisah)”.", (398, 862, 626, 922)),
], args=dict(eyebrow="Pisah PDF", title="Memecah satu PDF.", img="08_split"))
add("Shot", "bed3", [
    st("19_0", "Klik halaman untuk memilih (Ctrl/Shift untuk banyak), seret untuk mengubah urutan.", (1000, 345, 1268, 668)),
    st("19_1", "Putar, Duplikat, Halaman kosong, atau Hapus. Tombol Reset mengembalikan semuanya.", (362, 178, 1800, 246)),
    st("19_2", "Klik “Simpan PDF baru”, atau “Simpan pilihan saja” untuk halaman terpilih.", (925, 248, 1395, 304)),
], args=dict(eyebrow="Atur halaman", title="Mengatur halaman secara visual.", img="09_organize"))
add("Shot", "bed3", [
    st("20_0", "Pilih bahasa dokumen (Indonesia + Inggris) dan model OCR: Akurat atau Cepat.", (398, 586, 1000, 900)),
    st("20_1", "Opsi tambahan: luruskan halaman miring, putar otomatis, dan simpan sebagai PDF/A-2b untuk arsip.", (398, 918, 1000, 1100)),
], args=dict(eyebrow="OCR", title="Membuat hasil scan bisa dicari.", img="10_ocr_ready"))
add("Shot", "bed3", [st("21_0", "Tampilan halaman tidak berubah; hanya ditambah lapisan teks tak terlihat sehingga isi PDF bisa dicari dan disalin.", (1088, 247, 1865, 448), stat=("6,5 dtk", "untuk 4 halaman"))],
    args=dict(eyebrow="OCR", title="Selesai.", img="11_ocr_done"))
add("Shot", "bed3", [
    st("22_0", "Isi password dua kali, lalu atur izin mencetak, menyalin, dan mengubah.", (398, 586, 1000, 1124), stat=("AES-256", "enkripsi")),
    st("22_1", "Password tidak pernah disimpan oleh aplikasi. Catat dan jangan sampai lupa.", (398, 586, 1000, 790)),
], args=dict(eyebrow="Keamanan", title="Kunci dengan password.", img="12_protect"))
add("Shot", "bed3", [st("23_0", "Tulis teks (mis. RAHASIA), lalu atur ukuran, kepekatan, sudut, warna, dan halaman.", (398, 586, 1000, 1161))],
    args=dict(eyebrow="Stempel", title="Watermark.", img="13_watermark"))
add("Shot", "bed3", [st("24_0", "Pilih format (mis. “Halaman 1 dari 10” atau nomor Bates), posisi, nomor awal, dan ukuran huruf.", (398, 586, 1000, 1161))],
    args=dict(eyebrow="Stempel", title="Nomor halaman.", img="14_page_numbers"))
add("Shot", "bed3", [
    st("25_0", "Ringkasan file: ukuran, jumlah halaman, enkripsi, tanda tangan digital, form, dan lainnya.", (414, 421, 1112, 1117)),
    st("25_1", "Apa yang memakan ukuran, resolusi gambar, dan jenis halaman (scan atau teks digital).", (1137, 421, 1834, 1117)),
], args=dict(eyebrow="Alat", title="Info & Diagnosa.", img="15_info"))
add("Shot", "bed3", [st("26_0", "Semua pekerjaan tercatat di sini (tanpa password). Klik untuk membuka laporannya lagi.", (395, 279, 1840, 460))],
    args=dict(eyebrow="Aplikasi", title="Riwayat.", img="16_history"))
add("Shot", "bed3", [
    st("27_0", "Lokasi file hasil: di folder yang sama dengan file asli, atau folder tertentu.", (424, 214, 1107, 526)),
    st("27_1", "Mode kompresi, bahasa dan model OCR bawaan, serta tema terang atau gelap.", (1140, 214, 1836, 704)),
], args=dict(eyebrow="Aplikasi", title="Pengaturan.", img="17_settings"))
add("Shot", "bed3", [st("28_0", "Tampilan yang sama, kini dengan tema gelap.", None, min_beats=8)],
    args=dict(eyebrow="Aplikasi", title="Tema gelap.", img="04_compress_done", wipe=(0, "18_dark")))
add("Bento", "bed3", [st("29_0"), st("29_1"), st("29_2"), st("29_3"), st("29_4")], trans="push",
    args=dict(eyebrow="Penting diingat", headline="*Tips.*",
              tiles=[("File asli aman", "Tidak pernah ditimpa. Hasil selalu disimpan sebagai file baru."),
                     ("Tanda tangan digital", "PDF bertanda tangan ditolak secara bawaan, agar tanda tangannya tidak batal."),
                     ("Memperbarui", "Jalankan installer versi baru. Pengaturan dan riwayat tetap tersimpan."),
                     ("Menghapus", "Settings › Apps › Installed apps › PDF Manager › Uninstall.")]))
add("Outro", "outro", [st("30_0")], bar=True, bar_len=True, tail=2 * BAR)


# ------------------------------------------------------------------ build
def beats_for(clip, min_beats):
    need = LEAD_F / FPS + LEN[clip] + TAIL
    return max(min_beats, math.ceil(need / (BEAT / FPS) - 1e-6))


def build():
    out, t = [], 0
    for sp in S:
        sp = json.loads(json.dumps(sp))
        if sp.get("bar") and t % BAR:
            pad = BAR - t % BAR
            out[-1]["dur"] += pad
            out[-1]["steps"][-1]["dur"] += pad
            t += pad
        if sp["fixed"]:
            dur = sp["fixed"]
            steps = [dict(start=0, dur=dur, clip=None)]
        else:
            steps, cur = [], 0
            for s in sp["steps"]:
                d = beats_for(s["clip"], s["min_beats"]) * BEAT
                img = s.get("img") or sp.get("args", {}).get("img")
                steps.append(dict(s, img=img, start=cur, dur=d))
                cur += d
            dur = cur
            if sp.get("bar_len") and dur % BAR:
                extra = BAR - dur % BAR
                steps[-1]["dur"] += extra
                dur += extra
        if sp.get("tail"):
            sp["hit"] = dur
            steps[-1]["dur"] += sp["tail"]
            dur += sp["tail"]
        sp.update(start=t, dur=dur, steps=steps)
        out.append(sp)
        t += dur
    return out, t


def cues(specs, total):
    """Music cue sheet + narration placements (frames)."""
    sections = []
    for sp in specs:
        if sections and sections[-1]["type"] == sp["music"]:
            sections[-1]["end"] = sp["start"] + sp["dur"]
        else:
            sections.append(dict(type=sp["music"], start=sp["start"], end=sp["start"] + sp["dur"]))
    big = [sp["start"] for sp in specs if sp["cls"] in ("Reveal", "Chapter", "Outro")]
    small = [sp["start"] for sp in specs if sp["cls"] in ("Numbers", "Lockup")]
    outro = [sp for sp in specs if sp["cls"] == "Outro"][0]
    mont = [sp for sp in specs if sp["cls"] == "Montage"][0]
    accents = [mont["start"] + i * 30 for i in range(1, 8)]
    narr = []
    for sp in specs:
        for s in sp["steps"]:
            if s.get("clip"):
                narr.append(dict(clip=s["clip"], frame=sp["start"] + s["start"] + LEAD_F))
    return dict(fps=FPS, bpm=120, total=total, sections=sections, impacts=big, hits=small, accents=accents,
                final=outro["start"] + outro["hit"], narration=narr)


def make(sp):
    import scenes as SC
    a, d = sp.get("args", {}), sp["dur"]
    c = sp["cls"]
    if c in ("Intro", "Reveal", "Montage", "Numbers", "Verify", "Offline"):
        sc = getattr(SC, c)(d)
    elif c == "Lockup":
        sc = SC.Lockup(d)
    elif c == "Chapter":
        sc = SC.Chapter(d, a["num"], a["title"], a["sub"])
    elif c == "Hero":
        sc = SC.Hero(d, a["eyebrow"], a["headline"], a["body"], a["img"], a.get("rect"), a.get("layout", "left"))
    elif c == "Bento":
        sc = SC.Bento(d, a["eyebrow"], a["headline"], a["tiles"], sp["steps"])
    elif c == "Shot":
        sc = SC.Shot(d, a["eyebrow"], a["title"], sp["steps"], wipe=a.get("wipe"))
    elif c == "Outro":
        sc = SC.Outro(d, sp["hit"])
    else:
        raise ValueError(c)
    if sp.get("trans"):
        sc.trans = sp["trans"]
    return sc


if __name__ == "__main__":
    specs, total = build()
    for sp in specs:
        print(f"{sp['start'] / FPS:7.2f}s  {sp['dur'] / FPS:6.2f}s  {sp['cls']:8s} {sp['music']:8s} "
              f"{'bar' if sp['start'] % BAR == 0 else '   '}")
    print("total", round(total / FPS, 1), "s =", f"{int(total / FPS // 60)}:{int(total / FPS % 60):02d}")
    (HERE / "cues.json").write_text(json.dumps(cues(specs, total), indent=1))
