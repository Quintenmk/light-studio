"""Mirror the main screen's colors on the keyboard, mouse and headphone stand.

Runs next to Hue Sync, which keeps driving the play bars. Frames are shrunk to a tiny grid in
memory and thrown away; nothing is saved or sent anywhere.

    python screen_sync.py                run until Ctrl+C or the window is closed
    python screen_sync.py --seconds 45   stop by itself
    python screen_sync.py --no-stand       keyboard and mouse only
    python screen_sync.py --keyboard-only  leave the mouse and stand to Hue Sync itself
    python screen_sync.py --check        measure capture and mapping, touch no lights
"""
import argparse
import ctypes as C
import json
import math
import socket
import threading
import time
from ctypes import wintypes as W

import apex
import orgb
from gpu_screen import GpuScreen

# ---- settings ---------------------------------------------------------------
FPS = 30
KEYBOARD_FPS = 12     # lower this if the keyboard misses key presses
SMOOTHING = 0.12      # seconds to fade towards a new color; higher = calmer
SATURATION = 1.5      # 1 = true to screen, higher = more vivid
GAMMA = 1.1           # higher = darker dark scenes
PURITY = 1.4          # higher = cleaner mixed colors, lower = paler ones
BRIGHTNESS = 1.0      # 0 to 1
# Part of the screen each device shows: left, top, right, bottom (0 to 1)
MOUSE_AREA = (0.60, 0.30, 1.00, 1.00)
STAND_AREA = (0.00, 0.00, 0.40, 1.00)
# -----------------------------------------------------------------------------

MOUSE, STAND = "Razer Basilisk V3", "Corsair ST100 RGB"
GRID_W, GRID_H = 48, 27

# Physical key positions: (row, x of the first key, key codes); one key is 1 wide
ROWS = [
    (0.0, 0, [0x29]), (0.0, 2, [0x3A, 0x3B, 0x3C, 0x3D]), (0.0, 6.5, [0x3E, 0x3F, 0x40, 0x41]),
    (0.0, 11, [0x42, 0x43, 0x44, 0x45]), (0.0, 15.25, [0x46, 0x47, 0x48]),
    (1.25, 0, [0x35, *range(0x1E, 0x28), 0x2D, 0x2E, 0x2A]), (1.25, 15.25, [0x49, 0x4A, 0x4B]),
    (2.25, 0.25, [0x2B]), (2.25, 1.5, [0x14, 0x1A, 0x08, 0x15, 0x17, 0x1C, 0x18, 0x0C, 0x12, 0x13, 0x2F, 0x30, 0x31]),
    (2.25, 15.25, [0x4C, 0x4D, 0x4E]),
    (3.25, 0.4, [0x39]), (3.25, 1.75, [0x04, 0x16, 0x07, 0x09, 0x0A, 0x0B, 0x0D, 0x0E, 0x0F, 0x33, 0x34, 0x32]),
    (3.25, 13.4, [0x28]),
    (4.25, 0.2, [0xE1, 0x64]), (4.25, 2.25, [0x1D, 0x1B, 0x06, 0x19, 0x05, 0x11, 0x10, 0x36, 0x37, 0x38]),
    (4.25, 13.1, [0xE5]), (4.25, 16.25, [0x52]),
    (5.25, 0.1, [0xE0]), (5.25, 1.35, [0xE3]), (5.25, 2.6, [0xE2]), (5.25, 6, [0x2C]),
    (5.25, 10.1, [0xE6]), (5.25, 11.35, [0xE7]), (5.25, 12.6, [0xF0]), (5.25, 13.85, [0xE4]),
    (5.25, 15.25, [0x50, 0x51, 0x4F]),
]
KEY_POS = {code: ((x + i + 0.5) / 18.25, (row + 0.5) / 6.25)
           for row, x, codes in ROWS for i, code in enumerate(codes)}


class Screen:
    """The old GDI capture, kept only so gpu_screen.py can compare against it."""

    def __init__(self):
        C.windll.user32.SetProcessDPIAware()
        self.user, self.gdi = C.WinDLL("user32"), C.WinDLL("gdi32")
        self.user.GetDC.restype = W.HDC
        self.user.GetDC.argtypes = [W.HWND]
        self.user.ReleaseDC.argtypes = [W.HWND, W.HDC]
        self.gdi.CreateCompatibleDC.restype = W.HDC
        self.gdi.CreateCompatibleDC.argtypes = [W.HDC]
        self.gdi.CreateDIBSection.restype = W.HBITMAP
        self.gdi.CreateDIBSection.argtypes = [W.HDC, C.c_void_p, W.UINT, C.POINTER(C.c_void_p), W.HANDLE, W.DWORD]
        self.gdi.SelectObject.argtypes = [W.HDC, W.HGDIOBJ]
        self.gdi.SetStretchBltMode.argtypes = [W.HDC, C.c_int]
        self.gdi.StretchBlt.argtypes = [W.HDC, *[C.c_int] * 4, W.HDC, *[C.c_int] * 4, W.DWORD]
        self.mem = self.gdi.CreateCompatibleDC(None)
        header = (C.c_uint32 * 10)(40, GRID_W, C.c_uint32(-GRID_H).value, 1 | (32 << 16))
        self.bits = C.c_void_p()
        bitmap = self.gdi.CreateDIBSection(self.mem, header, 0, C.byref(self.bits), None, 0)
        if not bitmap:
            raise OSError("could not create the capture bitmap")
        self.gdi.SelectObject(self.mem, bitmap)
        self.gdi.SetStretchBltMode(self.mem, 4)  # HALFTONE: average pixels instead of skipping them

    def size(self):
        return self.user.GetSystemMetrics(0), self.user.GetSystemMetrics(1)

    def grab(self):
        """Return BGRX bytes, or None while the screen can't be read (lock screen, UAC prompt)."""
        dc = self.user.GetDC(None)
        ok = self.gdi.StretchBlt(self.mem, 0, 0, GRID_W, GRID_H, dc, 0, 0, *self.size(), 0x00CC0020)
        self.user.ReleaseDC(None, dc)
        return C.string_at(self.bits, GRID_W * GRID_H * 4) if ok else None


def zone(x, y, rx, ry):
    """Byte offsets of the grid cells around a screen position (all 0 to 1)."""
    x0, x1 = int(max(0, x - rx) * GRID_W), math.ceil(min(1, x + rx) * GRID_W)
    y0, y1 = int(max(0, y - ry) * GRID_H), math.ceil(min(1, y + ry) * GRID_H)
    return [(row * GRID_W + col) * 4 for row in range(y0, max(y1, y0 + 1)) for col in range(x0, max(x1, x0 + 1))]


def inside(area, x, y):
    left, top, right, bottom = area
    return left + (right - left) * x, top + (bottom - top) * y


def keyboard_zones():
    return [zone(*KEY_POS.get(code, (0.5, 0.5)), 0.04, 0.09) for code in apex.KEYS]


def strip_zones(device, strip, area):
    """The strip follows a U along the area's left, bottom and right; other lights show its middle."""
    zones = []
    for name, count in device.zones:
        for i in range(count):
            if name == strip:
                angle = math.pi * (1 - (i + 0.5) / count)
                x, y = 0.5 + 0.5 * math.cos(angle), 0.25 + 0.75 * math.sin(angle)
            else:
                x, y = 0.5, 0.4
            zones.append(zone(*inside(area, x, y), 0.07, 0.13))
    return zones


def to_led(color):
    """Set brightness from the strongest channel, so mixed colors aren't dimmed more than pure ones."""
    top = max(color)
    if top < 1:
        return 0, 0, 0
    level = 255 * BRIGHTNESS * (top / 255) ** GAMMA
    return tuple(round(level * (v / top) ** PURITY) for v in color)

class Light:
    def __init__(self, zones):
        self.zones = zones
        self.now = [[0.0, 0.0, 0.0] for _ in zones]

    def update(self, frame, blend):
        """Fade each light towards its zone, favoring colorful pixels over gray ones."""
        out = []
        for offsets, now in zip(self.zones, self.now):
            r = g = b = total = 0
            for o in offsets:
                pb, pg, pr = frame[o], frame[o + 1], frame[o + 2]
                weight = 24 + max(pr, pg, pb) - min(pr, pg, pb)
                r += pr * weight
                g += pg * weight
                b += pb * weight
                total += weight
            r, g, b = r / total, g / total, b / total
            gray = (r + g + b) / 3
            for i, value in enumerate((r, g, b)):
                value = min(255.0, max(0.0, gray + (value - gray) * SATURATION))
                now[i] += (value - now[i]) * blend
            out.append(to_led(now))
        return out


def choose_devices(use_stand):
    """Tell our private copy of OpenRGB to stay off the keyboard, and off the stand if unused."""
    path = orgb.HERE / "openrgb-config" / "OpenRGB.json"
    config = json.loads(path.read_text(encoding="utf-8"))
    detectors = config["Detectors"]["detectors"]
    wanted = {"SteelSeries Apex Pro TKL": False, STAND: use_stand}
    if any(detectors.get(name) is not on for name, on in wanted.items()):
        detectors.update(wanted)
        path.write_text(json.dumps(config, indent=4), encoding="utf-8")

def server_running():
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex((orgb.HOST, orgb.PORT)) == 0


def open_screen():
    """Start the graphics card capture and size the grid to match it."""
    global GRID_W, GRID_H
    screen = GpuScreen()
    GRID_W, GRID_H = screen.width, screen.height
    return screen


def check():
    screen = open_screen()
    missing = [hex(code) for code in KEY_POS if code not in apex.KEYS]
    print(f"keys placed: {len(KEY_POS)}, unknown to the keyboard: {missing}")
    print(f"screen {screen.full}, monitors: {C.windll.user32.GetSystemMetrics(80)}")
    light, grabs, maths = Light(keyboard_zones()), [], []
    for _ in range(60):
        a = time.perf_counter()
        frame = screen.grab()
        b = time.perf_counter()
        if frame is None:
            print("screen can't be read right now")
            return
        light.update(frame, 0.5)
        grabs.append(b - a)
        maths.append(time.perf_counter() - b)
    print(f"capture {sorted(grabs)[30] * 1000:.1f} ms (worst {max(grabs) * 1000:.1f}), "
          f"keyboard colors {sorted(maths)[30] * 1000:.1f} ms, "
          f"distinct screen colors {len({frame[i:i + 3] for i in range(0, len(frame), 4)})}")


def differs(new, old):
    """True if any light changed enough to notice."""
    return old is None or any(abs(a - b) > 3 for x, y in zip(new, old) for a, b in zip(x, y))


def only_copy():
    """Claim a system-wide name; returns False if another sync already holds it."""
    global _claim
    k32 = C.WinDLL("kernel32", use_last_error=True)
    k32.CreateMutexW.restype = W.HANDLE
    k32.CreateMutexW.argtypes = [C.c_void_p, W.BOOL, W.LPCWSTR]
    _claim = k32.CreateMutexW(None, False, "ScreenSyncRunning")
    return bool(_claim) and C.get_last_error() != 183  # ERROR_ALREADY_EXISTS


def run(seconds, keyboard_only=False, use_stand=True):
    if not only_copy():
        raise SystemExit("The sync is already running in another window. Stop that one first.")
    stop, done = threading.Event(), threading.Event()

    @C.WINFUNCTYPE(W.BOOL, W.DWORD)
    def on_close(_event):  # Ctrl+C or window closed: give the lights back first
        stop.set()
        done.wait(4)
        return True

    C.windll.kernel32.SetConsoleCtrlHandler(on_close, True)
    server = client = keyboard = screen = None
    try:
        screen = open_screen()
        others = []
        if not keyboard_only:
            choose_devices(use_stand)
            if not server_running():
                server = orgb.start_server()
            print("Finding your devices...", flush=True)
            parts = [(MOUSE, "LED Strip", MOUSE_AREA)]
            if use_stand:
                parts.append((STAND, "Base LED Strip", STAND_AREA))
            client, devices = orgb.connect([name for name, _, _ in parts])
            for device, (_, strip, area) in zip(devices, parts):
                client.direct(device)
                others.append((device, Light(strip_zones(device, strip, area))))
        keyboard = apex.Keyboard() if apex.ENABLED else None
        key_light = Light(keyboard_zones())
        print("Syncing. Press Ctrl+C to stop.", flush=True)

        start = last = time.monotonic()
        previous, changes = None, 0
        sent, sent_at, sends = None, 0.0, 0
        retry, frames, unreadable = 0.0, 0, 0
        while not stop.is_set() and (not seconds or last - start < seconds):
            now = time.monotonic()
            blend = 1 - math.exp(-max(now - last, 0.001) / SMOOTHING)
            last = now
            frame = screen.grab()
            if frame is None:
                unreadable += 1
            else:
                for device, light in others:
                    client.colors(device, light.update(frame, blend))
                colors = key_light.update(frame, blend)
                try:
                    if apex.ENABLED and keyboard is None and now >= retry:
                        keyboard = apex.Keyboard()
                        print("Keyboard is back.", flush=True)
                    # Typing comes first: send rarely, and only when the picture really changed
                    due = now - sent_at >= 1 / KEYBOARD_FPS and differs(colors, sent)
                    if keyboard and (due or now - sent_at >= 2):
                        keyboard.colors(colors)
                        sent, sent_at, sends = colors, now, sends + 1
                except OSError as error:  # unplugged or asleep: keep the rest going
                    if keyboard:
                        print(f"Keyboard lost ({error}), retrying...", flush=True)
                        apex.hid.hid_close(keyboard.dev)
                        keyboard = None
                    retry = now + 2
                changes += frame != previous
                previous = frame
                frames += 1
            stop.wait(max(0.0, 1 / FPS - (time.monotonic() - now)))
        elapsed = time.monotonic() - start
        print(f"Stopped after {elapsed:.0f} s: {frames / elapsed:.1f} updates per second, "
              f"picture changed {changes} times, {unreadable} unreadable frames, "
              f"{sends / elapsed:.1f} keyboard updates per second.")
    finally:
        if keyboard:
            keyboard.close()
        if client:
            client.close()
        if screen:
            screen.close()
        if server:
            server.terminate()
            server.wait(10)
        done.set()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--seconds", type=float, default=0)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--keyboard-only", action="store_true")
    parser.add_argument("--no-stand", action="store_true")
    options = parser.parse_args()
    check() if options.check else run(options.seconds, options.keyboard_only, not options.no_stand)
