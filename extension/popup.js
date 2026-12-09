const ext = globalThis.browser ?? globalThis.chrome;

const DEFAULT_SETTINGS = {
  maxPitch: 15,
  maxYaw: 25,
  rewindSec: 2,
  awayDelaySec: 1.0,
};

const tabTracker = document.getElementById("tabTracker");
const tabSettings = document.getElementById("tabSettings");
const pageTracker = document.getElementById("pageTracker");
const pageSettings = document.getElementById("pageSettings");

const previewBox = document.getElementById("previewBox");
const previewPlaceholder = document.getElementById("previewPlaceholder");
const previewImg = document.getElementById("previewImg");
const trackingText = document.getElementById("trackingText");
const pitchText = document.getElementById("pitchText");
const yawText = document.getElementById("yawText");
const statusText = document.getElementById("statusText");
const toggleBtn = document.getElementById("toggleBtn");

const pitchSlider = document.getElementById("pitchSlider");
const yawSlider = document.getElementById("yawSlider");
const rewindSlider = document.getElementById("rewindSlider");
const delaySlider = document.getElementById("delaySlider");
const pitchVal = document.getElementById("pitchVal");
const yawVal = document.getElementById("yawVal");
const rewindVal = document.getElementById("rewindVal");
const delayVal = document.getElementById("delayVal");
const resetBtn = document.getElementById("resetBtn");
const saveBtn = document.getElementById("saveBtn");

let trackingActive = false;

// ============================================================
// SECTION 1: Tab Switching & Settings Sliders
// ============================================================
function showPage(page) {
  const isTracker = page === "tracker";
  tabTracker.classList.toggle("active", isTracker);
  tabSettings.classList.toggle("active", !isTracker);
  pageTracker.classList.toggle("active", isTracker);
  pageSettings.classList.toggle("active", !isTracker);
}

function updateSliderLabels() {
  pitchVal.textContent = `${pitchSlider.value}°`;
  yawVal.textContent = `${yawSlider.value}°`;
  rewindVal.textContent = `-${rewindSlider.value}s`;
  delayVal.textContent = `${Number(delaySlider.value).toFixed(1)}s`;
}

function applySettingsToInputs(settings) {
  pitchSlider.value = settings.maxPitch;
  yawSlider.value = settings.maxYaw;
  rewindSlider.value = settings.rewindSec;
  delaySlider.value = settings.awayDelaySec;
  updateSliderLabels();
}

async function loadSettings() {
  const data = await ext.storage.local.get("settings");
  applySettingsToInputs({ ...DEFAULT_SETTINGS, ...(data.settings || {}) });
}

tabTracker.addEventListener("click", () => showPage("tracker"));
tabSettings.addEventListener("click", () => showPage("settings"));

[pitchSlider, yawSlider, rewindSlider, delaySlider].forEach((slider) => {
  slider.addEventListener("input", updateSliderLabels);
});

resetBtn.addEventListener("click", () => {
  applySettingsToInputs(DEFAULT_SETTINGS);
  saveBtn.textContent = "Save Changes";
});

saveBtn.addEventListener("click", async () => {
  const settings = {
    maxPitch: Number(pitchSlider.value),
    maxYaw: Number(yawSlider.value),
    rewindSec: Number(rewindSlider.value),
    awayDelaySec: Number(delaySlider.value),
  };
  await ext.storage.local.set({ settings });
  saveBtn.textContent = "Saved!";
  setTimeout(() => {
    saveBtn.textContent = "Save Changes";
  }, 1200);
});

// ============================================================
// SECTION 2: Live Tracker & Video Status
// ============================================================
function renderTrackingUI(active) {
  trackingActive = active;
  toggleBtn.textContent = active ? "Deactivate Tracking" : "Activate Tracking";
  toggleBtn.classList.toggle("active", active);

  if (!active) {
    trackingText.textContent = "INACTIVE";
    trackingText.className = "status-val";
    pitchText.textContent = "Pitch: --°";
    yawText.textContent = "Yaw: --°";
    pitchText.classList.remove("exceeded");
    yawText.classList.remove("exceeded");
    previewBox.className = "preview-box";
    previewImg.style.display = "none";
    previewPlaceholder.style.display = "inline";
    previewPlaceholder.textContent = "Camera Preview Off";
  }
}

async function sendToActiveTab(message) {
  const [tab] = await ext.tabs.query({ active: true, currentWindow: true });
  if (!tab?.id) {
    statusText.textContent = "No tab";
    return;
  }

  try {
    const response = await ext.tabs.sendMessage(tab.id, message);
    statusText.textContent = response?.status ?? "None";
  } catch {
    statusText.textContent = "Reload page";
  }
}

async function refreshLiveStatus() {
  try {
    const stateResp = await ext.runtime.sendMessage({ action: "GET_TRACKING_STATE" });
    const active = Boolean(stateResp?.trackingActive);
    renderTrackingUI(active);
    if (!active) {
      return;
    }

    const live = await ext.runtime.sendMessage({ action: "GET_LIVE_STATUS" });
    if (!live) {
      return;
    }

    trackingText.textContent = live.error ? `ERROR: ${live.error}` : live.state;
    trackingText.className = "status-val";
    pitchText.textContent = live.faceDetected ? `Pitch: ${live.pitch}°` : "Pitch: --°";
    yawText.textContent = live.faceDetected ? `Yaw: ${live.yaw}°` : "Yaw: --°";
    pitchText.classList.toggle("exceeded", Boolean(live.faceDetected && live.pitchExceeded));
    yawText.classList.toggle("exceeded", Boolean(live.faceDetected && live.yawExceeded));

    previewBox.className = "preview-box";
    if (live.state === "WATCHING") {
      previewBox.classList.add("watching");
      trackingText.classList.add("watching");
    } else if (live.state === "AWAY..." || live.state === "AWAY (IDLE)") {
      previewBox.classList.add("away");
      trackingText.classList.add("away");
    } else if (live.state === "AUTO-PAUSED" || live.error) {
      previewBox.classList.add("paused");
      trackingText.classList.add("paused");
    }

    if (live.previewDataUrl) {
      previewImg.src = live.previewDataUrl;
      previewImg.style.display = "block";
      previewPlaceholder.style.display = "none";
    } else {
      previewImg.style.display = "none";
      previewPlaceholder.style.display = "inline";
      previewPlaceholder.textContent =
        live.error || (live.state === "WAITING FOR CAMERA" ? "Allow camera in LookAway window..." : live.state);
    }
  } catch {
    trackingText.textContent = "Starting tracker...";
  }
}

toggleBtn.addEventListener("click", async () => {
  const enable = !trackingActive;
  toggleBtn.disabled = true;
  toggleBtn.textContent = enable ? "Starting..." : "Stopping...";
  try {
    if (enable) {
      // Request <all_urls> host access on click if Firefox MV3 hasn't granted it yet
      const hasPerms = await ext.permissions.contains({ origins: ["<all_urls>"] }).catch(() => true);
      if (!hasPerms) {
        await ext.permissions.request({ origins: ["<all_urls>"] }).catch(() => {});
      }
    }

    const response = await ext.runtime.sendMessage({
      action: "SET_TRACKING_STATE",
      enabled: enable,
    });
    if (response?.ok) {
      renderTrackingUI(response.trackingActive);
      refreshLiveStatus();
    } else {
      renderTrackingUI(false);
      trackingText.textContent = `ERROR: ${response?.error ?? "No response"}`;
    }
  } catch (err) {
    renderTrackingUI(false);
    trackingText.textContent = `ERROR: ${err.message}`;
  } finally {
    toggleBtn.disabled = false;
  }
});

// Initialize popup UI and poll live camera/pose status while popup is open
loadSettings();
sendToActiveTab({ action: "STATUS" });
refreshLiveStatus();
setInterval(() => {
  refreshLiveStatus();
  sendToActiveTab({ action: "STATUS" });
}, 200);
