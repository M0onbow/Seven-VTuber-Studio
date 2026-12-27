// Seven (Nanako) VTuber Studio Engine
// Pure browser Canvas 2D + Spring Physics + Local Python ONNX Webcam Tracker + Mic Lip-Sync + OBS SSE Sync

const PART_FILES = {
  tail: "02_尾巴_Tail.png",
  backHair: "03_后发_BackHair.png",
  armR: "04_右臂_ArmR.png",
  armL: "05_左臂_ArmL.png",
  torsoLegs: "06_躯干与双腿_TorsoLegs.png",
  faceBase: "09_裸脸与精灵耳_FaceBase.png",
  blush: "10_腮红_Blush.png",
  mouthClosed: "11_闭嘴_MouthClosed.png",
  mouthOpen: "12_张嘴_MouthOpen.png",
  scleraR: "13_右眼白_ScleraR.png",
  irisR: "14_右瞳孔_IrisR.png",
  eyeLineR: "16_右眼线与睫毛_EyeLineR.png",
  eyeSmileR: "17_右笑眼闭眼_EyeSmileR.png",
  scleraL: "18_左眼白_ScleraL.png",
  irisL: "19_左瞳孔_IrisL.png",
  eyeLineL: "21_左眼线与睫毛_EyeLineL.png",
  eyeSmileL: "22_左笑眼闭眼_EyeSmileL.png",
  browR: "23_右眉_BrowR.png",
  browL: "24_左眉_BrowL.png",
  carrotArms: "27_啃胡萝卜双臂与胡萝卜_CarrotArms.png",
  mouthCarrot: "28_啃胡萝卜咀嚼嘴_MouthCarrot.png",
  ahoge: "29_呆毛_Ahoge.png",
  bangs: "30_前发与鬓发_Bangs.png",
  // v3.1 Atomic Layered Expressions (ALL 6 custom expressions: serious / smug / aggrieved / sweat / angry / deadpan!)
  v3SeriousSclera: "v3_serious_sclera.png",
  v3SeriousIris: "v3_serious_iris.png",
  v3SeriousEyelashes: "v3_serious_eyelashes.png",
  v3SeriousEyebrows: "v3_serious_eyebrows.png",
  v3SmugBlush: "v3_smug_blush.png",
  v3SmugSclera: "v3_smug_sclera.png",
  v3SmugIris: "v3_smug_iris.png",
  v3SmugEyelashes: "v3_smug_eyelashes.png",
  v3SmugEyebrows: "v3_smug_eyebrows.png",
  v3AggrievedBlush: "v3_aggrieved_blush.png",
  v3AggrievedSclera: "v3_aggrieved_sclera.png",
  v3AggrievedIris: "v3_aggrieved_iris.png",
  v3AggrievedEyelashes: "v3_aggrieved_eyelashes.png",
  v3AggrievedEyebrows: "v3_aggrieved_eyebrows.png",
  v3AggrievedMouthOpen: "v3_aggrieved_mouth_open.png",
  v3SweatBlush: "v3_sweat_blush.png",
  v3SweatSclera: "v3_sweat_sclera.png",
  v3SweatIris: "v3_sweat_iris.png",
  v3SweatEyelashes: "v3_sweat_eyelashes.png",
  v3SweatEyebrows: "v3_sweat_eyebrows.png",
  v3SweatSweatdrop: "v3_sweat_sweatdrop.png",
  v3SweatMouthOpen: "v3_sweat_mouth_open.png",
  v3AngryBlush: "v3_angry_blush.png",
  v3AngrySclera: "v3_angry_sclera.png",
  v3AngryIris: "v3_angry_iris.png",
  v3AngryEyelashes: "v3_angry_eyelashes.png",
  v3AngryEyebrows: "v3_angry_eyebrows.png",
  v3AngryMouthOpen: "v3_angry_mouth_open.png",
  v3DeadpanBlush: "v3_deadpan_blush.png",
  v3DeadpanSclera: "v3_deadpan_sclera.png",
  v3DeadpanIris: "v3_deadpan_iris.png",
  v3DeadpanEyelashes: "v3_deadpan_eyelashes.png",
  v3DeadpanEyebrows: "v3_deadpan_eyebrows.png",
  v3DeadpanMouthOpen: "v3_deadpan_mouth_open.png",
  // 2K High-Res Idle Closed Mouth Variants (default/happy/serious use 11_闭嘴_MouthClosed.png)
  mouthSmugIdle: "seven_mouth_smug_idle.png",
  mouthAggrievedIdle: "seven_mouth_aggrieved_idle.png",
  mouthSweatIdle: "seven_mouth_sweat_idle.png",
  mouthAngryIdle: "seven_mouth_angry_idle.png",
  mouthDeadpanIdle: "seven_mouth_deadpan_idle.png",
  // Compact Smiling-Eyes Speaking Open Mouth (reused for normal/happy/serious/smug speech)
  mouthLaughFang: "seven_mouth_laugh_fang.png",
};

const MODEL_W = 1752;
const MODEL_H = 2336;

class Spring1D {
  constructor(stiffness = 110, damping = 10) {
    this.k = stiffness;
    this.d = damping;
    this.value = 0;
    this.vel = 0;
  }
  step(target, dt) {
    const accel = (target - this.value) * this.k - this.vel * this.d;
    this.vel += accel * dt;
    this.value += this.vel * dt;
    return this.value;
  }
}

const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
const lerp = (a, b, t) => a + (b - a) * t;

const urlParams = new URLSearchParams(window.location.search);
const IS_OBS = urlParams.get("obs") === "1";
const ssParam = parseFloat(urlParams.get("ss") || "");
const obsSuperSample = Number.isFinite(ssParam)
  ? clamp(ssParam, 1, 2.5)
  : (IS_OBS ? 1.0 : Math.min(window.devicePixelRatio || 1, 1.25));
if (IS_OBS) {
  document.body.className = "obs-mode";
}

const canvas = document.getElementById("stage-canvas");
const ctx = canvas.getContext("2d", { alpha: true });

const eyeRBox = { x: 745, y: 355, w: 130, h: 105, cx: 814, cy: 409 };
const eyeLBox = { x: 877, y: 355, w: 130, h: 105, cx: 936, cy: 409 };
const eyeRCanvas = document.createElement("canvas");
eyeRCanvas.width = eyeRBox.w;
eyeRCanvas.height = eyeRBox.h;
const eyeRCtx = eyeRCanvas.getContext("2d");

const eyeLCanvas = document.createElement("canvas");
eyeLCanvas.width = eyeLBox.w;
eyeLCanvas.height = eyeLBox.h;
const eyeLCtx = eyeLCanvas.getContext("2d");

const imgs = {};
let assetsReady = false;

const targetPose = {
  angleX: 0,
  angleY: 0,
  angleZ: 0,
  headX: 0,
  eyeLOpen: 1,
  eyeROpen: 1,
  eyeBallX: 0,
  eyeBallY: 0,
  browY: 0,
  mouthOpen: 0,
  mouthForm: 0.15,
  bodyAngleX: 0,
};

const pose = { ...targetPose };

const expToggles = {
  carrot: false,
  smileEyes: false,
  blush: false,
};
let currentAiEmotion = "default";
const VALID_AI_EMOTIONS = new Set(["default", "happy", "serious", "smug", "aggrieved", "sweat", "angry", "deadpan"]);
function normalizeEmotionKey(key) {
  const k = String(key || "default").trim();
  if (VALID_AI_EMOTIONS.has(k)) return k;
  if (k === "mystic") return "serious";
  if (k === "shy" || k === "surprised") return "sweat";
  if (k === "sigh") return "deadpan";
  return "default";
}
const aiEmoWeight = {
  happy: 0,
  serious: 0,
  smug: 0,
  aggrieved: 0,
  sweat: 0,
  angry: 0,
  deadpan: 0,
};
const expWeight = {
  carrot: 0,
  smileEyes: 0,
  blush: 0,
};

const viewState = {
  framing: "half",
  bg: "dark",
  showTail: false, // Default short-haired look
  zoom: 1.0,
  panXNorm: 0.0,
  panYNorm: 0.0,
};
let scenesConfigCache = null;
let lastSceneSwitcherKey = "";

function renderSceneSwitcher(cfg) {
  if (IS_OBS || !cfg || !cfg.scenes) return;
  scenesConfigCache = cfg;
  const key = JSON.stringify({
    a: cfg.activeScene || "",
    s: Object.entries(cfg.scenes).map(([id, sc]) => [id, sc?.name || id]),
  });
  if (key === lastSceneSwitcherKey) return;
  lastSceneSwitcherKey = key;
  const grid = $("scene-btn-grid");
  if (!grid) return;
  grid.innerHTML = "";
  Object.entries(cfg.scenes).forEach(([id, sc]) => {
    const btn = document.createElement("button");
    btn.className = `btn ${id === cfg.activeScene ? "active" : ""}`;
    btn.textContent = sc.name || id;
    btn.addEventListener("click", async () => {
      try {
        const r = await fetch("/api/scenes", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ activeScene: id }),
        });
        const res = await r.json();
        if (res.ok && res.scenesConfig) {
          renderSceneSwitcher(res.scenesConfig);
          showToast(`已切换直播场景：${sc.name || id}`);
        }
      } catch (_) {}
    });
    grid.appendChild(btn);
  });
}
let tailWeight = 0;

const ahogeSpring = new Spring1D(165, 8.5);
const bangsSpring = new Spring1D(95, 10.0);
const backHairSpring = new Spring1D(68, 8.8);
const tailSpring = new Spring1D(45, 6.2);

let mouseNormX = 0;
let mouseNormY = 0;
let lastMouseMoveTs = 0;
let nextBlinkAt = performance.now() + 2200;
let blinkPhase = -1;

let micActive = false;
let micLevel = 0;
let micForm = 0.15;
let micStream = null;
let audioCtx = null;
let micAnalyser = null;
let micBuf = null;
let micFreqBuf = null;

// Channel A: Avatar Speech Player (Modes 1 & 2, unique playback on OBS /?obs=1 or dock monitor, drives Seven's mouth)
let avatarAudioCtx = null;
let avatarMediaSrc = null;
let avatarAnalyser = null;
let avatarTimeBuf = null;
let avatarAudioEl = null;
let avatarSpeechQueue = [];
let avatarSpeaking = false;
let avatarMouthLevel = 0;
let avatarWatchdogTimer = null;
let avatarEmoResetTimer = null;
let obsBubbleHideTimer = null;
let lastAvatarBubbleHoldSec = 2.5;
let prevAvatarMouthSent = false;

// Channel B: Independent Permanent Audience Edge-TTS Reader (plays on dock headphones by default)
let ttsAudioCtx = null;
let ttsMediaSrc = null;
let ttsAnalyser = null;
let ttsTimeBuf = null;
let ttsAudioEl = null;
let ttsQueue = [];
let ttsPlaying = false;
let ttsLipSyncActive = false;
let ttsMouthLevel = 0;
let ttsVolume = 0.9;
let ttsWatchdogTimer = null;
let activeEventSource = null;
let sseReconnectTimer = null;

let camActive = false;
let camFaceDetected = false;
let camSourceName = "";
let mouseActive = false;

const $ = (id) => document.getElementById(id);
const toastEl = $("toast");
let toastTimer = null;
function showToast(msg) {
  if (!toastEl || IS_OBS) return;
  toastEl.textContent = msg;
  toastEl.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toastEl.classList.remove("show"), 2400);
}

function setError(msg) {
  const el = $("drive-error");
  if (!el || IS_OBS) return;
  if (!msg) {
    el.classList.remove("visible");
    el.textContent = "";
  } else {
    el.textContent = msg;
    el.classList.add("visible");
  }
}

function updateDriveBadge() {
  const b = $("drive-badge");
  if (!b || IS_OBS) return;
  const parts = [];
  if (camActive) {
    const label = camSourceName ? camSourceName : "摄像头";
    parts.push(camFaceDetected ? `${label}面捕中` : `${label}等待识别人脸`);
  } else if (mouseActive) {
    parts.push("全局鼠标追视中");
  }
  if (micActive) parts.push("麦克风对口型");
  if (parts.length === 0) {
    b.textContent = "智能待机 + 鼠标追视";
    b.classList.remove("live");
  } else {
    b.textContent = parts.join(" + ");
    b.classList.add("live");
  }
}

async function preloadAssets() {
  const entries = Object.entries(PART_FILES);
  let loaded = 0;
  const bar = $("loader-bar");
  const txt = $("loader-text");

  let trimMeta = null;
  try {
    const mr = await fetch(`/api/parts_meta?t=${Date.now()}`, { cache: "no-store" });
    if (mr.ok) {
      const mj = await mr.json();
      if (mj && mj.ok && mj.parts) trimMeta = mj.parts;
    }
  } catch (_) {}

  await Promise.all(
    entries.map(
      ([key, file]) =>
        new Promise((resolve, reject) => {
          const im = new Image();
          const m = trimMeta && trimMeta[file];
          const verTag = m ? encodeURIComponent(m.ver || `${m.ox}_${m.oy}_${m.w}_${m.h}`) : String(Date.now());
          im._ox = m ? Number(m.ox || 0) : 0;
          im._oy = m ? Number(m.oy || 0) : 0;
          im.onload = async () => {
            try { await im.decode(); } catch (_) {}
            imgs[key] = im;
            loaded += 1;
            if (bar) bar.style.width = `${Math.round((loaded / entries.length) * 100)}%`;
            if (txt) txt.textContent = `${loaded} / ${entries.length}`;
            resolve();
          };
          im.onerror = () => {
            if (m && !im._fallbackTried) {
              im._fallbackTried = true;
              im._ox = 0;
              im._oy = 0;
              im.src = `/parts/${encodeURIComponent(file)}?v=${verTag}`;
              return;
            }
            reject(new Error(`Failed to load ${file}`));
          };
          im.src = m
            ? `/parts_trimmed/${encodeURIComponent(file)}?v=${verTag}`
            : `/parts/${encodeURIComponent(file)}?v=${verTag}`;
        })
    )
  );
  assetsReady = true;
  const ov = $("loading-overlay");
  if (ov) ov.classList.add("hidden");
}

function reportDebugLog(event, detail = null) {
  try {
    fetch("/api/debug/log", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        source: IS_OBS ? "obs_avatar" : "dock",
        event,
        detail,
      }),
    }).catch(() => {});
  } catch (_) {}
}

window.addEventListener("error", (e) => {
  reportDebugLog("window_error", {
    msg: String(e.message || ""),
    file: String(e.filename || ""),
    line: e.lineno || 0,
    col: e.colno || 0,
  });
});

window.addEventListener("unhandledrejection", (e) => {
  reportDebugLog("unhandled_rejection", {
    reason: String(e.reason?.message || e.reason || ""),
  });
});

// ---------------------------------------------------------------------------
// State Sync via SSE + POST
// ---------------------------------------------------------------------------
let lastPostTs = 0;
let statePostInFlight = false;
let manualEmoLockUntil = 0;
let stateHydrated = false;
let viewDirty = false;
let stateChain = Promise.resolve();
let statePending = 0;

function postState(body) {
  statePending += 1;
  const ctrl = typeof AbortSignal !== "undefined" && AbortSignal.timeout ? AbortSignal.timeout(3000) : undefined;
  return (stateChain = stateChain.then(() =>
    fetch("/api/state", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
      ...(ctrl ? { signal: ctrl } : {}),
    })
      .catch(() => {})
      .finally(() => {
        statePending = Math.max(0, statePending - 1);
      })
  ));
}

function pushStateToServer(force = false, extra = null) {
  if (IS_OBS || (!stateHydrated && !force)) return;
  const now = performance.now();
  if (!force) {
    if (document.hidden) return;
    if (statePending > 0) return;
    // When Python camera/mouse tracker is driving and no browser mic/avatar-monitor mouth override or view pan/zoom is active, skip redundant POSTs
    if ((camActive || mouseActive) && !micActive && !avatarSpeaking && !viewDirty) return;
    if (now - lastPostTs < 50) return;
  }
  lastPostTs = now;
  viewDirty = false;

  const payload = {
    expressions: {
      carrot: Boolean(expToggles.carrot),
      smileEyes: Boolean(expToggles.smileEyes),
      blush: Boolean(expToggles.blush),
    },
    view: {
      framing: viewState.framing,
      bg: viewState.bg,
      showTail: viewState.showTail,
      zoom: Number(viewState.zoom.toFixed(4)),
      panXNorm: Number(viewState.panXNorm.toFixed(4)),
      panYNorm: Number(viewState.panYNorm.toFixed(4)),
    },
  };
  if (extra && typeof extra === "object") {
    Object.assign(payload, extra);
  }
  if (micActive) {
    payload.micMouth = Number(micLevel.toFixed(3));
    payload.micMouthForm = Number(micForm.toFixed(3));
    prevAvatarMouthSent = false;
  } else if (avatarSpeaking) {
    payload.micMouth = Number(avatarMouthLevel.toFixed(3));
    payload.micMouthForm = 0.2;
    prevAvatarMouthSent = true;
  } else if (prevAvatarMouthSent) {
    // Explicitly release micMouth override so idle mouth immediately returns to closed fang (11_闭嘴)
    payload.micMouth = null;
    payload.micMouthForm = null;
    prevAvatarMouthSent = false;
  }
  if (!camActive && !mouseActive) {
    payload.pose = {
      angleX: Number(pose.angleX.toFixed(4)),
      angleY: Number(pose.angleY.toFixed(4)),
      angleZ: Number(pose.angleZ.toFixed(4)),
      headX: Number((pose.headX || 0).toFixed(4)),
      eyeLOpen: Number(pose.eyeLOpen.toFixed(3)),
      eyeROpen: Number(pose.eyeROpen.toFixed(3)),
      eyeBallX: Number(pose.eyeBallX.toFixed(3)),
      eyeBallY: Number(pose.eyeBallY.toFixed(3)),
      browY: Number(pose.browY.toFixed(3)),
      mouthOpen: Number(pose.mouthOpen.toFixed(3)),
      mouthForm: Number((pose.mouthForm ?? 0.15).toFixed(3)),
      bodyAngleX: Number(pose.bodyAngleX.toFixed(4)),
    };
    payload.driving = micActive ? "mic" : "idle";
  }

  postState(payload);
}

function applyBiliStatusUI(st) {
  if (IS_OBS || !st) return;
  const badge = $("bili-status-badge");
  const btn = $("btn-bili-connect");
  const authEl = $("bili-auth-status");
  const clearAuthBtn = $("btn-bili-clear-auth");
  const cookieInput = $("input-bili-cookie");
  const connected = Boolean(st.connected);
  const connecting = Boolean(st.connecting);
  if (badge) {
    if (connected) {
      badge.textContent = `已连 ${st.realRoomId || st.roomId} · 人气 ${st.popularity || 0}`;
      badge.classList.add("live");
    } else if (connecting) {
      badge.textContent = "连接中...";
      badge.classList.remove("live");
    } else if (st.error) {
      badge.textContent = "连接失败";
      badge.classList.remove("live");
    } else {
      badge.textContent = "未连接";
      badge.classList.remove("live");
    }
  }
  if (authEl) {
    if (connected && st.loggedIn) {
      authEl.textContent = `登录态：已登录 ${st.loginUser || "B站账号"}（完整昵称 + 真实头像已启用）`;
      authEl.style.color = "#4ade80";
    } else if (connected && !st.loggedIn && (st.authExpired || st.hasSavedAuth)) {
      authEl.textContent = "登录态：登录态已过期，请点击扫码重新登录";
      authEl.style.color = "#f87171";
    } else if (connected && !st.loggedIn) {
      authEl.textContent = "登录态：游客模式（B站会打码昵称；请点击「B站扫码登录」）";
      authEl.style.color = "#fbbf24";
    } else if (st.hasSavedAuth) {
      authEl.textContent = `登录态：已保存本机登录${st.savedUser ? `（${st.savedUser}）` : ""}，点击连接即可生效`;
      authEl.style.color = "#38bdf8";
    } else {
      authEl.textContent = "登录态：未登录（游客模式会被 B站打码昵称）";
      authEl.style.color = "#94a3b8";
    }
  }
  if (clearAuthBtn) {
    clearAuthBtn.style.display = st.hasSavedAuth ? "inline-flex" : "none";
  }
  if (cookieInput && st.hasSavedAuth && !cookieInput.value) {
    cookieInput.placeholder = "已记住本机登录态（留空直接连接，或扫码/粘贴覆盖）";
  } else if (cookieInput && !st.hasSavedAuth) {
    cookieInput.placeholder = "备用：手动粘贴 SESSDATA 或完整 Cookie";
  }
  if (btn) {
    btn.textContent = connected || connecting ? "断开弹幕" : "连接弹幕";
    btn.classList.toggle("active", connected || connecting);
  }
  biliConnected = connected || connecting;
}

let biliConnected = false;
let biliQrPollTimer = null;
let biliQrKey = "";

function stopBiliQrLogin(hideBox = true) {
  if (biliQrPollTimer) {
    clearInterval(biliQrPollTimer);
    biliQrPollTimer = null;
  }
  biliQrKey = "";
  if (hideBox) {
    $("bili-qr-box")?.classList.remove("visible");
  }
}

async function startBiliQrLogin() {
  stopBiliQrLogin(false);
  const box = $("bili-qr-box");
  const svgWrap = $("bili-qr-svg");
  const hint = $("bili-qr-hint");
  if (!box || !svgWrap || !hint) return;
  box.classList.add("visible");
  svgWrap.innerHTML = '<span style="color:#475569;font-size:12px;">正在生成二维码...</span>';
  hint.textContent = "正在连接 B站登录服务...";
  hint.style.color = "#94a3b8";

  try {
    const r = await fetch("/api/danmaku/qr/start", { method: "POST" });
    const res = await r.json();
    if (!r.ok || !res.ok || !res.qrcodeKey || !res.svg) {
      throw new Error(res.error || "获取二维码失败");
    }
    biliQrKey = res.qrcodeKey;
    svgWrap.innerHTML = res.svg;
    hint.textContent = "请使用 B站手机 App 扫描上方二维码";
    hint.style.color = "#cbd5e1";

    biliQrPollTimer = setInterval(async () => {
      if (!biliQrKey) return;
      try {
        const roomId = ($("input-bili-room")?.value || "").trim();
        const qs = new URLSearchParams({ key: biliQrKey });
        if (roomId) qs.set("roomId", roomId);
        const pr = await fetch(`/api/danmaku/qr/poll?${qs.toString()}`);
        const pres = await pr.json();
        if (!pr.ok || !pres.ok) return;

        if (pres.status === "waiting") {
          hint.textContent = "请使用 B站手机 App 扫描上方二维码";
          hint.style.color = "#cbd5e1";
        } else if (pres.status === "scanned") {
          hint.textContent = "已扫码，请在手机上点击「确认登录」";
          hint.style.color = "#38bdf8";
        } else if (pres.status === "expired") {
          stopBiliQrLogin(false);
          hint.textContent = "二维码已过期，请点击下方「刷新二维码」";
          hint.style.color = "#fbbf24";
        } else if (pres.status === "success") {
          stopBiliQrLogin(true);
          if ($("input-bili-cookie")) $("input-bili-cookie").value = "";
          const nameLabel = pres.uname ? `（${pres.uname}）` : "";
          const roomNote = pres.reconnectedRoom ? `，已自动连接房间 ${pres.reconnectedRoom}` : "";
          showToast(`B站扫码登录成功${nameLabel}${roomNote}`);
          fetch("/api/danmaku/status")
            .then((sr) => (sr.ok ? sr.json() : null))
            .then((st) => { if (st) applyBiliStatusUI(st); })
            .catch(() => {});
        }
      } catch (_) {}
    }, 2000);
  } catch (err) {
    svgWrap.innerHTML = '<span style="color:#dc2626;font-size:12px;">生成失败</span>';
    hint.textContent = err.message || "获取 B站登录二维码失败，请重试";
    hint.style.color = "#f87171";
  }
}

let activeServerBootId = null;

function applyServerPose(p) {
  if (!p || typeof p !== "object") return;
  if (avatarSpeaking || micActive) {
    const { mouthOpen, mouthForm, ...rest } = p;
    Object.assign(targetPose, rest);
    // When webcam face tracking is active, keep live webcam mouth tracking blended with speech/mic
    if (camActive && typeof mouthOpen === "number") {
      targetPose._camMouthOpen = mouthOpen;
      targetPose._camMouthForm = typeof mouthForm === "number" ? mouthForm : 0.15;
    }
  } else {
    Object.assign(targetPose, p);
  }
}

function connectSSE() {
  if (sseReconnectTimer) {
    clearTimeout(sseReconnectTimer);
    sseReconnectTimer = null;
  }
  if (activeEventSource) {
    try { activeEventSource.close(); } catch (_) {}
    activeEventSource = null;
  }
  const sseChannel = IS_OBS ? "obs_avatar" : "dock";
  const es = new EventSource(`/api/events?channel=${sseChannel}`);
  activeEventSource = es;
  es.onmessage = (ev) => {
    try {
      const data = JSON.parse(ev.data);
      if (data.serverBootId) {
        if (activeServerBootId && activeServerBootId !== data.serverBootId) {
          location.reload();
          return;
        }
        activeServerBootId = data.serverBootId;
      }
      if (IS_OBS) {
        if (data.pose) applyServerPose(data.pose);
        if (data.expressions) {
          const { aiEmotion, ...restExp } = data.expressions;
          Object.assign(expToggles, restExp);
          if (typeof aiEmotion === "string") currentAiEmotion = normalizeEmotionKey(aiEmotion);
        }
        if (data.view) {
          if (data.view.framing) viewState.framing = data.view.framing;
          if (typeof data.view.showTail === "boolean") viewState.showTail = data.view.showTail;
          if (typeof data.view.zoom === "number") viewState.zoom = data.view.zoom;
          if (typeof data.view.panXNorm === "number") viewState.panXNorm = data.view.panXNorm;
          if (typeof data.view.panYNorm === "number") viewState.panYNorm = data.view.panYNorm;
        }
      } else {
        if (data.expressions && typeof data.expressions.aiEmotion === "string") {
          if (performance.now() >= manualEmoLockUntil) {
            const nextEmo = normalizeEmotionKey(data.expressions.aiEmotion);
            if (nextEmo !== currentAiEmotion) {
              currentAiEmotion = nextEmo;
              refreshExpButtons();
            }
          }
        }
        // Always trust server driving authority so tracking/mocap NEVER freezes or falls out of sync after expression/mode switches
        if (data.driving === "camera") {
          if (!camActive) applyCameraUI(true);
          if (mouseActive) applyMouseUI(false);
          if (data.pose) applyServerPose(data.pose);
        } else if (data.driving === "mouse") {
          if (!mouseActive) applyMouseUI(true);
          if (camActive) applyCameraUI(false);
          if (data.pose) applyServerPose(data.pose);
        } else if (data.driving === "idle") {
          if (camActive) applyCameraUI(false);
          if (mouseActive) applyMouseUI(false);
        }
      }
      if (!IS_OBS && data.scenesConfig) {
        renderSceneSwitcher(data.scenesConfig);
      }
    } catch (_) {}
  };
  es.addEventListener("danmaku_status", (ev) => {
    try {
      applyBiliStatusUI(JSON.parse(ev.data));
    } catch (_) {}
  });
  es.addEventListener("music", (ev) => {
    try {
      applyMusicStatusUI(JSON.parse(ev.data));
    } catch (_) {}
  });
  es.addEventListener("tts_audio", (ev) => {
    try {
      const meta = JSON.parse(ev.data);
      // Server-side single-player routing: only play when playAudio === true (zero echo)
      if (meta.playAudio === true) {
        enqueueTtsPlayback(meta);
      }
    } catch (_) {}
  });
  es.addEventListener("tts_clear", () => {
    stopTtsPlayback();
  });
  es.addEventListener("avatar_speech", (ev) => {
    try {
      const meta = JSON.parse(ev.data);
      // Server-side single-player routing: play audio ONLY when playAudio === true (eliminates dock+OBS & multi-tab echo)
      if (meta.playAudio === true) {
        enqueueAvatarSpeech(meta);
      } else if (IS_OBS && meta.bubbleOnObsAvatar) {
        showObsSpeechBubble(meta);
      }
    } catch (_) {}
  });
  es.addEventListener("avatar_speech_clear", () => {
    stopAvatarSpeech();
  });
  es.addEventListener("studio_status", (ev) => {
    if (IS_OBS) return;
    try {
      const st = JSON.parse(ev.data);
      const prevMode = window._lastStudioMode || "";
      applyStudioStatusUI(st);
      if (st && st.mode && st.mode !== prevMode) {
        window._lastStudioMode = st.mode;
        fetch("/api/cam/status").then((r) => r.json()).then((c) => applyCameraUI(Boolean(c.running), c.sourceName || "")).catch(() => {});
        fetch("/api/mouse/status").then((r) => r.json()).then((m) => applyMouseUI(Boolean(m.running))).catch(() => {});
      }
    } catch (_) {}
  });
  es.onerror = () => {
    if (activeEventSource !== es) return;
    reportDebugLog("sse_error_reconnect", { readyState: es.readyState, hidden: document.hidden });
    try { es.close(); } catch (_) {}
    activeEventSource = null;
    if (!sseReconnectTimer) {
      sseReconnectTimer = setTimeout(() => {
        sseReconnectTimer = null;
        connectSSE();
      }, 2500);
    }
  };
}

document.addEventListener("visibilitychange", () => {
  reportDebugLog("visibilitychange", { hidden: document.hidden, w: window.innerWidth, h: window.innerHeight });
  if (document.hidden) {
    if (!IS_OBS && micActive) {
      postState({ micMouth: null, micMouthForm: null });
    }
    return;
  }
  try { resizeCanvas(); } catch (_) {}
  if (avatarAudioCtx && avatarAudioCtx.state === "suspended") {
    avatarAudioCtx.resume().catch(() => {});
  }
  if (ttsAudioCtx && ttsAudioCtx.state === "suspended") {
    ttsAudioCtx.resume().catch(() => {});
  }
  if (audioCtx && audioCtx.state === "suspended") {
    audioCtx.resume().catch(() => {});
  }
  if (!activeEventSource || activeEventSource.readyState === EventSource.CLOSED) {
    connectSSE();
  }
});

window.addEventListener("pointerdown", () => {
  if (avatarAudioCtx && avatarAudioCtx.state === "suspended") avatarAudioCtx.resume().catch(() => {});
  if (ttsAudioCtx && ttsAudioCtx.state === "suspended") ttsAudioCtx.resume().catch(() => {});
  if (audioCtx && audioCtx.state === "suspended") audioCtx.resume().catch(() => {});
}, { passive: true });

function _ensureAvatarPlayer() {
  if (!avatarAudioEl) {
    avatarAudioEl = new Audio();
    avatarAudioEl.crossOrigin = "anonymous";
    avatarAudioEl.preload = "auto";
  }
  try {
    if (!avatarAudioCtx) {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (AC) avatarAudioCtx = new AC();
    }
    if (avatarAudioCtx && !avatarMediaSrc) {
      avatarMediaSrc = avatarAudioCtx.createMediaElementSource(avatarAudioEl);
      avatarAnalyser = avatarAudioCtx.createAnalyser();
      avatarAnalyser.fftSize = 256;
      avatarTimeBuf = new Uint8Array(avatarAnalyser.fftSize);
      avatarMediaSrc.connect(avatarAnalyser);
      avatarAnalyser.connect(avatarAudioCtx.destination);
    }
    if (avatarAudioCtx && avatarAudioCtx.state === "suspended") {
      avatarAudioCtx.resume().catch(() => {});
    }
  } catch (_) {}
  return avatarAudioEl;
}

function sampleAvatarMouth() {
  if (!avatarSpeaking || !avatarAnalyser || !avatarTimeBuf) {
    avatarMouthLevel = lerp(avatarMouthLevel, 0, 0.35);
    return avatarMouthLevel;
  }
  avatarAnalyser.getByteTimeDomainData(avatarTimeBuf);
  let sum = 0;
  for (let i = 0; i < avatarTimeBuf.length; i++) {
    const v = (avatarTimeBuf[i] - 128) / 128;
    sum += v * v;
  }
  const rms = Math.sqrt(sum / avatarTimeBuf.length);
  const raw = clamp((rms - 0.012) * 7.2, 0, 1);
  avatarMouthLevel = lerp(avatarMouthLevel, raw, raw > avatarMouthLevel ? 0.58 : 0.28);
  return avatarMouthLevel;
}

let avatarGen = 0;

function stopAvatarSpeech() {
  avatarGen += 1;
  avatarSpeechQueue = [];
  if (avatarWatchdogTimer) {
    clearTimeout(avatarWatchdogTimer);
    avatarWatchdogTimer = null;
  }
  if (avatarEmoResetTimer) {
    clearTimeout(avatarEmoResetTimer);
    avatarEmoResetTimer = null;
  }
  if (avatarAudioEl) {
    try {
      avatarAudioEl.onended = null;
      avatarAudioEl.onerror = null;
      avatarAudioEl.oncanplaythrough = null;
      avatarAudioEl.onloadedmetadata = null;
      avatarAudioEl.pause();
      avatarAudioEl.removeAttribute("src");
      avatarAudioEl.load();
    } catch (_) {}
  }
  avatarSpeaking = false;
  document.body.classList.remove("is-speaking");
  avatarMouthLevel = 0;
  if (!camActive) {
    pose.mouthOpen = 0;
    targetPose.mouthOpen = 0;
  }
  currentAiEmotion = "default";
  refreshExpButtons();
  hideObsSpeechBubble();
  if (!micActive) {
    prevAvatarMouthSent = false;
    postState({ micMouth: null, micMouthForm: null, resetAiEmotion: true });
  }
}

function hideObsSpeechBubble() {
  if (obsBubbleHideTimer) {
    clearTimeout(obsBubbleHideTimer);
    obsBubbleHideTimer = null;
  }
  const el = $("obs-speech-bubble");
  if (el) el.classList.remove("visible");
}

function showObsSpeechBubble(meta) {
  const el = $("obs-speech-bubble");
  const zhEl = $("obs-bubble-zh");
  const jaEl = $("obs-bubble-ja");
  if (!el || !zhEl || !meta) return;
  // On /?obs=1, default bubble lives in /overlay draggable widget unless bubbleOnObsAvatar is explicitly enabled
  if (IS_OBS && !meta.bubbleOnObsAvatar) {
    hideObsSpeechBubble();
    return;
  }
  const enabled = meta.bubbleEnabled !== undefined ? Boolean(meta.bubbleEnabled) : Boolean(meta.subtitleEnabled);
  if (!enabled) {
    hideObsSpeechBubble();
    return;
  }
  if (meta.isHost && !meta.bubbleShowHost) {
    return;
  }
  const zhTxt = String(meta.zhText || meta.text || "").trim();
  if (!zhTxt) return;
  const jaTxt = String(meta.jaText || "").trim();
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
    el.style.fontSize = `${clamp(meta.bubbleFontSize, 14, 42)}px`;
  }
  if (typeof meta.bubblePosX === "number") {
    el.style.left = `${clamp(meta.bubblePosX, 5, 95)}%`;
  }
  if (typeof meta.bubblePosY === "number") {
    el.style.top = `${clamp(meta.bubblePosY, 4, 88)}%`;
  }
  if (obsBubbleHideTimer) {
    clearTimeout(obsBubbleHideTimer);
    obsBubbleHideTimer = null;
  }
  el.classList.add("visible");
  obsBubbleHideTimer = setTimeout(() => hideObsSpeechBubble(), 22000);
}

function enqueueAvatarSpeech(meta) {
  if (!meta || !meta.url) return;
  avatarSpeechQueue.push(meta);
  if (avatarSpeechQueue.length > 6) avatarSpeechQueue.shift();
  if (!avatarSpeaking) _playNextAvatarSpeech();
}

async function _playNextAvatarSpeech() {
  const gen = ++avatarGen;
  if (avatarWatchdogTimer) {
    clearTimeout(avatarWatchdogTimer);
    avatarWatchdogTimer = null;
  }
  if (avatarEmoResetTimer) {
    clearTimeout(avatarEmoResetTimer);
    avatarEmoResetTimer = null;
  }
  if (!avatarSpeechQueue.length) {
    avatarSpeaking = false;
    document.body.classList.remove("is-speaking");
    avatarMouthLevel = 0;
    if (!camActive) {
      pose.mouthOpen = 0;
      targetPose.mouthOpen = 0;
    }
    // Immediately clear server-side micMouth override so Seven returns to closed fang (11_闭嘴)
    if (!micActive) {
      prevAvatarMouthSent = false;
      postState({ micMouth: null, micMouthForm: null });
    }
    const holdSec = clamp(Number(lastAvatarBubbleHoldSec) || 2.5, 1.0, 12.0);
    const holdMs = Math.round(holdSec * 1000);
    // Sync /overlay bubble fade-out timing with actual audio end
    fetch("/api/studio/speech_done", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ holdSec }),
    }).catch(() => {});
    // Hold ~2.5s after speech finishes, then smoothly fade out bubble & reset expression to [默认]
    if (obsBubbleHideTimer) {
      clearTimeout(obsBubbleHideTimer);
      obsBubbleHideTimer = null;
    }
    obsBubbleHideTimer = setTimeout(() => {
      obsBubbleHideTimer = null;
      if (!avatarSpeaking) hideObsSpeechBubble();
    }, holdMs);
    if (currentAiEmotion !== "default") {
      avatarEmoResetTimer = setTimeout(() => {
        avatarEmoResetTimer = null;
        if (!avatarSpeaking && gen === avatarGen) {
          currentAiEmotion = "default";
          refreshExpButtons();
          postState({ expressions: {}, resetAiEmotion: true });
        }
      }, holdMs);
    }
    return;
  }
  const item = avatarSpeechQueue.shift();
  avatarSpeaking = true;
  document.body.classList.add("is-speaking");
  lastAvatarBubbleHoldSec = typeof item.bubbleHoldSec === "number" ? item.bubbleHoldSec : 2.5;
  if (item.emotion && item.emotion !== "default") {
    currentAiEmotion = normalizeEmotionKey(item.emotion);
    refreshExpButtons();
  }
  showObsSpeechBubble(item);
  const audio = _ensureAvatarPlayer();
  audio.volume = clamp(typeof item.volume === "number" ? item.volume : 0.95, 0, 1);

  // Ensure AudioContext is fully awake BEFORE playing sample 0 (prevents opening syllable clipping)
  if (avatarAudioCtx && avatarAudioCtx.state === "suspended") {
    try {
      await Promise.race([
        avatarAudioCtx.resume(),
        new Promise((r) => setTimeout(r, 300)),
      ]);
    } catch (_) {}
  }
  if (gen !== avatarGen) return;

  let finished = false;
  const done = () => {
    if (finished || gen !== avatarGen) return;
    finished = true;
    if (avatarWatchdogTimer) {
      clearTimeout(avatarWatchdogTimer);
      avatarWatchdogTimer = null;
    }
    audio.onended = null;
    audio.onerror = null;
    audio.oncanplaythrough = null;
    audio.onloadedmetadata = null;
    _playNextAvatarSpeech();
  };
  audio.onended = done;
  audio.onerror = done;
  const armWatchdog = (ms) => {
    if (avatarWatchdogTimer) clearTimeout(avatarWatchdogTimer);
    avatarWatchdogTimer = setTimeout(() => {
      if (gen !== avatarGen) return;
      try { audio.pause(); } catch (_) {}
      done();
    }, ms);
  };
  armWatchdog(18000);
  audio.onloadedmetadata = () => {
    if (gen !== avatarGen || finished) return;
    if (Number.isFinite(audio.duration) && audio.duration > 0) {
      armWatchdog(Math.max(12000, Math.round(audio.duration * 1000) + 5000));
    }
  };

  // Wait for audio buffer readiness before play() so first words are never dropped
  let started = false;
  const startPlay = () => {
    if (started || finished || gen !== avatarGen) return;
    started = true;
    audio.oncanplaythrough = null;
    try {
      audio.currentTime = 0;
    } catch (_) {}
    const p = audio.play();
    if (p && typeof p.catch === "function") {
      p.catch(() => done());
    }
  };
  audio.oncanplaythrough = startPlay;
  audio.src = item.url;
  try { audio.load(); } catch (_) {}
  setTimeout(startPlay, 220);
}

function applyStudioStatusUI(st) {
  if (IS_OBS || !st) return;
  const mode = st.mode || "semi";
  const labels = { semi: "① 半自动", auto: "② 全自动", mocap: "③ 纯面捕" };
  const autoHostOn = Boolean(st.autoHostSpeak);
  const descs = {
    semi: "鼠标跟随 + 仅中文口述主播本人弹幕（支持手机发 /半自动 /全自动 /面捕 远程切换）",
    auto: autoHostOn
      ? "鼠标跟随 + 主播中文代口(已开) + 本地 FAQ / AI 日语自动回复与切表情"
      : "鼠标跟随 + 本地 FAQ / AI 日语自动回复与切表情（全自动主播代口默认关闭，可在下方开启）",
    mocap: "纯摄像头面捕 + 真人麦克风口型（已停止一切皮套代说与 AI 回复）",
  };
  if ($("studio-mode-badge")) $("studio-mode-badge").textContent = labels[mode] || mode;
  if ($("studio-mode-desc")) $("studio-mode-desc").textContent = descs[mode] || "";
  document.querySelectorAll(".mode-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.mode === mode);
  });
  if ($("studio-host-box")) {
    $("studio-host-box").style.display = mode === "mocap" ? "none" : "flex";
  }
  if ($("studio-auto-uids")) {
    const uids = Array.isArray(st.autoHostUids) && st.autoHostUids.length ? st.autoHostUids.join(", ") : "未连接直播间";
    const names = Array.isArray(st.autoHostNames) && st.autoHostNames.length ? ` (${st.autoHostNames.join("/")})` : "";
    $("studio-auto-uids").textContent = `自动白名单 UID：${uids}${names}`;
  }
  if ($("input-host-uids") && Array.isArray(st.hostUids) && document.activeElement !== $("input-host-uids")) {
    $("input-host-uids").value = st.hostUids.join(", ");
  }
  if ($("select-host-speak-mode") && st.hostSpeakMode) $("select-host-speak-mode").value = st.hostSpeakMode;
  if ($("input-host-prefix") && st.hostPrefix !== undefined && document.activeElement !== $("input-host-prefix")) {
    $("input-host-prefix").value = st.hostPrefix;
  }
  if ($("chk-auto-host-speak")) $("chk-auto-host-speak").checked = Boolean(st.autoHostSpeak);
  const avEng = st.avatarEngine || "gsv_cpp";
  if ($("select-avatar-engine")) $("select-avatar-engine").value = avEng;
  if ($("avatar-tts-gsv-row")) $("avatar-tts-gsv-row").style.display = avEng === "gsv_cpp" ? "flex" : "none";
  if ($("avatar-tts-extra-box")) $("avatar-tts-extra-box").style.display = (avEng === "gsv_cpp" || avEng === "edge" || avEng === "sapi") ? "none" : "flex";
  if ($("avatar-tts-openai-row")) $("avatar-tts-openai-row").style.display = avEng === "openai_tts" ? "flex" : "none";
  if ($("avatar-tts-local-row")) $("avatar-tts-local-row").style.display = (avEng === "gptsovits" || avEng === "http_tts") ? "flex" : "none";
  if ($("input-gsv-timeout") && st.gsvTimeoutSec !== undefined && document.activeElement !== $("input-gsv-timeout")) {
    $("input-gsv-timeout").value = String(st.gsvTimeoutSec);
  }
  if ($("chk-gsv-opt")) $("chk-gsv-opt").checked = st.gsvOptimizeRealtime !== false;
  if ($("chk-gsv-failover")) $("chk-gsv-failover").checked = st.gsvAutoFailoverIgpu !== false;

  // Live GSV.CPP / Edge-TTS fallback status bar + active compute device
  const gsv = st.gsvStatus || null;
  const gsvDevSel = $("select-gsv-device");
  if (gsvDevSel && document.activeElement !== gsvDevSel) {
    const cfgDev = (gsv && gsv.configuredDevice) || st.gsvDevice || "vulkan:0";
    if ([...gsvDevSel.options].some((o) => o.value === cfgDev)) {
      gsvDevSel.value = cfgDev;
    }
  }
  const gsvBadge = $("gsv-engine-badge");
  const gsvInfo = $("gsv-preset-info");
  if (gsvBadge) {
    const rt = String(st.avatarRuntimeEngine || "");
    gsvBadge.classList.remove("live", "warn");
    if (avEng === "gsv_cpp") {
      const devShort = gsv?.device === "vulkan:1"
        ? "核显"
        : (gsv?.device === "cpu" ? "CPU" : (gsv?.device === "vulkan:0:conservative" ? "独显保守" : "独显安全"));
      if (rt.includes("兜底") || gsv?.watchdogPaused) {
        gsvBadge.textContent = "Edge-TTS 兜底";
        gsvBadge.classList.add("warn");
      } else if (gsv && gsv.ready) {
        gsvBadge.textContent = gsv.warming ? `GSV 预热中·${devShort}` : `GSV 就绪·${devShort}`;
        gsvBadge.classList.add("live");
      } else if (gsv && gsv.starting) {
        gsvBadge.textContent = `GSV 启动中·${devShort}`;
      } else {
        gsvBadge.textContent = "Edge-TTS 兜底";
        gsvBadge.classList.add("warn");
      }
    } else {
      gsvBadge.textContent = rt || avEng;
      gsvBadge.classList.add("live");
    }
  }
  if (gsvInfo) {
    if (gsv) {
      const zhP = gsv.zhPreset || "未匹配";
      const jaP = gsv.jaPreset || "未匹配";
      const devTag = gsv.deviceLabel || gsv.device || "vulkan:0";
      const foTag = gsv.failoverActive ? " · [已自动切核显保命]" : "";
      const healTag = gsv.autoRestartCount > 0 ? ` · 自愈${gsv.autoRestartCount}次` : "";
      const fb = st.avatarFallbackReason ? ` · 兜底: ${st.avatarFallbackReason}` : (gsv.lastError ? ` · ${gsv.lastError}` : "");
      gsvInfo.textContent = `算力:${devTag}${foTag}${healTag} · 中:${zhP} · 日:${jaP}${fb}`;
      gsvInfo.title = gsvInfo.textContent;
    } else {
      gsvInfo.textContent = `当前引擎: ${st.avatarRuntimeEngine || avEng}`;
    }
  }

  if ($("input-avatar-api-url") && st.avatarApiUrl !== undefined && document.activeElement !== $("input-avatar-api-url")) {
    $("input-avatar-api-url").value = st.avatarApiUrl;
  }
  if ($("input-avatar-model") && st.avatarModel !== undefined && document.activeElement !== $("input-avatar-model")) {
    $("input-avatar-model").value = st.avatarModel;
  }
  if ($("input-avatar-ref") && st.avatarRefAudio !== undefined && document.activeElement !== $("input-avatar-ref")) {
    $("input-avatar-ref").value = st.avatarRefAudio;
  }
  if ($("input-avatar-prompt") && st.avatarPromptText !== undefined && document.activeElement !== $("input-avatar-prompt")) {
    $("input-avatar-prompt").value = st.avatarPromptText;
  }
  if ($("input-avatar-voice") && st.avatarVoice !== undefined && document.activeElement !== $("input-avatar-voice")) {
    $("input-avatar-voice").value = st.avatarVoice;
  }
  if (typeof st.avatarRate === "number") {
    if ($("slider-avatar-rate")) $("slider-avatar-rate").value = String(st.avatarRate);
    if ($("val-avatar-rate")) $("val-avatar-rate").textContent = `${st.avatarRate.toFixed(2)}x`;
  }
  if ($("chk-bubble-enabled")) $("chk-bubble-enabled").checked = st.bubbleEnabled !== false;
  if ($("chk-bubble-show-ja")) $("chk-bubble-show-ja").checked = Boolean(st.bubbleShowJa);
  if ($("chk-bubble-show-host")) $("chk-bubble-show-host").checked = Boolean(st.bubbleShowHost);
  if ($("chk-bubble-obs-avatar")) $("chk-bubble-obs-avatar").checked = Boolean(st.bubbleOnObsAvatar);
  if (typeof st.bubbleFontSize === "number") {
    if ($("slider-bubble-size")) $("slider-bubble-size").value = String(st.bubbleFontSize);
    if ($("val-bubble-size")) $("val-bubble-size").textContent = `${st.bubbleFontSize}px`;
  }
  if ($("chk-avatar-monitor")) $("chk-avatar-monitor").checked = Boolean(st.monitorAvatarInDock);
  if ($("ai-key-badge")) {
    $("ai-key-badge").textContent = st.hasApiKey ? "已配 Key" : "未配 Key";
    $("ai-key-badge").classList.toggle("live", Boolean(st.hasApiKey));
  }
  if ($("select-ai-provider") && st.aiProvider) $("select-ai-provider").value = st.aiProvider;
  if ($("input-ai-baseurl") && st.aiBaseUrl !== undefined && document.activeElement !== $("input-ai-baseurl")) {
    $("input-ai-baseurl").value = st.aiBaseUrl;
  }
  if ($("input-ai-model") && st.aiModel !== undefined && document.activeElement !== $("input-ai-model")) {
    $("input-ai-model").value = st.aiModel;
  }
  if ($("input-ai-persona") && st.aiPersona !== undefined && document.activeElement !== $("input-ai-persona")) {
    $("input-ai-persona").value = st.aiPersona;
  }
  if ($("chk-ai-gift")) $("chk-ai-gift").checked = st.aiReplyGift !== false;
  if ($("chk-ai-sc")) $("chk-ai-sc").checked = st.aiReplySc !== false;
  if ($("input-ai-cd") && st.aiCooldownSec !== undefined) $("input-ai-cd").value = String(st.aiCooldownSec);
  if ($("input-ai-user-cd") && st.aiUserCooldownSec !== undefined) $("input-ai-user-cd").value = String(st.aiUserCooldownSec);
  if ($("input-banned-words") && Array.isArray(st.bannedWords) && document.activeElement !== $("input-banned-words")) {
    $("input-banned-words").value = st.bannedWords.join(", ");
  }
  if ($("studio-ai-stats")) {
    const errPart = st.lastError ? ` · 异常: ${st.lastError}` : "";
    $("studio-ai-stats").textContent = `FAQ命中: ${st.faqHits || 0} · AI回复: ${st.aiHits || 0} · 安全拦截: ${st.blockedCount || 0}${errPart}`;
  }
}

function saveStudioConfig(patch) {
  fetch("/api/studio/config", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(patch),
  })
    .then((r) => (r.ok ? r.json() : null))
    .then((res) => { if (res?.ok && res.status) applyStudioStatusUI(res.status); })
    .catch(() => {});
}

function renderKnowledgeBase(kb) {
  if (IS_OBS || !kb) return;
  const fList = $("kb-faq-list");
  if (fList) {
    fList.innerHTML = "";
    (kb.faqs || []).forEach((f) => {
      const row = document.createElement("div");
      row.className = "kb-item";
      const txt = document.createElement("span");
      txt.className = "kb-item-text";
      txt.title = `${(f.keywords || []).join("/")} -> ${f.reply}`;
      txt.textContent = `[${(f.keywords || []).slice(0, 2).join("/")}] ${f.reply}`;
      const del = document.createElement("button");
      del.className = "kb-del-btn";
      del.textContent = "删";
      del.onclick = () => {
        fetch("/api/knowledge/faq/delete", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ id: f.id }),
        })
          .then((r) => r.json())
          .then((res) => { if (res.ok && res.kb) renderKnowledgeBase(res.kb); })
          .catch(() => {});
      };
      row.appendChild(txt);
      row.appendChild(del);
      fList.appendChild(row);
    });
  }
  const docs = kb.docs || [];
  if ($("kb-doc-count")) $("kb-doc-count").textContent = `已导入 ${docs.length} 篇资料`;
  const dList = $("kb-doc-list");
  if (dList) {
    dList.innerHTML = "";
    docs.forEach((d) => {
      const row = document.createElement("div");
      row.className = "kb-item";
      const txt = document.createElement("span");
      txt.className = "kb-item-text";
      txt.textContent = `${d.name} (${d.length || (d.content || "").length}字)`;
      const del = document.createElement("button");
      del.className = "kb-del-btn";
      del.textContent = "删";
      del.onclick = () => {
        fetch("/api/knowledge/doc/delete", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ id: d.id }),
        })
          .then((r) => r.json())
          .then((res) => { if (res.ok && res.kb) renderKnowledgeBase(res.kb); })
          .catch(() => {});
      };
      row.appendChild(txt);
      row.appendChild(del);
      dList.appendChild(row);
    });
  }
}

function _ensureTtsPlayer() {
  if (!ttsAudioEl) {
    ttsAudioEl = new Audio();
    ttsAudioEl.crossOrigin = "anonymous";
    ttsAudioEl.preload = "auto";
  }
  try {
    if (!ttsAudioCtx) {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (AC) ttsAudioCtx = new AC();
    }
    if (ttsAudioCtx && !ttsMediaSrc) {
      ttsMediaSrc = ttsAudioCtx.createMediaElementSource(ttsAudioEl);
      ttsAnalyser = ttsAudioCtx.createAnalyser();
      ttsAnalyser.fftSize = 256;
      ttsTimeBuf = new Uint8Array(ttsAnalyser.fftSize);
      ttsMediaSrc.connect(ttsAnalyser);
      ttsAnalyser.connect(ttsAudioCtx.destination);
    }
    if (ttsAudioCtx && ttsAudioCtx.state === "suspended") {
      ttsAudioCtx.resume().catch(() => {});
    }
  } catch (_) {}
  return ttsAudioEl;
}

function sampleTtsMouth() {
  if (!ttsPlaying || !ttsLipSyncActive || !ttsAnalyser || !ttsTimeBuf) {
    ttsMouthLevel = lerp(ttsMouthLevel, 0, 0.35);
    return ttsMouthLevel;
  }
  ttsAnalyser.getByteTimeDomainData(ttsTimeBuf);
  let sum = 0;
  for (let i = 0; i < ttsTimeBuf.length; i++) {
    const v = (ttsTimeBuf[i] - 128) / 128;
    sum += v * v;
  }
  const rms = Math.sqrt(sum / ttsTimeBuf.length);
  const raw = clamp((rms - 0.015) * 6.5, 0, 1);
  ttsMouthLevel = lerp(ttsMouthLevel, raw, raw > ttsMouthLevel ? 0.55 : 0.28);
  return ttsMouthLevel;
}

function stopTtsPlayback() {
  ttsQueue = [];
  if (ttsWatchdogTimer) {
    clearTimeout(ttsWatchdogTimer);
    ttsWatchdogTimer = null;
  }
  if (ttsAudioEl) {
    try {
      ttsAudioEl.onended = null;
      ttsAudioEl.onerror = null;
      ttsAudioEl.pause();
      ttsAudioEl.removeAttribute("src");
      ttsAudioEl.load();
    } catch (_) {}
  }
  const wasSync = ttsPlaying && ttsLipSyncActive;
  ttsPlaying = false;
  ttsLipSyncActive = false;
  ttsMouthLevel = 0;
  if (wasSync && !micActive) {
    fetch("/api/state", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ micMouth: null, micMouthForm: null }),
    }).catch(() => {});
  }
}

function enqueueTtsPlayback(meta) {
  if (!meta || !meta.url) return;
  ttsQueue.push(meta);
  if (ttsQueue.length > 6) ttsQueue.shift();
  if (!ttsPlaying) _playNextTts();
}

async function _playNextTts() {
  if (ttsWatchdogTimer) {
    clearTimeout(ttsWatchdogTimer);
    ttsWatchdogTimer = null;
  }
  if (!ttsQueue.length) {
    const wasSync = ttsLipSyncActive;
    ttsPlaying = false;
    ttsLipSyncActive = false;
    ttsMouthLevel = 0;
    if (wasSync && !micActive) {
      fetch("/api/state", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ micMouth: null, micMouthForm: null }),
      }).catch(() => {});
    }
    return;
  }
  const item = ttsQueue.shift();
  ttsPlaying = true;
  // Channel B (Audience Danmaku Reader) NEVER drives Seven's mouth lip-sync
  ttsLipSyncActive = false;
  const nowEl = $("tts-now-text");
  if (nowEl && item.text) {
    nowEl.textContent = `正在播报：${item.text}`;
  }

  const audio = _ensureTtsPlayer();
  audio.volume = clamp(typeof item.volume === "number" ? item.volume : ttsVolume, 0, 1);

  if (ttsAudioCtx && ttsAudioCtx.state === "suspended") {
    try {
      await Promise.race([
        ttsAudioCtx.resume(),
        new Promise((r) => setTimeout(r, 280)),
      ]);
    } catch (_) {}
  }

  let finished = false;
  const done = (reason = "") => {
    if (finished) return;
    finished = true;
    if (ttsWatchdogTimer) {
      clearTimeout(ttsWatchdogTimer);
      ttsWatchdogTimer = null;
    }
    audio.onended = null;
    audio.onerror = null;
    audio.oncanplaythrough = null;
    if (reason && nowEl) {
      nowEl.textContent = reason;
    }
    _playNextTts();
  };

  audio.onended = () => done("");
  audio.onerror = () => done("播报音频加载失败，已自动跳过并继续下一条");
  // Watchdog: prevent permanent lockup if tab is suspended or onended never fires
  ttsWatchdogTimer = setTimeout(() => {
    try { audio.pause(); } catch (_) {}
    done("单条播报超时，已自动恢复下一条");
  }, 15000);

  let started = false;
  const startPlay = () => {
    if (started || finished) return;
    started = true;
    audio.oncanplaythrough = null;
    try { audio.currentTime = 0; } catch (_) {}
    const p = audio.play();
    if (p && typeof p.catch === "function") {
      p.catch(() => {
        done("浏览器拦截了自动播放，请点击「重置/恢复播报」或「试听播报」解锁音频");
      });
    }
  };
  audio.oncanplaythrough = startPlay;
  audio.src = item.url;
  try { audio.load(); } catch (_) {}
  setTimeout(startPlay, 200);
}

function applyTtsStatusUI(cfg) {
  if (IS_OBS || !cfg) return;
  const badge = $("tts-status-badge");
  const enabled = Boolean(cfg.enabled);
  if (badge) {
    if (enabled) {
      const engLabel = cfg.engine === "gptsovits" ? "SoVITS" : (cfg.activeEngine === "edge" ? "Edge" : "SAPI");
      badge.textContent = `开启 · ${engLabel}`;
      badge.classList.add("live");
    } else {
      badge.textContent = "已关闭";
      badge.classList.remove("live");
    }
  }
  if ($("chk-tts-enabled")) $("chk-tts-enabled").checked = enabled;
  if ($("chk-tts-sync-obs")) $("chk-tts-sync-obs").checked = Boolean(cfg.syncToObs);
  const ttsEng = cfg.engine || "edge";
  if ($("select-tts-engine")) $("select-tts-engine").value = ttsEng;
  if ($("tts-extra-box")) $("tts-extra-box").style.display = (ttsEng === "edge" || ttsEng === "sapi") ? "none" : "flex";
  if ($("tts-openai-row")) $("tts-openai-row").style.display = ttsEng === "openai_tts" ? "flex" : "none";
  if ($("tts-local-row")) $("tts-local-row").style.display = (ttsEng === "gptsovits" || ttsEng === "http_tts") ? "flex" : "none";
  if ($("input-tts-api-url") && cfg.apiUrl !== undefined && document.activeElement !== $("input-tts-api-url")) {
    $("input-tts-api-url").value = cfg.apiUrl;
  }
  if ($("input-tts-model") && cfg.model !== undefined && document.activeElement !== $("input-tts-model")) {
    $("input-tts-model").value = cfg.model;
  }
  if ($("input-tts-ref-audio") && cfg.refAudioPath !== undefined && document.activeElement !== $("input-tts-ref-audio")) {
    $("input-tts-ref-audio").value = cfg.refAudioPath;
  }
  if ($("input-tts-prompt") && cfg.promptText !== undefined && document.activeElement !== $("input-tts-prompt")) {
    $("input-tts-prompt").value = cfg.promptText;
  }
  if ($("input-tts-voice") && cfg.voice !== undefined && document.activeElement !== $("input-tts-voice")) {
    $("input-tts-voice").value = cfg.voice;
  }
  if (typeof cfg.rate === "number") {
    if ($("slider-tts-rate")) $("slider-tts-rate").value = String(cfg.rate);
    if ($("val-tts-rate")) $("val-tts-rate").textContent = `${cfg.rate.toFixed(2)}x`;
  }
  if (typeof cfg.volume === "number") {
    ttsVolume = cfg.volume;
    const pct = Math.round(cfg.volume * 100);
    if ($("slider-tts-vol")) $("slider-tts-vol").value = String(pct);
    if ($("val-tts-vol")) $("val-tts-vol").textContent = `${pct}%`;
  }
  if ($("chk-tts-chat")) $("chk-tts-chat").checked = cfg.readChat !== false;
  if ($("chk-tts-gift")) $("chk-tts-gift").checked = cfg.readGift !== false;
  if ($("chk-tts-sc")) $("chk-tts-sc").checked = cfg.readSc !== false;
  if ($("chk-tts-enter")) $("chk-tts-enter").checked = Boolean(cfg.readEnter);
  if ($("input-tts-tpl-chat") && cfg.tplChat !== undefined) $("input-tts-tpl-chat").value = cfg.tplChat;
  if ($("input-tts-tpl-gift") && cfg.tplGift !== undefined) $("input-tts-tpl-gift").value = cfg.tplGift;
  if ($("input-tts-tpl-sc") && cfg.tplSc !== undefined) $("input-tts-tpl-sc").value = cfg.tplSc;
  if ($("input-tts-tpl-enter") && cfg.tplEnter !== undefined) $("input-tts-tpl-enter").value = cfg.tplEnter;
}

function saveTtsConfig(patch) {
  fetch("/api/tts/config", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(patch),
  })
    .then((r) => (r.ok ? r.json() : null))
    .then((res) => { if (res?.ok && res.tts) applyTtsStatusUI(res.tts); })
    .catch(() => {});
}

function applyMusicStatusUI(m) {
  const el = $("music-now-text");
  if (!el) return;
  if (m && m.title) {
    const tag = m.status === "Playing" ? "▶ " : "⏸ ";
    el.textContent = m.artist ? `${tag}${m.title} — ${m.artist}` : `${tag}${m.title}`;
  } else {
    el.textContent = "未检测到播放中的音乐";
  }
}

// ---------------------------------------------------------------------------
// Microphone Lip-Sync
// ---------------------------------------------------------------------------
let micBusy = false;

function _cleanupMicResources() {
  micActive = false;
  micLevel = 0;
  micForm = 0.15;
  if (micStream) {
    try { micStream.getTracks().forEach((t) => { t.onended = null; t.stop(); }); } catch (_) {}
    micStream = null;
  }
  if (audioCtx) {
    try { audioCtx.close().catch(() => {}); } catch (_) {}
    audioCtx = null;
  }
  $("btn-mic")?.classList.remove("active");
}

async function toggleMic() {
  if (micBusy) return;
  micBusy = true;
  const btn = $("btn-mic");
  setError("");
  try {
    if (micActive) {
      _cleanupMicResources();
      postState({ micMouth: null, micMouthForm: null });
      updateDriveBadge();
      return;
    }
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true, video: false });
    micStream = stream;
    audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    const src = audioCtx.createMediaStreamSource(micStream);
    micAnalyser = audioCtx.createAnalyser();
    micAnalyser.fftSize = 512;
    src.connect(micAnalyser);
    micBuf = new Uint8Array(micAnalyser.fftSize);
    micFreqBuf = new Uint8Array(micAnalyser.frequencyBinCount);
    micActive = true;
    stream.getAudioTracks().forEach((t) => {
      t.onended = () => {
        if (micStream === stream && micActive) {
          _cleanupMicResources();
          postState({ micMouth: null, micMouthForm: null });
          updateDriveBadge();
          showToast("麦克风设备已断开");
        }
      };
    });
    btn?.classList.add("active");
    updateDriveBadge();
    showToast("麦克风对口型已开启");
  } catch (err) {
    _cleanupMicResources();
    setError(`无法访问麦克风：${err.message || "请在浏览器地址栏允许麦克风权限"}`);
  } finally {
    micBusy = false;
  }
}

function sampleMicLevel() {
  if (!micActive || !micAnalyser || !micBuf) return 0;
  micAnalyser.getByteTimeDomainData(micBuf);
  let sumSq = 0;
  for (let i = 0; i < micBuf.length; i++) {
    const v = (micBuf[i] - 128) / 128;
    sumSq += v * v;
  }
  const rms = Math.sqrt(sumSq / micBuf.length);
  const gated = clamp((rms - 0.015) * 7.5, 0, 1);
  micLevel = lerp(micLevel, gated, 0.35);

  if (micFreqBuf) {
    micAnalyser.getByteFrequencyData(micFreqBuf);
    let lowE = 0;
    let highE = 0;
    for (let i = 2; i <= 10; i++) lowE += micFreqBuf[i];
    for (let i = 12; i <= 40; i++) highE += micFreqBuf[i];
    const ratio = (highE - lowE * 1.15) / (lowE + highE + 1);
    const targetForm = gated > 0.05 ? clamp(ratio * 1.4, -0.85, 0.85) : 0.15;
    micForm = lerp(micForm, targetForm, 0.25);
  }
  return micLevel;
}

// ---------------------------------------------------------------------------
// Local Python Built-in / Phone Link Webcam Face Tracking + Global Mouse Follow
// ---------------------------------------------------------------------------
async function loadCameraDevices() {
  if (IS_OBS) return;
  const sel = $("select-cam");
  if (!sel) return;
  const prev = sel.value;
  try {
    const r = await fetch("/api/cam/devices");
    const data = await r.json();
    if (data.ok && Array.isArray(data.devices) && data.devices.length > 0) {
      sel.innerHTML = "";
      data.devices.forEach((d) => {
        const opt = document.createElement("option");
        opt.value = String(d.index);
        opt.textContent = `[${d.index}] ${d.name}`;
        sel.appendChild(opt);
      });
      if ([...sel.options].some((o) => o.value === prev)) {
        sel.value = prev;
      }
    }
  } catch (_) {}
}

function applyMouseUI(active) {
  const btn = $("btn-mouse");
  mouseActive = active;
  if (btn) {
    btn.textContent = active ? "全局鼠标：开" : "全局鼠标追视";
    btn.classList.toggle("active", active);
  }
  updateDriveBadge();
}

async function toggleMouseFollow() {
  setError("");
  if (mouseActive) {
    await fetch("/api/mouse/stop", { method: "POST" }).catch(() => {});
    applyMouseUI(false);
    showToast("已关闭全局鼠标追视");
    return;
  }

  try {
    const resp = await fetch("/api/mouse/start", { method: "POST" });
    const data = await resp.json();
    if (!resp.ok || !data.ok) {
      throw new Error(data.error || "全局鼠标追视启动失败");
    }
    applyCameraUI(false);
    applyMouseUI(true);
    showToast("全局鼠标追视已开启（切出窗口或打游戏也会跟随指针）");
  } catch (err) {
    applyMouseUI(false);
    setError(err.message || "无法启动全局鼠标追视");
  }
}

function applyCameraUI(active, sourceName = "") {
  const btn = $("btn-cam");
  const calBtn = $("btn-calibrate");
  const wrap = $("webcam-preview-wrap");
  const streamImg = $("webcam-stream");
  const wasActive = camActive;
  camActive = active;

  if (active) {
    if (sourceName) camSourceName = sourceName;
    if (btn) {
      btn.textContent = "关闭摄像头面捕";
      btn.classList.add("active");
    }
    if (calBtn) calBtn.style.display = "block";
    if (wrap) wrap.classList.add("visible");
    if (streamImg && (!wasActive || !streamImg.getAttribute("src"))) {
      streamImg.src = `/api/cam/stream?t=${Date.now()}`;
    }
  } else {
    camFaceDetected = false;
    camSourceName = "";
    if (btn) {
      btn.textContent = "摄像头面捕";
      btn.classList.remove("active");
    }
    if (calBtn) calBtn.style.display = "none";
    if (wrap) wrap.classList.remove("visible");
    if (streamImg) streamImg.src = "";
  }
  updateDriveBadge();
}

async function toggleCamera() {
  const btn = $("btn-cam");
  setError("");

  if (camActive) {
    await fetch("/api/cam/stop", { method: "POST" }).catch(() => {});
    applyCameraUI(false);
    showToast("已关闭摄像头面捕");
    return;
  }

  const urlVal = ($("input-cam-url")?.value || "").trim();
  const selVal = Number($("select-cam")?.value || 0);
  const source = urlVal ? urlVal : selVal;

  btn.textContent = "启动摄像头...";
  try {
    const resp = await fetch("/api/cam/start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ source }),
    });
    const data = await resp.json();
    if (!resp.ok || !data.ok) {
      throw new Error(data.error || "摄像头启动失败");
    }
    applyMouseUI(false);
    applyCameraUI(true, data.sourceName || "");
    showToast(`摄像头面捕已启动: ${data.sourceName || source}`);
  } catch (err) {
    applyCameraUI(false);
    setError(err.message || "无法启动摄像头");
  }
}

async function calibrateCamera() {
  await fetch("/api/cam/calibrate", { method: "POST" }).catch(() => {});
  showToast("面部中性姿态已归零校准");
}

function pollCameraStatus() {
  if (IS_OBS) return;
  setInterval(async () => {
    if (!camActive) return;
    try {
      const r = await fetch("/api/cam/status");
      const s = await r.json();
      if (!s.running) {
        applyCameraUI(false);
        if (s.error) setError(s.error);
      } else {
        camFaceDetected = Boolean(s.face_detected);
        updateDriveBadge();
      }
    } catch (_) {}
  }, 600);
}

// ---------------------------------------------------------------------------
// Rendering & Physics Loop
// ---------------------------------------------------------------------------
function resizeCanvas() {
  if (!window.innerWidth || !window.innerHeight) return;
  const baseScale = IS_OBS ? obsSuperSample : Math.min(window.devicePixelRatio || 1, 1.5);
  let w = Math.floor(window.innerWidth * baseScale);
  let h = Math.floor(window.innerHeight * baseScale);
  const maxCap = IS_OBS ? (Number.isFinite(ssParam) ? 2880 : 1920) : 1600;
  const maxDim = Math.max(w, h);
  if (maxDim > maxCap) {
    const capRatio = maxCap / maxDim;
    w = Math.floor(w * capRatio);
    h = Math.floor(h * capRatio);
  }
  if (w > 0 && h > 0 && (canvas.width !== w || canvas.height !== h)) {
    canvas.width = w;
    canvas.height = h;
  }
}

function drawPivot(targetCtx, img, px, py, rotRad, scaleX = 1, scaleY = 1, dx = 0, dy = 0, alpha = 1) {
  if (!img || !img.complete || !img.naturalWidth || alpha <= 0.004) return;
  targetCtx.save();
  targetCtx.globalAlpha *= alpha;
  targetCtx.translate(px + dx, py + dy);
  if (rotRad !== 0) targetCtx.rotate(rotRad);
  if (scaleX !== 1 || scaleY !== 1) targetCtx.scale(scaleX, scaleY);
  targetCtx.drawImage(img, (img._ox || 0) - px, (img._oy || 0) - py);
  targetCtx.restore();
}

function renderClippedEye(eCtx, eBox, scleraImg, irisImg, lineImg, eyeOpen, ballX, ballY) {
  eCtx.clearRect(0, 0, eBox.w, eBox.h);
  const oy = clamp(eyeOpen, 0.04, 1.05);
  const innerAlpha = clamp((eyeOpen - 0.08) / 0.16, 0, 1);
  const lx = eBox.cx - eBox.x;
  const ly = eBox.cy - eBox.y;

  if (innerAlpha > 0.01) {
    eCtx.save();
    eCtx.globalAlpha = innerAlpha;
    eCtx.globalCompositeOperation = "source-over";
    eCtx.translate(lx, ly);
    eCtx.scale(1, oy);
    eCtx.drawImage(scleraImg, (scleraImg._ox || 0) - eBox.cx, (scleraImg._oy || 0) - eBox.cy);
    eCtx.restore();

    eCtx.save();
    eCtx.globalCompositeOperation = "source-atop";
    const ix = ballX * 11;
    const iy = ballY * 6.5;
    const irisScaleY = lerp(0.86, 1.0, oy);
    eCtx.translate(lx + ix, ly + iy);
    eCtx.scale(1, irisScaleY);
    eCtx.globalAlpha = innerAlpha;
    eCtx.drawImage(irisImg, (irisImg._ox || 0) - eBox.cx, (irisImg._oy || 0) - eBox.cy);
    eCtx.restore();
  }

  eCtx.save();
  eCtx.globalCompositeOperation = "source-over";
  eCtx.translate(lx, ly + (1 - oy) * 9);
  eCtx.scale(1, lerp(0.16, 1.0, oy));
  eCtx.drawImage(lineImg, (lineImg._ox || 0) - eBox.cx, (lineImg._oy || 0) - eBox.cy);
  eCtx.restore();
}

function drawLiveMouth(targetCtx, cx, cy, mouthOpen, mouthForm, alpha = 1) {
  if (alpha <= 0.004) return;
  const open = clamp(mouthOpen, 0, 1);
  const form = clamp(mouthForm ?? 0.15, -1, 1);

  const pucker = form < 0 ? -form : 0;
  const hw = lerp(23.5, 31.0, (form + 1) * 0.5) * lerp(1.0, 0.78, open * pucker);
  const cornerY = cy - form * 4.2 + open * 1.2;

  targetCtx.save();
  targetCtx.globalAlpha *= alpha;
  targetCtx.lineCap = "round";
  targetCtx.lineJoin = "round";

  if (open < 0.045) {
    // Crisp closed anime smile curve + subtle right fang peek (matches 11_闭嘴_MouthClosed.png)
    const midY = cy + 3.4 - form * 1.4;
    targetCtx.beginPath();
    targetCtx.moveTo(cx - hw, cornerY);
    targetCtx.quadraticCurveTo(cx, midY, cx + hw, cornerY);
    targetCtx.strokeStyle = "#562218";
    targetCtx.lineWidth = 2.3;
    targetCtx.stroke();

    if (form >= -0.2) {
      targetCtx.beginPath();
      targetCtx.moveTo(cx + hw * 0.44, cornerY + 0.4);
      targetCtx.lineTo(cx + hw * 0.58, cornerY + 2.8);
      targetCtx.lineTo(cx + hw * 0.68, cornerY - 0.2);
      targetCtx.closePath();
      targetCtx.fillStyle = "#fffbf3";
      targetCtx.fill();
    }
    targetCtx.restore();
    return;
  }

  // Continuous Live2D-style clipped Bezier mouth cavity (0 opacity crossfade, 0 ghosting)
  const topMidY = cy - 1.5 - open * 5.2;
  const botMidY = cy + 3.0 + open * 31.5;

  const traceMouthPath = () => {
    targetCtx.beginPath();
    targetCtx.moveTo(cx - hw, cornerY);
    targetCtx.quadraticCurveTo(cx, topMidY, cx + hw, cornerY);
    targetCtx.bezierCurveTo(
      cx + hw * 0.85,
      lerp(cornerY, botMidY, 0.82),
      cx + hw * 0.42,
      botMidY,
      cx,
      botMidY
    );
    targetCtx.bezierCurveTo(
      cx - hw * 0.42,
      botMidY,
      cx - hw * 0.85,
      lerp(cornerY, botMidY, 0.82),
      cx - hw,
      cornerY
    );
    targetCtx.closePath();
  };

  // Clipped interior: cavity gradient + pink tongue + Seven's right fang
  targetCtx.save();
  traceMouthPath();
  targetCtx.clip();

  const cavGrad = targetCtx.createLinearGradient(0, topMidY, 0, botMidY);
  cavGrad.addColorStop(0.0, "#6e292b");
  cavGrad.addColorStop(0.45, "#a64c53");
  cavGrad.addColorStop(1.0, "#c4646c");
  targetCtx.fillStyle = cavGrad;
  targetCtx.fillRect(cx - hw - 4, topMidY - 4, hw * 2 + 8, botMidY - topMidY + 8);

  // Rounded pink tongue rising gently at bottom of cavity
  const tongueY = lerp(botMidY + 4, botMidY - 5.5, open);
  targetCtx.beginPath();
  targetCtx.ellipse(cx, tongueY, hw * 0.68, 8 + open * 7, 0, 0, Math.PI * 2);
  targetCtx.fillStyle = "#ec8b8c";
  targetCtx.fill();

  // Subtle upper teeth edge + Seven's signature right fang
  if (open > 0.14) {
    const fangSize = clamp((open - 0.1) * 1.4, 0.25, 1.0);
    const fx = cx + hw * 0.56;
    const fy = lerp(cornerY, topMidY, 0.35) - 0.5;
    targetCtx.beginPath();
    targetCtx.moveTo(fx - 4.5, fy - 1);
    targetCtx.lineTo(fx, fy + 6.5 * fangSize);
    targetCtx.lineTo(fx + 4.2, fy - 1);
    targetCtx.closePath();
    targetCtx.fillStyle = "#ffffff";
    targetCtx.fill();
  }

  targetCtx.restore();

  // Crisp upper lip stroke + delicate lower lip contour
  targetCtx.beginPath();
  targetCtx.moveTo(cx - hw, cornerY);
  targetCtx.quadraticCurveTo(cx, topMidY, cx + hw, cornerY);
  targetCtx.strokeStyle = "#4a1d1b";
  targetCtx.lineWidth = 2.6;
  targetCtx.stroke();

  traceMouthPath();
  targetCtx.strokeStyle = "rgba(74, 29, 27, 0.72)";
  targetCtx.lineWidth = 1.6;
  targetCtx.stroke();

  targetCtx.restore();
}

let lastTime = performance.now();
let lastTickErrTs = 0;
let _cachedCorridor = { ts: 0, dockShiftNorm: 0, topBarShiftNorm: 0.015 };

function invalidateCorridorLayout() {
  _cachedCorridor.ts = 0;
}
window.addEventListener("resize", invalidateCorridorLayout);

// Canvas 2D contextlost/contextrestored: recover cleanly after any external GPU driver TDR reset
canvas?.addEventListener("contextlost", () => {
  reportDebugLog("canvas_contextlost", { w: canvas.width, h: canvas.height });
});
canvas?.addEventListener("contextrestored", () => {
  reportDebugLog("canvas_contextrestored", { w: canvas.width, h: canvas.height });
  try {
    canvas.width = 0;
    resizeCanvas();
  } catch (_) {}
});

function tick(now) {
  requestAnimationFrame(tick);
  if (!IS_OBS && document.hidden) {
    lastTime = now;
    return;
  }
  // Cap OBS avatar strictly to ~60fps (prevents 144Hz/165Hz double-work) and console preview to ~30fps to save RTX 5060 VRAM/GPU for games & OBS!
  const minFrameMs = IS_OBS ? 15.5 : 32.0;
  if (now - lastTime < minFrameMs) return;
  try {
  const dt = Math.min((now - lastTime) / 1000, 0.05);
  lastTime = now;
  const tSec = now / 1000;

  resizeCanvas();
  if (!canvas.width || !canvas.height) return;

  if (assetsReady) {
    if (!IS_OBS) {
      if (!camActive && !mouseActive) {
        const idleBreathYaw = Math.sin(tSec * 0.85) * 0.10 + Math.sin(tSec * 0.37) * 0.06;
        const idlePitch = Math.sin(tSec * 1.15) * 0.07;
        const mouseRecent = now - lastMouseMoveTs < 4500;
        const mx = mouseRecent ? mouseNormX : Math.sin(tSec * 0.6) * 0.15;
        const my = mouseRecent ? mouseNormY : Math.cos(tSec * 0.5) * 0.10;

        targetPose.angleX = clamp(mx * 0.65 + idleBreathYaw, -1, 1);
        targetPose.angleY = clamp(-my * 0.45 + idlePitch, -1, 1);
        targetPose.angleZ = clamp(mx * 0.25 + Math.sin(tSec * 0.7) * 0.08, -1, 1);
        targetPose.headX = clamp(mx * 0.35 + idleBreathYaw * 0.4, -1, 1);
        targetPose.bodyAngleX = clamp(mx * 0.35 + Math.sin(tSec * 0.85) * 0.09, -1, 1);
        targetPose.eyeBallX = clamp(mx * 0.9, -1, 1);
        targetPose.eyeBallY = clamp(my * 0.85, -1, 1);
        targetPose.browY = Math.sin(tSec * 1.3) * 0.08;

        if (blinkPhase < 0 && now >= nextBlinkAt) blinkPhase = 0;
        let blinkVal = 1.0;
        if (blinkPhase >= 0) {
          blinkPhase += dt;
          const dur = 0.17;
          if (blinkPhase >= dur) {
            blinkPhase = -1;
            nextBlinkAt = now + 2200 + Math.random() * 3400;
          } else {
            const u = blinkPhase / dur;
            blinkVal = u < 0.45 ? 1 - u / 0.45 : (u - 0.45) / 0.55;
          }
        }
        targetPose.eyeLOpen = blinkVal;
        targetPose.eyeROpen = blinkVal;
        const micOpen = micActive ? sampleMicLevel() : 0;
        const avOpen = avatarSpeaking ? sampleAvatarMouth() : 0;
        targetPose.mouthOpen = Math.max(micOpen, avOpen);
        targetPose.mouthForm = micActive ? micForm : (avOpen > 0.05 ? 0.2 : 0.15);
      } else if (micActive || avatarSpeaking) {
        const micOpen = micActive ? sampleMicLevel() : 0;
        const avOpen = avatarSpeaking ? sampleAvatarMouth() : 0;
        const camOpen = camActive ? (Number(targetPose._camMouthOpen) || 0) : 0;
        targetPose.mouthOpen = Math.max(micOpen, avOpen, camOpen);
        targetPose.mouthForm = micActive ? micForm : (avOpen > 0.05 ? 0.2 : (camActive ? (Number(targetPose._camMouthForm) || 0.15) : 0.2));
      }
    } else if (avatarSpeaking) {
      // On OBS (/?obs=1), drive mouth directly from Avatar Speech audio envelope (never stick open)
      targetPose.mouthOpen = sampleAvatarMouth();
      targetPose.mouthForm = 0.2;
    }

    const sm = 1 - Math.exp(-16 * dt);
    for (const k of Object.keys(pose)) {
      pose[k] = lerp(pose[k], targetPose[k], sm);
    }

    const esm = 1 - Math.exp(-11 * dt);
    for (const k of Object.keys(expWeight)) {
      expWeight[k] = lerp(expWeight[k], expToggles[k] ? 1 : 0, esm);
    }
    for (const ek of Object.keys(aiEmoWeight)) {
      aiEmoWeight[ek] = lerp(aiEmoWeight[ek], currentAiEmotion === ek ? 1 : 0, esm);
    }
    tailWeight = lerp(tailWeight, viewState.showTail ? 1 : 0, esm);

    const speechBounce = pose.mouthOpen * 0.22;
    const ahogeRot = ahogeSpring.step(pose.angleX * 0.26 - pose.angleZ * 0.22 + Math.sin(tSec * 4.5) * speechBounce * 0.35, dt);
    const bangsShift = bangsSpring.step(pose.angleX * 10 - pose.angleZ * 6, dt);
    const backHairShift = backHairSpring.step(pose.angleX * 14 - pose.angleZ * 8, dt);
    const tailRot = tailSpring.step(pose.bodyAngleX * 0.18 + Math.sin(tSec * 1.9) * 0.045, dt);

    const breathVal = Math.sin(tSec * 2.1) * 0.5 + 0.5;
    const bodyLift = -breathVal * 4.5 - pose.mouthOpen * 2.2;
    const bodyDx = (pose.headX || 0) * 34 + pose.bodyAngleX * 14;
    const bodyTilt = pose.bodyAngleX * 0.062 + (pose.headX || 0) * 0.032;

    const carrotChew = expWeight.carrot > 0.05 ? Math.sin(tSec * 7.5) * expWeight.carrot : 0;
    const angryPuff = aiEmoWeight.angry > 0.05 ? Math.sin(tSec * 5.0) * 0.9 * aiEmoWeight.angry : 0;

    ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = "high";

    ctx.save();
    const cw = canvas.width;
    const ch = canvas.height;
    let baseScale, focusX, focusY;
    if (viewState.framing === "half") {
      baseScale = Math.min(cw / 1180, ch / 1540) * viewState.zoom;
      focusX = 876;
      focusY = 805;
    } else {
      baseScale = Math.min(cw / (MODEL_W + 80), ch / (MODEL_H + 80)) * viewState.zoom;
      focusX = 876;
      focusY = 1190;
    }
    // In studio console (non-OBS), visually center Seven in the open stage corridor without triggering 60Hz forced layout reflows!
    let dockShiftPx = 0;
    let topBarShiftPx = 0;
    if (!IS_OBS) {
      if (now - _cachedCorridor.ts > 450) {
        _cachedCorridor.ts = now;
        const dockEl = $("control-dock");
        const dockHidden = !dockEl || dockEl.classList.contains("collapsed");
        if (!dockHidden && window.innerWidth > 900) {
          const vw = Math.max(window.innerWidth, 1);
          const dockRect = dockEl.getBoundingClientRect();
          const rightEdge = dockRect.width > 0 ? dockRect.left : vw;
          let leftEdge = 0;
          let hasTopBar = false;
          for (const cid of ["status-bar", "quick-exp-bar", "ciel-ration-card"]) {
            const el = $(cid);
            if (!el || el.classList.contains("collapsed")) continue;
            const r = el.getBoundingClientRect();
            if (r.width <= 0 || r.height <= 0) continue;
            if (r.width < vw * 0.42 && r.left < vw * 0.25) {
              leftEdge = Math.max(leftEdge, r.right);
            } else if (cid === "status-bar" && r.width > vw * 0.6 && r.top < 120) {
              hasTopBar = true;
            }
          }
          const corridorCenter = (leftEdge + rightEdge) * 0.5;
          _cachedCorridor.dockShiftNorm = (corridorCenter - vw * 0.5) / vw;
          _cachedCorridor.topBarShiftNorm = hasTopBar ? 0.032 : 0.015;
        } else {
          _cachedCorridor.dockShiftNorm = 0;
          _cachedCorridor.topBarShiftNorm = 0;
        }
      }
      dockShiftPx = _cachedCorridor.dockShiftNorm * cw;
      topBarShiftPx = _cachedCorridor.topBarShiftNorm * ch;
    }
    ctx.translate(cw * 0.5 + dockShiftPx + viewState.panXNorm * cw, ch * 0.5 + topBarShiftPx + viewState.panYNorm * ch);
    ctx.scale(baseScale, baseScale);
    ctx.translate(-focusX, -focusY);

    // Parent Body Transform (anchored at lower torso so all child parts move together without clipping)
    ctx.save();
    ctx.translate(876 + bodyDx, 1280 + bodyLift);
    ctx.rotate(bodyTilt);
    ctx.scale(1, 1 + breathVal * 0.004);
    ctx.translate(-876, -1280);

    if (tailWeight > 0.01) {
      drawPivot(ctx, imgs.tail, 1015, 1110, tailRot, 1, 1, 0, 0, tailWeight);
    }

    const headPx = 876;
    const headPy = 515;
    const hRot = pose.angleZ * 0.24;
    const hDx = pose.angleX * 10;
    const hDy = -pose.angleY * 6 + angryPuff;
    const hScaleX = 1 - Math.abs(pose.angleX) * 0.035;

    const applyHeadTransform = (targetCtx) => {
      targetCtx.translate(headPx + hDx, headPy + hDy);
      targetCtx.rotate(hRot);
      targetCtx.scale(hScaleX, 1);
      targetCtx.translate(-headPx, -headPy);
    };

    // Child 1: Back Hair (locked tightly to Head Transform)
    ctx.save();
    applyHeadTransform(ctx);
    const backHairDx = clamp(-pose.angleX * 2.2 + backHairShift * 0.06, -3.5, 3.5);
    const backHairRot = clamp(backHairShift * 0.0004, -0.005, 0.005);
    drawPivot(ctx, imgs.backHair, headPx, headPy, backHairRot, 1, 1, backHairDx, 0);
    ctx.restore();

    // Child 2: Default Arms & Torso (inside Body Transform -> zero shoulder detachment)
    const defaultArmAlpha = clamp(1 - expWeight.carrot, 0, 1);
    if (defaultArmAlpha > 0.01) {
      drawPivot(ctx, imgs.armR, 740, 620, -breathVal * 0.012, 1, 1, 0, 0, defaultArmAlpha);
      drawPivot(ctx, imgs.armL, 1012, 620, breathVal * 0.012, 1, 1, 0, 0, defaultArmAlpha);
    }

    if (imgs.torsoLegs) {
      ctx.drawImage(imgs.torsoLegs, imgs.torsoLegs._ox || 0, imgs.torsoLegs._oy || 0);
    }

    // Child 3: Face Base + Facial Features (inside Head Transform)
    ctx.save();
    applyHeadTransform(ctx);

    if (imgs.faceBase) {
      ctx.drawImage(imgs.faceBase, imgs.faceBase._ox || 0, imgs.faceBase._oy || 0);
    }

    const layeredEmoW = clamp(
      aiEmoWeight.serious + aiEmoWeight.smug + aiEmoWeight.aggrieved +
      aiEmoWeight.sweat + aiEmoWeight.angry + aiEmoWeight.deadpan,
      0,
      1
    );
    const customEyeOverlayW = layeredEmoW;
    const aiEmoActiveW = clamp(aiEmoWeight.happy + customEyeOverlayW, 0, 1);
    // Original soft blush for default, happy & serious; other v3 atomic expressions draw their own matched cheek blush independently!
    const normalBlushAlpha = clamp(lerp(0.55, 1.0, expWeight.blush) * (1 - clamp(customEyeOverlayW - aiEmoWeight.serious, 0, 1)), 0, 1);
    if (normalBlushAlpha > 0.01) {
      drawPivot(ctx, imgs.blush, 876, 452, 0, 1, 1, pose.angleX * 8.0, -pose.angleY * 5.0, normalBlushAlpha);
    }

    const fxDx = pose.angleX * 9.5;
    const fxDy = -pose.angleY * 6.5;

    // Atomic layered expressions descriptor (true independent blush / clipped iris+sclera / eyelashes / eyebrows / sweatdrop)
    const layeredExprs = [
      {
        w: aiEmoWeight.serious,
        sclera: imgs.v3SeriousSclera, iris: imgs.v3SeriousIris,
        lashes: imgs.v3SeriousEyelashes, brows: imgs.v3SeriousEyebrows,
      },
      {
        w: aiEmoWeight.smug,
        blush: imgs.v3SmugBlush, sclera: imgs.v3SmugSclera, iris: imgs.v3SmugIris,
        lashes: imgs.v3SmugEyelashes, brows: imgs.v3SmugEyebrows,
      },
      {
        w: aiEmoWeight.aggrieved,
        blush: imgs.v3AggrievedBlush, sclera: imgs.v3AggrievedSclera, iris: imgs.v3AggrievedIris,
        lashes: imgs.v3AggrievedEyelashes, brows: imgs.v3AggrievedEyebrows,
      },
      {
        w: aiEmoWeight.sweat,
        blush: imgs.v3SweatBlush, sclera: imgs.v3SweatSclera, iris: imgs.v3SweatIris,
        lashes: imgs.v3SweatEyelashes, brows: imgs.v3SweatEyebrows, sweatdrop: imgs.v3SweatSweatdrop,
      },
      {
        w: aiEmoWeight.angry,
        blush: imgs.v3AngryBlush, sclera: imgs.v3AngrySclera, iris: imgs.v3AngryIris,
        lashes: imgs.v3AngryEyelashes, brows: imgs.v3AngryEyebrows,
      },
      {
        w: aiEmoWeight.deadpan,
        blush: imgs.v3DeadpanBlush, sclera: imgs.v3DeadpanSclera, iris: imgs.v3DeadpanIris,
        lashes: imgs.v3DeadpanEyelashes, brows: imgs.v3DeadpanEyebrows,
      },
    ];

    // Layer 1 (Z-order bottom): Atomic expression cheek blush
    for (const ex of layeredExprs) {
      if (ex.w > 0.01 && ex.blush) {
        const blushBoost = lerp(0.85, 1.0, expWeight.blush);
        drawPivot(ctx, ex.blush, 876, 448, 0, 1, 1, pose.angleX * 8.0, -pose.angleY * 5.0, ex.w * blushBoost);
      }
    }

    const drawIdleMouth = (alpha) => {
      if (alpha <= 0.005) return;
      const idleVariants = [
        [aiEmoWeight.smug, imgs.mouthSmugIdle],
        [aiEmoWeight.aggrieved, imgs.mouthAggrievedIdle],
        [aiEmoWeight.sweat, imgs.mouthSweatIdle],
        [aiEmoWeight.angry, imgs.mouthAngryIdle],
        [aiEmoWeight.deadpan, imgs.mouthDeadpanIdle],
      ];
      let customIdleW = 0;
      for (const [w, im] of idleVariants) {
        if (w > 0.01 && im) {
          drawPivot(ctx, im, 876, 485, 0, 1, 1, fxDx, fxDy, alpha * w);
          customIdleW += w;
        }
      }
      const origW = clamp(1 - customIdleW, 0, 1);
      if (origW > 0.01) {
        // Default / happy / serious ALWAYS use the original cute fang smile (11_闭嘴_MouthClosed.png)
        drawPivot(ctx, imgs.mouthClosed, 876, 485, 0, 1, 1, fxDx, fxDy, alpha * origW);
      }
    };

    const normalMouthAlpha = clamp(1 - expWeight.carrot, 0, 1);
    if (normalMouthAlpha > 0.01) {
      if (pose.mouthOpen < 0.055) {
        drawIdleMouth(normalMouthAlpha);
      } else {
        // Reuse the cute compact smiling-eyes open mouth (mouthLaughFang) for default/happy/serious/smug,
        // and use each v3 atomic expression's tailored compact open mouth for aggrieved/sweat/angry/deadpan!
        const openMouthMap = [
          [aiEmoWeight.aggrieved, imgs.v3AggrievedMouthOpen, true],
          [aiEmoWeight.sweat, imgs.v3SweatMouthOpen, true],
          [aiEmoWeight.angry, imgs.v3AngryMouthOpen, true],
          [aiEmoWeight.deadpan, imgs.v3DeadpanMouthOpen, true],
        ];
        let chosenMouth = imgs.mouthLaughFang;
        let isCompactV3 = false;
        let bestW = 0.25;
        for (const [w, im, compact] of openMouthMap) {
          if (w > bestW && im) {
            bestW = w;
            chosenMouth = im;
            isCompactV3 = compact;
          }
        }
        if (chosenMouth) {
          const openNorm = clamp((pose.mouthOpen - 0.055) / 0.945, 0, 1);
          const blendIn = clamp(openNorm / 0.14, 0, 1);
          if (blendIn < 0.99) {
            drawIdleMouth(normalMouthAlpha * (1 - blendIn));
          }
          const sy = isCompactV3
            ? lerp(0.42, 1.0, Math.pow(openNorm, 0.74))
            : lerp(0.28, 0.84, Math.pow(openNorm, 0.78));
          const sx = isCompactV3
            ? lerp(0.94, 1.0, openNorm)
            : lerp(0.88, 0.95, openNorm);
          drawPivot(ctx, chosenMouth, 876, 488, 0, sx, sy, fxDx, fxDy, normalMouthAlpha * blendIn);
        } else {
          drawLiveMouth(ctx, 876 + fxDx, 486 + fxDy, pose.mouthOpen, pose.mouthForm, normalMouthAlpha);
        }
      }
    }

    // Happy uses the original Seven smiling closed eyes (17/22) + original brows + original soft blush!
    const smileW = clamp(Math.max(expWeight.smileEyes, aiEmoWeight.happy), 0, 1);
    const openEyeAlpha = clamp(1 - Math.max(smileW, customEyeOverlayW), 0, 1);
    if (openEyeAlpha > 0.01) {
      renderClippedEye(
        eyeRCtx, eyeRBox,
        imgs.scleraR, imgs.irisR, imgs.eyeLineR,
        pose.eyeROpen, pose.eyeBallX, pose.eyeBallY
      );
      renderClippedEye(
        eyeLCtx, eyeLBox,
        imgs.scleraL, imgs.irisL, imgs.eyeLineL,
        pose.eyeLOpen, pose.eyeBallX, pose.eyeBallY
      );
      ctx.save();
      ctx.globalAlpha *= openEyeAlpha;
      ctx.drawImage(eyeRCanvas, eyeRBox.x + fxDx, eyeRBox.y + fxDy);
      ctx.drawImage(eyeLCanvas, eyeLBox.x + fxDx, eyeLBox.y + fxDy);
      ctx.restore();
    }
    if (smileW > 0.01 && customEyeOverlayW < 0.99) {
      const sw = smileW * (1 - customEyeOverlayW);
      drawPivot(ctx, imgs.eyeSmileR, 814, 406, 0, 1, 1, fxDx, fxDy, sw);
      drawPivot(ctx, imgs.eyeSmileL, 936, 406, 0, 1, 1, fxDx, fxDy, sw);
    }

    const browDy = fxDy - pose.browY * 8;
    const browAlpha = clamp(1 - customEyeOverlayW, 0, 1);
    if (browAlpha > 0.01) {
      drawPivot(ctx, imgs.browR, 810, 360, 0, 1, 1, fxDx, browDy, browAlpha);
      drawPivot(ctx, imgs.browL, 940, 360, 0, 1, 1, fxDx, browDy, browAlpha);
    }

    // Layer 2-5: True Live2D Atomic Layered Expressions (independent clipped iris, dual-eye live blink, live browY, animated sweatdrop!)
    for (const ex of layeredExprs) {
      if (ex.w <= 0.01 || !ex.sclera || !ex.iris || !ex.lashes) continue;
      renderClippedEye(
        eyeRCtx, eyeRBox,
        ex.sclera, ex.iris, ex.lashes,
        pose.eyeROpen, pose.eyeBallX, pose.eyeBallY
      );
      renderClippedEye(
        eyeLCtx, eyeLBox,
        ex.sclera, ex.iris, ex.lashes,
        pose.eyeLOpen, pose.eyeBallX, pose.eyeBallY
      );
      ctx.save();
      ctx.globalAlpha *= ex.w;
      ctx.drawImage(eyeRCanvas, eyeRBox.x + fxDx, eyeRBox.y + fxDy);
      ctx.drawImage(eyeLCanvas, eyeLBox.x + fxDx, eyeLBox.y + fxDy);
      ctx.restore();

      if (ex.brows) {
        drawPivot(ctx, ex.brows, 876, 362, 0, 1, 1, fxDx, browDy, ex.w);
      }
      if (ex.sweatdrop) {
        const dropSlide = (Math.sin(tSec * 2.5) * 0.5 + 0.5) * 4.5;
        drawPivot(ctx, ex.sweatdrop, 942, 468, 0, 1, 1, fxDx, fxDy + dropSlide, ex.w);
      }
    }

    if (expWeight.carrot > 0.01) {
      drawPivot(
        ctx, imgs.mouthCarrot, 876, 484, 0,
        1 + carrotChew * 0.025, 1 - carrotChew * 0.03,
        pose.angleX * 9.5, -pose.angleY * 6.5 + carrotChew * 1.2, expWeight.carrot
      );
    }

    ctx.restore();

    // Child 4: Carrot Arms (inside Body Transform, in front of chin, behind bangs)
    if (expWeight.carrot > 0.01) {
      drawPivot(ctx, imgs.carrotArms, 876, 720, 0, 1, 1, 0, carrotChew * 2.2, expWeight.carrot);
    }

    // Child 5: Bangs & Ahoge (locked tightly to Head Transform)
    ctx.save();
    applyHeadTransform(ctx);
    const bangsDx = clamp(pose.angleX * 2.0 + bangsShift * 0.08, -3.0, 3.0);
    const bangsDy = clamp(-pose.angleY * 1.2, -1.5, 1.5);
    const bangsRot = clamp(bangsShift * 0.0005, -0.006, 0.006);
    drawPivot(ctx, imgs.ahoge, 874, 214, ahogeRot, 1, 1, bangsDx, bangsDy);
    drawPivot(ctx, imgs.bangs, 876, 220, bangsRot, 1, 1, bangsDx, bangsDy);
    ctx.restore();

    ctx.restore(); // End Parent Body Transform
    ctx.restore(); // End Stage Camera Transform

    if (!IS_OBS) {
      updateMeters();
      pushStateToServer(false);
    }
  }
  } catch (err) {
    try {
      if (typeof ctx.reset === "function") ctx.reset();
      else canvas.width = canvas.width;
    } catch (_) {}
    if (now - lastTickErrTs > 5000) {
      lastTickErrTs = now;
      reportDebugLog("tick_error", { msg: String(err?.message || err) });
    }
  }
}

let _meterEls = null;
let _lastMeterTs = 0;

function updateMeters() {
  const now = performance.now();
  if (now - _lastMeterTs < 95) return;
  _lastMeterTs = now;
  if (!_meterEls) {
    _meterEls = {
      ax: [$("m-anglex"), $("v-anglex")],
      ay: [$("m-angley"), $("v-angley")],
      az: [$("m-anglez"), $("v-anglez")],
      mo: [$("m-mouth"), $("v-mouth")],
      ey: [$("m-eye"), $("v-eye")],
    };
  }
  const setBar = (pair, norm, text) => {
    const [b, v] = pair;
    if (b) b.style.width = `${clamp(norm * 100, 0, 100).toFixed(0)}%`;
    if (v) v.textContent = text;
  };
  setBar(_meterEls.ax, (pose.angleX + 1) * 0.5, (pose.angleX * 30).toFixed(1));
  setBar(_meterEls.ay, (pose.angleY + 1) * 0.5, (pose.angleY * 30).toFixed(1));
  setBar(_meterEls.az, (pose.angleZ + 1) * 0.5, (pose.angleZ * 30).toFixed(1));
  setBar(_meterEls.mo, pose.mouthOpen, pose.mouthOpen.toFixed(2));
  setBar(_meterEls.ey, pose.eyeROpen, pose.eyeROpen.toFixed(2));
}

const EMO_CN_LABELS = {
  default: "默认常态",
  happy: "开心眯眼",
  serious: "认真模式",
  smug: "坏笑",
  aggrieved: "委屈",
  sweat: "尴尬",
  angry: "生气",
  deadpan: "无语",
};

function refreshExpButtons() {
  if (IS_OBS) return;
  for (const emo of ["happy", "serious", "smug", "aggrieved", "sweat", "angry", "deadpan"]) {
    $(`exp-${emo}`)?.classList.toggle("active", currentAiEmotion === emo);
  }
  $("exp-carrot")?.classList.toggle("active", expToggles.carrot);
  $("exp-reset")?.classList.toggle("active", currentAiEmotion === "default" && !expToggles.carrot);
  const lbl = $("ciel-live-emo-label");
  if (lbl) {
    const emoText = EMO_CN_LABELS[currentAiEmotion] || "默认常态";
    lbl.textContent = expToggles.carrot ? `当前状态：${emoText} · 啃胡萝卜` : `当前表情：${emoText}`;
  }
}

function triggerExpression(mode) {
  let setAiEmo = null;
  if (mode === "reset") {
    expToggles.carrot = false;
    expToggles.smileEyes = false;
    expToggles.blush = false;
    currentAiEmotion = "default";
    setAiEmo = "default";
  } else if (mode === "carrot") {
    expToggles.carrot = !expToggles.carrot;
  } else if (VALID_AI_EMOTIONS.has(mode) && mode !== "default") {
    const next = currentAiEmotion === mode ? "default" : mode;
    currentAiEmotion = next;
    setAiEmo = next;
  }
  if (setAiEmo !== null) {
    manualEmoLockUntil = performance.now() + 650;
  }
  refreshExpButtons();
  pushStateToServer(true, setAiEmo !== null ? { setAiEmotion: setAiEmo } : null);
}

function bindUI() {
  if (IS_OBS) return;

  const obsUrl = `${window.location.origin}/?obs=1`;
  const overlayUrl = `${window.location.origin}/overlay`;
  const editorUrl = `${window.location.origin}/overlay?edit=1`;
  const obsEl = $("obs-url-text");
  if (obsEl) obsEl.textContent = obsUrl;

  const copyUrl = (url, label) => {
    navigator.clipboard?.writeText(url).then(
      () => showToast(`已复制 ${label} 地址`),
      () => showToast(`请手动复制：${url}`)
    );
  };
  $("btn-copy-obs")?.addEventListener("click", () => copyUrl(obsUrl, "OBS 皮套透明源"));
  $("btn-copy-overlay")?.addEventListener("click", () => copyUrl(overlayUrl, "直播场景边框源"));
  $("btn-open-editor")?.addEventListener("click", () => window.open(editorUrl, "_blank"));

  $("btn-bili-connect")?.addEventListener("click", async () => {
    if (biliConnected) {
      await fetch("/api/danmaku/disconnect", { method: "POST" }).catch(() => {});
      applyBiliStatusUI({ connected: false, connecting: false });
      showToast("已断开 B站弹幕");
      return;
    }
    const roomId = ($("input-bili-room")?.value || "").trim();
    const cookie = ($("input-bili-cookie")?.value || "").trim();
    const remember = Boolean($("chk-bili-remember")?.checked ?? true);
    const r = await fetch("/api/danmaku/connect", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ roomId, cookie, remember }),
    });
    const res = await r.json();
    if (!r.ok || !res.ok) {
      showToast(res.error || "连接失败");
    } else {
      if (cookie && remember && $("input-bili-cookie")) $("input-bili-cookie").value = "";
      showToast(`正在连接 B站直播间 ${roomId}...`);
    }
  });
  $("btn-bili-qr")?.addEventListener("click", () => {
    const box = $("bili-qr-box");
    if (box?.classList.contains("visible")) {
      stopBiliQrLogin(true);
    } else {
      startBiliQrLogin();
    }
  });
  $("btn-bili-qr-refresh")?.addEventListener("click", () => startBiliQrLogin());
  $("btn-bili-qr-close")?.addEventListener("click", () => stopBiliQrLogin(true));
  $("btn-bili-clear-auth")?.addEventListener("click", async () => {
    await fetch("/api/danmaku/auth/clear", { method: "POST" }).catch(() => {});
    if ($("input-bili-cookie")) $("input-bili-cookie").value = "";
    showToast("已清除本机保存的 B站登录态");
  });
  $("btn-bili-test")?.addEventListener("click", () => {
    fetch("/api/danmaku/test", { method: "POST" }).catch(() => {});
  });
  $("btn-bili-clear")?.addEventListener("click", () => {
    fetch("/api/danmaku/clear", { method: "POST" }).catch(() => {});
    showToast("已清空侧边栏弹幕");
  });

  // 3-Layer Studio Mode Switcher & AI/KB Controls
  document.querySelectorAll(".mode-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const mode = btn.dataset.mode;
      const urlVal = ($("input-cam-url")?.value || "").trim();
      const selVal = Number($("select-cam")?.value || 0);
      const camSource = urlVal ? urlVal : selVal;
      try {
        const r = await fetch("/api/studio/mode", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ mode, camSource }),
        });
        const res = await r.json();
        if (res.ok && res.status) {
          applyStudioStatusUI(res.status);
          // Refresh camera & mouse UI states
          fetch("/api/cam/status").then((cr) => cr.json()).then((c) => applyCameraUI(Boolean(c.running), c.sourceName || "")).catch(() => {});
          fetch("/api/mouse/status").then((mr) => mr.json()).then((m) => applyMouseUI(Boolean(m.running))).catch(() => {});
          const names = { semi: "① 半自动模式", auto: "② 全自动模式", mocap: "③ 纯面捕模式" };
          showToast(`已切换至 ${names[mode] || mode}`);
        }
      } catch (_) {}
    });
  });

  const doHostSpeak = async () => {
    const inp = $("input-host-speak");
    const txt = (inp?.value || "").trim();
    if (!txt) return;
    _ensureAvatarPlayer();
    try {
      const r = await fetch("/api/studio/speak", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: txt }),
      });
      const res = await r.json();
      if (!r.ok || !res.ok) {
        showToast(res.error || "发送失败");
      } else {
        if (inp) inp.value = "";
        showToast(res.command ? `已执行指令：${res.command}` : `皮套正在说：${res.text}`);
      }
    } catch (_) {}
  };
  $("btn-host-speak")?.addEventListener("click", doHostSpeak);
  $("input-host-speak")?.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      doHostSpeak();
    }
  });
  document.querySelectorAll(".emo-chip[data-emo-tag]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const inp = $("input-host-speak");
      if (!inp) return;
      const tag = btn.dataset.emoTag || "";
      inp.value = tag + inp.value.replace(/^\[[^\]]+\]\s*/, "");
      inp.focus();
    });
  });
  $("btn-avatar-stop")?.addEventListener("click", () => {
    stopAvatarSpeech();
    fetch("/api/studio/clear", { method: "POST" }).catch(() => {});
    showToast("已停止皮套当前发声");
  });

  $("input-host-uids")?.addEventListener("change", (e) => saveStudioConfig({ hostUids: e.target.value }));
  $("select-host-speak-mode")?.addEventListener("change", (e) => saveStudioConfig({ hostSpeakMode: e.target.value }));
  $("input-host-prefix")?.addEventListener("change", (e) => saveStudioConfig({ hostPrefix: e.target.value }));
  $("chk-auto-host-speak")?.addEventListener("change", (e) => saveStudioConfig({ autoHostSpeak: e.target.checked }));
  $("select-avatar-engine")?.addEventListener("change", (e) => saveStudioConfig({ avatarEngine: e.target.value }));
  $("input-avatar-api-url")?.addEventListener("change", (e) => saveStudioConfig({ avatarApiUrl: e.target.value.trim() }));
  $("input-avatar-model")?.addEventListener("change", (e) => saveStudioConfig({ avatarModel: e.target.value.trim() }));
  $("btn-avatar-save-key")?.addEventListener("click", () => {
    const inp = $("input-avatar-apikey");
    saveStudioConfig({ avatarTtsApiKey: (inp?.value || "").trim() });
    if (inp) inp.value = "";
    showToast("皮套 TTS API Key 已隔离保存至 .ai_proxy_auth.json");
  });
  $("input-avatar-ref")?.addEventListener("change", (e) => saveStudioConfig({ avatarRefAudio: e.target.value.trim() }));
  $("input-avatar-prompt")?.addEventListener("change", (e) => saveStudioConfig({ avatarPromptText: e.target.value.trim() }));
  $("input-avatar-voice")?.addEventListener("change", (e) => saveStudioConfig({ avatarVoice: e.target.value.trim() }));
  $("select-avatar-voice-picker")?.addEventListener("change", (e) => {
    const v = e.target.value;
    if (!v) return;
    if ($("input-avatar-voice")) $("input-avatar-voice").value = v;
    saveStudioConfig({ avatarVoice: v });
  });
  $("btn-avatar-fetch-voices")?.addEventListener("click", async () => {
    const resEl = $("avatar-tts-result");
    if (resEl) { resEl.textContent = "正在拉取可用音色..."; resEl.style.color = "#93c5fd"; }
    try {
      const r = await fetch("/api/tts/voices", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          channel: "avatar",
          engine: $("select-avatar-engine")?.value || "edge",
          apiUrl: $("input-avatar-api-url")?.value || "",
        }),
      });
      const res = await r.json();
      if (!r.ok || !res.ok) throw new Error(res.error || "拉取失败");
      const dl = $("avatar-voice-datalist");
      const pk = $("select-avatar-voice-picker");
      if (dl) dl.innerHTML = "";
      if (pk) {
        pk.innerHTML = '<option value="">-- 选择已拉取的音色/说话人 --</option>';
        pk.style.display = "block";
      }
      (res.voices || []).forEach((v) => {
        if (dl) {
          const opt = document.createElement("option");
          opt.value = v.id;
          opt.label = v.label || v.id;
          dl.appendChild(opt);
        }
        if (pk) {
          const opt2 = document.createElement("option");
          opt2.value = v.id;
          opt2.textContent = v.label || v.id;
          pk.appendChild(opt2);
        }
      });
      if (resEl) {
        resEl.textContent = `已加载 ${(res.voices || []).length} 个音色（${res.latencyMs || 0}ms）${res.note ? " · " + res.note : ""}`;
        resEl.style.color = "#4ade80";
      }
    } catch (err) {
      if (resEl) { resEl.textContent = `拉取失败：${err.message}`; resEl.style.color = "#f87171"; }
    }
  });
  const runAvatarTtsTest = async (lang) => {
    _ensureAvatarPlayer();
    const resEl = $("avatar-tts-result");
    if (resEl) { resEl.textContent = `正在测试${lang === "ja" ? "日文" : "中文"}预设合成并试听...`; resEl.style.color = "#93c5fd"; }
    try {
      const r = await fetch("/api/tts/test", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ channel: "avatar", lang }),
      });
      const res = await r.json();
      if (!r.ok || !res.ok) throw new Error(res.error || "连通失败");
      if (resEl) {
        resEl.textContent = `连通成功（延迟 ${res.latencyMs} ms · 引擎 ${res.engine}），正在播放试听`;
        resEl.style.color = "#4ade80";
      }
    } catch (err) {
      if (resEl) { resEl.textContent = `测试失败：${err.message}`; resEl.style.color = "#f87171"; }
    }
  };
  $("btn-avatar-test-tts")?.addEventListener("click", () => runAvatarTtsTest("zh"));
  $("btn-avatar-test-ja")?.addEventListener("click", () => runAvatarTtsTest("ja"));
  $("btn-gsv-restart")?.addEventListener("click", async () => {
    showToast("正在后台无窗口重启 GSV.CPP 后端...");
    await fetch("/api/gsv/restart", { method: "POST" }).catch(() => {});
  });
  $("select-gsv-device")?.addEventListener("change", (e) => {
    const dev = e.target.value || "vulkan:0";
    showToast(`正在切换 GSV 算力至 ${dev} 并快速重启...`);
    saveStudioConfig({ gsvDevice: dev });
  });
  $("chk-gsv-failover")?.addEventListener("change", (e) => {
    saveStudioConfig({ gsvAutoFailoverIgpu: Boolean(e.target.checked) });
  });
  $("input-gsv-timeout")?.addEventListener("change", (e) => {
    saveStudioConfig({ gsvTimeoutSec: parseFloat(e.target.value) || 8.0 });
  });
  $("chk-gsv-opt")?.addEventListener("change", (e) => {
    saveStudioConfig({ gsvOptimizeRealtime: Boolean(e.target.checked) });
  });
  $("slider-avatar-rate")?.addEventListener("input", (e) => {
    const v = parseFloat(e.target.value);
    if ($("val-avatar-rate")) $("val-avatar-rate").textContent = `${v.toFixed(2)}x`;
    saveStudioConfig({ avatarRate: v });
  });
  $("chk-bubble-enabled")?.addEventListener("change", (e) => saveStudioConfig({ bubbleEnabled: Boolean(e.target.checked), subtitleEnabled: Boolean(e.target.checked) }));
  $("chk-bubble-show-ja")?.addEventListener("change", (e) => saveStudioConfig({ bubbleShowJa: Boolean(e.target.checked) }));
  $("chk-bubble-show-host")?.addEventListener("change", (e) => saveStudioConfig({ bubbleShowHost: Boolean(e.target.checked) }));
  $("chk-bubble-obs-avatar")?.addEventListener("change", (e) => saveStudioConfig({ bubbleOnObsAvatar: Boolean(e.target.checked) }));
  $("slider-bubble-size")?.addEventListener("input", (e) => {
    const v = parseInt(e.target.value, 10) || 22;
    if ($("val-bubble-size")) $("val-bubble-size").textContent = `${v}px`;
    saveStudioConfig({ bubbleFontSize: v });
  });
  $("btn-open-bubble-editor")?.addEventListener("click", () => {
    window.open("/overlay?edit=1", "_blank");
  });
  $("chk-avatar-monitor")?.addEventListener("change", (e) => saveStudioConfig({ monitorAvatarInDock: Boolean(e.target.checked) }));

  $("select-ai-provider")?.addEventListener("change", (e) => saveStudioConfig({ aiProvider: e.target.value }));
  $("input-ai-baseurl")?.addEventListener("change", (e) => saveStudioConfig({ aiBaseUrl: e.target.value }));
  $("input-ai-model")?.addEventListener("change", (e) => saveStudioConfig({ aiModel: e.target.value.trim() }));
  $("select-ai-model-picker")?.addEventListener("change", (e) => {
    const v = e.target.value;
    if (!v) return;
    if ($("input-ai-model")) $("input-ai-model").value = v;
    saveStudioConfig({ aiModel: v });
  });
  $("btn-ai-fetch-models")?.addEventListener("click", async () => {
    const resEl = $("ai-conn-result");
    if (resEl) { resEl.textContent = "正在拉取模型列表..."; resEl.style.color = "#93c5fd"; }
    try {
      const r = await fetch("/api/proxy/llm/models", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          aiProvider: $("select-ai-provider")?.value || "openai",
          aiBaseUrl: $("input-ai-baseurl")?.value || "",
          apiKey: ($("input-ai-apikey")?.value || "").trim() || undefined,
        }),
      });
      const res = await r.json();
      if (!r.ok || !res.ok) throw new Error(res.error || "拉取模型失败");
      const dl = $("ai-model-datalist");
      const pk = $("select-ai-model-picker");
      if (dl) dl.innerHTML = "";
      if (pk) {
        pk.innerHTML = '<option value="">-- 下拉选择已拉取的模型 --</option>';
        pk.style.display = "block";
      }
      (res.models || []).forEach((m) => {
        if (dl) {
          const o = document.createElement("option");
          o.value = m;
          dl.appendChild(o);
        }
        if (pk) {
          const o2 = document.createElement("option");
          o2.value = m;
          o2.textContent = m;
          pk.appendChild(o2);
        }
      });
      if (resEl) {
        resEl.textContent = `拉取成功：共 ${res.count} 个模型（${res.latencyMs} ms），可在下方下拉选择`;
        resEl.style.color = "#4ade80";
      }
    } catch (err) {
      if (resEl) { resEl.textContent = `拉取失败：${err.message}`; resEl.style.color = "#f87171"; }
    }
  });
  $("btn-ai-test-conn")?.addEventListener("click", async () => {
    const resEl = $("ai-conn-result");
    if (resEl) { resEl.textContent = "正在测试模型连通性..."; resEl.style.color = "#93c5fd"; }
    try {
      const r = await fetch("/api/proxy/llm/test", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          aiProvider: $("select-ai-provider")?.value || "openai",
          aiBaseUrl: $("input-ai-baseurl")?.value || "",
          aiModel: ($("input-ai-model")?.value || "").trim(),
          apiKey: ($("input-ai-apikey")?.value || "").trim() || undefined,
        }),
      });
      const res = await r.json();
      if (!r.ok || !res.ok) throw new Error(res.error || "连通测试失败");
      if (resEl) {
        resEl.textContent = `连通成功（延迟 ${res.latencyMs} ms · 模型 ${res.model}）`;
        resEl.style.color = "#4ade80";
      }
    } catch (err) {
      if (resEl) { resEl.textContent = `连通失败：${err.message}`; resEl.style.color = "#f87171"; }
    }
  });
  $("btn-ai-save-key")?.addEventListener("click", () => {
    const inp = $("input-ai-apikey");
    const k = (inp?.value || "").trim();
    saveStudioConfig({ apiKey: k });
    if (inp) inp.value = "";
    showToast(k ? "API Key 已加密隔离保存至 .ai_proxy_auth.json" : "已清除本地 API Key");
  });
  $("chk-ai-gift")?.addEventListener("change", (e) => saveStudioConfig({ aiReplyGift: Boolean(e.target.checked) }));
  $("chk-ai-sc")?.addEventListener("change", (e) => saveStudioConfig({ aiReplySc: Boolean(e.target.checked) }));
  $("input-ai-cd")?.addEventListener("change", (e) => saveStudioConfig({ aiCooldownSec: parseInt(e.target.value, 10) || 10 }));
  $("input-ai-user-cd")?.addEventListener("change", (e) => saveStudioConfig({ aiUserCooldownSec: parseInt(e.target.value, 10) || 25 }));
  $("btn-save-banned")?.addEventListener("click", () => {
    saveStudioConfig({
      aiPersona: $("input-ai-persona")?.value || "",
      bannedWords: $("input-banned-words")?.value || "",
    });
    showToast("已保存人设与屏蔽词黑名单");
  });
  $("btn-ai-test")?.addEventListener("click", async () => {
    const txt = ($("input-ai-test")?.value || "").trim() || "今天画什么呀？";
    const prevEl = $("ai-test-reply-preview");
    if (prevEl) { prevEl.textContent = "正在生成回复并合成语音..."; prevEl.style.color = "#93c5fd"; }
    _ensureAvatarPlayer();
    try {
      const r = await fetch("/api/studio/test_ai", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: txt }),
      });
      const res = await r.json();
      if (!r.ok || !res.ok) {
        if (prevEl) { prevEl.textContent = res.error || "测试未通过"; prevEl.style.color = "#f87171"; }
        showToast(res.error || "测试未通过");
      } else {
        const zhPart = res.zhText && res.zhText !== res.reply ? ` || ${res.zhText}` : "";
        const line = `[${res.source}/${res.emotion}/${(res.lang || "zh").toUpperCase()}] ${res.reply}${zhPart}`;
        if (prevEl) { prevEl.textContent = `回复：${line}（正在播放语音并联动张嘴与气泡）`; prevEl.style.color = "#4ade80"; }
        showToast(line);
      }
    } catch (err) {
      if (prevEl) { prevEl.textContent = `请求失败：${err.message}`; prevEl.style.color = "#f87171"; }
    }
  });
  $("btn-faq-add")?.addEventListener("click", async () => {
    const kw = ($("input-faq-kw")?.value || "").trim();
    const reply = ($("input-faq-reply")?.value || "").trim();
    const emotion = $("select-faq-emo")?.value || "happy";
    if (!kw || !reply) {
      showToast("请填写关键词与回复内容");
      return;
    }
    const r = await fetch("/api/knowledge/faq", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ keywords: kw, reply, emotion }),
    });
    const res = await r.json();
    if (res.ok && res.kb) {
      renderKnowledgeBase(res.kb);
      if ($("input-faq-kw")) $("input-faq-kw").value = "";
      if ($("input-faq-reply")) $("input-faq-reply").value = "";
      showToast("已添加到本地知识库");
    }
  });
  $("btn-kb-import-doc")?.addEventListener("click", () => $("input-kb-file")?.click());
  $("input-kb-file")?.addEventListener("change", (e) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    const reader = new FileReader();
    reader.onload = async () => {
      const r = await fetch("/api/knowledge/doc", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: file.name, content: String(reader.result || "") }),
      });
      const res = await r.json();
      if (res.ok && res.kb) {
        renderKnowledgeBase(res.kb);
        showToast(`已导入资料：${file.name}`);
      }
    };
    reader.readAsText(file, "utf-8");
  });

  // Channel B: Independent Permanent Audience Multi-Engine TTS controls (default Edge-TTS)
  $("chk-tts-enabled")?.addEventListener("change", (e) => saveTtsConfig({ enabled: Boolean(e.target.checked) }));
  $("chk-tts-sync-obs")?.addEventListener("change", (e) => saveTtsConfig({ syncToObs: Boolean(e.target.checked) }));
  $("select-tts-engine")?.addEventListener("change", (e) => saveTtsConfig({ engine: e.target.value }));
  $("input-tts-api-url")?.addEventListener("change", (e) => saveTtsConfig({ apiUrl: e.target.value.trim() }));
  $("input-tts-model")?.addEventListener("change", (e) => saveTtsConfig({ model: e.target.value.trim() }));
  $("btn-tts-save-key")?.addEventListener("click", () => {
    const inp = $("input-tts-apikey");
    saveTtsConfig({ apiKey: (inp?.value || "").trim() });
    if (inp) inp.value = "";
    showToast("观众播报 TTS API Key 已隔离保存至 .ai_proxy_auth.json");
  });
  $("input-tts-ref-audio")?.addEventListener("change", (e) => saveTtsConfig({ refAudioPath: e.target.value.trim() }));
  $("input-tts-prompt")?.addEventListener("change", (e) => saveTtsConfig({ promptText: e.target.value.trim() }));
  $("input-tts-voice")?.addEventListener("change", (e) => saveTtsConfig({ voice: e.target.value.trim() }));
  $("select-tts-voice-picker")?.addEventListener("change", (e) => {
    const v = e.target.value;
    if (!v) return;
    if ($("input-tts-voice")) $("input-tts-voice").value = v;
    saveTtsConfig({ voice: v });
  });
  $("btn-tts-fetch-voices")?.addEventListener("click", async () => {
    const resEl = $("tts-conn-result");
    if (resEl) { resEl.textContent = "正在拉取可用音色..."; resEl.style.color = "#93c5fd"; }
    try {
      const r = await fetch("/api/tts/voices", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          channel: "audience",
          engine: $("select-tts-engine")?.value || "edge",
          apiUrl: $("input-tts-api-url")?.value || "",
        }),
      });
      const res = await r.json();
      if (!r.ok || !res.ok) throw new Error(res.error || "拉取失败");
      const dl = $("tts-voice-datalist");
      const pk = $("select-tts-voice-picker");
      if (dl) dl.innerHTML = "";
      if (pk) {
        pk.innerHTML = '<option value="">-- 选择已拉取的音色/说话人 --</option>';
        pk.style.display = "block";
      }
      (res.voices || []).forEach((v) => {
        if (dl) {
          const opt = document.createElement("option");
          opt.value = v.id;
          opt.label = v.label || v.id;
          dl.appendChild(opt);
        }
        if (pk) {
          const opt2 = document.createElement("option");
          opt2.value = v.id;
          opt2.textContent = v.label || v.id;
          pk.appendChild(opt2);
        }
      });
      if (resEl) {
        resEl.textContent = `已加载 ${(res.voices || []).length} 个音色（${res.latencyMs || 0}ms）${res.note ? " · " + res.note : ""}`;
        resEl.style.color = "#4ade80";
      }
    } catch (err) {
      if (resEl) { resEl.textContent = `拉取失败：${err.message}`; resEl.style.color = "#f87171"; }
    }
  });
  $("slider-tts-rate")?.addEventListener("input", (e) => {
    const val = parseFloat(e.target.value);
    if ($("val-tts-rate")) $("val-tts-rate").textContent = `${val.toFixed(2)}x`;
    saveTtsConfig({ rate: val });
  });
  $("slider-tts-vol")?.addEventListener("input", (e) => {
    const pct = parseInt(e.target.value, 10);
    if ($("val-tts-vol")) $("val-tts-vol").textContent = `${pct}%`;
    ttsVolume = pct / 100;
    if (ttsAudioEl) ttsAudioEl.volume = ttsVolume;
    saveTtsConfig({ volume: ttsVolume });
  });
  $("chk-tts-chat")?.addEventListener("change", (e) => saveTtsConfig({ readChat: Boolean(e.target.checked) }));
  $("chk-tts-gift")?.addEventListener("change", (e) => saveTtsConfig({ readGift: Boolean(e.target.checked) }));
  $("chk-tts-sc")?.addEventListener("change", (e) => saveTtsConfig({ readSc: Boolean(e.target.checked) }));
  $("chk-tts-enter")?.addEventListener("change", (e) => saveTtsConfig({ readEnter: Boolean(e.target.checked) }));
  $("input-tts-tpl-chat")?.addEventListener("change", (e) => saveTtsConfig({ tplChat: e.target.value }));
  $("input-tts-tpl-gift")?.addEventListener("change", (e) => saveTtsConfig({ tplGift: e.target.value }));
  $("input-tts-tpl-sc")?.addEventListener("change", (e) => saveTtsConfig({ tplSc: e.target.value }));
  $("input-tts-tpl-enter")?.addEventListener("change", (e) => saveTtsConfig({ tplEnter: e.target.value }));
  $("btn-tts-test")?.addEventListener("click", async () => {
    _ensureTtsPlayer();
    const resEl = $("tts-conn-result");
    if (resEl) { resEl.textContent = "正在测试观众播报引擎连通性并合成试听..."; resEl.style.color = "#93c5fd"; }
    try {
      const r = await fetch("/api/tts/test", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ channel: "audience" }),
      });
      const res = await r.json();
      if (!r.ok || !res.ok) throw new Error(res.error || "连通失败");
      if (resEl) {
        resEl.textContent = `连通成功（延迟 ${res.latencyMs} ms · 引擎 ${res.engine}），正在耳机试听`;
        resEl.style.color = "#4ade80";
      }
    } catch (err) {
      if (resEl) { resEl.textContent = `测试失败：${err.message}`; resEl.style.color = "#f87171"; }
    }
  });
  $("btn-tts-reset")?.addEventListener("click", async () => {
    stopTtsPlayback();
    _ensureTtsPlayer();
    if (!activeEventSource || activeEventSource.readyState === EventSource.CLOSED) {
      connectSSE();
    }
    await fetch("/api/tts/clear", { method: "POST" }).catch(() => {});
    const sr = await fetch("/api/tts/status").catch(() => null);
    if (sr && sr.ok) {
      applyTtsStatusUI(await sr.json());
    }
    if ($("tts-now-text")) {
      $("tts-now-text").textContent = "已重置播报队列并解锁音频上下文，可继续正常播报";
    }
    showToast("已重置并恢复语音播报");
  });
  $("btn-tts-clear")?.addEventListener("click", () => {
    stopTtsPlayback();
    fetch("/api/tts/clear", { method: "POST" }).catch(() => {});
    showToast("已清空语音播报队列");
  });
  $("btn-music-test")?.addEventListener("click", () => {
    fetch("/api/music/test", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" })
      .then((r) => r.json())
      .then((res) => {
        if (res.ok && res.music) applyMusicStatusUI(res.music);
        showToast("已推送 15 秒音乐预览到直播场景");
      })
      .catch(() => {});
  });
  $("chk-dm-enabled")?.addEventListener("change", (e) => {
    fetch("/api/danmaku/config", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ enabled: Boolean(e.target.checked) }),
    }).catch(() => {});
  });
  $("chk-dm-enter")?.addEventListener("change", (e) => {
    fetch("/api/danmaku/config", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ showEnter: Boolean(e.target.checked) }),
    }).catch(() => {});
  });
  $("slider-dm-size")?.addEventListener("input", (e) => {
    const val = parseInt(e.target.value, 10);
    if ($("val-dm-size")) $("val-dm-size").textContent = String(val);
    fetch("/api/danmaku/config", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ fontSize: val }),
    }).catch(() => {});
  });

  $("btn-cam")?.addEventListener("click", toggleCamera);
  $("btn-mouse")?.addEventListener("click", toggleMouseFollow);
  $("btn-refresh-cam")?.addEventListener("click", async () => {
    await loadCameraDevices();
    showToast("已刷新摄像头设备列表");
  });
  $("btn-calibrate")?.addEventListener("click", calibrateCamera);
  $("btn-mic")?.addEventListener("click", toggleMic);
  $("chk-sync-blink")?.addEventListener("change", (e) => {
    fetch("/api/cam/config", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ syncBlink: Boolean(e.target.checked) }),
    }).catch(() => {});
  });
  $("slider-mouth-dz")?.addEventListener("input", (e) => {
    const val = parseFloat(e.target.value);
    const lbl = $("val-mouth-dz");
    if (lbl) lbl.textContent = val.toFixed(3);
    fetch("/api/cam/config", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mouthDeadzone: val }),
    }).catch(() => {});
  });
  $("slider-blink-sens")?.addEventListener("input", (e) => {
    const val = parseFloat(e.target.value);
    const lbl = $("val-blink-sens");
    if (lbl) lbl.textContent = val.toFixed(2);
    fetch("/api/cam/config", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ blinkSensitivity: val }),
    }).catch(() => {});
  });
  $("slider-mouse-sens")?.addEventListener("input", (e) => {
    const val = parseFloat(e.target.value);
    const lbl = $("val-mouse-sens");
    if (lbl) lbl.textContent = val.toFixed(2);
    fetch("/api/cam/config", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mouseSensitivity: val }),
    }).catch(() => {});
  });
  $("btn-reset-pose")?.addEventListener("click", () => {
    if (camActive) {
      calibrateCamera();
      return;
    }
    targetPose.angleX = 0;
    targetPose.angleY = 0;
    targetPose.angleZ = 0;
    targetPose.headX = 0;
    targetPose.bodyAngleX = 0;
    targetPose.eyeBallX = 0;
    targetPose.eyeBallY = 0;
    showToast("角色姿态已归位");
  });

  $("btn-tail")?.addEventListener("click", () => {
    viewState.showTail = !viewState.showTail;
    $("btn-tail").classList.toggle("active", viewState.showTail);
    $("btn-tail").textContent = viewState.showTail
      ? "隐藏官方独角马尾巴（切回短发）"
      : "显示官方独角马尾巴（默认短发隐藏）";
    pushStateToServer(true);
  });

  document.querySelectorAll("[data-exp]").forEach((btn) => {
    btn.addEventListener("click", () => triggerExpression(btn.dataset.exp));
  });
  $("exp-reset")?.addEventListener("click", () => triggerExpression("reset"));

  $("view-half")?.addEventListener("click", () => {
    viewState.framing = "half";
    viewState.zoom = 1;
    viewState.panXNorm = 0;
    viewState.panYNorm = 0;
    $("view-half").classList.add("active");
    $("view-full").classList.remove("active");
    pushStateToServer(true);
  });
  $("view-full")?.addEventListener("click", () => {
    viewState.framing = "full";
    viewState.zoom = 1;
    viewState.panXNorm = 0;
    viewState.panYNorm = 0;
    $("view-full").classList.add("active");
    $("view-half").classList.remove("active");
    pushStateToServer(true);
  });
  $("btn-reset-view")?.addEventListener("click", () => {
    viewState.zoom = 1;
    viewState.panXNorm = 0;
    viewState.panYNorm = 0;
    pushStateToServer(true);
  });

  document.querySelectorAll("[data-bg]").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("[data-bg]").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      viewState.bg = btn.dataset.bg;
      document.body.className = `bg-${viewState.bg}`;
    });
  });

  window.addEventListener("mousemove", (e) => {
    mouseNormX = clamp((e.clientX / window.innerWidth) * 2 - 1, -1, 1);
    mouseNormY = clamp((e.clientY / window.innerHeight) * 2 - 1, -1, 1);
    lastMouseMoveTs = performance.now();
  });

  let dragging = false;
  let lastX = 0;
  let lastY = 0;
  canvas.addEventListener("mousedown", (e) => {
    dragging = true;
    lastX = e.clientX;
    lastY = e.clientY;
  });
  window.addEventListener("mouseup", () => {
    dragging = false;
  });
  window.addEventListener("mousemove", (e) => {
    if (!dragging) return;
    viewState.panXNorm += (e.clientX - lastX) / Math.max(window.innerWidth, 1);
    viewState.panYNorm += (e.clientY - lastY) / Math.max(window.innerHeight, 1);
    lastX = e.clientX;
    lastY = e.clientY;
    viewDirty = true;
    pushStateToServer(false);
  });
  canvas.addEventListener(
    "wheel",
    (e) => {
      e.preventDefault();
      const factor = e.deltaY < 0 ? 1.08 : 0.92;
      viewState.zoom = clamp(viewState.zoom * factor, 0.4, 3.0);
      viewDirty = true;
      pushStateToServer(false);
    },
    { passive: false }
  );

  // Sanctuary Moon Studio: 4-tab switcher + custom slider track fill + dock toggle
  const activateSmTab = (tabId) => {
    document.querySelectorAll(".sm-tab").forEach((t) => {
      t.setAttribute("aria-selected", t.dataset.smTab === tabId ? "true" : "false");
    });
    document.querySelectorAll(".sm-pane").forEach((p) => {
      p.classList.toggle("on", p.dataset.smPane === tabId);
    });
    try { localStorage.setItem("seven_sm_tab", tabId); } catch (_) {}
  };
  document.querySelectorAll(".sm-tab").forEach((btn) => {
    btn.addEventListener("click", () => activateSmTab(btn.dataset.smTab));
  });
  try {
    const savedTab = localStorage.getItem("seven_sm_tab");
    if (savedTab && document.querySelector(`.sm-tab[data-sm-tab="${savedTab}"]`)) {
      activateSmTab(savedTab);
    }
  } catch (_) {}

  const syncRangeFill = (el) => {
    if (!el || el.type !== "range") return;
    const min = Number(el.min || 0);
    const max = Number(el.max || 100);
    const val = Number(el.value || 0);
    const pct = max > min ? clamp(((val - min) / (max - min)) * 100, 0, 100) : 0;
    el.style.setProperty("--p", `${pct.toFixed(1)}%`);
  };
  window._refreshAllRangeTracks = () => {
    document.querySelectorAll('input[type="range"]').forEach(syncRangeFill);
  };
  document.querySelectorAll('input[type="range"]').forEach((el) => {
    syncRangeFill(el);
    el.addEventListener("input", () => syncRangeFill(el));
  });

  const toggleRightDock = () => {
    const dock = $("control-dock");
    if (!dock) return;
    if (document.body.classList.contains("chrome-collapsed")) {
      document.body.classList.remove("chrome-collapsed");
      $("status-bar")?.classList.remove("collapsed");
      $("quick-exp-bar")?.classList.remove("collapsed");
      $("ciel-ration-card")?.classList.remove("collapsed");
      dock.classList.remove("collapsed");
      invalidateCorridorLayout();
      setTimeout(invalidateCorridorLayout, 320);
      return;
    }
    dock.classList.toggle("collapsed");
    invalidateCorridorLayout();
    setTimeout(invalidateCorridorLayout, 320);
  };
  const toggleFullChrome = () => {
    const isNowCollapsed = !document.body.classList.contains("chrome-collapsed");
    $("control-dock")?.classList.toggle("collapsed", isNowCollapsed);
    $("status-bar")?.classList.toggle("collapsed", isNowCollapsed);
    $("quick-exp-bar")?.classList.toggle("collapsed", isNowCollapsed);
    $("ciel-ration-card")?.classList.toggle("collapsed", isNowCollapsed);
    document.body.classList.toggle("chrome-collapsed", isNowCollapsed);
    invalidateCorridorLayout();
    setTimeout(invalidateCorridorLayout, 320);
  };
  $("btn-toggle-dock")?.addEventListener("click", toggleRightDock);
  $("btn-restore-dock")?.addEventListener("click", toggleRightDock);

  window.addEventListener("keydown", (e) => {
    if (["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName)) return;
    if (e.key === "1") triggerExpression("happy");
    else if (e.key === "2") triggerExpression("serious");
    else if (e.key === "3") triggerExpression("smug");
    else if (e.key === "4") triggerExpression("aggrieved");
    else if (e.key === "5") triggerExpression("sweat");
    else if (e.key === "6") triggerExpression("angry");
    else if (e.key === "7") triggerExpression("deadpan");
    else if (e.key === "8") triggerExpression("carrot");
    else if (e.key === "0") triggerExpression("reset");
    else if (e.key.toLowerCase() === "h") {
      if (e.shiftKey) toggleFullChrome();
      else toggleRightDock();
    }
  });
}

async function restoreInitialState() {
  try {
    // Hydrate /api/state FIRST so tick() never overwrites OBS view/expressions on refresh!
    const stResp = await fetch("/api/state").catch(() => null);
    if (stResp && stResp.ok) {
      const st = await stResp.json();
      if (st.expressions) {
        const { aiEmotion, ...restExp } = st.expressions;
        Object.assign(expToggles, restExp);
        if (typeof aiEmotion === "string") currentAiEmotion = normalizeEmotionKey(aiEmotion);
      }
      if (st.view) {
        if (st.view.framing) {
          viewState.framing = st.view.framing;
          $("view-half")?.classList.toggle("active", viewState.framing === "half");
          $("view-full")?.classList.toggle("active", viewState.framing === "full");
        }
        if (typeof st.view.zoom === "number") viewState.zoom = st.view.zoom;
        if (typeof st.view.panXNorm === "number") viewState.panXNorm = st.view.panXNorm;
        if (typeof st.view.panYNorm === "number") viewState.panYNorm = st.view.panYNorm;
        if (typeof st.view.showTail === "boolean") {
          viewState.showTail = st.view.showTail;
          const tBtn = $("btn-tail");
          if (tBtn) {
            tBtn.classList.toggle("active", viewState.showTail);
            tBtn.textContent = viewState.showTail
              ? "隐藏官方独角马尾巴（切回短发）"
              : "显示官方独角马尾巴（默认短发隐藏）";
          }
        }
      }
      if (st.scenesConfig) {
        renderSceneSwitcher(st.scenesConfig);
      }
      refreshExpButtons();
    }
    stateHydrated = true;

    // Load remaining endpoints independently (camera devices non-blocking)
    loadCameraDevices().catch(() => {});
    const safeFetch = (u) => fetch(u).catch(() => null);
    const [camResp, mouseResp, dmResp, musicResp, ttsResp, studioResp, kbResp] = await Promise.all([
      safeFetch("/api/cam/status"),
      safeFetch("/api/mouse/status"),
      safeFetch("/api/danmaku/status"),
      safeFetch("/api/music"),
      safeFetch("/api/tts/status"),
      safeFetch("/api/studio/status"),
      safeFetch("/api/knowledge"),
    ]);
    if (ttsResp && ttsResp.ok) {
      applyTtsStatusUI(await ttsResp.json());
    }
    if (studioResp && studioResp.ok) {
      applyStudioStatusUI(await studioResp.json());
    }
    if (kbResp && kbResp.ok) {
      renderKnowledgeBase(await kbResp.json());
    }
    if (musicResp && musicResp.ok) {
      applyMusicStatusUI(await musicResp.json());
    }
    if (!IS_OBS && camResp && camResp.ok) {
      const cam = await camResp.json();
      if (typeof cam.mouthDeadzone === "number") {
        const sl = $("slider-mouth-dz");
        const lbl = $("val-mouth-dz");
        if (sl) sl.value = String(cam.mouthDeadzone);
        if (lbl) lbl.textContent = cam.mouthDeadzone.toFixed(3);
      }
      if (typeof cam.syncBlink === "boolean") {
        const chk = $("chk-sync-blink");
        if (chk) chk.checked = cam.syncBlink;
      }
      if (typeof cam.blinkSensitivity === "number") {
        const sl = $("slider-blink-sens");
        const lbl = $("val-blink-sens");
        if (sl) sl.value = String(cam.blinkSensitivity);
        if (lbl) lbl.textContent = cam.blinkSensitivity.toFixed(2);
      }
      if (cam.running) applyCameraUI(true, cam.sourceName || "");
    }
    if (!IS_OBS && mouseResp && mouseResp.ok) {
      const m = await mouseResp.json();
      if (typeof m.sensitivity === "number") {
        const sl = $("slider-mouse-sens");
        const lbl = $("val-mouse-sens");
        if (sl) sl.value = String(m.sensitivity);
        if (lbl) lbl.textContent = m.sensitivity.toFixed(2);
      }
      if (m.running) applyMouseUI(true);
    }
    if (!IS_OBS && dmResp && dmResp.ok) {
      const dm = await dmResp.json();
      if ($("input-bili-room") && dm.roomId) $("input-bili-room").value = dm.roomId;
      if ($("chk-dm-enabled")) $("chk-dm-enabled").checked = dm.enabled !== false;
      if ($("chk-dm-enter")) $("chk-dm-enter").checked = dm.showEnter !== false;
      if (typeof dm.fontSize === "number") {
        if ($("slider-dm-size")) $("slider-dm-size").value = String(dm.fontSize);
        if ($("val-dm-size")) $("val-dm-size").textContent = String(dm.fontSize);
      }
      applyBiliStatusUI(dm);
    }
    window._refreshAllRangeTracks?.();
  } catch (_) {}
}

// Boot
bindUI();
connectSSE();
pollCameraStatus();
restoreInitialState();
preloadAssets()
  .then(() => {
    requestAnimationFrame(tick);
  })
  .catch((err) => {
    const txt = $("loader-text");
    if (txt) txt.textContent = `加载失败: ${err.message}`;
  });
