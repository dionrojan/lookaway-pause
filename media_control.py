"""Cross-platform media playback control (Linux MPRIS2 via playerctl)."""

import subprocess


def _run_playerctl(*args: str) -> str:
    """Run a playerctl command and return stripped stdout."""
    try:
        result = subprocess.run(
            ["playerctl", *args],
            capture_output=True,
            text=True,
            timeout=1.0,
        )
        return result.stdout.strip()
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return ""


def get_status() -> str:
    """Return current player status ('Playing', 'Paused', or 'None')."""
    return _run_playerctl("status") or "None"


def play() -> None:
    """Resume active media playback."""
    _run_playerctl("play")


def pause() -> None:
    """Pause active media playback."""
    _run_playerctl("pause")


def rewind(seconds: int) -> None:
    """Rewind active media playback by the given number of seconds."""
    if seconds > 0:
        _run_playerctl("position", f"{seconds}-")
