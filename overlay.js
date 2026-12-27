// Visual HTML 3-Zone Live-Room Scene Editor + Real-Time OBS Renderer

const params = new URLSearchParams(window.location.search);
const IS_EDIT = params.get("edit") === "1";
const SOLO_BUBBLE_ID = IS_EDIT ? "" : (params.get("bubble") || "").trim();
const SOLO_SCENE_ID = IS_EDIT ? "" : (params.get("scene") || "").trim();
const SOLO_FIT = (params.get("fit") || "box").trim().toLowerCase() === "stage" ? "stage" : "box";
const IS_PREVIEW = params.get("preview") === "1";
const IS_SOLO_BUBBLE = Boolean(SOLO_BUBBLE_ID);

if (IS_EDIT) {
  document.body.classList.add("is-edit", "edit-mode");
}
if (IS_SOLO_BUBBLE) {
  document.body.classList.add("solo-bubble-mode", SOLO_FIT === "stage" ? "solo-fit-stage" : "solo-fit-box");
  document.title = `Seven 独立气泡源 · ${SOLO_BUBBLE_ID}`;
}

const $ = (id) => document.getElementById(id);

const FONT_OPTIONS = [
  { id: "yahei", label: "微软雅黑", css: "'Microsoft YaHei', sans-serif" },
  { id: "noto_sans", label: "思源黑体", css: "'Noto Sans SC', 'Microsoft YaHei', sans-serif" },
  { id: "dengxian", label: "等线", css: "'DengXian', 'Microsoft YaHei', sans-serif" },
  { id: "heiti", label: "黑体", css: "'SimHei', sans-serif" },
  { id: "yu_gothic", label: "游黑 (日系)", css: "'Yu Gothic UI', 'Yu Gothic', 'Noto Sans JP', sans-serif" },
  { id: "meiryo", label: "Meiryo (日系)", css: "'Meiryo', 'Noto Sans JP', sans-serif" },
  { id: "noto_serif", label: "思源宋体", css: "'Noto Serif SC', 'SimSun', serif" },
  { id: "noto_serif_heavy", label: "思源特粗宋", css: "'思源宋体 CN Heavy', 'Noto Serif SC', serif" },
  { id: "stzhongsong", label: "华文中宋", css: "'STZhongsong', '华文中宋', 'SimSun', serif" },
  { id: "songti", label: "宋体", css: "'SimSun', 'Songti SC', serif" },
  { id: "yu_mincho", label: "游明朝 (日系)", css: "'Yu Mincho', 'Noto Serif JP', serif" },
  { id: "kaiti", label: "楷体", css: "'KaiTi', 'STKaiti', serif" },
  { id: "stxingkai", label: "华文行楷", css: "'STXingkai', '华文行楷', 'KaiTi', serif" },
  { id: "stxinwei", label: "华文新魏", css: "'STXinwei', '华文新魏', 'KaiTi', serif" },
  { id: "lisu", label: "隶书", css: "'LiSu', 'STLiti', '隶书', serif" },
  { id: "fangsong", label: "仿宋", css: "'FangSong', 'STFangsong', serif" },
  { id: "fzshuti", label: "方正舒体", css: "'FZShuTi', '方正舒体', 'KaiTi', cursive" },
  { id: "youyuan", label: "幼圆", css: "'YouYuan', '幼圆', sans-serif" },
  { id: "sthupo", label: "华文琥珀", css: "'STHupo', '华文琥珀', sans-serif" },
  { id: "stcaiyun", label: "华文彩云", css: "'STCaiyun', '华文彩云', sans-serif" },
  { id: "mono", label: "等宽代码 (Consolas)", css: "'Consolas', 'JetBrains Mono', monospace" },
  { id: "georgia", label: "电影衬线 (Georgia)", css: "'Georgia', 'Palatino Linotype', serif" },
];

const FONT_MAP = Object.fromEntries(FONT_OPTIONS.map((f) => [f.id, f.css]));

function resolveFontFamily(item) {
  const custom = (item?.customFont || "").trim();
  if (custom) {
    const safe = custom.replace(/["'<>]/g, "");
    return `'${safe}', 'Microsoft YaHei', sans-serif`;
  }
  return FONT_MAP[item?.fontFamily || "yahei"] || FONT_MAP.yahei;
}

function populateFontSelects() {
  ["insp-w-font", "insp-t-font"].forEach((sid) => {
    const sel = $(sid);
    if (!sel) return;
    sel.innerHTML = "";
    FONT_OPTIONS.forEach((f) => {
      const opt = document.createElement("option");
      opt.value = f.id;
      opt.textContent = f.label;
      sel.appendChild(opt);
    });
  });
}

const WIDGET_TYPES = new Set(["danmaku", "music", "clock", "marquee", "embed", "visualizer", "speech_bubble"]);

const STICKER_LIBRARY = [
  { label: "红柄黑键", src: "/overlay_assets/black_key.png", w: 9.5 },
  { label: "暗红黑键", src: "/overlay_assets/black_key_crimson.png", w: 4.5 },
  { label: "大盛咖喱", src: "/overlay_assets/curry_rice.png", w: 10.2 },
  { label: "希耶尔", src: "/overlay_assets/ciel_sensei_logo.png", w: 7.2 },
  { label: "微光满月", src: "/overlay_assets/moon_glow.png", w: 14.0 },
  { label: "雪花角花", src: "/overlay_assets/corner_ornament.png", w: 8.0 },
  { label: "分隔花边", src: "/overlay_assets/divider_ornament.png", w: 22.0 },
  { label: "下播插图", src: "/overlay_assets/brb_ending.png", w: 28.0 },
  { label: "Seven徽标", src: "/overlay_assets/ref_tsuki/seven_anime_logo.png", w: 14.0 },
  { label: "苍蓝满月", src: "/overlay_assets/ref_tsuki/vfx_blue_moon_sphere.png", w: 15.0 },
  { label: "蓝宝石晶", src: "/overlay_assets/ref_tsuki/vfx_sapphire_crystal.png", w: 6.5 },
  { label: "圣典剑刃", src: "/overlay_assets/ref_tsuki/weapon_scripture_blade_alt.png", w: 16.0 },
  { label: "十字黑键", src: "/overlay_assets/ref_tsuki/weapon_black_key_cross.png", w: 8.0 },
  { label: "魔导齿轮", src: "/overlay_assets/ref_tsuki/vfx_magic_gear.png", w: 12.0 },
  { label: "罗马时钟", src: "/overlay_assets/ref_tsuki/vfx_clock_roman.png", w: 12.0 },
  { label: "月夜吊坠", src: "/overlay_assets/tsuki_ciel_emblem.png", w: 8.0 },
];

let scenesConfig = {
  activeScene: "art",
  danmaku: { roomId: "", enabled: true, showEnter: true, fontSize: 13 },
  scenes: {},
};
let danmakuItems = [];
let musicState = { title: "", artist: "", status: "Stopped", source: "", cover: "" };
let streamStartMs = Date.now();
let selectedItemId = null;
let uploadTarget = "item";
let activeBgZone = "sidebar";
let saveTimer = null;
let inFlightSaves = 0;
let pendingDirty = false;
let lastKnownScenesVersion = 0;
let undoStack = [];

function pushUndo() {
  if (!IS_EDIT) return;
  try {
    const snap = JSON.stringify(scenesConfig.scenes || {});
    if (undoStack.length && undoStack[undoStack.length - 1] === snap) return;
    undoStack.push(snap);
    if (undoStack.length > 40) undoStack.shift();
  } catch (_) {}
}

function undoLast() {
  if (!IS_EDIT || !undoStack.length) {
    showEditorToast("没有可撤销的操作");
    return;
  }
  try {
    const prev = JSON.parse(undoStack.pop());
    scenesConfig.scenes = prev;
    if (!scenesConfig.scenes[scenesConfig.activeScene]) {
      scenesConfig.activeScene = Object.keys(scenesConfig.scenes)[0] || "art";
    }
    selectedItemId = null;
    selectItem(null);
    syncEditorSidebar();
    renderStage();
    scheduleSave();
    showEditorToast("已撤销上一步");
  } catch (_) {}
}

function applyZoneBackdrop(el, bgVal, styleObj) {
  if (!el) return;
  const st = styleObj || { blur: 0, brightness: 100, opacity: 1.0 };
  if (bgVal && bgVal.startsWith("color:")) {
    el.style.backgroundImage = "none";
    el.style.background = bgVal.slice(6);
  } else if (bgVal) {
    el.style.background = "";
    el.style.backgroundImage = `url("${bgVal}")`;
  } else {
    el.style.background = "";
    el.style.backgroundImage = "none";
  }
  const blur = Number(st.blur || 0);
  const bright = Number(st.brightness ?? 100);
  el.style.filter = blur > 0 || bright !== 100 ? `blur(${blur}px) brightness(${bright}%)` : "";
  el.style.opacity = String(st.opacity ?? 1.0);
}

function normalizeMusicTheme(t) {
  if (t === "np_float" || t === "np_pure" || t === "np_capsule" || t === "np_ambient") return t;
  if (t === "np_vinyl") return "np_float";
  if (t === "np_pill") return "np_capsule";
  return "np_ambient";
}

function _hexToRgba(hex, alpha = 0.72) {
  const s = String(hex || "#12141c").trim().replace(/^#/, "");
  if (!/^[0-9a-fA-F]{6}$/.test(s)) return `rgba(18, 20, 28, ${alpha})`;
  const r = parseInt(s.slice(0, 2), 16);
  const g = parseInt(s.slice(2, 4), 16);
  const b = parseInt(s.slice(4, 6), 16);
  return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}

const VIZ_BANDS = 32;
const _vizTarget = new Float32Array(VIZ_BANDS);
const _vizCurr = new Float32Array(VIZ_BANDS);
const _vizPeaks = new Float32Array(VIZ_BANDS);
let _vizActive = false;
let _vizLastPacketTs = 0;

function updateAudioSpectrum(spec) {
  const raw = Array.isArray(spec?.bars) ? spec.bars : [];
  _vizActive = Boolean(spec?.active);
  _vizLastPacketTs = performance.now();
  if (!raw.length) {
    _vizTarget.fill(0);
    return;
  }
  for (let i = 0; i < VIZ_BANDS; i++) {
    const srcIdx = Math.min(raw.length - 1, Math.floor((i / VIZ_BANDS) * raw.length));
    _vizTarget[i] = Math.max(0, Math.min(1, Number(raw[srcIdx] || 0)));
  }
}

function reportOverlayDebug(event, detail = null) {
  try {
    fetch("/api/debug/log", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        source: IS_EDIT ? "editor" : "overlay",
        event,
        detail,
      }),
    }).catch(() => {});
  } catch (_) {}
}

window.addEventListener("error", (e) => {
  reportOverlayDebug("window_error", {
    msg: String(e.message || ""),
    file: String(e.filename || ""),
    line: e.lineno || 0,
    col: e.colno || 0,
  });
});

window.addEventListener("unhandledrejection", (e) => {
  reportOverlayDebug("unhandled_rejection", {
    reason: String(e.reason?.message || e.reason || ""),
  });
});

let stageScale = 1.0;

function updateStageScale() {
  if (IS_SOLO_BUBBLE && SOLO_FIT === "box") {
    stageScale = 1.0;
    return;
  }
  const vp = $("stage-viewport");
  const scaleBox = $("stage-scale-box");
  const stage = $("stage");
  if (!vp || !scaleBox || !stage) return;
  const cs = window.getComputedStyle(vp);
  const padX = (parseFloat(cs.paddingLeft) || 0) + (parseFloat(cs.paddingRight) || 0);
  let padTop = parseFloat(cs.paddingTop) || 0;
  let padBottom = parseFloat(cs.paddingBottom) || 0;
  if (IS_EDIT) {
    if (vp.classList.contains("has-inspector")) {
      padTop = 10;
      const targetPad = parseFloat(vp.style.getPropertyValue("--inspector-pad"));
      if (Number.isFinite(targetPad) && targetPad > 0) padBottom = targetPad;
    } else {
      padTop = 16;
      padBottom = 22;
    }
  }
  const padY = padTop + padBottom;
  const rawW = vp.clientWidth - padX;
  const rawH = vp.clientHeight - padY;
  if (rawW <= 0 || rawH <= 0) {
    reportOverlayDebug("stage_zero_viewport", { clientW: vp.clientWidth, clientH: vp.clientHeight, hidden: document.hidden });
    return;
  }
  const availW = Math.max(160, rawW);
  const availH = Math.max(90, rawH);
  const nextScale = Math.max(0.12, Math.min(availW / 1920, availH / 1080));
  if (!Number.isFinite(nextScale) || nextScale <= 0) {
    reportOverlayDebug("stage_invalid_scale", { availW, availH, nextScale });
    return;
  }
  stageScale = nextScale;
  scaleBox.style.width = `${Math.round(1920 * stageScale)}px`;
  scaleBox.style.height = `${Math.round(1080 * stageScale)}px`;
  stage.style.transform = `scale(${stageScale})`;
  document.documentElement.style.setProperty("--stage-scale-inv", (1 / stageScale).toFixed(3));
}

function _resizeCanvasHiDPI(canvas, nowMs = 0) {
  // Cache clientWidth/clientHeight to avoid triggering layout reflow on every animation frame
  if (!canvas._szTs || nowMs - canvas._szTs > 900 || !canvas._cw || !canvas._ch) {
    canvas._cw = Math.max(1, Math.round(canvas.clientWidth || 160));
    canvas._ch = Math.max(1, Math.round(canvas.clientHeight || 32));
    canvas._szTs = nowMs || performance.now();
  }
  const w = canvas._cw;
  const h = canvas._ch;
  // In OBS broadcast mode (!IS_EDIT), stage is native 1920x1080 -> 1x DPR avoids 4x GPU fill overhead
  const dpr = IS_EDIT ? Math.min(window.devicePixelRatio || 1, 1.5) : 1;
  const pw = Math.round(w * dpr);
  const ph = Math.round(h * dpr);
  if (canvas.width !== pw || canvas.height !== ph) {
    canvas.width = pw;
    canvas.height = ph;
  }
  return { w, h, dpr };
}

function _drawBarsCanvas(ctx, w, h, bars, peaks, accent, gain) {
  const n = bars.length;
  const gap = Math.max(1.5, w * 0.012);
  const barW = Math.max(2, (w - gap * (n - 1)) / n);
  const isDefaultGold = !accent || accent.toLowerCase() === "#f5d08a" || accent.toLowerCase() === "#f3c969";
  const grad = ctx.createLinearGradient(0, h, 0, 0);
  if (isDefaultGold) {
    grad.addColorStop(0, "#2956e0");
    grad.addColorStop(0.45, "#69b6ff");
    grad.addColorStop(0.82, "#f3c969");
    grad.addColorStop(1, "#ffffff");
  } else {
    grad.addColorStop(0, "#1e42b8");
    grad.addColorStop(0.35, accent);
    grad.addColorStop(0.85, "#f3c969");
    grad.addColorStop(1, "#ffffff");
  }

  ctx.save();
  if (IS_EDIT) {
    ctx.shadowColor = isDefaultGold ? "#69b6ff" : accent;
    ctx.shadowBlur = Math.min(10, h * 0.24);
  }
  for (let i = 0; i < n; i++) {
    const v = Math.max(0.04, Math.min(1.0, bars[i] * gain));
    const bh = Math.max(2, v * (h - 4));
    const x = i * (barW + gap);
    const y = h - bh;
    const r = Math.min(barW * 0.5, 4);
    ctx.fillStyle = grad;
    ctx.beginPath();
    ctx.roundRect ? ctx.roundRect(x, y, barW, bh, [r, r, 1, 1]) : ctx.rect(x, y, barW, bh);
    ctx.fill();

    // Floating Peak Hold dot (warm gold -> porcelain sparkle)
    const pv = Math.max(v, Math.min(1.0, peaks[i] * gain));
    const py = Math.max(1.5, h - pv * (h - 4) - 2.5);
    ctx.fillStyle = pv > 0.65 ? "#f3c969" : "#ffffff";
    ctx.fillRect(x, py, barW, Math.max(1.8, Math.min(3, h * 0.06)));
  }
  ctx.restore();
}

function _drawWaveCanvas(ctx, w, h, bars, accent, gain) {
  const n = bars.length;
  if (n < 2) return;
  const step = w / (n - 1);
  const pts = [];
  for (let i = 0; i < n; i++) {
    const v = Math.max(0.03, Math.min(1.0, bars[i] * gain));
    pts.push({ x: i * step, y: h - v * (h * 0.86) - 2 });
  }

  ctx.save();
  ctx.beginPath();
  ctx.moveTo(0, h);
  ctx.lineTo(pts[0].x, pts[0].y);
  for (let i = 0; i < n - 1; i++) {
    const mx = (pts[i].x + pts[i + 1].x) * 0.5;
    const my = (pts[i].y + pts[i + 1].y) * 0.5;
    ctx.quadraticCurveTo(pts[i].x, pts[i].y, mx, my);
  }
  ctx.lineTo(pts[n - 1].x, pts[n - 1].y);
  ctx.lineTo(w, h);
  ctx.closePath();

  const fillGrad = ctx.createLinearGradient(0, 0, 0, h);
  fillGrad.addColorStop(0, _hexToRgba(accent, 0.58));
  fillGrad.addColorStop(1, _hexToRgba(accent, 0.04));
  ctx.fillStyle = fillGrad;
  ctx.fill();

  ctx.beginPath();
  ctx.moveTo(pts[0].x, pts[0].y);
  for (let i = 0; i < n - 1; i++) {
    const mx = (pts[i].x + pts[i + 1].x) * 0.5;
    const my = (pts[i].y + pts[i + 1].y) * 0.5;
    ctx.quadraticCurveTo(pts[i].x, pts[i].y, mx, my);
  }
  ctx.lineTo(pts[n - 1].x, pts[n - 1].y);
  ctx.strokeStyle = accent;
  ctx.lineWidth = Math.max(1.8, Math.min(3.2, h * 0.06));
  if (IS_EDIT) {
    ctx.shadowColor = accent;
    ctx.shadowBlur = 8;
  }
  ctx.stroke();
  ctx.restore();
}

function _drawRingCanvas(ctx, w, h, bars, accent, gain, innerRatio = 0.34) {
  const cx = w * 0.5;
  const cy = h * 0.5;
  const maxR = Math.min(w, h) * 0.48;
  const baseR = maxR * innerRatio;
  const rayMax = Math.max(4, maxR - baseR);
  const rays = 48;

  ctx.save();
  ctx.translate(cx, cy);
  ctx.strokeStyle = accent;
  ctx.lineCap = "round";
  ctx.lineWidth = Math.max(1.6, (2 * Math.PI * baseR) / (rays * 2.2));
  if (IS_EDIT) {
    ctx.shadowColor = accent;
    ctx.shadowBlur = 8;
  }

  for (let i = 0; i < rays; i++) {
    // Symmetric mapping so bass & mids wrap harmoniously around the circle
    const half = rays / 2;
    const sym = i < half ? i : rays - 1 - i;
    const bIdx = Math.min(bars.length - 1, Math.floor((sym / half) * bars.length));
    const v = Math.max(0.06, Math.min(1.0, bars[bIdx] * gain));
    const ang = (i / rays) * Math.PI * 2 - Math.PI * 0.5;
    const r1 = baseR;
    const r2 = baseR + v * rayMax;
    const ca = Math.cos(ang);
    const sa = Math.sin(ang);
    ctx.beginPath();
    ctx.moveTo(ca * r1, sa * r1);
    ctx.lineTo(ca * r2, sa * r2);
    ctx.stroke();
  }
  ctx.restore();
}

let _vizRafStarted = false;
let _vizWasSilent = false;
let _vizLastDrawTs = 0;

function _tickVisualizers() {
  requestAnimationFrame(_tickVisualizers);
  if (document.hidden) return;
  const now = performance.now();
  // Cap spectrum visualizer repaints to smooth 30fps (prevents 144Hz/165Hz GPU compositor pressure in OBS CEF)
  if (now - _vizLastDrawTs < 32) return;
  _vizLastDrawTs = now;
  try {
  const stale = now - _vizLastPacketTs > 1200;
  const showIdleDemo = IS_EDIT && (!_vizActive || stale);

  let maxEnergy = 0;
  for (let i = 0; i < VIZ_BANDS; i++) {
    let tgt = stale ? 0 : _vizTarget[i];
    if (showIdleDemo) {
      const t = now * 0.0032;
      tgt = 0.2 + 0.18 * Math.sin(t + i * 0.35) + 0.1 * Math.cos(t * 1.4 - i * 0.5);
    }
    const alpha = tgt > _vizCurr[i] ? 0.42 : 0.18;
    _vizCurr[i] += (tgt - _vizCurr[i]) * alpha;
    if (_vizCurr[i] >= _vizPeaks[i]) {
      _vizPeaks[i] = _vizCurr[i];
    } else {
      _vizPeaks[i] = Math.max(_vizCurr[i], _vizPeaks[i] - 0.011);
    }
    if (_vizCurr[i] > maxEnergy) maxEnergy = _vizCurr[i];
    if (_vizPeaks[i] > maxEnergy) maxEnergy = _vizPeaks[i];
  }

  // Skip idle 60fps canvas repaints when completely silent (prevents GPU compositor pressure)
  if (!showIdleDemo && maxEnergy < 0.004) {
    if (_vizWasSilent) return;
    _vizWasSilent = true;
  } else {
    _vizWasSilent = false;
  }

  const coverAccent = musicState.accent || "#f5d08a";

  // 1. Music widget built-in spectrums
  document.querySelectorAll(".music-widget").forEach((box) => {
    const mode = box.dataset.vizMode || "bars";
    if (mode === "none" || box.classList.contains("music-theme-np_pure")) return;
    const accent = coverAccent;
    if (mode === "ring") {
      const c = box.querySelector(".np-ring-canvas");
      if (!c) return;
      const { w, h, dpr } = _resizeCanvasHiDPI(c, now);
      const ctx = c.getContext("2d");
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, w, h);
      if (!_vizWasSilent) _drawRingCanvas(ctx, w, h, _vizCurr, accent, 1.15, 0.58);
    } else {
      const c = box.querySelector(".np-spec-canvas");
      if (!c) return;
      const { w, h, dpr } = _resizeCanvasHiDPI(c, now);
      const ctx = c.getContext("2d");
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, w, h);
      if (!_vizWasSilent) {
        if (mode === "wave") {
          _drawWaveCanvas(ctx, w, h, _vizCurr, accent, 1.15);
        } else {
          _drawBarsCanvas(ctx, w, h, _vizCurr, _vizPeaks, accent, 1.15);
        }
      }
    }
  });

  // 2. Standalone visualizer widgets
  document.querySelectorAll(".visualizer-widget .viz-canvas").forEach((c) => {
    const box = c.closest(".visualizer-widget");
    if (!box) return;
    const style = box.dataset.vizStyle || "bars";
    const gain = Math.max(0.4, Math.min(3.0, Number(box.dataset.vizGain || 1.2)));
    const follow = box.dataset.vizFollow !== "0";
    const accent = follow ? coverAccent : (box.dataset.vizColor || "#f5d08a");
    const { w, h, dpr } = _resizeCanvasHiDPI(c, now);
    const ctx = c.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);
    if (!_vizWasSilent) {
      if (style === "ring") {
        _drawRingCanvas(ctx, w, h, _vizCurr, accent, gain, 0.34);
      } else if (style === "wave") {
        _drawWaveCanvas(ctx, w, h, _vizCurr, accent, gain);
      } else {
        _drawBarsCanvas(ctx, w, h, _vizCurr, _vizPeaks, accent, gain);
      }
    }
  });
  } catch (_) {}
}

function updateAllMusicWidgets() {
  const playing = musicState.status === "Playing" && Boolean(musicState.title);
  const title = musicState.title || "等待播放音乐...";
  const artist = musicState.artist || (playing ? "" : "网易云 / QQ音乐 / 浏览器音频自动联动");
  const accent = musicState.accent || "#f5d08a";
  const cover = musicState.cover || "";
  document.querySelectorAll(".music-widget").forEach((box) => {
    box.classList.toggle("playing", playing);
    box.style.setProperty("--np-accent", accent);
    const tEl = box.querySelector(".music-title");
    const aEl = box.querySelector(".music-artist");
    if (tEl) tEl.textContent = title;
    if (aEl) aEl.textContent = artist;
    const imgEl = box.querySelector(".np-cover");
    const fbEl = box.querySelector(".np-cover-fallback");
    if (imgEl && fbEl) {
      if (cover) {
        if (imgEl.src !== cover) imgEl.src = cover;
        imgEl.style.display = "block";
        fbEl.style.display = "none";
        box.classList.add("has-cover");
      } else {
        imgEl.removeAttribute("src");
        imgEl.style.display = "none";
        fbEl.style.display = "flex";
        box.classList.remove("has-cover");
      }
    }
  });
}

function updateAllClocks() {
  const now = new Date();
  const hh = String(now.getHours()).padStart(2, "0");
  const mm = String(now.getMinutes()).padStart(2, "0");
  const ss = String(now.getSeconds()).padStart(2, "0");
  const sec = Math.max(0, Math.floor((Date.now() - streamStartMs) / 1000));
  const uh = String(Math.floor(sec / 3600)).padStart(2, "0");
  const um = String(Math.floor((sec % 3600) / 60)).padStart(2, "0");
  const us = String(sec % 60).padStart(2, "0");
  document.querySelectorAll(".clock-widget").forEach((box) => {
    const nEl = box.querySelector(".clock-now");
    const uEl = box.querySelector(".clock-uptime");
    if (nEl) nEl.textContent = `${hh}:${mm}:${ss}`;
    if (uEl) uEl.textContent = `LIVE ${uh}:${um}:${us}`;
  });
}
let lastRenderedStageKey = "";
let lastDanmakuShowEnter = true;

const DM_AVATAR_PALETTE = [
  ["#3b82f6", "#1d4ed8"],
  ["#ec4899", "#be185d"],
  ["#f59e0b", "#d97706"],
  ["#10b981", "#047857"],
  ["#8b5cf6", "#6d28d9"],
  ["#06b6d4", "#0e7490"],
  ["#f43f5e", "#be123c"],
];

function _pickAvatarColors(name) {
  const s = String(name || "观");
  let h = 0;
  for (let i = 0; i < s.length; i++) {
    h = (h * 31 + s.charCodeAt(i)) >>> 0;
  }
  return DM_AVATAR_PALETTE[h % DM_AVATAR_PALETTE.length];
}

function _buildAvatarFallback(name, small) {
  const [c1, c2] = _pickAvatarColors(name);
  const fb = document.createElement("div");
  fb.className = small ? "dm-avatar-fallback dm-avatar-sm" : "dm-avatar-fallback";
  fb.style.background = `linear-gradient(135deg, ${c1}, ${c2})`;
  const ch = String(name || "观").trim().charAt(0) || "观";
  fb.textContent = ch.toUpperCase();
  return fb;
}

function _buildDanmakuAvatar(it, small = false) {
  const wrap = document.createElement("div");
  wrap.className = small ? "dm-avatar-wrap dm-avatar-sm" : "dm-avatar-wrap";
  const raw = String(it.avatar || "").trim();
  const uname = it.user || "观众";

  if (!raw) {
    wrap.appendChild(_buildAvatarFallback(uname, small));
    return wrap;
  }

  const img = document.createElement("img");
  img.className = "dm-avatar";
  img.alt = "";
  img.referrerPolicy = "no-referrer";
  img.loading = "lazy";
  if (raw.startsWith("data:")) {
    img.src = raw;
  } else {
    img.src = `/api/bili_avatar?url=${encodeURIComponent(raw)}`;
  }
  img.onerror = () => {
    if (!img.dataset.directTried && !raw.startsWith("data:")) {
      img.dataset.directTried = "1";
      img.src = raw;
      return;
    }
    wrap.innerHTML = "";
    wrap.appendChild(_buildAvatarFallback(uname, small));
  };
  wrap.appendChild(img);
  return wrap;
}

function _getDanmakuWidgetConfig(listEl) {
  const box = listEl?.closest?.(".danmaku-widget");
  const itemId = box?.dataset?.itemId;
  const sc = getCurrentScene();
  const it = itemId ? sc?.items?.find((x) => x.id === itemId) : null;
  const globalDm = scenesConfig.danmaku || {};
  return {
    layoutMode: it?.layoutMode || "double",
    showAvatar: it?.showAvatar !== false,
    avatarSize: Number(it?.avatarSize ?? 30),
    showMedal: it?.showMedal !== false,
    showBadges: it?.showBadges !== false,
    showEnter: it?.showEnter !== undefined ? Boolean(it.showEnter) : (globalDm.showEnter !== false),
    welcomeTemplate: String(it?.welcomeTemplate || "欢迎 {user} 来到 Seven 直播间~"),
    enterFadeSec: Number(it?.enterFadeSec ?? 10),
    maxItems: Math.max(6, Math.min(30, Number(it?.maxItems ?? 20))),
    fadeSec: Number(it?.fadeSec ?? 0),
  };
}

function createDanmakuCard(it, dmOpts = {}) {
  const card = document.createElement("div");
  card.className = `dm-card dm-${it.kind || "chat"}`;

  const tsMs = Number(it.ts || Date.now());
  const fadeSec = it.kind === "enter" ? Number(dmOpts.enterFadeSec ?? 10) : Number(dmOpts.fadeSec ?? 0);
  if (fadeSec > 0 && it.kind !== "system") {
    card.dataset.expiresAt = String(tsMs + fadeSec * 1000);
  }

  if (it.kind === "system") {
    const sp = document.createElement("span");
    sp.className = "dm-sys-text";
    sp.textContent = `系统消息 · ${it.text || ""}`;
    card.appendChild(sp);
    if (it.time) {
      const tm = document.createElement("span");
      tm.className = "dm-time";
      tm.textContent = it.time;
      card.appendChild(tm);
    }
    return card;
  }

  const showAvatar = dmOpts.showAvatar !== false;
  const showMedal = dmOpts.showMedal !== false;
  const showBadges = dmOpts.showBadges !== false;

  if (it.kind === "enter") {
    card.classList.add("dm-enter-welcome");
    if (it.isVipEntry || (it.guard && it.guard > 0)) {
      card.classList.add("dm-enter-vip");
    }
    if (showAvatar) {
      card.appendChild(_buildDanmakuAvatar(it, true));
    }
    const line = document.createElement("div");
    line.className = "dm-enter-line";
    if (showBadges && it.guard && it.guard > 0) {
      const g = document.createElement("span");
      g.className = `dm-badge-guard dm-guard-${it.guard}`;
      g.textContent = it.guard === 1 ? "总督" : it.guard === 2 ? "提督" : "舰长";
      g.style.marginRight = "4px";
      line.appendChild(g);
    }
    const tpl = String(dmOpts.welcomeTemplate || "欢迎 {user} 来到 Seven 直播间~");
    const uname = it.user || "访客";
    const parts = tpl.split("{user}");
    parts.forEach((part, idx) => {
      if (part) {
        const span = document.createElement("span");
        span.className = "dm-enter-act";
        span.textContent = part;
        line.appendChild(span);
      }
      if (idx < parts.length - 1) {
        const u = document.createElement("span");
        u.className = "dm-user";
        u.textContent = uname;
        line.appendChild(u);
      }
    });
    if (parts.length === 1) {
      const u = document.createElement("span");
      u.className = "dm-user";
      u.textContent = ` ${uname}`;
      line.appendChild(u);
    }
    card.appendChild(line);
    return card;
  }

  if (showAvatar) {
    card.appendChild(_buildDanmakuAvatar(it, dmOpts.layoutMode === "compact"));
  }
  const body = document.createElement("div");
  body.className = "dm-body";

  const header = document.createElement("div");
  header.className = "dm-header";

  if (it.kind === "sc") {
    const badge = document.createElement("span");
    badge.className = "dm-medal dm-sc-badge";
    badge.textContent = `SC ¥${it.price || 0}`;
    header.appendChild(badge);
  } else {
    if (showBadges && it.guard && it.guard > 0) {
      const g = document.createElement("span");
      g.className = `dm-badge-guard dm-guard-${it.guard}`;
      g.textContent = it.guard === 1 ? "总督" : it.guard === 2 ? "提督" : "舰长";
      header.appendChild(g);
    }
    if (showBadges && it.isAdmin) {
      const a = document.createElement("span");
      a.className = "dm-badge-admin";
      a.textContent = "房管";
      header.appendChild(a);
    }
    if (showMedal && it.medalName && it.medalLevel > 0) {
      const m = document.createElement("span");
      m.className = "dm-medal";
      m.textContent = `${it.medalName} ${it.medalLevel}`;
      header.appendChild(m);
    }
  }

  const u = document.createElement("span");
  u.className = "dm-user";
  u.textContent = (it.user || (it.kind === "gift" ? "老板" : "观众")) + (dmOpts.layoutMode === "compact" ? "：" : "");
  header.appendChild(u);
  body.appendChild(header);

  const txt = document.createElement("div");
  txt.className = "dm-text";
  if (it.kind === "gift") {
    txt.textContent = `${it.action || "投喂"}了 ${it.gift || "礼物"} ×${it.num || 1}`;
  } else {
    txt.textContent = it.text || "";
  }
  body.appendChild(txt);
  card.appendChild(body);
  return card;
}

function pruneExpiredDanmaku() {
  const now = Date.now();
  document.querySelectorAll(".danmaku-list .dm-card[data-expires-at]").forEach((card) => {
    const exp = Number(card.dataset.expiresAt || 0);
    if (exp > 0 && now >= exp && !card.classList.contains("dm-fading")) {
      card.classList.add("dm-fading");
      setTimeout(() => card.remove(), 460);
    }
  });
}

function applyDanmakuConfig() {
  const stage = $("stage");
  const dmCfg = scenesConfig.danmaku || { enabled: true, showEnter: true, fontSize: 13 };
  if (stage) {
    stage.classList.toggle("no-danmaku", dmCfg.enabled === false);
  }
  const showEnter = dmCfg.showEnter !== false;
  if (showEnter !== lastDanmakuShowEnter) {
    lastDanmakuShowEnter = showEnter;
    rebuildDanmakuList();
  }
}

function rebuildDanmakuList() {
  const lists = document.querySelectorAll(".danmaku-list");
  if (!lists.length) return;
  applyDanmakuConfig();
  const now = Date.now();
  lists.forEach((list) => {
    const opts = _getDanmakuWidgetConfig(list);
    list.innerHTML = "";
    const visible = danmakuItems
      .filter((it) => {
        if (!opts.showEnter && it.kind === "enter") return false;
        const fade = it.kind === "enter" ? opts.enterFadeSec : opts.fadeSec;
        if (fade > 0 && it.kind !== "system" && it.ts && now > Number(it.ts) + fade * 1000) {
          return false;
        }
        return true;
      })
      .slice(-opts.maxItems);
    for (const it of visible) {
      list.appendChild(createDanmakuCard(it, opts));
    }
    list.scrollTop = list.scrollHeight;
  });
}

function appendDanmakuCard(it) {
  const lists = document.querySelectorAll(".danmaku-list");
  if (!lists.length) return;
  if (!it.ts) it.ts = Date.now();
  lists.forEach((list) => {
    const opts = _getDanmakuWidgetConfig(list);
    if (!opts.showEnter && it.kind === "enter") return;
    list.appendChild(createDanmakuCard(it, opts));
    while (list.children.length > opts.maxItems) {
      list.removeChild(list.firstElementChild);
    }
    list.scrollTop = list.scrollHeight;
  });
}

function showEditorToast(msg) {
  const el = $("ed-toast");
  if (!el) return;
  el.textContent = msg;
  clearTimeout(showEditorToast._t);
  showEditorToast._t = setTimeout(() => {
    el.textContent = "";
  }, 1800);
}

function getCurrentScene() {
  return scenesConfig.scenes?.[scenesConfig.activeScene] || null;
}

const BUBBLE_PRESET_LABELS = {
  blue_gold: "圣典白金",
  seven_cobalt: "苍蓝圣典",
  warm_gold: "暖金和风",
  crimson: "朱红圣典",
  bili_gray: "冷灰极简",
  minimal: "透明无框",
};

function getBubbleDisplayName(item, idx = 0) {
  const custom = String(item?.bubbleName || "").trim();
  if (custom) return custom;
  return `翻译气泡 #${idx + 1}`;
}

function getBubbleSourceUrl(item, sceneId = scenesConfig.activeScene, opts = {}) {
  const fit = opts.fit || (item?.soloFit === "stage" ? "stage" : "box");
  const qs = new URLSearchParams();
  qs.set("bubble", item.id);
  if (sceneId) qs.set("scene", sceneId);
  if (fit === "stage") qs.set("fit", "stage");
  if (opts.preview) qs.set("preview", "1");
  return `${window.location.origin}/overlay?${qs.toString()}`;
}

function findSoloBubbleTarget(cfg = scenesConfig) {
  if (!IS_SOLO_BUBBLE || !cfg?.scenes) return null;
  const preferredId = SOLO_SCENE_ID || cfg.activeScene;
  const preferredScene = preferredId ? cfg.scenes[preferredId] : null;
  const hitPreferred = preferredScene?.items?.find(
    (it) => it.type === "speech_bubble" && it.id === SOLO_BUBBLE_ID
  );
  if (hitPreferred) {
    return { sceneId: preferredId, scene: preferredScene, item: hitPreferred };
  }
  for (const [sid, sc] of Object.entries(cfg.scenes)) {
    const hit = sc?.items?.find((it) => it.type === "speech_bubble" && it.id === SOLO_BUBBLE_ID);
    if (hit) return { sceneId: sid, scene: sc, item: hit };
  }
  return null;
}

async function copyTextWithFeedback(text, btn = null, toastMsg = "已复制专属气泡源 URL") {
  let ok = false;
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
      ok = true;
    }
  } catch (_) {}
  if (!ok) {
    try {
      const ta = document.createElement("textarea");
      ta.value = text;
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      ok = document.execCommand("copy");
      ta.remove();
    } catch (_) {}
  }
  if (btn) {
    const orig = btn.dataset.origLabel || btn.textContent;
    btn.dataset.origLabel = orig;
    btn.textContent = ok ? "已复制 ✓" : "请手动复制";
    clearTimeout(btn._copyResetTimer);
    btn._copyResetTimer = setTimeout(() => {
      btn.textContent = btn.dataset.origLabel || orig;
    }, 1500);
  }
  showEditorToast(ok ? toastMsg : "自动复制受限，请手动 Ctrl+C");
  return ok;
}

function buildSpeechBubbleBox(item, { isEdit = false, isPreview = false, bubbleIndex = 0 } = {}) {
  const cs = Math.max(0.4, Math.min(3.0, Number(item.contentScale ?? 1.0)));
  const box = document.createElement("div");
  const preset = item.stylePreset || "blue_gold";
  const tailDir = item.tailDir || "br";
  box.className = `widget-box widget-speech-bubble widget-style-${preset} tail-${tailDir}`;
  box.dataset.itemId = item.id;
  box.dataset.showJa = item.showJa ? "1" : "0";
  box.dataset.showHost = item.showHost ? "1" : "0";
  box.style.setProperty("--cs", String(cs));
  box.style.setProperty("--w-fs", `${item.fontSize || 22}px`);
  box.style.fontFamily = resolveFontFamily(item);
  box.style.fontSize = `${((item.fontSize || 22) * cs).toFixed(1)}px`;
  box.style.color = item.color || (preset === "blue_gold" || preset === "seven_cobalt" ? "#213866" : "#f3f4f6");

  const zhDiv = document.createElement("div");
  zhDiv.className = "sb-zh";
  const showSample = isEdit || isPreview;
  zhDiv.textContent = showSample
    ? (isEdit
      ? "「翻译气泡预览」平时画画主要用 CSP 和 SAI，画得很认真的说。"
      : `「${getBubbleDisplayName(item, bubbleIndex)} · 独立源预览」平时画画主要用 CSP 和 SAI，画得很认真的说。`)
    : "";

  const jaDiv = document.createElement("div");
  jaDiv.className = "sb-ja";
  if (showSample && item.showJa) {
    jaDiv.textContent = "普段のお絵描きはシーエスピーとサイがメインですよ。";
    jaDiv.classList.add("visible");
  }
  if (isPreview) {
    box.classList.add("sb-preview-live");
  }
  box.appendChild(zhDiv);
  box.appendChild(jaDiv);
  return box;
}

function renderBubbleSourcesList() {
  if (!IS_EDIT) return;
  const panel = $("bubble-sources-panel");
  const list = $("bubble-sources-list");
  const countEl = $("bubble-sources-count");
  if (!panel || !list) return;
  const scene = getCurrentScene();
  const bubbles = (scene?.items || []).filter((it) => it.type === "speech_bubble");
  if (!bubbles.length) {
    panel.style.display = "none";
    list.innerHTML = "";
    if (countEl) countEl.textContent = "0 个";
    return;
  }
  panel.style.display = "block";
  if (countEl) countEl.textContent = `${bubbles.length} 个`;
  list.innerHTML = "";
  bubbles.forEach((item, idx) => {
    const row = document.createElement("div");
    row.className = `bubble-src-row${item.id === selectedItemId ? " active" : ""}`;
    row.dataset.itemId = item.id;
    const displayName = getBubbleDisplayName(item, idx);
    const presetName = BUBBLE_PRESET_LABELS[item.stylePreset || "blue_gold"] || item.stylePreset || "默认";
    const fitLabel = item.soloFit === "stage" ? "1920坐标" : "铺满独立源";
    const soloTag = item.soloOnly ? " · 仅独立源" : "";
    const url = getBubbleSourceUrl(item, scenesConfig.activeScene);

    const meta = document.createElement("div");
    meta.className = "bubble-src-meta";
    const title = document.createElement("div");
    title.className = "bubble-src-title";
    title.textContent = `${idx + 1}. ${displayName}`;
    const sub = document.createElement("div");
    sub.className = "bubble-src-sub";
    sub.textContent = `${presetName} · ${fitLabel}${soloTag}`;
    sub.title = url;
    meta.appendChild(title);
    meta.appendChild(sub);

    const copyBtn = document.createElement("button");
    copyBtn.type = "button";
    copyBtn.className = "ed-btn primary bubble-src-copy";
    copyBtn.textContent = "复制源";
    copyBtn.title = `复制「${displayName}」的专属 OBS 源：\n${url}`;
    copyBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      selectItem(item.id);
      copyTextWithFeedback(url, copyBtn, `已复制「${displayName}」专属气泡源`);
      if (pendingDirty || saveTimer !== null) saveScenesNow();
    });

    row.addEventListener("click", () => {
      selectItem(item.id);
    });
    row.appendChild(meta);
    row.appendChild(copyBtn);
    list.appendChild(row);
  });
}

function normalizeZOrder(scene) {
  if (!scene || !Array.isArray(scene.items)) return;
  scene.items.sort((a, b) => (a.zIndex || 1) - (b.zIndex || 1));
  scene.items.forEach((it, idx) => {
    it.zIndex = idx + 1;
  });
}

function applyWidgetContentScale(el, item) {
  const cs = Math.max(0.4, Math.min(3.0, Number(item.contentScale ?? 1.0)));
  if (item.type === "text") {
    const t = el.querySelector(".ov-item-text");
    if (t) t.style.fontSize = `${((item.fontSize || 1.5) * cs).toFixed(2)}cqw`;
    return;
  }
  const box = el.querySelector(".widget-box");
  if (!box) return;
  box.style.setProperty("--cs", String(cs));
  box.style.fontSize = `${((item.fontSize || (item.type === "speech_bubble" ? 22 : 14)) * cs).toFixed(1)}px`;
  if (item.type === "danmaku") {
    box.style.setProperty("--dm-scale", String(cs));
    box.style.setProperty("--dm-fs", `${((item.fontSize || 13) * cs).toFixed(1)}px`);
    box.style.setProperty("--dm-avatar-size", `${Math.round((item.avatarSize ?? 30) * cs)}px`);
    box.style.setProperty("--dm-radius", `${Math.round((item.bubbleRadius ?? 10) * cs)}px`);
    box.style.setProperty("--dm-gap", `${Math.round((item.itemGap ?? 5) * cs)}px`);
    box.style.setProperty("--dm-pad-y", `${Math.round(6 * cs)}px`);
    box.style.setProperty("--dm-pad-x", `${Math.round(9 * cs)}px`);
  } else if (item.type === "music") {
    box.style.setProperty("--np-spec-h", `${Math.round(22 * cs)}px`);
  }
}

function _captureLiveSpeechMap() {
  const map = new Map();
  const now = Date.now();
  document.querySelectorAll(".widget-speech-bubble.sb-live").forEach((bw) => {
    const id = bw.dataset.itemId;
    if (!id) return;
    const rem = Math.max(800, (bw._hideAt || now + 3000) - now);
    map.set(id, {
      zh: bw.querySelector(".sb-zh")?.textContent || "",
      ja: bw.querySelector(".sb-ja")?.textContent || "",
      rem,
    });
  });
  return map;
}

function _restoreLiveSpeech(box, item, liveMap) {
  const prev = liveMap?.get(item.id);
  if (!prev || !prev.zh) return;
  const zhDiv = box.querySelector(".sb-zh");
  const jaDiv = box.querySelector(".sb-ja");
  if (zhDiv) zhDiv.textContent = prev.zh;
  if (jaDiv) {
    if (item.showJa && prev.ja && prev.ja !== prev.zh) {
      jaDiv.textContent = prev.ja;
      jaDiv.classList.add("visible");
    } else {
      jaDiv.textContent = "";
      jaDiv.classList.remove("visible");
    }
  }
  box.classList.add("sb-live");
  box._hideAt = Date.now() + prev.rem;
  clearTimeout(box._hideTimer);
  box._hideTimer = setTimeout(() => box.classList.remove("sb-live"), prev.rem);
}

function renderStage() {
  const stage = $("stage");
  const container = $("stage-items");
  if (!stage || !container) return;

  if (IS_SOLO_BUBBLE) {
    const liveMap = _captureLiveSpeechMap();
    const target = findSoloBubbleTarget(scenesConfig);
    container.innerHTML = "";
    if (target) {
      const { scene, item } = target;
      const bubbleIdx = Math.max(
        0,
        (scene.items || []).filter((it) => it.type === "speech_bubble").findIndex((it) => it.id === item.id)
      );
      stage.className = `theme-${scene.theme || "warm_gold"} solo-bubble-stage`;
      const el = document.createElement("div");
      el.className = "ov-item stage-item solo-bubble-item";
      el.dataset.id = item.id;
      el.style.opacity = String(item.opacity ?? 1);
      if (SOLO_FIT === "stage") {
        el.style.left = `${item.x ?? 50}%`;
        el.style.top = `${item.y ?? 50}%`;
        el.style.width = `${item.w || 23}%`;
        el.style.height = `${item.h || 12}%`;
        el.style.transform = `translate(-50%, -50%) rotate(${item.rot || 0}deg)`;
      } else {
        el.style.transform = item.rot ? `rotate(${item.rot}deg)` : "none";
      }
      const box = buildSpeechBubbleBox(item, { isEdit: false, isPreview: IS_PREVIEW, bubbleIndex: bubbleIdx });
      _restoreLiveSpeech(box, item, liveMap);
      el.appendChild(box);
      container.appendChild(el);
    }
    lastRenderedStageKey = JSON.stringify(target ? { s: target.sceneId, i: target.item } : null);
    return;
  }

  const scene = getCurrentScene();
  if (!scene) return;
  const liveMap = !IS_EDIT ? _captureLiveSpeechMap() : null;

  const theme = scene.theme || "warm_gold";
  stage.className = `theme-${theme}`;
  if (scene.corner === "left") stage.classList.add("corner-left");
  if (!scene.splitEnabled) stage.classList.add("no-split");
  if (scene.bottomBarEnabled === false) stage.classList.add("no-bottom");
  if (scene.showOrnaments === false) stage.classList.add("no-ornaments");

  const splitPct = typeof scene.splitPct === "number" ? scene.splitPct : 80.5;
  const mainHPct = typeof scene.mainHeightPct === "number" ? scene.mainHeightPct : 86.0;
  const chatHPct = typeof scene.chatSplitPct === "number" ? scene.chatSplitPct : 54.0;
  const st = document.documentElement.style;
  st.setProperty("--split-pct", `${splitPct}%`);
  st.setProperty("--main-h-pct", `${mainHPct}%`);
  st.setProperty("--chat-h-pct", `${chatHPct}%`);

  applyZoneBackdrop($("stage-main-bg"), scene.mainBg, scene.mainBgStyle);
  applyZoneBackdrop($("stage-sidebar-bg"), scene.sidebarBg, scene.sidebarBgStyle);
  applyZoneBackdrop($("stage-bottom-bg"), scene.bottomBarBg, scene.bottomBarBgStyle);

  container.innerHTML = "";

  normalizeZOrder(scene);
  let bubbleIdxCounter = 0;
  for (const item of scene.items) {
    if (!IS_EDIT && item.type === "speech_bubble" && item.soloOnly) {
      continue;
    }
    const el = document.createElement("div");
    el.className = "ov-item stage-item";
    if (IS_EDIT && item.id === selectedItemId) el.classList.add("selected");
    el.dataset.id = item.id;
    el.style.left = `${item.x ?? 50}%`;
    el.style.top = `${item.y ?? 50}%`;
    el.style.opacity = String(item.opacity ?? 1);
    el.style.zIndex = String(item.zIndex ?? 1);

    if (item.type === "text") {
      const align = item.align || "left";
      const tx = align === "left" ? "0%" : align === "right" ? "-100%" : "-50%";
      el.style.transform = `translate(${tx}, -50%) rotate(${item.rot || 0}deg)`;
      const cs = Math.max(0.4, Math.min(3.0, Number(item.contentScale ?? 1.0)));
      const txt = document.createElement("div");
      txt.className = "ov-item-text";
      txt.textContent = item.text || "双击或下方修改文字";
      txt.style.fontSize = `${((item.fontSize || 1.5) * cs).toFixed(2)}cqw`;
      txt.style.color = item.color || "#ffffff";
      txt.style.textAlign = align;
      txt.style.fontFamily = resolveFontFamily(item);
      el.appendChild(txt);
    } else if (item.type === "speech_bubble") {
      const bubbleIdx = bubbleIdxCounter++;
      el.style.width = `${item.w || 23}%`;
      el.style.height = `${item.h || 12}%`;
      el.style.transform = `translate(-50%, -50%) rotate(${item.rot || 0}deg)`;
      const box = buildSpeechBubbleBox(item, { isEdit: IS_EDIT, isPreview: false, bubbleIndex: bubbleIdx });
      if (!IS_EDIT) _restoreLiveSpeech(box, item, liveMap);
      el.appendChild(box);
      if (IS_EDIT) {
        const tag = document.createElement("div");
        tag.className = "sb-source-tag";
        const nameSpan = document.createElement("span");
        nameSpan.textContent = `源 #${bubbleIdx + 1} · ${getBubbleDisplayName(item, bubbleIdx)}`;
        tag.appendChild(nameSpan);
        if (item.soloOnly) {
          const soloBadge = document.createElement("span");
          soloBadge.className = "sb-tag-solo";
          soloBadge.textContent = "仅独立源";
          tag.appendChild(soloBadge);
        }
        el.appendChild(tag);
      }
    } else if (WIDGET_TYPES.has(item.type)) {
      const cs = Math.max(0.4, Math.min(3.0, Number(item.contentScale ?? 1.0)));
      el.style.width = `${item.w || 18}%`;
      el.style.height = `${item.h || 10}%`;
      el.style.transform = `translate(-50%, -50%) rotate(${item.rot || 0}deg)`;
      const box = document.createElement("div");
      const preset = item.stylePreset || (item.type === "embed" ? "minimal" : (item.type === "speech_bubble" ? "blue_gold" : "warm_gold"));
      const mTheme = item.type === "music" ? ` music-theme-${normalizeMusicTheme(item.musicTheme)}` : "";
      const typeCls = item.type === "speech_bubble" ? "widget-speech-bubble" : `${item.type}-widget`;
      box.className = `widget-box ${typeCls} widget-style-${preset}${mTheme}`;
      box.style.setProperty("--cs", String(cs));
      box.style.setProperty("--w-fs", `${item.fontSize || (item.type === "speech_bubble" ? 22 : 14)}px`);
      box.style.fontFamily = resolveFontFamily(item);
      box.style.fontSize = `${((item.fontSize || (item.type === "speech_bubble" ? 22 : 14)) * cs).toFixed(1)}px`;
      box.style.color = item.color || (item.type === "speech_bubble" && (preset === "blue_gold" || preset === "seven_cobalt") ? "#213866" : "#f3f4f6");

      if (item.type === "danmaku") {
        const layoutMode = item.layoutMode || "double";
        box.classList.add(`dm-layout-${layoutMode}`);
        box.dataset.itemId = item.id;
        box.style.setProperty("--dm-scale", String(cs));
        box.style.setProperty("--dm-fs", `${((item.fontSize || 13) * cs).toFixed(1)}px`);
        box.style.setProperty("--dm-color", item.color || "#f3f4f6");
        box.style.setProperty("--dm-user-color", item.userColor || "#f5d08a");
        const bOp = item.bubbleOpacity ?? 0.72;
        box.style.setProperty("--dm-bubble-op", String(bOp));
        box.style.setProperty("--dm-bubble-bg", _hexToRgba(item.bubbleBg || "#12141c", bOp));
        box.style.setProperty("--dm-radius", `${Math.round((item.bubbleRadius ?? 10) * cs)}px`);
        box.style.setProperty("--dm-gap", `${Math.round((item.itemGap ?? 5) * cs)}px`);
        box.style.setProperty("--dm-avatar-size", `${Math.round((item.avatarSize ?? 30) * cs)}px`);
        box.style.setProperty("--dm-pad-y", `${Math.round(6 * cs)}px`);
        box.style.setProperty("--dm-pad-x", `${Math.round(9 * cs)}px`);
        const list = document.createElement("div");
        list.id = "danmaku-list";
        list.className = "danmaku-list";
        box.appendChild(list);
      } else if (item.type === "music") {
        const vizMode = item.musicViz || "bars";
        box.dataset.vizMode = vizMode;
        box.classList.add(`viz-mode-${vizMode}`);
        box.style.setProperty("--np-spec-h", `${Math.round(22 * cs)}px`);
        box.innerHTML =
          `<div class="np-disc-wrap"><canvas class="np-ring-canvas"></canvas><div class="np-disc"><img class="np-cover" alt="" style="display:none;" /><div class="np-cover-fallback">♪</div></div></div>` +
          `<div class="music-meta"><div class="music-title">等待播放音乐...</div><div class="music-artist"></div><canvas class="np-spec-canvas"></canvas></div>`;
      } else if (item.type === "visualizer") {
        box.dataset.vizStyle = item.vizStyle || "bars";
        box.dataset.vizGain = String(item.vizGain ?? 1.2);
        box.dataset.vizFollow = item.vizFollowCover === false ? "0" : "1";
        box.dataset.vizColor = item.color || "#f5d08a";
        box.innerHTML = `<canvas class="viz-canvas"></canvas>`;
      } else if (item.type === "clock") {
        box.innerHTML = `<div class="clock-now">00:00:00</div><div class="clock-uptime">LIVE 00:00:00</div>`;
      } else if (item.type === "marquee") {
        box.style.setProperty("--mq-dur", `${item.speed || 14}s`);
        const tr = document.createElement("div");
        tr.className = "marquee-track";
        tr.textContent = item.text || "欢迎来到 Seven 直播间 · 点个关注不迷路~";
        box.appendChild(tr);
      } else if (item.type === "embed") {
        const rawUrl = String(item.url || "http://localhost:9863/").trim();
        const safeUrl = /^https?:\/\//i.test(rawUrl) ? rawUrl : "http://localhost:9863/";
        const scale = Math.max(40, Math.min(150, Number(item.scale || 100))) / 100;
        const ifr = document.createElement("iframe");
        ifr.className = "embed-frame";
        ifr.src = safeUrl;
        ifr.allow = "autoplay";
        ifr.style.width = `${(100 / scale).toFixed(2)}%`;
        ifr.style.height = `${(100 / scale).toFixed(2)}%`;
        ifr.style.transform = `scale(${scale})`;
        ifr.style.transformOrigin = "0 0";
        box.appendChild(ifr);
        if (IS_EDIT) {
          const shield = document.createElement("div");
          shield.className = "embed-drag-shield";
          shield.title = "拖拽移动或调整大小（OBS 内自动透明穿透）";
          box.appendChild(shield);
        }
      }
      el.appendChild(box);
    } else {
      el.style.width = `${item.w || 12}%`;
      el.style.transform = `translate(-50%, -50%) rotate(${item.rot || 0}deg)`;
      const img = document.createElement("img");
      img.src = item.src;
      img.draggable = false;

      const sx = item.flipX ? -1 : 1;
      const sy = item.flipY ? -1 : 1;
      if (sx !== 1 || sy !== 1) img.style.transform = `scale(${sx}, ${sy})`;

      const rad = item.borderRadius || 0;
      const ct = item.cropT || 0;
      const cr = item.cropR || 0;
      const cb = item.cropB || 0;
      const cl = item.cropL || 0;
      if (ct || cr || cb || cl || rad) {
        img.style.clipPath = `inset(${ct}% ${cr}% ${cb}% ${cl}% round ${rad}%)`;
      }

      const br = item.brightness ?? 100;
      const sat = item.saturation ?? 100;
      const parts = [];
      if (br !== 100) parts.push(`brightness(${br}%)`);
      if (sat !== 100) parts.push(`saturate(${sat}%)`);
      if (item.shadow) parts.push("drop-shadow(0 4px 10px rgba(0,0,0,0.65))");
      img.style.filter = parts.join(" ");

      el.appendChild(img);
    }

    if (IS_EDIT) {
      const dirs = WIDGET_TYPES.has(item.type)
        ? ["nw", "ne", "sw", "se", "n", "s", "w", "e"]
        : ["se"];
      const handles = dirs.map((dir) => {
        const h = document.createElement("div");
        const isEdge = dir.length === 1;
        h.className = `resize-handle ${dir}${isEdge ? " edge" : ""}`;
        h.dataset.dir = dir;
        h.title = isEdge ? "拖拽仅调整外框尺寸（不改字号）" : "拖拽整体等比缩放（内容随框放大缩小）";
        el.appendChild(h);
        return h;
      });
      attachItemInteractions(el, handles, item.id);
    }

    container.appendChild(el);
  }

  rebuildDanmakuList();
  updateAllMusicWidgets();
  updateAllClocks();
  renderBubbleSourcesList();
  lastRenderedStageKey = JSON.stringify({
    a: scenesConfig.activeScene,
    s: scenesConfig.scenes?.[scenesConfig.activeScene],
  });
}

function showSnapLines(snapX, snapY) {
  const lx = $("snap-line-x");
  const ly = $("snap-line-y");
  if (lx) {
    if (snapX !== null) {
      lx.style.display = "block";
      lx.style.left = `${snapX}%`;
    } else {
      lx.style.display = "none";
    }
  }
  if (ly) {
    if (snapY !== null) {
      ly.style.display = "block";
      ly.style.top = `${snapY}%`;
    } else {
      ly.style.display = "none";
    }
  }
}

function attachItemInteractions(el, handles, itemId) {
  const handleSet = new Set(Array.isArray(handles) ? handles : [handles]);
  el.addEventListener("mousedown", (e) => {
    if (handleSet.has(e.target) || e.target?.classList?.contains("resize-handle")) return;
    e.stopPropagation();
    const sc = getCurrentScene();
    const item = sc?.items?.find((i) => i.id === itemId);
    if (!item) return;
    selectItem(item.id);
    pushUndo();
    const effW = 1920 * stageScale;
    const effH = 1080 * stageScale;
    const startX = e.clientX;
    const startY = e.clientY;
    const origX = item.x ?? 50;
    const origY = item.y ?? 50;

    const split = sc?.splitPct ?? 80.5;
    const mainH = sc?.mainHeightPct ?? 86.0;
    const chatH = sc?.chatSplitPct ?? 54.0;
    const xTargets = [50, split * 0.5, split, split + (100 - split) * 0.5];
    const yTargets = [50, mainH * 0.5, mainH, mainH + (100 - mainH) * 0.5, chatH];
    (sc?.items || []).forEach((other) => {
      if (other.id !== item.id) {
        xTargets.push(other.x ?? 50);
        yTargets.push(other.y ?? 50);
      }
    });

    const onMove = (ev) => {
      const dxPct = ((ev.clientX - startX) / effW) * 100;
      const dyPct = ((ev.clientY - startY) / effH) * 100;
      let nx = Math.max(0, Math.min(100, origX + dxPct));
      let ny = Math.max(0, Math.min(100, origY + dyPct));
      let snapX = null;
      let snapY = null;

      if (!ev.altKey) {
        for (const tx of xTargets) {
          if (Math.abs(nx - tx) < 1.0) {
            nx = tx;
            snapX = tx;
            break;
          }
        }
        for (const ty of yTargets) {
          if (Math.abs(ny - ty) < 1.2) {
            ny = ty;
            snapY = ty;
            break;
          }
        }
      }
      showSnapLines(snapX, snapY);
      item.x = Number(nx.toFixed(2));
      item.y = Number(ny.toFixed(2));
      el.style.left = `${item.x}%`;
      el.style.top = `${item.y}%`;
    };
    const onUp = () => {
      showSnapLines(null, null);
      window.removeEventListener("mousemove", onMove);
      window.removeEventListener("mouseup", onUp);
      scheduleSave();
    };
    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);
  });

  handleSet.forEach((handle) => {
    handle.addEventListener("mousedown", (e) => {
      e.stopPropagation();
      const sc = getCurrentScene();
      const item = sc?.items?.find((i) => i.id === itemId);
      if (!item) return;
      selectItem(item.id);
      pushUndo();
      const dir = handle.dataset.dir || "se";
      const isEdge = dir.length === 1;
      const effW = 1920 * stageScale;
      const effH = 1080 * stageScale;
      const startX = e.clientX;
      const startY = e.clientY;
      const origX = item.x ?? 50;
      const origY = item.y ?? 50;
      const origW = item.w || 18;
      const origH = item.h || 10;
      const origFont = item.fontSize || 1.5;
      const origCScale = Number(item.contentScale ?? 1.0);
      const lockCornerScale = $("insp-w-lock-scale") ? Boolean($("insp-w-lock-scale").checked) : true;

      const onMove = (ev) => {
        const dxPct = ((ev.clientX - startX) / effW) * 100;
        const dyPct = ((ev.clientY - startY) / effH) * 100;

        if (item.type === "text") {
          item.fontSize = Number(Math.max(0.6, Math.min(8.0, origFont + dxPct * 0.12)).toFixed(2));
          applyWidgetContentScale(el, item);
          if ($("insp-fontsize")) $("insp-fontsize").value = String(item.fontSize);
          return;
        }
        if (!WIDGET_TYPES.has(item.type)) {
          item.w = Number(Math.max(2, Math.min(95, origW + dxPct)).toFixed(2));
          el.style.width = `${item.w}%`;
          return;
        }

        if (isEdge) {
          // Edge midpoint handles: resize box ONLY (keep contentScale untouched)
          if (dir === "e" || dir === "w") {
            const sign = dir === "e" ? 1 : -1;
            const newW = Math.max(6, Math.min(98, origW + sign * dxPct));
            const actualDw = newW - origW;
            item.w = Number(newW.toFixed(2));
            item.x = Number(Math.max(0, Math.min(100, origX + (sign * actualDw) * 0.5)).toFixed(2));
            el.style.width = `${item.w}%`;
            el.style.left = `${item.x}%`;
          } else {
            const sign = dir === "s" ? 1 : -1;
            const newH = Math.max(4, Math.min(98, origH + sign * dyPct));
            const actualDh = newH - origH;
            item.h = Number(newH.toFixed(2));
            item.y = Number(Math.max(0, Math.min(100, origY + (sign * actualDh) * 0.5)).toFixed(2));
            el.style.height = `${item.h}%`;
            el.style.top = `${item.y}%`;
          }
          return;
        }

        // Corner handles: proportional box + contentScale zoom (unless lockCornerScale is unchecked)
        const sx = dir.includes("e") ? 1 : -1;
        const sy = dir.includes("s") ? 1 : -1;
        if (lockCornerScale) {
          const rw = (origW + sx * dxPct) / Math.max(origW, 1);
          const rh = (origH + sy * dyPct) / Math.max(origH, 1);
          const ratio = Math.max(0.35, Math.min(3.5, Math.abs(dxPct) >= Math.abs(dyPct) ? rw : rh));
          const newW = Math.max(6, Math.min(98, origW * ratio));
          const newH = Math.max(4, Math.min(98, origH * ratio));
          const effRatio = newW / Math.max(origW, 1);
          item.w = Number(newW.toFixed(2));
          item.h = Number(newH.toFixed(2));
          item.x = Number(Math.max(0, Math.min(100, origX + sx * (newW - origW) * 0.5)).toFixed(2));
          item.y = Number(Math.max(0, Math.min(100, origY + sy * (newH - origH) * 0.5)).toFixed(2));
          item.contentScale = Number(Math.max(0.4, Math.min(3.0, origCScale * effRatio)).toFixed(2));
          el.style.width = `${item.w}%`;
          el.style.height = `${item.h}%`;
          el.style.left = `${item.x}%`;
          el.style.top = `${item.y}%`;
          applyWidgetContentScale(el, item);
          if ($("insp-w-cscale")) $("insp-w-cscale").value = String(item.contentScale);
          if ($("insp-w-cscale-val")) $("insp-w-cscale-val").textContent = `${item.contentScale.toFixed(2)}x`;
        } else {
          const newW = Math.max(6, Math.min(98, origW + sx * dxPct));
          const newH = Math.max(4, Math.min(98, origH + sy * dyPct));
          item.w = Number(newW.toFixed(2));
          item.h = Number(newH.toFixed(2));
          item.x = Number(Math.max(0, Math.min(100, origX + sx * (newW - origW) * 0.5)).toFixed(2));
          item.y = Number(Math.max(0, Math.min(100, origY + sy * (newH - origH) * 0.5)).toFixed(2));
          el.style.width = `${item.w}%`;
          el.style.height = `${item.h}%`;
          el.style.left = `${item.x}%`;
          el.style.top = `${item.y}%`;
        }
      };
      const onUp = () => {
        window.removeEventListener("mousemove", onMove);
        window.removeEventListener("mouseup", onUp);
        scheduleSave();
      };
      window.addEventListener("mousemove", onMove);
      window.addEventListener("mouseup", onUp);
    });
  });
}

function selectItem(id) {
  selectedItemId = id;
  document.querySelectorAll(".ov-item").forEach((node) => {
    node.classList.toggle("selected", node.dataset.id === id);
  });
  document.querySelectorAll(".bubble-src-row").forEach((row) => {
    row.classList.toggle("active", row.dataset.itemId === id);
  });

  const insp = $("item-inspector");
  const vp = $("stage-viewport");
  const scene = getCurrentScene();
  const idx = scene?.items?.findIndex((i) => i.id === id) ?? -1;
  const item = idx >= 0 ? scene.items[idx] : null;
  if (!insp || !item) {
    insp?.classList.add("hidden");
    if (vp) {
      vp.classList.remove("has-inspector");
      vp.style.removeProperty("--inspector-pad");
      if (IS_EDIT) requestAnimationFrame(() => updateStageScale());
    }
    return;
  }

  const wasHidden = insp.classList.contains("hidden");
  insp.classList.remove("hidden");
  if (wasHidden) {
    insp.classList.remove("insp-pop");
    void insp.offsetWidth;
    insp.classList.add("insp-pop");
  }
  const isText = item.type === "text";
  const isWidget = WIDGET_TYPES.has(item.type);
  const typeNames = { text: "文字", image: "图片", danmaku: "弹幕框", speech_bubble: "翻译气泡", music: "音乐播放器", visualizer: "音频波谱", clock: "直播时钟", marquee: "滚动公告", embed: "网页插件" };
  $("insp-type-label").textContent = typeNames[item.type] || "元素";
  $("insp-layer-label").textContent = `层 ${idx + 1}/${scene.items.length}`;
  $("insp-row-text").style.display = isText ? "flex" : "none";
  $("insp-row-image").style.display = !isText && !isWidget ? "flex" : "none";
  if ($("insp-row-widget")) $("insp-row-widget").style.display = isWidget ? "flex" : "none";
  if ($("insp-row-danmaku")) $("insp-row-danmaku").style.display = item.type === "danmaku" ? "flex" : "none";
  if ($("insp-row-bubble")) $("insp-row-bubble").style.display = item.type === "speech_bubble" ? "flex" : "none";

  if (isText) {
    $("insp-text").value = item.text || "";
    if ($("insp-t-font")) $("insp-t-font").value = item.fontFamily || "yahei";
    if ($("insp-t-font-custom")) $("insp-t-font-custom").value = item.customFont || "";
    $("insp-fontsize").value = String(item.fontSize || 1.5);
    $("insp-color").value = item.color || "#ffffff";
    $("insp-align").value = item.align || "left";
    $("insp-t-opacity").value = String(item.opacity ?? 1);
    $("insp-t-rot").value = String(item.rot || 0);
  } else if (isWidget) {
    const isMusic = item.type === "music";
    const isEmbed = item.type === "embed";
    const isViz = item.type === "visualizer";
    const isDm = item.type === "danmaku";
    const isBub = item.type === "speech_bubble";
    $("insp-w-style").value = item.stylePreset || (isBub ? "blue_gold" : ((isEmbed || isViz) ? "minimal" : "warm_gold"));
    if (isBub) {
      if ($("insp-bub-name")) $("insp-bub-name").value = item.bubbleName || "";
      if ($("insp-bub-tail")) $("insp-bub-tail").value = item.tailDir || "br";
      if ($("insp-bub-show-ja")) $("insp-bub-show-ja").checked = Boolean(item.showJa);
      if ($("insp-bub-show-host")) $("insp-bub-show-host").checked = Boolean(item.showHost);
      if ($("insp-bub-solo-only")) $("insp-bub-solo-only").checked = Boolean(item.soloOnly);
      if ($("insp-bub-fit")) $("insp-bub-fit").value = item.soloFit === "stage" ? "stage" : "box";
      if ($("insp-bub-url")) $("insp-bub-url").value = getBubbleSourceUrl(item, scenesConfig.activeScene);
    }
    if ($("insp-w-music-theme")) {
      $("insp-w-music-theme").style.display = isMusic ? "inline-block" : "none";
      $("insp-w-music-theme").value = normalizeMusicTheme(item.musicTheme);
    }
    if ($("insp-w-music-viz")) {
      $("insp-w-music-viz").style.display = isMusic ? "inline-block" : "none";
      $("insp-w-music-viz").value = item.musicViz || "bars";
    }
    if ($("insp-w-viz-style")) {
      $("insp-w-viz-style").style.display = isViz ? "inline-block" : "none";
      $("insp-w-viz-style").value = item.vizStyle || "bars";
    }
    if ($("insp-w-viz-gain-wrap")) $("insp-w-viz-gain-wrap").style.display = isViz ? "flex" : "none";
    if ($("insp-w-viz-gain")) $("insp-w-viz-gain").value = String(item.vizGain ?? 1.2);
    if ($("insp-w-viz-follow-wrap")) $("insp-w-viz-follow-wrap").style.display = isViz ? "flex" : "none";
    if ($("insp-w-viz-follow")) $("insp-w-viz-follow").checked = item.vizFollowCover !== false;

    if ($("insp-w-font")) {
      $("insp-w-font").style.display = (isEmbed || isViz) ? "none" : "inline-block";
      $("insp-w-font").value = item.fontFamily || "yahei";
    }
    if ($("insp-w-font-custom")) {
      $("insp-w-font-custom").style.display = (isEmbed || isViz) ? "none" : "inline-block";
      $("insp-w-font-custom").value = item.customFont || "";
    }
    if ($("insp-w-fontsize-wrap")) $("insp-w-fontsize-wrap").style.display = (isEmbed || isViz) ? "none" : "flex";
    if ($("insp-w-fontsize")) {
      $("insp-w-fontsize").max = isDm ? "48" : "120";
      $("insp-w-fontsize").value = String(item.fontSize || (isBub ? 22 : 14));
    }
    if ($("insp-w-fontsize-val")) $("insp-w-fontsize-val").textContent = String(item.fontSize || (isBub ? 22 : 14));
    const cscaleVal = Math.max(0.4, Math.min(3.0, Number(item.contentScale ?? 1.0)));
    if ($("insp-w-cscale")) $("insp-w-cscale").value = String(cscaleVal);
    if ($("insp-w-cscale-val")) $("insp-w-cscale-val").textContent = `${cscaleVal.toFixed(2)}x`;
    if ($("insp-w-color-wrap")) $("insp-w-color-wrap").style.display = isEmbed ? "none" : "flex";
    $("insp-w-color").value = item.color || (isViz ? "#f5d08a" : "#f3f4f6");
    $("insp-w-opacity").value = String(item.opacity ?? 1);
    if ($("insp-w-bubble-wrap")) $("insp-w-bubble-wrap").style.display = isDm ? "flex" : "none";
    if ($("insp-w-bubble")) $("insp-w-bubble").value = String(item.bubbleOpacity ?? 0.72);

    if (isDm) {
      if ($("insp-dm-layout")) $("insp-dm-layout").value = item.layoutMode || "double";
      if ($("insp-dm-avatar")) $("insp-dm-avatar").checked = item.showAvatar !== false;
      if ($("insp-dm-avatar-size")) $("insp-dm-avatar-size").value = String(item.avatarSize ?? 30);
      if ($("insp-dm-user-color")) $("insp-dm-user-color").value = item.userColor || "#f5d08a";
      if ($("insp-dm-bg-color")) $("insp-dm-bg-color").value = item.bubbleBg || "#12141c";
      if ($("insp-dm-radius")) $("insp-dm-radius").value = String(item.bubbleRadius ?? 10);
      if ($("insp-dm-gap")) $("insp-dm-gap").value = String(item.itemGap ?? 5);
      if ($("insp-dm-medal")) $("insp-dm-medal").checked = item.showMedal !== false;
      if ($("insp-dm-badges")) $("insp-dm-badges").checked = item.showBadges !== false;
      if ($("insp-dm-enter")) $("insp-dm-enter").checked = item.showEnter !== undefined ? Boolean(item.showEnter) : (scenesConfig.danmaku?.showEnter !== false);
      if ($("insp-dm-welcome-tpl")) $("insp-dm-welcome-tpl").value = item.welcomeTemplate || "欢迎 {user} 来到 Seven 直播间~";
      if ($("insp-dm-enter-fade")) $("insp-dm-enter-fade").value = String(item.enterFadeSec ?? 10);
      const maxN = Math.max(6, Math.min(30, Number(item.maxItems ?? 20)));
      if ($("insp-dm-max")) $("insp-dm-max").value = String(maxN);
      if ($("insp-dm-max-val")) $("insp-dm-max-val").textContent = String(maxN);
      if ($("insp-dm-fade")) $("insp-dm-fade").value = String(item.fadeSec ?? 0);
    }
    if ($("insp-w-text")) {
      $("insp-w-text").style.display = item.type === "marquee" ? "inline-block" : "none";
      $("insp-w-text").value = item.text || "";
    }
    if ($("insp-w-speed-wrap")) $("insp-w-speed-wrap").style.display = item.type === "marquee" ? "flex" : "none";
    if ($("insp-w-speed")) $("insp-w-speed").value = String(item.speed || 14);
    if ($("insp-w-reset-clock")) $("insp-w-reset-clock").style.display = item.type === "clock" ? "inline-block" : "none";
    if ($("insp-w-embed-preset")) {
      $("insp-w-embed-preset").style.display = isEmbed ? "inline-block" : "none";
      $("insp-w-embed-preset").value = "";
    }
    if ($("insp-w-url")) {
      $("insp-w-url").style.display = isEmbed ? "inline-block" : "none";
      $("insp-w-url").value = item.url || "http://localhost:9863/";
    }
    if ($("insp-w-scale-wrap")) $("insp-w-scale-wrap").style.display = isEmbed ? "flex" : "none";
    if ($("insp-w-scale")) $("insp-w-scale").value = String(item.scale || 100);
    if ($("insp-w-reload")) $("insp-w-reload").style.display = isEmbed ? "inline-block" : "none";
  } else {
    $("insp-flipx").classList.toggle("active", Boolean(item.flipX));
    $("insp-flipy").classList.toggle("active", Boolean(item.flipY));
    $("insp-shadow").classList.toggle("active", Boolean(item.shadow));
    $("insp-opacity").value = String(item.opacity ?? 1);
    $("insp-rot").value = String(item.rot || 0);
    $("insp-radius").value = String(item.borderRadius || 0);
    $("insp-bright").value = String(item.brightness ?? 100);
    $("insp-sat").value = String(item.saturation ?? 100);
    $("insp-crop-t").value = String(item.cropT || 0);
    $("insp-crop-b").value = String(item.cropB || 0);
    $("insp-crop-l").value = String(item.cropL || 0);
    $("insp-crop-r").value = String(item.cropR || 0);
  }

  if (IS_EDIT && vp && insp) {
    requestAnimationFrame(() => {
      const h = Math.ceil(insp.offsetHeight || 0);
      if (h > 0) {
        vp.style.setProperty("--inspector-pad", `${h + 24}px`);
        vp.classList.add("has-inspector");
        updateStageScale();
      }
    });
  }
}

function syncEditorSidebar() {
  if (!IS_EDIT) return;
  const tabs = $("scene-tabs");
  if (tabs) {
    tabs.innerHTML = "";
    Object.entries(scenesConfig.scenes || {}).forEach(([id, sc]) => {
      const b = document.createElement("button");
      b.className = `ed-btn ${id === scenesConfig.activeScene ? "active" : ""}`;
      b.textContent = sc.name || id;
      b.addEventListener("click", () => switchScene(id));
      tabs.appendChild(b);
    });
  }

  const sc = getCurrentScene();
  if (!sc) return;
  if ($("ed-theme")) $("ed-theme").value = sc.theme || "warm_gold";
  if ($("ed-split-enabled")) $("ed-split-enabled").checked = Boolean(sc.splitEnabled);
  if ($("ed-split-pct")) $("ed-split-pct").value = String(sc.splitPct ?? 80.5);
  if ($("ed-split-val")) $("ed-split-val").textContent = `${Number(sc.splitPct ?? 80.5).toFixed(1)}%`;
  if ($("ed-bottom-enabled")) $("ed-bottom-enabled").checked = sc.bottomBarEnabled !== false;
  if ($("ed-main-h")) $("ed-main-h").value = String(sc.mainHeightPct ?? 86.0);
  if ($("ed-main-h-val")) $("ed-main-h-val").textContent = `${Number(sc.mainHeightPct ?? 86.0).toFixed(1)}%`;
  if ($("ed-chat-h")) $("ed-chat-h").value = String(sc.chatSplitPct ?? 54.0);
  if ($("ed-chat-h-val")) $("ed-chat-h-val").textContent = `${Math.round(sc.chatSplitPct ?? 54.0)}%`;
  if ($("ed-corner")) $("ed-corner").value = sc.corner || "right";
  if ($("ed-ornaments")) $("ed-ornaments").checked = sc.showOrnaments !== false;
  syncZoneBackdropControls();
}

function getZoneKeys(zone) {
  if (zone === "bottom") return { bgKey: "bottomBarBg", styleKey: "bottomBarBgStyle" };
  if (zone === "main") return { bgKey: "mainBg", styleKey: "mainBgStyle" };
  return { bgKey: "sidebarBg", styleKey: "sidebarBgStyle" };
}

function syncZoneBackdropControls() {
  const sc = getCurrentScene();
  if (!sc) return;
  const { bgKey, styleKey } = getZoneKeys(activeBgZone);
  const st = sc[styleKey] || { blur: 0, brightness: 100, opacity: 1.0 };
  if ($("ed-zone-bg")) $("ed-zone-bg").value = sc[bgKey] || "";
  if ($("ed-bg-blur")) $("ed-bg-blur").value = String(st.blur || 0);
  if ($("ed-bg-blur-val")) $("ed-bg-blur-val").textContent = `${st.blur || 0}px`;
  if ($("ed-bg-bright")) $("ed-bg-bright").value = String(st.brightness ?? 100);
  if ($("ed-bg-bright-val")) $("ed-bg-bright-val").textContent = `${st.brightness ?? 100}%`;
  if ($("ed-bg-op")) $("ed-bg-op").value = String(Math.round((st.opacity ?? 1.0) * 100));
  if ($("ed-bg-op-val")) $("ed-bg-op-val").textContent = `${Math.round((st.opacity ?? 1.0) * 100)}%`;
}

async function saveScenesNow(payload = null) {
  if (saveTimer !== null) {
    clearTimeout(saveTimer);
    saveTimer = null;
  }
  const body = payload || {
    activeScene: scenesConfig.activeScene,
    scenes: scenesConfig.scenes,
  };
  if (!payload || payload.scenes || payload.reset === true) {
    pendingDirty = false;
  }
  inFlightSaves += 1;
  try {
    const r = await fetch("/api/scenes", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const res = await r.json();
    if (res.ok && res.scenesConfig) {
      if (typeof res.scenesVersion === "number") {
        lastKnownScenesVersion = Math.max(lastKnownScenesVersion, res.scenesVersion);
      }
      if (payload && payload.reset === true) {
        scenesConfig = res.scenesConfig;
      }
      showEditorToast("已保存并同步 OBS");
    }
  } catch (_) {
    showEditorToast("保存场景失败，请重试");
  } finally {
    inFlightSaves = Math.max(0, inFlightSaves - 1);
  }
}

function scheduleSave() {
  pendingDirty = true;
  clearTimeout(saveTimer);
  saveTimer = setTimeout(() => {
    saveTimer = null;
    saveScenesNow();
  }, 180);
}

async function switchScene(id, saveFull = false) {
  const shouldSaveFull = Boolean(saveFull || pendingDirty || saveTimer !== null);
  if (saveTimer !== null) {
    clearTimeout(saveTimer);
    saveTimer = null;
  }
  scenesConfig.activeScene = id;
  selectedItemId = null;
  selectItem(null);
  syncEditorSidebar();
  renderStage();
  await saveScenesNow(
    shouldSaveFull
      ? { activeScene: id, scenes: scenesConfig.scenes }
      : { activeScene: id }
  );
}

function bindEditorControls() {
  if (!IS_EDIT) return;

  $("stage")?.addEventListener("mousedown", () => selectItem(null));
  $("btn-save-sync")?.addEventListener("click", () => saveScenesNow());

  $("btn-new-scene")?.addEventListener("click", async () => {
    const name = window.prompt("请输入新直播场景名称（例如：杂谈、夜谈、绘茶）：", "新场景");
    if (!name || !name.trim()) return;
    pushUndo();
    const id = `scene_${Date.now()}`;
    scenesConfig.scenes[id] = {
      name: name.trim(),
      splitEnabled: true,
      splitPct: 80.5,
      bottomBarEnabled: true,
      mainHeightPct: 86.0,
      chatSplitPct: 54.0,
      corner: "right",
      theme: "seven_cobalt",
      showOrnaments: true,
      sidebarBg: "/overlay_assets/ref_tsuki/bg_official_night_sky.png",
      sidebarBgStyle: { blur: 0, brightness: 100, opacity: 1.0 },
      bottomBarBg: "",
      bottomBarBgStyle: { blur: 0, brightness: 100, opacity: 1.0 },
      mainBg: "",
      mainBgStyle: { blur: 0, brightness: 100, opacity: 1.0 },
      items: [
        {
          id: `${id}_clock`,
          type: "clock",
          x: 90.2,
          y: 5.5,
          w: 16.0,
          h: 6.5,
          fontSize: 15,
          fontFamily: "mono",
          stylePreset: "seven_cobalt",
          color: "#ffffff",
          rot: 0,
          opacity: 0.98,
          zIndex: 1,
        },
        {
          id: `${id}_dm`,
          type: "danmaku",
          x: 90.2,
          y: 29.0,
          w: 17.5,
          h: 48.0,
          fontSize: 13,
          fontFamily: "yahei",
          stylePreset: "seven_cobalt",
          bubbleOpacity: 0.86,
          color: "#f6f9ff",
          rot: 0,
          opacity: 1.0,
          zIndex: 2,
        },
      ],
    };
    await switchScene(id, true);
  });

  $("btn-rename-scene")?.addEventListener("click", async () => {
    const sc = getCurrentScene();
    if (!sc) return;
    const name = window.prompt("重命名当前场景：", sc.name || "");
    if (!name || !name.trim()) return;
    pushUndo();
    sc.name = name.trim();
    syncEditorSidebar();
    await saveScenesNow();
  });

  $("btn-dup-scene")?.addEventListener("click", async () => {
    const sc = getCurrentScene();
    if (!sc) return;
    pushUndo();
    const id = `scene_${Date.now()}`;
    const copy = JSON.parse(JSON.stringify(sc));
    copy.name = `${sc.name || "场景"} 副本`;
    scenesConfig.scenes[id] = copy;
    await switchScene(id, true);
  });

  $("btn-del-scene")?.addEventListener("click", async () => {
    const keys = Object.keys(scenesConfig.scenes || {});
    if (keys.length <= 1) {
      showEditorToast("至少保留一个场景");
      return;
    }
    const sc = getCurrentScene();
    if (!window.confirm(`确定删除场景「${sc?.name || scenesConfig.activeScene}」吗？`)) return;
    pushUndo();
    delete scenesConfig.scenes[scenesConfig.activeScene];
    scenesConfig.activeScene = Object.keys(scenesConfig.scenes)[0];
    selectedItemId = null;
    selectItem(null);
    syncEditorSidebar();
    renderStage();
    await saveScenesNow();
  });

  $("btn-undo")?.addEventListener("click", () => undoLast());

  $("btn-reset-scene")?.addEventListener("click", async () => {
    const id = scenesConfig.activeScene;
    await saveScenesNow({ reset: true, sceneId: id });
    selectedItemId = null;
    selectItem(null);
    syncEditorSidebar();
    renderStage();
  });

  const updateCurrent = (fn) => {
    const sc = getCurrentScene();
    if (!sc) return;
    pushUndo();
    fn(sc);
    renderStage();
    scheduleSave();
  };

  $("ed-theme")?.addEventListener("change", (e) => updateCurrent((s) => { s.theme = e.target.value; }));
  $("ed-split-enabled")?.addEventListener("change", (e) => updateCurrent((s) => { s.splitEnabled = e.target.checked; }));
  $("ed-split-pct")?.addEventListener("input", (e) => {
    const v = parseFloat(e.target.value);
    if ($("ed-split-val")) $("ed-split-val").textContent = `${v.toFixed(1)}%`;
    updateCurrent((s) => { s.splitPct = v; });
  });
  $("ed-bottom-enabled")?.addEventListener("change", (e) => updateCurrent((s) => { s.bottomBarEnabled = e.target.checked; }));
  $("ed-main-h")?.addEventListener("input", (e) => {
    const v = parseFloat(e.target.value);
    if ($("ed-main-h-val")) $("ed-main-h-val").textContent = `${v.toFixed(1)}%`;
    updateCurrent((s) => { s.mainHeightPct = v; });
  });
  $("ed-chat-h")?.addEventListener("input", (e) => {
    const v = parseFloat(e.target.value);
    if ($("ed-chat-h-val")) $("ed-chat-h-val").textContent = `${Math.round(v)}%`;
    updateCurrent((s) => { s.chatSplitPct = v; });
  });
  $("ed-corner")?.addEventListener("change", (e) => updateCurrent((s) => { s.corner = e.target.value; }));
  $("ed-ornaments")?.addEventListener("change", (e) => updateCurrent((s) => { s.showOrnaments = e.target.checked; }));

  document.querySelectorAll("#bg-zone-tabs .ed-zone-tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      activeBgZone = btn.dataset.zone || "sidebar";
      document.querySelectorAll("#bg-zone-tabs .ed-zone-tab").forEach((b) => b.classList.toggle("active", b === btn));
      syncZoneBackdropControls();
    });
  });

  $("ed-zone-bg")?.addEventListener("change", (e) => updateCurrent((s) => {
    const { bgKey } = getZoneKeys(activeBgZone);
    s[bgKey] = e.target.value;
  }));
  $("ed-bg-blur")?.addEventListener("input", (e) => {
    const v = parseInt(e.target.value, 10);
    if ($("ed-bg-blur-val")) $("ed-bg-blur-val").textContent = `${v}px`;
    updateCurrent((s) => {
      const { styleKey } = getZoneKeys(activeBgZone);
      s[styleKey] = { ...(s[styleKey] || { blur: 0, brightness: 100, opacity: 1.0 }), blur: v };
    });
  });
  $("ed-bg-bright")?.addEventListener("input", (e) => {
    const v = parseInt(e.target.value, 10);
    if ($("ed-bg-bright-val")) $("ed-bg-bright-val").textContent = `${v}%`;
    updateCurrent((s) => {
      const { styleKey } = getZoneKeys(activeBgZone);
      s[styleKey] = { ...(s[styleKey] || { blur: 0, brightness: 100, opacity: 1.0 }), brightness: v };
    });
  });
  $("ed-bg-op")?.addEventListener("input", (e) => {
    const pct = parseInt(e.target.value, 10);
    if ($("ed-bg-op-val")) $("ed-bg-op-val").textContent = `${pct}%`;
    updateCurrent((s) => {
      const { styleKey } = getZoneKeys(activeBgZone);
      s[styleKey] = { ...(s[styleKey] || { blur: 0, brightness: 100, opacity: 1.0 }), opacity: Number((pct / 100).toFixed(2)) };
    });
  });

  const fileInput = $("hidden-file-input");
  $("btn-add-upload")?.addEventListener("click", () => { uploadTarget = "item"; fileInput.click(); });
  $("btn-upload-zone-bg")?.addEventListener("click", () => { uploadTarget = "zoneBg"; fileInput.click(); });

  const uploadImageFile = (file, dropX = 40, dropY = 45, targetMode = "item") => {
    const reader = new FileReader();
    reader.onload = async () => {
      try {
        const resp = await fetch("/api/upload", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ filename: file.name, dataUrl: reader.result }),
        });
        const res = await resp.json();
        if (!res.ok) throw new Error(res.error || "上传失败");

        const sc = getCurrentScene();
        if (!sc) return;
        pushUndo();
        if (targetMode === "zoneBg") {
          const { bgKey } = getZoneKeys(activeBgZone);
          sc[bgKey] = res.url;
          syncZoneBackdropControls();
        } else {
          const id = `img_${Date.now()}`;
          sc.items.push({
            id, type: "image", src: res.url, x: dropX, y: dropY, w: 16, rot: 0, opacity: 1.0, zIndex: sc.items.length + 1,
          });
          selectedItemId = id;
        }
        renderStage();
        selectItem(selectedItemId);
        await saveScenesNow();
      } catch (err) {
        showEditorToast(err.message || "上传失败");
      }
    };
    reader.readAsDataURL(file);
  };

  fileInput?.addEventListener("change", (e) => {
    const file = e.target.files?.[0];
    fileInput.value = "";
    if (!file) return;
    uploadImageFile(file, 40, 45, uploadTarget);
  });

  // Drag & Drop local images directly onto #stage-viewport
  const vp = $("stage-viewport");
  if (vp) {
    vp.addEventListener("dragover", (e) => {
      e.preventDefault();
      vp.classList.add("drag-over");
    });
    vp.addEventListener("dragleave", (e) => {
      if (!vp.contains(e.relatedTarget)) vp.classList.remove("drag-over");
    });
    vp.addEventListener("drop", (e) => {
      e.preventDefault();
      vp.classList.remove("drag-over");
      const files = Array.from(e.dataTransfer?.files || []).filter((f) => f.type.startsWith("image/"));
      if (!files.length) return;
      const rect = $("stage").getBoundingClientRect();
      const px = Number(Math.max(5, Math.min(95, ((e.clientX - rect.left) / rect.width) * 100)).toFixed(2));
      const py = Number(Math.max(5, Math.min(95, ((e.clientY - rect.top) / rect.height) * 100)).toFixed(2));
      files.forEach((f, i) => uploadImageFile(f, Math.min(95, px + i * 2), Math.min(95, py + i * 2), "item"));
    });
  }

  const addWidget = (type, defaults) => {
    const sc = getCurrentScene();
    if (!sc) return;
    pushUndo();
    const id = `${type}_${Date.now()}_${Math.floor(Math.random() * 900 + 100)}`;
    sc.items.push({ id, type, rot: 0, opacity: 1.0, zIndex: sc.items.length + 1, ...defaults });
    renderStage();
    selectItem(id);
    scheduleSave();
  };

  $("btn-add-danmaku")?.addEventListener("click", () => addWidget("danmaku", {
    x: 90.2, y: 29.0, w: 17.5, h: 48.0, fontSize: 13, fontFamily: "yahei", stylePreset: "seven_cobalt", bubbleOpacity: 0.86, color: "#f6f9ff",
  }));
  $("btn-add-bubble")?.addEventListener("click", () => {
    const bubCount = (getCurrentScene()?.items || []).filter((i) => i.type === "speech_bubble").length;
    addWidget("speech_bubble", {
      bubbleName: `翻译气泡 ${bubCount + 1}`,
      x: Number(Math.max(20, 76.0 - bubCount * 4.0).toFixed(1)),
      y: Number(Math.max(18, 66.0 - bubCount * 5.5).toFixed(1)),
      w: 23.0,
      h: 12.0,
      fontSize: 22,
      fontFamily: "yahei",
      stylePreset: "seven_cobalt",
      color: "#142e86",
      tailDir: "br",
      showJa: false,
      showHost: false,
      soloOnly: false,
      soloFit: "box",
    });
  });
  $("btn-add-music")?.addEventListener("click", () => addWidget("music", {
    x: 60.0, y: 93.0, w: 24.0, h: 8.5, fontSize: 15, fontFamily: "yahei", stylePreset: "seven_cobalt", musicTheme: "np_capsule", musicViz: "bars", color: "#ffffff",
  }));
  $("btn-add-visualizer")?.addEventListener("click", () => addWidget("visualizer", {
    x: 34.0, y: 93.0, w: 22.0, h: 8.5, stylePreset: "minimal", vizStyle: "bars", vizGain: 1.2, vizFollowCover: true, color: "#f3c969",
  }));
  $("btn-add-clock")?.addEventListener("click", () => addWidget("clock", {
    x: 90.2, y: 5.5, w: 16.0, h: 6.5, fontSize: 15, fontFamily: "mono", stylePreset: "seven_cobalt", color: "#ffffff",
  }));
  $("btn-add-marquee")?.addEventListener("click", () => addWidget("marquee", {
    x: 35.0, y: 93.0, w: 32.0, h: 5.5, fontSize: 14, fontFamily: "yahei", stylePreset: "seven_cobalt", color: "#ffffff", text: "欢迎来到 Seven 直播间 · 点个关注不迷路~", speed: 14,
  }));
  $("btn-add-embed")?.addEventListener("click", () => addWidget("embed", {
    x: 52.0, y: 93.0, w: 28.0, h: 12.0, stylePreset: "minimal", url: "http://localhost:9863/", scale: 85,
  }));

  $("btn-add-text")?.addEventListener("click", () => {
    const sc = getCurrentScene();
    if (!sc) return;
    pushUndo();
    const id = `txt_${Date.now()}`;
    sc.items.push({
      id, type: "text", text: "自定义文字", x: 18, y: 92, fontSize: 1.4, color: "#ffffff", align: "left", rot: 0, opacity: 1.0, zIndex: sc.items.length + 1,
    });
    renderStage();
    selectItem(id);
    scheduleSave();
  });

  const pal = $("sticker-palette");
  if (pal) {
    STICKER_LIBRARY.forEach((st) => {
      const btn = document.createElement("button");
      btn.className = "sticker-thumb";
      btn.title = `添加 ${st.label}`;
      btn.innerHTML = `<img src="${st.src}" alt="" /><span>${st.label}</span>`;
      btn.addEventListener("click", () => {
        const sc = getCurrentScene();
        if (!sc) return;
        pushUndo();
        const id = `st_${Date.now()}`;
        sc.items.push({
          id, type: "image", src: st.src, x: 42, y: 45, w: st.w, rot: 0, opacity: 1.0, zIndex: sc.items.length + 1,
        });
        renderStage();
        selectItem(id);
        scheduleSave();
      });
      pal.appendChild(btn);
    });
  }

  // Layer ordering & Alignment & Item Editing
  const editSelected = (fn) => {
    const sc = getCurrentScene();
    const item = sc?.items?.find((i) => i.id === selectedItemId);
    if (!item) return;
    pushUndo();
    fn(item, sc);
    renderStage();
    selectItem(item.id);
    scheduleSave();
  };

  $("insp-up")?.addEventListener("click", () => editSelected((it, sc) => {
    normalizeZOrder(sc);
    const idx = sc.items.indexOf(it);
    if (idx < sc.items.length - 1) {
      const tmp = sc.items[idx + 1].zIndex;
      sc.items[idx + 1].zIndex = it.zIndex;
      it.zIndex = tmp;
    }
  }));
  $("insp-down")?.addEventListener("click", () => editSelected((it, sc) => {
    normalizeZOrder(sc);
    const idx = sc.items.indexOf(it);
    if (idx > 0) {
      const tmp = sc.items[idx - 1].zIndex;
      sc.items[idx - 1].zIndex = it.zIndex;
      it.zIndex = tmp;
    }
  }));
  $("insp-front")?.addEventListener("click", () => editSelected((it, sc) => {
    it.zIndex = sc.items.length + 10;
  }));
  $("insp-back")?.addEventListener("click", () => editSelected((it) => {
    it.zIndex = 0;
  }));

  $("align-left")?.addEventListener("click", () => editSelected((it) => { it.x = it.type === "text" && (it.align || "left") === "left" ? 2 : 8; }));
  $("align-cx")?.addEventListener("click", () => editSelected((it, sc) => {
    it.x = sc.splitEnabled ? Number(((sc.splitPct ?? 80.5) * 0.5).toFixed(2)) : 50;
  }));
  $("align-right")?.addEventListener("click", () => editSelected((it, sc) => {
    it.x = sc.splitEnabled ? Number(((sc.splitPct ?? 80.5) - 6).toFixed(2)) : 92;
  }));
  $("align-top")?.addEventListener("click", () => editSelected((it) => { it.y = 8; }));
  $("align-cy")?.addEventListener("click", () => editSelected((it) => { it.y = 50; }));
  $("align-bottom")?.addEventListener("click", () => editSelected((it) => { it.y = 93; }));

  $("insp-del")?.addEventListener("click", () => {
    const sc = getCurrentScene();
    if (!sc || !selectedItemId) return;
    pushUndo();
    sc.items = sc.items.filter((i) => i.id !== selectedItemId);
    selectedItemId = null;
    selectItem(null);
    renderStage();
    scheduleSave();
  });

  // Widget controls
  $("insp-w-style")?.addEventListener("change", (e) => editSelected((it) => { it.stylePreset = e.target.value; }));
  $("insp-w-music-theme")?.addEventListener("change", (e) => editSelected((it) => { it.musicTheme = e.target.value; }));
  $("insp-w-music-viz")?.addEventListener("change", (e) => editSelected((it) => { it.musicViz = e.target.value; }));
  $("insp-w-viz-style")?.addEventListener("change", (e) => editSelected((it) => { it.vizStyle = e.target.value; }));
  $("insp-w-viz-gain")?.addEventListener("input", (e) => editSelected((it) => { it.vizGain = parseFloat(e.target.value); }));
  $("insp-w-viz-follow")?.addEventListener("change", (e) => editSelected((it) => { it.vizFollowCover = Boolean(e.target.checked); }));

  // Danmaku detailed controls
  $("insp-dm-layout")?.addEventListener("change", (e) => editSelected((it) => { it.layoutMode = e.target.value; }));
  $("insp-dm-avatar")?.addEventListener("change", (e) => editSelected((it) => { it.showAvatar = Boolean(e.target.checked); }));
  $("insp-dm-avatar-size")?.addEventListener("input", (e) => editSelected((it) => { it.avatarSize = parseInt(e.target.value, 10); }));
  $("insp-dm-user-color")?.addEventListener("input", (e) => editSelected((it) => { it.userColor = e.target.value; }));
  $("insp-dm-bg-color")?.addEventListener("input", (e) => editSelected((it) => { it.bubbleBg = e.target.value; }));
  $("insp-dm-radius")?.addEventListener("input", (e) => editSelected((it) => { it.bubbleRadius = parseInt(e.target.value, 10); }));
  $("insp-dm-gap")?.addEventListener("input", (e) => editSelected((it) => { it.itemGap = parseInt(e.target.value, 10); }));
  $("insp-dm-medal")?.addEventListener("change", (e) => editSelected((it) => { it.showMedal = Boolean(e.target.checked); }));
  $("insp-dm-badges")?.addEventListener("change", (e) => editSelected((it) => { it.showBadges = Boolean(e.target.checked); }));
  $("insp-dm-enter")?.addEventListener("change", (e) => editSelected((it) => { it.showEnter = Boolean(e.target.checked); }));
  $("insp-dm-welcome-tpl")?.addEventListener("input", (e) => editSelected((it) => { it.welcomeTemplate = e.target.value; }));
  $("insp-dm-enter-fade")?.addEventListener("change", (e) => editSelected((it) => { it.enterFadeSec = parseInt(e.target.value, 10); }));
  $("insp-dm-max")?.addEventListener("input", (e) => {
    const v = parseInt(e.target.value, 10);
    if ($("insp-dm-max-val")) $("insp-dm-max-val").textContent = String(v);
    editSelected((it) => { it.maxItems = v; });
  });
  $("insp-dm-fade")?.addEventListener("change", (e) => editSelected((it) => { it.fadeSec = parseInt(e.target.value, 10); }));
  $("insp-bub-name")?.addEventListener("input", (e) => {
    const sc = getCurrentScene();
    const item = sc?.items?.find((i) => i.id === selectedItemId && i.type === "speech_bubble");
    if (!item) return;
    item.bubbleName = e.target.value;
    const bubbles = (sc.items || []).filter((i) => i.type === "speech_bubble");
    const bIdx = Math.max(0, bubbles.indexOf(item));
    const tagSpan = document.querySelector(`.stage-item[data-id="${item.id}"] .sb-source-tag > span:first-child`);
    if (tagSpan) tagSpan.textContent = `源 #${bIdx + 1} · ${getBubbleDisplayName(item, bIdx)}`;
    renderBubbleSourcesList();
    scheduleSave();
  });
  $("insp-bub-tail")?.addEventListener("change", (e) => editSelected((it) => { it.tailDir = e.target.value; }));
  $("insp-bub-show-ja")?.addEventListener("change", (e) => editSelected((it) => { it.showJa = Boolean(e.target.checked); }));
  $("insp-bub-show-host")?.addEventListener("change", (e) => editSelected((it) => { it.showHost = Boolean(e.target.checked); }));
  $("insp-bub-solo-only")?.addEventListener("change", (e) => editSelected((it) => { it.soloOnly = Boolean(e.target.checked); }));
  $("insp-bub-fit")?.addEventListener("change", (e) => editSelected((it) => {
    it.soloFit = e.target.value === "stage" ? "stage" : "box";
  }));
  $("insp-bub-url")?.addEventListener("focus", (e) => e.target.select());
  $("insp-bub-url")?.addEventListener("click", (e) => e.target.select());
  $("btn-copy-bub-url")?.addEventListener("click", (e) => {
    const sc = getCurrentScene();
    const item = sc?.items?.find((i) => i.id === selectedItemId && i.type === "speech_bubble");
    if (!item) return;
    const bubbles = (sc.items || []).filter((i) => i.type === "speech_bubble");
    const bIdx = Math.max(0, bubbles.indexOf(item));
    const url = getBubbleSourceUrl(item, scenesConfig.activeScene);
    if ($("insp-bub-url")) $("insp-bub-url").value = url;
    copyTextWithFeedback(url, e.currentTarget, `已复制「${getBubbleDisplayName(item, bIdx)}」专属气泡源`);
    if (pendingDirty || saveTimer !== null) saveScenesNow();
  });
  $("btn-preview-bub-url")?.addEventListener("click", async () => {
    const sc = getCurrentScene();
    const item = sc?.items?.find((i) => i.id === selectedItemId && i.type === "speech_bubble");
    if (!item) return;
    const url = getBubbleSourceUrl(item, scenesConfig.activeScene, { preview: true });
    if (pendingDirty || saveTimer !== null) {
      const win = window.open("about:blank", "_blank");
      await saveScenesNow();
      if (win) win.location.href = url;
      else window.open(url, "_blank", "noopener");
    } else {
      window.open(url, "_blank", "noopener");
    }
  });
  $("insp-w-font")?.addEventListener("change", (e) => editSelected((it) => { it.fontFamily = e.target.value; }));
  $("insp-w-font-custom")?.addEventListener("input", (e) => editSelected((it) => { it.customFont = e.target.value; }));
  $("insp-w-fontsize")?.addEventListener("input", (e) => {
    const v = parseInt(e.target.value, 10);
    if ($("insp-w-fontsize-val")) $("insp-w-fontsize-val").textContent = String(v);
    editSelected((it) => { it.fontSize = v; });
  });
  $("insp-w-cscale")?.addEventListener("input", (e) => {
    const v = parseFloat(e.target.value);
    if ($("insp-w-cscale-val")) $("insp-w-cscale-val").textContent = `${v.toFixed(2)}x`;
    editSelected((it) => { it.contentScale = Number(v.toFixed(2)); });
  });
  $("insp-w-color")?.addEventListener("input", (e) => editSelected((it) => { it.color = e.target.value; }));
  $("insp-w-bubble")?.addEventListener("input", (e) => editSelected((it) => { it.bubbleOpacity = parseFloat(e.target.value); }));
  $("insp-w-opacity")?.addEventListener("input", (e) => editSelected((it) => { it.opacity = parseFloat(e.target.value); }));
  $("insp-w-text")?.addEventListener("input", (e) => editSelected((it) => { it.text = e.target.value; }));
  $("insp-w-speed")?.addEventListener("input", (e) => editSelected((it) => { it.speed = parseInt(e.target.value, 10); }));
  $("insp-w-reset-clock")?.addEventListener("click", () => {
    streamStartMs = Date.now();
    updateAllClocks();
    showEditorToast("已重置开播计时");
  });
  $("insp-w-embed-preset")?.addEventListener("change", (e) => {
    const val = e.target.value;
    if (!val) return;
    editSelected((it) => { it.url = val; });
  });
  $("insp-w-url")?.addEventListener("change", (e) => editSelected((it) => { it.url = e.target.value.trim(); }));
  $("insp-w-scale")?.addEventListener("input", (e) => editSelected((it) => { it.scale = parseInt(e.target.value, 10); }));
  $("insp-w-reload")?.addEventListener("click", () => {
    if (!selectedItemId) return;
    const ifr = document.querySelector(`.stage-item[data-id="${selectedItemId}"] iframe.embed-frame`);
    if (ifr) ifr.src = ifr.src;
    showEditorToast("已刷新网页插件");
  });

  // Text controls
  $("insp-text")?.addEventListener("input", (e) => editSelected((it) => { it.text = e.target.value; }));
  $("insp-t-font")?.addEventListener("change", (e) => editSelected((it) => { it.fontFamily = e.target.value; }));
  $("insp-t-font-custom")?.addEventListener("input", (e) => editSelected((it) => { it.customFont = e.target.value; }));
  $("insp-fontsize")?.addEventListener("input", (e) => editSelected((it) => { it.fontSize = parseFloat(e.target.value); }));
  $("insp-color")?.addEventListener("input", (e) => editSelected((it) => { it.color = e.target.value; }));
  $("insp-align")?.addEventListener("change", (e) => editSelected((it) => { it.align = e.target.value; }));
  $("insp-t-opacity")?.addEventListener("input", (e) => editSelected((it) => { it.opacity = parseFloat(e.target.value); }));
  $("insp-t-rot")?.addEventListener("input", (e) => editSelected((it) => { it.rot = parseInt(e.target.value, 10); }));

  // Image controls
  $("insp-flipx")?.addEventListener("click", () => editSelected((it) => { it.flipX = !it.flipX; }));
  $("insp-flipy")?.addEventListener("click", () => editSelected((it) => { it.flipY = !it.flipY; }));
  $("insp-shadow")?.addEventListener("click", () => editSelected((it) => { it.shadow = !it.shadow; }));
  $("insp-opacity")?.addEventListener("input", (e) => editSelected((it) => { it.opacity = parseFloat(e.target.value); }));
  $("insp-rot")?.addEventListener("input", (e) => editSelected((it) => { it.rot = parseInt(e.target.value, 10); }));
  $("insp-radius")?.addEventListener("input", (e) => editSelected((it) => { it.borderRadius = parseInt(e.target.value, 10); }));
  $("insp-bright")?.addEventListener("input", (e) => editSelected((it) => { it.brightness = parseInt(e.target.value, 10); }));
  $("insp-sat")?.addEventListener("input", (e) => editSelected((it) => { it.saturation = parseInt(e.target.value, 10); }));
  $("insp-crop-t")?.addEventListener("input", (e) => editSelected((it) => { it.cropT = parseInt(e.target.value, 10); }));
  $("insp-crop-b")?.addEventListener("input", (e) => editSelected((it) => { it.cropB = parseInt(e.target.value, 10); }));
  $("insp-crop-l")?.addEventListener("input", (e) => editSelected((it) => { it.cropL = parseInt(e.target.value, 10); }));
  $("insp-crop-r")?.addEventListener("input", (e) => editSelected((it) => { it.cropR = parseInt(e.target.value, 10); }));
  $("insp-img-reset")?.addEventListener("click", () => editSelected((it) => {
    it.flipX = false;
    it.flipY = false;
    it.shadow = false;
    it.opacity = 1.0;
    it.rot = 0;
    it.borderRadius = 0;
    it.brightness = 100;
    it.saturation = 100;
    it.cropT = 0;
    it.cropB = 0;
    it.cropL = 0;
    it.cropR = 0;
  }));

  // Arrow-key nudge, Delete, and Ctrl+Z Undo
  window.addEventListener("keydown", (e) => {
    const inInput = ["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName);
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z" && !inInput) {
      e.preventDefault();
      undoLast();
      return;
    }
    if (!selectedItemId || inInput) return;
    const step = e.shiftKey ? 1.0 : 0.25;
    if (e.key === "ArrowLeft") {
      e.preventDefault();
      editSelected((it) => { it.x = Number(Math.max(0, (it.x ?? 50) - step).toFixed(2)); });
    } else if (e.key === "ArrowRight") {
      e.preventDefault();
      editSelected((it) => { it.x = Number(Math.min(100, (it.x ?? 50) + step).toFixed(2)); });
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      editSelected((it) => { it.y = Number(Math.max(0, (it.y ?? 50) - step).toFixed(2)); });
    } else if (e.key === "ArrowDown") {
      e.preventDefault();
      editSelected((it) => { it.y = Number(Math.min(100, (it.y ?? 50) + step).toFixed(2)); });
    } else if (e.key === "Delete" || e.key === "Backspace") {
      e.preventDefault();
      $("insp-del")?.click();
    }
  });
}

async function boot() {
  populateFontSelects();
  bindEditorControls();

  try {
    const r = await fetch("/api/state");
    if (r.ok) {
      const st = await r.json();
      if (st.scenesConfig) scenesConfig = st.scenesConfig;
      if (typeof st.scenesVersion === "number") lastKnownScenesVersion = st.scenesVersion;
    }
  } catch (_) {}

  if (!IS_SOLO_BUBBLE) {
    try {
      const mr = await fetch("/api/music");
      if (mr.ok) {
        musicState = await mr.json();
        updateAllMusicWidgets();
      }
    } catch (_) {}

    setInterval(updateAllClocks, 1000);
    setInterval(pruneExpiredDanmaku, 1000);
    if (!_vizRafStarted) {
      _vizRafStarted = true;
      requestAnimationFrame(_tickVisualizers);
    }
  }
  updateStageScale();
  window.addEventListener("resize", updateStageScale);
  if (typeof ResizeObserver !== "undefined" && $("stage-viewport")) {
    new ResizeObserver(() => updateStageScale()).observe($("stage-viewport"));
  }
  syncEditorSidebar();
  renderStage();
  if (!IS_SOLO_BUBBLE) rebuildDanmakuList();

  let overlayEs = null;
  let overlaySseTimer = null;
  const connectOverlaySSE = () => {
    if (overlaySseTimer) {
      clearTimeout(overlaySseTimer);
      overlaySseTimer = null;
    }
    if (overlayEs) {
      try { overlayEs.close(); } catch (_) {}
      overlayEs = null;
    }
    const es = new EventSource("/api/events?channel=overlay");
    overlayEs = es;
    es.onmessage = (ev) => {
      try {
        const st = JSON.parse(ev.data);
        if (st.serverBootId) {
          if (window._overlayBootId && window._overlayBootId !== st.serverBootId && !IS_EDIT) {
            location.reload();
            return;
          }
          window._overlayBootId = st.serverBootId;
        }
        if (!IS_EDIT && st.scenesConfig) {
          scenesConfig = st.scenesConfig;
          if (IS_SOLO_BUBBLE) {
            const target = findSoloBubbleTarget(scenesConfig);
            const stageKey = JSON.stringify(target ? { s: target.sceneId, i: target.item } : null);
            if (stageKey !== lastRenderedStageKey) {
              lastRenderedStageKey = stageKey;
              renderStage();
            }
          } else {
            const stageKey = JSON.stringify({
              a: scenesConfig.activeScene,
              s: scenesConfig.scenes?.[scenesConfig.activeScene],
            });
            if (stageKey !== lastRenderedStageKey) {
              lastRenderedStageKey = stageKey;
              renderStage();
            }
            applyDanmakuConfig();
          }
        } else if (IS_EDIT && st.scenesConfig) {
          scenesConfig.danmaku = st.scenesConfig.danmaku || scenesConfig.danmaku;
          applyDanmakuConfig();
          if (inFlightSaves > 0 || saveTimer !== null || pendingDirty) {
            return;
          }
          const incomingVer = typeof st.scenesVersion === "number" ? st.scenesVersion : -1;
          if (incomingVer >= 0 && incomingVer <= lastKnownScenesVersion) {
            return;
          }
          if (incomingVer > lastKnownScenesVersion) {
            lastKnownScenesVersion = incomingVer;
          }
          const prevActive = scenesConfig.activeScene;
          const prevKeys = Object.keys(scenesConfig.scenes || {}).join(",");
          const nextKeys = Object.keys(st.scenesConfig.scenes || {}).join(",");
          if (st.scenesConfig.activeScene !== prevActive || nextKeys !== prevKeys) {
            scenesConfig = st.scenesConfig;
            syncEditorSidebar();
            renderStage();
          }
        }
      } catch (_) {}
    };
    es.addEventListener("danmaku_history", (ev) => {
      if (IS_SOLO_BUBBLE) return;
      try {
        const arr = JSON.parse(ev.data);
        if (Array.isArray(arr)) {
          danmakuItems = arr.slice(-40);
          rebuildDanmakuList();
        }
      } catch (_) {}
    });
    es.addEventListener("danmaku", (ev) => {
      if (IS_SOLO_BUBBLE) return;
      try {
        const item = JSON.parse(ev.data);
        danmakuItems.push(item);
        if (danmakuItems.length > 40) danmakuItems = danmakuItems.slice(-40);
        appendDanmakuCard(item);
      } catch (_) {}
    });
    es.addEventListener("danmaku_clear", () => {
      if (IS_SOLO_BUBBLE) return;
      danmakuItems = [];
      rebuildDanmakuList();
    });
    es.addEventListener("music", (ev) => {
      if (IS_SOLO_BUBBLE) return;
      try {
        musicState = JSON.parse(ev.data);
        updateAllMusicWidgets();
      } catch (_) {}
    });
    es.addEventListener("audio_fft", (ev) => {
      if (IS_SOLO_BUBBLE) return;
      try {
        updateAudioSpectrum(JSON.parse(ev.data));
      } catch (_) {}
    });
    es.addEventListener("avatar_speech", (ev) => {
      try {
        const meta = JSON.parse(ev.data);
        const zhTxt = String(meta.zhText || meta.text || "").trim();
        const jaTxt = String(meta.jaText || "").trim();
        const globalEnabled = meta.bubbleEnabled !== undefined ? Boolean(meta.bubbleEnabled) : Boolean(meta.subtitleEnabled);
        const holdMs = Math.round((typeof meta.bubbleHoldSec === "number" ? meta.bubbleHoldSec : 2.5) * 1000);
        const fallbackDur = Math.max(5500, Math.min(20000, zhTxt.length * 240 + holdMs + 2200));

        // Prefer draggable speech_bubble widgets in the current scene (or solo bubble mode)
        const bubWidgets = document.querySelectorAll(".widget-speech-bubble");
        const legacySub = $("avatar-subtitle");
        if (IS_SOLO_BUBBLE || bubWidgets.length > 0) {
          if (legacySub) {
            clearTimeout(legacySub._hideTimer);
            legacySub.classList.remove("visible");
          }
          bubWidgets.forEach((bw) => {
            if (!globalEnabled || !zhTxt) {
              clearTimeout(bw._hideTimer);
              bw._hideAt = 0;
              bw.classList.remove("sb-live");
              return;
            }
            const allowHost = bw.dataset.showHost === "1" || Boolean(meta.bubbleShowHost);
            if (meta.isHost && !allowHost) return;
            const zhDiv = bw.querySelector(".sb-zh");
            const jaDiv = bw.querySelector(".sb-ja");
            if (zhDiv) zhDiv.textContent = zhTxt;
            const showJa = bw.dataset.showJa === "1" || Boolean(meta.bubbleShowJa);
            if (jaDiv) {
              if (showJa && jaTxt && jaTxt !== zhTxt) {
                jaDiv.textContent = jaTxt;
                jaDiv.classList.add("visible");
              } else {
                jaDiv.textContent = "";
                jaDiv.classList.remove("visible");
              }
            }
            bw.classList.add("sb-live");
            bw._hideAt = Date.now() + fallbackDur;
            clearTimeout(bw._hideTimer);
            bw._hideTimer = setTimeout(() => bw.classList.remove("sb-live"), fallbackDur);
          });
          return;
        }

        // If the current scene explicitly has speech_bubble widgets but all are marked soloOnly,
        // suppress legacy #avatar-subtitle fallback in full-screen /overlay to prevent duplicates.
        const sceneHasAnyBubble = (getCurrentScene()?.items || []).some((it) => it.type === "speech_bubble");
        if (sceneHasAnyBubble) {
          if (legacySub) {
            clearTimeout(legacySub._hideTimer);
            legacySub.classList.remove("visible");
          }
          return;
        }

        // Graceful fallback to legacy #avatar-subtitle if scene has no speech_bubble widget
        const zhEl = $("avatar-subtitle-zh");
        const jaEl = $("avatar-subtitle-ja");
        if (!legacySub || !zhEl) return;
        if (!globalEnabled) {
          legacySub.classList.remove("visible");
          return;
        }
        if (meta.isHost && !meta.bubbleShowHost) return;
        if (!zhTxt) return;
        zhEl.textContent = zhTxt;
        if (jaEl) {
          if (meta.bubbleShowJa && jaTxt && jaTxt !== zhTxt) {
            jaEl.textContent = jaTxt;
            jaEl.classList.add("visible");
          } else {
            jaEl.textContent = "";
            jaEl.classList.remove("visible");
          }
        }
        if (typeof meta.bubbleFontSize === "number") {
          legacySub.style.fontSize = `${Math.max(14, Math.min(42, meta.bubbleFontSize))}px`;
        }
        if (typeof meta.bubblePosX === "number") {
          legacySub.style.left = `${Math.max(5, Math.min(95, meta.bubblePosX))}%`;
        }
        if (typeof meta.bubblePosY === "number") {
          legacySub.style.top = `${Math.max(4, Math.min(88, meta.bubblePosY))}%`;
        }
        legacySub.classList.add("visible");
        clearTimeout(legacySub._hideTimer);
        legacySub._hideTimer = setTimeout(() => legacySub.classList.remove("visible"), fallbackDur);
      } catch (_) {}
    });
    es.addEventListener("avatar_speech_done", (ev) => {
      try {
        const data = JSON.parse(ev.data || "{}");
        const holdMs = Math.max(800, Math.round((typeof data.holdSec === "number" ? data.holdSec : 2.5) * 1000));
        document.querySelectorAll(".widget-speech-bubble").forEach((bw) => {
          if (!bw.classList.contains("sb-live")) return;
          clearTimeout(bw._hideTimer);
          bw._hideAt = Date.now() + holdMs;
          bw._hideTimer = setTimeout(() => {
            bw._hideAt = 0;
            bw.classList.remove("sb-live");
          }, holdMs);
        });
        const sub = $("avatar-subtitle");
        if (sub && sub.classList.contains("visible")) {
          clearTimeout(sub._hideTimer);
          sub._hideTimer = setTimeout(() => sub.classList.remove("visible"), holdMs);
        }
      } catch (_) {}
    });
    es.addEventListener("avatar_speech_clear", () => {
      document.querySelectorAll(".widget-speech-bubble").forEach((bw) => {
        clearTimeout(bw._hideTimer);
        bw._hideAt = 0;
        bw.classList.remove("sb-live");
      });
      const sub = $("avatar-subtitle");
      if (sub) {
        clearTimeout(sub._hideTimer);
        sub.classList.remove("visible");
      }
    });
    es.onerror = () => {
      if (overlayEs !== es) return;
      reportOverlayDebug("sse_error_reconnect", { readyState: es.readyState, hidden: document.hidden });
      try { es.close(); } catch (_) {}
      overlayEs = null;
      if (!overlaySseTimer) {
        overlaySseTimer = setTimeout(() => {
          overlaySseTimer = null;
          connectOverlaySSE();
        }, 2500);
      }
    };
  };

  connectOverlaySSE();

  document.addEventListener("visibilitychange", () => {
    reportOverlayDebug("visibilitychange", { hidden: document.hidden, scale: stageScale });
    if (document.hidden) return;
    updateStageScale();
    if (!overlayEs || overlayEs.readyState === EventSource.CLOSED) {
      connectOverlaySSE();
    }
  });
}

boot();
