const ext = globalThis.browser ?? globalThis.chrome;

const previewBox = document.getElementById("previewBox");
const previewPlaceholder = document.getElementById("previewPlaceholder");
const previewImg = document.getElementById("previewImg");
const trackingText = document.getElementById("trackingText");
const poseText = document.getElementById("poseText");
const statusText = document.getElementById("statusText");
const toggleBtn = document.getElementById("toggleBtn");
const pauseBtn = document.getElementById("pauseBtn");
const playBtn = document.getElementById("playBtn");

let trackingActive = false;

function renderTrackingUI(active) {
  trackingActive = active;
  toggleBtn.textContent = active ? "Deactivate Tracking" : "Activate Tracking";
  toggleBtn.classList.toggle("active", active);

  if (!active) {
    trackingText.textContent = "INACTIVE";
    poseText.textContent = "Pitch: --° | Yaw: --°";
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
    poseText.textContent = live.faceDetected
      ? `Pitch: ${live.pitch}° | Yaw: ${live.yaw}°`
      : "No face detected";

    previewBox.className = "preview-box";
    if (live.state === "WATCHING") previewBox.classList.add("watching");
    if (live.state === "AWAY..." || live.state === "AWAY (IDLE)") previewBox.classList.add("away");
    if (live.state === "AUTO-PAUSED") previewBox.classList.add("paused");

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
      // In Firefox MV3, request <all_urls> host access on user click if not granted yet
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

pauseBtn.addEventListener("click", () => {
  sendToActiveTab({ action: "PAUSE", rewindSec: 2 });
});

playBtn.addEventListener("click", () => {
  sendToActiveTab({ action: "PLAY" });
});

// Initialize popup UI and poll live camera/pose status while popup is open
sendToActiveTab({ action: "STATUS" });
refreshLiveStatus();
setInterval(() => {
  refreshLiveStatus();
  sendToActiveTab({ action: "STATUS" });
}, 200);
