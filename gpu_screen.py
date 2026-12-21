"""Capture the primary monitor with DXGI Desktop Duplication, shrunk on the graphics card.

Unlike the classic GDI screen copy, this also sees games and video that present straight to the
display. Run directly to compare both methods for 15 seconds.
"""
import ctypes as C
import time
import uuid
from ctypes import wintypes as W

HRESULT = C.c_long
WAIT_TIMEOUT = 0x887A0027
BGRA8 = 87


class FrameInfo(C.Structure):
    _fields_ = [("present_time", C.c_int64), ("mouse_time", C.c_int64), ("frames", W.UINT),
                ("coalesced", W.BOOL), ("protected", W.BOOL), ("x", C.c_long), ("y", C.c_long),
                ("visible", W.BOOL), ("metadata", W.UINT), ("shape", W.UINT)]


class OutputDesc(C.Structure):
    _fields_ = [("name", W.WCHAR * 32), ("rect", W.RECT), ("attached", W.BOOL),
                ("rotation", C.c_int), ("monitor", W.HANDLE)]


class TextureDesc(C.Structure):
    _fields_ = [(n, W.UINT) for n in ("width", "height", "mips", "array", "format", "samples", "quality",
                                      "usage", "bind", "cpu", "misc")]


class Mapped(C.Structure):
    _fields_ = [("data", C.c_void_p), ("row_pitch", W.UINT), ("depth_pitch", W.UINT)]


class ComError(OSError):
    def __init__(self, code, action):
        self.code = code & 0xFFFFFFFF
        super().__init__(f"{action} failed (0x{self.code:08X})")


def call(obj, index, types, *args, result=HRESULT):
    """Call method number `index` of a COM object."""
    table = C.cast(obj, C.POINTER(C.POINTER(C.c_void_p))).contents
    return C.WINFUNCTYPE(result, C.c_void_p, *types)(table[index])(obj, *args)


def need(code, action):
    if code < 0:
        raise ComError(code, action)


def query(obj, guid, action):
    out = C.c_void_p()
    iid = (C.c_ubyte * 16).from_buffer_copy(uuid.UUID(guid).bytes_le)
    need(call(obj, 0, [C.c_void_p, C.c_void_p], C.byref(iid), C.byref(out)), action)
    return out


def release(*objects):
    for obj in objects:
        if obj:
            call(obj, 2, [], result=C.c_ulong)


class GpuScreen:
    def __init__(self):
        C.windll.user32.SetProcessDPIAware()
        self.device = self.context = self.output = self.copy = self.small = self.duplication = None
        self.last = None
        self.retry = 0.0
        device, context = C.c_void_p(), C.c_void_p()
        need(C.WINFUNCTYPE(HRESULT, C.c_void_p, C.c_int, C.c_void_p, W.UINT, C.c_void_p, W.UINT, W.UINT,
                           C.c_void_p, C.c_void_p, C.c_void_p)(("D3D11CreateDevice", C.WinDLL("d3d11")))(
            None, 1, None, 0x20, None, 0, 7, C.byref(device), None, C.byref(context)), "opening the graphics card")
        self.device, self.context = device, context
        dxgi = query(device, "54ec77fa-1377-44e6-8c32-88fd5f44c84c", "finding the graphics card")
        adapter = C.c_void_p()
        need(call(dxgi, 7, [C.c_void_p], C.byref(adapter)), "finding the adapter")
        release(dxgi)
        index = 0
        while self.output is None:
            output, desc = C.c_void_p(), OutputDesc()
            need(call(adapter, 7, [W.UINT, C.c_void_p], index, C.byref(output)), "finding the main monitor")
            need(call(output, 7, [C.c_void_p], C.byref(desc)), "reading the monitor")
            if desc.attached and (desc.rect.left, desc.rect.top) == (0, 0):
                self.output = query(output, "00cddea8-939b-4b83-a340-a685226666cc", "opening the main monitor")
                self.full = desc.rect.right, desc.rect.bottom
            release(output)
            index += 1
        release(adapter)
        self.level = 0
        while (self.full[0] >> self.level) > 80:
            self.level += 1
        self.width, self.height = self.full[0] >> self.level, max(1, self.full[1] >> self.level)
        # A copy of the frame with built-in half sizes; the graphics card does the averaging
        self.copy = self._texture(TextureDesc(*self.full, 0, 1, BGRA8, 1, 0, 0, 0x28, 0, 1))
        self.small = self._texture(TextureDesc(self.width, self.height, 1, 1, BGRA8, 1, 0, 3, 0, 0x20000, 0))
        self.view = C.c_void_p()
        need(call(self.device, 7, [C.c_void_p] * 3, self.copy, None, C.byref(self.view)), "preparing the copy")
        self._start()

    def _texture(self, desc):
        texture = C.c_void_p()
        need(call(self.device, 5, [C.c_void_p] * 3, C.byref(desc), None, C.byref(texture)), "creating a buffer")
        return texture

    def _start(self):
        duplication = C.c_void_p()
        need(call(self.output, 22, [C.c_void_p] * 2, self.device, C.byref(duplication)), "starting screen capture")
        self.duplication = duplication

    def grab(self):
        """Return tightly packed BGRX bytes (the previous frame if nothing changed), or None."""
        if self.duplication is None:  # display mode change, lock screen or UAC prompt
            if time.monotonic() < self.retry:
                return None
            try:
                self._start()
            except ComError:
                self.retry = time.monotonic() + 1
                return None
        info, resource = FrameInfo(), C.c_void_p()
        code = call(self.duplication, 8, [W.UINT, C.c_void_p, C.c_void_p], 200 if self.last is None else 0,
                    C.byref(info), C.byref(resource))
        if code & 0xFFFFFFFF == WAIT_TIMEOUT:
            return self.last
        if code < 0:
            release(self.duplication)
            self.duplication = None
            return None
        try:
            frame = query(resource, "6f15aaf2-d208-4e89-9ab4-489535d34f9c", "reading the frame")
            region = [C.c_void_p, *[W.UINT] * 4, C.c_void_p, W.UINT, C.c_void_p]
            call(self.context, 46, region, self.copy, 0, 0, 0, 0, frame, 0, None, result=None)
            release(frame)
            call(self.context, 54, [C.c_void_p], self.view, result=None)
            call(self.context, 46, region, self.small, 0, 0, 0, 0, self.copy, self.level, None, result=None)
        finally:
            release(resource)
            call(self.duplication, 14, [])
        mapped = Mapped()
        need(call(self.context, 14, [C.c_void_p, W.UINT, C.c_int, W.UINT, C.c_void_p],
                  self.small, 0, 1, 0, C.byref(mapped)), "reading the small frame")
        self.last = b"".join(C.string_at(mapped.data + row * mapped.row_pitch, self.width * 4)
                             for row in range(self.height))
        call(self.context, 15, [C.c_void_p, W.UINT], self.small, 0, result=None)
        return self.last

    def close(self):
        release(self.duplication, self.view, self.small, self.copy, self.output, self.context, self.device)
        self.duplication = self.device = None


if __name__ == "__main__":
    from screen_sync import Screen

    old, new = Screen(), GpuScreen()
    print(f"new capture: {new.full} shrunk to {new.width}x{new.height}")
    stats = {"old": [0, None, []], "new": [0, None, []]}
    end = time.monotonic() + 15
    while time.monotonic() < end:
        for name, source in (("old", old), ("new", new)):
            began = time.perf_counter()
            frame = source.grab()
            stats[name][2].append(time.perf_counter() - began)
            if frame is not None:
                stats[name][0] += stats[name][1] is not None and frame != stats[name][1]
                stats[name][1] = frame
        time.sleep(0.03)
    for name, (changes, frame, times) in stats.items():
        average = [sum(frame[i::4]) // (len(frame) // 4) for i in (2, 1, 0)] if frame else None
        print(f"{name}: picture changed {changes} of {len(times)} times, "
              f"typical {sorted(times)[len(times) // 2] * 1000:.1f} ms, average color {average}")
    new.close()
