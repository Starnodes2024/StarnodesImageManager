/* SIM v2 frontend — virtualized grid, no framework, no build step. */
const $ = s => document.querySelector(s);
const escapeHtml = value => String(value).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const CELL = 180, CELL_H = 214, GAP = 12;

const state = {
  view: "all", folderId: null, collectionId: null, q: "", sort: "newest",
  filters: {}, items: [], cursor: null, total: 0, loading: false,
  selected: new Set(), lastIdx: -1, lbIdx: -1, expandedFolders: new Set(),
};
const cellCache = new Map();
const VIDEO_EXTS = new Set([".mp4", ".webm", ".mov", ".m4v", ".mkv", ".avi"]);
const AUDIO_EXTS = new Set([".wav", ".mp3", ".flac", ".opus"]);
const isVideo = it => VIDEO_EXTS.has((it.ext || "").toLowerCase());
const isAudio = it => AUDIO_EXTS.has((it.ext || "").toLowerCase());

// ---------------------------------------------------------------- api ---
async function api(path, opts = {}) {
  const r = await fetch(path, opts);
  if (!r.ok) { toast((await r.text()).slice(0, 200)); throw new Error(r.status); }
  return r.json();
}
const post = (path, body) => api(path, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});

// ----------------------------------------------------------------- i18n ---
// Translations live in /lang/<code>.json — one file per language.
// English (en.json) is the master: any key missing from the active language
// automatically falls back to it. To add a language, add one JSON file.
// To add UI text, add the key to en.json (+ translations later if wanted).
let LANG = {}, LANG_CODE = "en";

function t(key, vars) {
  let s = LANG[key];
  if (s == null) s = key;                      // last resort: show the key
  if (vars) for (const k in vars) s = s.split("{" + k + "}").join(vars[k]);
  return s;
}

// Replace all static text in the page: elements marked data-i18n (text),
// data-i18n-ph (placeholder) or data-i18n-title (tooltip).
function applyLang() {
  document.querySelectorAll("[data-i18n]").forEach(el => { el.innerHTML = t(el.dataset.i18n); });
  document.querySelectorAll("[data-i18n-ph]").forEach(el => { el.placeholder = t(el.dataset.i18nPh); });
  document.querySelectorAll("[data-i18n-title]").forEach(el => { el.title = t(el.dataset.i18nTitle); });
  document.documentElement.lang = LANG_CODE;
}

async function initLang() {
  try {
    const s = await api("/api/settings");
    LANG_CODE = s.language || "en";
  } catch (e) { /* defaults to en */ }
  let en = {};
  try { en = await (await fetch("lang/en.json")).json(); } catch (e) {}
  let mine = {};
  if (LANG_CODE !== "en") {
    try {
      const r = await fetch("lang/" + LANG_CODE + ".json");
      if (r.ok) mine = await r.json();
    } catch (e) {}
  }
  LANG = Object.assign({}, en, mine);   // English fills every gap
  applyLang();
}

function toast(msg) {
  const el = $("#toast"); el.textContent = msg; el.classList.add("show");
  clearTimeout(el._h); el._h = setTimeout(() => el.classList.remove("show"), 2600);
}

// ------------------------------------------------------------- search ---
async function loadImages(reset = true) {
  if (state.loading) return;
  state.loading = true;
  const p = new URLSearchParams();
  if (state.q) p.set("q", state.q);
  p.set("view", state.view);
  if (state.folderId) p.set("folder_id", state.folderId);
  if (state.collectionId) p.set("collection_id", state.collectionId);
  p.set("sort", state.sort);
  p.set("limit", 60);
  // A fresh view must never pair new rows with a stale cached total.
  if (reset) p.set("fresh", "1");
  if (!reset && state.cursor) p.set("cursor", state.cursor);
  const f = state.filters;
  if (f.minw) p.set("min_w", f.minw); if (f.maxw) p.set("max_w", f.maxw);
  if (f.minh) p.set("min_h", f.minh); if (f.maxh) p.set("max_h", f.maxh);
  if (f.minmb) p.set("min_size", Math.round(f.minmb * 1048576));
  if (f.model) p.set("model", f.model);
  try {
    const data = await api("/api/images?" + p);
    if (reset) { state.items = data.items; cellCache.clear(); $("#grid").innerHTML = ""; }
    else { state.items = state.items.concat(data.items); }
    state.cursor = data.cursor; state.total = data.total;
    render();
  } finally { state.loading = false; }
}

// --------------------------------------------------------------- grid ---
function render() {
  renderSidebar(); renderSelbar();
  const wrap = $("#gridwrap"), grid = $("#grid");
  const cols = Math.max(1, Math.floor((wrap.clientWidth - 20 + GAP) / (CELL + GAP)));
  const rows = Math.ceil(state.items.length / cols);
  grid.style.height = rows * (CELL_H + GAP) + "px";
  $("#empty").classList.toggle("hidden", state.items.length > 0);
  $("#count").textContent = t("status_count", {a: state.items.length.toLocaleString(), b: state.total.toLocaleString()});
  paintVisible();
}

function paintVisible() {
  const wrap = $("#gridwrap"), grid = $("#grid");
  const cols = Math.max(1, Math.floor((wrap.clientWidth - 20 + GAP) / (CELL + GAP)));
  const top = wrap.scrollTop;
  const ROW = CELL_H + GAP;
  const firstRow = Math.floor(top / ROW);
  const visibleRows = Math.ceil(wrap.clientHeight / ROW);
  // IMPORTANT: first/last are ITEM indices, not row numbers.
  // Paint a two-row margin above and below the viewport.
  const first = Math.max(0, (firstRow - 2) * cols);
  const last = Math.min(state.items.length, (firstRow + visibleRows + 2) * cols);
  // reuse cells by index key
  const seen = new Set();
  for (let i = first; i < last; i++) {
    const it = state.items[i];
    if (!it) continue;
    seen.add(i);
    let el = cellCache.get(i);
    if (!el) {
      el = document.createElement("div");
      el.className = "cell";
      el.innerHTML = `<div class="inner"><img loading="lazy"><span class="badge"></span><span class="video-badge">▶ VIDEO</span><span class="rate"></span><span class="cb"></span></div><div class="cap"></div>`;
      el.onclick = e => onCellClick(e, i);
      grid.appendChild(el);
      cellCache.set(i, el);
    }
    const row = Math.floor(i / cols), col = i % cols;
    el.style.transform = `translate(${col * (CELL + GAP)}px, ${row * (CELL_H + GAP)}px)`;
    const img = el.querySelector("img");
    // ?v=mtime busts the browser cache: a fresh/reinstalled library reuses
    // image ids, and the cached thumb of an old id would show the WRONG image.
    const src = `/api/thumb/${it.id}?v=${Math.floor(it.mtime || 0)}`;
    if (img.dataset.id != it.id + ":" + Math.floor(it.mtime || 0)) {
      img.dataset.id = it.id + ":" + Math.floor(it.mtime || 0);
      img.src = src;
    }
    const audio = isAudio(it);
    el.classList.toggle("sel", state.selected.has(it.id));
    el.classList.toggle("is-video", isVideo(it));
    el.classList.toggle("is-audio", audio);
    img.alt = it.name || "Media preview";
    const mediaBadge = el.querySelector(".video-badge");
    mediaBadge.textContent = audio
      ? `${t("lb_audio")} · ${(it.ext || "").slice(1).toUpperCase()}` : "▶ VIDEO";
    const badge = !audio && it.width ? `${it.width}×${it.height}` : "";
    el.querySelector(".badge").textContent = badge;
    el.querySelector(".badge").style.display = badge ? "" : "none";
    const rate = it.nsfw === "nsfw" ? "NSFW" : it.nsfw === "normal" ? "SFW" : "";
    const rEl = el.querySelector(".rate");
    rEl.textContent = rate; rEl.className = "rate " + (rate === "NSFW" ? "n" : "s");
    rEl.style.display = rate ? "" : "none";
    const cap = it.caption || it.gen_prompt || it.name || "";
    el.querySelector(".cap").textContent = cap;
  }
  // remove out-of-range cells
  for (const [i, el] of cellCache) {
    if (!seen.has(i)) { el.remove(); cellCache.delete(i); }
  }
  // infinite scroll - trigger when near bottom
  if (!state.loading && state.cursor && top + wrap.clientHeight > wrap.scrollHeight - 1000) {
    loadImages(false);
  }
}

function onCellClick(e, i) {
  const it = state.items[i];
  if (e.target.classList.contains("cb") || e.ctrlKey || e.metaKey) {
    toggleSel(i, e.shiftKey);
  } else if (e.shiftKey && state.lastIdx >= 0) {
    const [a, b] = [Math.min(state.lastIdx, i), Math.max(state.lastIdx, i)];
    for (let j = a; j <= b; j++) state.selected.add(state.items[j].id);
    renderSelbar();
  } else {
    openLightbox(i);
  }
}
function toggleSel(i, range) {
  const id = state.items[i].id;
  if (range && state.lastIdx >= 0) {
    const [a, b] = [Math.min(state.lastIdx, i), Math.max(state.lastIdx, i)];
    for (let j = a; j <= b; j++) state.selected.add(state.items[j].id);
  } else {
    state.selected.has(id) ? state.selected.delete(id) : state.selected.add(id);
  }
  state.lastIdx = i;
  render();
}

function renderSelbar() {
  const n = state.selected.size;
  $("#selbar").classList.toggle("hidden", n === 0);
  $("#selcount").textContent = t("sel_selected", {n});
}

// ------------------------------------------------------------ sidebar ---
const VIEWS = [
  ["all", "view_all"], ["uncaptioned", "view_uncaptioned"], ["duplicates", "view_duplicates"],
  ["large", "view_large"], ["no_meta", "view_no_meta"], ["trashed", "view_trash"],
];
function folderKey(path) {
  let key = String(path || "").replace(/\//g, "\\");
  while (key.length > 3 && key.endsWith("\\")) key = key.slice(0, -1);
  return key.toLowerCase();
}
function folderInside(path, root) {
  const parent = folderKey(root);
  const prefix = parent.endsWith("\\") ? parent : parent + "\\";
  return folderKey(path).startsWith(prefix);
}
function buildFolderTree(folders) {
  const nodes = new Map(folders.map(f => [f.id, {folder: f, children: [], total: 0}]));
  const roots = [], stack = [];
  const sorted = [...folders].sort((a, b) => folderKey(a.path).localeCompare(folderKey(b.path)));
  for (const f of sorted) {
    const node = nodes.get(f.id);
    while (stack.length && !folderInside(f.path, stack[stack.length - 1].folder.path)) stack.pop();
    if (stack.length) stack[stack.length - 1].children.push(node);
    else roots.push(node);
    stack.push(node);
  }
  const summarize = node => {
    node.total = node.folder.n + node.children.reduce((n, child) => n + summarize(child), 0);
    node.children.sort((a, b) => b.total - a.total || a.folder.name.localeCompare(b.folder.name));
    return node.total;
  };
  roots.forEach(summarize);
  roots.sort((a, b) => b.total - a.total || a.folder.name.localeCompare(b.folder.name));
  return roots;
}
function chooseFolder(folderId) {
  state.folderId = folderId; state.view = "all"; state.collectionId = null;
  state.selected.clear(); loadImages();
}
function showFolderMenu(x, y) {
  const menu = $("#folder-menu");
  menu.classList.remove("hidden");
  menu.style.left = Math.max(8, Math.min(x, window.innerWidth - menu.offsetWidth - 8)) + "px";
  menu.style.top = Math.max(8, Math.min(y, window.innerHeight - menu.offsetHeight - 8)) + "px";
}
function appendFolderNode(parent, node) {
  const f = node.folder, hasChildren = node.children.length > 0;
  const expanded = state.expandedFolders.has(f.id);
  const row = document.createElement("div");
  row.className = "vitem folder-row" + (f.id === state.folderId ? " active" : "");
  row.dataset.folderId = f.id; row.title = f.path; row.tabIndex = 0;
  const toggle = document.createElement(hasChildren ? "button" : "span");
  toggle.className = hasChildren ? "folder-toggle" : "folder-toggle-spacer";
  if (hasChildren) {
    toggle.type = "button"; toggle.textContent = expanded ? "▾" : "▸";
    toggle.title = expanded ? t("folder_collapse") : t("folder_expand");
    toggle.setAttribute("aria-label", toggle.title); toggle.setAttribute("aria-expanded", expanded);
    toggle.onclick = event => {
      event.stopPropagation();
      expanded ? state.expandedFolders.delete(f.id) : state.expandedFolders.add(f.id);
      renderSidebar();
    };
  }
  const label = document.createElement("span");
  label.className = "folder-label"; label.textContent = f.name;
  const count = document.createElement("span");
  count.className = "n"; count.textContent = node.total.toLocaleString();
  count.title = t("folder_recursive_count", {direct: f.n, total: node.total});
  row.append(toggle, label, count);
  row.onclick = () => chooseFolder(f.id);
  row.oncontextmenu = event => {
    event.preventDefault(); chooseFolder(f.id); showFolderMenu(event.clientX, event.clientY);
  };
  row.onkeydown = event => {
    if (event.key === "Enter" || event.key === " ") { event.preventDefault(); chooseFolder(f.id); }
    if (hasChildren && (event.key === "ArrowRight" || event.key === "ArrowLeft")) {
      event.preventDefault();
      event.key === "ArrowRight" ? state.expandedFolders.add(f.id) : state.expandedFolders.delete(f.id);
      renderSidebar();
    }
  };
  parent.appendChild(row);
  if (hasChildren && expanded) {
    const children = document.createElement("div");
    children.className = "folder-children";
    node.children.forEach(child => appendFolderNode(children, child));
    parent.appendChild(children);
  }
}

async function renderSidebar() {
  const views = $("#views");
  if (!views.children.length) {
    for (const [id, label] of VIEWS) {
      const d = document.createElement("div");
      d.className = "vitem"; d.dataset.view = id;
      d.innerHTML = `<span>${t(label)}</span><span class="n"></span>`;
      d.onclick = () => { state.view = id; state.folderId = null; state.collectionId = null; state.selected.clear(); loadImages(); };
      views.appendChild(d);
    }
  }
  for (const d of views.children) {
    d.classList.toggle("active", d.dataset.view === state.view && !state.folderId && !state.collectionId);
  }
  // Roots start collapsed; every level sorts by recursive media count.
  const folders = await api("/api/folders");
  const fEl = $("#folders");
  $("#btn-remove-folder").classList.toggle("hidden", !state.folderId);
  $("#btn-rename-folder").classList.toggle("hidden", !state.folderId);
  const expandedKey = [...state.expandedFolders].sort((a, b) => a - b).join(",");
  const folderSignature = state.folderId + "|" + expandedKey + "|" + folders.map(f => `${f.id}:${f.n}:${f.name}:${f.path}`).join("|");
  if (fEl.dataset.n != folderSignature) {
    fEl.dataset.n = folderSignature; fEl.innerHTML = "";
    buildFolderTree(folders).forEach(node => appendFolderNode(fEl, node));
  }
  // collections
  const cols = await api("/api/collections");
  const cEl = $("#collections");
  cEl.innerHTML = "";
  for (const c of cols) {
    const d = document.createElement("div");
    d.className = "vitem" + (c.id === state.collectionId ? " active" : "");
    d.innerHTML = `<span>📚 ${c.name}</span><span class="n">${c.n}</span>`;
    d.onclick = () => { state.collectionId = c.id; state.view = "all"; state.folderId = null; state.selected.clear(); loadImages(); };
    cEl.appendChild(d);
  }
  // stats
  const s = await api("/api/stats");
  $("#stats").innerHTML =
    `${t("stats_images", {n: s.images.toLocaleString()})} · ${(s.bytes / 1e9).toFixed(1)} GB<br>` +
    `${t("stats_captioned", {n: s.captioned.toLocaleString()})} · ${t("stats_prompt", {n: s.with_prompt.toLocaleString()})}` +
    (s.trashed ? `<br>${t("stats_trash", {n: s.trashed.toLocaleString()})}` : "");
}

// ----------------------------------------------------------- lightbox ---
function stopLightboxMedia() {
  for (const media of [$("#lb-video"), $("#lb-audio-player")]) {
    media.pause(); media.removeAttribute("src"); media.load();
  }
}
function openLightbox(i) {
  state.lbIdx = i;
  const it = state.items[i];
  const video = isVideo(it), audio = isAudio(it);
  stopLightboxMedia();
  $("#lightbox").classList.remove("hidden");
  $("#lb-img").classList.toggle("hidden", video || audio);
  $("#lb-video").classList.toggle("hidden", !video);
  $("#lb-audio").classList.toggle("hidden", !audio);
  $("#lb-video-error").classList.add("hidden");
  const src = `/api/raw/${it.id}?v=${Math.floor(it.mtime || 0)}`;
  if (video) $("#lb-video").src = src;
  else if (audio) {
    $("#lb-audio-player").src = src;
    $("#lb-audio-icon").src = `/api/thumb/${it.id}?v=${Math.floor(it.mtime || 0)}`;
  } else $("#lb-img").src = src;
  $("#lb-caption").value = it.caption || "";
  $("#lb-tags").value = it.tags || "";
  $("#lb-pos").textContent = `${i + 1} / ${state.items.length}`;
  const meta = [];
  meta.push(`<b>${escapeHtml(it.name)}</b>`);
  if (audio) meta.push(`${t("lb_audio")} · ${(it.ext || "").slice(1).toUpperCase()} · ${(it.size / 1048576).toFixed(2)} MB`);
  else meta.push(`${video ? t("lb_video") + " · " : ""}${it.width}×${it.height} · ${(it.size / 1048576).toFixed(2)} MB`);
  meta.push(`${t("lb_modified")} ${new Date(it.mtime * 1000).toLocaleString()}`);
  if (it.nsfw) meta.push(`${t("lb_rating")}: <b style="color:${it.nsfw === "nsfw" ? "#ff6b6b" : "#69f0ae"}">${it.nsfw.toUpperCase()}</b>` + (it.nsfw_score ? ` (${(it.nsfw_score*100).toFixed(0)}%)` : ""));
  if (it.gen_model) meta.push(`${t("lb_model")}: <b>${it.gen_model}</b>`);
  if (it.gen_seed != null) meta.push(`${t("lb_seed")}: <b>${it.gen_seed}</b> · ${t("lb_steps")}: ${it.gen_steps || "?"} · ${it.gen_sampler || ""}`);
  if (it.gen_prompt) meta.push(`\n<b>${t("lb_prompt")}:</b>\n${it.gen_prompt}`);
  if (it.gen_negative) meta.push(`\n<b>${t("lb_negative")}:</b>\n${it.gen_negative}`);
  $("#lb-meta").innerHTML = meta.join("<br>");
}
function closeLightbox() { stopLightboxMedia(); $("#lightbox").classList.add("hidden"); state.lbIdx = -1; }
$("#lb-video").addEventListener("error", () => {
  if ($("#lb-video").currentSrc) $("#lb-video-error").textContent = t("video_codec_error");
  $("#lb-video-error").classList.remove("hidden");
});
$("#lb-audio-player").addEventListener("error", () => {
  if ($("#lb-audio-player").currentSrc) $("#lb-video-error").textContent = t("audio_codec_error");
  $("#lb-video-error").classList.remove("hidden");
});
function lbStep(d) {
  const n = state.lbIdx + d;
  if (n < 0 || n >= state.items.length) return;
  openLightbox(n);
}

$("#lb-close").onclick = closeLightbox;
$("#lb-backdrop").onclick = closeLightbox;
$("#lb-prev").onclick = () => lbStep(-1);
$("#lb-next").onclick = () => lbStep(1);
$("#lb-save").onclick = async () => {
  const it = state.items[state.lbIdx];
  await post("/api/images/patch", {ids: [it.id], caption: $("#lb-caption").value, tags: $("#lb-tags").value});
  it.caption = $("#lb-caption").value; it.tags = $("#lb-tags").value;
  toast(t("toast_saved"));
};
$("#lb-open").onclick = () => window.open(`/api/raw/${state.items[state.lbIdx].id}`);
$("#lb-reveal").onclick = async () => {
  const it = await api(`/api/image/${state.items[state.lbIdx].id}`);
  await api("/api/open?path=" + encodeURIComponent(it.path));
};
$("#lb-trash").onclick = async () => {
  const it = state.items[state.lbIdx];
  await post("/api/images/trash", {ids: [it.id]});
  state.items.splice(state.lbIdx, 1);
  state.selected.delete(it.id);
  if (state.items.length) openLightbox(Math.min(state.lbIdx, state.items.length - 1)); else closeLightbox();
  render(); toast(t("toast_moved_trash"));
};

// -------------------------------------------------------------- dialogs ---
function dlg(title, bodyHtml, onOk) {
  $("#dlg-title").textContent = title;
  $("#dlg-body").innerHTML = bodyHtml;
  const d = $("#dlg");
  $("#dlg-ok").onclick = async event => {
    event.preventDefault();
    const button = $("#dlg-ok");
    button.disabled = true;
    try { if (await onOk() !== false) d.close("ok"); }
    finally { button.disabled = false; }
  };
  d.showModal();
}

$("#btn-add-folder").onclick = () => {
  dlg(t("dlg_add_folder"),
    `<label>${t("dlg_folder_path")}</label>
     <div style="display:flex;gap:6px">
       <input id="d-path" placeholder="D:\\Images\\AI generations" style="flex:1">
       <button type="button" id="d-browse">${t("dlg_browse")}</button>
     </div>
     <label><input type="checkbox" id="d-deep" checked> ${t("dlg_subfolders")}</label>`,
    async () => {
      const r = await post("/api/folders", {path: $("#d-path").value, deep: $("#d-deep").checked});
      toast(t("toast_indexing"));
      // jump straight into the new folder and re-render: the sidebar only
      // refreshes on render, so without this the folder seemed "missing"
      state.folderId = r.folder_id; state.view = "all"; state.collectionId = null;
      state.selected.clear();
      loadImages();
    });
  $("#d-browse").onclick = async () => {
    const btn = $("#d-browse");
    btn.disabled = true; btn.textContent = t("dlg_picking");
    try {
      const r = await post("/api/pick_folder", {});
      if (r.path) $("#d-path").value = r.path;
    } catch (e) { /* toast already shown */ }
    finally { btn.disabled = false; btn.textContent = t("dlg_browse"); }
  };
};

$("#btn-rename-folder").onclick = async () => {
  const folder = await api("/api/folders").then(list => list.find(f => f.id === state.folderId));
  if (!folder) return toast(t("toast_folder_first_rename"));
  dlg(t("dlg_rename_folder"),
    `<p class="folder-rename-path">${escapeHtml(folder.path)}</p>
     <p>${t("rename_folder_disk_note")}</p>
     <label for="d-folder-name">${t("dlg_name")}</label>
     <input id="d-folder-name" maxlength="128" value="${escapeHtml(folder.name)}" autocomplete="off">`,
    async () => {
      const name = $("#d-folder-name").value.trim();
      if (!name) { toast(t("rename_folder_empty")); return false; }
      try {
        const result = await post(`/api/folders/${folder.id}/rename`, {name});
        state.expandedFolders.add(folder.id);
        await loadImages();
        toast(t("toast_folder_renamed", {name: result.name}));
      } catch (e) { return false; }
    });
  $("#d-folder-name").focus(); $("#d-folder-name").select();
};
$("#folder-menu-rename").onclick = () => {
  $("#folder-menu").classList.add("hidden"); $("#btn-rename-folder").click();
};
$("#folder-menu-remove").onclick = () => {
  $("#folder-menu").classList.add("hidden"); $("#btn-remove-folder").click();
};
document.addEventListener("click", event => {
  if (!event.target.closest("#folder-menu") && !event.target.closest(".folder-row"))
    $("#folder-menu").classList.add("hidden");
});
document.addEventListener("keydown", event => {
  if (event.key === "Escape") $("#folder-menu").classList.add("hidden");
});
$("#folders").addEventListener("scroll", () => $("#folder-menu").classList.add("hidden"));
window.addEventListener("resize", () => $("#folder-menu").classList.add("hidden"));

$("#btn-remove-folder").onclick = async () => {
  const folder = await api("/api/folders").then(list => list.find(f => f.id === state.folderId));
  if (!folder) return toast(t("toast_folder_first_remove"));
  const safePath = escapeHtml(folder.path);
  dlg(t("dlg_remove_folder"),
    `<p><b>${safePath}</b></p><p>${t("remove_folder_question")}</p>
     <label class="remove-choice"><input type="radio" name="remove-mode" value="library" checked> ${t("remove_library_only")}</label>
     <label class="remove-choice danger-choice danger-text"><input type="radio" name="remove-mode" value="disk"> ${t("remove_disk_too")}</label>
     <div id="remove-disk-confirm" class="hidden">
       <p class="danger-text">${t("remove_disk_warning")}</p>
       <input id="d-remove-path" autocomplete="off" placeholder="${safePath}">
     </div>`,
    async () => {
      const deleteFiles = document.querySelector('input[name="remove-mode"]:checked').value === "disk";
      const confirmPath = deleteFiles ? $("#d-remove-path").value.trim() : "";
      if (deleteFiles && confirmPath !== folder.path) { toast(t("remove_path_mismatch")); return false; }
      if (deleteFiles && !confirm(t("confirm_remove_disk"))) return false;
      try {
        await post(`/api/folders/${folder.id}/remove`, {delete_files: deleteFiles, confirm_path: confirmPath});
        state.folderId = null; state.view = "all"; state.collectionId = null;
        state.selected.clear(); state.cursor = null;
        if (state.lbIdx >= 0) closeLightbox();
        await loadImages();
        toast(t(deleteFiles ? "toast_folder_deleted" : "toast_folder_removed"));
      } catch (e) { return false; }
    });
  document.querySelectorAll('input[name="remove-mode"]').forEach(radio => {
    radio.onchange = () => $("#remove-disk-confirm").classList.toggle("hidden",
      document.querySelector('input[name="remove-mode"]:checked').value !== "disk");
  });
};

$("#btn-new-collection").onclick = () => dlg(t("dlg_new_collection"),
  `<label>${t("dlg_name")}</label><input id="d-name" data-i18n-ph="dlg_name_ph" placeholder="favorites, portfolio…">`,
  () => { post("/api/images/patch", {ids: [...state.selected], add_collection: $("#d-name").value}).then(() => toast(t("toast_collection_updated"))); });

$("#btn-filters").onclick = () => $("#filters").classList.toggle("hidden");
$("#f-apply").onclick = () => {
  state.filters = {minw: $("#f-minw").value, maxw: $("#f-maxw").value,
                   minh: $("#f-minh").value, maxh: $("#f-maxh").value,
                   minmb: $("#f-minmb").value, model: $("#f-model").value,
                   nsfw: $("#f-nsfw").value};
  state.sort = $("#f-sort").value;
  loadImages();
};
$("#f-reset").onclick = () => {
  ["#f-minw", "#f-maxw", "#f-minh", "#f-maxh", "#f-minmb", "#f-model", "#f-nsfw"].forEach(s => $(s).value = "");
  state.filters = {}; loadImages();
};

// ------------------------------------------------------------ selection ---
$("#selbar").onclick = async e => {
  const act = e.target.dataset.act;
  if (!act) return;
  const ids = [...state.selected];
  if (act === "clear") { state.selected.clear(); render(); return; }
  if (act === "nsfw") {
    await post("/api/nsfw/scan", {ids});
    toast(t("toast_rating", {n: ids.length}));
    return;
  }
  if (act === "trash") {
    if (!confirm(t("confirm_trash", {n: ids.length}))) return;
    await post("/api/images/trash", {ids});
    state.items = state.items.filter(x => !state.selected.has(x.id));
    state.selected.clear(); render(); toast(t("toast_moved_trash")); return;
  }
  if (act === "tag") {
    dlg(t("dlg_add_tags"), `<label>${t("dlg_tags_label")}</label><input id="d-tags">`, () => {
      post("/api/images/patch", {ids, tags: $("#d-tags").value}); toast(t("toast_tags_set"));
    }); return;
  }
  if (act === "collect") {
    const cols = await api("/api/collections");
    const opts = cols.map(c => `<option>${c.name}</option>`).join("") + `<option value="__new">${t("dlg_new")}</option>`;
    dlg(t("dlg_add_collection"), `<select id="d-col">${opts}</select>`, async () => {
      let name = $("#d-col").value;
      if (name === "__new") name = prompt(t("dlg_collection_name"));
      if (name) await post("/api/images/patch", {ids, add_collection: name});
      toast(t("toast_added"));
    }); return;
  }
  if (act === "export") {
    dlg(t("dlg_export"), `<label>${t("dlg_dest")}</label>
      <div style="display:flex;gap:6px">
        <input id="d-dest" placeholder="C:\\export" style="flex:1">
        <button type="button" id="d-dest-browse">${t("dlg_browse")}</button>
      </div>
      <label>${t("dlg_prefix")}</label><input id="d-prefix" placeholder="gen_">
      <label><input type="checkbox" id="d-side" checked> ${t("dlg_sidecar")}</label>
      <label><input type="checkbox" id="d-zip"> ${t("dlg_zip")}</label>`,
    () => post("/api/export", {ids, dest: $("#d-dest").value, prefix: $("#d-prefix").value, sidecar: $("#d-side").checked, zip: $("#d-zip").checked})
      .then(r => toast(r.zip_path ? t("toast_zip_done", {path: r.zip_path}) : t("toast_export_done", {n: r.exported}))));
    $("#d-dest-browse").onclick = async () => {
      const btn = $("#d-dest-browse");
      btn.disabled = true; btn.textContent = t("dlg_picking");
      try {
        const r = await post("/api/pick_folder", {});
        if (r.path) $("#d-dest").value = r.path;
      } catch (e) { /* toast already shown */ }
      finally { btn.disabled = false; btn.textContent = t("dlg_browse"); }
    };
  }
};

// -------------------------------------------------------------- caption ---
$("#btn-caption").onclick = () => {
  const ids = [...state.selected];
  if (!ids.length) return toast(t("toast_select_first"));
  post("/api/caption", {ids, mode: "detailed"}); toast(t("toast_caption_queued"));
};
$("#btn-caption-folder").onclick = async () => {
  if (!state.folderId) return toast(t("toast_folder_first"));
  try {
    const d = await api(`/api/images?folder_id=${state.folderId}&limit=1`);
    const n = d.total || 0;
    if (!n) return toast(t("toast_no_folder_images"));
    if (!confirm(t("confirm_caption_all", {n: n.toLocaleString()}))) return;
    const r = await post("/api/caption", {folder_id: state.folderId, mode: "detailed"});
    toast(t("toast_caption_queued_n", {n: n.toLocaleString()}));
  } catch (e) { toast(t("toast_caption_failed")); }
};

// ---------------------------------------------------------------- input ---
let searchTimer;
$("#search").addEventListener("input", e => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => { state.q = e.target.value.trim(); loadImages(); }, 250);
});
$("#gridwrap").addEventListener("scroll", () => requestAnimationFrame(paintVisible));
window.addEventListener("resize", render);

$("#lb-img").addEventListener("load", () => {});
document.addEventListener("keydown", e => {
  if (e.target.tagName === "INPUT" || e.target.tagName === "TEXTAREA" || e.target.tagName === "SELECT") {
    if (e.key === "Escape") e.target.blur();
    return;
  }
  // Easy Housekeeping mode owns the keyboard while open
  if ($("#hk") && !$("#hk").classList.contains("hidden")) {
    if (e.key === "Escape") hkExit();
    if (e.key === "ArrowRight" || e.key === "k" || e.key === "K" || e.key === " ") { e.preventDefault(); hkKeep(); }
    if (e.key === "ArrowLeft" || e.key === "d" || e.key === "D" || e.key === "x" || e.key === "X") { e.preventDefault(); hkDelete(); }
    if (e.key === "u" || e.key === "U") { e.preventDefault(); hkUndo(); }
    return;
  }
  if ($("#lightbox") && !$("#lightbox").classList.contains("hidden")) {
    if (e.key === "Escape") closeLightbox();
    if (e.key === "ArrowLeft") lbStep(-1);
    if (e.key === "ArrowRight") lbStep(1);
    return;
  }
  if (e.key === "/") { e.preventDefault(); $("#search").focus(); }
  if (e.key === "Escape") { state.selected.clear(); render(); }
  if ((e.ctrlKey || e.metaKey) && e.key === "a") { e.preventDefault(); state.items.forEach(x => state.selected.add(x.id)); render(); }
  if (e.key === " ") { e.preventDefault(); if (state.lastIdx >= 0) toggleSel(state.lastIdx); }
  if (e.key === "x" || e.key === "Delete") {
    const ids = [...state.selected];
    if (ids.length && confirm(t("confirm_trash", {n: ids.length}))) {
      post("/api/images/trash", {ids}).then(() => { state.items = state.items.filter(x => !state.selected.has(x.id)); state.selected.clear(); render(); });
    }
  }
  if (e.key === "ArrowRight" && state.lastIdx >= 0) { state.lastIdx = Math.min(state.items.length - 1, state.lastIdx + 1); render(); }
  if (e.key === "ArrowLeft" && state.lastIdx >= 0) { state.lastIdx = Math.max(0, state.lastIdx - 1); render(); }
  if (e.key === "ArrowDown" && state.lastIdx >= 0) { state.lastIdx = Math.min(state.items.length - 1, state.lastIdx + 6); render(); }
  if (e.key === "ArrowUp" && state.lastIdx >= 0) { state.lastIdx = Math.max(0, state.lastIdx - 6); render(); }
});

// ---------------------------------------------------------- status poll ---
// Floating activity bar: shows every background job (indexing, captioning,
// metadata re-reads…) with live progress, then flashes the finished result.
const JOB_LABEL = {
  index: "job_index", reextract: "job_reextract",
  caption: "job_caption", dedupe: "job_dedupe", trash: "job_trash",
  nsfw: "job_nsfw",
};
const JOB_ICON = { index: "📂", reextract: "🔖", caption: "✨", dedupe: "♊", trash: "🗑", nsfw: "🔞" };
let lastDoneId = 0, doneHideAt = 0, firstPoll = true;
function showActivity(icon, text, pct, done) {
  const act = $("#activity");
  act.classList.remove("hidden", "done", "indet", "running");
  $("#activity-icon").textContent = icon;
  $("#activity-text").textContent = text;
  $("#activity-pct").textContent = pct || "";
  if (done) { act.classList.add("done"); $("#activity-fill").style.width = "100%"; }
  else act.classList.add("running");
}
setInterval(async () => {
  try {
    const jobs = await api("/api/jobs");
    const act = $("#activity");
    const running = jobs.find(j => j.status === "running");
    if (running) {
      doneHideAt = 0;
      const label = t(JOB_LABEL[running.kind] || running.kind);
      const pct = running.total ? Math.round(100 * running.done / running.total) : null;
      const frac = running.total ? `${running.done.toLocaleString()} / ${running.total.toLocaleString()}` : "";
      showActivity(JOB_ICON[running.kind] || "⏳", `${label} — ${running.message}`, frac);
      $("#activity-fill").style.width = (pct ?? 0) + "%";
    } else {
      // flash the newest finished job for a few seconds
      if (firstPoll) {
        firstPoll = false;
        lastDoneId = jobs.length ? jobs[0].id : 0; // don't re-announce old history on load
      }
      const fin = jobs.find(j => j.id > lastDoneId);
      if (fin && fin.status !== "running") {
        lastDoneId = fin.id;
        const ok = fin.status === "done";
        showActivity(ok ? "✅" : "❌", fin.message || t(JOB_LABEL[fin.kind] || fin.kind),
          ok ? "100%" : "", true);
        doneHideAt = Date.now() + 7000;
        // indexing finished -> new images/counts are ready: refresh the view
        if (fin.kind === "index") loadImages();
      } else if (doneHideAt && Date.now() > doneHideAt) {
        doneHideAt = 0;
        act.classList.add("hidden");
      }
    }
    const cs = await api("/api/caption/status");
    if (cs.loading) {
      const act2 = $("#activity");
      act2.classList.remove("hidden", "done", "running");
      act2.classList.add("indet");
      $("#activity-icon").textContent = "🧠";
      $("#activity-text").textContent = t("job_model_loading");
      $("#activity-pct").textContent = "";
      $("#activity-fill").style.width = ""; // let the .indet class control it
    }
  } catch {}
}, 1500);

// Startup: load language first so the first render is already localized.
(async () => { await initLang(); loadImages(); })();

// warm thumbnails a bit for smooth scrolling
setTimeout(() => post("/api/thumbs/warm", {}).catch(() => {}), 4000);


// -------------------------------------------------------------- settings ---
$("#btn-settings").onclick = async () => {
  // Load settings from API
  const s = await api("/api/settings");

  // Populate General tab
  $("#set-model").value = s.caption_model || "";
  $("#set-prompt").value = s.caption_prompt || "";
  $("#set-maxtok").value = s.caption_max_tokens || "256";
  const attention = s.caption_attention || "sdpa";
  $("#set-attention").value = attention;
  $("#set-attention").querySelector('option[value="sage"]').disabled = !s.sage_available && attention !== "sage";
  $("#sage-status").textContent = s.sage_message || "";

  // Populate Appearance tab
  const theme = s.theme || "dark";
  document.querySelector(`input[name="theme"][value="${theme}"]`).checked = true;
  $("#set-language").value = s.language || "en";

  // Load database stats
  loadDbStats();

  // Show settings page
  $("#settings-page").classList.remove("hidden");
};

$("#settings-close").onclick = () => {
  $("#settings-page").classList.add("hidden");
};

// Tab switching
$("#settings-page").querySelectorAll(".tab-btn").forEach(btn => {
  btn.onclick = () => {
    // Remove active from all tabs
    $("#settings-page").querySelectorAll(".tab-btn").forEach(b => b.classList.remove("active"));
    $("#settings-page").querySelectorAll(".tab-panel").forEach(p => p.classList.remove("active"));

    // Activate clicked tab
    btn.classList.add("active");
    const tabName = btn.dataset.tab;
    $(`#tab-${tabName}`).classList.add("active");
  };
});

// Save settings
$("#settings-save").onclick = async () => {
  try {
    // Save caption settings
    await api("/api/settings", {method: "PUT", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({key: "caption_model", value: $("#set-model").value})});
    await api("/api/settings", {method: "PUT", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({key: "caption_prompt", value: $("#set-prompt").value})});
    await api("/api/settings", {method: "PUT", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({key: "caption_max_tokens", value: $("#set-maxtok").value})});
    await api("/api/settings", {method: "PUT", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({key: "caption_attention", value: $("#set-attention").value})});

    // Save theme
    const theme = document.querySelector('input[name="theme"]:checked').value;
    await api("/api/settings", {method: "PUT", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({key: "theme", value: theme})});
    document.body.dataset.theme = theme;

    // Save language
    const language = $("#set-language").value;
    await api("/api/settings", {method: "PUT", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({key: "language", value: language})});

    toast(t("toast_settings_saved"));
    if (language !== LANG_CODE) {
      // Interface text changed — reload so every label updates.
      location.reload();
      return;
    }
    $("#settings-page").classList.add("hidden");
  } catch (e) {
    toast(t("toast_settings_failed", {err: e.message}));
  }
};

// Caption-all-uncaptioned button: save current caption settings first so the
// job uses the model/prompt the user just picked, then queue everything.
$("#set-caption-all").onclick = async () => {
  try {
    await api("/api/settings", {method: "PUT", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({key: "caption_model", value: $("#set-model").value})});
    await api("/api/settings", {method: "PUT", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({key: "caption_prompt", value: $("#set-prompt").value})});
    await api("/api/settings", {method: "PUT", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({key: "caption_max_tokens", value: $("#set-maxtok").value})});
    await api("/api/settings", {method: "PUT", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({key: "caption_attention", value: $("#set-attention").value})});
    const r = await post("/api/caption", {all: true});
    toast(r.count ? t("toast_capturing", {n: r.count}) : t("toast_nothing_to_caption"));
  } catch (e) {
    toast(t("toast_caption_failed"));
  }
  $("#settings-page").classList.add("hidden");
};

// NSFW rating button
$("#set-nsfw-all").onclick = async () => {
  const r = await post("/api/nsfw/scan", {});
  toast(r.queued ? t("toast_rating", {n: r.queued}) : t("toast_nothing_to_rate"));
  $("#settings-page").classList.add("hidden");
};

// Database stats
async function loadDbStats() {
  try {
    const s = await api("/api/db/stats");
    const sizeMB = (s.db_size / 1024 / 1024).toFixed(2);
    $("#stat-db-size").textContent = `${sizeMB} MB`;
    $("#stat-n-images").textContent = s.n_images.toLocaleString();
    $("#stat-n-folders").textContent = s.n_folders.toLocaleString();
  } catch (e) {
    console.error("Failed to load DB stats:", e);
  }
}

function showDbMessage(msg, type) {
  const el = $("#db-message");
  el.textContent = msg;
  el.className = `db-message ${type}`;
  setTimeout(() => el.classList.add("hidden"), 5000);
}

// Database actions
$("#db-backup").onclick = async () => {
  try {
    showDbMessage(t("msg_creating_backup"), "success");
    const r = await post("/api/db/backup", {});
    showDbMessage(t("msg_backup_done", {path: r.backup_path}), "success");
  } catch (e) {
    showDbMessage(t("msg_backup_failed", {err: e.message}), "error");
  }
};

$("#db-import").onclick = async () => {
  if (!confirm(t("confirm_import"))) return;
  try {
    showDbMessage(t("msg_opening_picker"), "success");
    const r = await post("/api/db/import", {});
    if (r.ok) {
      showDbMessage(r.message || t("toast_settings_saved"), "success");
      setTimeout(() => location.reload(), 2000);
    } else {
      showDbMessage(r.message || t("msg_import_cancelled"), "error");
    }
  } catch (e) {
    showDbMessage(t("msg_import_failed", {err: e.message}), "error");
  }
};

$("#db-optimize").onclick = async () => {
  try {
    showDbMessage(t("msg_optimizing"), "success");
    const r = await post("/api/db/optimize", {});
    showDbMessage(r.message || t("msg_optimize_done"), "success");
  } catch (e) {
    showDbMessage(t("msg_optimize_failed", {err: e.message}), "error");
  }
};

$("#db-clear").onclick = async () => {
  if (!confirm(t("confirm_clear1"))) return;
  if (!confirm(t("confirm_clear2"))) return;
  try {
    const r = await post("/api/db/clear", {});
    showDbMessage(r.message || t("msg_cleared"), "success");
    setTimeout(() => location.reload(), 2000);
  } catch (e) {
    showDbMessage(t("msg_clear_failed", {err: e.message}), "error");
  }
};

// Load theme on page startup
(async () => {
  try {
    const s = await api("/api/settings");
    const theme = s.theme || "dark";
    document.body.dataset.theme = theme;
  } catch (e) {
    console.error("Failed to load theme:", e);
  }
})();

// ================================================= Easy Housekeeping =====
// Fast Tinder-style clean-up mode: pick a folder, then flip through images
// one by one. KEEP advances, DELETE removes it (DB + disk) instantly, and
// UNDO LAST restores the previous delete.
const hk = {
  active: false, folderId: null, folderPath: "",
  items: [], idx: 0, kept: 0, deleted: 0, total: 0,
  busy: false, started: 0,
};

async function hkLoadFolder(folderId) {
  // fetch all images in this folder (paginated internally)
  hk.items = []; hk.idx = 0; hk.kept = 0; hk.deleted = 0; hk.busy = false;
  hk.folderId = folderId;
  let cursor = null;
  do {
    const p = new URLSearchParams({view: "all", folder_id: folderId, sort: "name"});
    if (cursor) p.set("cursor", cursor);
    const data = await api("/api/images?" + p.toString());
    hk.items = hk.items.concat(data.items);
    cursor = data.cursor;
  } while (cursor);
  hk.total = hk.items.length;
  hk.started = Date.now();
  if (!hk.items.length) {
    toast(t("hk_empty_folder"));
    hkExit();
    return;
  }
  $("#hk").classList.remove("hidden");
  hk.active = true;
  hkShow();
}

function hkShow() {
  if (hk.idx >= hk.items.length) { hkFinish(true); return; }
  const it = hk.items[hk.idx];
  const image = $("#hk-img"), video = $("#hk-video"), audio = $("#hk-audio-player");
  for (const media of [video, audio]) {
    media.pause(); media.removeAttribute("src"); media.load();
  }
  const isAud = isAudio(it), isVid = isVideo(it);
  const src = `/api/raw/${it.id}?v=${Math.floor(it.mtime || 0)}`;
  image.classList.toggle("hidden", isVid || isAud);
  video.classList.toggle("hidden", !isVid);
  $("#hk-audio").classList.toggle("hidden", !isAud);
  if (isVid) {
    image.removeAttribute("src"); video.src = src;
  } else if (isAud) {
    image.removeAttribute("src"); audio.src = src;
    $("#hk-audio-icon").src = `/api/thumb/${it.id}?v=${Math.floor(it.mtime || 0)}`;
  } else {
    image.src = src;
  }
  const dimensions = isAud ? (it.ext || "").slice(1).toUpperCase() : `${it.width}×${it.height}`;
  $("#hk-name").textContent = `${it.name}  ·  ${dimensions}  ·  ${(it.size/1048576).toFixed(2)} MB`;
  $("#hk-left").textContent = (hk.items.length - hk.idx).toLocaleString();
  $("#hk-kept").textContent = hk.kept.toLocaleString();
  $("#hk-del").textContent = hk.deleted.toLocaleString();
  const pct = hk.total ? Math.round(100 * hk.idx / hk.total) : 0;
  $("#hk-progress-fill").style.width = pct + "%";
  $("#hk-undo").disabled = hk.deleted === 0;
  $("#hk-finish").disabled = false;
}

async function hkKeep() {
  if (hk.busy || hk.idx >= hk.items.length) return;
  hk.busy = true;
  hkFlash("keep");
  hk.kept++;
  hk.idx++;
  setTimeout(() => { hkShow(); hk.busy = false; }, 120); // small delay so the flash is visible
}

async function hkDelete() {
  if (hk.busy || hk.idx >= hk.items.length) return;
  hk.busy = true;
  const it = hk.items[hk.idx];
  try {
    const r = await post("/api/hk/delete", {ids: [it.id]});
    if (r.deleted) {
      hkFlash("del");
      hk.deleted++;
      hk.idx++;
      setTimeout(hkShow, 120);
    } else {
      // file/row already gone — just skip
      hk.idx++;
      hkShow();
    }
  } catch (e) {
    toast(t("hk_delete_failed", {err: e.message}));
  } finally {
    hk.busy = false;
  }
}

async function hkUndo() {
  if (hk.busy || hk.deleted === 0) return;
  hk.busy = true;
  try {
    const r = await api("/api/hk/undo");
    if (r.restored) {
      // re-insert at the front of the queue and jump back to it
      hk.items.unshift(r.restored);
      hk.idx = 0;
      hk.deleted--;
      hkShow();
      toast(t("hk_undo_done"));
    }
  } catch (e) {
    toast(e.status === 404 ? t("hk_undo_nothing") : t("hk_undo_failed", {err: e.message}));
  } finally {
    hk.busy = false;
  }
}

function hkFlash(kind) {
  const stage = document.querySelector(".hk-stage");
  const el = document.createElement("div");
  el.className = `hk-flash hk-flash-${kind}`;
  stage.appendChild(el);
  setTimeout(() => el.remove(), 400);
}

function hkFinish(complete) {
  const secs = Math.round((Date.now() - hk.started) / 1000);
  toast(complete
    ? t("hk_done_all", {kept: hk.kept, del: hk.deleted, secs})
    : t("hk_done_partial", {kept: hk.kept, del: hk.deleted}));
  hkExit(true);
}

function hkExit(skipToast) {
  hk.active = false;
  for (const media of [$("#hk-video"), $("#hk-audio-player")]) {
    media.pause(); media.removeAttribute("src"); media.load();
  }
  $("#hk-img").removeAttribute("src");
  $("#hk").classList.add("hidden");
  // Refresh the grid so deleted images disappear.
  loadImages();
}

// --- button wiring ---
$("#btn-housekeeping").onclick = async () => {
  if (hk.active) return;
  // If a folder is already selected in the sidebar, offer to use it directly.
  if (state.folderId) {
    const f = await api("/api/folders").then(list => list.find(x => x.id === state.folderId));
    if (f) { hkLoadFolder(f.id); return; }
  }
  // Otherwise ask for a folder (with native picker)
  dlg(t("hk_pick_folder_title"),
    `<label>${t("dlg_folder_path")}</label>
     <div style="display:flex;gap:6px">
       <input id="hk-path" placeholder="D:\Images\AI generations" style="flex:1">
       <button type="button" id="hk-browse">${t("dlg_browse")}</button>
     </div>`,
    async () => {
      const path = $("#hk-path").value.trim();
      if (!path) { toast(t("hk_no_path")); return false; }
      // add + index if unknown; the API now returns the folder id right away
      let folderId = null;
      try {
        const r = await post("/api/folders", {path, deep: true});
        folderId = r.folder_id;
      } catch (e) {
        // maybe already indexed — try to find it
        const folders = await api("/api/folders");
        const f = folders.find(x => x.path && x.path.toLowerCase() === path.toLowerCase());
        if (f) folderId = f.id;
      }
      if (!folderId) { toast(t("hk_folder_not_found")); return false; }
      hkLoadFolder(folderId);
    });
  $("#hk-browse").onclick = async () => {
    const btn = $("#hk-browse");
    btn.disabled = true; btn.textContent = t("dlg_picking");
    try {
      const r = await post("/api/pick_folder", {});
      if (r.path) $("#hk-path").value = r.path;
    } catch (e) { /* toast already shown */ }
    finally { btn.disabled = false; btn.textContent = t("dlg_browse"); }
  };
};

$("#hk-keep").onclick = hkKeep;
$("#hk-delete").onclick = hkDelete;
$("#hk-undo").onclick = hkUndo;
$("#hk-exit").onclick = () => hkExit();
$("#hk-finish").onclick = () => hkFinish(false);
$("#hk-skip-folder").onclick = async () => {
  hkExit(true);
  setTimeout(() => $("#btn-housekeeping").click(), 150);
};

// ------------------------------------------------------------- lifecycle ---
// Heartbeat: while a browser tab is open we ping the server every 5 s. Close
// the browser and the server shuts itself down after a grace period (never
// during a running background job) - no leftover python process.
fetch("/api/heartbeat", {method: "POST"}).catch(() => {});
setInterval(() => { fetch("/api/heartbeat", {method: "POST"}).catch(() => {}); }, 5000);

// Quit button: stop the local server and show a clear "closed" screen.
$("#btn-quit").onclick = async () => {
  if (!confirm(t("confirm_quit"))) return;
  try { await post("/api/shutdown", {}); } catch (e) { /* server already gone */ }
  document.body.innerHTML =
    `<div style="display:flex;flex-direction:column;align-items:center;justify-content:center;` +
    `height:100vh;gap:14px;font-family:'Segoe UI',sans-serif;background:#1b1630;color:#cfc9e8;text-align:center">` +
    `<img src="assets/app-icon-512.png" style="width:96px;border-radius:22px">` +
    `<h2 style="margin:0">${t("quit_closed")}</h2>` +
    `<p style="opacity:.75;max-width:420px">${t("quit_close_tab")}</p></div>`;
};
