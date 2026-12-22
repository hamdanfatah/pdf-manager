"""Narrated version of the tutorial.

  python narrate.py <shots_dir> <out.mp4> dump  <speech.json>          (project venv: writes narration texts)
  python tts.py <speech.json> <audio_dir>                              (edge-tts venv: makes mp3 + durations)
  python narrate.py <shots_dir> <out.mp4> render <audio_dir>           (project venv: video + audio track)
"""
import json
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

import render as R

SPEECH = [
    ["Selamat datang. Video ini menjelaskan kegunaan PDF Manager, cara memasangnya, dan cara memakainya."],
    ["Bagian satu. Kegunaan."],
    ["Apa itu PDF Manager? Ini adalah aplikasi Windows untuk mengolah file PDF langsung di komputer Anda.",
     "Pertama, mengompres PDF menjadi jauh lebih kecil. Setiap hasil diperiksa otomatis, agar teks dan angkanya tetap terbaca.",
     "Kedua, menggabung, memisah, mengatur urutan, memutar, menghapus, dan mengambil halaman.",
     "Ketiga, OCR dalam bahasa Indonesia dan Inggris, sehingga hasil scan bisa dicari dan disalin. Hasilnya juga bisa disimpan sebagai PDF A untuk arsip.",
     "Keempat, mengunci PDF dengan password, membersihkan data tersembunyi, serta menambahkan watermark dan nomor halaman.",
     "Dan yang penting: semua proses berjalan di komputer Anda, tanpa internet. File asli tidak pernah ditimpa."],
    ["Semua alat ada di menu sebelah kiri, dikelompokkan menurut fungsinya.",
     "Bagian tengah dipakai untuk memilih file dan mengatur opsi.",
     "Kolom Hasil di sebelah kanan menampilkan kemajuan, hasil, dan laporan setiap pekerjaan."],
    ["Bagian dua. Cara memasang."],
    ["Sebelum mulai, pastikan beberapa hal berikut.",
     "Komputer memakai Windows sepuluh atau Windows sebelas, enam puluh empat bit.",
     "Ada ruang kosong sekitar enam ratus megabita.",
     "Anda tidak memerlukan hak administrator, Python, ataupun koneksi internet.",
     "Siapkan file installer PDF Manager yang Anda terima."],
    ["Langkah pertama: klik dua kali file installer PDF Manager setup.",
     "Jika muncul layar biru bertuliskan Windows protected your PC, klik More info, atau Info selengkapnya.",
     "Lalu klik Run anyway, atau Tetap jalankan. Peringatan ini muncul karena installer belum memakai tanda tangan digital berbayar, bukan karena ada masalah."],
    ["Langkah kedua: di halaman pembuka, baca ringkasannya, lalu klik Lanjut."],
    ["Langkah ketiga: biarkan lokasi instalasi bawaan. Aplikasi dipasang di folder pengguna Anda, karena itu tidak perlu hak administrator.",
     "Klik Instal, lalu tunggu sampai proses menyalin file selesai."],
    ["Langkah keempat: setelah selesai, centang Buat shortcut di Desktop bila Anda mau.",
     "Klik Selesai. Jika pilihan Buka PDF Manager sekarang dicentang, aplikasi langsung terbuka.",
     "Berikutnya, buka PDF Manager dari menu Start atau dari shortcut di Desktop. Jika Windows memblokir tanpa tombol Run anyway, jangan matikan fitur keamanan. Hubungi orang yang mengirim installer ini."],
    ["Bagian tiga. Cara memakai. Contoh berikut memakai dokumen fiktif."],
    ["Semua alat dipakai dengan pola yang sama. Pertama, pilih alat di menu kiri.",
     "Kedua, klik Pilih file PDF, atau seret file ke jendela aplikasi. File akan masuk ke daftar.",
     "Ketiga, atur opsi. Pengaturan bawaannya sudah aman. Lalu klik tombol biru di bawah opsi. Hasilnya muncul di kolom kanan."],
    ["Untuk kompres PDF, ada tiga tingkat. Aman, atau lossless, tidak mengubah piksel maupun teks sedikit pun. Cocok untuk dokumen resmi.",
     "Seimbang adalah pilihan yang disarankan. Ukuran turun jauh, tetapi teks dan angka tetap terbaca.",
     "Maksimal menghasilkan file paling kecil, cocok untuk scan berwarna. Hasilnya tetap wajib lolos uji OCR.",
     "Bahasa dokumen dipakai untuk membandingkan hasil OCR sebelum dan sesudah kompresi."],
    ["Setelah tombol Kompres diklik, kemajuannya tampil di kolom Hasil. Jika Anda memilih banyak file, semuanya diproses bergiliran.",
     "Indikator di kiri bawah menunjukkan proses yang sedang berjalan. Tombol Batalkan bisa menghentikannya, dan file asli tidak berubah."],
    ["Ini hasil nyatanya. Scan empat halaman berukuran lima koma delapan megabita menjadi lima ratus dua puluh dua kilobita. Sebelas kali lebih kecil.",
     "Lima dari lima verifikasi lolos. Struktur, tampilan, teks, OCR ulang, serta link dan bookmark dicek terhadap file asli.",
     "Klik Buka untuk melihat hasilnya, atau Tampilkan di folder. Hasil selalu disimpan sebagai file baru."],
    ["Klik Detail laporan untuk melihat setiap pemeriksaan, dari G satu sampai G lima.",
     "Contohnya G empat. Halaman yang diubah dibaca ulang dengan dua model OCR, dan enam puluh empat angka tetap utuh. Tidak ada yang hilang."],
    ["Untuk menggabungkan PDF, buka Gabung PDF dan masukkan beberapa file. Atur urutannya dengan tombol panah, atau Urutkan A sampai Z.",
     "Beri nama file hasil bila perlu. Bookmark untuk setiap file dibuat otomatis.",
     "Lalu klik Gabungkan."],
    ["Selesai. Tiga file menjadi satu PDF. Klik Buka untuk melihat hasilnya."],
    ["Pisah PDF memecah satu file. Pilih cara memisahnya: berdasarkan rentang halaman, setiap beberapa halaman, per halaman, per bookmark, atau per ukuran maksimum.",
     "Klik Pisahkan. Hasilnya disimpan di folder baru."],
    ["Atur Halaman menampilkan semua halaman sebagai gambar kecil. Klik untuk memilih, tahan Ctrl atau Shift untuk memilih banyak, dan seret untuk mengubah urutan.",
     "Gunakan tombol Putar, Duplikat, Halaman kosong, atau Hapus. Tombol Reset mengembalikan semuanya.",
     "Terakhir, klik Simpan PDF baru, atau Simpan pilihan saja untuk menyimpan halaman yang dipilih."],
    ["OCR membuat hasil scan bisa dicari dan disalin. Pilih bahasa dokumen, lalu model OCR: Akurat atau Cepat.",
     "Ada opsi tambahan: meluruskan halaman miring, memutar halaman otomatis, dan menyimpan sebagai PDF A untuk arsip."],
    ["Tampilan halaman tidak berubah. Aplikasi hanya menambahkan lapisan teks tak terlihat, sehingga isi PDF bisa dicari dan disalin."],
    ["Untuk mengunci PDF, isi password dua kali, lalu atur izin mencetak, menyalin, dan mengubah. File dienkripsi dengan AES dua ratus lima puluh enam bit.",
     "Password tidak pernah disimpan oleh aplikasi. Catat baik-baik, dan jangan sampai lupa."],
    ["Watermark menambahkan teks transparan, misalnya Rahasia. Atur ukuran, kepekatan, sudut, warna, dan halamannya."],
    ["Nomor Halaman menambahkan nomor, misalnya Halaman satu dari sepuluh, atau nomor Bates. Atur posisi, nomor awal, dan ukuran hurufnya."],
    ["Info dan Diagnosa memeriksa sebuah PDF: ukuran, jumlah halaman, enkripsi, tanda tangan digital, form, dan lainnya.",
     "Anda juga bisa melihat apa yang memakan ukuran file, resolusi gambar, dan jenis halamannya, apakah scan atau teks digital."],
    ["Riwayat mencatat semua pekerjaan, tanpa menyimpan password. Klik salah satu untuk membuka laporannya lagi."],
    ["Di Pengaturan, Anda bisa memilih lokasi file hasil: di folder yang sama dengan file asli, atau di folder tertentu.",
     "Anda juga bisa mengatur mode kompresi, bahasa dan model OCR bawaan, serta tema terang atau gelap."],
    ["Ini tampilan dengan tema gelap."],
    ["Terakhir, beberapa hal penting.",
     "File asli tidak pernah ditimpa. Hasil selalu disimpan sebagai file baru.",
     "PDF yang bertanda tangan digital ditolak secara bawaan, karena memprosesnya akan membatalkan tanda tangan tersebut.",
     "Untuk memperbarui, cukup jalankan installer versi baru. Pengaturan dan riwayat tetap tersimpan.",
     "Untuk menghapus aplikasi, buka Settings, Apps, Installed apps, pilih PDF Manager, lalu Uninstall."],
    ["Selamat mencoba PDF Manager. Jika ada pertanyaan, hubungi orang yang mengirimkan aplikasi ini kepada Anda."],
]

LEAD = 0.45   # speech starts this long after a step begins (after the cross-fade)
TAIL = 0.75   # pause after speech before the next step
SR = 48000


def scenes_checked():
    sc = R.build()
    assert len(sc) == len(SPEECH), (len(sc), len(SPEECH))
    for i, (s, sp) in enumerate(zip(sc, SPEECH)):
        assert len(s.statics) == len(sp), (i, len(s.statics), len(sp))
    return sc


def main():
    mode = sys.argv[3]
    if mode == "dump":
        scenes_checked()
        items = [{"id": f"{i:02d}_{k}", "text": t} for i, sp in enumerate(SPEECH) for k, t in enumerate(sp)]
        Path(sys.argv[4]).write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
        print(len(items), "narration clips")
        return
    adir = Path(sys.argv[4])
    sc = scenes_checked()
    AF = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05:"
          "stop_periods=-1:stop_duration=0.35:stop_threshold=-45dB:stop_silence=0.35,"
          "areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.1,areverse")
    clips = {}
    for i, sp in enumerate(SPEECH):
        for k in range(len(sp)):
            pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", str(adir / f"{i:02d}_{k}.mp3"), "-af", AF, "-f", "s16le",
                                  "-ac", "1", "-ar", str(SR), "-"], capture_output=True, check=True).stdout
            clips[(i, k)] = np.frombuffer(pcm, np.int16).astype(np.float32) / 32768
    print("speech after trimming", round(sum(len(a) for a in clips.values()) / SR, 1), "s", flush=True)
    for i, s in enumerate(sc):
        for k in range(len(s.durs)):
            s.durs[k] = max(2.0, LEAD + len(clips[(i, k)]) / SR + TAIL)
        s.starts = [sum(s.durs[:j]) for j in range(len(s.durs))]
        s.dur = sum(s.durs)
    # ---- audio track
    fr = [int(round(s.dur * R.FPS)) for s in sc]
    total = sum(fr) / R.FPS
    track = np.zeros(int(total * SR) + SR, np.float32)
    t0 = 0.0
    for i, s in enumerate(sc):
        for k, st in enumerate(s.starts):
            a = clips[(i, k)]
            p = int((t0 + st + LEAD) * SR)
            track[p:p + len(a)] += a
        t0 += fr[i] / R.FPS
    peak = float(np.abs(track).max()) or 1.0
    track *= min(1.0, 0.89 / peak)
    wav = adir / "narration.wav"
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((track * 32767).astype(np.int16).tobytes())
    # ---- video + audio
    out = Path(sys.argv[2])
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{R.W}x{R.H}",
           "-r", str(R.FPS), "-i", "-", "-i", str(wav), "-shortest",
           "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-tune", "stillimage", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
           "-metadata", "title=PDF Manager - Tutorial", str(out)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    prev_last, marks, acc = None, [], 0.0
    for i, s in enumerate(sc):
        marks.append(acc)
        cache = None
        for f in range(fr[i]):
            t = f / R.FPS
            im, anim = s.frame(t)
            if prev_last is not None and t < 0.4:
                im = R.Image.blend(prev_last, im, R.ease(t / 0.4))
                anim = True
            if anim or cache is None:
                cache = im.tobytes()
            p.stdin.write(cache)
        prev_last = s.frame(s.dur - 1e-3)[0]
        acc += fr[i] / R.FPS
    p.stdin.close()
    p.wait()
    for i in (0, 1, 4, 10, 29, 30):
        print(f"scene {i:2d} at {int(marks[i] // 60)}:{int(marks[i] % 60):02d}")
    print("total", round(acc, 1), "s; ffmpeg rc", p.returncode)


if __name__ == "__main__":
    main()
