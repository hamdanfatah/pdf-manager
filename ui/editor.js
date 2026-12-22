/* PDF Manager - editor (ui/editor.js): the "Edit PDF" view, an edit mode of the reader.
   Every object lives in one SVG layer per page whose user units are PDF points of the displayed page
   (origin top-left, y down): the coordinates pdfm/edit.py draws with, so the screen and the saved file
   agree. Nothing is written until "Simpan PDF baru"; then a worker writes a new file and verifies it. */
(() => {
"use strict";
const UI = window.UI;
const { $, $$, esc, h, icon, call, toast, modal, S } = UI;
const RD = UI.reader, R = RD.state;

const PT = 96 / 72;
const ASCENT = { sans: 0.905, serif: 0.891, mono: 0.833 };          // = pdfm/edit.py
const DESCENT = { sans: 0.212, serif: 0.216, mono: 0.300 };
const LINE = 1.2;
// metric twins of the Liberation fonts embedded by pdfm/fontembed.py
const FAMILY = { sans: "Arial", serif: "Times New Roman", mono: "Courier New" };
const FAMILY_LABEL = { sans: "Sans (Arial)", serif: "Serif (Times)", mono: "Mono (Courier)" };
const INK = ["#000000", "#1a3d8f", "#c62828", "#2e7d32", "#e65100", "#6a1b9a", "#ffffff"];
const MARK = ["#ffd400", "#8ee86b", "#6fd3ff", "#ff9bd8", "#ffab4a"];
const MARKS = new Set(["highlight", "underline", "strike"]);
const BOXES = new Set(["text", "image", "rect", "ellipse", "whiteout", "check", "cross", "ink"]);
const CP1252 = new Set("€‚ƒ„…†‡ˆ‰Š‹ŒŽ‘’“”•–—˜™š›œžŸ");
const winansi = (c) => { const n = c.codePointAt(0); return n < 0x80 || (n >= 0xa0 && n <= 0xff) || CP1252.has(c) ? c : "?"; };
const shown = (s) => Array.from(s, winansi).join("");
const nn = (v) => Math.round(v * 1000) / 1000;

const TOOLS = [
  { id: "select", n: "Pilih", ic: "cursor", t: "Pilih: klik objek untuk memindah, tarik pegangan untuk mengubah ukuran", k: "v" },
  { id: "retext", n: "Ubah teks", ic: "retext", t: "Ubah teks yang sudah ada: klik satu baris teks di halaman", k: "e" },
  { id: "text", n: "Teks", ic: "type", t: "Tambah teks: klik, atau seret untuk menentukan lebar kotak", k: "t" },
  { id: "sign", n: "Tanda tangan", ic: "sign", t: "Tanda tangan: gambar dengan mouse/pena, atau dari file gambar", k: "g", action: true },
  { id: "image", n: "Gambar", ic: "image", t: "Gambar, foto, logo, atau stempel dari file", k: "i", action: true },
  "|",
  { id: "highlight", n: "Sorot", ic: "marker", t: "Sorot: blok teks dengan mouse, atau seret area pada halaman scan", k: "h" },
  { id: "underline", n: "Garis bawah", ic: "underline", t: "Garis bawah pada teks yang diblok", k: "u" },
  { id: "strike", n: "Coret", ic: "strike", t: "Coret teks yang diblok", k: "k" },
  "|",
  { id: "ink", n: "Pena", ic: "pen", t: "Pena bebas", k: "p" },
  { id: "rect", n: "Kotak", ic: "square", t: "Kotak (Shift: persegi)", k: "r" },
  { id: "ellipse", n: "Elips", ic: "circle", t: "Elips (Shift: lingkaran)", k: "o" },
  { id: "line", n: "Garis", ic: "line", t: "Garis (Shift: kelipatan 45°)", k: "l" },
  { id: "arrow", n: "Panah", ic: "arrow", t: "Panah (Shift: kelipatan 45°)", k: "a" },
  { id: "check", n: "Centang", ic: "check", t: "Tanda centang: klik untuk menaruh", k: "c" },
  { id: "cross", n: "Silang", ic: "x", t: "Tanda silang: klik untuk menaruh", k: "x" },
  "|",
  { id: "whiteout", n: "Penutup", ic: "eraser", t: "Penutup: seret kotak untuk menutup bagian halaman (hanya menutup tampilan)", k: "w" },
  { id: "note", n: "Catatan", ic: "note", t: "Catatan tempel (komentar PDF)", k: "n" },
];
const TOOL_BY_KEY = Object.fromEntries(TOOLS.filter((t) => t !== "|").map((t) => [t.k, t.id]));
const KIND_LABEL = { text: "Teks", image: "Gambar", rect: "Kotak", ellipse: "Elips", line: "Garis", arrow: "Panah", ink: "Coretan pena",
  highlight: "Sorotan", underline: "Garis bawah", strike: "Coretan", check: "Centang", cross: "Silang", whiteout: "Penutup", note: "Catatan" };

const E = {
  path: "", items: [], undo: [], redo: [], sel: null, tool: "select", seq: 1, dirty: false,
  drag: null, ta: null, editing: null, editBefore: null, editNew: false, previews: new Map(), inkAt: 0, inkId: null,
  bg: new Map(), saving: false, lastInput: 0,
  style: {
    text: { font: "sans", size: 12, bold: false, italic: false, color: "#000000", align: "left", opacity: 1 },
    ink: { stroke: "#1a3d8f", lw: 1.6, opacity: 1 },
    rect: { stroke: "#c62828", fill: "", lw: 1.5, opacity: 1 },
    ellipse: { stroke: "#c62828", fill: "", lw: 1.5, opacity: 1 },
    line: { stroke: "#c62828", lw: 1.5, opacity: 1 },
    arrow: { stroke: "#c62828", lw: 1.5, opacity: 1 },
    check: { stroke: "#2e7d32", lw: 0 },
    cross: { stroke: "#c62828", lw: 0 },
    highlight: { color: "#ffd400", opacity: 0.8 },
    underline: { color: "#1565c0" },
    strike: { color: "#d32f2f" },
    whiteout: { fill: "#ffffff" },
    note: { color: "#ffd400" },
    image: { opacity: 1 },
    sign: {},
  },
};
const on = () => S.view === "editor" && R.doc && R.els.rd && document.body.contains(R.els.rd);
const item = (id) => E.items.find((x) => x.id === id);
const selected = () => (E.sel ? item(E.sel) : null);

// ============================================================================ document & history
function ensureDoc() {               // the edits belong to one file
  if (E.path !== R.path) {
    Object.assign(E, { path: R.path, items: [], undo: [], redo: [], sel: null, dirty: false, editing: null, ta: null, inkId: null });
    E.bg = new Map();
    setDirty(false);
  }
}
function snapshot() { return JSON.stringify(E.items); }
function checkpoint(before) {
  E.undo.push(before ?? snapshot());
  if (E.undo.length > 200) E.undo.shift();
  E.redo = [];
  setDirty(true);
}
function setDirty(v) {
  E.dirty = v;
  call("set_unsaved", v && E.items.length > 0).catch(() => {});
}
function restore(json) {
  E.items = JSON.parse(json);
  if (E.sel && !item(E.sel)) E.sel = null;
  E.inkId = null;
  drawAll();
  props();
}
function undo() {
  commitText();
  if (!E.undo.length) return RD.status("Tidak ada yang bisa dibatalkan");
  E.redo.push(snapshot());
  restore(E.undo.pop());
  setDirty(true);
  RD.status("Dibatalkan");
}
function redo() {
  commitText();
  if (!E.redo.length) return;
  E.undo.push(snapshot());
  restore(E.redo.pop());
  setDirty(true);
  RD.status("Diulang");
}
function add(it) {
  it.id = E.seq++;
  E.items.push(it);
  return it;
}

// ============================================================================ geometry
function dims(i) { return R.info.sizes[i]; }               // the editor always works on the unrotated view
function toPt(e, i) {
  const r = R.pageEls[i].getBoundingClientRect();
  const [w, hh] = dims(i);
  return { x: Math.max(0, Math.min(w, (e.clientX - r.left) / r.width * w)), y: Math.max(0, Math.min(hh, (e.clientY - r.top) / r.height * hh)) };
}
function ptPerPx() { return 1 / (PT * R.scale); }
function bbox(it) {
  const k = it.kind;
  if (k === "line" || k === "arrow") return [Math.min(it.x1, it.x2), Math.min(it.y1, it.y2), Math.abs(it.x2 - it.x1), Math.abs(it.y2 - it.y1)];
  if (k === "ink") {
    let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
    for (const s of it.strokes) for (const [x, y] of s) { x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y); }
    return [x0, y0, x1 - x0, y1 - y0];
  }
  if (MARKS.has(k)) {
    const xs = it.rects.flatMap((r) => [r[0], r[0] + r[2]]), ys = it.rects.flatMap((r) => [r[1], r[1] + r[3]]);
    return [Math.min(...xs), Math.min(...ys), Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys)];
  }
  if (k === "note") return [it.x, it.y, 24, 24];
  return [it.x, it.y, it.w, it.h];
}
function translate(it, dx, dy) {
  const k = it.kind;
  if (k === "line" || k === "arrow") { it.x1 += dx; it.x2 += dx; it.y1 += dy; it.y2 += dy; }
  else if (k === "ink") it.strokes = it.strokes.map((s) => s.map(([x, y]) => [x + dx, y + dy]));
  else if (MARKS.has(k)) it.rects = it.rects.map(([x, y, w, hh]) => [x + dx, y + dy, w, hh]);
  else { it.x += dx; it.y += dy; }
}
function setBox(it, orig, x, y, w, hh) {          // resize: boxes directly, ink by scaling its points
  if (it.kind === "ink") {
    const [ox, oy, ow, oh] = bbox(orig);
    const sx = ow > 0.01 ? w / ow : 1, sy = oh > 0.01 ? hh / oh : 1;
    it.strokes = orig.strokes.map((s) => s.map(([px, py]) => [x + (px - ox) * sx, y + (py - oy) * sy]));
    it.lw = Math.max(0.3, orig.lw * Math.sqrt(Math.abs(sx * sy)));
  } else { it.x = x; it.y = y; it.w = w; it.h = hh; }
}

// ============================================================================ text measuring & wrapping
const mctx = document.createElement("canvas").getContext("2d");
function measurer(it) {
  mctx.font = `${it.italic ? "italic " : ""}${it.bold ? "bold " : ""}100px "${FAMILY[it.font]}"`;
  if ("fontKerning" in mctx) mctx.fontKerning = "none";
  const font = mctx.font;
  return (s) => { if (mctx.font !== font) mctx.font = font; return mctx.measureText(shown(s)).width * it.size / 100; };
}
function wrapPara(para, maxW, mw) {
  const lines = [];
  const toks = para.match(/ +|[^ ]+/g) || [];
  let line = "", pend = "";
  const breakWord = (w) => {          // a word longer than the box: break between characters
    let cur = "";
    for (const ch of w) {
      if (cur && mw(cur + ch) > maxW) { lines.push(cur); cur = ch; } else cur += ch;
    }
    return cur;
  };
  for (const t of toks) {
    if (t[0] === " ") { pend += t; continue; }
    if (!line && !lines.length) { line = pend; pend = ""; }   // keep a paragraph's indentation
    const cand = line + pend + t;
    if (mw(cand) <= maxW + 0.01) { line = cand; pend = ""; continue; }
    if (line.trim()) { lines.push(line.replace(/ +$/, "")); line = ""; }
    pend = "";
    line = mw(t) <= maxW + 0.01 ? t : breakWord(t);
  }
  lines.push(line.replace(/ +$/, ""));
  return lines;
}
function wrap(it) {
  const mw = measurer(it);
  const out = [];
  for (const para of String(it.raw || "").replace(/\t/g, "    ").split(/\r?\n/)) out.push(...(para ? wrapPara(para, it.w, mw) : [""]));
  while (out.length > 1 && !out[out.length - 1]) out.pop();
  return out;
}
function textHeight(it, n) { return (Math.max(1, n) - 1) * LINE * it.size + 1.25 * it.size; }
function reflow(it) {
  it.lines = wrap(it);
  it.h = textHeight(it, it.lines.length);
}

// ============================================================================ drawing
function layer(i, create) {
  const el = R.pageEls && R.pageEls[i];
  if (!el) return null;
  let svg = el.querySelector("svg.ed-layer");
  if (!svg && create) {
    const [w, hh] = dims(i);
    svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("class", "ed-layer");
    svg.setAttribute("viewBox", `0 0 ${w} ${hh}`);
    svg.setAttribute("preserveAspectRatio", "none");
    el.appendChild(svg);
  }
  return svg;
}
function drawAll() {
  if (!on() || !R.pageEls) return;
  const pages = new Set(E.items.map((x) => x.page));
  $$("svg.ed-layer", R.els.pages).forEach((s) => { const i = Number(s.closest(".rd-page").dataset.i); if (!pages.has(i)) s.innerHTML = ""; });
  for (const i of pages) drawPage(i);
  count();
}
function drawPage(i) {
  const svg = layer(i, true);
  if (!svg) return;
  const items = E.items.filter((x) => x.page === i);
  svg.innerHTML = items.map(svgItem).join("") + selSVG(i);
}
function redraw(it) { drawPage(it.page); count(); }

function strokeAttrs(color, lw, op) {
  return `stroke="${color}" stroke-width="${nn(lw)}" stroke-linecap="round" stroke-linejoin="round"${op < 1 ? ` stroke-opacity="${op}"` : ""}`;
}
function smoothPath(pts) {        // = pdfm/edit.py _smooth: quadratic through midpoints
  if (!pts.length) return "";
  const [x0, y0] = pts[0];
  if (pts.length === 1) return `M${nn(x0)} ${nn(y0)}L${nn(x0 + 0.01)} ${nn(y0)}`;
  let d = `M${nn(x0)} ${nn(y0)}`;
  if (pts.length === 2) return d + `L${nn(pts[1][0])} ${nn(pts[1][1])}`;
  for (let k = 1; k < pts.length - 1; k++) {
    const [cx, cy] = pts[k], [nx, ny] = pts[k + 1];
    d += `Q${nn(cx)} ${nn(cy)} ${nn((cx + nx) / 2)} ${nn((cy + ny) / 2)}`;
  }
  const [lx, ly] = pts[pts.length - 1];
  return d + `L${nn(lx)} ${nn(ly)}`;
}
function arrowHead(it) {          // = pdfm/edit.py
  const lw = it.lw || 1, size = Math.max(6, 3 * lw);
  const ang = Math.atan2(it.y2 - it.y1, it.x2 - it.x1);
  const bx = it.x2 - size * Math.cos(ang), by = it.y2 - size * Math.sin(ang);
  const p1 = [it.x2 - size * Math.cos(ang - 0.45), it.y2 - size * Math.sin(ang - 0.45)];
  const p2 = [it.x2 - size * Math.cos(ang + 0.45), it.y2 - size * Math.sin(ang + 0.45)];
  return { bx, by, poly: `${nn(it.x2)},${nn(it.y2)} ${nn(p1[0])},${nn(p1[1])} ${nn(p2[0])},${nn(p2[1])}` };
}

function svgItem(it) {
  const k = it.kind, op = it.opacity ?? 1, id = ` data-id="${it.id}"`;
  const hit = (x, y, w, hh) => `<rect class="ed-hit" x="${nn(x)}" y="${nn(y)}" width="${nn(Math.max(w, 2))}" height="${nn(Math.max(hh, 2))}"/>`;
  if (k === "text") {
    const box = hit(it.x, it.y, it.w, it.h);
    if (E.editing === it.id) return `<g${id}>${box}</g>`;
    const a = ASCENT[it.font] * it.size;
    const anchor = { center: "middle", right: "end" }[it.align] || "start";
    const tx = it.align === "center" ? it.x + it.w / 2 : it.align === "right" ? it.x + it.w : it.x;
    const spans = it.lines.map((ln, n) => `<tspan x="${nn(tx)}" y="${nn(it.y + a + n * LINE * it.size)}">${esc(shown(ln))}</tspan>`).join("");
    return `<g${id} class="ed-it">${box}<text class="ed-txt" font-family="${FAMILY[it.font]}" font-size="${it.size}"${it.bold ? ' font-weight="bold"' : ""}${it.italic ? ' font-style="italic"' : ""} fill="${it.color}" text-anchor="${anchor}"${op < 1 ? ` opacity="${op}"` : ""}>${spans}</text></g>`;
  }
  if (k === "image") {
    const pv = E.previews.get(pkey(it));
    const body = pv ? `<image href="${pv.data}" x="${nn(it.x)}" y="${nn(it.y)}" width="${nn(it.w)}" height="${nn(it.h)}" preserveAspectRatio="none"${op < 1 ? ` opacity="${op}"` : ""}/>`
      : `<rect x="${nn(it.x)}" y="${nn(it.y)}" width="${nn(it.w)}" height="${nn(it.h)}" class="ed-loading"/>`;
    return `<g${id} class="ed-it">${body}${hit(it.x, it.y, it.w, it.h)}</g>`;
  }
  if (k === "rect" || k === "ellipse" || k === "whiteout") {
    const stroke = k === "whiteout" ? "" : it.stroke, fill = k === "whiteout" ? (it.fill || "#ffffff") : it.fill;
    const ins = stroke ? (it.lw || 0) / 2 : 0;
    const paint = `${fill ? `fill="${fill}"${(it.fill_opacity ?? op) < 1 ? ` fill-opacity="${it.fill_opacity ?? op}"` : ""}` : 'fill="none"'} ${stroke && it.lw ? strokeAttrs(stroke, it.lw, op) : ""}`;
    const w = Math.max(0.1, it.w - 2 * ins), hh = Math.max(0.1, it.h - 2 * ins);
    const shape = k === "ellipse"
      ? `<ellipse cx="${nn(it.x + it.w / 2)}" cy="${nn(it.y + it.h / 2)}" rx="${nn(w / 2)}" ry="${nn(hh / 2)}" ${paint}/>`
      : `<rect x="${nn(it.x + ins)}" y="${nn(it.y + ins)}" width="${nn(w)}" height="${nn(hh)}" ${paint}/>`;
    const mark = k === "whiteout" ? `<rect class="ed-wo" x="${nn(it.x)}" y="${nn(it.y)}" width="${nn(it.w)}" height="${nn(it.h)}"/>` : "";
    return `<g${id} class="ed-it">${shape}${mark}${hit(it.x, it.y, it.w, it.h)}</g>`;
  }
  if (k === "line" || k === "arrow") {
    let body;
    if (k === "arrow") {
      const a = arrowHead(it);
      body = `<line x1="${nn(it.x1)}" y1="${nn(it.y1)}" x2="${nn(a.bx)}" y2="${nn(a.by)}" ${strokeAttrs(it.stroke, it.lw || 1, op)}/><polygon points="${a.poly}" fill="${it.stroke}"${op < 1 ? ` fill-opacity="${op}"` : ""}/>`;
    } else body = `<line x1="${nn(it.x1)}" y1="${nn(it.y1)}" x2="${nn(it.x2)}" y2="${nn(it.y2)}" ${strokeAttrs(it.stroke, it.lw || 1, op)}/>`;
    const grab = `<line class="ed-hitl" x1="${nn(it.x1)}" y1="${nn(it.y1)}" x2="${nn(it.x2)}" y2="${nn(it.y2)}" stroke-width="${nn(Math.max(8 * ptPerPx(), (it.lw || 1) + 4))}"/>`;
    return `<g${id} class="ed-it">${body}${grab}</g>`;
  }
  if (k === "ink") {
    const d = it.strokes.map(smoothPath).join("");
    const [x, y, w, hh] = bbox(it);
    return `<g${id} class="ed-it"><path d="${d}" fill="none" ${strokeAttrs(it.stroke, it.lw || 2, op)}/>${hit(x, y, w, hh)}</g>`;
  }
  if (k === "check" || k === "cross") {
    const lw = it.lw || Math.max(1, Math.min(it.w, it.h) / 9), { x, y, w } = it, hh = it.h;
    const d = k === "check" ? `M${nn(x + 0.12 * w)} ${nn(y + 0.48 * hh)}L${nn(x + 0.40 * w)} ${nn(y + 0.82 * hh)}L${nn(x + 0.90 * w)} ${nn(y + 0.14 * hh)}`
      : `M${nn(x + 0.15 * w)} ${nn(y + 0.15 * hh)}L${nn(x + 0.85 * w)} ${nn(y + 0.85 * hh)}M${nn(x + 0.15 * w)} ${nn(y + 0.85 * hh)}L${nn(x + 0.85 * w)} ${nn(y + 0.15 * hh)}`;
    return `<g${id} class="ed-it"><path d="${d}" fill="none" ${strokeAttrs(it.stroke, lw, 1)}/>${hit(x, y, w, hh)}</g>`;
  }
  if (k === "highlight") {
    return `<g${id} class="ed-it ed-hlg">${it.rects.map(([x, y, w, hh]) => `<rect x="${nn(x)}" y="${nn(y)}" width="${nn(w)}" height="${nn(hh)}" fill="${it.color}" fill-opacity="${op}"/>`).join("")}</g>`;
  }
  if (k === "underline" || k === "strike") {
    return `<g${id} class="ed-it">${it.rects.map(([x, y, w, hh]) => {
      const lw = it.lw || Math.max(0.6, hh / 14);
      const yy = k === "underline" ? y + hh - lw / 2 : y + hh * 0.55;
      return `<line x1="${nn(x)}" y1="${nn(yy)}" x2="${nn(x + w)}" y2="${nn(yy)}" stroke="${it.color}" stroke-width="${nn(lw)}"/>${hit(x, y, w, hh)}`;
    }).join("")}</g>`;
  }
  if (k === "note") {
    const { x, y } = it;
    return `<g${id} class="ed-it ed-note"><title>${esc(it.text)}</title><rect x="${x}" y="${y}" width="24" height="24" rx="3" fill="${it.color}" stroke="rgba(0,0,0,.45)" stroke-width=".8"/>
      <path d="M${x + 5} ${y + 8}h14M${x + 5} ${y + 12}h14M${x + 5} ${y + 16}h9" stroke="rgba(0,0,0,.6)" stroke-width="1.4"/></g>`;
  }
  return "";
}

function handlesOf(it) {
  if (it.kind === "line" || it.kind === "arrow") return [["p1", it.x1, it.y1], ["p2", it.x2, it.y2]];
  if (it.kind === "text") { const [x, y, w, hh] = bbox(it); return [["w", x, y + hh / 2], ["e", x + w, y + hh / 2]]; }
  if (!BOXES.has(it.kind)) return [];
  const [x, y, w, hh] = bbox(it);
  return [["nw", x, y], ["n", x + w / 2, y], ["ne", x + w, y], ["e", x + w, y + hh / 2], ["se", x + w, y + hh], ["s", x + w / 2, y + hh], ["sw", x, y + hh], ["w", x, y + hh / 2]];
}
function selSVG(i) {
  const it = selected();
  if (!it || it.page !== i || E.editing === it.id) return "";
  const pp = ptPerPx(), hs = 9 * pp;
  const [x, y, w, hh] = bbox(it);
  const frame = it.kind === "line" || it.kind === "arrow" ? "" : `<rect class="ed-sel" x="${nn(x - 2 * pp)}" y="${nn(y - 2 * pp)}" width="${nn(w + 4 * pp)}" height="${nn(hh + 4 * pp)}"/>`;
  return frame + handlesOf(it).map(([n, hx, hy]) => `<rect class="ed-h" data-h="${n}" x="${nn(hx - hs / 2)}" y="${nn(hy - hs / 2)}" width="${nn(hs)}" height="${nn(hs)}"/>`).join("");
}

// ============================================================================ images
const pkey = (it) => `${it.path}|${it.remove_bg ? 1 : 0}`;
async function preview(path, removeBg) {
  const key = `${path}|${removeBg ? 1 : 0}`;
  if (E.previews.has(key)) return E.previews.get(key);
  const { job } = await UI.interactive("image_preview", { src: path, remove_bg: !!removeBg, max_px: 1200 }, "Pratinjau gambar");
  const pv = { data: job.report.data, w: job.report.w, h: job.report.h, alpha: job.report.alpha };
  E.previews.set(key, pv);
  return pv;
}
function viewCenter() {           // the page and point in the middle of what is on screen
  const sc = R.els.scroll, r = sc.getBoundingClientRect();
  const cx = r.left + r.width / 2, cy = r.top + r.height * 0.45;
  let best = R.cur, bd = 1e9;
  for (const i of [...R.visible, R.cur]) {
    const pr = R.pageEls[i] && R.pageEls[i].getBoundingClientRect();
    if (!pr) continue;
    const d = Math.max(0, pr.top - cy, cy - pr.bottom) + Math.max(0, pr.left - cx, cx - pr.right);
    if (d < bd) { bd = d; best = i; }
  }
  return { i: best, p: toPt({ clientX: cx, clientY: cy }, best) };
}
function placeBox(i, p, w, hh) {
  const [pw, ph] = dims(i);
  return { x: Math.max(4, Math.min(pw - w - 4, p.x - w / 2)), y: Math.max(4, Math.min(ph - hh - 4, p.y - hh / 2)) };
}
async function addImage(path, removeBg, asSign) {
  let pv;
  try { pv = await preview(path, removeBg); } catch (e) { return toast(e.message || "Gambar tidak bisa dibuka", "err"); }
  const { i, p } = viewCenter();
  const [pw, ph] = dims(i);
  const ar = pv.h / pv.w;
  let w = asSign ? 150 : Math.min(pw * 0.5, pv.w * 0.75);
  if (w * ar > (asSign ? 70 : ph * 0.5)) w = (asSign ? 70 : ph * 0.5) / ar;
  const hh = w * ar, at = placeBox(i, p, w, hh);
  checkpoint();
  const it = add({ kind: "image", page: i, x: at.x, y: at.y, w, h: hh, path, remove_bg: !!removeBg, opacity: 1, ar });
  setTool("select", true);
  select(it.id);
  RD.status(asSign ? "Tanda tangan ditempatkan: seret untuk memindah, tarik sudut untuk mengubah ukuran" : "Gambar ditempatkan: seret untuk memindah");
}
async function pickImage() {
  const files = await call("pick_files", "image", false);
  if (files && files[0]) addImage(files[0], false, false);
}

// ============================================================================ signature
function signDialog() {
  let saved = null;
  try { saved = S.settings.editor_signature ? JSON.parse(S.settings.editor_signature) : null; } catch (e) { saved = null; }
  return new Promise((resolve) => {
    const m = h(`<div class="modal-back"><div class="modal ed-signm" role="dialog" aria-modal="true">
      <h3>Tanda tangan</h3>
      <div class="ed-tabs"><button data-tab="draw" class="on">Gambar tanda tangan</button><button data-tab="file">Dari file gambar</button>${saved ? '<button data-tab="saved">Tersimpan</button>' : ""}</div>
      <div class="ed-tab" data-pane="draw">
        <canvas class="ed-pad" width="1040" height="360"></canvas>
        <div class="ed-padbar"><span class="muted">Tulis dengan mouse, pena, atau jari di kotak di atas.</span><span class="spacer"></span>
          ${["#000000", "#1a3d8f"].map((c, k) => `<button class="ed-sw ${k ? "" : "on"}" data-c="${c}" style="--c:${c}" title="${k ? "Biru" : "Hitam"}"></button>`).join("")}
          <select class="input" data-lw style="width:auto"><option value="2">Tipis</option><option value="3.2" selected>Sedang</option><option value="5">Tebal</option></select>
          <button class="btn small" data-x="clear">Hapus</button></div>
        <label class="check"><input type="checkbox" data-remember ${saved ? "checked" : ""}><span><span class="t">Ingat tanda tangan ini di komputer ini</span><br><span class="hint">Disimpan di folder data aplikasi agar bisa dipakai lagi. Hapus centang untuk tidak menyimpannya.</span></span></label>
      </div>
      <div class="ed-tab hidden" data-pane="file">
        <p class="muted">Pakai foto atau pindaian tanda tangan (JPG, PNG). Latar putih kertas bisa dibuat transparan agar tidak menutupi garis dan teks di bawahnya.</p>
        <label class="check"><input type="checkbox" data-bg checked><span><span class="t">Hapus latar putih</span></span></label>
        <button class="btn" data-x="pick">${icon("folder")}Pilih gambar tanda tangan…</button>
      </div>
      ${saved ? `<div class="ed-tab hidden" data-pane="saved"><div class="ed-savedsig">${sigSVG(saved)}</div>
        <div class="row"><button class="btn small danger" data-x="forget">Hapus tanda tangan tersimpan</button></div></div>` : ""}
      <div class="actions"><button class="btn" data-x="cancel">Batal</button><button class="btn primary" data-x="ok">Pasang</button></div></div></div>`);
    $("#modal-host").appendChild(m);
    const cv = $(".ed-pad", m), ctx = cv.getContext("2d");
    const strokes = [];
    let color = "#000000", lw = 3.2, cur = null, tab = "draw";
    const paint = () => {
      ctx.clearRect(0, 0, cv.width, cv.height);
      ctx.strokeStyle = "#c9ced6"; ctx.lineWidth = 2; ctx.setLineDash([10, 8]);
      ctx.beginPath(); ctx.moveTo(40, cv.height * 0.74); ctx.lineTo(cv.width - 40, cv.height * 0.74); ctx.stroke(); ctx.setLineDash([]);
      ctx.strokeStyle = color; ctx.lineWidth = lw * 2; ctx.lineCap = "round"; ctx.lineJoin = "round";
      for (const s of strokes) {
        ctx.beginPath(); ctx.moveTo(s[0][0], s[0][1]);
        if (s.length === 1) ctx.lineTo(s[0][0] + 0.1, s[0][1]);
        for (let k = 1; k < s.length - 1; k++) ctx.quadraticCurveTo(s[k][0], s[k][1], (s[k][0] + s[k + 1][0]) / 2, (s[k][1] + s[k + 1][1]) / 2);
        if (s.length > 1) ctx.lineTo(s[s.length - 1][0], s[s.length - 1][1]);
        ctx.stroke();
      }
    };
    const at = (e) => { const r = cv.getBoundingClientRect(); return [(e.clientX - r.left) / r.width * cv.width, (e.clientY - r.top) / r.height * cv.height]; };
    cv.addEventListener("pointerdown", (e) => { cv.setPointerCapture(e.pointerId); cur = [at(e)]; strokes.push(cur); paint(); });
    cv.addEventListener("pointermove", (e) => {
      if (!cur) return;
      for (const ev of (e.getCoalescedEvents ? e.getCoalescedEvents() : [e])) {
        const q = at(ev), l = cur[cur.length - 1];
        if (Math.hypot(q[0] - l[0], q[1] - l[1]) >= 1.5) cur.push(q);
      }
      paint();
    });
    cv.addEventListener("pointerup", () => { cur = null; });
    paint();
    const close = (v) => { m.remove(); resolve(v); };
    m.addEventListener("change", (e) => { if (e.target.matches("[data-lw]")) { lw = Number(e.target.value); paint(); } });
    m.addEventListener("keydown", (e) => { if (e.key === "Escape") close(null); e.stopPropagation(); });
    m.addEventListener("click", async (e) => {
      const tb = e.target.closest("[data-tab]");
      if (tb) {
        tab = tb.dataset.tab;
        $$("[data-tab]", m).forEach((b) => b.classList.toggle("on", b === tb));
        $$("[data-pane]", m).forEach((p) => p.classList.toggle("hidden", p.dataset.pane !== tab));
        $('[data-x="ok"]', m).classList.toggle("hidden", tab === "file");
        return;
      }
      const sw = e.target.closest("[data-c]");
      if (sw) { color = sw.dataset.c; $$("[data-c]", m).forEach((b) => b.classList.toggle("on", b === sw)); return paint(); }
      const x = e.target.closest("[data-x]");
      if (!x) { if (e.target === m) close(null); return; }
      const a = x.dataset.x;
      if (a === "cancel") return close(null);
      if (a === "clear") { strokes.length = 0; return paint(); }
      if (a === "forget") { await UI.saveSettings({ editor_signature: "" }); toast("Tanda tangan tersimpan dihapus"); return close(null); }
      if (a === "pick") {
        const files = await call("pick_files", "image", false);
        if (files && files[0]) close({ type: "file", path: files[0], removeBg: $("[data-bg]", m).checked });
        return;
      }
      if (a === "ok") {
        if (tab === "saved") return close({ type: "ink", sig: saved });
        if (!strokes.length) return toast("Tulis tanda tangan di kotak dulu");
        const sig = normSig(strokes, color, lw);
        const remember = $("[data-remember]", m).checked;
        UI.saveSettings({ editor_signature: remember ? JSON.stringify(sig) : "" }).catch(() => {});
        close({ type: "ink", sig });
      }
    });
  });
}
function normSig(strokes, color, lw) {   // strokes in a unit box: width 1, height = aspect
  let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
  for (const s of strokes) for (const [x, y] of s) { x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y); }
  const w = Math.max(1, x1 - x0), hh = Math.max(1, y1 - y0);
  const k = 1 / w;
  return { v: 1, color, ar: hh / w, lw: lw * 2 * k,
    strokes: strokes.map((s) => s.map(([x, y]) => [Math.round((x - x0) * k * 10000) / 10000, Math.round((y - y0) * k * 10000) / 10000])) };
}
function sigSVG(sig) {
  const W = 300, Hh = Math.max(40, W * sig.ar);
  const d = sig.strokes.map((s) => smoothPath(s.map(([x, y]) => [x * W, y * W]))).join("");
  return `<svg viewBox="-6 -6 ${W + 12} ${Hh + 12}" width="${W}" height="${Math.min(140, Hh + 12)}"><path d="${d}" fill="none" stroke="${sig.color}" stroke-width="${sig.lw * W}" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
}
async function signTool() {
  commitText();
  const res = await signDialog();
  if (!res) return;
  if (res.type === "file") return addImage(res.path, res.removeBg, true);
  const sig = res.sig, { i, p } = viewCenter();
  let w = 150;
  if (w * sig.ar > 60) w = 60 / sig.ar;
  const at = placeBox(i, p, w, w * sig.ar);
  checkpoint();
  const it = add({ kind: "ink", page: i, stroke: sig.color, lw: Math.max(0.5, sig.lw * w), opacity: 1, sign: true,
    strokes: sig.strokes.map((s) => s.map(([x, y]) => [at.x + x * w, at.y + y * w])) });
  setTool("select", true);
  select(it.id);
  RD.status("Tanda tangan ditempatkan: seret untuk memindah, tarik sudut untuk mengubah ukuran");
}

// ============================================================================ background colour (for covering text)
function sampleBg(i, x, y, w, hh) {
  const img = R.pageEls[i] && R.pageEls[i].querySelector("img");
  if (!img || !img.complete || !img.naturalWidth) return null;
  let c = E.bg.get(i);
  if (!c || c.src !== img.src) {
    const cv = document.createElement("canvas");
    cv.width = img.naturalWidth; cv.height = img.naturalHeight;
    const ctx = cv.getContext("2d", { willReadFrequently: true });
    ctx.drawImage(img, 0, 0);
    c = { cv, ctx, src: img.src };
    E.bg.set(i, c);
  }
  const [pw, ph] = dims(i), sx = c.cv.width / pw, sy = c.cv.height / ph;
  const X0 = Math.max(0, Math.floor((x - 2) * sx)), X1 = Math.min(c.cv.width - 1, Math.ceil((x + w + 2) * sx));
  const Y0 = Math.max(0, Math.floor((y - 2) * sy)), Y1 = Math.min(c.cv.height - 1, Math.ceil((y + hh + 2) * sy));
  if (X1 <= X0 || Y1 <= Y0) return null;
  const W = X1 - X0 + 1, d = c.ctx.getImageData(X0, Y0, W, Y1 - Y0 + 1).data;
  const bins = new Map();
  const put = (px, py) => {
    const o = (py * W + px) * 4, key = (d[o] >> 4) << 8 | (d[o + 1] >> 4) << 4 | (d[o + 2] >> 4);
    const b = bins.get(key) || { n: 0, r: 0, g: 0, b: 0 };
    b.n++; b.r += d[o]; b.g += d[o + 1]; b.b += d[o + 2];
    bins.set(key, b);
  };
  const Hh = Y1 - Y0 + 1;
  for (let px = 0; px < W; px++) { put(px, 0); put(px, Hh - 1); }
  for (let py = 0; py < Hh; py++) { put(0, py); put(W - 1, py); }
  let best = null;
  for (const b of bins.values()) if (!best || b.n > best.n) best = b;
  if (!best) return null;
  const hx = (v) => Math.round(v / best.n).toString(16).padStart(2, "0");
  return `#${hx(best.r)}${hx(best.g)}${hx(best.b)}`;
}

// ============================================================================ change existing text
async function retextAt(i, p) {
  commitText();
  const [w, hh] = dims(i);
  const res = await call("view_call", R.doc, "text_at", { page: i, x: p.x / w, y: p.y / hh, rot: 0 });
  if (!res.ok) return toast(res.message || "Teks tidak bisa dibaca", "err");
  if (!res.found) return RD.status("Tidak ada teks di titik ini. Halaman hasil scan perlu di-OCR dulu; atau pakai Penutup lalu Teks.");
  if (Math.abs(res.angle) > 1) return RD.status("Teks miring atau berputar belum bisa diubah langsung.");
  const [rx, ry, rw, rh] = [res.rect[0] * w, res.rect[1] * hh, res.rect[2] * w, res.rect[3] * hh];
  const before = snapshot();
  const fill = sampleBg(i, rx, ry, rw, rh) || "#ffffff";
  const cover = add({ kind: "whiteout", page: i, x: rx - 1, y: ry - 0.5, w: rw + 2, h: rh + 1, fill });
  const size = Math.max(2, Math.round(res.size * 4) / 4), font = res.family in ASCENT ? res.family : "sans";
  const t = add({ kind: "text", page: i, font, size, bold: !!res.bold, italic: !!res.italic, color: res.color || "#000000", align: "left", opacity: 1,
    x: res.base[0] * w, y: res.base[1] * hh - ASCENT[font] * size, w: 10, h: 1.25 * size, raw: res.text, lines: [res.text], cover: cover.id, orig: res.text });
  const mw = measurer(t);
  t.w = Math.min(w - t.x, Math.max(rw, mw(res.text)) + 2 * size);
  reflow(t);
  select(t.id);
  openText(t, before, true);
  RD.status(`Font asli: ${res.font || "?"} ${res.size} pt · diganti ${FAMILY[font]}${res.bold ? " tebal" : ""}${res.italic ? " miring" : ""}`);
}

// ============================================================================ inline text editing
function marginFor(font) { return -(LINE - ASCENT[font] - DESCENT[font]) / 2; }   // CSS half-leading vs PDF baseline
function placeTa(ta, it) {
  const [w, hh] = dims(it.page);
  Object.assign(ta.style, {
    left: (it.x / w * 100) + "%", top: (it.y / hh * 100) + "%", width: (it.w / w * 100) + "%",
    fontSize: `calc(var(--ph) * ${it.size / hh})`, fontFamily: `"${FAMILY[it.font]}"`, fontWeight: it.bold ? "bold" : "normal",
    fontStyle: it.italic ? "italic" : "normal", color: it.color, textAlign: it.align || "left", marginTop: marginFor(it.font) + "em",
    opacity: String(it.opacity ?? 1),
  });
  ta.style.height = "auto";
  ta.style.height = ta.scrollHeight + "px";
}
function openText(it, before, isNew) {
  if (E.ta) commitText();
  E.editing = it.id; E.sel = it.id;
  E.editBefore = before ?? snapshot(); E.editNew = !!isNew;
  E.editStart = JSON.stringify(it);
  const ta = document.createElement("textarea");
  ta.className = "ed-ta"; ta.spellcheck = false; ta.value = it.raw || "";
  ta.setAttribute("aria-label", "Isi teks");
  R.pageEls[it.page].appendChild(ta);
  E.ta = ta;
  placeTa(ta, it);
  ta.addEventListener("input", () => { it.raw = ta.value; ta.style.height = "auto"; ta.style.height = ta.scrollHeight + "px"; warnChars(ta.value); });
  ta.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape" || (ev.key === "Enter" && (ev.ctrlKey || ev.metaKey))) { ev.preventDefault(); commitText(); }
    ev.stopPropagation();
  });
  ta.addEventListener("pointerdown", (ev) => ev.stopPropagation());
  ta.focus({ preventScroll: true });
  ta.setSelectionRange(ta.value.length, ta.value.length);
  drawPage(it.page);
  props();
  if (document.activeElement !== ta) requestAnimationFrame(() => ta.focus({ preventScroll: true }));
}
let warnTimer = 0;
function warnChars(s) {
  clearTimeout(warnTimer);
  warnTimer = setTimeout(() => {
    const bad = [...new Set(Array.from(s).filter((c) => winansi(c) === "?" && c !== "?" && c !== "\n" && c !== "\r"))];
    if (bad.length) RD.status(`Karakter ${bad.slice(0, 6).join(" ")} tidak tersedia di font tersemat dan akan tampil sebagai "?"`);
  }, 400);
}
function commitText() {
  const ta = E.ta;
  if (!ta) return;
  E.ta = null;
  const it = item(E.editing);
  E.editing = null;
  ta.remove();
  if (!it) return;
  it.raw = ta.value.replace(/\s+$/, "");
  if (!it.raw.trim()) {
    // empty: a new box disappears; a changed original keeps its cover (= the old text is removed from view)
    E.items = E.items.filter((x) => x !== it);
    if (E.sel === it.id) E.sel = null;
    if (it.cover && item(it.cover)) { checkpoint(E.editBefore); RD.status("Teks asli ditutup"); }
    else if (!E.editNew) checkpoint(E.editBefore);
  } else {
    reflow(it);
    if (it.cover && it.raw === it.orig && E.editNew) {          // nothing changed: drop the cover too
      E.items = E.items.filter((x) => x !== it && x.id !== it.cover);
      E.sel = null;
    } else if (E.editNew || JSON.stringify(it) !== E.editStart) checkpoint(E.editBefore);
  }
  drawAll();
  props();
  R.els.scroll && R.els.scroll.focus({ preventScroll: true });
}

// ============================================================================ marks from a text selection
function marksFromSelection(kind) {
  const sel = window.getSelection();
  if (!sel || sel.isCollapsed || !sel.rangeCount) return false;
  const range = sel.getRangeAt(0);
  const pageOf = (n) => { const el = (n.nodeType === 1 ? n : n.parentElement)?.closest(".rd-page"); return el ? Number(el.dataset.i) : -1; };
  const a = pageOf(range.startContainer), b = pageOf(range.endContainer);
  if (a < 0 || b < 0) return false;
  const rects = [...range.getClientRects()].filter((r) => r.width > 0.8 && r.height > 0.8);
  const before = snapshot();
  let made = 0;
  for (let i = Math.min(a, b); i <= Math.max(a, b); i++) {
    const pr = R.pageEls[i].getBoundingClientRect(), [w, hh] = dims(i);
    const list = rects.filter((r) => r.left + r.width / 2 > pr.left && r.left + r.width / 2 < pr.right && r.top + r.height / 2 > pr.top && r.top + r.height / 2 < pr.bottom)
      .map((r) => [(r.left - pr.left) / pr.width * w, (r.top - pr.top) / pr.height * hh, r.width / pr.width * w, r.height / pr.height * hh]);
    const merged = mergeLines(list);
    if (!merged.length) continue;
    const pad = kind === "highlight" ? 0.18 : 0;
    const st = E.style[kind];
    add({ kind, page: i, rects: merged.map(([x, y, rw, rh]) => [nn(x), nn(y - rh * pad), nn(rw), nn(rh * (1 + 2 * pad))]), color: st.color, ...(kind === "highlight" ? { opacity: st.opacity } : {}) });
    made++;
  }
  sel.removeAllRanges();
  if (made) { checkpoint(before); drawAll(); }
  return made > 0;
}
function mergeLines(list) {         // the per-span boxes of one line become one box
  list.sort((p, q) => (p[1] + p[3] / 2) - (q[1] + q[3] / 2) || p[0] - q[0]);
  const out = [];
  for (const r of list) {
    const last = out[out.length - 1];
    if (last) {
      const cy = r[1] + r[3] / 2, lcy = last[1] + last[3] / 2, hh = Math.min(r[3], last[3]);
      const gap = r[0] - (last[0] + last[2]);
      if (Math.abs(cy - lcy) < 0.5 * hh && gap < 1.2 * Math.max(r[3], last[3]) && gap > -last[2]) {
        const x0 = Math.min(last[0], r[0]), y0 = Math.min(last[1], r[1]);
        const x1 = Math.max(last[0] + last[2], r[0] + r[2]), y1 = Math.max(last[1] + last[3], r[1] + r[3]);
        out[out.length - 1] = [x0, y0, x1 - x0, y1 - y0];
        continue;
      }
    }
    out.push([...r]);
  }
  return out;
}

// ============================================================================ pointer handling
function onDown(e) {
  if (!on() || e.button !== 0) return;
  if (e.target.closest(".ed-ta")) return;
  const pageEl = e.target.closest(".rd-page");
  if (E.ta) commitText();
  if (!pageEl) { if (E.tool === "select" && E.sel) { E.sel = null; drawAll(); props(); } return; }
  if (e.target.closest("[data-retry]")) return;
  const i = Number(pageEl.dataset.i), p = toPt(e, i), tool = E.tool;
  if (MARKS.has(tool) && e.target.closest(".rd-text span")) return;          // the browser selects the text
  e.preventDefault();
  window.getSelection()?.removeAllRanges();
  const hitEl = e.target.closest("[data-id]"), hitId = hitEl ? Number(hitEl.dataset.id) : null;
  const handle = e.target.closest(".ed-h");
  const start = (d) => {
    E.drag = { i, p0: p, moved: false, ...d };
    try { pageEl.setPointerCapture(e.pointerId); } catch (_) { /* pen lifted already: the drag still ends on pointerup */ }
  };
  if (tool === "select") {
    const it = selected();
    // a double click opens text for typing, also when it lands on one of the selection handles
    const on_ = hitId || (handle && it ? it.id : null), now = Date.now();
    const dbl = on_ && E.lastDown && E.lastDown.id === on_ && now - E.lastDown.t < 500;
    E.lastDown = on_ ? { id: on_, t: now } : null;
    if (dbl && item(on_) && (item(on_).kind === "text" || item(on_).kind === "note")) { E.lastDown = null; return editItem(item(on_)); }
    if (handle && it) return start({ type: "resize", id: it.id, h: handle.dataset.h, orig: JSON.parse(JSON.stringify(it)), shift: e.shiftKey });
    if (hitId) {
      select(hitId);
      return start({ type: "move", id: hitId, orig: JSON.parse(JSON.stringify(item(hitId))) });
    }
    if (E.sel) { E.sel = null; drawAll(); props(); }
    return;
  }
  if (tool === "retext") return retextAt(i, p);
  if (tool === "text" && hitId && item(hitId)?.kind === "text") return editItem(item(hitId));
  if (tool === "note") return addNote(i, p);
  if (tool === "ink") {
    const st = E.style.ink;
    const cont = E.inkId && item(E.inkId) && item(E.inkId).page === i && Date.now() - E.inkAt < 1500 && !item(E.inkId).sign;
    const before = snapshot();
    const it = cont ? item(E.inkId) : add({ kind: "ink", page: i, strokes: [], stroke: st.stroke, lw: st.lw, opacity: st.opacity });
    it.strokes.push([[nn(p.x), nn(p.y)]]);
    E.inkId = it.id;
    return start({ type: "ink", id: it.id, before });
  }
  const st = E.style[tool] || {};
  const temp = { kind: tool, page: i, ...JSON.parse(JSON.stringify(st)) };
  if (tool === "line" || tool === "arrow") Object.assign(temp, { x1: p.x, y1: p.y, x2: p.x, y2: p.y });
  else if (MARKS.has(tool)) temp.rects = [[p.x, p.y, 0, 0]];
  else Object.assign(temp, { x: p.x, y: p.y, w: 0, h: 0 });
  start({ type: "create", temp, before: snapshot() });
}

function onMove(e) {
  const d = E.drag;
  if (!d || !on()) return;
  const p = toPt(e, d.i);
  const dx = p.x - d.p0.x, dy = p.y - d.p0.y;
  if (!d.moved && Math.hypot(dx, dy) < 2.5 * ptPerPx()) return;
  if (!d.moved) { d.moved = true; if (d.type === "move" || d.type === "resize") d.before = snapshot(); }
  const [pw, ph] = dims(d.i);
  if (d.type === "move") {
    const it = item(d.id), o = d.orig;
    const [bx, by, bw, bh] = bbox(o);
    const mx = Math.max(-bx, Math.min(pw - bx - bw, dx)), my = Math.max(-by, Math.min(ph - by - bh, dy));
    Object.assign(it, JSON.parse(JSON.stringify(o)));
    translate(it, mx, my);
    return drawPage(d.i);
  }
  if (d.type === "resize") return resize(d, p, e.shiftKey);
  if (d.type === "ink") {
    const it = item(d.id), s = it.strokes[it.strokes.length - 1];
    for (const ev of (e.getCoalescedEvents ? e.getCoalescedEvents() : [e])) {
      const q = toPt(ev, d.i), l = s[s.length - 1];
      if (Math.hypot(q.x - l[0], q.y - l[1]) >= 0.6 * ptPerPx()) s.push([nn(q.x), nn(q.y)]);
    }
    const path = layer(d.i, true).querySelector(`[data-id="${it.id}"] path`);
    if (path) path.setAttribute("d", it.strokes.map(smoothPath).join(""));
    else drawPage(d.i);
    return;
  }
  if (d.type === "create") {
    const t = d.temp, k = t.kind;
    if (k === "line" || k === "arrow") {
      let x2 = p.x, y2 = p.y;
      if (e.shiftKey) {
        const ang = Math.round(Math.atan2(dy, dx) / (Math.PI / 4)) * (Math.PI / 4), len = Math.hypot(dx, dy);
        x2 = d.p0.x + len * Math.cos(ang); y2 = d.p0.y + len * Math.sin(ang);
      }
      t.x2 = x2; t.y2 = y2;
    } else {
      let w = dx, hh = dy;
      if (e.shiftKey || k === "check" || k === "cross") { const m = Math.max(Math.abs(w), Math.abs(hh)); w = Math.sign(w || 1) * m; hh = Math.sign(hh || 1) * m; }
      const x = Math.min(d.p0.x, d.p0.x + w), y = Math.min(d.p0.y, d.p0.y + hh);
      if (MARKS.has(k)) t.rects = [[x, y, Math.abs(w), Math.abs(hh)]];
      else Object.assign(t, { x, y, w: Math.abs(w), h: Math.abs(hh) });
    }
    const svg = layer(d.i, true);
    svg.querySelector(".ed-temp")?.remove();
    const body = k === "text" ? `<rect class="ed-sel" x="${nn(t.x)}" y="${nn(t.y)}" width="${nn(t.w)}" height="${nn(Math.max(t.h, t.size * 1.25))}"/>` : svgItem({ ...t, id: 0 });
    svg.insertAdjacentHTML("beforeend", `<g class="ed-temp">${body}</g>`);
  }
}

function resize(d, p, shift) {
  const it = item(d.id), o = d.orig, hn = d.h;
  if (hn === "p1" || hn === "p2") {
    if (hn === "p1") { it.x1 = p.x; it.y1 = p.y; } else { it.x2 = p.x; it.y2 = p.y; }
    return drawPage(d.i);
  }
  let [x0, y0, w0, h0] = bbox(o);
  let x1 = x0 + w0, y1 = y0 + h0;
  let nx0 = x0, ny0 = y0, nx1 = x1, ny1 = y1;
  if (hn.includes("w")) nx0 = Math.min(p.x, x1 - 4);
  if (hn.includes("e")) nx1 = Math.max(p.x, x0 + 4);
  if (hn.includes("n")) ny0 = Math.min(p.y, y1 - 4);
  if (hn.includes("s")) ny1 = Math.max(p.y, y0 + 4);
  if (o.kind === "text") {
    it.x = nx0; it.w = nx1 - nx0;
    reflow(it);
    return drawPage(d.i);
  }
  const keep = o.kind === "image" || o.sign || shift;
  if (keep && hn.length === 2 && w0 > 0 && h0 > 0) {        // corners keep the proportions
    const k = Math.max((nx1 - nx0) / w0, (ny1 - ny0) / h0);
    const nw = w0 * k, nh = h0 * k;
    if (hn.includes("w")) nx0 = x1 - nw; else nx1 = x0 + nw;
    if (hn.includes("n")) ny0 = y1 - nh; else ny1 = y0 + nh;
  }
  setBox(it, o, nx0, ny0, nx1 - nx0, ny1 - ny0);
  drawPage(d.i);
}

function onUp(e) {
  const d = E.drag;
  if (!d) {
    if (on() && MARKS.has(E.tool)) setTimeout(() => marksFromSelection(E.tool), 0);
    return;
  }
  E.drag = null;
  try { R.pageEls[d.i]?.releasePointerCapture(e.pointerId); } catch (_) { /* already released */ }
  if (d.type === "move" || d.type === "resize") {
    if (d.moved) checkpoint(d.before);
    drawPage(d.i); props();
    return;
  }
  if (d.type === "ink") {
    const it = item(d.id);
    E.inkAt = Date.now();
    checkpoint(d.before);
    redraw(it);
    return;
  }
  if (d.type === "create") {
    layer(d.i, true).querySelector(".ed-temp")?.remove();
    const t = d.temp, k = t.kind;
    if (k === "text") return newText(d.i, d.moved ? t : { x: d.p0.x, y: d.p0.y, w: 0 });
    if (k === "check" || k === "cross") {
      if (!d.moved || t.w < 4) Object.assign(t, { x: d.p0.x - 7, y: d.p0.y - 7, w: 14, h: 14 });
    } else if (k === "line" || k === "arrow") {
      if (Math.hypot(t.x2 - t.x1, t.y2 - t.y1) < 3) return RD.status("Seret untuk menggambar garis");
    } else if (MARKS.has(k)) {
      const [, , rw, rh] = t.rects[0];
      if (rw < 3 || rh < 3) return RD.status("Blok teks dengan mouse, atau seret area untuk disorot");
    } else if (t.w < 3 || t.h < 3) return RD.status("Seret untuk menggambar");
    const it = add(t);
    checkpoint(d.before);
    if (k === "whiteout") RD.status("Penutup hanya menutupi tampilan; teks di bawahnya tetap bisa disalin/dicari");
    select(it.id, true);
  }
}

function newText(i, box) {
  const st = E.style.text, [pw] = dims(i);
  const before = snapshot();
  const w = box.w >= 12 ? box.w : Math.max(60, Math.min(260, pw - box.x - 18));
  const t = add({ kind: "text", page: i, ...st, x: box.x, y: box.y - (box.w >= 12 ? 0 : st.size * 0.6), w, h: 1.25 * st.size, raw: "", lines: [""] });
  select(t.id, true);
  openText(t, before, true);
}
function editItem(it) {
  if (it.kind === "text") { select(it.id, true); return openText(it, snapshot(), false); }
  if (it.kind === "note") return editNote(it);
}
function noteDialog(initial) {
  return new Promise((resolve) => {
    const m = h(`<div class="modal-back"><div class="modal" role="dialog" aria-modal="true" style="width:min(520px,92vw)">
      <h3>${initial ? "Ubah catatan" : "Catatan baru"}</h3>
      <div class="mbody"><p class="muted">Disimpan sebagai komentar PDF: tampil sebagai ikon catatan dan bisa dibuka di aplikasi PDF lain.</p>
      <textarea class="input" rows="6" maxlength="20000" style="width:100%;resize:vertical"></textarea></div>
      <div class="actions"><button class="btn" data-a="no">Batal</button><button class="btn primary" data-a="yes">Simpan</button></div></div></div>`);
    const ta = $("textarea", m);
    ta.value = initial || "";
    const close = (v) => { m.remove(); resolve(v); };
    m.addEventListener("click", (e) => { const a = e.target.closest("[data-a]"); if (a) close(a.dataset.a === "yes" ? ta.value : null); else if (e.target === m) close(null); });
    m.addEventListener("keydown", (e) => {
      if (e.key === "Escape") close(null);
      if (e.key === "Enter" && e.ctrlKey) close(ta.value);
      e.stopPropagation();
    });
    $("#modal-host").appendChild(m);
    ta.focus();
  });
}
async function addNote(i, p) {
  const v = await noteDialog("");
  if (!v || !v.trim()) return;
  const before = snapshot();
  const it = add({ kind: "note", page: i, x: Math.max(0, p.x - 12), y: Math.max(0, p.y - 12), text: v.trim(), color: E.style.note.color });
  checkpoint(before);
  select(it.id, true);
}
async function editNote(it) {
  const v = await noteDialog(it.text);
  if (v === null || v === undefined) return;
  const before = snapshot();
  if (!v.trim()) { E.items = E.items.filter((x) => x !== it); E.sel = null; } else it.text = v.trim();
  checkpoint(before);
  drawAll(); props();
}

// ============================================================================ selection & properties
function select(id, quiet) {
  E.sel = id;
  drawAll();
  props();
  if (!quiet && id) RD.status(KIND_LABEL[item(id)?.kind] || "");
}
function del() {
  const it = selected();
  if (!it) return;
  const before = snapshot();
  const gone = new Set([it.id]);
  if (it.kind === "text" && it.cover) gone.add(it.cover);
  E.items = E.items.filter((x) => !gone.has(x.id));
  E.sel = null;
  checkpoint(before);
  drawAll(); props();
  RD.status(gone.size > 1 ? "Teks dan penutupnya dihapus" : "Dihapus");
}
function duplicate() {
  const it = selected();
  if (!it) return;
  const before = snapshot();
  const c = JSON.parse(JSON.stringify(it));
  delete c.cover; delete c.orig;
  translate(c, 10, 10);
  add(c);
  checkpoint(before);
  select(c.id);
}
function order(dir) {
  const it = selected();
  if (!it) return;
  const before = snapshot();
  E.items = E.items.filter((x) => x !== it);
  if (dir > 0) E.items.push(it); else E.items.unshift(it);
  checkpoint(before);
  drawAll();
}
function nudge(dx, dy) {
  const it = selected();
  if (!it) return false;
  const now = Date.now();
  if (now - E.lastInput > 800) checkpoint();
  E.lastInput = now;
  translate(it, dx, dy);
  redraw(it);
  return true;
}

function setProp(key, val, live) {
  const it = selected();
  const kind = it ? (it.sign && it.kind === "ink" ? "ink" : it.kind) : E.tool;
  if (E.style[kind]) E.style[kind][key] = val;
  if (!it) return props();
  const now = Date.now();
  if (!live || now - E.lastInput > 800) checkpoint();
  E.lastInput = now;
  it[key] = val;
  if (it.kind === "text") {
    reflow(it);
    if (E.ta && E.editing === it.id) placeTa(E.ta, it);
  }
  if (it.kind === "image" && key === "remove_bg") {
    preview(it.path, val).then(() => redraw(it)).catch((e) => toast(e.message, "err"));
  }
  redraw(it);
  if (!live) props();
}

function swatches(key, cur, list, none) {
  return `<span class="ed-sws">${none ? `<button class="ed-sw none ${!cur ? "on" : ""}" data-p="${key}" data-v="" title="Tanpa warna"></button>` : ""}${list.map((c) => `<button class="ed-sw ${cur && cur.toLowerCase() === c ? "on" : ""}" data-p="${key}" data-v="${c}" style="--c:${c}" title="${c}"></button>`).join("")}
    <input type="color" data-p="${key}" value="${cur || "#000000"}" title="Warna lain"></span>`;
}
const FMT = { pct: (v) => Math.round(v * 100) + "%", pt: (v) => nn(v) + " pt", auto: (v) => (Number(v) ? nn(v) + " pt" : "otomatis") };
function rangeCtl(key, label, val, min, max, step, fmt) {
  return `<label class="ed-rng"><span>${label}</span><input type="range" data-p="${key}" data-num data-fmt="${fmt}" min="${min}" max="${max}" step="${step}" value="${val}"><b>${FMT[fmt](val)}</b></label>`;
}
function props() {
  const bar = $("#ed-props");
  if (!bar) return;
  const it = selected();
  const kind = it ? it.kind : E.tool;
  const st = it || E.style[kind === "ink" && it && it.sign ? "ink" : kind] || {};
  let html = `<span class="ed-ctx">${esc(it ? KIND_LABEL[it.kind] + (it.sign ? " (tanda tangan)" : "") : (TOOLS.find((t) => t.id === E.tool) || {}).n || "")}</span>`;
  if (kind === "text") {
    html += `<select class="input" data-p="font">${Object.entries(FAMILY_LABEL).map(([v, l]) => `<option value="${v}" ${st.font === v ? "selected" : ""}>${l}</option>`).join("")}</select>
      <label class="ed-num"><input class="input" type="number" data-p="size" data-num min="2" max="400" step="0.5" value="${st.size}"><span>pt</span></label>
      <button class="btn ghost ed-tg ${st.bold ? "on" : ""}" data-t="bold" title="Tebal"><b>B</b></button>
      <button class="btn ghost ed-tg ${st.italic ? "on" : ""}" data-t="italic" title="Miring"><i style="font-family:Georgia,serif">I</i></button>
      ${["left", "center", "right"].map((a) => `<button class="btn ghost ed-tg ${(st.align || "left") === a ? "on" : ""}" data-p="align" data-v="${a}" title="${{ left: "Rata kiri", center: "Tengah", right: "Rata kanan" }[a]}">${icon({ left: "aleft", center: "acenter", right: "aright" }[a])}</button>`).join("")}
      ${swatches("color", st.color, INK)}${rangeCtl("opacity", "Opasitas", st.opacity ?? 1, 0.1, 1, 0.05, "pct")}`;
  } else if (kind === "ink" || kind === "line" || kind === "arrow") {
    html += swatches("stroke", st.stroke, INK) + rangeCtl("lw", "Tebal", st.lw ?? 1.5, 0.3, 12, 0.1, "pt") + rangeCtl("opacity", "Opasitas", st.opacity ?? 1, 0.1, 1, 0.05, "pct");
  } else if (kind === "rect" || kind === "ellipse") {
    html += `<span class="ed-lbl">Garis</span>${swatches("stroke", st.stroke, INK, true)}<span class="ed-lbl">Isi</span>${swatches("fill", st.fill, [...INK.slice(0, 6), "#ffd400"], true)}
      ${rangeCtl("lw", "Tebal", st.lw ?? 1.5, 0, 12, 0.1, "pt")}${rangeCtl("opacity", "Opasitas", st.opacity ?? 1, 0.1, 1, 0.05, "pct")}`;
  } else if (kind === "check" || kind === "cross") {
    html += swatches("stroke", st.stroke, INK) + rangeCtl("lw", "Tebal", st.lw ?? 0, 0, 8, 0.1, "auto");
  } else if (kind === "highlight") {
    html += swatches("color", st.color, MARK) + rangeCtl("opacity", "Kepekatan", st.opacity ?? 0.8, 0.2, 1, 0.05, "pct");
  } else if (kind === "underline" || kind === "strike") {
    html += swatches("color", st.color, ["#1565c0", "#d32f2f", "#000000", "#2e7d32"]);
  } else if (kind === "whiteout") {
    html += `<span class="ed-lbl">Warna</span>${swatches("fill", st.fill || "#ffffff", ["#ffffff", "#f3e9d2", "#000000"])}${it ? `<button class="btn small" data-x="match" title="Ambil warna kertas di sekitar penutup">${icon("picker")}Samakan dengan latar</button>` : ""}
      <span class="ed-warn" title="Penutup hanya menggambar kotak di atas halaman. Teks di bawahnya tetap ada di file dan bisa disalin atau dicari.">Hanya menutup tampilan, bukan menghapus data</span>`;
  } else if (kind === "image") {
    html += rangeCtl("opacity", "Opasitas", st.opacity ?? 1, 0.1, 1, 0.05, "pct") +
      (it ? `<label class="check ed-chk"><input type="checkbox" data-t="remove_bg" ${it.remove_bg ? "checked" : ""}><span>Hapus latar putih</span></label>` : "");
  } else if (kind === "note") {
    html += swatches("color", st.color, MARK) + (it ? `<button class="btn small" data-x="note">Ubah isi catatan</button>` : `<span class="muted">Klik di halaman untuk menempel catatan.</span>`);
  } else if (kind === "retext") {
    html += `<span class="muted">Klik baris teks: teks lama ditutup warna latar, lalu salinan yang bisa diedit muncul dengan ukuran, tebal/miring, dan warna yang sama. Hapus semua isinya untuk menghilangkan teks itu dari tampilan.</span>`;
  } else if (MARKS.has(kind) || ["ink", "rect", "ellipse", "line", "arrow", "check", "cross", "whiteout", "text"].includes(kind)) {
    /* style controls above */
  }
  if (!it && !["select", "retext", "note"].includes(kind)) { const tip = esc((TOOLS.find((t) => t.id === kind) || {}).t || ""); html += `<span class="muted ed-hint" title="${tip}">${tip}</span>`; }
  if (kind === "select" && !it) {
    html += `<span class="muted">Klik objek untuk memilih. Seret untuk memindah, tarik pegangan untuk mengubah ukuran, klik dua kali teks untuk mengetik. Delete menghapus, panah menggeser (Shift: 10 pt).</span>`;
  }
  if (it) {
    html += `<span class="spacer"></span>
      ${it.kind === "text" && !E.ta ? `<button class="btn small" data-x="edit">${icon("type")}Ketik</button>` : ""}
      <button class="btn ghost" data-x="dup" title="Duplikat (Ctrl+D)">${icon("dup")}</button>
      <button class="btn ghost" data-x="front" title="Bawa ke depan">${icon("up")}</button>
      <button class="btn ghost" data-x="back" title="Kirim ke belakang">${icon("down")}</button>
      <button class="btn ghost danger" data-x="del" title="Hapus (Delete)">${icon("trash")}</button>`;
  }
  bar.innerHTML = html;
  $$("[data-tool]", $("#ed-bar")).forEach((b) => b.classList.toggle("on", b.dataset.tool === E.tool));
  $('[data-x="undo"]', $("#ed-bar")).disabled = !E.undo.length;
  $('[data-x="redo"]', $("#ed-bar")).disabled = !E.redo.length;
}
function onProps(e, live) {
  const t = e.target;
  if (t.dataset.p && (t.tagName === "INPUT" || t.tagName === "SELECT")) {
    let v = t.value;
    if (t.dataset.num !== undefined) { v = Number(v); if (!Number.isFinite(v)) return; if (t.min) v = Math.max(Number(t.min), Math.min(Number(t.max), v)); }
    if (t.dataset.fmt && t.nextElementSibling) t.nextElementSibling.textContent = FMT[t.dataset.fmt](v);
    setProp(t.dataset.p, v, live);
  } else if (!live && t.dataset.t && t.type === "checkbox") setProp(t.dataset.t, t.checked);
}
function onPropsClick(e) {
  const b = e.target.closest("button");
  if (!b) return;
  if (b.dataset.p) return setProp(b.dataset.p, b.dataset.v);
  if (b.dataset.t) { const it = selected() || E.style[E.tool]; return setProp(b.dataset.t, !it[b.dataset.t]); }
  const x = b.dataset.x;
  if (x === "del") del();
  else if (x === "dup") duplicate();
  else if (x === "front") order(1);
  else if (x === "back") order(-1);
  else if (x === "edit") { const it = selected(); if (it) editItem(it); }
  else if (x === "note") { const it = selected(); if (it) editNote(it); }
  else if (x === "match") {
    const it = selected();
    if (!it) return;
    const c = sampleBg(it.page, it.x, it.y, it.w, it.h);
    if (c) setProp("fill", c); else toast("Halaman belum tampil penuh; coba lagi sebentar");
  }
}

// ============================================================================ toolbars
function setTool(id, quiet) {
  commitText();
  const t = TOOLS.find((x) => x !== "|" && x.id === id);
  if (!t) return;
  if (t.action) return id === "sign" ? signTool() : pickImage();
  E.tool = id;
  E.inkId = null;
  if (id !== "select" && E.sel) { E.sel = null; drawAll(); }
  R.els.rd.dataset.tool = id;
  props();
  if (!quiet) RD.status(t.t);
}
function count() {
  const c = $("#ed-count");
  if (!c) return;
  const n = E.items.length, pages = new Set(E.items.map((x) => x.page)).size;
  c.textContent = n ? `${n} suntingan · ${pages} halaman` : "Belum ada suntingan";
  c.classList.toggle("dirty", E.dirty && n > 0);
  $('[data-x="save"]', $("#ed-bar")).disabled = !n || E.saving;
  const ub = $('[data-x="undo"]', $("#ed-bar")); if (ub) ub.disabled = !E.undo.length;
  const rb = $('[data-x="redo"]', $("#ed-bar")); if (rb) rb.disabled = !E.redo.length;
}
function installBars() {
  ensureDoc();
  const rd = R.els.rd;
  rd.classList.add("editing");
  rd.dataset.tool = E.tool;
  const tools = TOOLS.map((t) => t === "|" ? '<span class="sep"></span>' :
    `<button class="btn ghost ${t.action ? "" : "ed-tool"}" data-tool="${t.id}" title="${esc(t.t)} (${t.k.toUpperCase()})">${icon(t.ic)}</button>`).join("");
  R.els.bar.insertAdjacentHTML("afterend", `<div class="ed-bar" id="ed-bar">${tools}<span class="sep"></span>
      <button class="btn ghost" data-x="undo" title="Batalkan (Ctrl+Z)">${icon("undo")}</button>
      <button class="btn ghost" data-x="redo" title="Ulangi (Ctrl+Y)">${icon("redo")}</button>
      <span class="spacer"></span>
      ${R.info.can_modify === false ? `<span class="ed-warn" title="Izin di dalam file ini menyatakan pembuatnya tidak mengizinkan perubahan. Aplikasi tetap bisa menyimpan hasil sebagai file baru; pastikan Anda berhak mengubahnya.">Pembuat PDF membatasi penyuntingan</span>` : ""}
      <span class="ed-count" id="ed-count"></span>
      <button class="btn primary" data-x="save" title="Simpan sebagai file PDF baru (Ctrl+S)">${icon("save")}Simpan PDF baru</button>
      <button class="btn" data-x="done" title="Kembali ke mode baca">Selesai</button>
    </div>
    <div class="ed-props" id="ed-props"></div>`);
  const eb = $("#ed-bar"), pb = $("#ed-props");
  eb.addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (!b) return;
    if (b.dataset.tool) return setTool(b.dataset.tool);
    const x = b.dataset.x;
    if (x === "undo") undo();
    else if (x === "redo") redo();
    else if (x === "save") save();
    else if (x === "done") { commitText(); UI.show("reader"); }
  });
  pb.addEventListener("input", (e) => onProps(e, true));
  pb.addEventListener("change", (e) => onProps(e, false));
  pb.addEventListener("click", onPropsClick);
  const pages = R.els.scroll;
  pages.addEventListener("pointerdown", onDown);
  pages.addEventListener("pointermove", onMove);
  pages.addEventListener("pointerup", onUp);
  pages.addEventListener("pointercancel", onUp);
  props();
  count();
}

// ============================================================================ saving
function toEdit(it) {
  const [w, hh] = dims(it.page);
  const keys = {
    text: ["x", "y", "w", "h", "lines", "size", "font", "bold", "italic", "color", "align", "opacity"],
    image: ["x", "y", "w", "h", "path", "remove_bg", "opacity"],
    rect: ["x", "y", "w", "h", "stroke", "fill", "lw", "opacity"], ellipse: ["x", "y", "w", "h", "stroke", "fill", "lw", "opacity"],
    line: ["x1", "y1", "x2", "y2", "stroke", "lw", "opacity"], arrow: ["x1", "y1", "x2", "y2", "stroke", "lw", "opacity"],
    ink: ["strokes", "stroke", "lw", "opacity"],
    highlight: ["rects", "color", "opacity"], underline: ["rects", "color"], strike: ["rects", "color"],
    check: ["x", "y", "w", "h", "stroke", "lw"], cross: ["x", "y", "w", "h", "stroke", "lw"],
    whiteout: ["x", "y", "w", "h", "fill"], note: ["x", "y", "text", "color"],
  }[it.kind];
  const e = { page: it.page, kind: it.kind, view: [w, hh] };
  for (const k of keys) {
    let v = it[k];
    if (v === undefined || v === null || v === "") continue;
    if (typeof v === "number") v = nn(v);
    e[k] = v;
  }
  if ((it.kind === "check" || it.kind === "cross") && !e.lw) delete e.lw;
  if ((it.kind === "rect" || it.kind === "ellipse") && !e.stroke) delete e.lw;
  if (it.kind === "ink") e.strokes = it.strokes.map((s) => s.map(([x, y]) => [nn(x), nn(y)]));
  return e;
}
async function save() {
  commitText();
  if (!E.items.length || E.saving) return;
  const bad = E.items.filter((x) => (x.kind === "rect" || x.kind === "ellipse") && !x.stroke && !x.fill);
  if (bad.length) return toast("Ada kotak/elips tanpa garis dan tanpa isi; beri warna atau hapus dulu.", "err");
  const edits = E.items.map(toEdit);
  E.saving = true; count();
  const host = R.els.main;
  const ov = h(`<div class="ed-saving"><div class="box"><div class="t">Menyimpan dan memverifikasi…</div><div class="progress"><div style="width:0%"></div></div><div class="muted m"></div></div></div>`);
  host.appendChild(ov);
  let allow = false;
  try {
    for (let attempt = 0; attempt < 2; attempt++) {
      const params = { src: R.path, edits, allow_signed: allow };
      if (R.password) params.password = R.password;
      const id = await UI.submit("edit_pdf", params, "Edit: " + R.name, "editor");
      const tick = setInterval(() => {
        const j = S.jobs.get(id);
        if (!j) return;
        $(".progress > div", ov).style.width = Math.round((j.progress || 0) * 100) + "%";
        $(".m", ov).textContent = j.message || "";
      }, 200);
      const job = await UI.waitJob(id);
      clearInterval(tick);
      if (job.status === "done") { ov.remove(); setDirty(false); return done(job); }
      const msg = (job.error && job.error.message) || job.message || "Gagal menyimpan";
      if (!allow && /tanda tangan digital/i.test(msg)) {
        ov.classList.add("hidden");
        const ok = await modal({ title: "PDF ini ditandatangani secara digital", danger: true, okText: "Tetap simpan",
          body: `<p class="muted">${esc(msg)}</p><p class="muted">Hasil disimpan sebagai file baru; file asli dan tanda tangannya tetap utuh.</p>` });
        if (!ok) { ov.remove(); return; }
        ov.classList.remove("hidden");
        allow = true;
        continue;
      }
      ov.remove();
      if (job.status === "cancelled") return toast("Penyimpanan dibatalkan");
      return modal({ title: "Gagal menyimpan", body: `<div class="callout err">${esc(msg)}</div><p class="muted">File asli tidak berubah, dan suntingan Anda masih ada di layar.</p>`, okText: "OK", cancelText: "Tutup" });
    }
  } catch (e) {
    ov.remove();
    toast(e.message || String(e), "err");
  } finally {
    E.saving = false; count();
  }
}
async function done(job) {
  const r = job.report || {};
  const out = r.output || (r.outputs || [])[0];
  const warn = (r.warnings || []).map((w) => `<div class="callout warn">${esc(w)}</div>`).join("");
  const m = h(`<div class="modal-back"><div class="modal" role="dialog" aria-modal="true" style="width:min(660px,94vw)">
    <h3>PDF baru tersimpan</h3>
    <div class="mbody"><p><b>${esc(UI.baseName(out))}</b><br><span class="faint mono" style="font-size:12px;word-break:break-all">${esc(out)}</span></p>
      <p class="muted">${r.edits} suntingan di halaman ${esc((r.pages_edited || []).join(", "))}${r.notes ? ` · ${r.notes} catatan` : ""} · ${UI.fmtBytes(r.size_out || 0)}. File asli tidak diubah.</p>
      ${warn}${r.gates ? UI.gatesHTML(r.gates) : ""}</div>
    <div class="actions"><button class="btn" data-a="stay">Lanjut menyunting</button><button class="btn" data-a="reveal">${icon("folder")}Tampilkan di folder</button>
      <button class="btn primary" data-a="open">${icon("book")}Buka hasil</button></div></div></div>`);
  $("#modal-host").appendChild(m);
  m.addEventListener("click", async (e) => {
    const b = e.target.closest("[data-a]");
    if (!b && e.target !== m) return;
    const a = b ? b.dataset.a : "stay";
    if (a === "reveal") return call("reveal", out);
    m.remove();
    if (a === "open") {
      E.items = []; E.undo = []; E.redo = []; E.sel = null; setDirty(false);
      UI.show("reader");
      RD.open(out);
    }
  });
}

// ============================================================================ keys
function onKey(e) {
  if (!on()) return false;
  if ($(".modal-back")) return false;
  const tag = (e.target.tagName || "").toLowerCase();
  const typing = tag === "input" || tag === "textarea" || tag === "select" || e.target.isContentEditable;
  if (typing) return false;
  if (E.ta) {                                   // the text box lost focus: Escape/Enter still finish it
    if (e.key === "Escape" || (e.key === "Enter" && e.ctrlKey)) { e.preventDefault(); commitText(); return true; }
    return false;
  }
  const k = e.key.toLowerCase();
  if (e.ctrlKey && !e.altKey) {
    if (k === "z" && !e.shiftKey) { e.preventDefault(); undo(); return true; }
    if (k === "y" || (k === "z" && e.shiftKey)) { e.preventDefault(); redo(); return true; }
    if (k === "s") { e.preventDefault(); save(); return true; }
    if (k === "d") { e.preventDefault(); duplicate(); return true; }
    return false;
  }
  if (e.altKey || e.metaKey) return false;
  if ((e.key === "Delete" || e.key === "Backspace") && E.sel) { e.preventDefault(); del(); return true; }
  if (e.key === "Escape") {
    if (E.sel) { E.sel = null; drawAll(); props(); return true; }
    if (E.tool !== "select") { setTool("select"); return true; }
    return false;
  }
  if (e.key === "Enter" && selected()) { editItem(selected()); e.preventDefault(); return true; }
  const step = e.shiftKey ? 10 : 1;
  const arrows = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] };
  if (arrows[e.key] && E.sel) { e.preventDefault(); return nudge(...arrows[e.key]); }
  if (TOOL_BY_KEY[k] && !e.shiftKey) { setTool(TOOL_BY_KEY[k]); return true; }
  return false;
}

// ============================================================================ wiring into the reader
R.hooks.bar.push(() => { if (S.view === "editor" && R.doc) installBars(); });
R.hooks.build.push(() => {
  if (!on()) return;
  drawAll();
  if (E.ta && E.editing) {                     // the page element was rebuilt (zoom): move the text box along
    const it = item(E.editing);
    if (it && R.pageEls[it.page]) { R.pageEls[it.page].appendChild(E.ta); placeTa(E.ta, it); E.ta.focus({ preventScroll: true }); }
  }
});
R.hooks.key.push(onKey);
R.hooks.leave.push(() => { if (S.view === "editor") commitText(); E.drag = null; });
UI.openEditor = () => UI.show("editor");
UI.editorGuard = async (path) => {
  if (!E.dirty || !E.items.length || path === E.path) return true;
  const ok = await modal({ title: "Buang suntingan?", danger: true, okText: "Buang dan buka",
    body: `<p class="muted">Ada ${E.items.length} suntingan di <b>${esc(UI.baseName(E.path))}</b> yang belum disimpan. Membuka file lain akan membuangnya.</p>` });
  if (ok) { E.items = []; E.undo = []; E.redo = []; E.sel = null; setDirty(false); }
  return !!ok;
};
UI.editor = { state: E, toEdit, wrap, setTool, save, undo, redo, select, addImage, add: (it) => { const before = snapshot(); const x = add(it); checkpoint(before); drawAll(); return x; } };
})();
