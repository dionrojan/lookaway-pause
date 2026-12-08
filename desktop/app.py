"""LookAway Pause — Modern Dark Desktop UI (synced with Extension theme)."""

import json
from pathlib import Path
import threading
import time
import tkinter as tk

from PIL import Image, ImageTk

import media_control
from tracker import FaceTracker

# --- FigCraft Theme Palette (matches extension/popup.html) ---
BG_DARK = "#05070D"       # Deep status / row background
BG_MAIN = "#131921"       # Outer window background
BG_CARD = "#0E1318"       # Elevated card surface
BG_INNER = "#13171C"      # Preview box / dark text
TEXT_LIGHT = "#FFFFFF"    # Primary crisp white text
TEXT_MUTED = "#A8B2BD"    # Secondary muted text
TAB_BG = "#000000"        # Tab pill container
TAB_ACTIVE = "#E8EAED"    # Active tab / save button
BTN_INACTIVE = "#242C37"  # Inactive toggle button
BORDER_IDLE = "#2C3540"   # Idle preview border

ACCENT_GREEN = "#1DC128"  # Watching accent
ACCENT_AWAY = "#E6B800"   # Away countdown accent
ACCENT_ORANGE = "#FF5722" # Auto-paused / reset accent

HEX_TO_RGB = {
    ACCENT_GREEN: (29, 193, 40),
    ACCENT_AWAY: (230, 184, 0),
    ACCENT_ORANGE: (255, 87, 34),
}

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


class LookAwayApp:
    """Main Tkinter application for LookAway Pause."""

    NORMAL_GEOMETRY = "360x500"
    MINI_GEOMETRY = "200x185"

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("LookAway Pause")
        self.root.geometry(self.NORMAL_GEOMETRY)
        self.root.minsize(180, 160)
        self.root.configure(bg=BG_MAIN)

        initial = load_config()
        self._settings_lock = threading.Lock()
        self._live_settings = dict(initial)

        self.tracking_active = False
        self.mini_mode = False
        self.stop_event = threading.Event()
        self.worker_thread = None
        self.preview_photo = None

        self.auto_resume_var = tk.BooleanVar(value=bool(initial["auto_resume"]))
        self.show_preview_var = tk.BooleanVar(value=bool(initial["show_preview"]))
        self.always_on_top_var = tk.BooleanVar(value=bool(initial["always_on_top"]))
        self.away_delay_var = tk.DoubleVar(value=float(initial["away_delay"]))
        self.rewind_sec_var = tk.IntVar(value=int(initial["rewind_sec"]))
        self.max_pitch_var = tk.DoubleVar(value=float(initial["max_pitch"]))
        self.max_yaw_var = tk.DoubleVar(value=float(initial["max_yaw"]))

        self._bind_settings_sync()
        self._build_layout()
        self.show_page("tracker")
        self._apply_topmost()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _bind_settings_sync(self):
        for var in (
            self.auto_resume_var,
            self.show_preview_var,
            self.always_on_top_var,
            self.away_delay_var,
            self.rewind_sec_var,
            self.max_pitch_var,
            self.max_yaw_var,
        ):
            var.trace_add("write", lambda *_: self._sync_live_settings())

    def _sync_live_settings(self):
        with self._settings_lock:
            self._live_settings = {
                "away_delay": float(self.away_delay_var.get()),
                "rewind_sec": int(self.rewind_sec_var.get()),
                "max_pitch": float(self.max_pitch_var.get()),
                "max_yaw": float(self.max_yaw_var.get()),
                "auto_resume": bool(self.auto_resume_var.get()),
                "show_preview": bool(self.show_preview_var.get()),
                "always_on_top": bool(self.always_on_top_var.get()),
            }
        self._apply_topmost()

    def _get_live_settings(self) -> dict:
        with self._settings_lock:
            return dict(self._live_settings)

    def _apply_topmost(self):
        keep_top = self.mini_mode or bool(self.always_on_top_var.get())
        try:
            self.root.attributes("-topmost", keep_top)
        except tk.TclError:
            pass

    def _build_layout(self):
        self.card = tk.Frame(self.root, bg=BG_CARD, padx=12, pady=12)
        self.card.pack(fill="both", expand=True, padx=10, pady=10)

        # Header with Tracker | Settings pill tabs
        self.header = tk.Frame(self.card, bg=BG_CARD)
        self.header.pack(fill="x", pady=(0, 10))

        tk.Label(
            self.header,
            text="LOOKAWAY PAUSE",
            font=("Sans", 11, "bold"),
            bg=BG_CARD,
            fg=TEXT_LIGHT,
        ).pack(side="left")

        tabs_pill = tk.Frame(self.header, bg=TAB_BG, padx=3, pady=3)
        tabs_pill.pack(side="right")

        self.tab_buttons = {}
        for key, label in [("tracker", "Tracker"), ("settings", "Settings")]:
            btn = tk.Button(
                tabs_pill,
                text=label,
                font=("Sans", 9, "bold"),
                bd=0,
                relief="flat",
                padx=10,
                pady=3,
                cursor="hand2",
                command=lambda k=key: self.show_page(k),
            )
            btn.pack(side="left", padx=2)
            self.tab_buttons[key] = btn

        self.page_container = tk.Frame(self.card, bg=BG_CARD)
        self.page_container.pack(fill="both", expand=True)

        self.pages = {
            "tracker": self._build_tracker_page(self.page_container),
            "settings": self._build_settings_page(self.page_container),
        }

    def _build_tracker_page(self, parent):
        page = tk.Frame(parent, bg=BG_CARD)

        # Camera preview box with colored status border
        self.preview_frame = tk.Frame(
            page,
            bg=BG_INNER,
            highlightbackground=BORDER_IDLE,
            highlightcolor=BORDER_IDLE,
            highlightthickness=2,
        )
        self.preview_frame.pack(fill="both", expand=True, pady=(0, 10))
        self.preview_frame.pack_propagate(False)

        self.preview_label = tk.Label(
            self.preview_frame,
            text="Camera Preview Off\n\nClick Activate Tracking to start",
            font=("Sans", 10),
            bg=BG_INNER,
            fg=TEXT_MUTED,
        )
        self.preview_label.pack(fill="both", expand=True)

        # Mini-mode overlay widgets (hidden in normal mode)
        self.mini_pill = tk.Label(
            self.preview_frame,
            text="INACTIVE",
            font=("Sans", 8, "bold"),
            bg=BG_DARK,
            fg=TEXT_MUTED,
            padx=7,
            pady=2,
        )
        self.expand_btn = tk.Button(
            self.preview_frame,
            text="⤢",
            font=("Sans", 10, "bold"),
            bg=BG_DARK,
            fg=TEXT_LIGHT,
            activebackground=BTN_INACTIVE,
            activeforeground=TEXT_LIGHT,
            bd=0,
            padx=5,
            pady=1,
            cursor="hand2",
            command=lambda: self.set_mini_mode(False),
        )

        # Status card
        self.status_card = tk.Frame(page, bg=BG_DARK, padx=10, pady=8)
        self.status_card.pack(fill="x", pady=(0, 10))

        self.tracker_row = tk.Frame(self.status_card, bg=BG_DARK)
        self.tracker_row.pack(fill="x", pady=1)
        tk.Label(
            self.tracker_row, text="Tracker: ", font=("Sans", 9), bg=BG_DARK, fg=TEXT_LIGHT
        ).pack(side="left")
        self.state_badge = tk.Label(
            self.tracker_row, text="INACTIVE", font=("Sans", 9, "bold"), bg=BG_DARK, fg=TEXT_MUTED
        )
        self.state_badge.pack(side="left")

        self.angle_label = tk.Label(
            self.status_card,
            text="Pose: Pitch: --° | Yaw: --°",
            font=("Sans", 9),
            bg=BG_DARK,
            fg=TEXT_LIGHT,
            anchor="w",
        )
        self.angle_label.pack(fill="x", pady=1)

        self.media_label = tk.Label(
            self.status_card,
            text="Player: --",
            font=("Sans", 9),
            bg=BG_DARK,
            fg=TEXT_LIGHT,
            anchor="w",
        )
        self.media_label.pack(fill="x", pady=1)

        # Bottom action buttons
        self.tracker_btn_row = tk.Frame(page, bg=BG_CARD)
        self.tracker_btn_row.pack(fill="x")

        self.toggle_btn = tk.Button(
            self.tracker_btn_row,
            text="Activate Tracking",
            font=("Sans", 10, "bold"),
            bg=BTN_INACTIVE,
            fg=TEXT_LIGHT,
            activebackground=TAB_ACTIVE,
            activeforeground=BG_INNER,
            bd=0,
            pady=8,
            cursor="hand2",
            command=self._on_toggle_click,
        )
        self.toggle_btn.pack(side="left", fill="x", expand=True, padx=(0, 6))

        self.mini_btn = tk.Button(
            self.tracker_btn_row,
            text="Mini View",
            font=("Sans", 10, "bold"),
            bg=TAB_ACTIVE,
            fg=BG_INNER,
            activebackground=TEXT_LIGHT,
            activeforeground=BG_INNER,
            bd=0,
            padx=12,
            pady=8,
            cursor="hand2",
            command=lambda: self.set_mini_mode(True),
        )
        self.mini_btn.pack(side="right")

        return page

    def _build_settings_page(self, parent):
        page = tk.Frame(parent, bg=BG_CARD)

        self._add_slider(page, "Max Pitch (Up/Down)", self.max_pitch_var, 10, 35, 1, "°")
        self._add_slider(page, "Max Yaw (Left/Right)", self.max_yaw_var, 15, 45, 1, "°")
        self._add_slider(page, "Rewind on Pause", self.rewind_sec_var, 0, 5, 1, "s", prefix="-")
        self._add_slider(page, "Look-Away Delay", self.away_delay_var, 0.5, 3.0, 0.1, "s")

        toggles_card = tk.Frame(page, bg=BG_DARK, padx=10, pady=6)
        toggles_card.pack(fill="x", pady=(2, 8))

        for label, var in [
            ("Auto-Resume on Look Back", self.auto_resume_var),
            ("Show Camera Preview", self.show_preview_var),
            ("Always on Top", self.always_on_top_var),
        ]:
            tk.Checkbutton(
                toggles_card,
                text=label,
                variable=var,
                bg=BG_DARK,
                fg=TEXT_LIGHT,
                selectcolor=BG_MAIN,
                activebackground=BG_DARK,
                activeforeground=TEXT_LIGHT,
                font=("Sans", 9),
                anchor="w",
                highlightthickness=0,
                bd=0,
            ).pack(fill="x", pady=1)

        btn_row = tk.Frame(page, bg=BG_CARD)
        btn_row.pack(fill="x", pady=(4, 0))

        tk.Button(
            btn_row,
            text="Defaults",
            font=("Sans", 10, "bold"),
            bg=ACCENT_ORANGE,
            fg=TEXT_LIGHT,
            activebackground="#E64A19",
            activeforeground=TEXT_LIGHT,
            bd=0,
            pady=8,
            cursor="hand2",
            command=self._reset_defaults,
        ).pack(side="left", fill="x", expand=True, padx=(0, 6))

        self.save_btn = tk.Button(
            btn_row,
            text="Save Changes",
            font=("Sans", 10, "bold"),
            bg=TAB_ACTIVE,
            fg=BG_INNER,
            activebackground=TEXT_LIGHT,
            activeforeground=BG_INNER,
            bd=0,
            pady=8,
            cursor="hand2",
            command=self._save_changes,
        )
        self.save_btn.pack(side="right", fill="x", expand=True)

        return page

    def _add_slider(self, parent, title, variable, from_, to, resolution, unit, prefix=""):
        card = tk.Frame(parent, bg=BG_DARK, padx=10, pady=6)
        card.pack(fill="x", pady=(0, 6))

        top = tk.Frame(card, bg=BG_DARK)
        top.pack(fill="x")

        tk.Label(top, text=title, font=("Sans", 9), bg=BG_DARK, fg=TEXT_LIGHT).pack(side="left")
        val_lbl = tk.Label(top, text="", font=("Sans", 9, "bold"), bg=BG_DARK, fg=TEXT_LIGHT)
        val_lbl.pack(side="right")

        def update_val(*_):
            v = variable.get()
            formatted = f"{v:.1f}" if isinstance(resolution, float) else f"{int(v)}"
            val_lbl.configure(text=f"{prefix}{formatted}{unit}")

        variable.trace_add("write", update_val)
        update_val()

        tk.Scale(
            card,
            variable=variable,
            from_=from_,
            to=to,
            resolution=resolution,
            orient="horizontal",
            showvalue=False,
            bg=BG_DARK,
            fg=TEXT_LIGHT,
            troughcolor=BTN_INACTIVE,
            activebackground=ACCENT_GREEN,
            highlightthickness=0,
            bd=0,
            sliderlength=16,
        ).pack(fill="x")

    def show_page(self, key: str):
        for name, frame in self.pages.items():
            if name == key:
                frame.pack(fill="both", expand=True)
                self.tab_buttons[name].configure(bg=TAB_ACTIVE, fg=BG_INNER)
            else:
                frame.pack_forget()
                self.tab_buttons[name].configure(bg=TAB_BG, fg=TEXT_MUTED)

    def set_mini_mode(self, enabled: bool):
        self.mini_mode = enabled
        if enabled:
            self.show_page("tracker")
            self.header.pack_forget()
            self.status_card.pack_forget()
            self.tracker_btn_row.pack_forget()
            self.card.pack_configure(padx=0, pady=0)
            self.card.configure(padx=0, pady=0)
            self.preview_frame.pack_configure(pady=0)
            self.mini_pill.place(relx=0.04, rely=0.94, anchor="sw")
            self.expand_btn.place(relx=0.96, rely=0.94, anchor="se")
            self.root.geometry(self.MINI_GEOMETRY)
        else:
            self.mini_pill.place_forget()
            self.expand_btn.place_forget()
            self.card.pack_configure(padx=10, pady=10)
            self.card.configure(padx=12, pady=12)
            self.page_container.pack_forget()
            self.header.pack(fill="x", pady=(0, 10))
            self.page_container.pack(fill="both", expand=True)
            self.preview_frame.pack_configure(pady=(0, 10))
            self.status_card.pack(fill="x", pady=(0, 10))
            self.tracker_btn_row.pack(fill="x")
            self.root.geometry(self.NORMAL_GEOMETRY)
        self._apply_topmost()

    def _reset_defaults(self):
        self.away_delay_var.set(DEFAULTS["away_delay"])
        self.rewind_sec_var.set(DEFAULTS["rewind_sec"])
        self.max_pitch_var.set(DEFAULTS["max_pitch"])
        self.max_yaw_var.set(DEFAULTS["max_yaw"])
        self.auto_resume_var.set(DEFAULTS["auto_resume"])
        self.show_preview_var.set(DEFAULTS["show_preview"])
        self.always_on_top_var.set(DEFAULTS["always_on_top"])

    def _save_changes(self):
        save_config(self._get_live_settings())
        self.save_btn.configure(text="Saved!")
        self.root.after(1200, lambda: self.save_btn.configure(text="Save Changes"))

    def _on_toggle_click(self):
        if self.tracking_active:
            self.stop_tracking()
        else:
            self.start_tracking()

    def start_tracking(self):
        if self.tracking_active:
            return
        self.tracking_active = True
        self.stop_event.clear()
        self.toggle_btn.configure(text="Deactivate Tracking", bg=TEXT_LIGHT, fg=BG_INNER)
        self.worker_thread = threading.Thread(target=self._tracking_loop, daemon=True)
        self.worker_thread.start()

    def stop_tracking(self):
        self.tracking_active = False
        self.stop_event.set()
        self.toggle_btn.configure(text="Activate Tracking", bg=BTN_INACTIVE, fg=TEXT_LIGHT)
        self._update_status("INACTIVE", TEXT_MUTED, BORDER_IDLE, "--", "--", "--")
        self.preview_label.configure(
            image="", text="Camera Preview Off\n\nClick Activate Tracking to start"
        )
        self.preview_photo = None

    def _tracking_loop(self):
        try:
            tracker = FaceTracker()
        except FileNotFoundError:
            self.root.after(
                0,
                lambda: self._update_status(
                    "MISSING MODEL", ACCENT_ORANGE, ACCENT_ORANGE, "--", "--", "No model"
                ),
            )
            return
        except RuntimeError:
            self.root.after(
                0,
                lambda: self._update_status(
                    "CAMERA ERROR", ACCENT_ORANGE, ACCENT_ORANGE, "--", "--", "No cam"
                ),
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

                if rgb_frame is not None and landmarks:
                    rgb_frame = FaceTracker.draw_landmarks(
                        rgb_frame, landmarks, HEX_TO_RGB[badge_color]
                    )

                self.root.after(
                    0,
                    self._update_ui_frame,
                    badge_text,
                    badge_color,
                    f"{pitch:.0f}",
                    f"{yaw:.0f}",
                    player_status,
                    rgb_frame,
                )
                time.sleep(0.03)
        finally:
            tracker.close()

    def _update_status(self, badge_text, badge_color, border_color, pitch_str, yaw_str, player_str):
        self.state_badge.configure(text=badge_text, fg=badge_color)
        self.mini_pill.configure(text=badge_text, fg=badge_color)
        self.preview_frame.configure(
            highlightbackground=border_color, highlightcolor=border_color
        )
        self.angle_label.configure(text=f"Pose: Pitch: {pitch_str}° | Yaw: {yaw_str}°")
        self.media_label.configure(text=f"Player: {player_str}")

    def _update_ui_frame(
        self, badge_text, badge_color, pitch_str, yaw_str, player_str, rgb_frame
    ):
        if not self.tracking_active:
            return

        self._update_status(
            badge_text, badge_color, badge_color, pitch_str, yaw_str, player_str
        )

        if rgb_frame is None:
            self.preview_label.configure(image="", text="Camera Preview Hidden")
            self.preview_photo = None
            return

        w = max(self.preview_label.winfo_width(), 160)
        h = max(self.preview_label.winfo_height(), 120)
        img = Image.fromarray(rgb_frame)
        img.thumbnail((max(w - 4, 80), max(h - 4, 60)))
        photo = ImageTk.PhotoImage(image=img)
        self.preview_photo = photo
        self.preview_label.configure(image=photo, text="")

    def _on_close(self):
        self.stop_event.set()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = LookAwayApp(root)
    root.mainloop()
