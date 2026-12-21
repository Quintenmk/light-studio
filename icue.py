"""Read the colors Corsair devices are showing, using the iCUE SDK that ships with Hue Sync.

Run directly to print live colors for 20 seconds. Only reads; never changes a light.
"""
import ctypes as C
import threading
import time

DLL = r"C:\Program Files\Hue Sync\iCUESDK.x64_2019.dll"
STATES = {0: "invalid", 1: "closed", 2: "connecting", 3: "timeout (is iCUE running?)",
          4: "refused (is third-party control allowed in iCUE?)", 5: "connection lost", 6: "connected"}
CONNECTED = 6


class SessionChanged(C.Structure):
    _fields_ = [("state", C.c_int), ("versions", C.c_int * 9)]


class Filter(C.Structure):
    _fields_ = [("type_mask", C.c_int)]


class DeviceInfo(C.Structure):
    _fields_ = [("type", C.c_int), ("id", C.c_char * 128), ("serial", C.c_char * 128),
                ("model", C.c_char * 128), ("led_count", C.c_int), ("channel_count", C.c_int)]


class LedPosition(C.Structure):
    _fields_ = [("id", C.c_uint), ("x", C.c_double), ("y", C.c_double)]


class LedColor(C.Structure):
    _fields_ = [("id", C.c_uint), ("r", C.c_ubyte), ("g", C.c_ubyte), ("b", C.c_ubyte), ("a", C.c_ubyte)]


HANDLER = C.CFUNCTYPE(None, C.c_void_p, C.POINTER(SessionChanged))


class Icue:
    def __init__(self, timeout=10):
        self.sdk = C.CDLL(DLL)
        self.sdk.CorsairConnect.argtypes = [HANDLER, C.c_void_p]
        self.sdk.CorsairGetDevices.argtypes = [C.POINTER(Filter), C.c_int, C.POINTER(DeviceInfo), C.POINTER(C.c_int)]
        self.sdk.CorsairGetLedPositions.argtypes = [C.c_char_p, C.c_int, C.POINTER(LedPosition), C.POINTER(C.c_int)]
        self.sdk.CorsairGetLedColors.argtypes = [C.c_char_p, C.c_int, C.POINTER(LedColor)]
        self.state, self.ready = 0, threading.Event()
        self._handler = HANDLER(self._changed)  # keep a reference so it isn't freed
        self._check(self.sdk.CorsairConnect(self._handler, None), "connect")
        if not self.ready.wait(timeout):
            state = STATES.get(self.state, self.state)
            self.close()
            raise ConnectionError(f"iCUE: {state}")

    def _changed(self, _context, event):
        self.state = event.contents.state
        if self.state == CONNECTED:
            self.ready.set()

    @staticmethod
    def _check(error, action):
        if error:
            raise OSError(f"iCUE could not {action} (error {error})")

    def devices(self):
        found, size = (DeviceInfo * 64)(), C.c_int()
        self._check(self.sdk.CorsairGetDevices(C.byref(Filter(-1)), 64, found, C.byref(size)), "list devices")
        return list(found[:size.value])

    def positions(self, device):
        found, size = (LedPosition * 512)(), C.c_int()
        self._check(self.sdk.CorsairGetLedPositions(device.id, 512, found, C.byref(size)), "list lights")
        return list(found[:size.value])

    def colors(self, device, positions):
        leds = (LedColor * len(positions))(*[LedColor(p.id) for p in positions])
        self._check(self.sdk.CorsairGetLedColors(device.id, len(leds), leds), "read colors")
        return [(led.r, led.g, led.b) for led in leds]

    def close(self):
        self.sdk.CorsairDisconnect()


if __name__ == "__main__":
    icue = Icue()
    try:
        watched = []
        for device in icue.devices():
            lights = icue.positions(device)
            print(f"{device.model.decode(errors='replace')}: {len(lights)} lights at "
                  f"{[(round(p.x), round(p.y)) for p in lights]}")
            if lights:
                watched.append((device, lights))
        end = time.monotonic() + 20
        while watched and time.monotonic() < end:
            for device, lights in watched:
                print(f"{device.model.decode(errors='replace')}: {icue.colors(device, lights)}", flush=True)
            time.sleep(1)
    finally:
        icue.close()
