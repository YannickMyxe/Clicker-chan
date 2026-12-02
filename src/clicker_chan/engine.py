"""Threaded mouse automation engine used by the Clicker-Chan UI."""

from __future__ import annotations

import threading

import pyautogui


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
        """Return a consistent, read-only snapshot for the UI."""
        with self._condition:
            return {
                "running": self._running,
                "mode": self._mode,
                "interval_ms": self._interval_ms,
                "shutdown": self._shutdown,
                "last_error": self._last_error,
            }

    def stop(self) -> None:
        """Request shutdown; the worker releases the mouse before exiting."""
        with self._condition:
            self._running = False
            self._shutdown = True
            self._condition.notify_all()

    def run(self) -> None:
        mouse_down = False

        # Keep PyAutoGUI configuration local to the worker's lifetime.
        pyautogui.PAUSE = 0
        pyautogui.FAILSAFE = True

        try:
            while True:
                with self._condition:
                    if self._shutdown:
                        break

                    if not self._running:
                        mode = None
                        interval_ms = self._interval_ms
                    else:
                        mode = self._mode
                        interval_ms = self._interval_ms

                if mode is None:
                    if mouse_down:
                        pyautogui.mouseUp()
                        mouse_down = False

                    with self._condition:
                        if not self._shutdown and not self._running:
                            self._condition.wait()
                    continue

                if mode == "click":
                    if mouse_down:
                        pyautogui.mouseUp()
                        mouse_down = False

                    pyautogui.click()

                    with self._condition:
                        if (
                            not self._shutdown
                            and self._running
                            and self._mode == "click"
                            and self._interval_ms == interval_ms
                        ):
                            self._condition.wait(timeout=interval_ms / 1000)

                else:  # hold mode
                    if not mouse_down:
                        pyautogui.mouseDown()
                        mouse_down = True

                    with self._condition:
                        if (
                            not self._shutdown
                            and self._running
                            and self._mode == "hold"
                        ):
                            self._condition.wait(timeout=0.05)

        except Exception as exc:
            # Fail safely: stop the engine and report the error to the UI.
            with self._condition:
                self._running = False
                self._shutdown = True
                self._last_error = f"{type(exc).__name__}: {exc}"
                self._condition.notify_all()

        finally:
            if mouse_down:
                try:
                    pyautogui.mouseUp()
                except Exception as exc:
                    with self._condition:
                        if self._last_error is None:
                            self._last_error = (
                                f"Could not release the mouse button: {exc}"
                            )
