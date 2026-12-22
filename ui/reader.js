/* PDF Manager - reader. Pages are rendered by PDFium in a separate process (pdfm/render.py) and
   shown as images; an invisible text layer on top makes text selectable and searchable. */
(() => {
"use strict";
const { $, $$, esc, h, icon, call, toast, modal, askPassword, S } = window.UI;
const UI = window.UI;

const PT = 96 / 72;                 // CSS px per PDF point at 100 %
const PAD = 18;                     // .rd-pages padding
const KEEP = 6;                     // rendered pages kept around the visible ones
const ZOOMS = [25, 33, 50, 67, 75, 90, 100, 110, 125, 150, 175, 200, 250, 300, 400];
const PAPERS = [
  { id: "normal", label: "Normal", bg: "#ffffff", fg: "#1b1b1b" },
  { id: "sepia", label: "Sepia", bg: "#f3e9d2", fg: "#3b2c1c" },
  { id: "night", label: "Malam", bg: "#141414", fg: "#ebebeb" },
  { id: "dim", label: "Redup", bg: "#2e2f31", fg: "#c9c9c9" },
];

const R = {
  doc: null, path: "", name: "", info: null, password: null,
  fit: "width", zoom: 100, scale: 1, layout: "single", rot: 0,
  cur: 0, imgs: new Map(), text: new Map(), links: new Map(), thumbs: new Map(),
  visible: new Set(), inflight: 0, thumbBusy: false, wantThumbs: new Set(),
  tops: [], marks: [], search: null, searchToken: 0,
  side: "thumbs", sideOpen: true, focus: false, full: false,
  ruler: false, auto: false, autoRaf: 0, readMs: 0, lastAct: Date.now(), breakShown: false,
  els: {}, obs: null, thumbObs: null, saveTimer: 0, gen: 0,
  hooks: { build: [], render: [], key: [], open: [], leave: [], bar: [] },   // used by ui/editor.js
};
const hook = (name, ...a) => { for (const f of R.hooks[name]) { const r = f(...a); if (r === true) return true; } return false; };
const pref = (k) => S.settings["reader_" + k];
const setPref = (k, v) => UI.saveSettings({ ["reader_" + k]: v });

// ============================================================================ view
function teardown() {            // listeners and observers of the previous DOM
  window.removeEventListener("resize", onResize);
  if (R.obs) R.obs.disconnect();
  if (R.thumbObs) R.thumbObs.disconnect();
  R.obs = R.thumbObs = null;
}

function renderReader(main) {
  teardown();
  main.innerHTML = "";
  if (!R.doc) return renderHome(main);
  if (S.view === "editor" && R.rot) {             // edits are placed on the unrotated page
    R.rot = 0; R.text = new Map(); R.links = new Map(); R.thumbs = new Map(); R.gen++;
  }
  main.insertAdjacentHTML("beforeend", `<div class="rd" id="rd">
    <div class="rd-bar" id="rd-bar">
      <button class="btn ghost" data-a="side" title="Panel samping (S)">${icon("panel")}</button>
      <button class="btn ghost" data-a="open" title="Buka PDF lain (Ctrl+O)">${icon("folder")}</button>
      <span class="rd-title" id="rd-title"></span>
      <span class="sep"></span>
      <div class="rd-pg">
        <button class="btn ghost" data-a="prev" title="Halaman sebelumnya (←)">${icon("left")}</button>
        <input class="input" id="rd-pgin" aria-label="Nomor halaman">
        <span class="muted" id="rd-pgof"></span>
        <button class="btn ghost" data-a="next" title="Halaman berikutnya (→)">${icon("right")}</button>
      </div>
      <span class="sep"></span>
      <button class="btn ghost" data-a="zout" title="Perkecil (Ctrl −)">${icon("zout")}</button>
      <select class="input rd-zoom" id="rd-zoom" aria-label="Zoom"></select>
      <button class="btn ghost" data-a="zin" title="Perbesar (Ctrl +)">${icon("zin")}</button>
      <button class="btn ghost" data-a="layout" title="Satu / dua halaman">${icon("single")}</button>
      <button class="btn ghost" data-a="rot" title="Putar tampilan (file tidak berubah)">${icon("rotate")}</button>
      <span class="spacer"></span>
      <div class="rd-find" id="rd-find">
        ${icon("search")}<input id="rd-q" placeholder="Cari di dokumen (Ctrl+F)" aria-label="Cari">
        <span class="cnt" id="rd-cnt"></span>
        <button class="btn ghost" data-a="fprev" title="Sebelumnya (Shift+Enter)">${icon("up")}</button>
        <button class="btn ghost" data-a="fnext" title="Berikutnya (Enter)">${icon("down")}</button>
      </div>
      <span class="sep"></span>
      <button class="btn ghost" data-a="mark" title="Tandai halaman ini (B)">${icon("bookmark")}</button>
      <button class="btn ghost" data-a="comfort" title="Kenyamanan membaca: tema kertas, kecerahan, cahaya hangat">${icon("eye")}</button>
      <button class="btn ghost" data-a="focus" title="Mode fokus (F) · Layar penuh (F11)">${icon("focus")}</button>
      <span class="sep"></span>
      <button class="btn ghost" data-a="edit" title="Edit PDF ini">${icon("edit")}</button>
      <button class="btn ghost" data-a="print" title="Cetak (Ctrl+P)">${icon("printer")}</button>
    </div>
    <div class="rd-body">
      <aside class="rd-side" id="rd-side">
        <div class="rd-tabs" id="rd-tabs">
          <button data-tab="thumbs">Halaman</button><button data-tab="toc">Daftar isi</button>
          <button data-tab="marks">Penanda</button><button data-tab="hits">Hasil cari</button>
        </div>
        <div class="rd-pane" id="rd-pane"></div>
      </aside>
      <div class="rd-main" id="rd-main">
        <div class="rd-scroll" id="rd-scroll" tabindex="0">
          <div class="rd-pages" id="rd-pages"></div>
        </div>
        <div class="rd-progress" id="rd-progress"></div>
        <div class="rd-warm" id="rd-warm"></div>
        <div class="rd-ruler" id="rd-ruler"></div>
        <div class="rd-status" id="rd-status"></div>
      </div>
    </div>
  </div>`);
  const rd = $("#rd");
  R.els = { rd, bar: $("#rd-bar"), scroll: $("#rd-scroll"), pages: $("#rd-pages"), side: $("#rd-side"), pane: $("#rd-pane"),
    pgin: $("#rd-pgin"), pgof: $("#rd-pgof"), zoom: $("#rd-zoom"), q: $("#rd-q"), cnt: $("#rd-cnt"), find: $("#rd-find"),
    warm: $("#rd-warm"), ruler: $("#rd-ruler"), status: $("#rd-status"), progress: $("#rd-progress"), main: $("#rd-main") };
  hook("bar");                                    // the editor adds its toolbars before the first layout
  $("#rd-title").textContent = (R.info.meta && R.info.meta.Title) || R.name;
  $("#rd-title").title = R.path;
  R.els.bar.addEventListener("click", onBar);
  R.els.zoom.addEventListener("change", () => {
    const v = R.els.zoom.value;
    if (v === "width" || v === "page") setFit(v); else setZoom(Number(v));
  });
  R.els.pgin.addEventListener("keydown", (e) => {
    if (e.key === "Enter") { goto(pageFromInput(R.els.pgin.value)); R.els.scroll.focus(); }
  });
  R.els.pgin.addEventListener("focus", () => R.els.pgin.select());
  R.els.q.addEventListener("keydown", (e) => {
    if (e.key === "Enter") { e.preventDefault(); findGo(e.shiftKey ? -1 : 1); }
    if (e.key === "Escape") { R.els.q.value = ""; clearSearch(); R.els.scroll.focus(); }
  });
  $("#rd-tabs").addEventListener("click", (e) => { const b = e.target.closest("[data-tab]"); if (b) setSide(b.dataset.tab); });
  const sc = R.els.scroll;
  sc.addEventListener("scroll", onScroll, { passive: true });
  sc.addEventListener("wheel", onWheel, { passive: false });
  sc.addEventListener("mousemove", (e) => { activity(); if (R.ruler) placeRuler(e.clientY); peekBar(e.clientY); });
  sc.addEventListener("click", onPageClick);
  sc.addEventListener("dblclick", (e) => { if (e.target === sc || e.target === R.els.pages) setFit(R.fit === "width" ? "page" : "width"); });
  window.addEventListener("resize", onResize);
  rd.addEventListener("mouseleave", () => R.els.bar.classList.remove("peek"));
  applyComfort();
  setSide(R.side, true);
  R.els.side.classList.toggle("hidden", !R.sideOpen);
  if (R.focus) setFocus(true);
  fillZoom();
  build();
  goto(R.cur, R.restoreOffset || 0, true);
  R.restoreOffset = 0;
  sc.focus({ preventScroll: true });
}

function renderHome(main) {
  const ed = S.view === "editor";
  const head = ed ? `<div class="view-head"><h1>Edit PDF</h1>
    <p>Tambahkan teks, ubah teks yang ada, bubuhkan tanda tangan atau gambar, sorot, coret, beri tanda centang, dan tempel catatan. Hasilnya disimpan sebagai file PDF baru; file asli tidak pernah diubah.</p></div>`
    : `<div class="view-head"><h1>Baca PDF</h1>
    <p>Tampilan nyaman untuk membaca lama: tema kertas sepia, malam, dan redup; cahaya hangat; penggaris baca; gulir otomatis; mode fokus; dan pengingat istirahat mata. Posisi terakhir tiap dokumen diingat.</p></div>`;
  main.insertAdjacentHTML("beforeend", `${head}
    <div class="rd-home"><div class="hero">${icon(ed ? "edit" : "book", "ic")}<h2>${ed ? "Pilih PDF yang akan diedit" : "Buka dokumen PDF"}</h2>
      <p>Pilih file, atau seret file PDF ke jendela ini.</p>
      <button class="btn primary big" id="rd-open">${icon("folder")}Pilih PDF…</button></div>
      <div class="rd-recent" id="rd-recent"></div></div>`);
  $("#rd-open").addEventListener("click", pickAndOpen);
  loadRecent();
}

async function loadRecent() {
  const box = $("#rd-recent");
  if (!box) return;
  let list = [];
  try { list = await call("view_recent", 15); } catch (e) { return; }
  if (!list.length) { box.innerHTML = ""; return; }
  box.innerHTML = `<h3><span>Terakhir dibaca</span><button class="btn ghost small" id="rd-forget">Hapus riwayat baca</button></h3>` +
    list.map((r) => {
      const prog = r.pages ? Math.min(1, ((r.page || 0) + 1) / r.pages) : 0;
      return `<div class="item ${r.exists ? "" : "gone"}" data-path="${esc(r.path)}" title="${esc(r.path)}">${icon("pdf")}
        <div class="grow"><div class="n">${esc(r.name)}</div><div class="p">${esc(r.path)}</div></div>
        <span class="faint" style="font-size:12px;white-space:nowrap">${r.exists ? (r.pages ? `hal ${(r.page || 0) + 1} dari ${r.pages}` : "") : "file tidak ada"}${r.marks ? ` · ${r.marks} penanda` : ""}</span>
        <span class="bar"><i style="width:${Math.round(prog * 100)}%"></i></span>
        ${r.exists ? "" : `<button class="btn ghost small" data-forget="${esc(r.path)}">Hapus</button>`}</div>`;
    }).join("");
  box.onclick = async (e) => {
    const f = e.target.closest("[data-forget]");
    if (f) { await call("view_forget", f.dataset.forget); return loadRecent(); }
    if (e.target.closest("#rd-forget")) {
      const ok = await modal({ title: "Hapus riwayat baca?", body: `<p class="muted">Daftar dokumen terakhir, posisi baca, dan penanda halaman di semua dokumen akan dihapus dari komputer ini. File PDF tidak berubah.</p>`, okText: "Hapus", danger: true });
      if (ok) { await call("view_forget", null); loadRecent(); }
      return;
    }
    const it = e.target.closest(".item:not(.gone)");
    if (it) openDoc(it.dataset.path);
  };
}

async function pickAndOpen() {
  const files = await call("pick_files", "pdf", false);
  if (files && files[0]) openDoc(files[0]);
}

// ============================================================================ open / close
async function openDoc(path, password) {
  if (UI.editorGuard && !(await UI.editorGuard(path))) return;   // unsaved edits of another file: ask first
  let pw = password || null;
  for (let attempt = 0; attempt < 4; attempt++) {
    const res = await call("view_open", path, pw);
    if (res.ok) return adopt(res, pw);
    if (res.code === "password") {
      pw = await askPassword(UI.baseName(path));
      if (!pw) return;
      continue;
    }
    return toast(res.message || "Gagal membuka PDF", "err");
  }
  toast("Password salah", "err");
}

function adopt(res, pw) {
  if (R.doc) { saveNow(); call("view_close", R.doc); }
  hook("open", res);
  stopAuto();
  const st = res.state || {};
  Object.assign(R, {
    doc: res.doc, path: res.path, name: res.name, info: res, password: pw,
    imgs: new Map(), text: new Map(), links: new Map(), thumbs: new Map(), visible: new Set(), wantThumbs: new Set(),
    marks: Array.isArray(st.bookmarks) ? st.bookmarks : [], search: null, cur: 0, readMs: 0, gen: R.gen + 1,
  });
  R.searchToken++;
  R.fit = st.fit || pref("fit") || "width";
  R.zoom = st.zoom || pref("zoom") || 100;
  R.layout = st.layout || pref("layout") || "single";
  R.rot = st.rot || 0;
  R.cur = Math.min(Math.max(0, st.page || 0), res.pages - 1);
  R.restoreOffset = st.offset || 0;
  if (!res.outline.length && R.side === "toc") R.side = "thumbs";
  if (UI.S.view !== "reader" && UI.S.view !== "editor") UI.show("reader"); else renderReader($("#main"));
  if (st.page) status(`Melanjutkan dari halaman ${label(R.cur)}`);
  saveSoon();
}

function closeView() {
  hook("leave", "view");
  saveNow();
  stopAuto();
  if (R.focus) setFocus(false);
  teardown();
}

// ============================================================================ layout
function dims(i) {
  const [w, h] = R.info.sizes[i];
  return R.rot % 2 ? [h, w] : [w, h];
}

function fitScale(kind) {
  const sc = R.els.scroll;
  const availW = Math.max(100, sc.clientWidth - 2 * PAD - 2);
  const availH = Math.max(100, sc.clientHeight - 2 * PAD);
  const gap = pref("gap") ?? 12;
  const [w, hh] = dims(R.cur);
  let wide = w;
  if (R.layout !== "single") {
    const mate = partner(R.cur);
    wide = w + gap / PT + (mate >= 0 ? dims(mate)[0] : w);
  }
  const sw = availW / (wide * PT);
  return kind === "page" ? Math.min(sw, availH / (hh * PT)) : sw;
}

function partner(i) {           // the other page on the same row in two-page layouts
  if (R.layout === "single") return -1;
  const first = R.layout === "cover" ? (i === 0 ? -1 : (i % 2 ? i + 1 : i - 1)) : (i % 2 ? i - 1 : i + 1);
  return first >= 0 && first < R.info.pages ? first : -1;
}

function rows() {
  const n = R.info.pages, out = [];
  if (R.layout === "single") { for (let i = 0; i < n; i++) out.push([i]); return out; }
  let i = 0;
  if (R.layout === "cover") { out.push([0]); i = 1; }
  for (; i < n; i += 2) out.push(i + 1 < n ? [i, i + 1] : [i]);
  return out;
}

function build() {
  const box = R.els.pages;
  if (R.obs) R.obs.disconnect();
  R.scale = R.fit === "custom" ? R.zoom / 100 : fitScale(R.fit);
  R.zoom = Math.round(R.scale * 100);
  box.style.setProperty("--rd-gap", (pref("gap") ?? 12) + "px");
  const html = [];
  for (const row of rows()) {
    const inner = row.map((i) => {
      const [w, hh] = dims(i);
      const W = Math.round(w * PT * R.scale), H = Math.round(hh * PT * R.scale);
      return `<div class="rd-page" data-i="${i}" style="width:${W}px;height:${H}px;--ph:${H}px"><div class="ph">${esc(label(i))}</div></div>`;
    }).join("");
    html.push(row.length > 1 || R.layout !== "single" ? `<div class="rd-row">${inner}</div>` : inner);
  }
  box.innerHTML = html.join("");
  R.pageEls = $$(".rd-page", box);
  R.obs = new IntersectionObserver(onVisible, { root: R.els.scroll, rootMargin: "60% 0px 60% 0px" });
  R.pageEls.forEach((el) => R.obs.observe(el));
  measure();
  for (const [i, im] of [...R.imgs]) { if (!im.data) R.imgs.delete(i); else if (im.rot === R.rot) attachImg(i); }
  for (const i of R.text.keys()) attachText(i);
  for (const i of R.links.keys()) attachLinks(i);
  if (R.search) for (const p of new Set(R.search.hits.map((x) => x.page))) attachHits(p);
  R.els.zoom.value = R.fit === "custom" ? String(R.zoom) : R.fit;
  if (!ZOOMS.includes(R.zoom) && R.fit === "custom") fillZoom();
  hook("build");
  const lb = $('[data-a="layout"]', R.els.bar);
  if (lb) { lb.innerHTML = icon(R.layout === "single" ? "single" : "spread"); lb.title = { single: "Satu halaman per baris", double: "Dua halaman", cover: "Dua halaman, sampul sendiri" }[R.layout] + " (klik untuk ganti)"; }
}

function measure() {   // page tops in scroll coordinates (offsetParent is the positioned .rd-scroll)
  R.tops = R.pageEls.map((el) => el.offsetTop);
}

function pageTop(i) { return R.tops[i] ?? 0; }

function relayout(anchorPage = R.cur, anchorFrac = null) {
  const sc = R.els.scroll;
  const el = R.pageEls[anchorPage];
  const frac = anchorFrac ?? (el ? (sc.scrollTop - pageTop(anchorPage)) / el.offsetHeight : 0);
  build();
  const ne = R.pageEls[anchorPage];
  if (ne) sc.scrollTop = pageTop(anchorPage) + frac * ne.offsetHeight;
  schedule();
}

function fillZoom() {
  const z = R.els.zoom;
  const list = ZOOMS.includes(R.zoom) ? ZOOMS : [...ZOOMS, R.zoom].sort((a, b) => a - b);
  z.innerHTML = `<option value="width">Lebar halaman</option><option value="page">Satu halaman penuh</option>` +
    list.map((v) => `<option value="${v}">${v}%</option>`).join("");
  z.value = R.fit === "custom" ? String(R.zoom) : R.fit;
}

function setFit(kind) { R.fit = kind; relayout(); fillZoom(); setPref("fit", kind); saveSoon(); }
function setZoom(pct, anchor) {
  pct = Math.max(10, Math.min(800, Math.round(pct)));
  const sc = R.els.scroll;
  if (anchor) {                                        // keep the point under the cursor in place
    const before = sc.scrollTop + anchor.y, ratio = pct / R.zoom, beforeX = sc.scrollLeft + anchor.x;
    R.fit = "custom"; R.zoom = pct; build();
    sc.scrollTop = before * ratio - anchor.y; sc.scrollLeft = beforeX * ratio - anchor.x;
    schedule();
  } else { R.fit = "custom"; R.zoom = pct; relayout(); }
  fillZoom(); setPref("fit", "custom"); setPref("zoom", pct); saveSoon();
  status(pct + "%");
}
function zoomStep(dir) {
  const z = R.zoom;
  const next = dir > 0 ? ZOOMS.find((v) => v > z + 0.5) : [...ZOOMS].reverse().find((v) => v < z - 0.5);
  setZoom(next || (dir > 0 ? 800 : 10));
}

let resizeTimer = 0;
function onResize() {
  clearTimeout(resizeTimer);
  resizeTimer = setTimeout(() => { if (R.els.scroll && document.body.contains(R.els.scroll) && R.fit !== "custom") relayout(); }, 120);
}

// ============================================================================ rendering
function onVisible(entries) {
  for (const e of entries) {
    const i = Number(e.target.dataset.i);
    if (e.isIntersecting) R.visible.add(i); else R.visible.delete(i);
  }
  schedule();
}

function targetWidth(i) {
  const el = R.pageEls[i];
  return Math.min(4000, Math.ceil((el ? el.offsetWidth : 600) * (window.devicePixelRatio || 1) / 32) * 32);
}

function needs(i) {
  const im = R.imgs.get(i);
  return !im || im.rot !== R.rot || im.w < 0.92 * targetWidth(i);
}

function wanted() {
  const vis = [...R.visible].sort((a, b) => Math.abs(a - R.cur) - Math.abs(b - R.cur));
  const list = vis.filter((i) => needs(i) && !R.loading?.has(i));
  if (list.length) return list[0];
  const last = vis.length ? Math.max(...vis) : R.cur;
  for (const i of [last + 1, last + 2]) if (i < R.info.pages && needs(i) && !R.loading?.has(i)) return i;
  return -1;
}

function schedule() {
  if (!R.doc || !R.pageEls) return;
  R.loading = R.loading || new Set();
  while (R.inflight < 2) {
    const i = wanted();
    if (i < 0) break;
    R.inflight++; R.loading.add(i);
    renderPage(i).finally(() => { R.inflight--; R.loading.delete(i); schedule(); });
  }
  if (!R.inflight) pumpThumbs();
  trim();
}

async function renderPage(i) {
  const gen = R.gen, rot = R.rot, width = targetWidth(i);
  const res = await call("view_call", R.doc, "render", { page: i, width, rot });
  if (gen !== R.gen) return;
  const el = R.pageEls[i];
  if (!res.ok) {
    if (el) { el.querySelector(".ph")?.remove(); el.insertAdjacentHTML("beforeend", `<div class="err"><div>Halaman ${i + 1} tidak bisa ditampilkan.<br><span class="faint">${esc(res.message)}</span><br><button class="btn small" data-retry="${i}" style="margin-top:8px">Coba lagi</button></div></div>`); }
    R.imgs.set(i, { w: 1e9, rot, data: "" });      // do not loop on a broken page
    return;
  }
  R.imgs.set(i, { w: res.w, rot, data: res.data });
  attachImg(i);
  if (!R.text.has(i)) loadText(i);
  if (!R.links.has(i)) loadLinks(i);
}

function attachImg(i) {
  const el = R.pageEls[i], im = R.imgs.get(i);
  if (!el || !im || !im.data) return;
  let img = el.querySelector("img");
  if (!img) { img = document.createElement("img"); img.alt = ""; img.decoding = "async"; el.prepend(img); }
  img.src = im.data;
  el.querySelector(".ph")?.remove();
  el.querySelector(".err")?.remove();
}

function trim() {             // keep memory flat in long documents
  if (!R.visible.size) return;
  const lo = Math.min(...R.visible) - KEEP, hi = Math.max(...R.visible) + KEEP;
  for (const i of [...R.imgs.keys()]) {
    if (i < lo || i > hi) {
      R.imgs.delete(i);
      const el = R.pageEls[i];
      if (el) { el.querySelector("img")?.remove(); if (!el.querySelector(".ph")) el.insertAdjacentHTML("afterbegin", `<div class="ph">${esc(label(i))}</div>`); }
    }
  }
}

// ---------------------------------------------------------------- text layer
const measureCtx = document.createElement("canvas").getContext("2d");
async function loadText(i) {
  const gen = R.gen, rot = R.rot;
  R.text.set(i, null);
  const res = await call("view_call", R.doc, "text", { page: i, rot });
  if (gen !== R.gen || rot !== R.rot) return;
  R.text.set(i, res.ok ? res.runs : []);
  attachText(i);
}

function attachText(i) {
  const el = R.pageEls[i], runs = R.text.get(i);
  if (!el || !runs || !runs.length) return;
  el.querySelector(".rd-text")?.remove();
  const [w, hh] = dims(i);
  const aspect = w / hh;
  measureCtx.font = "100px Arial";
  const parts = [];
  for (const [x, y, rw, rh, ang, t, nl] of runs) {
    if (rh <= 0) continue;
    const nat = measureCtx.measureText(t).width || 1;
    const sx = (rw / rh) * aspect * 100 / nat;
    const tf = (ang ? `rotate(${ang}deg) ` : "") + `scaleX(${sx.toFixed(4)})`;
    parts.push(`<span style="left:${(x * 100).toFixed(3)}%;top:${(y * 100).toFixed(3)}%;font-size:calc(var(--ph) * ${rh.toFixed(5)});transform:${tf}">${esc(t)}${nl ? "\n" : " "}</span>`);
  }
  el.insertAdjacentHTML("beforeend", `<div class="rd-text">${parts.join("")}</div>`);
}

// ---------------------------------------------------------------- links
async function loadLinks(i) {
  const gen = R.gen, rot = R.rot;
  R.links.set(i, null);
  const res = await call("view_call", R.doc, "links", { page: i, rot });
  if (gen !== R.gen || rot !== R.rot) return;
  R.links.set(i, res.ok ? res.links : []);
  attachLinks(i);
}

function attachLinks(i) {
  const el = R.pageEls[i], links = R.links.get(i);
  if (!el || !links || !links.length) return;
  el.querySelector(".rd-links")?.remove();
  el.insertAdjacentHTML("beforeend", `<div class="rd-links">${links.map((l, k) => {
    const [x, y, w, hh] = l.r;
    const tip = l.uri ? l.uri : `Ke halaman ${label(l.page)}`;
    // printed web addresses stay selectable as text; only real links get a click area
    if (l.text) return "";
    return `<a data-link="${k}" title="${esc(tip)}" style="left:${x * 100}%;top:${y * 100}%;width:${w * 100}%;height:${hh * 100}%"></a>`;
  }).join("")}</div>`);
}

async function onPageClick(e) {
  const retry = e.target.closest("[data-retry]");
  if (retry) { const i = Number(retry.dataset.retry); R.imgs.delete(i); R.pageEls[i].querySelector(".err")?.remove(); return schedule(); }
  const a = e.target.closest("[data-link]");
  if (!a) return;
  e.preventDefault();
  const i = Number(a.closest(".rd-page").dataset.i);
  const l = (R.links.get(i) || [])[Number(a.dataset.link)];
  if (!l) return;
  if (l.page !== undefined && !l.uri) return goto(l.page);
  if (l.uri) {
    const safe = /^(https?:|mailto:)/i.test(l.uri);
    if (!safe) return toast("Tautan jenis ini tidak dibuka demi keamanan: " + l.uri, "err");
    const ok = await modal({ title: "Buka tautan?", body: `<p class="muted">Dokumen ini menautkan ke alamat berikut. Pastikan Anda mempercayainya sebelum membukanya di browser.</p><p class="mono" style="word-break:break-all">${esc(l.uri)}</p>`, okText: "Buka di browser" });
    if (ok) call("open_url", l.uri);
  }
}

// ============================================================================ navigation
function label(i) { return (R.info && R.info.labels && R.info.labels[i]) || String(i + 1); }
function pageFromInput(v) {
  const s = String(v).trim();
  if (R.info.labels) { const k = R.info.labels.findIndex((l) => l.toLowerCase() === s.toLowerCase()); if (k >= 0) return k; }
  const n = parseInt(s, 10);
  return Number.isFinite(n) ? Math.max(0, Math.min(R.info.pages - 1, n - 1)) : R.cur;
}

function goto(i, frac = 0, instant = true) {
  const sc = R.els.scroll;
  if (!sc || !R.pageEls) return;
  i = Math.max(0, Math.min(R.info.pages - 1, i));
  const el = R.pageEls[i];
  sc.scrollTo({ top: Math.max(0, pageTop(i) - (frac ? 0 : 10) + frac * el.offsetHeight), behavior: instant ? "auto" : "smooth" });
  R.cur = i;
  updatePage();
}

function pageAt(y) {                 // binary search over page tops
  let lo = 0, hi = R.tops.length - 1, best = 0;
  while (lo <= hi) {
    const mid = (lo + hi) >> 1;
    if (R.tops[mid] <= y) { best = mid; lo = mid + 1; } else hi = mid - 1;
  }
  while (best > 0 && R.tops[best - 1] === R.tops[best]) best--;   // first page of a two-page row
  return best;
}

let scrollRaf = 0;
function onScroll() {
  if (scrollRaf) return;
  scrollRaf = requestAnimationFrame(() => {
    scrollRaf = 0;
    const sc = R.els.scroll;
    if (!sc) return;
    const i = pageAt(sc.scrollTop + sc.clientHeight * 0.35);
    if (i !== R.cur) { R.cur = i; updatePage(); saveSoon(); }
    const max = sc.scrollHeight - sc.clientHeight;
    R.els.progress.style.width = (max > 0 ? Math.min(100, sc.scrollTop / max * 100) : 0) + "%";
    activity();
  });
}

function updatePage() {
  if (!R.els.pgin) return;
  if (document.activeElement !== R.els.pgin) R.els.pgin.value = label(R.cur);
  R.els.pgof.textContent = R.info.labels ? `(${R.cur + 1} / ${R.info.pages})` : `/ ${R.info.pages}`;
  $$(".rd-thumb.cur", R.els.pane).forEach((t) => t.classList.remove("cur"));
  const th = R.els.pane.querySelector(`.rd-thumb[data-i="${R.cur}"]`);
  if (th) { th.classList.add("cur"); if (R.side === "thumbs") th.scrollIntoView({ block: "nearest" }); }
}

function onWheel(e) {
  if (!e.ctrlKey) return;
  e.preventDefault();
  const r = R.els.scroll.getBoundingClientRect();
  const f = Math.exp(-e.deltaY * 0.0022);
  setZoom(R.zoom * f, { x: e.clientX - r.left, y: e.clientY - r.top });
}

// ============================================================================ sidebar
function setSide(tab, force) {
  if (tab === R.side && !force && R.sideOpen) { /* same tab: nothing */ }
  R.side = tab;
  $$("#rd-tabs [data-tab]").forEach((b) => b.classList.toggle("active", b.dataset.tab === tab));
  const pane = R.els.pane;
  if (R.thumbObs) { R.thumbObs.disconnect(); R.thumbObs = null; }
  if (tab === "thumbs") {
    const W = 150;
    pane.innerHTML = `<div class="rd-thumbs">${R.info.sizes.map((_, i) => {
      const [w, hh] = dims(i);
      const tw = w >= hh ? W : Math.round(W * w / hh), th = w >= hh ? Math.round(W * hh / w) : W;
      return `<div class="rd-thumb ${i === R.cur ? "cur" : ""}" data-i="${i}"><div class="box" style="width:${tw}px;height:${th}px"></div>${esc(label(i))}</div>`;
    }).join("")}</div>`;
    R.thumbObs = new IntersectionObserver((ents) => {
      for (const en of ents) { const i = Number(en.target.dataset.i); if (en.isIntersecting) R.wantThumbs.add(i); else R.wantThumbs.delete(i); }
      pumpThumbs();
    }, { root: pane, rootMargin: "200px 0px" });
    $$(".rd-thumb", pane).forEach((t) => { R.thumbObs.observe(t); if (R.thumbs.has(+t.dataset.i)) putThumb(+t.dataset.i); });
    pane.onclick = (e) => { const t = e.target.closest(".rd-thumb"); if (t) goto(Number(t.dataset.i)); };
    const cur = pane.querySelector(".rd-thumb.cur"); if (cur) cur.scrollIntoView({ block: "center" });
  } else if (tab === "toc") {
    pane.innerHTML = R.info.outline.length ? tocHTML() : `<p class="faint" style="padding:8px">Dokumen ini tidak punya daftar isi (bookmark).</p>`;
    pane.onclick = (e) => {
      const tw = e.target.closest(".tw");
      if (tw && tw.textContent.trim()) { tw.closest("li").classList.toggle("closed"); tw.textContent = tw.closest("li").classList.contains("closed") ? "▸" : "▾"; return; }
      const d = e.target.closest("[data-p]");
      if (d && Number(d.dataset.p) >= 0) goto(Number(d.dataset.p));
    };
  } else if (tab === "marks") {
    renderMarks();
  } else if (tab === "hits") {
    renderHits();
  }
}

function tocHTML() {
  const items = R.info.outline;
  let i = 0;
  const level = (lv) => {
    let out = "<ul class='rd-toc'>";
    while (i < items.length && items[i].l >= lv) {
      const it = items[i]; i++;
      const kids = i < items.length && items[i].l > it.l;
      out += `<li class="${kids && it.c ? "closed" : ""}"><div data-p="${it.p}"><span class="tw">${kids ? (it.c ? "▸" : "▾") : ""}</span><span class="tt">${esc(it.t || "(tanpa judul)")}</span><span class="tp">${it.p >= 0 ? esc(label(it.p)) : ""}</span></div>`;
      if (kids) out += level(items[i].l);
      out += "</li>";
    }
    return out + "</ul>";
  };
  return level(items.length ? items[0].l : 0);
}

function pumpThumbs() {
  if (R.thumbBusy || R.inflight || !R.doc) return;
  const i = [...R.wantThumbs].find((k) => !R.thumbs.has(k));
  if (i === undefined) return;
  R.thumbBusy = true;
  const gen = R.gen, rot = R.rot;
  call("view_call", R.doc, "render", { page: i, width: Math.round(150 * (window.devicePixelRatio || 1)), rot, thumb: true })
    .then((res) => { if (gen === R.gen && res.ok) { R.thumbs.set(i, res.data); putThumb(i); } else if (gen === R.gen) R.thumbs.set(i, ""); })
    .finally(() => { R.thumbBusy = false; if (gen === R.gen) setTimeout(pumpThumbs, 0); });
}

function putThumb(i) {
  const box = R.els.pane && R.els.pane.querySelector(`.rd-thumb[data-i="${i}"] .box`);
  const d = R.thumbs.get(i);
  if (box && d) box.innerHTML = `<img src="${d}" style="width:100%;height:100%" alt="">`;
}

function renderMarks() {
  const pane = R.els.pane;
  const list = [...R.marks].sort((a, b) => a.page - b.page);
  pane.innerHTML = `<div class="rd-marks"><button class="btn small" id="rd-addmark" style="width:100%;margin-bottom:8px">${icon("plus")}Tandai halaman ${esc(label(R.cur))}</button>
    ${list.length ? list.map((m) => `<div class="mk" data-p="${m.page}">${icon("bookmark")}<span class="l" title="${esc(m.label)}">${esc(m.label)}</span><span class="p">${esc(label(m.page))}</span>
      <button class="btn ghost small" data-del="${m.page}" title="Hapus penanda">${icon("x")}</button></div>`).join("")
      : `<p class="faint" style="padding:4px">Belum ada penanda. Penanda disimpan di komputer ini saja, file PDF tidak diubah.</p>`}</div>`;
  pane.onclick = (e) => {
    if (e.target.closest("#rd-addmark")) return addMark();
    const del = e.target.closest("[data-del]");
    if (del) { R.marks = R.marks.filter((m) => m.page !== Number(del.dataset.del)); saveSoon(); return renderMarks(); }
    const mk = e.target.closest("[data-p]");
    if (mk) goto(Number(mk.dataset.p));
  };
}

async function addMark() {
  const exists = R.marks.find((m) => m.page === R.cur);
  const v = await modal({ title: exists ? "Ubah penanda" : "Tandai halaman " + label(R.cur),
    body: `<input class="input" maxlength="200" value="${esc(exists ? exists.label : "Halaman " + label(R.cur))}">`, okText: "Simpan" });
  if (v === null || v === undefined) return;
  R.marks = R.marks.filter((m) => m.page !== R.cur);
  R.marks.push({ page: R.cur, label: String(v).trim() || "Halaman " + label(R.cur), created: new Date().toISOString().slice(0, 19) });
  saveSoon();
  status("Penanda disimpan");
  if (R.side === "marks") renderMarks();
}

// ============================================================================ search
function clearSearch() {
  R.searchToken++;
  R.search = null;
  $$(".rd-hl").forEach((x) => x.remove());
  R.els.cnt.textContent = "";
  if (R.side === "hits") renderHits();
}

async function findGo(dir) {
  const q = R.els.q.value;
  if (!q.trim()) return clearSearch();
  if (!R.search || R.search.q !== q) return runSearch(q);
  if (!R.search.hits.length) return;
  R.search.cur = (R.search.cur + dir + R.search.hits.length) % R.search.hits.length;
  showHit();
}

async function runSearch(q) {
  const token = ++R.searchToken;
  $$(".rd-hl").forEach((x) => x.remove());
  R.search = { q, hits: [], cur: -1, done: false };
  R.els.find.classList.add("busy");
  R.els.cnt.textContent = "0";
  let start = 0;
  const from = R.cur;
  while (start !== null && start !== undefined) {
    const res = await call("view_call", R.doc, "search", { query: q, start, rot: R.rot });
    if (token !== R.searchToken) return;
    if (!res.ok) { toast(res.message, "err"); break; }
    const base = R.search.hits.length;
    R.search.hits.push(...res.hits);
    for (const p of new Set(res.hits.map((x) => x.page))) attachHits(p);
    if (R.search.cur < 0) {
      const k = R.search.hits.findIndex((x) => x.page >= from);
      if (k >= 0) { R.search.cur = k; showHit(); }
    }
    R.els.cnt.textContent = (R.search.cur >= 0 ? (R.search.cur + 1) + "/" : "") + R.search.hits.length;
    if (R.side === "hits" && (base === 0 || res.next === null)) renderHits();
    if (res.truncated) { toast("Terlalu banyak hasil; ditampilkan 2.000 pertama di bagian ini."); }
    start = res.next;
  }
  R.search.done = true;
  R.els.find.classList.remove("busy");
  if (R.search.cur < 0 && R.search.hits.length) { R.search.cur = 0; showHit(); }
  R.els.cnt.textContent = R.search.hits.length ? `${R.search.cur + 1}/${R.search.hits.length}` : "0 hasil";
  if (!R.search.hits.length) status(`“${q}” tidak ditemukan`);
  if (R.side === "hits") renderHits();
  else if (R.search.hits.length > 1 && R.sideOpen) setSide("hits");
}

function attachHits(p) {
  const el = R.pageEls && R.pageEls[p];
  if (!el || !R.search) return;
  el.querySelector(".rd-hl")?.remove();
  const parts = [];
  R.search.hits.forEach((hit, k) => {
    if (hit.page !== p) return;
    for (const [x, y, w, hh] of hit.rects) parts.push(`<i data-k="${k}" class="${k === R.search.cur ? "cur" : ""}" style="left:${x * 100}%;top:${y * 100}%;width:${w * 100}%;height:${hh * 100}%"></i>`);
  });
  if (parts.length) el.insertAdjacentHTML("beforeend", `<div class="rd-hl">${parts.join("")}</div>`);
}

function showHit() {
  const s = R.search;
  if (!s || s.cur < 0) return;
  const hit = s.hits[s.cur];
  $$(".rd-hl i.cur").forEach((x) => x.classList.remove("cur"));
  $$(`.rd-hl i[data-k="${s.cur}"]`).forEach((x) => x.classList.add("cur"));
  const el = R.pageEls[hit.page];
  const sc = R.els.scroll;
  const y = pageTop(hit.page) + (hit.rects[0] ? hit.rects[0][1] : 0) * el.offsetHeight;
  if (y < sc.scrollTop + 40 || y > sc.scrollTop + sc.clientHeight - 60) sc.scrollTop = y - sc.clientHeight / 3;
  if (hit.rects[0]) {
    const x = el.offsetLeft + hit.rects[0][0] * el.offsetWidth;
    if (x < sc.scrollLeft || x > sc.scrollLeft + sc.clientWidth - 40) sc.scrollLeft = x - sc.clientWidth / 3;
  }
  R.els.cnt.textContent = `${s.cur + 1}/${s.hits.length}`;
  $$(".rd-hits .hit.cur", R.els.pane).forEach((x) => x.classList.remove("cur"));
  const row = R.els.pane.querySelector(`.rd-hits .hit[data-k="${s.cur}"]`);
  if (row) { row.classList.add("cur"); row.scrollIntoView({ block: "nearest" }); }
}

function renderHits() {
  const pane = R.els.pane, s = R.search;
  if (!s) { pane.innerHTML = `<p class="faint" style="padding:8px">Ketik kata di kotak “Cari” lalu tekan Enter.</p>`; pane.onclick = null; return; }
  if (!s.hits.length) { pane.innerHTML = `<p class="faint" style="padding:8px">${s.done ? `“${esc(s.q)}” tidak ditemukan.` : "Mencari…"}</p>`; return; }
  let out = `<div class="rd-hits"><div class="faint" style="padding:2px 4px">${s.hits.length} hasil${s.done ? "" : " (masih mencari…)"}</div>`, lastP = -1;
  s.hits.slice(0, 1000).forEach((hit, k) => {
    if (hit.page !== lastP) { out += `<div class="hp">Halaman ${esc(label(hit.page))}</div>`; lastP = hit.page; }
    out += `<div class="hit ${k === s.cur ? "cur" : ""}" data-k="${k}">…${esc(hit.before.slice(-50))}<mark>${esc(hit.match)}</mark>${esc(hit.after.slice(0, 60))}…</div>`;
  });
  pane.innerHTML = out + (s.hits.length > 1000 ? `<p class="faint">…dan ${s.hits.length - 1000} lainnya</p>` : "") + "</div>";
  pane.onclick = (e) => { const r = e.target.closest(".hit"); if (r) { s.cur = Number(r.dataset.k); showHit(); } };
}

// ============================================================================ comfort
function applyComfort() {
  const rd = R.els.rd;
  if (!rd) return;
  rd.dataset.paper = pref("paper") || "normal";
  const b = (pref("brightness") ?? 100) / 100;
  R.els.pages.style.filter = b < 0.999 ? `brightness(${b})` : "";   // no filter at 100 %: cheaper scrolling
  R.els.warm.style.opacity = String(((pref("warmth") ?? 0) / 100) * 0.38);
  R.els.ruler.style.height = (pref("ruler_h") ?? 46) + "px";
  R.els.ruler.classList.toggle("on", R.ruler);
  $('[data-a="focus"]', R.els.bar)?.classList.toggle("on", R.focus);
}

function comfortPop() {
  const old = $(".rd-pop");
  if (old) return old.remove();
  const p = (k, d) => pref(k) ?? d;
  const pop = h(`<div class="rd-pop" role="dialog" aria-label="Kenyamanan membaca">
    <h4>Warna kertas</h4>
    <div class="rd-papers">${PAPERS.map((x) => `<button data-paper="${x.id}" class="${p("paper", "normal") === x.id ? "on" : ""}"><span class="sw" style="background:${x.bg};color:${x.fg}">Aa</span>${x.label}</button>`).join("")}</div>
    <div class="rd-slider"><span>Kecerahan halaman</span><span class="v" id="v-bright">${p("brightness", 100)}%</span><input type="range" min="40" max="100" step="5" value="${p("brightness", 100)}" data-k="brightness"></div>
    <div class="rd-slider"><span>Cahaya hangat (kurangi biru)</span><span class="v" id="v-warmth">${p("warmth", 0)}%</span><input type="range" min="0" max="100" step="5" value="${p("warmth", 0)}" data-k="warmth"></div>
    <div class="rd-slider"><span>Jarak antar halaman</span><span class="v" id="v-gap">${p("gap", 12)} px</span><input type="range" min="0" max="48" step="2" value="${p("gap", 12)}" data-k="gap"></div>
    <h4>Alat bantu</h4>
    <label class="check"><input type="checkbox" data-t="ruler" ${R.ruler ? "checked" : ""}><span><span class="t">Penggaris baca</span><br><span class="hint">Pita terang mengikuti mouse; bagian lain diredupkan agar mata tidak lompat baris. Tombol R.</span></span></label>
    <div class="rd-slider"><span>Tinggi penggaris</span><span class="v" id="v-ruler_h">${p("ruler_h", 46)} px</span><input type="range" min="20" max="160" step="2" value="${p("ruler_h", 46)}" data-k="ruler_h"></div>
    <div class="rd-slider"><span>Kecepatan gulir otomatis</span><span class="v" id="v-scroll_speed">${p("scroll_speed", 40)} px/detik</span><input type="range" min="5" max="250" step="5" value="${p("scroll_speed", 40)}" data-k="scroll_speed"></div>
    <label class="check"><input type="checkbox" data-t="break" ${p("break_on", false) ? "checked" : ""}><span><span class="t">Pengingat istirahat mata</span><br><span class="hint">Aturan 20-20-20: setiap 20 menit membaca, lihat benda sejauh ±6 meter selama 20 detik.</span></span></label>
    <div class="rd-slider"><span>Ingatkan setiap</span><span class="v" id="v-break_min">${p("break_min", 20)} menit</span><input type="range" min="10" max="60" step="5" value="${p("break_min", 20)}" data-k="break_min"></div>
    <label class="check"><input type="checkbox" data-t="remember" ${p("remember", true) ? "checked" : ""}><span><span class="t">Ingat posisi terakhir</span><br><span class="hint">Buka kembali di halaman dan zoom terakhir.</span></span></label>
    <div class="row"><button class="btn small ${R.auto ? "on" : ""}" data-x="auto">${icon(R.auto ? "pause" : "play")}${R.auto ? "Hentikan gulir (A)" : "Mulai gulir otomatis (A)"}</button></div>
    <h4>Tampilan</h4>
    <div class="row"><button class="btn small" data-x="focus">${icon("focus")}Mode fokus (F)</button><button class="btn small" data-x="full">${icon("full")}Layar penuh (F11)</button></div>
    <h4>Pintasan</h4>
    <div class="rd-keys"><kbd>← →</kbd><span>halaman sebelum / berikut</span><kbd>Ctrl + roda</kbd><span>zoom</span><kbd>Ctrl 0</kbd><span>lebar halaman</span>
      <kbd>Ctrl F</kbd><span>cari</span><kbd>B</kbd><span>tandai halaman</span><kbd>T</kbd><span>ganti warna kertas</span><kbd>A / Spasi</kbd><span>gulir otomatis / jeda</span>
      <kbd>[ ]</kbd><span>lambat / cepat</span><kbd>S</kbd><span>panel samping</span><kbd>Esc</kbd><span>keluar mode fokus</span></div>
  </div>`);
  R.els.rd.appendChild(pop);
  const unit = { brightness: "%", warmth: "%", gap: " px", ruler_h: " px", scroll_speed: " px/detik", break_min: " menit" };
  pop.addEventListener("input", (e) => {
    const k = e.target.dataset.k;
    if (!k) return;
    const v = Number(e.target.value);
    S.settings["reader_" + k] = v;
    $("#v-" + k, pop).textContent = v + unit[k];
    if (k === "gap") relayout(); else applyComfort();
  });
  pop.addEventListener("change", (e) => {
    const k = e.target.dataset.k, t = e.target.dataset.t;
    if (k) setPref(k, Number(e.target.value));
    if (t === "ruler") toggleRuler(e.target.checked);
    if (t === "break") { setPref("break_on", e.target.checked); R.readMs = 0; }
    if (t === "remember") setPref("remember", e.target.checked);
  });
  pop.addEventListener("click", (e) => {
    const b = e.target.closest("[data-paper]");
    if (b) { setPaper(b.dataset.paper); $$("[data-paper]", pop).forEach((x) => x.classList.toggle("on", x === b)); }
    const x = e.target.closest("[data-x]");
    if (x && x.dataset.x === "focus") { pop.remove(); setFocus(!R.focus); }
    if (x && x.dataset.x === "full") { pop.remove(); toggleFull(); }
    if (x && x.dataset.x === "auto") { pop.remove(); toggleAuto(); }
  });
  setTimeout(() => document.addEventListener("mousedown", function away(ev) {
    if (!pop.contains(ev.target) && !ev.target.closest('[data-a="comfort"]')) { pop.remove(); document.removeEventListener("mousedown", away); }
  }), 0);
}

function setPaper(id) { S.settings.reader_paper = id; applyComfort(); setPref("paper", id); status("Kertas: " + PAPERS.find((x) => x.id === id).label); }

function toggleRuler(on = !R.ruler) {
  R.ruler = on;
  applyComfort();
  if (on) { const r = R.els.scroll.getBoundingClientRect(); placeRuler(r.top + r.height * 0.4); }
}
function placeRuler(clientY) {
  const body = R.els.ruler.parentElement.getBoundingClientRect();
  const hh = pref("ruler_h") ?? 46;
  R.els.ruler.style.top = Math.max(0, clientY - body.top - hh / 2) + "px";
}

// ---------------------------------------------------------------- auto-scroll
function toggleAuto(on = !R.auto) {
  if (on) {
    R.auto = true;
    let last = performance.now(), acc = 0;
    const step = (t) => {
      if (!R.auto) return;
      const sc = R.els.scroll;
      if (!sc || !document.body.contains(sc)) return stopAuto();
      acc += ((pref("scroll_speed") ?? 40) * Math.min(100, t - last)) / 1000;
      last = t;
      if (acc >= 1) { const d = Math.floor(acc); acc -= d; sc.scrollTop += d; }
      if (sc.scrollTop + sc.clientHeight >= sc.scrollHeight - 2) { stopAuto(); return status("Akhir dokumen"); }
      R.autoRaf = requestAnimationFrame(step);
    };
    R.autoRaf = requestAnimationFrame(step);
    status(`Gulir otomatis ${pref("scroll_speed") ?? 40} px/detik · Spasi untuk jeda`);
  } else stopAuto();
  applyComfort();
}
function stopAuto() { if (R.auto) status("Gulir otomatis berhenti"); R.auto = false; cancelAnimationFrame(R.autoRaf); }
function speed(dir) {
  const v = Math.max(5, Math.min(250, (pref("scroll_speed") ?? 40) + dir * 5));
  S.settings.reader_scroll_speed = v; setPref("scroll_speed", v); status(`Gulir ${v} px/detik`);
}

// ---------------------------------------------------------------- focus & fullscreen
function setFocus(on) {
  R.focus = on;
  document.body.classList.toggle("rd-focus-on", on);
  R.els.rd?.classList.toggle("rd-focus", on);
  if (on) { R.els.side.classList.add("hidden"); status("Mode fokus · gerakkan mouse ke atas untuk menu · Esc untuk keluar"); }
  else R.els.side?.classList.toggle("hidden", !R.sideOpen);
  applyComfort();
  if (R.fit !== "custom") setTimeout(() => relayout(), 30);
}
function peekBar(clientY) {
  if (!R.focus) return;
  const top = R.els.rd.getBoundingClientRect().top;
  if (clientY - top < 14) R.els.bar.classList.add("peek");
  else if (clientY - top > 90 && !R.els.bar.contains(document.activeElement)) R.els.bar.classList.remove("peek");
}
async function toggleFull() { await call("fullscreen"); R.full = !R.full; if (R.fit !== "custom") setTimeout(() => relayout(), 250); }

// ---------------------------------------------------------------- 20-20-20 break reminder
function activity() { R.lastAct = Date.now(); }
setInterval(() => {
  if (!R.doc || S.view !== "reader" || document.hidden || !pref("break_on")) return;
  if (Date.now() - R.lastAct < 120000 || R.auto) R.readMs += 5000;
  if (R.readMs >= (pref("break_min") ?? 20) * 60000 && !R.breakShown) showBreak();
}, 5000);

function showBreak() {
  const host = R.els.main;
  if (!host) return;
  R.breakShown = true;
  const wasAuto = R.auto;
  stopAuto();
  const total = 20;
  const el = h(`<div class="rd-break" role="status"><svg class="ring" viewBox="0 0 46 46"><circle cx="23" cy="23" r="20" stroke="var(--border)"></circle>
      <circle cx="23" cy="23" r="20" stroke="var(--accent)" stroke-dasharray="125.7" stroke-dashoffset="0" transform="rotate(-90 23 23)" id="rb-arc"></circle>
      <text x="23" y="28" text-anchor="middle" font-size="14" fill="currentColor" id="rb-n">${total}</text></svg>
    <div><div class="t">Istirahatkan mata sebentar</div><div class="muted">Lihat benda yang jauh (±6 meter) selama 20 detik, lalu lanjutkan membaca.</div></div>
    <button class="btn small" id="rb-skip">Lewati</button></div>`);
  host.appendChild(el);
  let left = total;
  const done = () => { clearInterval(iv); el.remove(); R.breakShown = false; R.readMs = 0; if (wasAuto) toggleAuto(true); };
  const iv = setInterval(() => {
    left--;
    const n = el.querySelector("#rb-n"), arc = el.querySelector("#rb-arc");
    if (n) n.textContent = String(left);
    if (arc) arc.setAttribute("stroke-dashoffset", String(125.7 * (1 - left / total)));
    if (left <= 0) { done(); status("Selamat membaca kembali"); }
  }, 1000);
  el.querySelector("#rb-skip").addEventListener("click", done);
}

// ============================================================================ toolbar & keys
function onBar(e) {
  const b = e.target.closest("[data-a]");
  if (!b) return;
  const a = b.dataset.a;
  if (a === "side") { R.sideOpen = !R.sideOpen; R.els.side.classList.toggle("hidden", !R.sideOpen); if (R.fit !== "custom") relayout(); }
  else if (a === "open") pickAndOpen();
  else if (a === "prev") goto(R.cur - (R.layout === "single" ? 1 : 2));
  else if (a === "next") goto(R.cur + (R.layout === "single" ? 1 : (partner(R.cur) > R.cur ? 2 : 1)));
  else if (a === "zin") zoomStep(1);
  else if (a === "zout") zoomStep(-1);
  else if (a === "layout") { R.layout = { single: "double", double: "cover", cover: "single" }[R.layout]; setPref("layout", R.layout); relayout(); saveSoon(); status({ single: "Satu halaman", double: "Dua halaman", cover: "Dua halaman, sampul sendiri" }[R.layout]); }
  else if (a === "rot") { R.rot = (R.rot + 1) % 4; R.text = new Map(); R.links = new Map(); R.thumbs = new Map(); R.gen++; relayout(); if (R.search) runSearch(R.search.q); if (R.side === "thumbs") setSide("thumbs", true); saveSoon(); }
  else if (a === "fprev") findGo(-1);
  else if (a === "fnext") findGo(1);
  else if (a === "mark") addMark();
  else if (a === "comfort") comfortPop();
  else if (a === "focus") setFocus(!R.focus);
  else if (a === "print") openPrint();
  else if (a === "edit") openEdit();
}

function openPrint() {
  if (!R.doc) return;
  if (UI.openPrint) return UI.openPrint({ path: R.path, password: R.password, page: R.cur, pages: R.info.pages, canPrint: R.info.can_print,
    name: R.name, doc: R.doc, sizes: R.info.sizes });
  toast("Fitur cetak belum tersedia");
}
function openEdit() {
  if (UI.openEditor) return UI.openEditor({ path: R.path, password: R.password, page: R.cur });
  toast("Editor belum tersedia");
}

function onKey(e) {
  if (hook("key", e)) return;
  const tag = (e.target.tagName || "").toLowerCase();
  const typing = tag === "input" || tag === "textarea" || tag === "select" || e.target.isContentEditable;
  if ($(".modal-back")) return;
  if (e.ctrlKey && !e.altKey) {
    const k = e.key.toLowerCase();
    if (k === "o") { e.preventDefault(); return pickAndOpen(); }
    if (!R.doc || !R.els.scroll || !document.body.contains(R.els.scroll)) return;
    if (k === "f") { e.preventDefault(); R.els.q.focus(); R.els.q.select(); return; }
    if (k === "p") { e.preventDefault(); return openPrint(); }
    if (k === "=" || k === "+") { e.preventDefault(); return zoomStep(1); }
    if (k === "-") { e.preventDefault(); return zoomStep(-1); }
    if (k === "0") { e.preventDefault(); return setFit("width"); }
    if (k === "home") { e.preventDefault(); return goto(0); }
    if (k === "end") { e.preventDefault(); return goto(R.info.pages - 1); }
    return;
  }
  if (!R.doc || !R.els.scroll || !document.body.contains(R.els.scroll)) return;
  if (e.key === "F11") { e.preventDefault(); return toggleFull(); }
  if (e.key === "Escape") {
    if ($(".rd-pop")) return $(".rd-pop").remove();
    if (R.auto) return stopAuto();
    if (R.full) return toggleFull();
    if (R.focus) return setFocus(false);
    return;
  }
  if (typing || e.altKey || e.metaKey) return;
  activity();
  const k = e.key;
  if (k === " " && R.auto) { e.preventDefault(); return stopAuto(); }
  if (k === "ArrowRight" && !hScroll()) { e.preventDefault(); return goto(R.cur + 1); }
  if (k === "ArrowLeft" && !hScroll()) { e.preventDefault(); return goto(R.cur - 1); }
  if (k === "Home") { e.preventDefault(); return goto(0); }
  if (k === "End") { e.preventDefault(); return goto(R.info.pages - 1); }
  const lk = k.toLowerCase();
  if (lk === "f") return setFocus(!R.focus);
  if (lk === "r") return toggleRuler();
  if (lk === "a") return toggleAuto();
  if (lk === "b") return addMark();
  if (lk === "s") { R.sideOpen = !R.sideOpen; R.els.side.classList.toggle("hidden", !R.sideOpen || R.focus); if (R.fit !== "custom") relayout(); return; }
  if (lk === "t") { const ids = PAPERS.map((p) => p.id); return setPaper(ids[(ids.indexOf(pref("paper") || "normal") + 1) % ids.length]); }
  if (k === "[") return speed(-1);
  if (k === "]") return speed(1);
  if (["PageDown", "PageUp", "ArrowDown", "ArrowUp", " "].includes(k) && document.activeElement !== R.els.scroll) R.els.scroll.focus();
}
function hScroll() { const sc = R.els.scroll; return sc.scrollWidth > sc.clientWidth + 4; }

let statusTimer = 0;
function status(msg) {
  const st = R.els.status;
  if (!st) return;
  st.textContent = msg; st.classList.add("show");
  clearTimeout(statusTimer); statusTimer = setTimeout(() => st.classList.remove("show"), 2200);
}

// ============================================================================ persistence
function stateNow() {
  const sc = R.els.scroll, el = R.pageEls && R.pageEls[R.cur];
  const offset = sc && el && document.body.contains(sc) ? Math.max(0, Math.min(1, (sc.scrollTop - pageTop(R.cur)) / el.offsetHeight)) : 0;
  return { page: R.cur, offset, zoom: R.zoom, fit: R.fit, layout: R.layout, rot: R.rot, pages: R.info.pages, bookmarks: R.marks };
}
function saveSoon() { clearTimeout(R.saveTimer); R.saveTimer = setTimeout(saveNow, 1200); }
function saveNow() {
  clearTimeout(R.saveTimer);
  if (!R.doc || !R.info) return;
  call("view_save", R.path, stateNow()).catch(() => {});
}
window.addEventListener("beforeunload", saveNow);

// ============================================================================ registration
UI.views.reader = UI.views.editor = renderReader;
UI.drops.reader = UI.drops.editor = (path) => openDoc(path);
UI.leaving.reader = UI.leaving.editor = closeView;
UI.keys.reader = UI.keys.editor = onKey;
UI.reader = { state: R, open: openDoc, goto, dims, label, relayout, status, pickAndOpen, render: renderReader,
  close: () => { if (R.doc) { saveNow(); call("view_close", R.doc); R.doc = null; } } };
})();
