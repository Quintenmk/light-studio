"""The picture on the main screen, shrunk by the graphics card to at most 40 by 40 colors.

Uses DXGI Desktop Duplication, which also sees games and video. Only the shrunk picture ever reaches this
program; it is used for the lights and forgotten.
"""
import ctypes as C
import math
import time
from ctypes import wintypes as W
from itertools import accumulate
from operator import add

from com import HRESULT, call, need, query, release
from live import Reader

WAIT_TIMEOUT = 0x887A0027
BGRA8, MOST = 87, 40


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


class GpuScreen:
    def __init__(self):
        C.windll.user32.SetProcessDPIAware()
        self.device = self.context = self.output = self.copy = self.small = self.view = self.duplication = None
        self.last, self.retry = None, 0.0
        try:
            self._open()
        except OSError:
            self.close()
            raise

    def _open(self):
        device, context = C.c_void_p(), C.c_void_p()
        need(C.WINFUNCTYPE(HRESULT, C.c_void_p, C.c_int, C.c_void_p, W.UINT, C.c_void_p, W.UINT, W.UINT,
                           C.c_void_p, C.c_void_p, C.c_void_p)(("D3D11CreateDevice", C.WinDLL("d3d11")))(
            None, 1, None, 0x20, None, 0, 7, C.byref(device), None, C.byref(context)), "opening the graphics card")
        self.device, self.context = device, context
        dxgi, adapter = query(device, "54ec77fa-1377-44e6-8c32-88fd5f44c84c", "finding the graphics card"), C.c_void_p()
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
                if desc.rotation > 1:
                    raise OSError("a turned screen is not supported")
            release(output)
            index += 1
        release(adapter)
        self.level = 0
        while max(self.full) >> self.level > MOST:
            self.level += 1
        self.width, self.height = (max(1, size >> self.level) for size in self.full)
        # A copy of the frame with built-in half sizes; the graphics card does the averaging
        self.copy = self._texture(TextureDesc(*self.full, 0, 1, BGRA8, 1, 0, 0, 0x28, 0, 1))
        self.small = self._texture(TextureDesc(self.width, self.height, 1, 1, BGRA8, 1, 0, 3, 0, 0x20000, 0))
        view = C.c_void_p()
        need(call(self.device, 7, [C.c_void_p] * 3, self.copy, None, C.byref(view)), "preparing the copy")
        self.view = view
        self._start()

    def _texture(self, desc):
        texture = C.c_void_p()
        need(call(self.device, 5, [C.c_void_p] * 3, C.byref(desc), None, C.byref(texture)), "creating a buffer")
        return texture

    def _start(self):
        duplication = C.c_void_p()
        need(call(self.output, 22, [C.c_void_p] * 2, self.device, C.byref(duplication)), "reading the screen")
        self.duplication = duplication

    def grab(self):
        """The picture as BGRX bytes (the previous one if nothing changed), or None if it can't be read now."""
        if self.duplication is None:  # another resolution, the lock screen, or a question from Windows
            if time.perf_counter() < self.retry:
                return None
            self.retry = time.perf_counter() + 1
            self._start()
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
                  self.small, 0, 1, 0, C.byref(mapped)), "reading the small picture")
        self.last = b"".join(C.string_at(mapped.data + row * mapped.row_pitch, self.width * 4)
                             for row in range(self.height))
        call(self.context, 15, [C.c_void_p, W.UINT], self.small, 0, result=None)
        return self.last

    def close(self):
        release(self.duplication, self.view, self.small, self.copy, self.output, self.context, self.device)
        self.duplication = self.view = self.small = self.copy = self.output = self.context = self.device = None


class Screen(Reader):
    TROUBLE = "The screen can't be read right now."
    RATE = 30

    def __init__(self, open_screen=GpuScreen):
        super().__init__()
        self.open_screen, self.calm = open_screen, 0.15
        self.now = self.picture = None  # the faded colors per cell, and what the effect reads: running totals

    def follow(self):
        gpu = self.open_screen()
        try:
            before, still, last, due = None, 0.0, time.perf_counter(), time.perf_counter()
            while self.wanted():
                frame, now = gpu.grab(), time.perf_counter()
                if frame is not None:
                    self.message = ""
                    still = 0.0 if frame != before else still + now - last
                    before = frame
                    if still < 0.2 + 6 * self.calm:  # after that it has faded all the way
                        self.blend(gpu.width, gpu.height, frame, now - last)
                last = now
                due = max(due + 1 / self.RATE, now)
                time.sleep(max(0.001, due - time.perf_counter()))
        finally:
            gpu.close()

    def blend(self, width, height, frame, passed):
        """Fade towards a new picture. Colorful spots weigh more than gray ones, so they aren't washed out."""
        now = frame[2::4], frame[1::4], frame[0::4]  # red, green, blue
        if self.now and self.picture[:2] == (width, height) and self.calm:
            k = 1 - math.exp(-passed / self.calm)
            now = [[a + (b - a) * k for a, b in zip(was, new)] for was, new in zip(self.now, now)]
        weight = [24 + max(c) - min(c) for c in zip(*now)]
        self.now = now
        self.picture = (width, height, *(totals([c * w for c, w in zip(part, weight)], width) for part in now),
                        totals(weight, width))


def totals(cells, width):
    """Running totals, row by row: the sum of any rectangle then takes four numbers instead of a loop."""
    rows = [[0.0] * (width + 1)]
    for at in range(0, len(cells), width):
        rows.append(list(map(add, rows[-1], accumulate(cells[at:at + width], initial=0.0))))
    return rows
