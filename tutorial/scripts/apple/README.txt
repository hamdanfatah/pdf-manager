Skrip pembuat "PDF-Manager-Tutorial-Apple-style.mp4"
=====================================================

Struktur folder yang diharapkan (sama seperti saat video dibuat):
  video/shots/    screenshot aplikasi       (hasil ../drive_app.py dan ../shoot_installer.py)
  video/audio/    klip narasi mp3           (hasil ../tts.py)
  video/apple/    skrip-skrip di folder ini

Urutan, dijalankan dari video/apple:
  1. python prep_clips.py ../audio clips
       potong jeda panjang klip narasi -> clips/*.wav + clips/lengths.json
  2. python make_illus.py
       ilustrasi langkah installer -> illus/
  3. python timeline.py
       jadwal adegan; semua pergantian jatuh di ketukan 120 BPM -> cues.json
  4. python events.py events.json
       momen efek suara (transisi, pop, tik angka) dari jadwal yang sama
  5. python music.py cues.json events.json stems
       musik orisinal + efek suara -> stems/bed.wav, hits.wav, sfx.wav
  6. python mix.py cues.json events.json stems clips mix.wav
       narasi -16 LUFS, musik otomatis turun saat narasi bicara, true peak <= -1,5 dBTP
  7. python render.py full out_video.mp4 10
       render gambar dengan 10 proses paralel
  8. ffmpeg -i out_video.mp4 -i mix.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k -movflags +faststart hasil.mp4

Paket Python:
  langkah 1, 5, 6: numpy, scipy, pyloudnorm
  langkah 2-4, 7:  numpy, opencv-python, pillow
  ffmpeg harus ada di PATH.

Alat bantu:
  render.py stills <folder> <detik,...>    cuplikan PNG untuk diperiksa
  render.py clip <out.mp4> <t0> <t1>       pratinjau pendek tanpa suara
  rerender.py <bagian 0-19> <proses>       render ulang 1/20 film, lalu sambung ulang (langkah 8 lagi)
  analyze.py <wav> <png> <t0> <t1> [...]   spektrogram + grafik kenyaringan

Musik dibuat oleh music.py, bukan rekaman pihak lain. Temponya tetap 120 BPM.
Untuk memakai lagu berlisensi sendiri:
  - ganti stems/bed.wav dengan lagu 120 BPM (48 kHz, stereo) yang ketukan pertamanya tepat di detik 0;
  - lalu ulangi langkah 6 dan 8.
