"""LookAway Pause — Dark Theme Desktop UI."""

import threading
import time
import tkinter as tk

from PIL import Image, ImageTk

import media_control
from tracker import FaceTracker

# --- Color Hunt Palette ---
BG_DARK = "#242A31"       # Outer / sidebar background
BG_MAIN = "#303841"       # Main surface
BG_CARD = "#3A434E"       # Elevated card surface
BG_INNER = "#2B323B"      # Nested panel
TEXT_LIGHT = "#EFE8DD"    # Primary warm-cream text
TEXT_MUTED = "#A8B2BD"    # Secondary muted text
ACCENT_TEAL = "#76ABAE"   # Active / watching accent
ACCENT_ORANGE = "#FF5722" # Away / paused accent

DEFAULTS = {
    "away_delay": 1.0,
    "rewind_sec": 2,
    "max_pitch": 15.0,
    "max_yaw": 25.0,
}


class ToggleSwitch(tk.Canvas):
    """Custom pill-shaped toggle switch."""

    def __init__(self, parent, initial=False, on_change=None, **kwargs):
        super().__init__(
            parent,
            width=74,
            height=34,
            bg=BG_CARD,
            highlightthickness=0,
            cursor="hand2",
            **kwargs,
        )
        self.state = initial
        self.on_change = on_change
        self.bind("<Button-1>", self._toggle)
        self._draw()

    def _toggle(self, _event=None):
        self.state = not self.state
        self._draw()
        if self.on_change:
            self.on_change(self.state)

    def _draw(self):
        self.delete("all")
        track_color = ACCENT_TEAL if self.state else "#4A5460"
        knob_color = TEXT_LIGHT if self.state else ACCENT_ORANGE

        self.create_oval(2, 2, 32, 32, fill=track_color, outline="")
        self.create_oval(42, 2, 72, 32, fill=track_color, outline="")
        self.create_rectangle(17, 2, 57, 32, fill=track_color, outline="")

        if self.state:
            self.create_oval(44, 5, 69, 30, fill=knob_color, outline="")
        else:
            self.create_oval(5, 5, 30, 30, fill=knob_color, outline="")


class LookAwayApp:
    """Main Tkinter application for LookAway Pause."""

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("LookAway Pause")
        self.root.geometry("860x540")
        self.root.minsize(780, 480)
        self.root.configure(bg=BG_DARK)

        self.tracking_active = False
        self.stop_event = threading.Event()
        self.worker_thread = None
        self.preview_photo = None

        self.auto_resume_var = tk.BooleanVar(value=True)
        self.show_preview_var = tk.BooleanVar(value=True)
        self.away_delay_var = tk.DoubleVar(value=DEFAULTS["away_delay"])
        self.rewind_sec_var = tk.IntVar(value=DEFAULTS["rewind_sec"])
        self.max_pitch_var = tk.DoubleVar(value=DEFAULTS["max_pitch"])
        self.max_yaw_var = tk.DoubleVar(value=DEFAULTS["max_yaw"])

        self._build_layout()
        self.show_page("home")
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_layout(self):
        self.sidebar = tk.Frame(self.root, bg=BG_DARK, width=72)
        self.sidebar.pack(side="left", fill="y", padx=(10, 0), pady=10)
        self.sidebar.pack_propagate(False)

        self.nav_buttons = {}
        for key, icon in [("home", "⌂"), ("settings", "⚙")]:
            btn = tk.Button(
                self.sidebar,
                text=icon,
                font=("Sans", 20),
                bg=BG_CARD,
                fg=TEXT_LIGHT,
                activebackground=ACCENT_TEAL,
                activeforeground=BG_DARK,
                bd=0,
                relief="flat",
                cursor="hand2",
                command=lambda k=key: self.show_page(k),
            )
            btn.pack(fill="x", padx=8, pady=(8, 4), ipady=6)
            self.nav_buttons[key] = btn

        self.content = tk.Frame(self.root, bg=BG_MAIN)
        self.content.pack(side="right", fill="both", expand=True, padx=10, pady=10)

        self.pages = {
            "home": self._build_home_page(self.content),
            "settings": self._build_settings_page(self.content),
        }

    def _build_home_page(self, parent):
        page = tk.Frame(parent, bg=BG_MAIN)
        page.columnconfigure(0, weight=1, minsize=250)
        page.columnconfigure(1, weight=2, minsize=420)
        page.rowconfigure(0, weight=1)

        status_card = tk.Frame(page, bg=BG_CARD, padx=16, pady=16)
        status_card.grid(row=0, column=0, sticky="nsew", padx=(16, 10), pady=16)

        tk.Label(
            status_card,
            text="STATUS",
            font=("Sans", 16, "bold"),
            bg=BG_CARD,
            fg=TEXT_LIGHT,
            anchor="w",
        ).pack(fill="x", pady=(0, 12))

        inner = tk.Frame(status_card, bg=BG_INNER, padx=14, pady=14)
        inner.pack(fill="both", expand=True)

        self.state_badge = tk.Label(
            inner,
            text="● INACTIVE",
            font=("Sans", 13, "bold"),
            bg=BG_INNER,
            fg=TEXT_MUTED,
            anchor="w",
        )
        self.state_badge.pack(fill="x", pady=(0, 10))

        self.angle_label = tk.Label(
            inner,
            text="Pitch: --°   Yaw: --°",
            font=("Monospace", 10),
            bg=BG_INNER,
            fg=TEXT_LIGHT,
            anchor="w",
        )
        self.angle_label.pack(fill="x", pady=(0, 6))

        self.media_label = tk.Label(
            inner,
            text="Player: --",
            font=("Sans", 10),
            bg=BG_INNER,
            fg=TEXT_MUTED,
            anchor="w",
        )
        self.media_label.pack(fill="x", pady=(0, 18))

        tk.Checkbutton(
            inner,
            text="Auto-Resume",
            variable=self.auto_resume_var,
            bg=BG_INNER,
            fg=TEXT_LIGHT,
            selectcolor=BG_DARK,
            activebackground=BG_INNER,
            activeforeground=TEXT_LIGHT,
            font=("Sans", 10),
            anchor="w",
        ).pack(fill="x", pady=4)

        tk.Checkbutton(
            inner,
            text="Show Camera Preview",
            variable=self.show_preview_var,
            bg=BG_INNER,
            fg=TEXT_LIGHT,
            selectcolor=BG_DARK,
            activebackground=BG_INNER,
            activeforeground=TEXT_LIGHT,
            font=("Sans", 10),
            anchor="w",
        ).pack(fill="x", pady=4)

        right_col = tk.Frame(page, bg=BG_MAIN)
        right_col.grid(row=0, column=1, sticky="nsew", padx=(6, 16), pady=16)
        right_col.rowconfigure(0, weight=1)
        right_col.columnconfigure(0, weight=1)

        preview_frame = tk.Frame(right_col, bg=BG_INNER, bd=2, relief="flat")
        preview_frame.grid(row=0, column=0, sticky="nsew", pady=(0, 14))
        preview_frame.pack_propagate(False)

        self.preview_label = tk.Label(
            preview_frame,
            text="Camera Preview Off\n\nToggle ACTIVATE below to start",
            font=("Sans", 11),
            bg=BG_INNER,
            fg=TEXT_MUTED,
        )
        self.preview_label.pack(fill="both", expand=True)

        activate_bar = tk.Frame(right_col, bg=BG_CARD, padx=20, pady=12)
        activate_bar.grid(row=1, column=0, sticky="ew")

        tk.Label(
            activate_bar,
            text="ACTIVATE",
            font=("Sans", 15, "bold"),
            bg=BG_CARD,
            fg=TEXT_LIGHT,
        ).pack(side="left")

        self.activate_toggle = ToggleSwitch(
            activate_bar, initial=False, on_change=self._on_activate_toggle
        )
        self.activate_toggle.pack(side="right")

        return page

    def _build_settings_page(self, parent):
        page = tk.Frame(parent, bg=BG_MAIN, padx=24, pady=20)

        tk.Label(
            page,
            text="SETTINGS & CALIBRATION",
            font=("Sans", 16, "bold"),
            bg=BG_MAIN,
            fg=TEXT_LIGHT,
            anchor="w",
        ).pack(fill="x", pady=(0, 14))

        sliders_card = tk.Frame(page, bg=BG_CARD, padx=20, pady=16)
        sliders_card.pack(fill="both", expand=True)

        self._add_slider(
            sliders_card, "Look-Away Delay (seconds)", self.away_delay_var, 0.5, 3.0, 0.1
        )
        self._add_slider(
            sliders_card, "Rewind on Pause (seconds)", self.rewind_sec_var, 0, 5, 1
        )
        self._add_slider(
            sliders_card, "Max Pitch Tilt (degrees)", self.max_pitch_var, 10, 35, 1
        )
        self._add_slider(
            sliders_card, "Max Yaw Turn (degrees)", self.max_yaw_var, 15, 45, 1
        )

        tk.Button(
            page,
            text="Reset to Defaults",
            font=("Sans", 10, "bold"),
            bg=ACCENT_ORANGE,
            fg=TEXT_LIGHT,
            activebackground="#E64A19",
            activeforeground=TEXT_LIGHT,
            bd=0,
            padx=16,
            pady=8,
            cursor="hand2",
            command=self._reset_defaults,
        ).pack(anchor="e", pady=(14, 0))

        return page

    def _add_slider(self, parent, title, variable, from_, to, resolution):
        row = tk.Frame(parent, bg=BG_CARD)
        row.pack(fill="x", pady=8)

        tk.Label(
            row,
            text=title,
            font=("Sans", 10, "bold"),
            bg=BG_CARD,
            fg=TEXT_LIGHT,
            anchor="w",
        ).pack(fill="x")

        tk.Scale(
            row,
            variable=variable,
            from_=from_,
            to=to,
            resolution=resolution,
            orient="horizontal",
            bg=BG_CARD,
            fg=TEXT_LIGHT,
            troughcolor=BG_INNER,
            activebackground=ACCENT_TEAL,
            highlightthickness=0,
            bd=0,
        ).pack(fill="x")

    def show_page(self, key: str):
        for name, frame in self.pages.items():
            if name == key:
                frame.pack(fill="both", expand=True)
                self.nav_buttons[name].configure(bg=ACCENT_TEAL, fg=BG_DARK)
            else:
                frame.pack_forget()
                self.nav_buttons[name].configure(bg=BG_CARD, fg=TEXT_LIGHT)

    def _reset_defaults(self):
        self.away_delay_var.set(DEFAULTS["away_delay"])
        self.rewind_sec_var.set(DEFAULTS["rewind_sec"])
        self.max_pitch_var.set(DEFAULTS["max_pitch"])
        self.max_yaw_var.set(DEFAULTS["max_yaw"])

    def _on_activate_toggle(self, is_on: bool):
        if is_on:
            self.start_tracking()
        else:
            self.stop_tracking()

    def start_tracking(self):
        if self.tracking_active:
            return
        self.tracking_active = True
        self.stop_event.clear()
        self.worker_thread = threading.Thread(target=self._tracking_loop, daemon=True)
        self.worker_thread.start()

    def stop_tracking(self):
        self.tracking_active = False
        self.stop_event.set()
        self._update_status("● INACTIVE", TEXT_MUTED, "--", "--", "--")
        self.preview_label.configure(
            image="", text="Camera Preview Off\n\nToggle ACTIVATE below to start"
        )
        self.preview_photo = None

    def _tracking_loop(self):
        try:
            tracker = FaceTracker()
        except FileNotFoundError:
            self.root.after(
                0,
                lambda: self._update_status(
                    "● MISSING MODEL", ACCENT_ORANGE, "--", "--", "No model"
                ),
            )
            return
        except RuntimeError:
            self.root.after(
                0,
                lambda: self._update_status(
                    "● CAMERA ERROR", ACCENT_ORANGE, "--", "--", "No cam"
                ),
            )
            return

        away_start = None
        auto_paused = False

        try:
            while not self.stop_event.is_set():
                reading = tracker.read_gaze(
                    self.max_pitch_var.get(), self.max_yaw_var.get()
                )
                if reading is None:
                    break

                looking, pitch, yaw, rgb_frame = reading
                away_delay = self.away_delay_var.get()
                rewind_sec = self.rewind_sec_var.get()
                player_status = media_control.get_status()

                if looking:
                    away_start = None
                    if auto_paused:
                        if self.auto_resume_var.get():
                            media_control.play()
                        auto_paused = False
                    badge_text, badge_color = "● WATCHING", ACCENT_TEAL
                else:
                    if away_start is None:
                        away_start = time.monotonic()
                        badge_text, badge_color = "● AWAY...", "#E6B800"
                    elif not auto_paused and (time.monotonic() - away_start >= away_delay):
                        if player_status == "Playing":
                            media_control.pause()
                            media_control.rewind(rewind_sec)
                            auto_paused = True
                        badge_text, badge_color = "● AUTO-PAUSED", ACCENT_ORANGE
                    elif auto_paused:
                        badge_text, badge_color = "● AUTO-PAUSED", ACCENT_ORANGE
                    else:
                        badge_text, badge_color = "● AWAY...", "#E6B800"

                self.root.after(
                    0,
                    self._update_ui_frame,
                    badge_text,
                    badge_color,
                    f"{pitch:.0f}",
                    f"{yaw:.0f}",
                    player_status,
                    rgb_frame if self.show_preview_var.get() else None,
                )
                time.sleep(0.03)
        finally:
            tracker.close()

    def _update_status(self, badge_text, badge_color, pitch_str, yaw_str, player_str):
        self.state_badge.configure(text=badge_text, fg=badge_color)
        self.angle_label.configure(text=f"Pitch: {pitch_str}°   Yaw: {yaw_str}°")
        self.media_label.configure(text=f"Player: {player_str}")

    def _update_ui_frame(
        self, badge_text, badge_color, pitch_str, yaw_str, player_str, rgb_frame
    ):
        if not self.tracking_active:
            return

        self._update_status(badge_text, badge_color, pitch_str, yaw_str, player_str)

        if rgb_frame is None:
            self.preview_label.configure(image="", text="Camera Preview Hidden")
            self.preview_photo = None
            return

        w = max(self.preview_label.winfo_width(), 320)
        h = max(self.preview_label.winfo_height(), 240)
        img = Image.fromarray(rgb_frame)
        img.thumbnail((w - 8, h - 8))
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
