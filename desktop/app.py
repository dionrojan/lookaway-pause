"""LookAway Pause — Modern Dark PySide6 Desktop UI (synced with FigCraft & Extension)."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import threading
import time

from PySide6.QtCore import QEvent, QObject, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QIcon, QImage, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QPushButton,
    QSlider,
    QStackedWidget,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

import media_control
from tracker import FaceTracker

# --- FigCraft Theme Palette (matches extension/popup.html) ---
BG_DARK = "#000000"       # Deep status / row background
BG_MAIN = "#101114"       # Outer window background
BG_CARD = "#07090C"       # Elevated card surface
BG_INNER = "#13171C"      # Preview box / dark text
TEXT_LIGHT = "#FFFFFF"    # Primary crisp white text
TEXT_MUTED = "#A8B2BD"    # Secondary muted text
TAB_BG = "#000000"        # Tab pill container
TAB_ACTIVE = "#E8EAED"    # Active tab / save button
BTN_INACTIVE = "#242C37"  # Inactive toggle button
BORDER_IDLE = "#2C3540"   # Idle preview border
CARD_STROKE = "#151921"   # Subtle card outline

ACCENT_GREEN = "#1DC128"  # Watching accent
ACCENT_AWAY = "#E6B800"   # Away countdown accent
ACCENT_ORANGE = "#FF5722" # Auto-paused / reset accent

HEX_TO_RGB = {
    ACCENT_GREEN: (29, 193, 40),
    ACCENT_AWAY: (230, 184, 0),
    ACCENT_ORANGE: (255, 87, 34),
}

BASE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
ICON_PATH = BASE_DIR / "icon.png"
CONFIG_PATH = Path(__file__).parent / "config.json"

DEFAULTS = {
    "away_delay": 1.0,
    "rewind_sec": 2,
    "max_pitch": 15.0,
    "max_yaw": 25.0,
    "auto_resume": True,
    "show_preview": True,
    "always_on_top": False,
}

APP_QSS = f"""
QMainWindow, QWidget#RootContainer {{
    background-color: {BG_MAIN};
    color: {TEXT_LIGHT};
    font-family: "Inter", "Segoe UI", "Ubuntu", "Cantarell", sans-serif;
}}
QFrame#MainCard {{
    background-color: {BG_CARD};
    border: 1px solid {CARD_STROKE};
    border-radius: 7px;
}}
QFrame#MainCard[mini="true"] {{
    background-color: {BG_CARD};
    border: none;
    border-radius: 0px;
}}
QLabel#HeaderTitle {{
    color: {TEXT_LIGHT};
    font-size: 13px;
    font-weight: 700;
    letter-spacing: 0.5px;
    background: transparent;
}}
QFrame#TabsPill {{
    background-color: {TAB_BG};
    border-radius: 9px;
}}
QPushButton#TabBtn {{
    background-color: transparent;
    color: {TEXT_MUTED};
    border: none;
    border-radius: 6px;
    padding: 5px 11px;
    font-size: 11px;
    font-weight: 600;
}}
QPushButton#TabBtn:hover {{
    color: {TEXT_LIGHT};
}}
QPushButton#TabBtn[active="true"] {{
    background-color: {TAB_ACTIVE};
    color: {BG_INNER};
    font-weight: 700;
}}
QFrame#StatusCard, QFrame#SettingCard {{
    background-color: {BG_DARK};
    border-radius: 10px;
}}
QFrame#MetaChip {{
    background-color: {BG_DARK};
    border-radius: 5px;
}}
QLabel#SettingName {{
    color: {TEXT_LIGHT};
    font-size: 12px;
    font-weight: 500;
    background: transparent;
}}
QLabel#SettingValue {{
    color: {TEXT_LIGHT};
    font-size: 12px;
    font-weight: 700;
    background: transparent;
}}
QLabel#StatusPrefix {{
    color: {TEXT_MUTED};
    font-size: 11.5px;
    font-weight: 500;
    background: transparent;
}}
QLabel#StatusValue {{
    color: {TEXT_LIGHT};
    font-size: 11.5px;
    font-weight: 700;
    background: transparent;
}}
QSlider::groove:horizontal {{
    height: 6px;
    background: {BTN_INACTIVE};
    border-radius: 3px;
}}
QSlider::sub-page:horizontal {{
    background: {ACCENT_GREEN};
    border-radius: 3px;
}}
QSlider::handle:horizontal {{
    background: {TEXT_LIGHT};
    width: 15px;
    height: 15px;
    margin: -5px 0;
    border-radius: 7px;
}}
QSlider::handle:horizontal:hover {{
    background: {TAB_ACTIVE};
}}
QPushButton#PrimaryBtn {{
    background-color: {BTN_INACTIVE};
    color: {TEXT_LIGHT};
    border: none;
    border-radius: 9px;
    padding: 9px 12px;
    font-size: 12px;
    font-weight: 700;
}}
QPushButton#PrimaryBtn:hover {{
    background-color: #2E3846;
}}
QPushButton#PrimaryBtn[active="true"] {{
    background-color: {TEXT_LIGHT};
    color: {BG_INNER};
}}
QPushButton#PrimaryBtn[active="true"]:hover {{
    background-color: {TAB_ACTIVE};
}}
QPushButton#SecondaryBtn {{
    background-color: {TAB_ACTIVE};
    color: {BG_INNER};
    border: none;
    border-radius: 9px;
    padding: 9px 12px;
    font-size: 12px;
    font-weight: 700;
}}
QPushButton#SecondaryBtn:hover {{
    background-color: {TEXT_LIGHT};
}}
QPushButton#DangerBtn {{
    background-color: {ACCENT_ORANGE};
    color: {TEXT_LIGHT};
    border: none;
    border-radius: 9px;
    padding: 9px 12px;
    font-size: 12px;
    font-weight: 700;
}}
QPushButton#DangerBtn:hover {{
    background-color: #FF6E40;
}}
QLabel#MiniPill {{
    background-color: rgba(0, 0, 0, 220);
    color: {TEXT_MUTED};
    border-radius: 5px;
    padding: 3px 8px;
    font-size: 10px;
    font-weight: 700;
}}
QPushButton#ExpandBtn {{
    background-color: rgba(0, 0, 0, 220);
    color: {TEXT_LIGHT};
    border: 1px solid {BORDER_IDLE};
    border-radius: 5px;
    padding: 2px 7px;
    font-size: 12px;
    font-weight: 700;
}}
QPushButton#ExpandBtn:hover {{
    background-color: {BTN_INACTIVE};
}}
"""


def load_config() -> dict:
    """Load persisted desktop settings from config.json if present."""
    cfg = dict(DEFAULTS)
    if CONFIG_PATH.exists():
        try:
            saved = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            for key, val in saved.items():
                if key in cfg:
                    cfg[key] = val
        except (OSError, json.JSONDecodeError):
            pass
    return cfg


def save_config(cfg: dict) -> None:
    """Persist desktop settings to config.json."""
    try:
        CONFIG_PATH.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    except OSError:
        pass


class TrackerSignals(QObject):
    """Qt signals bridging the background tracking thread and GUI thread."""

    frame_ready = Signal(str, str, str, str, str, object, bool, bool)
    status_only = Signal(str, str, str, str, str, str)


class ToggleSwitch(QCheckBox):
    """Modern pill toggle switch painted cleanly with Qt anti-aliasing."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setFixedSize(40, 22)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def sizeHint(self) -> QSize:
        return QSize(40, 22)

    def hitButton(self, pos) -> bool:
        return self.rect().contains(pos)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        track_color = QColor(ACCENT_GREEN if self.isChecked() else BTN_INACTIVE)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(track_color)
        painter.drawRoundedRect(QRectF(0, 0, self.width(), self.height()), 11.0, 11.0)

        thumb_x = float(self.width() - 18) if self.isChecked() else 3.0
        painter.setBrush(QColor(TEXT_LIGHT))
        painter.drawEllipse(QRectF(thumb_x, 3.0, 16.0, 16.0))


class RoundedPreviewWidget(QWidget):
    """Camera preview area with smooth rounded clipping and colored status border."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._border_color = QColor(BORDER_IDLE)
        self._pixmap: QPixmap | None = None
        self._placeholder = "Camera Preview Off\n\nClick Activate Tracking to start"
        self._radius = 8.0
        self._stroke_width = 2.5

        self.setMinimumSize(160, 120)

        # Mini-mode overlays positioned in corners of the preview box
        self.mini_pill = QLabel("INACTIVE", self)
        self.mini_pill.setObjectName("MiniPill")
        self.mini_pill.hide()

        self.expand_btn = QPushButton("⤢", self)
        self.expand_btn.setObjectName("ExpandBtn")
        self.expand_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.expand_btn.setToolTip("Expand to full view")
        self.expand_btn.hide()

    def set_border_color(self, hex_color: str) -> None:
        self._border_color = QColor(hex_color)
        self.update()

    def set_frame(self, image: QImage | None, placeholder: str = "") -> None:
        if image is None or image.isNull():
            self._pixmap = None
            if placeholder:
                self._placeholder = placeholder
        else:
            self._pixmap = QPixmap.fromImage(image)
        self.update()

    def set_mini_overlays(self, visible: bool) -> None:
        self._radius = 6.0 if visible else 8.0
        self._stroke_width = 3.0 if visible else 2.5
        self.mini_pill.setVisible(visible)
        self.expand_btn.setVisible(visible)
        self._position_overlays()
        self.update()

    def set_mini_status(self, text: str, hex_color: str) -> None:
        self.mini_pill.setText(text)
        self.mini_pill.setStyleSheet(f"color: {hex_color};")
        self.mini_pill.adjustSize()
        self._position_overlays()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._position_overlays()

    def _position_overlays(self) -> None:
        margin = 8
        self.mini_pill.adjustSize()
        self.expand_btn.adjustSize()
        self.mini_pill.move(margin, self.height() - self.mini_pill.height() - margin)
        self.expand_btn.move(
            self.width() - self.expand_btn.width() - margin,
            self.height() - self.expand_btn.height() - margin,
        )

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        rect = QRectF(1.0, 1.0, self.width() - 2.0, self.height() - 2.0)
        clip_path = QPainterPath()
        clip_path.addRoundedRect(rect, self._radius, self._radius)

        painter.save()
        painter.setClipPath(clip_path)
        painter.fillRect(rect, QColor(BG_INNER))

        if self._pixmap is not None and not self._pixmap.isNull():
            # Center-crop cover scale to match CSS `object-fit: cover`
            scaled = self._pixmap.scaled(
                self.size(),
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation,
            )
            x_off = (self.width() - scaled.width()) // 2
            y_off = (self.height() - scaled.height()) // 2
            painter.drawPixmap(x_off, y_off, scaled)
        else:
            painter.setPen(QColor(TEXT_MUTED))
            font = painter.font()
            font.setPointSize(9)
            painter.setFont(font)
            painter.drawText(rect.adjusted(10, 10, -10, -10), Qt.AlignmentFlag.AlignCenter, self._placeholder)
        painter.restore()

        pen = QPen(self._border_color, self._stroke_width)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(rect, self._radius, self._radius)


class LookAwayWindow(QMainWindow):
    """Main PySide6 window for LookAway Pause."""

    NORMAL_SIZE = (360, 515)
    MINI_SIZE = (210, 195)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("LookAway Pause")
        self.setMinimumSize(180, 160)
        self.resize(*self.NORMAL_SIZE)

        initial = load_config()
        self._settings_lock = threading.Lock()
        self._live_settings = dict(initial)

        self.tracking_active = False
        self.mini_mode = False
        self._topmost_state = False
        self._really_quit = False
        self._tray_notified = False
        self.stop_event = threading.Event()
        self.worker_thread: threading.Thread | None = None
        self.tray_icon: QSystemTrayIcon | None = None

        self.app_icon = QIcon(str(ICON_PATH)) if ICON_PATH.exists() else QIcon()
        if not self.app_icon.isNull():
            self.setWindowIcon(self.app_icon)

        self.signals = TrackerSignals()
        self.signals.frame_ready.connect(self._update_ui_frame)
        self.signals.status_only.connect(self._update_status)

        self._slider_refs: dict[str, tuple[QSlider, QLabel]] = {}
        self._switch_refs: dict[str, ToggleSwitch] = {}

        self._build_ui(initial)
        self._setup_tray()
        self.show_page("tracker")
        self._apply_topmost()

    def _build_ui(self, initial: dict) -> None:
        root = QWidget()
        root.setObjectName("RootContainer")
        self.setCentralWidget(root)

        self.root_layout = QVBoxLayout(root)
        self.root_layout.setContentsMargins(8, 8, 8, 8)
        self.root_layout.setSpacing(0)

        self.card = QFrame()
        self.card.setObjectName("MainCard")
        self.card_layout = QVBoxLayout(self.card)
        self.card_layout.setContentsMargins(12, 12, 12, 12)
        self.card_layout.setSpacing(10)
        self.root_layout.addWidget(self.card)

        # Header
        self.header = QWidget()
        header_layout = QHBoxLayout(self.header)
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(12)

        title = QLabel("LOOKAWAY PAUSE")
        title.setObjectName("HeaderTitle")
        header_layout.addWidget(title)
        header_layout.addStretch(1)

        tabs_pill = QFrame()
        tabs_pill.setObjectName("TabsPill")
        tabs_layout = QHBoxLayout(tabs_pill)
        tabs_layout.setContentsMargins(3, 3, 3, 3)
        tabs_layout.setSpacing(4)

        self.tab_buttons: dict[str, QPushButton] = {}
        for key, label in [("tracker", "Tracker"), ("settings", "Settings")]:
            btn = QPushButton(label)
            btn.setObjectName("TabBtn")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _checked=False, k=key: self.show_page(k))
            tabs_layout.addWidget(btn)
            self.tab_buttons[key] = btn

        header_layout.addWidget(tabs_pill)
        self.card_layout.addWidget(self.header)

        # Stacked pages
        self.pages = QStackedWidget()
        self.tracker_page = self._build_tracker_page()
        self.settings_page = self._build_settings_page(initial)
        self.pages.addWidget(self.tracker_page)
        self.pages.addWidget(self.settings_page)
        self.card_layout.addWidget(self.pages, stretch=1)

    def _build_tracker_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        self.preview_widget = RoundedPreviewWidget()
        self.preview_widget.expand_btn.clicked.connect(lambda: self.set_mini_mode(False))
        layout.addWidget(self.preview_widget, stretch=1)

        # Unified status card matching Popup - Tracker (Active)
        self.status_card = QFrame()
        self.status_card.setObjectName("StatusCard")
        status_layout = QVBoxLayout(self.status_card)
        status_layout.setContentsMargins(12, 9, 12, 9)
        status_layout.setSpacing(4)

        self.state_badge = self._make_status_row(status_layout, "Tracker:", "INACTIVE", TEXT_MUTED)
        self.angle_value = self._make_status_row(status_layout, "Pose:", "Pitch: --° | Yaw: --°", TEXT_LIGHT)
        self.angle_value.setTextFormat(Qt.TextFormat.RichText)
        self.media_value = self._make_status_row(status_layout, "Player:", "--", TEXT_LIGHT)
        layout.addWidget(self.status_card)

        # Action row
        self.tracker_btn_row = QWidget()
        btn_layout = QHBoxLayout(self.tracker_btn_row)
        btn_layout.setContentsMargins(0, 0, 0, 0)
        btn_layout.setSpacing(8)

        self.toggle_btn = QPushButton("Activate Tracking")
        self.toggle_btn.setObjectName("PrimaryBtn")
        self.toggle_btn.setProperty("active", False)
        self.toggle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.toggle_btn.clicked.connect(self._on_toggle_click)
        btn_layout.addWidget(self.toggle_btn, stretch=1)

        self.mini_btn = QPushButton("Mini View")
        self.mini_btn.setObjectName("SecondaryBtn")
        self.mini_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.mini_btn.clicked.connect(lambda: self.set_mini_mode(True))
        btn_layout.addWidget(self.mini_btn)

        layout.addWidget(self.tracker_btn_row)
        return page

    @staticmethod
    def _make_status_row(parent_layout: QVBoxLayout, prefix: str, initial: str, color: str) -> QLabel:
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        lbl = QLabel(prefix)
        lbl.setObjectName("StatusPrefix")
        val = QLabel(initial)
        val.setObjectName("StatusValue")
        val.setStyleSheet(f"color: {color};")
        row.addWidget(lbl)
        row.addWidget(val, stretch=1)
        parent_layout.addLayout(row)
        return val

    def _build_settings_page(self, initial: dict) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self._add_slider_card(layout, "max_pitch", "Max Pitch (Up/Down)", 10, 35, 1, "°", initial["max_pitch"])
        self._add_slider_card(layout, "max_yaw", "Max Yaw (Left/Right)", 15, 45, 1, "°", initial["max_yaw"])
        self._add_slider_card(layout, "rewind_sec", "Rewind on Pause", 0, 5, 1, "s", initial["rewind_sec"], prefix="-")
        self._add_slider_card(layout, "away_delay", "Look-Away Delay", 0.5, 3.0, 0.1, "s", initial["away_delay"])

        toggles_card = QFrame()
        toggles_card.setObjectName("SettingCard")
        toggles_layout = QVBoxLayout(toggles_card)
        toggles_layout.setContentsMargins(12, 8, 12, 8)
        toggles_layout.setSpacing(7)

        for key, label in [
            ("auto_resume", "Auto-Resume on Look Back"),
            ("show_preview", "Show Camera Preview"),
            ("always_on_top", "Always on Top"),
        ]:
            row = QHBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)
            name_lbl = QLabel(label)
            name_lbl.setObjectName("SettingName")
            switch = ToggleSwitch()
            switch.setChecked(bool(initial[key]))
            switch.toggled.connect(self._sync_live_settings)
            row.addWidget(name_lbl, stretch=1)
            row.addWidget(switch)
            toggles_layout.addLayout(row)
            self._switch_refs[key] = switch

        layout.addWidget(toggles_card)
        layout.addStretch(1)

        btn_row = QHBoxLayout()
        btn_row.setContentsMargins(0, 2, 0, 0)
        btn_row.setSpacing(8)

        defaults_btn = QPushButton("Defaults")
        defaults_btn.setObjectName("DangerBtn")
        defaults_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        defaults_btn.clicked.connect(self._reset_defaults)
        btn_row.addWidget(defaults_btn, stretch=1)

        self.save_btn = QPushButton("Save Changes")
        self.save_btn.setObjectName("SecondaryBtn")
        self.save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_btn.clicked.connect(self._save_changes)
        btn_row.addWidget(self.save_btn, stretch=1)

        layout.addLayout(btn_row)
        return page

    def _add_slider_card(
        self,
        parent_layout: QVBoxLayout,
        key: str,
        title: str,
        min_val: float,
        max_val: float,
        step: float,
        unit: str,
        initial_val: float,
        prefix: str = "",
    ) -> None:
        card = QFrame()
        card.setObjectName("SettingCard")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(12, 8, 12, 8)
        card_layout.setSpacing(5)

        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        name_lbl = QLabel(title)
        name_lbl.setObjectName("SettingName")
        val_lbl = QLabel()
        val_lbl.setObjectName("SettingValue")
        top.addWidget(name_lbl, stretch=1)
        top.addWidget(val_lbl)
        card_layout.addLayout(top)

        scale = 10 if isinstance(step, float) else 1
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(int(round(min_val * scale)), int(round(max_val * scale)))
        slider.setSingleStep(int(round(step * scale)))
        slider.setValue(int(round(initial_val * scale)))
        slider.setCursor(Qt.CursorShape.PointingHandCursor)

        def refresh_label(raw: int) -> None:
            actual = raw / scale if scale > 1 else raw
            text = f"{actual:.1f}" if scale > 1 else f"{int(actual)}"
            val_lbl.setText(f"{prefix}{text}{unit}")

        refresh_label(slider.value())
        slider.valueChanged.connect(refresh_label)
        slider.valueChanged.connect(self._sync_live_settings)
        slider.setProperty("scale", scale)

        card_layout.addWidget(slider)
        parent_layout.addWidget(card)
        self._slider_refs[key] = (slider, val_lbl)

    def _read_ui_settings(self) -> dict:
        cfg = {}
        for key, (slider, _lbl) in self._slider_refs.items():
            scale = slider.property("scale") or 1
            cfg[key] = float(slider.value() / scale) if scale > 1 else int(slider.value())
        for key, switch in self._switch_refs.items():
            cfg[key] = bool(switch.isChecked())
        return cfg

    def _sync_live_settings(self) -> None:
        cfg = self._read_ui_settings()
        with self._settings_lock:
            self._live_settings = cfg
        self._apply_topmost()

    def _get_live_settings(self) -> dict:
        with self._settings_lock:
            return dict(self._live_settings)

    def _apply_topmost(self) -> None:
        keep_top = self.mini_mode or bool(self._switch_refs["always_on_top"].isChecked())
        if keep_top != self._topmost_state:
            self._topmost_state = keep_top
            pos = self.pos()
            self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, keep_top)
            self.show()
            self.move(pos)

    def show_page(self, key: str) -> None:
        index = 0 if key == "tracker" else 1
        self.pages.setCurrentIndex(index)
        for name, btn in self.tab_buttons.items():
            btn.setProperty("active", name == key)
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def set_mini_mode(self, enabled: bool) -> None:
        self.mini_mode = enabled
        if enabled:
            self.show_page("tracker")
            self.header.hide()
            self.status_card.hide()
            self.tracker_btn_row.hide()
            self.root_layout.setContentsMargins(0, 0, 0, 0)
            self.card_layout.setContentsMargins(4, 4, 4, 4)
            self.card.setProperty("mini", True)
            self.preview_widget.set_mini_overlays(True)
            self.resize(*self.MINI_SIZE)
        else:
            self.preview_widget.set_mini_overlays(False)
            self.root_layout.setContentsMargins(8, 8, 8, 8)
            self.card_layout.setContentsMargins(12, 12, 12, 12)
            self.card.setProperty("mini", False)
            self.header.show()
            self.status_card.show()
            self.tracker_btn_row.show()
            self.resize(*self.NORMAL_SIZE)

        self.card.style().unpolish(self.card)
        self.card.style().polish(self.card)
        self._apply_topmost()

    def _reset_defaults(self) -> None:
        for key, (slider, _lbl) in self._slider_refs.items():
            scale = slider.property("scale") or 1
            slider.setValue(int(round(DEFAULTS[key] * scale)))
        for key, switch in self._switch_refs.items():
            switch.setChecked(bool(DEFAULTS[key]))

    def _save_changes(self) -> None:
        save_config(self._get_live_settings())
        self.save_btn.setText("Saved!")
        QTimer.singleShot(1200, lambda: self.save_btn.setText("Save Changes"))

    def _setup_tray(self) -> None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return

        self.tray_icon = QSystemTrayIcon(self.app_icon, self)
        self.tray_icon.setToolTip("LookAway Pause — INACTIVE")

        menu = QMenu(self)
        menu.setStyleSheet(
            f"QMenu {{ background-color: {BG_CARD}; color: {TEXT_LIGHT}; border: 1px solid {BORDER_IDLE}; padding: 4px; }}"
            f"QMenu::item {{ padding: 6px 16px; border-radius: 4px; }}"
            f"QMenu::item:selected {{ background-color: {BTN_INACTIVE}; }}"
        )

        self.tray_show_action = QAction("Hide LookAway Pause", self)
        self.tray_show_action.triggered.connect(self._toggle_window_visibility)
        menu.addAction(self.tray_show_action)

        self.tray_toggle_action = QAction("Activate Tracking", self)
        self.tray_toggle_action.triggered.connect(self._on_toggle_click)
        menu.addAction(self.tray_toggle_action)

        menu.addSeparator()

        quit_action = QAction("Quit", self)
        quit_action.triggered.connect(self._quit_app)
        menu.addAction(quit_action)

        self.tray_icon.setContextMenu(menu)
        self.tray_icon.activated.connect(self._on_tray_activated)
        self.tray_icon.show()

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self._toggle_window_visibility()

    def _toggle_window_visibility(self) -> None:
        if self.isVisible() and not self.isMinimized():
            self.hide()
            if hasattr(self, "tray_show_action"):
                self.tray_show_action.setText("Show LookAway Pause")
        else:
            self.showNormal()
            self.raise_()
            self.activateWindow()
            if hasattr(self, "tray_show_action"):
                self.tray_show_action.setText("Hide LookAway Pause")

    def _quit_app(self) -> None:
        self._really_quit = True
        self.stop_tracking()
        self.close()
        QApplication.quit()

    def changeEvent(self, event) -> None:
        if (
            event.type() == QEvent.Type.WindowStateChange
            and self.isMinimized()
            and self.tray_icon is not None
            and self.tray_icon.isVisible()
        ):
            QTimer.singleShot(0, self._hide_to_tray)
        super().changeEvent(event)

    def _hide_to_tray(self) -> None:
        self.hide()
        if hasattr(self, "tray_show_action"):
            self.tray_show_action.setText("Show LookAway Pause")
        if not self._tray_notified and self.tray_icon is not None:
            self._tray_notified = True
            self.tray_icon.showMessage(
                "LookAway Pause",
                "Running in the background. Right-click the tray icon to Quit.",
                QSystemTrayIcon.MessageIcon.Information,
                2500,
            )

    def _on_toggle_click(self) -> None:
        if self.tracking_active:
            self.stop_tracking()
        else:
            self.start_tracking()

    def start_tracking(self) -> None:
        if self.tracking_active:
            return
        self.tracking_active = True
        self.stop_event.clear()
        self.toggle_btn.setText("Deactivate Tracking")
        self.toggle_btn.setProperty("active", True)
        self.toggle_btn.style().unpolish(self.toggle_btn)
        self.toggle_btn.style().polish(self.toggle_btn)
        if hasattr(self, "tray_toggle_action"):
            self.tray_toggle_action.setText("Deactivate Tracking")

        self.worker_thread = threading.Thread(target=self._tracking_loop, daemon=True)
        self.worker_thread.start()

    def stop_tracking(self) -> None:
        self.tracking_active = False
        self.stop_event.set()
        self.toggle_btn.setText("Activate Tracking")
        self.toggle_btn.setProperty("active", False)
        self.toggle_btn.style().unpolish(self.toggle_btn)
        self.toggle_btn.style().polish(self.toggle_btn)
        if hasattr(self, "tray_toggle_action"):
            self.tray_toggle_action.setText("Activate Tracking")

        self._update_status("INACTIVE", TEXT_MUTED, BORDER_IDLE, "--", "--", "--")
        self.preview_widget.set_frame(None, "Camera Preview Off\n\nClick Activate Tracking to start")

    def _tracking_loop(self) -> None:
        try:
            tracker = FaceTracker()
        except FileNotFoundError:
            self.signals.status_only.emit(
                "MISSING MODEL", ACCENT_ORANGE, ACCENT_ORANGE, "--", "--", "No model"
            )
            return
        except RuntimeError:
            self.signals.status_only.emit(
                "CAMERA ERROR", ACCENT_ORANGE, ACCENT_ORANGE, "--", "--", "No cam"
            )
            return

        away_start = None
        auto_paused = False

        try:
            while not self.stop_event.is_set():
                cfg = self._get_live_settings()
                reading = tracker.read_gaze(
                    cfg["max_pitch"],
                    cfg["max_yaw"],
                    show_preview=cfg["show_preview"],
                )
                if reading is None:
                    break

                looking, pitch, yaw, rgb_frame, landmarks = reading
                player_status = media_control.get_status()

                if looking:
                    away_start = None
                    if auto_paused:
                        if cfg["auto_resume"]:
                            media_control.play()
                        auto_paused = False
                    badge_text, badge_color = "WATCHING", ACCENT_GREEN
                else:
                    if away_start is None:
                        away_start = time.monotonic()
                        badge_text, badge_color = "AWAY...", ACCENT_AWAY
                    elif not auto_paused and (time.monotonic() - away_start >= cfg["away_delay"]):
                        if player_status == "Playing":
                            media_control.pause()
                            media_control.rewind(cfg["rewind_sec"])
                            auto_paused = True
                        badge_text, badge_color = "AUTO-PAUSED", ACCENT_ORANGE
                    elif auto_paused:
                        badge_text, badge_color = "AUTO-PAUSED", ACCENT_ORANGE
                    else:
                        badge_text, badge_color = "AWAY...", ACCENT_AWAY

                q_img = None
                if rgb_frame is not None:
                    if landmarks:
                        rgb_frame = FaceTracker.draw_landmarks(
                            rgb_frame, landmarks, HEX_TO_RGB[badge_color]
                        )
                    h, w, ch = rgb_frame.shape
                    q_img = QImage(rgb_frame.data, w, h, ch * w, QImage.Format.Format_RGB888).copy()

                pitch_exceeded = bool(landmarks) and abs(pitch) >= cfg["max_pitch"]
                yaw_exceeded = bool(landmarks) and abs(yaw) >= cfg["max_yaw"]

                self.signals.frame_ready.emit(
                    badge_text,
                    badge_color,
                    f"{pitch:.0f}" if landmarks else "--",
                    f"{yaw:.0f}" if landmarks else "--",
                    player_status,
                    q_img,
                    pitch_exceeded,
                    yaw_exceeded,
                )
                time.sleep(0.03)
        finally:
            tracker.close()

    def _update_status(
        self,
        badge_text: str,
        badge_color: str,
        border_color: str,
        pitch_str: str,
        yaw_str: str,
        player_str: str,
        pitch_exceeded: bool = False,
        yaw_exceeded: bool = False,
    ) -> None:
        self.state_badge.setText(badge_text)
        self.state_badge.setStyleSheet(f"color: {badge_color}; font-weight: 700;")
        self.preview_widget.set_mini_status(badge_text, badge_color)
        self.preview_widget.set_border_color(border_color)
        p_color = ACCENT_ORANGE if pitch_exceeded else TEXT_LIGHT
        y_color = ACCENT_ORANGE if yaw_exceeded else TEXT_LIGHT
        self.angle_value.setText(
            f"<span style='color:{p_color};'>Pitch: {pitch_str}°</span>"
            f"<span style='color:{TEXT_MUTED};'> | </span>"
            f"<span style='color:{y_color};'>Yaw: {yaw_str}°</span>"
        )
        self.media_value.setText(player_str)
        if self.tray_icon is not None:
            self.tray_icon.setToolTip(f"LookAway Pause — {badge_text}")

    def _update_ui_frame(
        self,
        badge_text: str,
        badge_color: str,
        pitch_str: str,
        yaw_str: str,
        player_str: str,
        q_img: object,
        pitch_exceeded: bool = False,
        yaw_exceeded: bool = False,
    ) -> None:
        if not self.tracking_active:
            return

        self._update_status(
            badge_text,
            badge_color,
            badge_color,
            pitch_str,
            yaw_str,
            player_str,
            pitch_exceeded,
            yaw_exceeded,
        )
        if isinstance(q_img, QImage):
            self.preview_widget.set_frame(q_img)
        else:
            self.preview_widget.set_frame(None, "Camera Preview Hidden")

    def closeEvent(self, event) -> None:
        if (
            not self._really_quit
            and self.tray_icon is not None
            and self.tray_icon.isVisible()
        ):
            event.ignore()
            self._hide_to_tray()
            return

        self.stop_event.set()
        if self.worker_thread is not None and self.worker_thread.is_alive():
            self.worker_thread.join(timeout=1.5)
        if self.tray_icon is not None:
            self.tray_icon.hide()
        super().closeEvent(event)


def main() -> int:
    app = QApplication(sys.argv)
    if ICON_PATH.exists():
        app.setWindowIcon(QIcon(str(ICON_PATH)))
    if QSystemTrayIcon.isSystemTrayAvailable():
        app.setQuitOnLastWindowClosed(False)
    app.setStyleSheet(APP_QSS)
    window = LookAwayWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
