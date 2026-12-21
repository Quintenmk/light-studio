"""Direct lighting driver for the SteelSeries Apex Pro TKL (1038:1614) on firmware 1.19.7 or newer.

This keyboard (seen on firmware 4.4.0) needs a mix of OpenRGB's two Apex protocols: the newer
'take control' command (0x4B) followed by the older color command (0x3A). OpenRGB 1.1 only ever
sends one protocol or the other, so we talk to the keyboard ourselves.
"""
import ctypes as C
import os
import re

import paths
from shapes import Light, Unit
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
KEY_POS = {code: (x + i + 0.5, row + 0.5) for row, x, codes in ROWS for i, code in enumerate(codes)}
LIT = [code for code in KEYS if code in KEY_POS]  # the others are listed by the keyboard but not on a TKL


def lights():
    return [Light(KEY_POS[c][0] - 18.25 / 2, KEY_POS[c][1] - 6.25 / 2, w=5.8 if c == 0x2C else 0.86) for c in LIT]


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

    def look(self):
        if not present():
            if self.keyboard:
                raise Lost("the keyboard was unplugged")
            return []
        return [Unit("apex|1614", OPENRGB_NAME, "keyboard", lights(), grid=True)]

    def take(self, units):
        if not self.keyboard:
            self.keyboard, self.last = Keyboard(), None

    def show(self, frames):
        unit, colors = frames[0]
        leds = self.hub.leds(unit, colors)
        if leds != self.last:  # nothing to send while it stays the same
            by_key = dict(zip(LIT, leds))
            self.keyboard.colors([by_key.get(code, (0, 0, 0)) for code in KEYS])
            self.last = leds

    def release(self):
        if self.keyboard:
            self.keyboard.close()
            self.keyboard = None

    def drop(self):
        if self.keyboard:
            hid.hid_close(self.keyboard.dev)
            self.keyboard = None
