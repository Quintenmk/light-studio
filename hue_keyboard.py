"""Show Hue Sync's own colors on the SteelSeries keyboard.

Hue Sync can drive Corsair devices through iCUE. We read what the ST100 stand is showing and
copy it to the keyboard, so Hue Sync does the color logic. Needs iCUE running and the Corsair
switch on in Hue Sync's settings.

    python hue_keyboard.py                run until Ctrl+C or the window is closed
    python hue_keyboard.py --seconds 20   stop by itself
"""
import argparse
import ctypes as C
import threading
import time
from ctypes import wintypes as W

import apex
from icue import Icue
from screen_sync import KEY_POS

FPS = 30
SOURCE = "ST100"


def key_weights(positions):
    """For every key, how much each stand light counts (nearer lights count more)."""
    weights = []
    for code in apex.KEYS:
        x, y = KEY_POS.get(code, (0.5, 0.5))
        near = [0.0 if (p.x, p.y) == (0, 0)  # the logo reports no real position
                else 1 / (0.02 + (p.x / 100 - x) ** 2 + (p.y / 100 - y) ** 2) for p in positions]
        total = sum(near)
        weights.append([n / total for n in near])
    return weights


def run(seconds):
    stop, done = threading.Event(), threading.Event()

    @C.WINFUNCTYPE(W.BOOL, W.DWORD)
    def on_close(_event):
        stop.set()
        done.wait(4)
        return True

    C.windll.kernel32.SetConsoleCtrlHandler(on_close, True)
    icue = keyboard = None
    try:
        icue = Icue()
        stand = next((d for d in icue.devices() if SOURCE in d.model.decode(errors="replace")), None)
        if stand is None:
            raise SystemExit("iCUE doesn't see the headphone stand.")
        lights = icue.positions(stand)
        weights = key_weights(lights)
        keyboard = apex.Keyboard()
        print("Copying the stand's colors to the keyboard. Press Ctrl+C to stop.", flush=True)
        start = time.monotonic()
        frames, changes, most_zones, previous = 0, 0, 0, None
        while not stop.is_set() and (not seconds or time.monotonic() - start < seconds):
            began = time.monotonic()
            colors = icue.colors(stand, lights)
            changes += previous is not None and colors != previous
            most_zones = max(most_zones, len(set(colors)))
            previous = colors
            keyboard.colors([tuple(int(sum(w * c[i] for w, c in zip(row, colors)) + 0.5) for i in range(3))
                             for row in weights])
            frames += 1
            stop.wait(max(0.0, 1 / FPS - (time.monotonic() - began)))
        elapsed = time.monotonic() - start
        print(f"Stopped after {elapsed:.0f} s: {frames / elapsed:.1f} updates per second. The stand changed color "
              f"{changes} times and showed up to {most_zones} different colors at once. Last: {previous}")
    finally:
        if keyboard:
            keyboard.close()
        if icue:
            icue.close()
        done.set()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--seconds", type=float, default=0)
    run(parser.parse_args().seconds)
