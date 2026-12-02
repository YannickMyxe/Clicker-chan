"""Windows global hotkeys for Clicker-Chan."""

from __future__ import annotations

import ctypes
import os
from ctypes import wintypes

from PySide6.QtCore import QThread, Signal


WM_HOTKEY = 0x0312
PM_NOREMOVE = 0x0000
PM_REMOVE = 0x0001

MOD_CONTROL = 0x0002
MOD_NOREPEAT = 0x4000

HOTKEY_START_STOP = 1
HOTKEY_SWITCH_MODE = 2
HOTKEY_EXIT = 3


if os.name == "nt":
    _user32 = ctypes.WinDLL("user32", use_last_error=True)

    _user32.RegisterHotKey.argtypes = [
        wintypes.HWND,
        ctypes.c_int,
        wintypes.UINT,
        wintypes.UINT,
    ]
    _user32.RegisterHotKey.restype = wintypes.BOOL

    _user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
    _user32.UnregisterHotKey.restype = wintypes.BOOL

    _user32.PeekMessageW.argtypes = [
        ctypes.POINTER(wintypes.MSG),
        wintypes.HWND,
        wintypes.UINT,
        wintypes.UINT,
        wintypes.UINT,
    ]
    _user32.PeekMessageW.restype = wintypes.BOOL
else:
    _user32 = None


class GlobalHotkeys(QThread):
    """Register Ctrl+O, Ctrl+M and Ctrl+P on a dedicated Windows thread."""

    start_stop = Signal()
    switch_mode = Signal()
    exit_requested = Signal()
    ready = Signal()
    error = Signal(str)

    def run(self) -> None:
        if _user32 is None:
            self.error.emit("Global hotkeys are currently supported on Windows only.")
            return

        registrations = (
            (HOTKEY_START_STOP, ord("O")),
            (HOTKEY_SWITCH_MODE, ord("M")),
            (HOTKEY_EXIT, ord("P")),
        )
        registered_ids: list[int] = []

        try:
            # Creating the thread's message queue before RegisterHotKey is
            # important because these hotkeys post WM_HOTKEY to this thread.
            message = wintypes.MSG()
            _user32.PeekMessageW(
                ctypes.byref(message), None, 0, 0, PM_NOREMOVE
            )

            for hotkey_id, virtual_key in registrations:
                success = _user32.RegisterHotKey(
                    None,
                    hotkey_id,
                    MOD_CONTROL | MOD_NOREPEAT,
                    virtual_key,
                )

                if not success:
                    error_code = ctypes.get_last_error()
                    raise OSError(
                        error_code,
                        f"Could not register Ctrl+{chr(virtual_key)}. "
                        "Another application may already use this shortcut.",
                    )

                registered_ids.append(hotkey_id)

            self.ready.emit()

            while not self.isInterruptionRequested():
                message = wintypes.MSG()

                while _user32.PeekMessageW(
                    ctypes.byref(message),
                    None,
                    WM_HOTKEY,
                    WM_HOTKEY,
                    PM_REMOVE,
                ):
                    hotkey_id = int(message.wParam)

                    if hotkey_id == HOTKEY_START_STOP:
                        self.start_stop.emit()
                    elif hotkey_id == HOTKEY_SWITCH_MODE:
                        self.switch_mode.emit()
                    elif hotkey_id == HOTKEY_EXIT:
                        self.exit_requested.emit()

                self.msleep(15)

        except OSError as exc:
            self.error.emit(str(exc))

        finally:
            for hotkey_id in registered_ids:
                _user32.UnregisterHotKey(None, hotkey_id)
