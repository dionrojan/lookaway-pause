const ext = globalThis.browser ?? globalThis.chrome;
let lastControlledVideo = null;

// ============================================================
// SECTION 1: Find the main <video> element on the webpage
// ============================================================
function findActiveVideo() {
  const videos = Array.from(document.querySelectorAll("video"));
  if (videos.length === 0) {
    return null;
  }

  // 1. Prefer a video that is currently playing
  const playing = videos.find((video) => !video.paused && !video.ended);
  if (playing) {
    return playing;
  }

  // 2. If all are paused, prefer the video we most recently paused
  if (lastControlledVideo && lastControlledVideo.isConnected) {
    return lastControlledVideo;
  }

  // 3. Otherwise fall back to the first loaded video element
  return videos.find((video) => video.readyState > 0) || videos[0];
}

// ============================================================
// SECTION 2: Listen for commands from the extension
// ============================================================
ext.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  const video = findActiveVideo();
  if (!video) {
    sendResponse({ ok: false, status: "None" });
    return;
  }

  if (message.action === "STATUS") {
    sendResponse({ ok: true, status: video.paused ? "Paused" : "Playing" });
    return;
  }

  if (message.action === "PAUSE") {
    const rewindSec = message.rewindSec ?? 2;
    const didPause = !video.paused;
    if (didPause) {
      lastControlledVideo = video;
      video.pause();
      video.currentTime = Math.max(0, video.currentTime - rewindSec);
    }
    sendResponse({ ok: true, status: "Paused", didPause });
    return;
  }

  if (message.action === "PLAY") {
    if (video.paused) {
      lastControlledVideo = video;
      video.play().catch(() => {});
    }
    sendResponse({ ok: true, status: "Playing" });
  }
});
