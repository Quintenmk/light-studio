"""Direct lighting driver for the SteelSeries Apex Pro TKL (1038:1614) on firmware 1.19.7 or newer.

This keyboard (seen on firmware 4.4.0) needs a mix of OpenRGB's two Apex protocols: the newer
'take control' command (0x4B) followed by the older color command (0x3A). OpenRGB 1.1 only ever
sends one protocol or the other, so we talk to the keyboard ourselves.
"""
import ctypes as C
import os
import re
from pathlib import Path

DLL = Path(__file__).resolve().parent / "openrgb" / "OpenRGB Windows 64-bit"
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

os.add_dll_directory(str(DLL))
hid = C.CDLL(str(DLL / "hidapi-hotplug.dll"))
hid.hid_enumerate.restype = C.POINTER(Info)
hid.hid_enumerate.argtypes = [C.c_ushort, C.c_ushort]
hid.hid_free_enumeration.argtypes = [C.POINTER(Info)]
hid.hid_open_path.restype = C.c_void_p
hid.hid_open_path.argtypes = [C.c_char_p]
hid.hid_write.argtypes = [C.c_void_p, C.c_char_p, C.c_size_t]
hid.hid_send_feature_report.argtypes = [C.c_void_p, C.c_char_p, C.c_size_t]
hid.hid_read_timeout.argtypes = [C.c_void_p, C.c_char_p, C.c_size_t, C.c_int]
hid.hid_close.argtypes = [C.c_void_p]


# Set to False to keep every light program off the keyboard.
ENABLED = True


class Keyboard:
    def __init__(self):
        if not ENABLED:
            raise OSError("keyboard lighting is switched off in apex.py")
        hid.hid_init()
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


if __name__ == "__main__":
    import time

    assert len(KEYS) == 112, len(KEYS)
    kb = Keyboard()
    print("firmware", ".".join(map(str, kb.firmware)))
    try:
        for name, color in {"red": (255, 0, 0), "green": (0, 255, 0), "blue": (0, 0, 255)}.items():
            frames, end = 0, time.monotonic() + 10
            while time.monotonic() < end:
                kb.colors([color] * len(KEYS))
                frames += 1
                time.sleep(0.03)
            print(f"streamed {name}: {frames} frames", flush=True)
        kb.colors([(160, 0, 255)] * len(KEYS))
        print("purple sent once, holding 10 s", flush=True)
        time.sleep(10)
    finally:
        kb.close()
        print("keyboard released")
