# LookAway Pause

An attention-aware media controller that automatically pauses your video and rewinds a few seconds when you look away (such as looking down while eating), then resumes when you look back.

All webcam processing runs **100% locally** on your machine—no images or video ever leave your device.

---

## Features

- **Head-Pose Attention Detection**: Tracks face presence and 3D head pitch/yaw locally using MediaPipe `FaceLandmarker` (CPU-friendly, no GPU required).
- **Dwell Timer**: Waits for a configurable delay (default `1.0s`) before pausing so normal blinks or quick glances don't interrupt playback.
- **Auto-Rewind & Optional Auto-Resume**: Rewinds playback (default `2s`) when pausing so you don't miss subtitle lines, and respects manual pauses.
- **Modern Dark Theme Desktop UI**: Built with PySide6 (Qt 6) featuring rounded cards, Tracker/Settings tabs, Mini View mode, live Pitch/Yaw threshold highlighting, optional webcam preview toggle, and calibration sliders (`away_delay`, `rewind_sec`, `max_pitch`, `max_yaw`).
- **Firefox / Zen Browser Extension (Manifest V3)**: Runs MediaPipe FaceLandmarker 100% locally via WebAssembly (`extension/`) with a toolbar popup (`Tracker` / `Settings` tabs) and a floating tracker window (Detailed + Mini View) that controls any HTML5 `<video>` tab.
- **Cross-Platform Media Control**:
  - **Linux**: Controls any MPRIS2-compatible player (Chrome, Firefox, VLC, MPV) via `playerctl`.
  - **Windows**: Controls system-wide media sessions via WinRT (`winrt-Windows.Media.Control`).

---

## Browser Extension (Firefox & Zen Browser)

### Install / Load Locally
1. Clone or download this repository:
   ```bash
   git clone https://github.com/dionrojan/lookaway-pause.git
   ```
2. Open **Firefox** or **Zen Browser** and navigate to:
   ```text
   about:debugging#/runtime/this-firefox
   ```
3. Click **Load Temporary Add-on…** and select `extension/manifest.json`.
4. Pin the **LookAway Pause** icon to your toolbar (from the puzzle/extensions menu) for quick access.

### How to Use
- Click the **LookAway Pause** toolbar icon to open the popup (`Tracker` | `Settings` tabs).
- Click **Activate Tracking** to open the floating tracker window and allow camera access when prompted.
- Use **Mini View** inside the tracker window to shrink it to a compact floating camera box, and **Expand (`⤢`)** or **Stop Tracking** anytime.
- Adjust **Max Pitch**, **Max Yaw**, **Rewind on Pause**, and **Look-Away Delay** in the **Settings** tab (values exceeding your limits highlight in orange-red).

---

## Download (Windows Desktop)

Pre-built Windows executables (`LookAwayPause.exe`) are available on the **[Releases](https://github.com/dionrojan/lookaway-pause/releases)** page.

> **Note:** Because the `.exe` is not code-signed, Windows SmartScreen may show a warning on first launch—click **More info → Run anyway**.

---

## Run From Source

### 1. Clone the repository
```bash
git clone https://github.com/dionrojan/lookaway-pause.git
cd lookaway-pause
```

### 2. Create a virtual environment & install dependencies

**Linux (Fedora / Ubuntu / Debian):**
```bash
# Make sure playerctl is installed
# Fedora: sudo dnf install playerctl
# Ubuntu/Debian: sudo apt install playerctl

python3 -m venv .venv
source .venv/bin/activate
pip install -r desktop/requirements.txt
```

**Windows (PowerShell):**
```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r desktop/requirements.txt
```

### 3. Launch the app
```bash
python desktop/app.py
```

---

## Project Structure

```text
lookaway-pause/
├── desktop/
│   ├── app.py                  # PySide6 desktop UI and state loop
│   ├── tracker.py              # OpenCV webcam capture + MediaPipe FaceLandmarker
│   ├── media_control.py        # OS-specific playback control (playerctl / WinRT)
│   ├── face_landmarker.task    # Pre-trained MediaPipe Face Landmarker model
│   └── requirements.txt        # Python dependencies
├── extension/
│   ├── manifest.json           # Firefox / Zen Manifest V3 configuration
│   ├── popup.html / popup.js   # Toolbar popup UI (Tracker & Settings tabs)
│   ├── offscreen.html / .js    # Floating tracker window (Detailed & Mini View + MediaPipe WASM)
│   ├── background.js           # Tracker window lifecycle & tab message routing
│   ├── content.js              # HTML5 <video> pause, rewind, and play controller
│   ├── icons/                  # 48px, 96px, and 128px extension icons
│   ├── models/                 # Bundled face_landmarker.task model
│   └── vendor/mediapipe/       # Bundled MediaPipe Vision WASM runtime
└── .github/workflows/
    └── build.yml               # Automated Windows EXE build & tag-based Releases
```

---

## Roadmap

- [x] Linux & Windows desktop app (`app.py`, `tracker.py`, `media_control.py`)
- [x] Automated Windows `.exe` builds via GitHub Actions
- [x] Persistent settings (`config.json` & `browser.storage.local`)
- [x] Lightweight Browser Extension version (Manifest V3 + MediaPipe WebAssembly)
- [ ] Firefox Add-ons (AMO) store release
