
import ctypes
import time
import threading
from ctypes import wintypes

import pyautogui


# ==============================
# CONFIGURATION
# ==============================

pyautogui.PAUSE = 0
pyautogui.FAILSAFE = True

CLICK_DELAY = 0.01

# Windows keyboard constants
WM_HOTKEY = 0x0312
PM_REMOVE = 0x0001

MOD_CONTROL = 0x0002
MOD_NOREPEAT = 0x4000


# ==============================
# WINDOWS API
# ==============================

user32 = ctypes.WinDLL("user32", use_last_error=True)

user32.RegisterHotKey.argtypes = [
    wintypes.HWND,
    ctypes.c_int,
    wintypes.UINT,
    wintypes.UINT,
]
user32.RegisterHotKey.restype = wintypes.BOOL

user32.UnregisterHotKey.argtypes = [
    wintypes.HWND,
    ctypes.c_int,
]
user32.UnregisterHotKey.restype = wintypes.BOOL

user32.PeekMessageW.argtypes = [
    ctypes.POINTER(wintypes.MSG),
    wintypes.HWND,
    wintypes.UINT,
    wintypes.UINT,
    wintypes.UINT,
]
user32.PeekMessageW.restype = wintypes.BOOL

user32.TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]
user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]


# ==============================
# AUTOCLICKER
# ==============================

class AutoClicker(threading.Thread):

    def __init__(self):
        super().__init__(daemon=True)

        self.running = threading.Event()
        self.shutdown = threading.Event()

        self.mode = "click"

    def toggle(self):
        if self.running.is_set():
            self.running.clear()
            print("[INFO] Autoclicker stopped.")
        else:
            self.running.set()
            print(f"[INFO] Autoclicker started ({self.mode} mode).")

    def switch_mode(self):
        if self.running.is_set():
            print("[WARNING] Stop the autoclicker before switching modes.")
            return

        self.mode = "hold" if self.mode == "click" else "click"
        print(f"[INFO] Mode switched to: {self.mode}")

    def stop(self):
        self.running.clear()
        self.shutdown.set()

    def run(self):
        mouse_down = False

        try:
            while not self.shutdown.is_set():

                if not self.running.is_set():

                    if mouse_down:
                        pyautogui.mouseUp()
                        mouse_down = False

                    self.shutdown.wait(0.01)
                    continue

                if self.mode == "click":
                    pyautogui.click()
                    self.shutdown.wait(CLICK_DELAY)

                elif self.mode == "hold":

                    if not mouse_down:
                        pyautogui.mouseDown()
                        mouse_down = True

                    self.shutdown.wait(0.01)

        finally:
            if mouse_down:
                pyautogui.mouseUp()


# ==============================
# HOTKEY REGISTRATION
# ==============================

def register_hotkeys():

    hotkeys = {
        1: ord("O"),  # Start / Stop
        2: ord("M"),  # Switch mode
        3: ord("P"),  # Exit
    }

    registered = []

    for hotkey_id, key in hotkeys.items():

        success = user32.RegisterHotKey(
            None,
            hotkey_id,
            MOD_CONTROL | MOD_NOREPEAT,
            key,
        )

        if not success:
            error = ctypes.get_last_error()

            for registered_id in registered:
                user32.UnregisterHotKey(None, registered_id)

            raise OSError(
                error,
                f"Could not register hotkey ID {hotkey_id}. "
                "It may already be registered by another application."
            )

        registered.append(hotkey_id)

    return registered


# ==============================
# APPLICATION
# ==============================

def main():

    clicker = AutoClicker()
    registered = []

    print()
    print("================================")
    print("       CLICKER-CHAN")
    print("================================")
    print("CTRL + O : Start / Stop")
    print("CTRL + M : Switch Click / Hold")
    print("CTRL + P : Exit")
    print("CTRL + C : Emergency terminal exit")
    print("================================")
    print()

    try:
        clicker.start()

        registered = register_hotkeys()

        exiting = False

        while not exiting:

            msg = wintypes.MSG()

            # Process Windows keyboard messages
            while user32.PeekMessageW(
                ctypes.byref(msg),
                None,
                0,
                0,
                PM_REMOVE,
            ):

                if msg.message == WM_HOTKEY:

                    hotkey_id = msg.wParam

                    if hotkey_id == 1:
                        clicker.toggle()

                    elif hotkey_id == 2:
                        clicker.switch_mode()

                    elif hotkey_id == 3:
                        print("[INFO] Exit requested...")
                        clicker.stop()
                        exiting = True
                        break

                else:
                    user32.TranslateMessage(ctypes.byref(msg))
                    user32.DispatchMessageW(ctypes.byref(msg))

            time.sleep(0.02)

    except KeyboardInterrupt:
        print("\n[INFO] Ctrl+C detected!")

    finally:
        print("[INFO] Shutting down...")

        clicker.stop()

        for hotkey_id in registered:
            user32.UnregisterHotKey(None, hotkey_id)

        if clicker.is_alive():
            clicker.join(timeout=2)

        print("[INFO] Clicker-chan closed.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
