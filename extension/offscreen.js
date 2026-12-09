import { FaceLandmarker, FilesetResolver } from "./vendor/mediapipe/vision_bundle.mjs";

const ext = globalThis.browser ?? globalThis.chrome;

const LOOP_INTERVAL_MS = 120; // ~8 FPS keeps CPU usage low

const DEFAULT_SETTINGS = {
  maxPitch: 15,
  maxYaw: 25,
  rewindSec: 2,
  awayDelaySec: 1.0,
};

let settings = { ...DEFAULT_SETTINGS };

async function loadSettings() {
  const data = await ext.storage.local.get("settings");
  settings = { ...DEFAULT_SETTINGS, ...(data.settings || {}) };
}

ext.storage.onChanged.addListener((changes, areaName) => {
  if (areaName === "local" && changes.settings?.newValue) {
    settings = { ...DEFAULT_SETTINGS, ...changes.settings.newValue };
  }
});

const videoEl = document.getElementById("webcam");
const camWrap = document.getElementById("camWrap");
const previewCanvas = document.getElementById("previewCanvas");
const previewCtx = previewCanvas.getContext("2d");

// Off-DOM canvas for detection so the visible preview never flickers
const detectCanvas = document.createElement("canvas");
detectCanvas.width = 320;
detectCanvas.height = 240;
const detectCtx = detectCanvas.getContext("2d");

const stateText = document.getElementById("stateText");
const pitchText = document.getElementById("pitchText");
const yawText = document.getElementById("yawText");
const activeMeta = document.getElementById("activeMeta");
const miniPill = document.getElementById("miniPill");
const miniBtn = document.getElementById("miniBtn");
const expandBtn = document.getElementById("expandBtn");
const stopBtn = document.getElementById("stopBtn");
const retryBtn = document.getElementById("retryBtn");

let detector = null;
let stream = null;
let awayStart = null;
let autoPaused = false;
let running = false;

const liveStatus = {
  state: "STARTING",
  pitch: 0,
  yaw: 0,
  pitchExceeded: false,
  yawExceeded: false,
  faceDetected: false,
  error: "",
  previewDataUrl: "",
};

// ============================================================
// SECTION 1: Initialize MediaPipe FaceLandmarker & Webcam
// ============================================================
async function initTracker() {
  liveStatus.error = "";
  if (!detector) {
    liveStatus.state = "LOADING MODEL";
    stateText.textContent = "Loading MediaPipe model...";
    const vision = await FilesetResolver.forVisionTasks("./vendor/mediapipe/wasm");
    detector = await FaceLandmarker.createFromOptions(vision, {
      baseOptions: {
        modelAssetPath: "./models/face_landmarker.task",
      },
      runningMode: "IMAGE",
      numFaces: 1,
      minFaceDetectionConfidence: 0.3,
      minFacePresenceConfidence: 0.3,
      outputFacialTransformationMatrixes: true,
    });
  }

  liveStatus.state = "WAITING FOR CAMERA";
  stateText.textContent = "Requesting camera access...";

  const focusTimer = setTimeout(() => {
    ext.runtime.sendMessage({ action: "FOCUS_TRACKER_WINDOW" });
  }, 4000);

  try {
    stream = await navigator.mediaDevices.getUserMedia({
      video: { width: 320, height: 240, frameRate: { ideal: 10, max: 15 } },
      audio: false,
    });
  } finally {
    clearTimeout(focusTimer);
  }

  videoEl.srcObject = stream;
  await videoEl.play();
  retryBtn.style.display = "none";
}

// ============================================================
// SECTION 2: Head Pose Extraction + Smooth Mirrored Preview
// ============================================================
function getPitchYaw(matrix) {
  const d = matrix.data;
  const isRowMajor = Math.abs(d[11]) > 1e-3 && Math.abs(d[14]) < 1e-3;
  const r20 = isRowMajor ? d[8] : d[2];
  const r21 = isRowMajor ? d[9] : d[6];
  const r22 = d[10];

  const radToDeg = 180 / Math.PI;
  const pitch = Math.atan2(r21, r22) * radToDeg;
  const yaw = Math.atan2(-r20, Math.hypot(r21, r22)) * radToDeg;
  return { pitch, yaw };
}

function renderOverlay(landmarks, statusColor) {
  const w = previewCanvas.width;
  const h = previewCanvas.height;

  previewCtx.save();
  previewCtx.translate(w, 0);
  previewCtx.scale(-1, 1);
  previewCtx.drawImage(detectCanvas, 0, 0, w, h);

  if (landmarks) {
    previewCtx.fillStyle = statusColor;
    for (let i = 0; i < landmarks.length; i += 4) {
      const pt = landmarks[i];
      previewCtx.beginPath();
      previewCtx.arc(pt.x * w, pt.y * h, 1.8, 0, Math.PI * 2);
      previewCtx.fill();
    }
  }
  previewCtx.restore();

  liveStatus.previewDataUrl = previewCanvas.toDataURL("image/jpeg", 0.55);
}

// ============================================================
// SECTION 3: Non-Overlapping Dwell-Time State Machine
// ============================================================
async function tick() {
  if (!running) {
    return;
  }

  try {
    if (!detector || videoEl.readyState < 2) {
      return;
    }

    detectCtx.drawImage(videoEl, 0, 0, detectCanvas.width, detectCanvas.height);
    const result = detector.detect(detectCanvas);

    let looking = false;
    let landmarks = null;
    if (result.faceLandmarks?.length && result.facialTransformationMatrixes?.length) {
      landmarks = result.faceLandmarks[0];
      const { pitch, yaw } = getPitchYaw(result.facialTransformationMatrixes[0]);
      liveStatus.faceDetected = true;
      liveStatus.pitch = Math.round(pitch);
      liveStatus.yaw = Math.round(yaw);
      liveStatus.pitchExceeded = Math.abs(pitch) >= settings.maxPitch;
      liveStatus.yawExceeded = Math.abs(yaw) >= settings.maxYaw;
      looking = !liveStatus.pitchExceeded && !liveStatus.yawExceeded;
    } else {
      liveStatus.faceDetected = false;
      liveStatus.pitch = 0;
      liveStatus.yaw = 0;
      liveStatus.pitchExceeded = false;
      liveStatus.yawExceeded = false;
    }

    if (liveStatus.faceDetected) {
      pitchText.textContent = `Pitch: ${liveStatus.pitch}°`;
      yawText.textContent = `Yaw: ${liveStatus.yaw}°`;
      pitchText.classList.toggle("exceeded", liveStatus.pitchExceeded);
      yawText.classList.toggle("exceeded", liveStatus.yawExceeded);
      activeMeta.textContent = "Status : Active";
    } else {
      pitchText.textContent = "Pitch: --°";
      yawText.textContent = "Yaw: --°";
      pitchText.classList.remove("exceeded");
      yawText.classList.remove("exceeded");
      activeMeta.textContent = "Status : No Face";
    }

    let color = "#1DC128";
    if (looking) {
      awayStart = null;
      if (autoPaused) {
        autoPaused = false;
        await ext.runtime.sendMessage({ action: "AUTO_PLAY" });
      }
      liveStatus.state = "WATCHING";
    } else {
      const now = performance.now();
      if (awayStart === null) {
        awayStart = now;
        liveStatus.state = "AWAY...";
        color = "#E6B800";
      } else if (!autoPaused && now - awayStart >= settings.awayDelaySec * 1000) {
        const res = await ext.runtime.sendMessage({
          action: "AUTO_PAUSE",
          rewindSec: settings.rewindSec,
        });
        if (res?.didPause) {
          autoPaused = true;
          liveStatus.state = "AUTO-PAUSED";
          color = "#FF5722";
        } else {
          liveStatus.state = "AWAY (IDLE)";
          color = "#E6B800";
        }
      } else {
        liveStatus.state = autoPaused ? "AUTO-PAUSED" : "AWAY...";
        color = autoPaused ? "#FF5722" : "#E6B800";
      }
    }

    stateText.textContent = liveStatus.state;
    miniPill.textContent = liveStatus.state;
    stateText.className = "badge";
    miniPill.className = "mini-pill";
    if (liveStatus.state === "AWAY..." || liveStatus.state === "AWAY (IDLE)") {
      stateText.classList.add("away");
      miniPill.classList.add("away");
    } else if (liveStatus.state === "AUTO-PAUSED") {
      stateText.classList.add("paused");
      miniPill.classList.add("paused");
    }
    camWrap.style.borderColor = color;
    renderOverlay(landmarks, color);
  } catch (err) {
    console.error("[LookAway Pause] Tick error:", err);
    liveStatus.error = err.message || String(err);
  } finally {
    if (running) {
      setTimeout(tick, LOOP_INTERVAL_MS);
    }
  }
}

ext.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  if (message.action === "GET_LIVE_STATUS") {
    sendResponse(liveStatus);
  }
});

window.addEventListener("beforeunload", () => {
  running = false;
  if (stream) {
    stream.getTracks().forEach((track) => track.stop());
  }
});

function start() {
  loadSettings()
    .then(() => initTracker())
    .then(() => {
      running = true;
      liveStatus.state = "WATCHING";
      stateText.textContent = "WATCHING";
      ext.runtime.sendMessage({ action: "TRACKER_READY" });
      tick();
    })
    .catch((err) => {
      console.error("[LookAway Pause] Failed to start tracker:", err);
      liveStatus.state = "ERROR";
      liveStatus.error = err.message || String(err);
      stateText.textContent = "CAMERA ERROR";
      activeMeta.textContent = "Status : Error";
      retryBtn.style.display = "block";
      ext.runtime.sendMessage({ action: "FOCUS_TRACKER_WINDOW" });
    });
}

function setMiniMode(enabled) {
  document.body.classList.toggle("mini", enabled);
  ext.runtime.sendMessage({ action: "SET_MINI_MODE", mini: enabled });
}

miniBtn.addEventListener("click", () => setMiniMode(true));
expandBtn.addEventListener("click", () => setMiniMode(false));
stopBtn.addEventListener("click", () => {
  ext.runtime.sendMessage({ action: "SET_TRACKING_STATE", enabled: false });
});
retryBtn.addEventListener("click", start);
start();
