"""Threaded mouse automation engine used by the Clicker-Chan UI."""

from __future__ import annotations

import ctypes
import os
import threading
from ctypes import wintypes

# ==============================
# WINDOWS FOREGROUND DETECTION
# ==============================

if os.name == "nt":
    user32 = ctypes.WinDLL("user32", use_last_error=True)

    user32.GetForegroundWindow.restype = wintypes.HWND

    user32.GetWindowThreadProcessId.argtypes = [
        wintypes.HWND,
        ctypes.POINTER(wintypes.DWORD),
    ]
    user32.GetWindowThreadProcessId.restype = wintypes.DWORD

else:
    user32 = None


def is_clicker_foreground() -> bool:
    """Check whether any Clicker-Chan window is currently foreground."""

    if user32 is None:
        return False

    hwnd = user32.GetForegroundWindow()

    if not hwnd:
        return False

    foreground_pid = wintypes.DWORD()

    user32.GetWindowThreadProcessId(
        hwnd,
        ctypes.byref(foreground_pid),
    )

    return foreground_pid.value == os.getpid()


class AutoClicker(threading.Thread):
    """Run repeated clicks or hold the left mouse button in a worker thread.

    The condition variable makes start/stop, mode changes, and interval changes
    interruptible. The GUI thread never performs mouse actions directly.
    """

    def __init__(self, interval_ms: int = 10, mode: str = "click") -> None:
        super().__init__(name="clicker-engine", daemon=True)

        if mode not in {"click", "hold"}:
            raise ValueError("mode must be 'click' or 'hold'")

        self._condition = threading.Condition()
        self._running = False
        self._shutdown = False
        self._mode = mode
        self._interval_ms = self._validate_interval(interval_ms)
        self._last_error: str | None = None

    @staticmethod
    def _validate_interval(interval_ms: int) -> int:
        value = int(interval_ms)
        if not 1 <= value <= 1000:
            raise ValueError("interval_ms must be between 1 and 1000")
        return value

    def toggle(self) -> bool:
        """Toggle clicking and return the new running state."""
        with self._condition:
            if self._shutdown:
                return False

            self._running = not self._running
            if self._running:
                self._last_error = None

            self._condition.notify_all()
            return self._running

    def set_running(self, running: bool) -> None:
        with self._condition:
            if self._shutdown:
                return

            self._running = bool(running)
            if self._running:
                self._last_error = None

            self._condition.notify_all()

    def set_mode(self, mode: str) -> None:
        if mode not in {"click", "hold"}:
            raise ValueError("mode must be 'click' or 'hold'")

        with self._condition:
            if self._shutdown:
                return

            self._mode = mode
            self._condition.notify_all()

    def set_interval(self, interval_ms: int) -> None:
        value = self._validate_interval(interval_ms)

        with self._condition:
            if self._shutdown:
                return

            self._interval_ms = value
            self._condition.notify_all()

    def snapshot(self) -> dict[str, object]:
        """Return a consistent state snapshot."""

        with self._condition:
            return {
                "running": self._running,
                "mode": self._mode,
                "interval_ms": self._interval_ms,
                "shutdown": self._shutdown,
                "last_error": self._last_error,
                "paused": (self._running and is_clicker_foreground()),
            }

    def stop(self) -> None:
        """Request shutdown; the worker releases the mouse before exiting."""
        with self._condition:
            self._running = False
            self._shutdown = True
            self._condition.notify_all()


    def run(self) -> None:
        mouse_down = False

        try:
            # Import after QApplication has initialized.
            import pyautogui

            pyautogui.PAUSE = 0
            pyautogui.FAILSAFE = True

            while True:
                with self._condition:
                    if self._shutdown:
                        break

                    running = self._running
                    mode = self._mode
                    interval_ms = self._interval_ms

                # Pause whenever Clicker-Chan is the foreground application.
                app_focused = running and is_clicker_foreground()

                if not running or app_focused:
                    # Never leave the mouse button held while paused.
                    if mouse_down:
                        pyautogui.mouseUp()
                        mouse_down = False

                    with self._condition:
                        if self._shutdown:
                            break

                        if not self._running:
                            self._condition.wait()
                        else:
                            # Check foreground status again in 50 ms.
                            self._condition.wait(timeout=0.05)

                    continue

                if mode == "click":
                    if mouse_down:
                        pyautogui.mouseUp()
                        mouse_down = False

                    # Double-check immediately before injecting a click.
                    if is_clicker_foreground():
                        continue

                    pyautogui.click()

                    with self._condition:
                        if not self._shutdown and self._running and self._mode == "click":
                            self._condition.wait(timeout=interval_ms / 1000)

                elif mode == "hold":
                    if not mouse_down:
                        if is_clicker_foreground():
                            continue

                        pyautogui.mouseDown()
                        mouse_down = True

                    with self._condition:
                        if not self._shutdown and self._running and self._mode == "hold":
                            self._condition.wait(timeout=0.05)

        except Exception as exc:
            with self._condition:
                self._running = False
                self._shutdown = True
                self._last_error = f"{type(exc).__name__}: {exc}"
                self._condition.notify_all()

        finally:
            if mouse_down:
                try:
                    pyautogui.mouseUp()
                except Exception:
                    pass
