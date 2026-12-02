"""Cross-platform media playback control (Linux playerctl + Windows WinRT)."""

import asyncio
import platform
import subprocess

OS_NAME = platform.system()  # "Linux", "Windows", or "Darwin"


# ======================================================================
# Linux Backend (playerctl / MPRIS2)
# ======================================================================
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


# ======================================================================
# Windows Backend (WinRT GlobalSystemMediaTransportControls)
# ======================================================================
def _run_win(coro, default=None):
    """Run an async WinRT coroutine from synchronous code safely."""
    try:
        return asyncio.run(coro)
    except Exception:
        return default


async def _win_get_session():
    from winsdk.windows.media.control import (
        GlobalSystemMediaTransportControlsSessionManager as MediaManager,
    )

    manager = await MediaManager.request_async()
    return manager.get_current_session()


async def _win_status() -> str:
    from winsdk.windows.media.control import (
        GlobalSystemMediaTransportControlsSessionPlaybackStatus as PlaybackStatus,
    )

    session = await _win_get_session()
    if session is None:
        return "None"

    info = session.get_playback_info()
    if info.playback_status == PlaybackStatus.PLAYING:
        return "Playing"
    if info.playback_status == PlaybackStatus.PAUSED:
        return "Paused"
    return "None"


async def _win_play() -> None:
    session = await _win_get_session()
    if session is not None:
        await session.try_play_async()


async def _win_pause() -> None:
    session = await _win_get_session()
    if session is not None:
        await session.try_pause_async()


async def _win_rewind(seconds: int) -> None:
    session = await _win_get_session()
    if session is None:
        return

    timeline = session.get_timeline_properties()
    current_sec = timeline.position.total_seconds()
    target_sec = max(0.0, current_sec - seconds)

    # WinRT expects position in 100-nanosecond units (10,000,000 ticks = 1 second)
    target_ticks = int(target_sec * 10_000_000)
    await session.try_change_playback_position_async(target_ticks)


# ======================================================================
# Public Cross-Platform API
# ======================================================================
def get_status() -> str:
    """Return current player status ('Playing', 'Paused', or 'None')."""
    if OS_NAME == "Linux":
        return _run_playerctl("status") or "None"
    if OS_NAME == "Windows":
        return _run_win(_win_status(), default="None")
    return "None"


def play() -> None:
    """Resume active media playback."""
    if OS_NAME == "Linux":
        _run_playerctl("play")
    elif OS_NAME == "Windows":
        _run_win(_win_play())


def pause() -> None:
    """Pause active media playback."""
    if OS_NAME == "Linux":
        _run_playerctl("pause")
    elif OS_NAME == "Windows":
        _run_win(_win_pause())


def rewind(seconds: int) -> None:
    """Rewind active media playback by the given number of seconds."""
    if seconds <= 0:
        return
    if OS_NAME == "Linux":
        _run_playerctl("position", f"{seconds}-")
    elif OS_NAME == "Windows":
        _run_win(_win_rewind(seconds))
