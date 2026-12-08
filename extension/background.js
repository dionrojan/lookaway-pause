const ext = globalThis.browser ?? globalThis.chrome;
const TRACKER_URL = "offscreen.html";
const STORAGE_KEY = "trackerWindowId";
const MAIN_WIN_KEY = "mainWindowId";

// ============================================================
// SECTION 1: Manage the Dedicated Tracker Window (Never Tab-Throttled)
// ============================================================
async function getTrackerWindowId() {
  const data = await ext.storage.local.get(STORAGE_KEY);
  const winId = data[STORAGE_KEY];
  if (!winId) {
    return null;
  }

  try {
    await ext.windows.get(winId);
    return winId;
  } catch {
    await ext.storage.local.remove(STORAGE_KEY);
    return null;
  }
}

async function isTrackingActive() {
  return (await getTrackerWindowId()) !== null;
}

async function startTracking() {
  if (await isTrackingActive()) {
    return true;
  }

  // Open in detailed tracker view first; user can shrink it to mini camera box anytime
  const url = ext.runtime.getURL(TRACKER_URL);
  const win = await ext.windows.create({
    url,
    type: "popup",
    width: 280,
    height: 365,
    left: 24,
    top: 80,
  });

  await ext.storage.local.set({ [STORAGE_KEY]: win.id });
  return true;
}

async function stopTracking() {
  const winId = await getTrackerWindowId();
  if (winId !== null) {
    try {
      await ext.windows.remove(winId);
    } catch {
      // Window already closed
    }
    await ext.storage.local.remove(STORAGE_KEY);
  }
  return false;
}

ext.windows.onRemoved.addListener(async (closedWinId) => {
  const winId = await getTrackerWindowId();
  if (winId === closedWinId) {
    await ext.storage.local.remove(STORAGE_KEY);
  }
});

// ============================================================
// SECTION 2: Forward PAUSE / PLAY to the Active Normal Browser Tab
// ============================================================
async function sendToActiveTab(message) {
  const normalTabs = await ext.tabs.query({ active: true, windowType: "normal" });
  if (normalTabs.length === 0) {
    return { ok: false, status: "No browser window" };
  }

  const focusedWin = await ext.windows.getLastFocused({ windowTypes: ["normal"] }).catch(() => null);
  const targetTab = (focusedWin && normalTabs.find((t) => t.windowId === focusedWin.id)) || normalTabs[0];

  try {
    return await ext.tabs.sendMessage(targetTab.id, message);
  } catch {
    return { ok: false, status: "Reload page" };
  }
}

// ============================================================
// SECTION 3: Message Routing
// ============================================================
ext.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  if (message.action === "GET_TRACKING_STATE") {
    isTrackingActive().then((active) => sendResponse({ trackingActive: active }));
    return true;
  }

  if (message.action === "SET_TRACKING_STATE") {
    const task = message.enabled ? startTracking() : stopTracking();
    task
      .then((active) => sendResponse({ ok: true, trackingActive: active }))
      .catch((err) => sendResponse({ ok: false, error: err.message }));
    return true;
  }

  if (message.action === "AUTO_PAUSE") {
    sendToActiveTab({ action: "PAUSE", rewindSec: message.rewindSec ?? 2 }).then(sendResponse);
    return true;
  }

  if (message.action === "AUTO_PLAY") {
    sendToActiveTab({ action: "PLAY" }).then(sendResponse);
    return true;
  }

  if (message.action === "SET_MINI_MODE") {
    getTrackerWindowId().then((winId) => {
      if (winId !== null) {
        const size = message.mini ? { width: 180, height: 170 } : { width: 280, height: 365 };
        ext.windows.update(winId, size).catch(() => {});
      }
    });
    return;
  }

  if (message.action === "TRACKER_READY") {
    return;
  }

  if (message.action === "FOCUS_TRACKER_WINDOW") {
    getTrackerWindowId().then((winId) => {
      if (winId !== null) {
        ext.windows.update(winId, { focused: true }).catch(() => {});
      }
    });
  }
});
