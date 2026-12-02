import time
from pynput import keyboard


def start():
    print("Ctrl + O detected!")


def stop():
    print("Ctrl + P detected!")
    listener.stop()


hotkeys = {
    "<ctrl>+o": start,
    "<ctrl>+p": stop,
}

listener = keyboard.GlobalHotKeys(hotkeys)

print("Listening for hotkeys...")
print("Ctrl + O = Test start")
print("Ctrl + P = Close listener")
print("Ctrl + C = Interrupt from terminal")

try:
    listener.start()

    while listener.is_alive():
        time.sleep(0.1)

except KeyboardInterrupt:
    print("\nCtrl + C detected! Closing...")

finally:
    listener.stop()
    listener.join(timeout=1)
    print("Listener closed.")
