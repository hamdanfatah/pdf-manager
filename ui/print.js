/* PDF Manager - print dialog (ui/print.js): preview and settings, "Cetak" and "Simpan sebagai PDF".
   The preview is drawn by the render process with the printer's own code path (pdfm/printing.py
   compose_side) on the paper and unprintable edge the printer driver reports, so the preview shows what
   is printed. Printing runs in a worker (op print_pdf); nothing is sent until "Cetak" is pressed. */
(() => {
"use strict";
const UI = window.UI;
const { $, $$, esc, h, icon, call, toast, modal, S } = UI;

// = pdfm/printing.py DEFAULTS (without pages and copies, which are not remembered)
const DEF = { subset: "all", reverse: false, nup: 1, order: "h", border: false, gap_mm: 0, scale: "fit", custom_pct: 100,
  orientation: "auto", autorotate: true, margin_mm: 0, booklet: false, collate: true, duplex: "none", reverse_backs: false,
  rotate_backs: false, gray: false, annots: true, dpi: 300, paper: 0, bin: 0, media: 0 };
const NUPS = [1, 2, 4, 6, 9, 16];
const A4 = { w: 595.28, h: 841.89, margins: [0, 0, 0, 0] };
const MM = 72 / 25.4;

const P = {
  el: null, src: null, doc: null, ownDoc: false,
  printers: [], def: "", only: null, printer: "", info: null, cache: new Map(),
  o: Object.assign({}, DEF), pageMode: "all", range: "", copies: 1,
  side: 0, sides: 0, seq: 0, timer: 0, busy: false, ok: false,
};

// ============================================================================ open / close
async function openPrint(src) {
  if (P.el) return;
  P.src = Object.assign({ page: 0, pages: 0, canPrint: true }, src);
  P.side = 0; P.sides = 0; P.pageMode = "all"; P.range = ""; P.copies = 1; P.info = null; P.ok = false;
  P.o = Object.assign({}, DEF, savedOpts());
  P.o.paper = P.o.paper || 0;
  if (src.doc) { P.doc = src.doc; P.ownDoc = false; }
  else {
    let pw = src.password || null;
    for (;;) {
      const res = await call("view_open", src.path, pw);
      if (res.ok) {
        P.doc = res.doc; P.ownDoc = true;
        Object.assign(P.src, { pages: res.pages, sizes: res.sizes, canPrint: res.can_print, name: res.name, password: pw });
        break;
      }
      if (res.code === "password") {
        pw = await UI.askPassword(UI.baseName(src.path));
        if (!pw) return;
        continue;
      }
      return toast(res.message || "PDF tidak bisa dibuka", "err");
    }
  }
  build();
  loadPrinters();
}

function close() {
  if (!P.el || P.busy) return;
  P.el.remove(); P.el = null;
  clearTimeout(P.timer);
  document.removeEventListener("keydown", onKey, true);
  if (P.ownDoc && P.doc) call("view_close", P.doc);
  P.doc = null;
}

function savedOpts() {
  try {
    const o = JSON.parse(S.settings.print_opts || "{}");
    const out = {};
    for (const k of Object.keys(DEF)) if (k in o && typeof o[k] === typeof DEF[k]) out[k] = o[k];
    return out;
  } catch (e) { return {}; }
}
function remember() {
  const keep = {};
  for (const k of Object.keys(DEF)) keep[k] = P.o[k];
  UI.saveSettings({ print_printer: P.printer, print_opts: JSON.stringify(keep) }).catch(() => {});
}

// ============================================================================ dialog
function sel(name, opts, value) {
  return `<select class="input" data-k="${name}">${opts.map(([v, t]) => `<option value="${esc(v)}" ${String(v) === String(value) ? "selected" : ""}>${esc(t)}</option>`).join("")}</select>`;
}
function chk(name, label, hint = "") {
  return `<label class="check" data-row="${name}"><input type="checkbox" data-k="${name}" ${P.o[name] ? "checked" : ""}><span><span class="t">${esc(label)}</span>${hint ? `<br><span class="hint">${esc(hint)}</span>` : ""}</span></label>`;
}
function seg(name, opts) {
  return `<div class="seg pr-seg" data-seg="${name}">${opts.map(([v, t]) => `<label class="${String(P.o[name]) === String(v) ? "selected" : ""}"><input type="radio" name="pr-${name}" value="${esc(v)}" ${String(P.o[name]) === String(v) ? "checked" : ""}>${esc(t)}</label>`).join("")}</div>`;
}

function build() {
  const s = P.src;
  const el = h(`<div class="pr-back"><div class="pr" role="dialog" aria-modal="true" aria-label="Cetak">
    <div class="pr-preview">
      <div class="pr-stage"><img class="pr-sheet hidden" alt="Pratinjau cetak"><div class="pr-msg muted">Menyiapkan pratinjau…</div></div>
      <div class="pr-nav">
        <button class="btn ghost" data-a="prev" title="Lembar sebelumnya (PageUp)">${icon("left")}</button>
        <span class="pr-pos">–</span>
        <button class="btn ghost" data-a="next" title="Lembar berikutnya (PageDown)">${icon("right")}</button>
      </div>
      <div class="pr-sum muted"></div>
    </div>
    <div class="pr-side">
      <div class="pr-head"><div><h2>Cetak</h2><div class="faint pr-name" title="${esc(s.path)}">${esc(s.name || UI.baseName(s.path))}</div></div>
        <button class="btn ghost" data-a="close" title="Tutup (Esc)">${icon("x")}</button></div>
      <div class="pr-form">
        <div class="pr-row"><label>Printer</label><div><select class="input" data-k="printer"><option>Memuat daftar printer…</option></select>
          <div class="pr-status"></div></div></div>
        ${s.canPrint ? "" : `<div class="callout warn">Pemilik dokumen menandai PDF ini tidak boleh dicetak. Anda akan diminta konfirmasi.</div>`}
        <div class="pr-row"><label>Halaman</label><div>
          ${sel("pageMode", [["all", `Semua (${s.pages})`], ["current", `Halaman ini (${s.page + 1})`], ["range", "Pilih halaman…"]], P.pageMode)}
          <input class="input pr-range hidden" data-k="range" placeholder="mis. 1-3, 5, 8-akhir" value="${esc(P.range)}">
          <div class="pr-sub">${sel("subset", [["all", "Semua yang dipilih"], ["odd", "Ganjil saja"], ["even", "Genap saja"]], P.o.subset)}
            ${chk("reverse", "Urutan terbalik")}</div></div></div>
        <div class="pr-row"><label>Salinan</label><div class="pr-inline"><input class="input pr-num" type="number" min="1" max="999" data-k="copies" value="${P.copies}">
          ${chk("collate", "Susun per set", "1,2,3 · 1,2,3 (bukan 1,1 · 2,2)")}</div></div>
        <div class="pr-row"><label>Orientasi</label><div>${seg("orientation", [["auto", "Otomatis"], ["portrait", "Potret"], ["landscape", "Lanskap"]])}</div></div>
        <div class="pr-row"><label>Kertas</label><div><select class="input" data-k="paper"><option value="0">Ukuran bawaan printer</option></select></div></div>
        <div class="pr-row"><label>Skala</label><div class="pr-inline">${sel("scale", [["fit", "Sesuaikan ke kertas"], ["shrink", "Perkecil bila terlalu besar"], ["actual", "Ukuran asli (100%)"], ["custom", "Kustom"]], P.o.scale)}
          <span class="pr-pct"><input class="input pr-num" type="number" min="5" max="500" data-k="custom_pct" value="${P.o.custom_pct}"> %</span></div></div>
        <div class="pr-row"><label>Per lembar</label><div>
          <div class="pr-inline">${sel("nup", NUPS.map((n) => [n, n === 1 ? "1 halaman" : `${n} halaman`]), P.o.nup)}
          ${sel("order", [["h", "Kiri → kanan, lalu turun"], ["h_rtl", "Kanan → kiri, lalu turun"], ["v", "Atas → bawah, lalu kanan"]], P.o.order)}</div>
          ${chk("border", "Bingkai tiap halaman")}
          ${chk("booklet", "Buklet", "2 halaman per sisi, bolak-balik; lipat di tengah lalu staples")}</div></div>
        <div class="pr-row"><label>Bolak-balik</label><div>
          <select class="input" data-k="duplex"></select>
          <div class="pr-manual">${chk("reverse_backs", "Sisi belakang mulai dari lembar terakhir")}
            ${chk("rotate_backs", "Putar sisi belakang 180°", "Bila hasil uji sisi belakangnya terbalik")}</div></div></div>
        <div class="pr-row"><label>Warna</label><div>${seg("gray", [["false", "Berwarna"], ["true", "Hitam putih"]])}</div></div>
        <details class="pr-more"><summary>Pengaturan lanjutan</summary>
          <div class="pr-row"><label>Kualitas</label><div>${sel("dpi", [[150, "Draf (150 dpi)"], [300, "Normal (300 dpi)"], [600, "Tinggi (600 dpi)"]], P.o.dpi)}</div></div>
          <div class="pr-row" data-row="media"><label>Jenis kertas</label><div><select class="input" data-k="media"></select></div></div>
          <div class="pr-row" data-row="bin"><label>Sumber</label><div><select class="input" data-k="bin"></select></div></div>
          <div class="pr-row"><label>Margin</label><div class="pr-inline"><input class="input pr-num" type="number" min="0" max="60" step="1" data-k="margin_mm" value="${P.o.margin_mm}"> mm
            <span class="faint">tambahan; tepi yang tak bisa dicetak printer selalu dihindari</span></div></div>
          <div class="pr-row" data-row="gap"><label>Jarak</label><div class="pr-inline"><input class="input pr-num" type="number" min="0" max="50" step="1" data-k="gap_mm" value="${P.o.gap_mm}"> mm
            <span class="faint">antar halaman dalam satu lembar</span></div></div>
          ${chk("autorotate", "Putar halaman otomatis bila lebih pas")}
          ${chk("annots", "Cetak komentar dan markup", "Isian formulir selalu ikut tercetak")}
        </details>
      </div>
      <div class="pr-foot">
        <button class="btn" data-a="savepdf" title="Simpan tata letak ini (per lembar, buklet, skala) sebagai PDF baru; teks tetap tajam dan bisa dicari">${icon("save")}Simpan sebagai PDF</button>
        <span class="sp"></span>
        <button class="btn" data-a="close">Batal</button>
        <button class="btn primary" data-a="print" disabled>${icon("printer")}Cetak</button>
      </div>
    </div></div></div>`);
  P.el = el;
  $("#modal-host").appendChild(el);
  el.addEventListener("click", onClick);
  el.addEventListener("change", onChange);
  el.addEventListener("input", onInput);
  document.addEventListener("keydown", onKey, true);
  sync();
}

function onClick(e) {
  const b = e.target.closest("[data-a]");
  if (!b) return;
  const a = b.dataset.a;
  if (a === "close") close();
  else if (a === "prev") go(-1);
  else if (a === "next") go(1);
  else if (a === "print") doPrint();
  else if (a === "savepdf") doSavePdf();
}
function go(d) {
  const n = Math.max(0, Math.min(P.sides - 1, P.side + d));
  if (n !== P.side) { P.side = n; refresh(0); }
}
function onKey(e) {
  if (!P.el || $(".modal-back")) return;
  if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); close(); }
  else if (e.key === "PageDown" || (e.key === "ArrowRight" && !e.target.closest("input,select"))) { e.preventDefault(); e.stopPropagation(); go(1); }
  else if (e.key === "PageUp" || (e.key === "ArrowLeft" && !e.target.closest("input,select"))) { e.preventDefault(); e.stopPropagation(); go(-1); }
  else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "p") { e.preventDefault(); e.stopPropagation(); doPrint(); }
  else e.stopPropagation();          // the reader underneath does not react while printing
}

function num(v, lo, hi, d) {
  const n = Number(v);
  return Number.isFinite(n) ? Math.max(lo, Math.min(hi, n)) : d;
}
function onInput(e) {
  const k = e.target.dataset.k;
  if (k === "range") { P.range = e.target.value; P.side = 0; refresh(); }
  else if (k === "copies") { P.copies = Math.round(num(e.target.value, 1, 999, 1)); sync(); summary(); }
  else if (k === "custom_pct" || k === "margin_mm" || k === "gap_mm") {
    const v = e.target.value === "" ? NaN : Number(e.target.value);
    if (Number.isFinite(v)) { P.o[k] = k === "custom_pct" ? num(v, 5, 500, 100) : num(v, 0, k === "gap_mm" ? 50 : 60, 0); P.side = 0; refresh(); }
  }
}
function onChange(e) {
  const t = e.target;
  if (t.type === "radio" && t.name.startsWith("pr-")) {
    const k = t.name.slice(3);
    P.o[k] = k === "gray" ? t.value === "true" : t.value;
    $$(`[data-seg="${k}"] label`, P.el).forEach((l) => l.classList.toggle("selected", l.querySelector("input").checked));
    P.side = 0; sync(); return refresh();
  }
  const k = t.dataset.k;
  if (!k) return;
  if (k === "printer") return choosePrinter(t.value);
  if (k === "paper") { P.o.paper = Number(t.value) || 0; return loadInfo(P.printer, P.o.paper); }
  if (k === "pageMode") {
    P.pageMode = t.value;
    sync();
    if (P.pageMode === "range") $(".pr-range", P.el).focus();
  } else if (t.type === "checkbox") {
    P.o[k] = t.checked;
    if (k === "booklet" && t.checked) { P.o.duplex = P.info && (P.info.duplex || P.info.to_file) ? "short" : "manual"; }
    if (k === "booklet" && !t.checked) { P.o.duplex = "none"; P.o.nup = 1; }
  } else if (k === "nup" || k === "dpi" || k === "media" || k === "bin") {
    P.o[k] = Number(t.value) || 0;
  } else if (k in P.o) {
    P.o[k] = t.value;
  }
  P.side = 0;
  sync();
  refresh();
}

// enable, hide and fill the controls that depend on others or on the printer
function sync() {
  if (!P.el) return;
  const o = P.o, info = P.info;
  const show = (sel, on) => { const x = $(sel, P.el); if (x) x.classList.toggle("hidden", !on); };
  show(".pr-range", P.pageMode === "range");
  show('[data-row="collate"]', P.copies > 1);
  show(".pr-pct", o.scale === "custom");
  const nupSel = $('[data-k="nup"]', P.el);
  nupSel.value = String(o.booklet ? 2 : o.nup);
  nupSel.disabled = o.booklet;
  show('[data-k="order"]', !o.booklet && o.nup > 1);
  show('[data-row="gap"]', o.booklet || o.nup > 1);
  $$('[data-seg="orientation"] input', P.el).forEach((r) => { r.disabled = o.booklet; });
  $('[data-seg="orientation"]', P.el).classList.toggle("disabled", o.booklet);
  // two-sided printing: what this printer can do
  const hw = !!(info && info.duplex), file = !!(info && info.to_file);
  const dsel = $('[data-k="duplex"]', P.el);
  const choices = [];
  if (file) {                        // a file holds the sides in order: front, back, front...
    choices.push(o.booklet ? ["short", "Depan, belakang berurutan di file"] : ["none", "Satu sisi"]);
  } else {
    if (!o.booklet) choices.push(["none", "Satu sisi"]);
    if (hw && !o.booklet) choices.push(["long", "Otomatis, balik di sisi panjang"]);
    if (hw) choices.push(["short", o.booklet ? "Otomatis (balik di sisi pendek)" : "Otomatis, balik di sisi pendek"]);
    choices.push(["manual", "Manual: balik kertas sendiri"]);
  }
  if (!info) {                     // keep the remembered choice until the printer has answered
    if (!choices.some(([v]) => v === o.duplex)) choices.push([o.duplex, { long: "Otomatis, balik di sisi panjang", short: "Otomatis, balik di sisi pendek" }[o.duplex] || o.duplex]);
  } else if (!choices.some(([v]) => v === o.duplex)) o.duplex = choices.length ? choices[0][0] : "none";
  dsel.innerHTML = choices.map(([v, t]) => `<option value="${v}" ${v === o.duplex ? "selected" : ""}>${esc(t)}</option>`).join("");
  dsel.disabled = !info || choices.length < 2;
  show(".pr-manual", o.duplex === "manual");
  // driver lists
  const fill = (k, list, label) => {
    const row = $(`[data-row="${k}"]`, P.el);
    const items = (list || []).filter((x) => x.name);
    row.classList.toggle("hidden", items.length < 2);
    if (!info) return;
    if (!items.some((x) => x.id === o[k])) o[k] = 0;
    $(`[data-k="${k}"]`, P.el).innerHTML = `<option value="0">${label}</option>` +
      items.map((x) => `<option value="${x.id}" ${x.id === o[k] ? "selected" : ""}>${esc(x.name)}</option>`).join("");
  };
  fill("media", info && info.media, "Bawaan printer");
  fill("bin", info && info.bins, "Otomatis");
  const colour = !info || info.color;
  $$('[data-seg="gray"] input', P.el).forEach((r) => { if (r.value === "false") r.disabled = !colour; });
  if (!colour && !o.gray) { o.gray = true; $$('[data-seg="gray"] label', P.el).forEach((l) => l.classList.toggle("selected", l.querySelector("input").value === "true")); }
  $('[data-a="print"]', P.el).disabled = !P.ok || !info || !info.allowed || P.busy;
}

// ============================================================================ printers
async function loadPrinters() {
  const ps = $('[data-k="printer"]', P.el);
  try {
    const { job } = await UI.interactive("printers", {}, "Daftar printer");
    const r = job.report || {};
    P.printers = r.printers || []; P.def = r.default || ""; P.only = r.only || null;
    if (!P.el) return;
    if (!P.printers.length) {
      ps.innerHTML = `<option value="">Tidak ada printer terpasang</option>`;
      status(`<span class="err">Windows tidak melaporkan printer apa pun. "Simpan sebagai PDF" tetap bisa dipakai.</span>`);
      return refresh();
    }
    const saved = S.settings.print_printer;
    const pick = P.only && P.printers.includes(P.only) ? P.only
      : (saved && P.printers.includes(saved) ? saved : (P.printers.includes(P.def) ? P.def : P.printers[0]));
    ps.innerHTML = P.printers.map((n) => `<option value="${esc(n)}" ${n === pick ? "selected" : ""}>${esc(n)}${n === P.def ? " (bawaan Windows)" : ""}</option>`).join("");
    choosePrinter(pick);
  } catch (e) {
    if (!P.el) return;
    ps.innerHTML = `<option value="">Daftar printer tidak terbaca</option>`;
    status(`<span class="err">${esc(e.message || e)}</span>`);
    refresh();
  }
}

function status(html) { const s = $(".pr-status", P.el); if (s) s.innerHTML = html; }

async function choosePrinter(name) {
  P.printer = name;
  const first = await loadInfo(name, 0, true);
  if (!first || !P.el || P.printer !== name) return;
  // the paper: the one used last on this printer, else the document's own size, else the printer's default
  const papers = first.papers || [];
  let want = papers.some((p) => p.id === P.o.paper) && S.settings.print_printer === name ? P.o.paper : 0;
  if (!want) want = matchPaper(papers) || first.paper || 0;
  P.o.paper = want;
  if (want !== first.paper) await loadInfo(name, want);
  else apply(first);
}

function matchPaper(papers) {
  const sz = (P.src.sizes || [])[P.src.page] || (P.src.sizes || [])[0];
  if (!sz) return 0;
  const w = Math.min(sz[0], sz[1]) / MM, hh = Math.max(sz[0], sz[1]) / MM;
  const hit = papers.find((p) => Math.abs(Math.min(p.w_mm, p.h_mm) - w) <= 3 && Math.abs(Math.max(p.w_mm, p.h_mm) - hh) <= 3);
  return hit ? hit.id : 0;
}

async function loadInfo(name, paper, quiet = false) {
  const key = name + "|" + paper;
  status(`<span class="faint">Membaca kemampuan printer…</span>`);
  P.ok = false; sync();
  try {
    let info = P.cache.get(key);
    if (!info) {
      const { job } = await UI.interactive("printer_info", { printer: name, paper }, "Info printer");
      info = job.report;
      P.cache.set(key, info);
      P.cache.set(name + "|" + info.paper, info);
    }
    if (!P.el || P.printer !== name) return null;
    if (!quiet) apply(info);
    return info;
  } catch (e) {
    if (!P.el) return null;
    P.info = null;
    status(`<span class="err">${esc(e.message || e)}</span>`);
    sync(); refresh();
    return null;
  }
}

function apply(info) {
  P.info = info;
  P.o.paper = info.paper;
  const ps = $('[data-k="paper"]', P.el);
  ps.innerHTML = (info.papers || []).map((p) => `<option value="${p.id}" ${p.id === info.paper ? "selected" : ""}>${esc(p.name)} · ${fmtMM(p.w_mm)} × ${fmtMM(p.h_mm)} mm</option>`).join("")
    || `<option value="0">Ukuran bawaan printer</option>`;
  const notes = [];
  if (!info.allowed) notes.push(`<span class="err">Pencetakan dibatasi ke "${esc(P.only)}" (mode uji).</span>`);
  if (info.to_file) notes.push(`<span class="faint">Printer ini menyimpan ke file; Anda akan diminta lokasi file.</span>`);
  if ((info.state || []).length) notes.push(`<span class="warn">Status printer: ${esc(info.state.join(", "))}. Pekerjaan cetak akan menunggu di antrean sampai printer siap.</span>`);
  if (info.jobs) notes.push(`<span class="faint">${info.jobs} pekerjaan di antrean.</span>`);
  status(notes.join("<br>"));
  sync();
  refresh(0);
}
const fmtMM = (v) => (Math.round(v * 10) / 10).toString().replace(".", ",");

// ============================================================================ preview
function geometry() {
  if (P.info && P.info.geometry) return P.info.geometry;
  return A4;
}
function pyOpts() {
  const o = {};
  for (const k of Object.keys(DEF)) o[k] = P.o[k];
  if (o.booklet) o.nup = 2;
  o.pages = P.pageMode === "all" ? "" : P.pageMode === "current" ? String(P.src.page + 1) : P.range.trim();
  o.copies = P.copies;
  return o;
}

function refresh(delay = 150) {
  clearTimeout(P.timer);
  P.timer = setTimeout(draw, delay);
}
async function draw() {
  if (!P.el || !P.doc) return;
  if (P.pageMode === "range" && !P.range.trim()) {
    P.ok = false; sync();
    return message("Tulis halaman yang akan dicetak, misalnya 1-3, 5");
  }
  const seq = ++P.seq;
  const stage = $(".pr-stage", P.el);
  const width = Math.round(Math.min(1600, (stage.clientWidth - 40) * (window.devicePixelRatio || 1)));
  const res = await call("view_call", P.doc, "sheet", { geometry: geometry(), options: pyOpts(), side: P.side, width: Math.max(200, width) });
  if (!P.el || seq !== P.seq) return;
  if (!res.ok) { P.ok = false; sync(); return message(res.message || "Pratinjau gagal"); }
  P.ok = true;
  P.sides = res.sides; P.side = res.side; P.last = res;
  const img = $(".pr-sheet", P.el);
  img.src = res.data;
  img.style.aspectRatio = `${res.w} / ${res.h}`;
  img.classList.remove("hidden");
  $(".pr-msg", P.el).classList.add("hidden");
  const label = res.sheets !== res.sides ? `Lembar ${res.sheet + 1} · ${res.back ? "belakang" : "depan"}` : `Lembar ${res.sheet + 1}`;
  $(".pr-pos", P.el).textContent = `${label} (${res.side + 1} dari ${res.sides} sisi)`;
  $('[data-a="prev"]', P.el).disabled = res.side <= 0;
  $('[data-a="next"]', P.el).disabled = res.side >= res.sides - 1;
  summary();
  sync();
}
function message(text) {
  $(".pr-sheet", P.el).classList.add("hidden");
  const m = $(".pr-msg", P.el);
  m.textContent = text; m.classList.remove("hidden");
  $(".pr-pos", P.el).textContent = "–";
  $(".pr-sum", P.el).textContent = "";
}
function summary() {
  const r = P.last;
  if (!r || !P.el) return;
  const parts = [`${r.selected} halaman`, `${r.sheets} lembar kertas${r.sheets !== r.sides ? " bolak-balik" : ""}`];
  if (P.copies > 1) parts.push(`× ${P.copies} salinan = ${r.sheets * P.copies} lembar`);
  const paper = P.info && (P.info.papers || []).find((p) => p.id === P.info.paper);
  if (paper) parts.push(`${paper.name}, ${r.orientation === "landscape" ? "lanskap" : "potret"}`);
  if (r.pages.length) parts.push(`halaman di sisi ini: ${r.pages.join(", ")}`);
  $(".pr-sum", P.el).textContent = parts.join(" · ");
}

// ============================================================================ print / save
function busyOverlay(title) {
  const ov = h(`<div class="pr-busy"><div class="box"><div class="t">${esc(title)}</div><div class="progress"><div style="width:0%"></div></div>
    <div class="muted m"></div><div class="actions"><button class="btn" data-x="cancel">Batalkan</button></div></div></div>`);
  $(".pr", P.el).appendChild(ov);
  return ov;
}
async function runJob(op, params, title, label) {
  P.busy = true; sync();
  const ov = busyOverlay(label);
  let id = null;
  ov.addEventListener("click", (e) => { if (e.target.closest("[data-x=cancel]") && id) { call("cancel", id); $(".m", ov).textContent = "Membatalkan…"; } });
  try {
    id = await UI.submit(op, params, title, "print");
    const tick = setInterval(() => {
      const j = S.jobs.get(id);
      if (!j) return;
      $(".progress > div", ov).style.width = Math.round((j.progress || 0) * 100) + "%";
      $(".m", ov).textContent = j.message || "";
    }, 200);
    const job = await UI.waitJob(id);
    clearInterval(tick);
    return job;
  } finally {
    ov.remove();
    P.busy = false; sync();
  }
}
async function allowRestricted() {
  if (P.src.canPrint) return true;
  return !!(await modal({ title: "Dokumen ditandai tidak boleh dicetak", danger: true, okText: "Tetap lanjutkan",
    body: `<p class="muted">Pemilik PDF ini membatasi pencetakan. Lanjutkan hanya bila Anda berhak mencetak dokumen ini.</p>` }));
}
function stemOf(p) { return UI.baseName(p).replace(/\.pdf$/i, ""); }
function folderOf(p) { const i = Math.max(p.lastIndexOf("\\"), p.lastIndexOf("/")); return i > 0 ? p.slice(0, i) : ""; }

async function doPrint(sidePass) {
  if (!P.el || P.busy || !P.ok || !P.info) return;
  if (!P.info.allowed) return toast(`Pencetakan dibatasi ke "${P.only}"`, "err");
  const pass = sidePass || (P.o.duplex === "manual" ? "front" : "all");
  let output = null;
  if (pass !== "back") {
    if (!(await allowRestricted())) return;
    P.allow = !P.src.canPrint;
  }
  if (P.info.to_file) {
    output = await call("pick_save", stemOf(P.src.path) + " (cetak).pdf", folderOf(P.src.path));
    if (!output) return;
  }
  const params = { src: P.src.path, printer: P.printer, options: pyOpts(), side_pass: pass, allow_restricted: !!P.allow };
  if (P.src.password) params.password = P.src.password;
  if (output) params.output = output;
  remember();
  const label = pass === "back" ? "Mencetak sisi belakang…" : pass === "front" ? "Mencetak sisi depan…" : "Mengirim ke printer…";
  const job = await runJob("print_pdf", params, `Cetak: ${UI.baseName(P.src.path)} → ${P.printer}`, label);
  if (job.status === "cancelled") return toast("Pencetakan dibatalkan. Halaman yang belum terkirim tidak dicetak.");
  if (job.status !== "done") {
    return modal({ title: "Gagal mencetak", okText: "OK", cancelText: "Tutup",
      body: `<div class="callout err">${esc((job.error && job.error.message) || job.message || "Gagal")}</div>` });
  }
  const r = job.report || {};
  if (pass === "front" && r.backs_pending > 0) return manualBacks(r);
  finished(r);
}

async function manualBacks(r) {
  const o = P.o;
  const fronts = r.sides_sent;
  const extra = fronts > r.backs_pending && !o.reverse_backs ? `<li>Lembar terakhir tidak punya sisi belakang; biarkan saja di bawah tumpukan.</li>` : "";
  const ok = await modal({ title: "Sisi depan selesai: balik kertasnya", okText: "Cetak sisi belakang", cancelText: "Nanti saja",
    body: `<ol class="pr-steps">
      <li>Tunggu sampai ${fronts} lembar selesai keluar dari printer.</li>
      <li>Ambil tumpukannya tanpa mengubah urutan, balik, lalu masukkan lagi ke baki kertas.
        Sisi yang sudah tercetak menghadap ke arah yang sama seperti kertas kosong ${o.reverse_backs ? "<b>terakhir</b> dicetak" : "biasanya"} dimasukkan.</li>
      ${extra}
      <li>Tekan <b>Cetak sisi belakang</b> (${r.backs_pending} sisi).</li></ol>
      <p class="hint muted">Belum tahu arah memasukkan kertas di printer ini? Uji dulu dengan dokumen 2 lembar. Bila sisi belakang terbalik,
      centang "Putar sisi belakang 180°"; bila urutannya terbalik, centang "Sisi belakang mulai dari lembar terakhir".</p>` });
  if (ok) return doPrint("back");
  toast("Sisi belakang belum dicetak. Buka Cetak lagi dan pilih bolak-balik manual bila ingin mengulang.");
}

function finished(r) {
  const out = r.output;
  close();
  if (!out) {
    const by = r.copies > 1 ? (r.copies_by === "driver" ? ` · ${r.copies} salinan (dibuat printer)` : ` · ${r.copies} salinan`) : "";
    toast(`Terkirim ke ${r.printer}: ${r.sides_sent} sisi, ${r.sheets} lembar${by}.`);
    return;
  }
  resultModal("File PDF dari printer tersimpan", out, `${r.sides_sent} halaman · ${UI.fmtBytes(r.size_out || 0)} · ${r.dpi} dpi. Printer PDF menyimpan halaman sebagai gambar.`, r);
}

function resultModal(title, out, line, r) {
  const warn = (r.warnings || []).map((w) => `<div class="callout warn">${esc(w)}</div>`).join("");
  const m = h(`<div class="modal-back"><div class="modal" role="dialog" aria-modal="true" style="width:min(640px,94vw)">
    <h3>${esc(title)}</h3>
    <div class="mbody"><p><b>${esc(UI.baseName(out))}</b><br><span class="faint mono" style="font-size:12px;word-break:break-all">${esc(out)}</span></p>
      <p class="muted">${esc(line)} File asli tidak diubah.</p>${warn}${r.gates && r.gates.length ? UI.gatesHTML(r.gates) : ""}</div>
    <div class="actions"><button class="btn" data-a="ok">Tutup</button><button class="btn" data-a="reveal">${icon("folder")}Tampilkan di folder</button>
      <button class="btn primary" data-a="open">${icon("book")}Buka hasil</button></div></div></div>`);
  $("#modal-host").appendChild(m);
  m.addEventListener("click", (e) => {
    const b = e.target.closest("[data-a]");
    if (!b && e.target !== m) return;
    const a = b ? b.dataset.a : "ok";
    if (a === "reveal") return call("reveal", out);
    m.remove();
    if (a === "open") { UI.show("reader"); UI.reader.open(out); }
  });
}

async function doSavePdf() {
  if (!P.el || P.busy || !P.ok) return;
  if (!(await allowRestricted())) return;
  const paper = P.info && (P.info.papers || []).find((p) => p.id === P.info.paper);
  const geo = geometry().portrait || geometry();
  const params = { src: P.src.path, options: pyOpts(), allow_restricted: !P.src.canPrint, out_dir: "",
    paper_mm: paper ? [paper.w_mm, paper.h_mm] : [geo.w / MM, geo.h / MM] };
  if (P.src.password) params.password = P.src.password;
  remember();
  const job = await runJob("impose_pdf", params, `Tata letak cetak: ${UI.baseName(P.src.path)}`, "Menyusun dan memverifikasi PDF…");
  if (job.status === "cancelled") return toast("Dibatalkan");
  if (job.status !== "done") {
    return modal({ title: "Gagal menyimpan", okText: "OK", cancelText: "Tutup",
      body: `<div class="callout err">${esc((job.error && job.error.message) || job.message || "Gagal")}</div><p class="muted">File asli tidak berubah.</p>` });
  }
  const r = job.report || {};
  close();
  resultModal("PDF tata letak cetak tersimpan", r.output,
    `${r.sides} halaman (${r.pages} halaman asli, ${r.grid[0] * r.grid[1]} per sisi) · ${UI.fmtBytes(r.size_out || 0)}. Teks tetap vektor: tajam dan bisa dicari. Tanpa tepi printer: margin mengikuti pengaturan.`, r);
}

// ============================================================================ the "Cetak PDF" tool
function renderTool(main, t) {
  main.innerHTML = `<div class="view-head"><h1>${esc(t.title)}</h1><p>${esc(t.desc || "")}</p></div>
    <div class="view-body single"><div class="dropzone" id="pr-drop">${icon("printer")}<div class="dz-title">Pilih PDF yang akan dicetak</div>
    <div class="dz-sub">atau seret file PDF ke sini</div></div></div>`;
  $("#pr-drop").addEventListener("click", async () => {
    const files = await call("pick_files", "pdf", false);
    if (files && files[0]) openPrint({ path: files[0], name: UI.baseName(files[0]) });
  });
}

UI.openPrint = openPrint;
UI.views.print = renderTool;
UI.drops.print = (pdf) => { if (pdf) openPrint({ path: pdf, name: UI.baseName(pdf) }); };
UI.print = { state: P, open: openPrint, close, refresh: draw, pyOpts };
})();
