"use strict";
/* PDF Manager - front-end. Talks to Python only through window.pywebview.api (see pdfm/gui.py). */
(function () {

// ======================================================================
// helpers
// ======================================================================
const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const nf1 = new Intl.NumberFormat("id-ID", { maximumFractionDigits: 1 });
const nf2 = new Intl.NumberFormat("id-ID", { maximumFractionDigits: 2 });
const pct = (x, d = 2) => new Intl.NumberFormat("id-ID", { maximumFractionDigits: d }).format(x * 100) + "%";
// "fast 0% · best 0,14%" under the page's OCR distance; a model left out (page already failed) shows "–"
const perModel = (m) => m ? `<div class="faint" style="font-size:11px">${Object.entries(m)
  .map(([name, x]) => `${esc(name)} ${x == null ? "–" : pct(x)}`).join(" · ")}</div>` : "";

function fmtBytes(n) {
  if (n == null || isNaN(n)) return "–";
  const u = ["B", "KB", "MB", "GB"];
  let i = 0;
  while (n >= 1024 && i < u.length - 1) { n /= 1024; i++; }
  return (i ? nf1.format(n) : Math.round(n)) + " " + u[i];
}
function baseName(p) { return String(p || "").split(/[\\/]/).pop(); }
function fmtTime(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  return d.toLocaleString("id-ID", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });
}
function fmtDur(s) {
  if (s == null) return "";
  if (s < 60) return nf1.format(s) + " dtk";
  return Math.floor(s / 60) + " mnt " + Math.round(s % 60) + " dtk";
}
function h(html) {
  const t = document.createElement("template");
  t.innerHTML = html.trim();
  return t.content.firstElementChild;
}

const ICONS = {
  compress: "M4 14h6v6 M20 10h-6V4 M14 10l7-7 M3 21l7-7",
  merge: "M7 3v5a5 5 0 0 0 5 5 5 5 0 0 0 5-5V3 M12 13v8",
  split: "M12 3v7 M12 10a5 5 0 0 0-5 5v6 M12 10a5 5 0 0 1 5 5v6",
  pages: "M4 4h7v7H4z M13 4h7v7h-7z M4 13h7v7H4z M13 13h7v7h-7z",
  rotate: "M20 12a8 8 0 1 1-2.4-5.7 M20 4v5h-5",
  rotl: "M4 12a8 8 0 1 0 2.4-5.7 M4 4v5h5",
  trash: "M4 7h16 M9 7V4h6v3 M6 7l1 13h10l1-13 M10 11v6 M14 11v6",
  extract: "M14 3H6v18h12V7z M14 3v4h4 M12 10v7 M9 14l3 3 3-3",
  image: "M4 5h16v14H4z M4 16l5-5 4 4 3-3 4 4 M15 9h.01",
  toimg: "M14 3H6v18h12V7z M14 3v4h4 M8 17l3-3 2 2 3-3",
  text: "M5 6h14 M5 10h14 M5 14h10 M5 18h7",
  ocr: "M4 8V5a1 1 0 0 1 1-1h3 M16 4h3a1 1 0 0 1 1 1v3 M20 16v3a1 1 0 0 1-1 1h-3 M8 20H5a1 1 0 0 1-1-1v-3 M8 10h8 M8 14h5",
  archive: "M3 5h18v4H3z M5 9v10h14V9 M10 13h4",
  lock: "M6 11h12v10H6z M8 11V7a4 4 0 0 1 8 0v4",
  unlock: "M6 11h12v10H6z M8 11V7a4 4 0 0 1 7.6-1.7",
  shield: "M12 3l8 3v6c0 4.5-3.4 8.3-8 9-4.6-.7-8-4.5-8-9V6z M9 12l2 2 4-4",
  tag: "M3 12V4h8l10 10-8 8z M7.5 8.5h.01",
  drop: "M12 3s6 6.5 6 11a6 6 0 0 1-12 0c0-4.5 6-11 6-11z",
  hash: "M5 9h14 M5 15h14 M10 4L8 20 M16 4l-2 16",
  wrench: "M15 4a5 5 0 0 0-4.6 6.9L4 17.3V20h2.7l6.4-6.4A5 5 0 0 0 20 9l-3 3-3-1-1-3z",
  info: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z M12 11v5 M12 8h.01",
  history: "M3 12a9 9 0 1 0 2.6-6.4 M3 4v5h5 M12 7v5l3 2",
  settings: "M4 6h9 M17 6h3 M4 12h3 M11 12h9 M4 18h11 M19 18h1 M15 4v4 M9 10v4 M17 16v4",
  reverse: "M7 4v16 M3 8l4-4 4 4 M17 20V4 M13 16l4 4 4-4",
  upload: "M12 16V4 M7 9l5-5 5 5 M4 20h16",
  up: "M12 19V5 M6 11l6-6 6 6",
  down: "M12 5v14 M6 13l6 6 6-6",
  x: "M6 6l12 12 M18 6L6 18",
  copy: "M8 8h12v12H8z M4 16V4h12",
  plus: "M12 5v14 M5 12h14",
  folder: "M3 6h6l2 2h10v11H3z",
  open: "M14 4h6v6 M20 4l-9 9 M18 14v6H4V6h6",
  check: "M5 12l5 5 9-10",
  sort: "M4 6h10 M4 12h7 M4 18h4 M17 6v13 M14 16l3 3 3-3",
  word: "M14 3H6v18h12V7z M14 3v4h4 M8.5 11l1.3 6 2.2-4.5 2.2 4.5 1.3-6",
  pdf: "M14 3H6v18h12V7z M14 3v4h4 M9 12h6 M9 15h6 M9 18h3",
  book: "M4 5a2 2 0 0 1 2-2h5v17H6a2 2 0 0 0-2 2z M20 5a2 2 0 0 0-2-2h-5v17h5a2 2 0 0 1 2 2z",
  edit: "M4 20h4L19 9l-4-4L4 16z M13 7l4 4",
  printer: "M7 9V3h10v6 M7 17H4v-7h16v7h-3 M7 14h10v7H7z",
  search: "M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14z M21 21l-5-5",
  zin: "M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14z M21 21l-5-5 M8 11h6 M11 8v6",
  zout: "M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14z M21 21l-5-5 M8 11h6",
  left: "M15 5l-7 7 7 7",
  right: "M9 5l7 7-7 7",
  panel: "M4 4h16v16H4z M9 4v16",
  eye: "M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z",
  full: "M4 9V4h5 M15 4h5v5 M20 15v5h-5 M9 20H4v-5",
  bookmark: "M6 3h12v18l-6-4-6 4z",
  list: "M9 6h11 M9 12h11 M9 18h11 M4 6h.01 M4 12h.01 M4 18h.01",
  spread: "M3 5h8v14H3z M13 5h8v14h-8z",
  single: "M7 3h10v18H7z",
  ruler: "M3 9h18v6H3z M7 9v3 M11 9v3 M15 9v3 M19 9v3",
  play: "M8 5v14l11-7z",
  pause: "M8 5v14 M16 5v14",
  sun: "M12 17a5 5 0 1 0 0-10 5 5 0 0 0 0 10z M12 1v2 M12 21v2 M4.2 4.2l1.4 1.4 M18.4 18.4l1.4 1.4 M1 12h2 M21 12h2 M4.2 19.8l1.4-1.4 M18.4 5.6l1.4-1.4",
  clock: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z M12 7v5l3 2",
  focus: "M3 8V3h5 M16 3h5v5 M21 16v5h-5 M8 21H3v-5 M9 9h6v6H9z",
  cursor: "M6 3l12 7.5-5.2 1.3 3.2 6.2-2.2 1.1-3.2-6.2L6 17z",
  retext: "M4 6h10 M9 6v12 M7 18h4 M14 20l5.5-5.5 2 2L16 22h-2z",
  type: "M5 7V5h14v2 M12 5v14 M9 19h6",
  sign: "M3 16c2.5 0 3.5-9 6-9 2 0-.5 9 2 9 1.5 0 2.5-4 4-4 1.2 0 1 3 3 3h3 M3 20h18",
  marker: "M14 4l6 6-7.5 7.5H8V13z M8 17.5L4 21h6 M4 21h16",
  underline: "M7 4v6a5 5 0 0 0 10 0V4 M5 20h14",
  strike: "M4 12h16 M16 7c-.8-1.5-2.2-2.3-4-2.3-2.4 0-4 1.3-4 3.1 0 1.4.8 2.4 3 3.2 M8.5 16c.8 1.6 2.2 2.6 3.9 2.6 2.4 0 4-1.3 4-3.2 0-.6-.1-1.1-.4-1.6",
  pen: "M4 20l1.2-4.8L16 4.4 19.6 8 8.8 18.8z M14 6.5l3.5 3.5",
  square: "M4 5h16v14H4z",
  circle: "M3 12a9 7.5 0 1 0 18 0 9 7.5 0 1 0-18 0z",
  line: "M5 19L19 5",
  arrow: "M5 19L19 5 M10 5h9v9",
  eraser: "M8 21h12 M3.5 15.5L13.5 5.5l6 6L11 20H8z M9.5 9.5l6 6",
  note: "M5 4h14v10l-6 6H5z M13 20v-6h6",
  undo: "M9 14L4 9l5-5 M4 9h10a6 6 0 0 1 0 12h-3",
  redo: "M15 14l5-5-5-5 M20 9H10a6 6 0 0 0 0 12h3",
  save: "M5 3h11l3 3v15H5z M8 3v5h8V3 M8 21v-7h8v7",
  aleft: "M4 6h16 M4 10h10 M4 14h16 M4 18h10",
  acenter: "M4 6h16 M7 10h10 M4 14h16 M7 18h10",
  aright: "M4 6h16 M10 10h10 M4 14h16 M10 18h10",
  front: "M8 8h12v12H8z M4 16V4h12",
  dup: "M8 8h12v12H8z M4 16V4h12 M14 11v6 M11 14h6",
  picker: "M14 4l6 6 M17 7l-9 9-4 1 1-4 9-9 M4 20h4",
};
const icon = (name, cls = "ic") => `<svg class="${cls}" viewBox="0 0 24 24" aria-hidden="true"><path d="${ICONS[name] || ""}"/></svg>`;

// ======================================================================
// state & API
// ======================================================================
const S = {
  info: null,
  settings: {},
  view: "compress",
  inputs: {},           // toolId -> [{path,name,size,exists}]
  values: {},           // toolId -> {key: value}
  passwords: {},        // path -> password (memory only, never persisted)
  jobs: new Map(),      // id -> job (public dict from Python)
  requests: new Map(),  // id -> {op, params, title, group, lane}
  streams: new Map(),   // id -> fn(event) for streamed events (thumbnails)
  waiters: new Map(),   // id -> {resolve, reject} for interactive jobs
  org: null,            // organizer state
  meta: null,           // metadata view state
  infoView: null,       // info view state
};

function call(name, ...args) {
  if (!window.pywebview || !window.pywebview.api || !window.pywebview.api[name]) {
    return Promise.reject(new Error("Antarmuka belum siap"));
  }
  return window.pywebview.api[name](...args);
}

function toast(msg, kind = "") {
  const t = h(`<div class="toast ${kind}">${esc(msg)}</div>`);
  $("#toast-host").appendChild(t);
  setTimeout(() => t.remove(), kind === "err" ? 7000 : 3500);
}

function modal({ title, body, okText = "OK", cancelText = "Batal", danger = false }) {
  return new Promise((resolve) => {
    const m = h(`<div class="modal-back"><div class="modal" role="dialog" aria-modal="true">
      <h3>${esc(title)}</h3><div class="mbody">${body}</div>
      <div class="actions"><button class="btn" data-a="no">${esc(cancelText)}</button>
      <button class="btn primary ${danger ? "danger" : ""}" data-a="yes">${esc(okText)}</button></div></div></div>`);
    const close = (v) => { m.remove(); resolve(v); };
    m.addEventListener("click", (e) => {
      const a = e.target.closest("[data-a]");
      if (a) close(a.dataset.a === "yes" ? (m.querySelector("input") ? m.querySelector("input").value : true) : null);
      else if (e.target === m) close(null);
    });
    m.addEventListener("keydown", (e) => {
      if (e.key === "Enter") close(m.querySelector("input") ? m.querySelector("input").value : true);
      if (e.key === "Escape") close(null);
    });
    $("#modal-host").appendChild(m);
    (m.querySelector("input") || m.querySelector("[data-a=yes]")).focus();
  });
}

function askPassword(fileName) {
  return modal({
    title: "Password diperlukan",
    body: `<p class="muted">${esc(fileName)} terkunci. Masukkan password untuk membukanya. Password hanya dipakai untuk proses ini dan tidak disimpan.</p>
           <input class="input" type="password" autocomplete="off" placeholder="Password">`,
    okText: "Buka",
  });
}

// Submit a job; returns its id. Interactive jobs can be awaited with waitJob().
async function submit(op, params, title, group, lane = "batch") {
  const id = await call("submit", op, params, title, lane, group);
  S.requests.set(id, { op, params, title, group, lane });
  return id;
}
function waitJob(id) {
  const j = S.jobs.get(id);
  if (j && ["done", "failed", "cancelled"].includes(j.status)) return Promise.resolve(j);
  return new Promise((resolve) => S.waiters.set(id, resolve));
}
// Run an interactive job, asking for a password when needed.
async function interactive(op, params, label, onStream) {
  let pw = params.password;
  for (let attempt = 0; attempt < 4; attempt++) {
    const p = Object.assign({}, params);
    if (pw) p.password = pw;
    const id = await submit(op, p, label, "_interactive", "interactive");
    if (onStream) S.streams.set(id, onStream);
    const job = await waitJob(id);
    S.streams.delete(id);
    if (job.status === "done") return { job, password: pw };
    if (job.error && job.error.code === "password") {
      pw = await askPassword(baseName(params.src));
      if (!pw) throw new Error("Dibatalkan");
      continue;
    }
    throw new Error(job.error ? job.error.message : "Gagal");
  }
  throw new Error("Password salah");
}

// ======================================================================
// events from Python
// ======================================================================
window.PDFM = {
  onEvent(ev) {
    try {
      if (ev.type === "job") onJob(ev.job);
      else if (ev.type === "stream") { const fn = S.streams.get(ev.job); if (fn) fn(ev); }
      else if (ev.type === "drop") onDrop(ev.paths || []);
    } catch (e) { console.error(e); }
  },
};

function onJob(job) {
  S.jobs.set(job.id, job);
  const req = S.requests.get(job.id);
  if (req && ["done", "failed", "cancelled"].includes(job.status)) {
    const w = S.waiters.get(job.id);
    if (w) { S.waiters.delete(job.id); w(job); }
  }
  const card = document.getElementById("job-" + job.id);
  if (card) fillJobCard(card, job);
  else if (job.lane === "batch" && job.group === S.view) {
    const list = $("#job-list");
    if (list) {
      const e = $(".empty", list); if (e) e.remove();
      const box = list.closest(".results"); if (box) box.classList.remove("hidden");
      list.prepend(renderJobCard(job));
    }
  }
  updateQueue();
}

function updateQueue() {
  const active = [...S.jobs.values()].filter((j) => j.lane === "batch" && ["queued", "running"].includes(j.status));
  const qi = $("#queue-indicator");
  if (!active.length) { qi.innerHTML = `<span class="faint">Tidak ada proses berjalan</span>`; return; }
  const run = active.filter((j) => j.status === "running").length;
  qi.innerHTML = `<span class="pulse"></span><span>${run} berjalan${active.length - run ? `, ${active.length - run} mengantre` : ""}</span>`;
}

// ======================================================================
// tool definitions
// ======================================================================
const LANGS = [
  { value: "ind+eng", label: "Indonesia + Inggris" },
  { value: "ind", label: "Indonesia" },
  { value: "eng", label: "Inggris" },
];
const PAGES_HINT = "Contoh: 1-3, 5, 8-akhir. Kosongkan untuk semua halaman.";

const TOOLS = [
  { id: "reader", group: "Baca & Edit", title: "Baca PDF", icon: "book", custom: "reader",
    desc: "Buka PDF dengan tampilan yang nyaman untuk membaca lama." },
  { id: "editor", group: "Baca & Edit", title: "Edit PDF", icon: "edit", custom: "editor",
    desc: "Tambahkan teks, tanda tangan, gambar, coretan, sorotan, dan catatan." },
  { id: "print", group: "Baca & Edit", title: "Cetak PDF", icon: "printer", custom: "print",
    desc: "Cetak dengan pratinjau: beberapa halaman per lembar, buklet, bolak-balik, skala, hitam putih, atau simpan tata letaknya sebagai PDF." },
  {
    id: "compress", group: "Kompresi", title: "Kompres PDF", icon: "compress", op: "compress", input: "pdfs",
    desc: "Perkecil ukuran PDF. Setiap hasil diverifikasi: struktur, render, teks, dan keterbacaan OCR (termasuk angka) dibandingkan dengan file asli. Jika verifikasi gagal, kualitas dinaikkan otomatis atau bagian tersebut dibiarkan seperti aslinya.",
    fields: [
      { key: "mode", type: "cards", label: "Tingkat kompresi", default: () => S.settings.compress_mode || "balanced", options: [
        { value: "lossless", title: "Aman", tag: "lossless", desc: "Tanpa mengubah piksel/teks sedikit pun: deduplikasi, kompresi ulang lossless, JBIG2 lossless. Cocok untuk dokumen resmi." },
        { value: "balanced", title: "Seimbang", tag: "disarankan", desc: "Gambar dioptimalkan ke resolusi baca (200–250 dpi); scan hitam-putih → JBIG2. Uji lokal: ×11–×76 lebih kecil." },
        { value: "max", title: "Maksimal", tag: "terkecil", desc: "Resolusi lebih rendah dan MRC (lapisan teks tajam + latar terkompresi) untuk scan berwarna. Tetap wajib lolos uji OCR." },
      ] },
      { key: "lang", type: "select", label: "Bahasa dokumen", hint: "Dipakai untuk verifikasi OCR (membandingkan teks sebelum/sesudah).", options: LANGS, default: () => S.settings.ocr_lang || "ind+eng" },
      { key: "strict", type: "check", label: "Verifikasi ketat", hint: "Toleransi perubahan hasil OCR 0,5% (default 1%). File sedikit lebih besar." },
      { key: "use_ghostscript", type: "check", label: "Coba juga Ghostscript", hint: "Hanya mode Maksimal. Hasilnya tetap harus lolos verifikasi yang sama.", show: (v) => v.mode === "max" && S.info && S.info.ghostscript },
      { key: "allow_signed", type: "check", label: "Izinkan membatalkan tanda tangan digital", hint: "PDF bertanda tangan ditolak secara default karena kompresi pasti membatalkan tanda tangan." },
    ],
  },
  {
    id: "merge", group: "Halaman", title: "Gabung PDF", icon: "merge", op: "merge", input: "pdf-list",
    desc: "Gabungkan beberapa PDF menjadi satu sesuai urutan daftar. Bookmark setiap file dipertahankan di bawah judul file-nya.",
    fields: [
      { key: "name", type: "text", label: "Nama file hasil", placeholder: "Otomatis: <file pertama> (gabungan)" },
      { key: "bookmarks", type: "check", label: "Buat bookmark per file", default: true },
      { key: "allow_signed", type: "check", label: "Izinkan membatalkan tanda tangan digital" },
    ],
  },
  {
    id: "split", group: "Halaman", title: "Pisah PDF", icon: "split", op: "split", input: "pdfs",
    desc: "Pecah PDF menjadi beberapa file. Hasil disimpan di folder \"<nama file> (dipisah)\".",
    fields: [
      { key: "mode", type: "select", label: "Cara memisah", default: "ranges", options: [
        { value: "ranges", label: "Berdasarkan rentang halaman" },
        { value: "single", label: "Setiap halaman jadi satu file" },
        { value: "every", label: "Setiap N halaman" },
        { value: "bookmarks", label: "Berdasarkan bookmark (bab)" },
        { value: "size", label: "Berdasarkan ukuran maksimum" },
      ] },
      { key: "ranges", type: "text", label: "Rentang", placeholder: "1-3, 4-10, 11-akhir", hint: "Setiap rentang (dipisah koma) menjadi satu file.", show: (v) => v.mode === "ranges", required: true },
      { key: "every", type: "number", label: "Jumlah halaman per file", default: 2, min: 1, max: 10000, show: (v) => v.mode === "every" },
      { key: "max_mb", type: "number", label: "Ukuran maksimum per file (MB)", default: 10, min: 0.1, step: 0.1, show: (v) => v.mode === "size" },
    ],
  },
  { id: "organize", group: "Halaman", title: "Atur Halaman", icon: "pages", custom: "organizer",
    desc: "Lihat semua halaman, lalu urutkan (seret), putar, hapus, duplikat, sisipkan halaman kosong, atau ambil sebagian halaman." },
  {
    id: "rotate", group: "Halaman", title: "Putar Halaman", icon: "rotate", op: "rotate", input: "pdfs",
    desc: "Putar halaman tertentu atau semua halaman. Rotasi bersifat lossless (tidak mengubah isi).",
    fields: [
      { key: "degrees", type: "seg", label: "Arah", default: 90, options: [{ value: 90, label: "90° kanan" }, { value: 180, label: "180°" }, { value: 270, label: "90° kiri" }] },
      { key: "pages", type: "text", label: "Halaman", placeholder: "Semua halaman", hint: PAGES_HINT },
    ],
  },
  {
    id: "delete_pages", group: "Halaman", title: "Hapus Halaman", icon: "trash", op: "delete_pages", input: "pdfs",
    desc: "Buang halaman tertentu. File asli tidak diubah; hasil disimpan sebagai file baru.",
    fields: [{ key: "pages", type: "text", label: "Halaman yang dihapus", placeholder: "mis. 2, 5-7", hint: "Contoh: 1, 3-5, akhir", required: true }],
  },
  {
    id: "extract_pages", group: "Halaman", title: "Ambil Halaman", icon: "extract", op: "extract_pages", input: "pdfs",
    desc: "Salin halaman tertentu ke PDF baru, sesuai urutan yang Anda tulis.",
    fields: [{ key: "pages", type: "text", label: "Halaman yang diambil", placeholder: "mis. 1-3, 10", hint: "Urutan dipertahankan, mis. \"5, 1-3\".", required: true }],
  },
  {
    id: "images_to_pdf", group: "Konversi", title: "Gambar → PDF", icon: "image", op: "images_to_pdf", input: "images",
    desc: "Satukan foto/scan menjadi PDF. JPEG disisipkan apa adanya (tanpa kompresi ulang), PNG/TIFF lossless.",
    fields: [
      { key: "page_size", type: "select", label: "Ukuran halaman", default: "auto", options: [
        { value: "auto", label: "Ikuti ukuran gambar" }, { value: "A4", label: "A4" }, { value: "F4", label: "F4 / Folio" },
        { value: "Letter", label: "Letter" }, { value: "Legal", label: "Legal" }] },
      { key: "margin_mm", type: "number", label: "Margin (mm)", default: 0, min: 0, max: 50, show: (v) => v.page_size !== "auto" },
      { key: "name", type: "text", label: "Nama file hasil", placeholder: "Otomatis" },
    ],
  },
  {
    id: "pdf_to_images", group: "Konversi", title: "PDF → Gambar", icon: "toimg", op: "pdf_to_images", input: "pdfs",
    desc: "Ekspor halaman menjadi PNG, JPG, atau TIFF.",
    fields: [
      { key: "fmt", type: "seg", label: "Format", default: "png", options: [{ value: "png", label: "PNG" }, { value: "jpg", label: "JPG" }, { value: "tiff", label: "TIFF" }] },
      { key: "dpi", type: "select", label: "Resolusi", default: 150, options: [72, 100, 150, 200, 300, 600].map((d) => ({ value: d, label: d + " dpi" })) },
      { key: "jpeg_quality", type: "range", label: "Kualitas JPG", default: 90, min: 40, max: 100, step: 1, show: (v) => v.fmt === "jpg" },
      { key: "pages", type: "text", label: "Halaman", placeholder: "Semua halaman", hint: PAGES_HINT },
    ],
  },
  {
    id: "extract_text", group: "Konversi", title: "Ekstrak Teks", icon: "text", op: "extract_text", input: "pdfs",
    desc: "Simpan teks PDF sebagai file .txt (UTF-8). Untuk hasil scan tanpa teks, jalankan OCR dulu.",
    fields: [{ key: "pages", type: "text", label: "Halaman", placeholder: "Semua halaman", hint: PAGES_HINT }],
  },
  {
    id: "extract_images", group: "Konversi", title: "Ekstrak Gambar", icon: "image", op: "extract_images", input: "pdfs",
    desc: "Ambil gambar asli yang tertanam di PDF (tanpa render ulang).",
    fields: [{ key: "min_px", type: "number", label: "Abaikan gambar lebih kecil dari (piksel)", default: 32, min: 1, max: 5000 }],
  },
  {
    id: "pdf_to_word", group: "Konversi", title: "PDF → Word", icon: "word", op: "pdf_to_word", input: "pdfs",
    desc: "Ubah PDF menjadi dokumen Word (.docx) yang bisa diedit: paragraf, judul, tabel, gambar, kolom, header/footer, nomor halaman, dan tautan. Halaman hasil scan di-OCR otomatis. Setiap hasil diverifikasi: semua kata dan angka di PDF harus ada di file Word.",
    fields: [
      { key: "engine", type: "select", label: "Konverter", default: "auto", options: [
        { value: "auto", label: "Bawaan PDF Manager — tata letak paling mirip PDF (disarankan)" },
        { value: "word", label: "Microsoft Word — teks mengalir bebas, tata letak bisa bergeser" }],
        hint: "Uji lokal pada 5 dokumen: konverter bawaan lebih mirip PDF di semua dokumen (kemiripan visual 0,92–0,99 vs 0,82–0,89) dan 8–17× lebih cepat.",
        show: () => S.info && S.info.office && S.info.office.word },
      { key: "ocr", type: "select", label: "Halaman hasil scan", default: "auto", options: [
        { value: "auto", label: "OCR otomatis halaman yang belum punya teks" },
        { value: "off", label: "Jangan OCR (halaman scan menjadi gambar)" }] },
      { key: "lang", type: "select", label: "Bahasa dokumen", options: LANGS, default: () => S.settings.ocr_lang || "ind+eng", show: (v) => v.ocr === "auto" },
      { key: "keep_scan_images", type: "check", label: "Sertakan juga gambar halaman scan", hint: "Default: halaman scan diganti teks hasil OCR yang bisa diedit. Centang untuk menyimpan gambar scan-nya juga.", show: (v) => v.ocr === "auto" },
    ],
  },
  {
    id: "word_to_pdf", group: "Konversi", title: "Word → PDF", icon: "pdf", op: "word_to_pdf", input: "words",
    desc: "Ubah dokumen Word (.docx, .doc, .rtf, .odt) menjadi PDF memakai Microsoft Word di komputer ini, sehingga hasilnya sama persis dengan cetakan Word. Font ditanam, bookmark dibuat dari judul, dan semua teks dokumen diverifikasi ada di PDF.",
    notice: () => S.info && S.info.office && !S.info.office.word && !S.info.office.libreoffice
      ? "Microsoft Word atau LibreOffice belum terpasang di komputer ini. Fitur ini memerlukan salah satunya." : "",
    fields: [
      { key: "bookmarks", type: "check", label: "Buat bookmark dari judul (heading)", default: true },
      { key: "pdfa", type: "check", label: "Simpan sebagai PDF/A (arsip)", hint: "PDF/A-1b dari Word. Klaim kepatuhannya dilaporkan, tidak divalidasi penuh." },
      { key: "markup", type: "check", label: "Sertakan komentar dan lacak perubahan", hint: "Default: dicetak seperti tampilan akhir tanpa markup." },
    ],
  },
  {
    id: "ocr", group: "OCR & Arsip", title: "OCR", icon: "ocr", op: "ocr", input: "pdfs",
    desc: "Tambahkan lapisan teks tak terlihat pada hasil scan sehingga PDF bisa dicari dan disalin. Tampilan halaman tidak berubah.",
    fields: [
      { key: "lang", type: "select", label: "Bahasa dokumen", options: LANGS, default: () => S.settings.ocr_lang || "ind+eng" },
      { key: "mode", type: "select", label: "Halaman yang sudah punya teks", default: "skip", options: [
        { value: "skip", label: "Lewati (hanya OCR halaman tanpa teks)" },
        { value: "redo", label: "Ulangi OCR (ganti lapisan teks OCR lama)" },
        { value: "force", label: "Paksa (ubah semua halaman jadi gambar lalu OCR)" }] },
      { key: "model", type: "select", label: "Model OCR", default: () => S.settings.ocr_model || "best", options: [
        { value: "best", label: "Akurat (tessdata best)" }, { value: "fast", label: "Cepat (tessdata fast, ±2× lebih cepat)" }] },
      { key: "deskew", type: "check", label: "Luruskan halaman miring (deskew)" },
      { key: "rotate_pages", type: "check", label: "Putar otomatis halaman yang terbalik/menyamping" },
      { key: "pdfa", type: "check", label: "Simpan sebagai PDF/A-2b (arsip)" },
      { key: "allow_signed", type: "check", label: "Izinkan membatalkan tanda tangan digital" },
    ],
  },
  {
    id: "to_pdfa", group: "OCR & Arsip", title: "Konversi PDF/A", icon: "archive", op: "to_pdfa", input: "pdfs",
    desc: "Ubah PDF ke format arsip jangka panjang PDF/A (font tertanam, profil warna, metadata XMP).",
    fields: [{ key: "level", type: "seg", label: "Level", default: "2", options: [{ value: "1", label: "PDF/A-1b" }, { value: "2", label: "PDF/A-2b" }, { value: "3", label: "PDF/A-3b" }],
      hint: "PDF/A-2b paling umum dipakai untuk arsip." }],
  },
  {
    id: "protect", group: "Keamanan", title: "Kunci dengan Password", icon: "lock", op: "protect", input: "pdfs",
    desc: "Enkripsi AES-256 (standar PDF 2.0). Tanpa password pembuka, isi PDF tidak bisa dibaca.",
    fields: [
      { key: "user_password", type: "password", label: "Password untuk membuka", hint: "Kosongkan bila hanya ingin membatasi izin (cetak/salin)." },
      { key: "user_password2", type: "password", label: "Ulangi password", ui: true },
      { key: "owner_password", type: "password", label: "Password pemilik (izin)", hint: "Opsional. Diperlukan untuk mengubah izin di kemudian hari." },
      { key: "allow_print", type: "check", label: "Izinkan mencetak", default: true },
      { key: "allow_copy", type: "check", label: "Izinkan menyalin teks/gambar" },
      { key: "allow_modify", type: "check", label: "Izinkan mengubah/anotasi" },
    ],
    validate: (v) => {
      if (!v.user_password && !v.owner_password) return "Isi password pembuka dan/atau password pemilik.";
      if (v.user_password !== (v.user_password2 || "")) return "Password pembuka dan ulangannya tidak sama.";
      return null;
    },
  },
  {
    id: "unprotect", group: "Keamanan", title: "Buka Password", icon: "unlock", op: "unprotect", input: "pdfs",
    desc: "Simpan salinan tanpa enkripsi. Anda harus mengetahui password-nya.",
    fields: [{ key: "password", type: "password", label: "Password", required: true }],
  },
  {
    id: "sanitize", group: "Keamanan", title: "Bersihkan PDF", icon: "shield", op: "sanitize", input: "pdfs",
    desc: "Hapus elemen yang berisiko atau membocorkan informasi sebelum PDF dibagikan.",
    fields: [
      { key: "remove_js", type: "check", label: "JavaScript & aksi otomatis", default: true },
      { key: "remove_attachments", type: "check", label: "File lampiran tertanam", default: true },
      { key: "remove_metadata", type: "check", label: "Metadata (penulis, aplikasi, tanggal)", default: true },
      { key: "remove_links", type: "check", label: "Tautan (link)" },
      { key: "remove_annotations", type: "check", label: "Semua anotasi/komentar (kecuali form)" },
    ],
  },
  { id: "metadata", group: "Keamanan", title: "Metadata", icon: "tag", custom: "metadata",
    desc: "Lihat dan ubah judul, penulis, subjek, dan kata kunci dokumen." },
  {
    id: "watermark", group: "Stempel", title: "Watermark", icon: "drop", op: "watermark", input: "pdfs",
    desc: "Tambahkan teks transparan miring di tengah halaman.",
    fields: [
      { key: "text", type: "text", label: "Teks", default: "RAHASIA", required: true },
      { key: "font_size", type: "number", label: "Ukuran huruf (pt)", default: 48, min: 6, max: 300 },
      { key: "opacity", type: "range", label: "Kepekatan", hint: "Semakin kecil, semakin samar.", default: 0.15, min: 0.05, max: 1, step: 0.05, format: (x) => Math.round(x * 100) + "%" },
      { key: "angle", type: "number", label: "Sudut (derajat)", default: 45, min: -90, max: 90 },
      { key: "color", type: "color", label: "Warna", default: "#808080" },
      { key: "pages", type: "text", label: "Halaman", placeholder: "Semua halaman", hint: PAGES_HINT },
    ],
  },
  {
    id: "page_numbers", group: "Stempel", title: "Nomor Halaman", icon: "hash", op: "page_numbers", input: "pdfs",
    desc: "Tambahkan nomor halaman, header/footer, atau nomor Bates untuk dokumen hukum.",
    fields: [
      { key: "preset", type: "select", label: "Format", ui: true, default: "Halaman {n} dari {total}", options: [
        { value: "Halaman {n} dari {total}", label: "Halaman 1 dari 10" }, { value: "{n}", label: "1" },
        { value: "- {n} -", label: "- 1 -" }, { value: "{n} / {total}", label: "1 / 10" },
        { value: "BATES{n:06d}", label: "Nomor Bates (BATES000001)" }, { value: "custom", label: "Kustom…" }] },
      { key: "fmt", type: "text", label: "Format kustom", default: "Halaman {n} dari {total}", hint: "{n} = nomor, {total} = jumlah, {page} = nomor halaman asli. Bates: PREFIX{n:06d}", show: (v) => v.preset === "custom" },
      { key: "position", type: "select", label: "Posisi", default: "bottom-center", options: [
        { value: "bottom-center", label: "Bawah tengah" }, { value: "bottom-right", label: "Bawah kanan" }, { value: "bottom-left", label: "Bawah kiri" },
        { value: "top-center", label: "Atas tengah" }, { value: "top-right", label: "Atas kanan" }, { value: "top-left", label: "Atas kiri" }] },
      { key: "start", type: "number", label: "Mulai dari", default: 1, min: 0, max: 99999999 },
      { key: "font_size", type: "number", label: "Ukuran huruf (pt)", default: 10, min: 5, max: 72 },
      { key: "margin_mm", type: "number", label: "Jarak dari tepi (mm)", default: 10, min: 2, max: 60 },
      { key: "color", type: "color", label: "Warna", default: "#000000" },
      { key: "pages", type: "text", label: "Halaman", placeholder: "Semua halaman", hint: PAGES_HINT },
    ],
    transform: (v) => { const o = Object.assign({}, v); o.fmt = v.preset === "custom" ? v.fmt : v.preset; return o; },
  },
  {
    id: "repair", group: "Alat", title: "Perbaiki PDF", icon: "wrench", op: "repair", input: "pdfs",
    desc: "Bangun ulang struktur PDF yang rusak (tabel xref, stream) dengan qpdf, lalu verifikasi hasilnya bisa dirender.",
    fields: [],
  },
  { id: "info", group: "Alat", title: "Info & Diagnosa", icon: "info", custom: "info",
    desc: "Periksa isi PDF: jenis halaman (scan/teks), gambar & resolusinya, apa yang memakan ukuran, keamanan, tanda tangan, dan form." },
];
const TOOL = Object.fromEntries(TOOLS.map((t) => [t.id, t]));
const OP_LABEL = Object.fromEntries(TOOLS.filter((t) => t.op).map((t) => [t.op, t.title]));
Object.assign(OP_LABEL, { organize: "Atur Halaman", set_metadata: "Metadata", reverse: "Balik Urutan", edit_pdf: "Edit PDF", image_preview: "Pratinjau gambar",
  print_pdf: "Cetak", impose_pdf: "Tata letak cetak (PDF)", printers: "Daftar printer", printer_info: "Info printer" });
const OP_ICON = Object.fromEntries(TOOLS.filter((t) => t.op).map((t) => [t.op, t.icon]));
Object.assign(OP_ICON, { organize: "pages", set_metadata: "tag", edit_pdf: "edit", print_pdf: "printer", impose_pdf: "printer" });

// ======================================================================
// navigation
// ======================================================================
function renderNav() {
  const groups = [];
  for (const t of TOOLS) {
    let g = groups.find((x) => x.name === t.group);
    if (!g) { g = { name: t.group, items: [] }; groups.push(g); }
    g.items.push(t);
  }
  groups.push({ name: "Aplikasi", items: [{ id: "history", title: "Riwayat", icon: "history" }, { id: "settings", title: "Pengaturan & Tentang", icon: "settings" }] });
  $("#nav").innerHTML = groups.map((g) => `<div class="nav-group"><div class="nav-group-title">${esc(g.name)}</div>${
    g.items.map((t) => `<button class="nav-item" data-view="${t.id}">${icon(t.icon)}<span>${esc(t.title)}</span></button>`).join("")}</div>`).join("");
  $("#nav").addEventListener("click", (e) => {
    const b = e.target.closest("[data-view]");
    if (b) show(b.dataset.view);
  });
}

function show(view) {
  if (S.view !== view && UI.leaving[S.view]) UI.leaving[S.view]();
  S.view = view;
  $$(".nav-item").forEach((b) => b.classList.toggle("active", b.dataset.view === view));
  const main = $("#main");
  main.innerHTML = "";
  if (view === "history") return renderHistory(main);
  if (view === "settings") return renderSettings(main);
  const t = TOOL[view];
  if (t.custom && UI.views[t.custom]) return UI.views[t.custom](main, t);
  if (t.custom === "organizer") return renderOrganizer(main, t);
  if (t.custom === "metadata") return renderMetadata(main, t);
  if (t.custom === "info") return renderInfo(main, t);
  renderTool(main, t);
}

function head(t) {
  return `<div class="view-head"><h1>${esc(t.title)}</h1><p>${esc(t.desc || "")}</p></div>`;
}

// ======================================================================
// generic tool view
// ======================================================================
function defaults(t) {
  if (!S.values[t.id]) {
    const v = {};
    for (const f of t.fields || []) v[f.key] = typeof f.default === "function" ? f.default() : (f.default ?? (f.type === "check" ? false : ""));
    S.values[t.id] = v;
  }
  return S.values[t.id];
}

function renderTool(main, t) {
  const v = defaults(t);
  S.inputs[t.id] = S.inputs[t.id] || [];
  const isImg = t.input === "images";
  const isWord = t.input === "words";
  const multi = t.input !== "pdf";
  const notice = t.notice ? t.notice() : "";
  main.insertAdjacentHTML("beforeend", head(t) + `
    <div class="view-body">
      <section class="setup">
        ${notice ? `<div class="callout warn">${esc(notice)}</div>` : ""}
        <div class="section-title">${isImg ? "Gambar" : (isWord ? "Dokumen Word" : "File PDF")}</div>
        <div class="dropzone" id="dz" tabindex="0" role="button">
          ${icon("upload")}
          <div class="dz-title">${isImg ? "Pilih gambar" : (isWord ? "Pilih dokumen Word" : (multi ? "Pilih file PDF" : "Pilih satu file PDF"))}</div>
          <div class="dz-sub">atau seret file ke jendela ini${t.input === "pdfs" || isWord ? " — beberapa file diproses bergiliran" : ""}</div>
        </div>
        <ul class="filelist" id="files"></ul>
        <div class="list-tools hidden" id="list-tools"></div>
        ${(t.fields || []).length ? `<div class="section-title">Opsi</div>` : ""}
        <form id="form" autocomplete="off" onsubmit="return false"></form>
        <div class="actions">
          <button class="btn primary big" id="run">${icon(t.icon)}<span>${esc(runLabel(t))}</span></button>
          <span class="muted" id="run-note"></span>
        </div>
      </section>
      <section class="results">
        <div class="results-head"><h2>Hasil</h2></div>
        <div class="jobs" id="job-list"></div>
      </section>
    </div>`);
  $("#dz").addEventListener("click", () => pickInto(t));
  $("#dz").addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") pickInto(t); });
  renderForm(t, v);
  renderFiles(t);
  $("#run").addEventListener("click", () => runTool(t));
  renderJobList(t.id);
}

function runLabel(t) {
  return { compress: "Kompres", merge: "Gabungkan", split: "Pisahkan", rotate: "Putar", delete_pages: "Hapus halaman",
    extract_pages: "Ambil halaman", images_to_pdf: "Buat PDF", pdf_to_images: "Ekspor gambar", extract_text: "Ekstrak teks",
    extract_images: "Ekstrak gambar", ocr: "Jalankan OCR", to_pdfa: "Konversi", protect: "Kunci PDF", unprotect: "Buka kunci",
    sanitize: "Bersihkan", watermark: "Tambahkan watermark", page_numbers: "Tambahkan nomor", repair: "Perbaiki",
    pdf_to_word: "Konversi ke Word", word_to_pdf: "Konversi ke PDF" }[t.id] || "Jalankan";
}

function renderForm(t, v) {
  const form = $("#form");
  form.innerHTML = "";
  for (const f of t.fields || []) {
    if (f.show && !f.show(v)) continue;
    form.appendChild(fieldEl(f, v, () => renderForm(t, v)));
  }
}

function fieldEl(f, v, rerender) {
  const id = "f-" + f.key;
  const hint = f.hint ? `<div class="hint">${esc(f.hint)}</div>` : "";
  let node;
  if (f.type === "check") {
    node = h(`<label class="check"><input type="checkbox" id="${id}" ${v[f.key] ? "checked" : ""}><span><span class="t">${esc(f.label)}</span>${f.hint ? `<br><span class="hint">${esc(f.hint)}</span>` : ""}</span></label>`);
    $("input", node).addEventListener("change", (e) => { v[f.key] = e.target.checked; rerender(); });
    return node;
  }
  if (f.type === "cards") {
    node = h(`<div class="field"><span class="label">${esc(f.label)}</span><div class="cards">${f.options.map((o) => `
      <label class="card-opt ${v[f.key] === o.value ? "selected" : ""}"><input type="radio" name="${id}" value="${esc(o.value)}" ${v[f.key] === o.value ? "checked" : ""}>
      <div class="t">${esc(o.title)}${o.tag ? ` <span class="tag ${o.tag === "lossless" ? "lossless" : ""}">${esc(o.tag)}</span>` : ""}</div><div class="d">${esc(o.desc)}</div></label>`).join("")}</div>${hint}</div>`);
    $$("input", node).forEach((i) => i.addEventListener("change", () => { v[f.key] = i.value; rerender(); }));
    return node;
  }
  if (f.type === "seg") {
    node = h(`<div class="field"><span class="label">${esc(f.label)}</span><div class="seg">${f.options.map((o) => `
      <label class="${String(v[f.key]) === String(o.value) ? "selected" : ""}"><input type="radio" name="${id}" value="${esc(o.value)}">${esc(o.label)}</label>`).join("")}</div>${hint}</div>`);
    $$("input", node).forEach((i, k) => i.addEventListener("change", () => { v[f.key] = f.options[k].value; rerender(); }));
    return node;
  }
  if (f.type === "select") {
    node = h(`<div class="field"><label for="${id}">${esc(f.label)}</label><select class="input" id="${id}">${f.options.map((o) =>
      `<option value="${esc(o.value)}" ${String(v[f.key]) === String(o.value) ? "selected" : ""}>${esc(o.label)}</option>`).join("")}</select>${hint}</div>`);
    $("select", node).addEventListener("change", (e) => {
      const o = f.options[e.target.selectedIndex];
      v[f.key] = o.value;
      rerender();
    });
    return node;
  }
  if (f.type === "range") {
    const fmt = f.format || ((x) => x);
    node = h(`<div class="field"><label for="${id}">${esc(f.label)}</label><div class="range-row"><input type="range" id="${id}" min="${f.min}" max="${f.max}" step="${f.step}" value="${v[f.key]}"><span class="val">${esc(fmt(v[f.key]))}</span></div>${hint}</div>`);
    $("input", node).addEventListener("input", (e) => { v[f.key] = parseFloat(e.target.value); $(".val", node).textContent = fmt(v[f.key]); });
    return node;
  }
  const type = { number: "number", password: "password", color: "color" }[f.type] || "text";
  const attrs = f.type === "number" ? `min="${f.min ?? ""}" max="${f.max ?? ""}" step="${f.step ?? 1}"` : "";
  node = h(`<div class="field"><label for="${id}">${esc(f.label)}</label><input class="input" id="${id}" type="${type}" ${attrs}
    placeholder="${esc(f.placeholder || "")}" value="${esc(v[f.key] ?? "")}" ${f.type === "password" ? 'autocomplete="new-password"' : ""}>${hint}</div>`);
  $("input", node).addEventListener("input", (e) => {
    v[f.key] = f.type === "number" ? (e.target.value === "" ? "" : Number(e.target.value)) : e.target.value;
    e.target.classList.remove("invalid");
  });
  return node;
}

async function pickInto(t) {
  try {
    const kind = t.input === "images" ? "image" : (t.input === "words" ? "word" : "pdf");
    const paths = await call("pick_files", kind, t.input !== "pdf");
    if (paths && paths.length) await addFiles(t, paths);
  } catch (e) { toast(e.message || String(e), "err"); }
}

const IMG_EXT = [".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp", ".gif", ".webp"];
const WORD_EXT = [".docx", ".doc", ".docm", ".dotx", ".dotm", ".rtf", ".odt"];
async function addFiles(t, paths) {
  const want = t.input === "images" ? IMG_EXT : (t.input === "words" ? WORD_EXT : [".pdf"]);
  const ok = paths.filter((p) => want.some((x) => p.toLowerCase().endsWith(x)));
  const skipped = paths.length - ok.length;
  if (skipped) toast(`${skipped} file dilewati (bukan ${t.input === "images" ? "gambar" : (t.input === "words" ? "dokumen Word" : "PDF")}).`);
  if (!ok.length) return;
  const st = await call("stat", ok);
  let list = S.inputs[t.id] || [];
  if (t.input === "pdf") list = [st[0]];
  else for (const f of st) if (!list.some((x) => x.path === f.path)) list.push(f);
  S.inputs[t.id] = list;
  renderFiles(t);
}

function renderFiles(t) {
  const list = S.inputs[t.id] || [];
  const ordered = t.input === "pdf-list" || t.input === "images";
  const ul = $("#files");
  ul.innerHTML = list.map((f, i) => `<li class="${f.exists ? "" : "missing"}" data-i="${i}">
      ${ordered ? `<span class="idx">${i + 1}</span>` : ""}
      <span class="fname" title="${esc(f.path)}">${esc(f.name)}</span><span class="fsize">${fmtBytes(f.size)}</span>
      ${ordered ? `<button class="icon-btn" data-a="up" title="Naik">${icon("up")}</button><button class="icon-btn" data-a="down" title="Turun">${icon("down")}</button>` : ""}
      <button class="icon-btn" data-a="rm" title="Hapus dari daftar">${icon("x")}</button></li>`).join("");
  ul.onclick = (e) => {
    const b = e.target.closest("[data-a]");
    if (!b) return;
    const i = +b.closest("li").dataset.i;
    if (b.dataset.a === "rm") list.splice(i, 1);
    if (b.dataset.a === "up" && i > 0) [list[i - 1], list[i]] = [list[i], list[i - 1]];
    if (b.dataset.a === "down" && i < list.length - 1) [list[i + 1], list[i]] = [list[i], list[i + 1]];
    renderFiles(t);
  };
  const tools = $("#list-tools");
  tools.classList.toggle("hidden", list.length < 2);
  tools.innerHTML = (ordered ? `<button class="btn small" data-a="sort">${icon("sort")}Urutkan A–Z</button>` : "") +
    `<button class="btn small ghost" data-a="clear">Kosongkan daftar</button>`;
  tools.onclick = (e) => {
    const b = e.target.closest("[data-a]");
    if (!b) return;
    if (b.dataset.a === "sort") list.sort((a, b2) => a.name.localeCompare(b2.name, "id", { numeric: true }));
    if (b.dataset.a === "clear") list.splice(0, list.length);
    renderFiles(t);
  };
  const total = list.reduce((s, f) => s + (f.size || 0), 0);
  const note = $("#run-note");
  if (note) note.textContent = list.length ? `${list.length} file · ${fmtBytes(total)}` : "";
}

function collect(t) {
  const v = S.values[t.id];
  let out = {};
  for (const f of t.fields || []) {
    if (f.ui) continue;
    if (f.show && !f.show(v)) continue;
    let val = v[f.key];
    if (f.type === "number") {
      if (val === "" || val == null || isNaN(val)) { val = typeof f.default === "function" ? f.default() : f.default; }
      if (f.min != null && val < f.min) val = f.min;
      if (f.max != null && val > f.max) val = f.max;
    }
    if ((f.type === "text" || f.type === "password") && val === "" && !f.required) continue;
    out[f.key] = val;
  }
  if (t.transform) out = t.transform(Object.assign({}, v, out));
  for (const f of t.fields || []) if (f.ui) delete out[f.key];
  if (t.id === "page_numbers") delete out.preset;
  return out;
}

function validate(t) {
  const v = S.values[t.id];
  for (const f of t.fields || []) {
    if (!f.required || (f.show && !f.show(v))) continue;
    if (v[f.key] === "" || v[f.key] == null) {
      const inp = document.getElementById("f-" + f.key);
      if (inp) { inp.classList.add("invalid"); inp.focus(); }
      return `"${f.label}" wajib diisi.`;
    }
  }
  return t.validate ? t.validate(v) : null;
}

async function runTool(t) {
  const list = (S.inputs[t.id] || []).filter((f) => f.exists);
  if (!list.length) return toast(t.input === "images" ? "Pilih minimal satu gambar." : (t.input === "words" ? "Pilih dokumen Word terlebih dahulu." : "Pilih file PDF terlebih dahulu."), "err");
  if (t.input === "pdf-list" && list.length < 2) return toast("Pilih minimal 2 file untuk digabung.", "err");
  const err = validate(t);
  if (err) return toast(err, "err");
  const params = collect(t);
  const btn = $("#run");
  btn.disabled = true;
  try {
    if (t.input === "pdf-list" || t.input === "images") {
      const p = Object.assign({}, params, { inputs: list.map((f) => f.path), out_dir: null });
      if (t.input === "pdf-list") {
        const pw = {};
        for (const f of list) if (S.passwords[f.path]) pw[f.path] = S.passwords[f.path];
        if (Object.keys(pw).length) p.passwords = pw;
      }
      await submit(t.op, p, `${list[0].name}${list.length > 1 ? ` + ${list.length - 1} file` : ""}`, t.id);
    } else {
      for (const f of list) {
        const p = Object.assign({ src: f.path, out_dir: null }, params);
        if (S.passwords[f.path] && !("password" in params) && t.op !== "unprotect") p.password = S.passwords[f.path];
        await submit(t.op, p, f.name, t.id);
      }
    }
  } catch (e) {
    toast(e.message || String(e), "err");
  } finally {
    btn.disabled = false;
  }
}

// ======================================================================
// job cards & reports
// ======================================================================
function renderJobList(group) {
  const list = $("#job-list");
  if (!list) return;
  const jobs = [...S.jobs.values()].filter((j) => j.group === group && j.lane === "batch").sort((a, b) => (a.created < b.created ? 1 : -1));
  list.innerHTML = "";
  const box = list.closest(".results");
  if (group === "organize" && box) box.classList.toggle("hidden", !jobs.length);
  if (!jobs.length) {
    list.innerHTML = `<div class="empty">Belum ada hasil. Pilih file lalu klik tombol proses.<br><span class="faint">File asli tidak pernah ditimpa — hasil selalu disimpan sebagai file baru.</span></div>`;
    return;
  }
  for (const j of jobs) list.appendChild(renderJobCard(j));
}

function renderJobCard(job) {
  const card = h(`<article class="job" id="job-${esc(job.id)}"></article>`);
  fillJobCard(card, job);
  return card;
}

const STATUS = {
  queued: ["Mengantre", ""], running: ["Berjalan", "run"], done: ["Selesai", "ok"], failed: ["Gagal", "err"], cancelled: ["Dibatalkan", ""],
};

function fillJobCard(card, job) {
  const r = job.report || {};
  let [label, cls] = STATUS[job.status] || [job.status, ""];
  if (job.status === "done" && r.status === "no_gain") [label, cls] = ["Sudah optimal", "warn"];
  if (job.status === "done" && r.status === "refused") [label, cls] = ["Ditolak", "warn"];
  const wasOpen = card.querySelector(".report") && card.querySelector(".report").dataset.open === "1";
  card.className = `job ${job.status}`;
  const sub = [OP_LABEL[job.op] || job.op];
  if (job.op === "compress" && job.params && job.params.mode) sub.push({ lossless: "Aman", balanced: "Seimbang", max: "Maksimal" }[job.params.mode] || job.params.mode);
  if (job.finished && job.duration_s != null) sub.push(fmtDur(job.duration_s));
  const running = job.status === "running" || job.status === "queued";
  card.innerHTML = `
    <div class="job-top">
      <div class="job-ic">${icon(OP_ICON[job.op] || "info")}</div>
      <div class="job-main">
        <div class="job-title" title="${esc(job.title)}">${esc(job.title)}</div>
        <div class="job-sub">${esc(sub.join(" · "))}</div>
      </div>
      <span class="chip ${cls}">${esc(label)}</span>
    </div>
    ${running ? `<div class="progress ${job.status === "queued" ? "" : (job.progress > 0.001 ? "" : "indet")}"><div style="width:${Math.round((job.progress || 0) * 100)}%"></div></div>` : ""}
    <div class="job-msg">${esc(job.message || "")}</div>
    ${job.status === "done" ? doneBlock(job) : ""}
    ${job.status === "failed" ? failBlock(job) : ""}
    <div class="job-actions">${actionsFor(job)}</div>`;
  if (wasOpen) { const rep = card.querySelector(".report"); if (rep) { rep.classList.remove("hidden"); rep.dataset.open = "1"; } }
  card.onclick = (e) => onCardAction(e, job);
  const pf = card.querySelector(".pwform");
  if (pf) pf.addEventListener("submit", (e) => { e.preventDefault(); retryWithPassword(job, $("input", pf).value); });
}

function doneBlock(job) {
  const r = job.report || {};
  let html = "";
  if (job.op === "compress" && r.status === "ok") {
    html += `<div class="stats">
      <div class="stat"><span>Sebelum</span><b>${fmtBytes(r.size_in)}</b></div>
      <div class="stat"><span>Sesudah</span><b>${fmtBytes(r.size_out)}</b></div>
      <div class="stat hl"><span>Hemat</span><b>${nf1.format(r.saved_pct)}%</b></div>
      <div class="stat"><span>Lebih kecil</span><b>×${nf1.format(r.ratio)}</b></div></div>`;
    const gates = r.gates || [];
    const passed = gates.filter((g) => g.passed).length;
    html += `<div class="callout info">${icon("check")}<div><b>${passed}/${gates.length} verifikasi lolos.</b> ${r.lossy ? "Sebagian gambar dikompres lossy, tetapi keterbacaan teks dan angka sudah diuji ulang." : "Tidak ada perubahan lossy: isi visual identik dengan aslinya."}</div></div>`;
  }
  if (r.status === "refused") html += `<div class="callout warn">${esc(r.reason || "")}</div>`;
  if (r.warnings && r.warnings.length) html += `<div class="callout warn"><div>${r.warnings.map(esc).join("<br>")}</div></div>`;
  html += `<div class="report hidden" data-open="0">${reportHTML(job)}</div>`;
  return html;
}

function failBlock(job) {
  const e = job.error || {};
  let html = "";
  if (e.code === "password") {
    html += `<form class="pwform"><input class="input" type="password" placeholder="Password ${esc(e.file ? baseName(e.file) : "")}" autocomplete="off">
      <button class="btn primary" type="submit">Coba lagi</button></form>`;
  }
  if (e.code === "internal" || e.code === "crash" || e.code === "engine") {
    html += `<details class="report"><summary>Detail teknis</summary><div class="inner">
      <p class="muted">Log tersimpan di folder data aplikasi (Pengaturan → Buka folder data). File asli tidak diubah.</p>
      ${e.trace ? `<pre class="trace">${esc(e.trace)}</pre>` : ""}</div></details>`;
  }
  return html;
}

function actionsFor(job) {
  const r = job.report || {};
  const a = [];
  if (job.status === "running" || job.status === "queued") a.push(`<button class="btn small" data-act="cancel">${icon("x")}Batalkan</button>`);
  if (job.status === "done") {
    const outs = r.outputs || (r.output ? [r.output] : []);
    if (outs.length === 1) {
      a.push(`<button class="btn small primary" data-act="open" data-path="${esc(outs[0])}">${icon("open")}Buka</button>`);
      a.push(`<button class="btn small" data-act="reveal" data-path="${esc(outs[0])}">${icon("folder")}Tampilkan di folder</button>`);
    } else if (outs.length > 1 || r.folder) {
      const folder = r.folder || outs[0];
      a.push(`<button class="btn small primary" data-act="${r.folder ? "open" : "reveal"}" data-path="${esc(folder)}">${icon("folder")}Buka folder</button>`);
    }
    a.push(`<button class="btn small ghost" data-act="report">Detail laporan</button>`);
  }
  if (job.status === "failed" || job.status === "cancelled") {
    if (S.requests.has(job.id) && !(job.error && job.error.code === "password")) a.push(`<button class="btn small" data-act="retry">Ulangi</button>`);
  }
  return a.join("");
}

async function onCardAction(e, job) {
  const b = e.target.closest("[data-act]");
  if (!b) return;
  const act = b.dataset.act;
  try {
    if (act === "cancel") await call("cancel", job.id);
    if (act === "open") { if (!(await call("open_path", b.dataset.path))) toast("File tidak bisa dibuka (mungkin sudah dipindah).", "err"); }
    if (act === "reveal") await call("reveal", b.dataset.path);
    if (act === "report") {
      const rep = b.closest(".job").querySelector(".report");
      if (rep) { rep.classList.toggle("hidden"); rep.dataset.open = rep.classList.contains("hidden") ? "0" : "1"; }
    }
    if (act === "retry") {
      const req = S.requests.get(job.id);
      await submit(req.op, req.params, req.title, req.group, req.lane);
    }
  } catch (err) { toast(err.message || String(err), "err"); }
}

async function retryWithPassword(job, pw) {
  if (!pw) return;
  const req = S.requests.get(job.id);
  if (!req) return toast("Permintaan asli tidak ditemukan; mulai ulang dari form.", "err");
  const params = Object.assign({}, req.params);
  const file = (job.error && job.error.file) || params.src;
  if (req.op === "merge") {
    params.passwords = Object.assign({}, params.passwords || {}, { [file]: pw });
  } else if (req.op === "unprotect") {
    params.password = pw;
  } else {
    params.password = pw;
  }
  if (file) S.passwords[file] = pw;
  await submit(req.op, params, req.title, req.group, req.lane);
}

const KIND = { scan: "Scan", photo: "Foto", graphic: "Grafik", image: "Gambar" };
const GATE_HELP = {
  "G1 struktur": "Struktur file valid menurut qpdf --check",
  "G2 render": "Semua halaman bisa dirender PDFium; ukuran & rotasi halaman sama",
  "G3 teks": "Lapisan teks (yang bisa dicari/disalin) identik dengan aslinya",
  "G4 OCR": "Halaman yang diubah dibaca ulang oleh dua model OCR dan dibandingkan dengan halaman asli; angka tidak boleh hilang",
  "G5 preservasi": "Link, bookmark, form, tag aksesibilitas, lampiran, dan judul tidak hilang",
  "G1 paket .docx": "File Word valid dan bisa dibuka",
  "G2 teks lengkap": "Setiap kata dan angka dari PDF dicari di file Word (header/footer dihitung per halaman)",
  "G3 teks lengkap": "Setiap kata dan angka dokumen Word dicari di PDF hasil",
  "G3 area edit": "Halaman yang tidak disunting identik byte per byte; di halaman yang disunting, piksel hanya berubah di area suntingan",
  "G4 teks": "Setiap kotak teks yang ditambahkan dibaca ulang dari PDF hasil (bisa dicari dan disalin)",
  "C1 file hasil": "File yang ditulis printer PDF dibuka ulang; jumlah halamannya sama dengan sisi yang dikirim",
  "C2 tampilan": "Setiap lembar PDF hasil dirender dan dibandingkan dengan pratinjau cetak; halaman yang salah, terbalik, atau bergeser akan gagal",
};

function gatesHTML(gates) {
  return `<details open><summary>Verifikasi</summary><div class="inner"><ul class="gates">${gates.map((g) => `
    <li class="${g.passed ? "pass" : "fail"}"><span class="mark">${g.passed ? "✓" : "✗"}</span>
    <div><span class="gname">${esc(g.name)}</span><span class="muted">${esc(g.detail)}</span>
    ${GATE_HELP[g.name] ? `<div class="faint" style="font-size:12px">${esc(GATE_HELP[g.name])}</div>` : ""}</div></li>`).join("")}</ul></div></details>`;
}

function reportHTML(job) {
  const r = job.report || {};
  const parts = [];
  if (job.op === "compress") {
    if (r.gates && r.gates.length) {
      parts.push(`<details open><summary>Verifikasi</summary><div class="inner"><ul class="gates">${r.gates.map((g) => `
        <li class="${g.passed ? "pass" : "fail"}"><span class="mark">${g.passed ? "✓" : "✗"}</span>
        <div><span class="gname">${esc(g.name)}</span><span class="muted">${esc(g.detail)}</span>
        ${GATE_HELP[g.name] ? `<div class="faint" style="font-size:12px">${esc(GATE_HELP[g.name])}</div>` : ""}</div></li>`).join("")}</ul></div></details>`);
    }
    if (r.units && r.units.length) {
      parts.push(`<details><summary>Keputusan per gambar (${r.units.length})</summary><div class="inner"><table class="t">
        <tr><th>Hal.</th><th>Jenis</th><th>Tindakan</th><th class="num">DPI asli</th><th></th></tr>
        ${r.units.map((u) => `<tr><td>${esc(compactPages(u.pages))}</td><td>${esc(KIND[u.kind] || u.kind)}</td>
          <td>${esc(u.action)}${u.note ? `<div class="faint">${esc(u.note)}</div>` : ""}</td><td class="num">${u.dpi || "–"}</td>
          <td><span class="tag ${u.lossy ? "lossy" : "lossless"}">${u.lossy ? "lossy" : "lossless"}</span></td></tr>`).join("")}</table></div></details>`);
    }
    const pages = r.pages ? Object.entries(r.pages) : [];
    if (pages.length) {
      parts.push(`<details><summary>Uji keterbacaan per halaman (${pages.length})</summary><div class="inner"><table class="t">
        <tr><th>Hal.</th><th class="num">Selisih OCR</th><th class="num">Token angka</th><th>Angka hilang</th><th class="num">SSIM</th><th></th></tr>
        ${pages.map(([p, v]) => `<tr><td>${esc(p)}</td><td class="num">${pct(v.ocr_delta)}${perModel(v.ocr_delta_models)}</td><td class="num">${v.numbers}</td>
          <td>${v.missing_numbers && v.missing_numbers.length ? esc(v.missing_numbers.join(", ")) : "—"}</td><td class="num">${nf2.format(v.ssim)}</td>
          <td>${v.passed ? '<span class="tag lossless">lolos</span>' : '<span class="tag lossy">gagal</span>'}</td></tr>`).join("")}</table>
        <p class="faint" style="font-size:12px">Setiap halaman dibaca dua model OCR (fast dan best). Selisih OCR = jarak edit terbesar antara teks halaman asli dan hasil. Token angka = angka yang dibaca sama oleh kedua model pada halaman asli; semuanya harus tetap terbaca oleh kedua model pada hasil. SSIM = kemiripan visual (1 = identik).</p></div></details>`);
    }
    const pre = r.preflight || {};
    const ll = r.lossless || {};
    parts.push(`<details><summary>Teknis</summary><div class="inner"><dl class="kv">
      <dt>Mode</dt><dd>${esc(r.mode_label || r.mode)}</dd>
      <dt>Halaman</dt><dd>${pre.pages ?? "–"}</dd>
      ${r.engine_used ? `<dt>Engine akhir</dt><dd>${esc(r.engine_used)}</dd>` : ""}
      ${ll && Object.keys(ll).length ? `<dt>Tahap lossless</dt><dd class="mono">${esc(JSON.stringify(ll))}</dd>` : ""}
      <dt>Durasi</dt><dd>${fmtDur(r.duration_s)}</dd>
      <dt>Output</dt><dd>${esc(r.output || "—")}</dd>
      <dt>Engine</dt><dd class="mono">${esc(Object.entries(r.engines || {}).map(([k, v]) => `${k} ${v}`).join(" · "))}</dd></dl></div></details>`);
    return parts.join("");
  }
  // generic report
  const outs = r.outputs || (r.output ? [r.output] : []);
  if (outs.length) {
    const shown = outs.slice(0, 12);
    parts.push(`<details open><summary>File hasil (${outs.length})</summary><div class="inner"><ul class="outputs">${shown.map((o) => `
      <li><span class="p" title="${esc(o)}">${esc(baseName(o))}</span>
      <button class="icon-btn" data-act="open" data-path="${esc(o)}" title="Buka">${icon("open")}</button>
      <button class="icon-btn" data-act="reveal" data-path="${esc(o)}" title="Tampilkan di folder">${icon("folder")}</button></li>`).join("")}
      ${outs.length > shown.length ? `<li class="faint">…dan ${outs.length - shown.length} file lainnya</li>` : ""}</ul></div></details>`);
  }
  if (r.gates && r.gates.length) parts.push(gatesHTML(r.gates));
  const kv = [];
  const add = (k, v) => { if (v !== undefined && v !== null && v !== "") kv.push(`<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`); };
  add("Konverter", r.engine ? r.engine + (r.word_version ? ` ${r.word_version}` : "") : null);
  add("Teks ditemukan", r.coverage != null ? pct(r.coverage) : null);
  add("Halaman di-OCR", r.ocr_pages || null);
  add("Klaim PDF/A", r.pdfa_claim);
  if (r.layout) {
    const L = r.layout;
    add("Isi dokumen Word", [[L.paragraphs, "paragraf"], [L.headings, "judul"], [L.tables, "tabel"], [L.pictures, "gambar"],
      [L.figures, "grafik"], [L.column_sections, "bagian berkolom"], [L.header_lines && "ada", "header"], [L.footer_lines && "ada", "footer"]]
      .filter(([n]) => n).map(([n, w]) => `${n} ${w}`).join(", "));
  }
  add("Halaman", r.pages);
  add("Jumlah bagian", r.parts);
  add("Jumlah gambar", r.count);
  add("Karakter teks", r.chars != null ? r.chars.toLocaleString("id-ID") : null);
  add("Halaman berteks", r.pages_with_text);
  add("Ukuran hasil", r.size_out ? fmtBytes(r.size_out) : null);
  add("Enkripsi", r.encryption);
  add("Level PDF/A", r.level);
  add("Backend PDF/A", r.pdfa_backend);
  add("Kunci katalog non-standar dihapus", r.catalog_keys_removed ? r.catalog_keys_removed.join(", ") : null);
  add("Font ditanamkan (pengganti bermetrik sama)", r.fonts_embedded ? Object.entries(r.fonts_embedded)
    .map(([k, v]) => `${k} → ${v}`).join(", ") + (r.font_bytes ? ` (+${fmtBytes(r.font_bytes)})` : "") : null);
  add("Font tanpa pengganti", r.fonts_not_embeddable ? Object.keys(r.fonts_not_embeddable).join(", ") : null);
  add("Aksi saat dibuka dihapus", r.open_action_removed ? `${r.open_action_removed} (hanya mengatur halaman/zoom awal; isi tidak berubah)` : null);
  add("Uji keterbacaan", r.readability);
  add("Struktur sebelum", r.before);
  add("Struktur sesudah", r.after);
  add("Resolusi", r.dpi ? r.dpi + " dpi" : null);
  if (r.removed) add("Dihapus", Object.entries(r.removed).map(([k, v]) => `${k}: ${v}`).join(", "));
  add("Catatan", r.note);
  add("Durasi", r.duration_s != null ? fmtDur(r.duration_s) : null);
  if (kv.length) parts.push(`<details open><summary>Ringkasan</summary><div class="inner"><dl class="kv">${kv.join("")}</dl></div></details>`);
  return parts.join("") || `<p class="muted">Tidak ada detail tambahan.</p>`;
}

function compactPages(pages) {
  if (!pages || !pages.length) return "–";
  const s = [...pages].map((p) => p + 1).sort((a, b) => a - b);
  const out = [];
  let a = s[0], b = s[0];
  for (let i = 1; i <= s.length; i++) {
    if (s[i] === b + 1) { b = s[i]; continue; }
    out.push(a === b ? `${a}` : `${a}–${b}`);
    a = b = s[i];
  }
  return out.join(", ");
}

// ======================================================================
// drag & drop (paths arrive from Python)
// ======================================================================
let dragDepth = 0;
const hasFiles = (e) => e.dataTransfer && [...e.dataTransfer.types].includes("Files");
// never let a dropped file navigate the web view away from the app
window.addEventListener("dragover", (e) => { if (hasFiles(e)) e.preventDefault(); }, true);
window.addEventListener("drop", (e) => { if (hasFiles(e)) e.preventDefault(); }, true);
document.addEventListener("dragenter", (e) => { if (e.dataTransfer && [...e.dataTransfer.types].includes("Files")) { dragDepth++; document.body.classList.add("dragging"); } });
document.addEventListener("dragleave", () => { dragDepth = Math.max(0, dragDepth - 1); if (!dragDepth) document.body.classList.remove("dragging"); });
document.addEventListener("drop", () => { dragDepth = 0; document.body.classList.remove("dragging"); });

function onDrop(paths) {
  const t = TOOL[S.view];
  if (!t) return toast("Buka salah satu alat dulu, lalu seret file ke jendela.");
  if (t.custom) {
    const pdf = paths.find((p) => p.toLowerCase().endsWith(".pdf"));
    if (!pdf) return toast("Seret file PDF.", "err");
    if (UI.drops[t.custom]) return UI.drops[t.custom](pdf, paths);
    if (t.custom === "organizer") return orgOpen(pdf);
    if (t.custom === "metadata") return metaOpen(pdf);
    if (t.custom === "info") return infoOpen(pdf);
    return;
  }
  addFiles(t, paths);
}

// ======================================================================
// page organizer
// ======================================================================
function renderOrganizer(main, t) {
  main.insertAdjacentHTML("beforeend", head(t) + `<div class="org-wrap">
    <div class="org-bar" id="org-bar">
      <button class="btn" data-o="open">${icon("upload")}Pilih PDF</button>
      <span class="sep"></span>
      <button class="btn" data-o="rotl" title="Putar kiri">${icon("rotl")}</button>
      <button class="btn" data-o="rotr" title="Putar kanan">${icon("rotate")}</button>
      <button class="btn" data-o="dup" title="Duplikat">${icon("copy")}Duplikat</button>
      <button class="btn" data-o="blank" title="Sisipkan halaman kosong setelah pilihan">${icon("plus")}Halaman kosong</button>
      <button class="btn danger" data-o="del" title="Hapus (Delete)">${icon("trash")}Hapus</button>
      <span class="sep"></span>
      <button class="btn ghost" data-o="rev" title="Balik urutan">${icon("reverse")}</button>
      <button class="btn ghost" data-o="all">Pilih semua</button>
      <button class="btn ghost" data-o="none">Batal pilih</button>
      <button class="btn ghost" data-o="reset">Reset</button>
      <span class="spacer"></span>
      <span class="muted" id="org-status"></span>
      <button class="btn" data-o="savesel">Simpan pilihan saja</button>
      <button class="btn primary" data-o="save">${icon("check")}Simpan PDF baru</button>
    </div>
    <div class="org-grid" id="org-grid"></div>
    <div class="results" style="max-height:34vh;border-top:1px solid var(--border)"><div class="jobs" id="job-list"></div></div>
  </div>`);
  $("#org-bar").addEventListener("click", orgAction);
  renderJobList("organize");
  if (S.org && S.org.src) orgRender(); else $("#org-grid").innerHTML = `<div class="org-empty empty" style="grid-column:1/-1">Pilih atau seret satu file PDF untuk melihat halamannya.</div>`;
  orgStatus();
}

let orgSeq = 0;
async function orgOpen(path) {
  const grid = $("#org-grid");
  if (!grid) return;
  S.org = { src: path, name: baseName(path), password: null, thumbs: {}, pages: [], sel: new Set(), anchor: null, loading: true };
  grid.innerHTML = `<div class="empty" style="grid-column:1/-1">Memuat pratinjau ${esc(baseName(path))}…</div>`;
  const org = S.org;
  try {
    const { password } = await interactive("thumbnails", { src: path, width: 220 }, "Pratinjau", (ev) => {
      if (S.org !== org) return;
      if (ev.event === "doc") {
        org.pages = Array.from({ length: ev.pages }, (_, i) => ({ id: ++orgSeq, src: i + 1, rotate: 0 }));
        org.original = org.pages.map((p) => Object.assign({}, p));
        orgRender();
      } else if (ev.event === "thumb") {
        org.thumbs[ev.page + 1] = ev;
        $$(`.tile[data-src="${ev.page + 1}"] .thumb`).forEach((n) => { n.innerHTML = thumbInner(org.pages.find((p) => p.src === ev.page + 1)); });
      }
    });
    org.password = password || null;
    org.loading = false;
    orgStatus();
  } catch (e) {
    if (S.org === org) { S.org = null; grid.innerHTML = `<div class="empty" style="grid-column:1/-1">${esc(e.message)}</div>`; }
  }
}

function thumbInner(p) {
  if (!p) return "";
  if (p.src === 0) return `<div class="pg blank" style="transform:rotate(${p.rotate}deg) scale(${p.rotate % 180 ? 0.75 : 1})">kosong</div>`;
  const th = S.org.thumbs[p.src];
  if (!th) return `<div class="loading"></div>`;
  // fit into the 130x170 tile, then shrink further if a quarter turn makes it too wide
  const fit = Math.min(130 / th.w, 170 / th.h, 1);
  const dw = th.w * fit, dh = th.h * fit;
  const quarter = p.rotate % 180 !== 0;
  const s = quarter ? Math.min(1, 130 / dh, 170 / dw) : 1;
  return `<div class="pg" style="width:${dw}px;height:${dh}px;transform:rotate(${p.rotate}deg) scale(${s})"><img src="${th.data}" style="width:${dw}px;height:${dh}px" alt="Halaman ${p.src}" draggable="false"></div>`;
}

function orgRender() {
  const grid = $("#org-grid");
  const org = S.org;
  if (!grid || !org) return;
  grid.innerHTML = org.pages.map((p, i) => `<div class="tile ${org.sel.has(p.id) ? "sel" : ""}" draggable="true" data-id="${p.id}" data-src="${p.src}">
      <div class="thumb">${thumbInner(p)}</div>
      <div class="cap"><b>${i + 1}</b>${p.src ? `<span>· hal. asli ${p.src}</span>` : "<span>· kosong</span>"}${p.rotate ? `<span class="tag">${p.rotate}°</span>` : ""}</div></div>`).join("");
  orgStatus();
  grid.onclick = (e) => {
    const tile = e.target.closest(".tile");
    if (!tile) { org.sel.clear(); orgRender(); return; }
    const id = +tile.dataset.id;
    const idx = org.pages.findIndex((p) => p.id === id);
    if (e.shiftKey && org.anchor != null) {
      const a = org.pages.findIndex((p) => p.id === org.anchor);
      const [lo, hi] = a < idx ? [a, idx] : [idx, a];
      if (!e.ctrlKey) org.sel.clear();
      for (let k = lo; k <= hi; k++) org.sel.add(org.pages[k].id);
    } else if (e.ctrlKey) {
      org.sel.has(id) ? org.sel.delete(id) : org.sel.add(id);
      org.anchor = id;
    } else {
      org.sel.clear(); org.sel.add(id); org.anchor = id;
    }
    orgRender();
  };
  // drag to reorder
  let dragIds = null;
  grid.ondragstart = (e) => {
    const tile = e.target.closest(".tile");
    if (!tile) return;
    const id = +tile.dataset.id;
    if (!org.sel.has(id)) { org.sel.clear(); org.sel.add(id); }
    dragIds = org.pages.filter((p) => org.sel.has(p.id)).map((p) => p.id);
    e.dataTransfer.effectAllowed = "move";
    e.dataTransfer.setData("text/plain", "pages");
  };
  grid.ondragover = (e) => {
    if (!dragIds) return;
    e.preventDefault();
    $$(".tile", grid).forEach((t) => t.classList.remove("drop-before", "drop-after"));
    const tile = e.target.closest(".tile");
    if (!tile) return;
    const r = tile.getBoundingClientRect();
    tile.classList.add(e.clientX < r.left + r.width / 2 ? "drop-before" : "drop-after");
  };
  grid.ondrop = (e) => {
    if (!dragIds) return;
    e.preventDefault();
    e.stopPropagation();
    const tile = e.target.closest(".tile");
    const moving = org.pages.filter((p) => dragIds.includes(p.id));
    let rest = org.pages.filter((p) => !dragIds.includes(p.id));
    let at = rest.length;
    if (tile) {
      const tid = +tile.dataset.id;
      const r = tile.getBoundingClientRect();
      const after = e.clientX >= r.left + r.width / 2;
      const k = rest.findIndex((p) => p.id === tid);
      if (k >= 0) at = after ? k + 1 : k;
      else at = org.pages.findIndex((p) => p.id === tid);
    }
    rest.splice(at, 0, ...moving);
    org.pages = rest;
    dragIds = null;
    orgRender();
  };
  grid.ondragend = () => { dragIds = null; $$(".tile", grid).forEach((t) => t.classList.remove("drop-before", "drop-after")); };
}

function orgStatus() {
  const s = $("#org-status");
  if (!s) return;
  const org = S.org;
  if (!org || !org.pages.length) { s.textContent = ""; return; }
  s.textContent = `${org.name} · ${org.pages.length} halaman${org.sel.size ? ` · ${org.sel.size} dipilih` : ""}`;
}

async function orgAction(e) {
  const b = e.target.closest("[data-o]");
  if (!b) return;
  const a = b.dataset.o;
  if (a === "open") {
    const p = await call("pick_files", "pdf", false);
    if (p && p.length) orgOpen(p[0]);
    return;
  }
  const org = S.org;
  if (!org || !org.pages.length) return toast("Pilih file PDF terlebih dahulu.");
  const selected = () => org.pages.filter((p) => org.sel.has(p.id));
  const needSel = () => { if (!org.sel.size) { toast("Pilih halaman dulu (klik; Ctrl/Shift untuk beberapa)."); return false; } return true; };
  if (a === "rotl" || a === "rotr") { if (!needSel()) return; for (const p of selected()) p.rotate = (p.rotate + (a === "rotr" ? 90 : 270)) % 360; }
  if (a === "del") { if (!needSel()) return; if (org.sel.size >= org.pages.length) return toast("Tidak bisa menghapus semua halaman.", "err"); org.pages = org.pages.filter((p) => !org.sel.has(p.id)); org.sel.clear(); }
  if (a === "dup") {
    if (!needSel()) return;
    const out = [];
    for (const p of org.pages) { out.push(p); if (org.sel.has(p.id)) out.push({ id: ++orgSeq, src: p.src, rotate: p.rotate }); }
    org.pages = out;
  }
  if (a === "blank") {
    const ids = selected().map((p) => p.id);
    const last = ids.length ? org.pages.findIndex((p) => p.id === ids[ids.length - 1]) : org.pages.length - 1;
    org.pages.splice(last + 1, 0, { id: ++orgSeq, src: 0, rotate: 0 });
  }
  if (a === "rev") org.pages.reverse();
  if (a === "all") org.pages.forEach((p) => org.sel.add(p.id));
  if (a === "none") org.sel.clear();
  if (a === "reset") { org.pages = org.original.map((p) => Object.assign({}, p, { id: ++orgSeq })); org.sel.clear(); }
  if (a === "save" || a === "savesel") {
    if (org.loading) return toast("Tunggu pratinjau selesai dimuat.");
    const pages = a === "savesel" ? selected() : org.pages;
    if (!pages.length) return toast("Pilih halaman yang ingin disimpan.", "err");
    const actions = pages.map((p) => ({ src: p.src, rotate: p.rotate }));
    const params = { src: org.src, actions, out_dir: null };
    if (org.password) params.password = org.password;
    try { await submit("organize", params, org.name, "organize"); toast("Menyimpan PDF baru…"); }
    catch (err) { toast(err.message, "err"); }
    return;
  }
  orgRender();
}

document.addEventListener("keydown", (e) => {
  if (S.view !== "organize" || !S.org || e.target.closest("input, textarea, select")) return;
  if (e.key === "Delete") { e.preventDefault(); orgAction({ target: { closest: () => ({ dataset: { o: "del" } }) } }); }
  if (e.key === "a" && e.ctrlKey) { e.preventDefault(); S.org.pages.forEach((p) => S.org.sel.add(p.id)); orgRender(); }
});

// ======================================================================
// metadata view
// ======================================================================
const META_FIELDS = [["Title", "Judul"], ["Author", "Penulis"], ["Subject", "Subjek"], ["Keywords", "Kata kunci"], ["Creator", "Aplikasi pembuat"], ["Producer", "Producer PDF"]];

function renderMetadata(main, t) {
  main.insertAdjacentHTML("beforeend", head(t) + `<div class="view-body">
    <section class="setup">
      <div class="dropzone" id="dz" tabindex="0" role="button">${icon("upload")}<div class="dz-title">Pilih satu file PDF</div><div class="dz-sub">atau seret ke jendela ini</div></div>
      <div id="meta-form"></div>
    </section>
    <section class="results"><div class="results-head"><h2>Hasil</h2></div><div class="jobs" id="job-list"></div></section></div>`);
  $("#dz").addEventListener("click", async () => { const p = await call("pick_files", "pdf", false); if (p && p.length) metaOpen(p[0]); });
  renderJobList("metadata");
  if (S.meta) metaForm();
}

async function metaOpen(path) {
  const box = $("#meta-form");
  if (!box) return;
  box.innerHTML = `<p class="muted" style="margin-top:16px">Membaca metadata…</p>`;
  try {
    const { job, password } = await interactive("get_metadata", { src: path }, "Metadata");
    S.meta = { src: path, password, values: Object.assign({}, job.report.metadata || {}), has_xmp: job.report.has_xmp, remove_all: false };
    metaForm();
  } catch (e) { box.innerHTML = `<div class="callout err">${esc(e.message)}</div>`; }
}

function metaForm() {
  const m = S.meta;
  const box = $("#meta-form");
  if (!box || !m) return;
  box.innerHTML = `<div class="section-title" style="margin-top:20px">${esc(baseName(m.src))}</div>
    ${META_FIELDS.map(([k, label]) => `<div class="field"><label for="m-${k}">${label}</label><input class="input" id="m-${k}" data-k="${k}" value="${esc(m.values[k] || "")}" ${m.remove_all ? "disabled" : ""}></div>`).join("")}
    <label class="check"><input type="checkbox" id="m-rm" ${m.remove_all ? "checked" : ""}><span><span class="t">Hapus semua metadata</span><br><span class="hint">Menghapus kamus Info dan XMP (penulis, aplikasi, tanggal).</span></span></label>
    <div class="actions"><button class="btn primary big" id="m-save">${icon("tag")}Simpan sebagai file baru</button></div>`;
  $$("input[data-k]", box).forEach((i) => i.addEventListener("input", () => { m.values[i.dataset.k] = i.value; }));
  $("#m-rm").addEventListener("change", (e) => { m.remove_all = e.target.checked; metaForm(); });
  $("#m-save").addEventListener("click", async () => {
    const fields = {};
    for (const [k] of META_FIELDS) fields[k] = m.values[k] || "";
    const params = { src: m.src, fields, remove_all: m.remove_all, out_dir: null };
    if (m.password) params.password = m.password;
    try { await submit("set_metadata", params, baseName(m.src), "metadata"); } catch (e) { toast(e.message, "err"); }
  });
}

// ======================================================================
// info view
// ======================================================================
function renderInfo(main, t) {
  main.insertAdjacentHTML("beforeend", head(t) + `<div class="view-body single"><div class="page-pad">
    <div class="dropzone" id="dz" tabindex="0" role="button">${icon("upload")}<div class="dz-title">Pilih satu file PDF untuk diperiksa</div><div class="dz-sub">atau seret ke jendela ini</div></div>
    <div id="info-out" style="margin-top:20px"></div></div></div>`);
  $("#dz").addEventListener("click", async () => { const p = await call("pick_files", "pdf", false); if (p && p.length) infoOpen(p[0]); });
  if (S.infoView) infoRender();
}

async function infoOpen(path) {
  const out = $("#info-out");
  if (!out) return;
  out.innerHTML = `<p class="muted">Menganalisis ${esc(baseName(path))}…</p>`;
  try {
    const { job } = await interactive("info", { src: path }, "Info");
    S.infoView = job.report.info;
    infoRender();
  } catch (e) { out.innerHTML = `<div class="callout err">${esc(e.message)}</div>`; }
}

const SPACE_COLORS = { images: "#2f7fd8", fonts: "#8a5cd6", content: "#16a085", forms_xobjects: "#d68a1f", metadata: "#c0392b", attachments: "#7f8c8d", other: "#b7bcc4" };
const SPACE_LABEL = { images: "Gambar", fonts: "Font", content: "Konten halaman", forms_xobjects: "Form XObject", metadata: "Metadata", attachments: "Lampiran", other: "Lainnya" };
const PAGE_KIND = { scan: "Scan tanpa teks", scan_ocr: "Scan + OCR", mixed: "Campuran", text: "Teks digital", image: "Gambar", empty: "Kosong" };

function infoRender() {
  const i = S.infoView;
  const out = $("#info-out");
  if (!out || !i) return;
  const yes = (b) => (b ? "Ya" : "Tidak");
  const sp = i.space || {};
  const total = Object.values(sp).reduce((a, b) => a + b, 0) || 1;
  const kinds = {};
  for (const p of i.page_classes || []) kinds[p.kind] = (kinds[p.kind] || 0) + 1;
  const tips = [];
  if (kinds.scan) tips.push(`${kinds.scan} halaman hasil scan belum punya teks — jalankan <b>OCR</b> agar bisa dicari & disalin.`);
  if ((sp.images || 0) / total > 0.6) tips.push(`Gambar memakan ${pct((sp.images || 0) / total, 0)} ukuran file — mode <b>Seimbang</b> biasanya memberi penghematan besar.`);
  if (i.signed) tips.push(`Ada ${i.signed} tanda tangan digital: setiap perubahan (kompresi, watermark, dsb.) akan membatalkannya.`);
  if (i.javascript) tips.push("Dokumen berisi JavaScript — gunakan <b>Bersihkan PDF</b> sebelum dibagikan.");
  if (i.encrypted) tips.push("Dokumen terenkripsi.");
  out.innerHTML = `
    <div class="grid2">
      <div class="box"><h3>${esc(baseName(i.file))}</h3><dl class="kv">
        <dt>Ukuran</dt><dd>${fmtBytes(i.size)}</dd><dt>Halaman</dt><dd>${i.pages}</dd><dt>Versi PDF</dt><dd>${esc(i.pdf_version)}</dd>
        <dt>Judul</dt><dd>${esc(i.title || "—")}</dd><dt>Producer</dt><dd>${esc(i.producer || "—")}</dd>
        <dt>Terenkripsi</dt><dd>${yes(i.encrypted)}${i.encryption ? ` (${esc(i.encryption.method)}, ${i.encryption.bits || "?"} bit)` : ""}</dd>
        <dt>Tanda tangan digital</dt><dd>${i.signed || "Tidak ada"}</dd><dt>Form</dt><dd>${i.form_fields ? i.form_fields + " field" : "Tidak ada"}${i.xfa ? " (XFA)" : ""}</dd>
        <dt>Tagged (aksesibel)</dt><dd>${yes(i.tagged)}</dd><dt>Klaim PDF/A</dt><dd>${esc(i.pdfa || "Tidak")}</dd>
        <dt>Bookmark</dt><dd>${i.outlines}</dd><dt>Link</dt><dd>${i.links}</dd><dt>Anotasi</dt><dd>${i.annotations}</dd>
        <dt>Lampiran</dt><dd>${i.attachments}</dd><dt>JavaScript</dt><dd>${yes(i.javascript)}</dd><dt>Linearized</dt><dd>${yes(i.linearized)}</dd></dl></div>
      <div class="box"><h3>Apa yang memakan ukuran</h3>
        <div class="bar">${Object.entries(sp).filter(([, v]) => v > 0).map(([k, v]) => `<div title="${esc(SPACE_LABEL[k] || k)}" style="width:${(v / total) * 100}%;background:${SPACE_COLORS[k] || "#999"}"></div>`).join("")}</div>
        <div class="legend">${Object.entries(sp).filter(([, v]) => v > 0).map(([k, v]) => `<span><i style="background:${SPACE_COLORS[k] || "#999"}"></i>${esc(SPACE_LABEL[k] || k)} ${fmtBytes(v)} (${pct(v / total, 0)})</span>`).join("")}</div>
        <h3 style="margin-top:16px">Gambar</h3><dl class="kv"><dt>Jumlah</dt><dd>${i.images ? i.images.count : 0}</dd>
        <dt>Total data gambar</dt><dd>${fmtBytes(i.images ? i.images.bytes : 0)}</dd><dt>Resolusi efektif tertinggi</dt><dd>${i.images ? nf1.format(i.images.max_dpi) + " dpi" : "–"}</dd></dl>
        <h3 style="margin-top:16px">Jenis halaman</h3><dl class="kv">${Object.entries(kinds).map(([k, n]) => `<dt>${esc(PAGE_KIND[k] || k)}</dt><dd>${n}</dd>`).join("") || "<dt>–</dt><dd></dd>"}</dl>
      </div>
    </div>
    ${tips.length ? `<div class="callout info" style="margin-top:16px">${icon("info")}<div>${tips.join("<br>")}</div></div>` : ""}
    ${i.page_classes && i.page_classes.length ? `<div class="box" style="margin-top:16px"><h3>Per halaman</h3><table class="t">
      <tr><th>Hal.</th><th>Jenis</th><th class="num">Karakter teks</th><th class="num">Tertutup gambar</th><th class="num">Ukuran (pt)</th></tr>
      ${i.page_classes.slice(0, 500).map((p) => `<tr><td>${p.page}</td><td>${esc(PAGE_KIND[p.kind] || p.kind)}${p.garbled ? ' <span class="tag lossy">teks rusak</span>' : ""}</td>
        <td class="num">${p.chars}</td><td class="num">${pct(p.image_cover, 0)}</td><td class="num">${Math.round(p.width_pt)} × ${Math.round(p.height_pt)}</td></tr>`).join("")}</table></div>` : ""}`;
}

// ======================================================================
// history
// ======================================================================
async function renderHistory(main) {
  main.insertAdjacentHTML("beforeend", `<div class="view-head"><h1>Riwayat</h1><p>Pekerjaan yang sudah selesai (disimpan lokal, tanpa password). Klik untuk melihat laporan.</p></div>
    <div class="view-body single"><div class="page-pad"><div class="actions" style="margin-top:0;margin-bottom:12px">
    <button class="btn" id="h-refresh">Muat ulang</button><button class="btn ghost danger" id="h-clear">Hapus riwayat</button></div>
    <div class="box" style="padding:0" id="h-list"><p class="muted" style="padding:14px">Memuat…</p></div></div></div>`);
  const load = async () => {
    const items = await call("history", 200);
    const box = $("#h-list");
    if (!items.length) { box.innerHTML = `<div class="empty" style="margin:14px">Belum ada riwayat.</div>`; return; }
    box.innerHTML = items.map((j, k) => {
      const [label, cls] = j.report && j.report.status === "no_gain" ? ["Sudah optimal", "warn"] : (STATUS[j.status] || [j.status, ""]);
      return `<div class="hist-row" data-k="${k}"><span class="muted">${esc(fmtTime(j.finished || j.created))}</span><span>${esc(OP_LABEL[j.op] || j.op)}</span>
        <span style="min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap"><b>${esc(j.title)}</b> <span class="muted">${esc(j.message || "")}</span></span>
        <span class="chip ${cls}">${esc(label)}</span></div><div class="hist-detail hidden" data-d="${k}"></div>`;
    }).join("");
    box.onclick = (e) => {
      const act = e.target.closest("[data-act]");
      if (act) { const j = items[+act.closest("[data-d]").dataset.d]; return onCardAction(e, j); }
      const row = e.target.closest(".hist-row");
      if (!row) return;
      const d = $(`[data-d="${row.dataset.k}"]`, box);
      const j = items[+row.dataset.k];
      if (d.classList.toggle("hidden")) return;
      d.innerHTML = j.status === "done" ? `<div class="report" style="border:0">${reportHTML(j)}</div><div class="job-actions">${actionsFor(j).replace(/<button class="btn small ghost" data-act="report">.*?<\/button>/, "")}</div>`
        : `<div class="callout err">${esc((j.error && j.error.message) || j.message || "")}</div>`;
    };
  };
  $("#h-refresh").addEventListener("click", load);
  $("#h-clear").addEventListener("click", async () => {
    if (await modal({ title: "Hapus riwayat?", body: `<p class="muted">Daftar riwayat dihapus. File hasil tidak ikut terhapus.</p>`, okText: "Hapus", danger: true })) {
      await call("clear_history"); load();
    }
  });
  load().catch((e) => toast(e.message, "err"));
}

// ======================================================================
// settings & about
// ======================================================================
async function renderSettings(main) {
  const st = S.settings;
  const info = S.info || {};
  main.insertAdjacentHTML("beforeend", `<div class="view-head"><h1>Pengaturan & Tentang</h1><p>Semua pemrosesan berjalan di komputer ini. Tidak ada file, statistik, atau data apa pun yang dikirim ke internet.</p></div>
    <div class="view-body single"><div class="page-pad"><div class="grid2">
    <div class="box"><h3>Lokasi file hasil</h3>
      <label class="check"><input type="radio" name="od" value="same" ${st.out_dir_mode !== "custom" ? "checked" : ""}><span><span class="t">Di folder yang sama dengan file asli</span></span></label>
      <label class="check"><input type="radio" name="od" value="custom" ${st.out_dir_mode === "custom" ? "checked" : ""}><span><span class="t">Folder tertentu</span><br><span class="hint" id="od-path">${esc(st.out_dir || "Belum dipilih")}</span></span></label>
      <div class="actions" style="margin-top:10px"><button class="btn" id="od-pick">${icon("folder")}Pilih folder…</button></div>
      <p class="faint" style="font-size:12.5px">File asli tidak pernah ditimpa. Jika nama sudah ada, hasil diberi akhiran (2), (3), dst.</p></div>
    <div class="box"><h3>Bawaan</h3>
      <div class="field" style="margin-top:0"><label>Mode kompresi bawaan</label><select class="input" id="s-mode">
        ${[["lossless", "Aman (lossless)"], ["balanced", "Seimbang"], ["max", "Maksimal"]].map(([v, l]) => `<option value="${v}" ${st.compress_mode === v ? "selected" : ""}>${l}</option>`).join("")}</select></div>
      <div class="field"><label>Bahasa OCR bawaan</label><select class="input" id="s-lang">${LANGS.map((o) => `<option value="${o.value}" ${st.ocr_lang === o.value ? "selected" : ""}>${o.label}</option>`).join("")}</select></div>
      <div class="field"><label>Model OCR bawaan</label><select class="input" id="s-model"><option value="best" ${st.ocr_model === "best" ? "selected" : ""}>Akurat (best)</option><option value="fast" ${st.ocr_model === "fast" ? "selected" : ""}>Cepat (fast)</option></select></div>
      <div class="field"><label>Tema</label><select class="input" id="s-theme">${[["system", "Ikuti Windows"], ["light", "Terang"], ["dark", "Gelap"]].map(([v, l]) => `<option value="${v}" ${st.theme === v ? "selected" : ""}>${l}</option>`).join("")}</select></div>
    </div>
    <div class="box"><h3>Engine</h3><div id="eng"><p class="muted">Memeriksa versi engine…</p></div></div>
    <div class="box"><h3>Tentang</h3><dl class="kv">
      <dt>Aplikasi</dt><dd>${esc(info.app || "PDF Manager")} ${esc(info.version || "")}</dd>
      <dt>Folder data</dt><dd class="mono">${esc(info.data_dir || "")}</dd></dl>
      <div class="actions" style="margin-top:10px"><button class="btn" id="open-data">${icon("folder")}Buka folder data</button></div>
      <p class="faint" style="font-size:12.5px;margin-top:12px">Komponen open source: qpdf & pikepdf (Apache-2.0 / MPL-2.0), PDFium via pypdfium2 (Apache-2.0/BSD), Tesseract OCR (Apache-2.0), jbig2enc (Apache-2.0), OCRmyPDF (MPL-2.0), Pillow, NumPy, OpenCV, pywebview (BSD). Ghostscript (AGPL-3.0) bersifat opsional.</p></div>
    </div></div></div>`);
  const save = async (ch) => { S.settings = await call("update_settings", ch); applyTheme(); };
  $$('input[name="od"]').forEach((r) => r.addEventListener("change", async () => {
    if (r.value === "custom" && !S.settings.out_dir) {
      const f = await call("pick_folder");
      if (!f) { $('input[name="od"][value="same"]').checked = true; return; }
      await save({ out_dir: f });
      $("#od-path").textContent = f;
    }
    await save({ out_dir_mode: r.value });
  }));
  $("#od-pick").addEventListener("click", async () => {
    const f = await call("pick_folder");
    if (f) { await save({ out_dir: f, out_dir_mode: "custom" }); $("#od-path").textContent = f; $('input[name="od"][value="custom"]').checked = true; }
  });
  $("#s-mode").addEventListener("change", (e) => save({ compress_mode: e.target.value }).then(() => { delete S.values.compress; }));
  $("#s-lang").addEventListener("change", (e) => save({ ocr_lang: e.target.value }).then(() => { delete S.values.compress; delete S.values.ocr; }));
  $("#s-model").addEventListener("change", (e) => save({ ocr_model: e.target.value }).then(() => { delete S.values.ocr; }));
  $("#s-theme").addEventListener("change", (e) => save({ theme: e.target.value }));
  $("#open-data").addEventListener("click", () => call("open_data_dir"));
  try {
    const { job } = await interactive("engine_versions", {}, "Versi engine");
    const v = job.report.versions;
    const eng = $("#eng");
    if (eng) eng.innerHTML = `<dl class="kv">${[["qpdf", "qpdf"], ["libqpdf", "libqpdf (pikepdf)"], ["pikepdf", "pikepdf"], ["pdfium", "PDFium"], ["pypdfium2", "pypdfium2"],
      ["tesseract", "Tesseract OCR"], ["jbig2enc", "jbig2enc"], ["ocrmypdf", "OCRmyPDF"], ["ghostscript", "Ghostscript (opsional)"]].map(([k, l]) => `<dt>${l}</dt><dd class="mono">${esc(v[k] || "–")}</dd>`).join("")}
      <dt>Bahasa OCR</dt><dd>${esc((v.languages_best || []).filter((x) => x !== "osd").join(", "))}</dd></dl>`;
  } catch (e) { const eng = $("#eng"); if (eng) eng.innerHTML = `<div class="callout err">${esc(e.message)}</div>`; }
}

function applyTheme() {
  const t = S.settings.theme || "system";
  const dark = t === "dark" || (t === "system" && window.matchMedia("(prefers-color-scheme: dark)").matches);
  document.documentElement.dataset.theme = dark ? "dark" : "light";
}
window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", applyTheme);

// ======================================================================
// shared with ui/reader.js (loaded after this file, before boot runs)
// ======================================================================
const UI = window.UI = {
  $, $$, esc, h, icon, call, toast, modal, askPassword, S, show, fmtBytes, baseName, fmtTime,
  submit, waitJob, interactive, gatesHTML,
  views: {}, drops: {}, leaving: {}, keys: {},
  saveSettings: async (ch) => { S.settings = await call("update_settings", ch); return S.settings; },
};
document.addEventListener("keydown", (e) => { const f = UI.keys[S.view]; if (f) f(e); });

// ======================================================================
// boot
// ======================================================================
async function boot() {
  try {
    S.info = await call("init");
    S.settings = S.info.settings || {};
    applyTheme();
    $("#brand-ver").textContent = "versi " + S.info.version;
    for (const j of S.info.active || []) S.jobs.set(j.id, j);
    renderNav();
    show("reader");
    if (S.info.open && UI.drops.reader) UI.drops.reader(S.info.open);
    updateQueue();
    if (!S.info.engines_ok) {
      toast("Engine tidak lengkap: " + S.info.missing_engines.join(", ") + ". Jalankan scripts\\fetch_engines.ps1.", "err");
    }
  } catch (e) {
    document.body.innerHTML = `<div style="padding:40px">Gagal memulai: ${esc(e.message || e)}</div>`;
  }
}
if (window.pywebview && window.pywebview.api && window.pywebview.api.init) boot();
else window.addEventListener("pywebviewready", boot, { once: true });

})();
