"""A light shot that flies from the headphone stand (left) over the keyboard and Hue bars to the mouse (right).

    python light_shot.py                  shot mode, until Ctrl+C
    python light_shot.py --mode surge     speeds up and slows down, back to back
    python light_shot.py --mode stream    a steady stream of pulses at one speed
    python light_shot.py --color 255,40,0 --seconds 20

The keyboard joins in only while apex.ENABLED is True. The Hue bars join in when hue.json exists.
"""
import argparse
import json
import math
import threading
import time
import urllib.request

import apex
import orgb
from screen_sync import KEY_POS, MOUSE, STAND, choose_devices, only_copy, server_running

# ---- settings ---------------------------------------------------------------
FPS = 40
KEYBOARD_FPS = 20    # keyboard updates per second; lower this if typing suffers
COLOR = (0, 140, 255)
SHOT_TIME, SHOT_PAUSE = 0.7, 1.3     # shot: seconds in flight, seconds dark after
SURGE_TIME = 1.4                     # surge: seconds per pass, slow-fast-slow
STREAM_SPEED, STREAM_GAP = 0.9, 0.4  # stream: path lengths per second, distance between pulses
TAIL, FRONT = 0.18, 0.04             # length of the glowing tail and the soft front edge
# Where each device sits on the path from 0 (left) to 1 (right)
STAND_SPAN = (0.00, 0.12)
KEYBOARD_SPAN = (0.16, 0.84)
HUE_SPOTS = {"left": 0.35, "right": 0.65}
MOUSE_SPAN = (0.88, 1.00)
# -----------------------------------------------------------------------------


def heads(mode, t):
    """Positions of the pulses at time t; a pulse runs from a bit before 0 to a bit past 1."""
    lo, hi = -FRONT * 2, 1 + TAIL * 2
    if mode == "shot":
        cycle = t % (SHOT_TIME + SHOT_PAUSE)
        return [lo + (hi - lo) * cycle / SHOT_TIME] if cycle < SHOT_TIME else []
    if mode == "surge":
        phase = (t % SURGE_TIME) / SURGE_TIME
        return [lo + (hi - lo) * (1 - math.cos(math.pi * phase)) / 2]
    first = (t * STREAM_SPEED) % STREAM_GAP
    return [lo + first + i * STREAM_GAP for i in range(int((hi - lo) / STREAM_GAP) + 2)]


def glow(x, positions):
    """Brightness 0 to 1 at path position x: a bright head with a fading tail behind it."""
    level = 0.0
    for head in positions:
        d = head - x
        level = max(level, math.exp(-d / TAIL) if d >= 0 else math.exp(-(d / FRONT) ** 2))
    return level


def spread(count, span):
    lo, hi = span
    return [lo + (hi - lo) * (i + 0.5) / count for i in range(count)]


def lit(color, level):
    return tuple(round(v * level) for v in color)


class Hue:
    """Sends the Hue bars their brightness over the bridge's own API, at most 10 commands a second."""

    def __init__(self, color):
        conf = json.loads((orgb.HERE / "hue.json").read_text(encoding="utf-8"))
        self.base = f"http://{conf['bridge']}/api/{conf['key']}/lights/"
        self.lights = {conf[side]: spot for side, spot in HUE_SPOTS.items() if conf.get(side)}
        self.xy = xy(color)
        self.want = {light: 0 for light in self.lights}
        self.sent = {}
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self.loop, daemon=True)
        self.thread.start()

    def set(self, positions):
        for light, spot in self.lights.items():
            self.want[light] = round(254 * glow(spot, positions))

    def put(self, light, bri):
        body = {"on": True, "bri": bri, "xy": self.xy, "transitiontime": 1} if bri > 2 else {"on": False, "transitiontime": 1}
        request = urllib.request.Request(self.base + f"{light}/state", json.dumps(body).encode(), method="PUT")
        urllib.request.urlopen(request, timeout=2).read()

    def loop(self):
        while not self.stop.is_set():
            for light in self.lights:
                bri = self.want[light]
                if abs(bri - self.sent.get(light, -99)) > 6:
                    try:
                        self.put(light, bri)
                        self.sent[light] = bri
                    except OSError as error:
                        print(f"Hue: {error}", flush=True)
                        self.stop.wait(1)
                self.stop.wait(0.1)

    def close(self):
        self.stop.set()
        self.thread.join(3)


def xy(color):
    """sRGB to Hue's color coordinates."""
    r, g, b = (((v / 255 + 0.055) / 1.055) ** 2.4 if v / 255 > 0.04045 else v / 255 / 12.92 for v in color)
    X = r * 0.664511 + g * 0.154324 + b * 0.162028
    Y = r * 0.283881 + g * 0.668433 + b * 0.047685
    Z = r * 0.000088 + g * 0.072310 + b * 0.986039
    total = X + Y + Z or 1
    return [round(X / total, 4), round(Y / total, 4)]


def run(mode, color, seconds):
    if not only_copy():
        raise SystemExit("A light program is already running in another window. Stop that one first.")
    server = client = keyboard = hue = None
    try:
        choose_devices(True)
        if not server_running():
            server = orgb.start_server()
        print("Finding your devices...", flush=True)
        client, (mouse, stand) = orgb.connect([MOUSE, STAND])
        for device in (mouse, stand):
            client.direct(device)
        stand_x = spread(len(stand.leds), STAND_SPAN)
        mouse_x = spread(len(mouse.leds), MOUSE_SPAN)
        if apex.ENABLED:
            keyboard = apex.Keyboard()
            key_x = [KEYBOARD_SPAN[0] + (KEYBOARD_SPAN[1] - KEYBOARD_SPAN[0]) * KEY_POS.get(code, (0.5, 0))[0]
                     for code in apex.KEYS]
        else:
            print("Keyboard left out (switched off in apex.py).", flush=True)
        if (orgb.HERE / "hue.json").exists():
            hue = Hue(color)
        else:
            print("Hue bars left out (no hue.json yet).", flush=True)
        print(f"Running '{mode}'. Press Ctrl+C to stop.", flush=True)

        start = time.monotonic()
        key_sent, key_last = 0.0, None
        while not seconds or time.monotonic() - start < seconds:
            now = time.monotonic()
            positions = heads(mode, now - start)
            client.colors(stand, [lit(color, glow(x, positions)) for x in stand_x])
            client.colors(mouse, [lit(color, glow(x, positions)) for x in mouse_x])
            if keyboard and now - key_sent >= 1 / KEYBOARD_FPS:
                keys = [lit(color, glow(x, positions)) for x in key_x]
                if keys != key_last:  # nothing to send while everything is dark
                    keyboard.colors(keys)
                    key_last = keys
                key_sent = now
            if hue:
                hue.set(positions)
            time.sleep(max(0.0, 1 / FPS - (time.monotonic() - now)))
    except KeyboardInterrupt:
        pass
    finally:
        if hue:
            hue.close()
        if keyboard:
            keyboard.close()
        if client:
            client.close()
        if server:
            server.terminate()
            server.wait(10)
        print("Stopped.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["shot", "surge", "stream"], default="shot")
    parser.add_argument("--color", default=",".join(map(str, COLOR)), help="r,g,b from 0 to 255")
    parser.add_argument("--seconds", type=float, default=0)
    options = parser.parse_args()
    run(options.mode, tuple(int(v) for v in options.color.split(",")), options.seconds)
