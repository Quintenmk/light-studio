"""Direct lighting driver for the SteelSeries Apex Pro TKL (1038:1614) on firmware 1.19.7 or newer.

This keyboard (seen on firmware 4.4.0) needs a mix of OpenRGB's two Apex protocols: the newer
'take control' command (0x4B) followed by the older color command (0x3A). OpenRGB 1.1 only ever
sends one protocol or the other, so we talk to the keyboard ourselves.
"""
import ctypes as C
import os
import re
import time

import paths
from shapes import Unit
from source import Lost, Source

DLL = paths.find(paths.PROGRAM / "hidapi-hotplug.dll")
VID, PID, INTERFACE = 0x1038, 0x1614, 1
FIRMWARE, TAKE_CONTROL, DIRECT, RELEASE = 0x90, 0x4B, 0x3A, 0x41
REPORT, LIGHT_REPORT = 65, 643  # sizes include the leading report id

# USB key codes, in the same order OpenRGB lists this keyboard's LEDs
KEYS = [*range(0x04, 0x31), *range(0x32, 0x53), 0x64, *range(0xE0, 0xE8), 0xF0, 0x31,
        *range(0x87, 0x8C), *range(0x53, 0x64), 0xFB]


class Info(C.Structure):
    pass


Info._fields_ = [("path", C.c_char_p), ("vid", C.c_ushort), ("pid", C.c_ushort),
                 ("serial", C.c_wchar_p), ("release", C.c_ushort), ("maker", C.c_wchar_p),
                 ("product", C.c_wchar_p), ("usage_page", C.c_ushort), ("usage", C.c_ushort),
                 ("interface", C.c_int), ("next", C.POINTER(Info))]



def _load():
    if not DLL:
        return None
    os.add_dll_directory(str(DLL.parent))
    hid = C.CDLL(str(DLL))
    hid.hid_enumerate.restype = C.POINTER(Info)
    hid.hid_enumerate.argtypes = [C.c_ushort, C.c_ushort]
    hid.hid_free_enumeration.argtypes = [C.POINTER(Info)]
    hid.hid_open_path.restype = C.c_void_p
    hid.hid_open_path.argtypes = [C.c_char_p]
    hid.hid_write.argtypes = [C.c_void_p, C.c_char_p, C.c_size_t]
    hid.hid_send_feature_report.argtypes = [C.c_void_p, C.c_char_p, C.c_size_t]
    hid.hid_read_timeout.argtypes = [C.c_void_p, C.c_char_p, C.c_size_t, C.c_int]
    hid.hid_close.argtypes = [C.c_void_p]
    hid.hid_init()
    return hid


try:
    hid = _load()
except OSError:
    hid = None

OPENRGB_NAME = "SteelSeries Apex Pro TKL"

# The standard name of each key code; models.py knows where those keys are
NAMES = {**{0x04 + i: c for i, c in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ1234567890")},
         0x28: "Enter", 0x29: "Escape", 0x2A: "Backspace", 0x2B: "Tab", 0x2C: "Space", 0x2D: "-", 0x2E: "=",
         0x2F: "[", 0x30: "]", 0x31: "\\ (ANSI)", 0x33: ";", 0x34: "'", 0x35: "`", 0x36: ",", 0x37: ".", 0x38: "/",
         0x39: "Caps Lock", **{0x3A + i: f"F{i + 1}" for i in range(12)}, 0x46: "Print Screen", 0x47: "Scroll Lock",
         0x48: "Pause/Break", 0x49: "Insert", 0x4A: "Home", 0x4B: "Page Up", 0x4C: "Delete", 0x4D: "End",
         0x4E: "Page Down", 0x4F: "Right Arrow", 0x50: "Left Arrow", 0x51: "Down Arrow", 0x52: "Up Arrow",
         0xE0: "Left Control", 0xE1: "Left Shift", 0xE2: "Left Alt", 0xE3: "Left Windows", 0xE4: "Right Control",
         0xE5: "Right Shift", 0xE6: "Right Alt", 0xE7: "Right Windows", 0xF0: "Menu"}
LIT = [code for code in KEYS if code in NAMES]  # the others are listed by the keyboard but not on a TKL
# Keys only the European version has follow the key next to them, as it can't be told apart
TWINS = {0x32: 0x34, 0x64: 0xE1}


def present():
    """Is this keyboard plugged in? Only looks; opens nothing."""
    if not hid:
        return False
    first = hid.hid_enumerate(VID, PID)
    node, found = first, False
    while node:
        found = found or node.contents.interface == INTERFACE
        node = node.contents.next
    hid.hid_free_enumeration(first)
    return found


class Keyboard:
    def __init__(self):
        path, first = None, hid.hid_enumerate(VID, PID)
        node = first
        while node:
            if node.contents.interface == INTERFACE:
                path = node.contents.path
            node = node.contents.next
        hid.hid_free_enumeration(first)
        self.dev = hid.hid_open_path(path) if path else None
        if not self.dev:
            raise OSError("Apex Pro TKL lighting interface not available")
        self.firmware = self._firmware()
        if self.firmware < (1, 19, 7):
            hid.hid_close(self.dev)
            raise OSError(f"unsupported keyboard firmware {self.firmware}")
        self._feature(bytes([0, TAKE_CONTROL]), REPORT)

    def _firmware(self):
        hid.hid_write(self.dev, bytes([0, FIRMWARE]).ljust(REPORT, b"\0"), REPORT)
        reply = C.create_string_buffer(64)
        hid.hid_read_timeout(self.dev, reply, 64, 250)
        match = re.search(rb"(\d+)\.(\d+)\.(\d+)", reply.raw.replace(b"\0", b""))
        if not match:
            raise OSError("keyboard did not report its firmware version")
        return tuple(int(part) for part in match.groups())

    def _feature(self, body, size):
        if hid.hid_send_feature_report(self.dev, body.ljust(size, b"\0"), size) < 0:
            raise OSError("keyboard rejected a lighting command")

    def colors(self, rgb):
        """rgb: one (r, g, b) tuple per entry in KEYS."""
        body = bytearray([0, DIRECT, len(KEYS)])
        for key, color in zip(KEYS, rgb, strict=True):
            body += bytes((key, *color))
        self._feature(bytes(body), LIGHT_REPORT)

    def close(self):
        """Give the lights back to the keyboard's own effect."""
        hid.hid_write(self.dev, bytes([0, RELEASE]).ljust(REPORT, b"\0"), REPORT)
        hid.hid_close(self.dev)


class Apex(Source):
    """The keyboard as a source. Its data line is slow, so it gets fewer updates than the rest."""
    name = "Apex keyboard"
    RATE = 30

    def __init__(self, hub):
        super().__init__(hub)
        self.keyboard = self.last = None
        self.sent = 0.0

    def look(self):
        if self.keyboard:  # in use. Searching takes 30 ms, and a failed update tells it was unplugged anyway
            return self.units
        if not present():
            return []
        return [Unit("apex|1614", OPENRGB_NAME, "keyboard",
                     [("Keyboard", len(LIT), (len(LIT), 1, list(range(len(LIT)))))], [NAMES[c] for c in LIT])]

    def take(self, units):
        if not self.keyboard:
            self.keyboard, self.last = Keyboard(), None

    def show(self, frames):
        unit, colors = frames[0]
        leds, now = self.hub.leds(unit, colors), time.perf_counter()
        if leds != self.last or now - self.sent > 2:  # while nothing changes, only to notice that it was unplugged
            by_key = dict(zip(LIT, leds))
            try:
                self.keyboard.colors([by_key.get(TWINS.get(code, code), (0, 0, 0)) for code in KEYS])
            except OSError as error:
                raise Lost(str(error) if present() else "The keyboard was unplugged") from None
            self.last, self.sent = leds, now

    def release(self):
        if self.keyboard:
            self.keyboard.close()
            self.keyboard = None

    def drop(self):
        if self.keyboard:
            hid.hid_close(self.keyboard.dev)
            self.keyboard = None
