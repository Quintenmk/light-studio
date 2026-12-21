"""Measures how loud each pitch is in whatever this PC plays, from bass to treble (WASAPI loopback).

It never touches the microphone, and it only keeps a moment of sound and a few numbers.
"""
import cmath
import ctypes as C
import math
import struct
import time
from array import array
from ctypes import wintypes as W

from com import call, guid, need, release
from live import Reader

ENUMERATOR = "bcde0395-e52f-467c-8e3d-c4579291692e", "a95664d2-9614-4f35-a746-de8db63617e6"
CLIENT, CAPTURE = "1cb9ad4c-dbfa-4c32-b178-c2f568a703b2", "c8adbd64-e71e-48a0-a4de-185c395cd317"
LOOPBACK, SILENT, FLOAT, WHOLE = 0x20000, 2, 3, 1


class Ears:
    """Give it sound as it comes in; `levels` says how strong each band is now (0 to 1), lowest first."""
    BANDS, LOW, HIGH = 20, 45, 7500  # Hz
    SIZE = 1024      # samples it looks at together: about 64 ms
    STEP = 1 / 30    # seconds between two looks
    FLOOR = -75.0    # dB; anything softer counts as silence

    def __init__(self, rate=48000, channels=2):
        self.fall = 0.3  # seconds a full bar takes to drop
        self.levels, self.tops, self.lows = ([v] * self.BANDS for v in (0.0, self.FLOOR, self.FLOOR))
        self.top = self.FLOOR
        self.window = [0.5 - 0.5 * math.cos(2 * math.pi * i / self.SIZE) for i in range(self.SIZE)]
        self.tune(rate, channels)

    def tune(self, rate, channels):
        """How the sound comes in. Averaging neighbors to about 16000 per second leaves everything up to 8000 Hz."""
        group = max(1, round(rate / 16000))
        self.chunk, self.rate, self.rest = group * channels, rate / group, array("f")
        self.sound, self.fresh = [0.0] * self.SIZE, 0
        ratio = (self.HIGH / self.LOW) ** (1 / self.BANDS)
        self.edges = [min(self.SIZE / 2 - 1, self.LOW * ratio ** i * self.SIZE / self.rate) for i in range(self.BANDS + 1)]

    def hears(self):
        """Did anything play in the last seconds?"""
        return self.top > self.FLOOR

    def hear(self, samples):
        """samples: an array of floats, all channels in turn."""
        samples = self.rest + samples
        whole, step = len(samples) // self.chunk * self.chunk, max(1, round(self.rate * self.STEP))
        self.rest = samples[whole:]
        mono = [sum(v) / self.chunk for v in zip(*(samples[i:whole:self.chunk] for i in range(self.chunk)))]
        at = 0
        while at < len(mono):
            part = mono[at:at + step - self.fresh]
            at += len(part)
            self.fresh += len(part)
            self.sound = self.sound[len(part):] + part
            if self.fresh >= step:
                self.fresh = 0
                self._look(step / self.rate)

    def _look(self, passed):
        spectrum = fft([v * w for v, w in zip(self.sound, self.window)])
        sums = [0.0]
        for v in spectrum[:self.SIZE // 2]:
            sums.append(sums[-1] + v.real * v.real + v.imag * v.imag)

        def upto(edge):  # the energy below this place in the spectrum, also in between two of its lines
            i = int(edge + 0.5)
            return sums[i] + (sums[i + 1] - sums[i]) * (edge + 0.5 - i)
        scale = 16 / 3 / self.SIZE ** 2  # makes a full-scale tone about 0 dB
        loud = [10 * math.log10(max(1e-12, (upto(b) - upto(a)) * scale)) for a, b in zip(self.edges, self.edges[1:])]
        self.top = max(self.FLOOR, *loud, self.top - 6 * passed)
        for i, now in enumerate(loud):
            # Every band is measured against its own loudest and softest moments of the last seconds: treble is
            # always much softer than bass, and a loud, squashed song would otherwise keep every bar at the top
            self.tops[i] = max(now, self.tops[i] - 4 * passed)
            full = max(self.tops[i], self.top - 35)
            self.lows[i] = min(full - 12, max(full - 30, min(now, self.lows[i] + 6 * passed)))
            level = 0.0 if now <= self.FLOOR else min(1.0, max(0.0, (now - self.lows[i]) / (full - self.lows[i])))
            was = self.levels[i]
            self.levels[i] = was + (level - was) * 0.75 if level > was else max(level, was - passed / self.fall)


def fft(x):
    """The frequencies in these samples; their number has to be a power of two."""
    n = len(x)
    if n == 2:
        return [x[0] + x[1], x[0] - x[1]]
    even, odd = fft(x[::2]), [a * b for a, b in zip(TURNS[n], fft(x[1::2]))]
    return [a + b for a, b in zip(even, odd)] + [a - b for a, b in zip(even, odd)]


TURNS = {n: [cmath.exp(-2j * math.pi * k / n) for k in range(n // 2)] for n in (2 ** p for p in range(2, 11))}


class Sound(Reader):
    TROUBLE = "There is no sound output to listen to."

    def __init__(self):
        super().__init__()
        self.ears = Ears()

    @staticmethod
    def _output(enumerator):
        """The output Windows plays to now, and its name."""
        device, name = C.c_void_p(), C.c_void_p()
        need(call(enumerator, 4, [C.c_int, C.c_int, C.c_void_p], 0, 0, C.byref(device)), "finding the sound output")
        need(call(device, 5, [C.c_void_p], C.byref(name)), "reading the sound output")
        text = C.wstring_at(name.value)
        C.windll.ole32.CoTaskMemFree(name)
        return device, text

    def follow(self):
        ole = C.windll.ole32
        ole.CoInitializeEx(None, 0)
        enumerator, device, client, capture, shape = (C.c_void_p() for _ in range(5))
        try:
            need(ole.CoCreateInstance(C.byref(guid(ENUMERATOR[0])), None, 23, C.byref(guid(ENUMERATOR[1])),
                                      C.byref(enumerator)), "opening Windows' sound")
            device, name = self._output(enumerator)
            need(call(device, 3, [C.c_void_p, W.DWORD, C.c_void_p, C.c_void_p], C.byref(guid(CLIENT)), 23, None,
                      C.byref(client)), "opening the sound output")
            need(call(client, 8, [C.c_void_p], C.byref(shape)), "asking how sound comes in")
            kind, channels, rate, _, width, bits, extra = struct.unpack("<HHIIHHH", C.string_at(shape.value, 18))
            if kind == 0xFFFE and extra >= 22:
                kind = struct.unpack("<H", C.string_at(shape.value + 24, 2))[0]
            if (kind, bits) not in ((FLOAT, 32), (WHOLE, 16)):
                raise OSError(f"sound comes in a form this can't read ({kind}, {bits})")
            need(call(client, 3, [C.c_int, W.DWORD, C.c_longlong, C.c_longlong, C.c_void_p, C.c_void_p],
                      0, LOOPBACK, 2_000_000, 0, shape, None), "listening along")
            need(call(client, 14, [C.c_void_p, C.c_void_p], C.byref(guid(CAPTURE)), C.byref(capture)), "listening along")
            need(call(client, 10, []), "listening along")
            self.ears.tune(rate, channels)
            self._listen(enumerator, name, capture, (channels, rate, width, bits))
        finally:
            if client:
                call(client, 11, [])
            release(capture, client, device, enumerator)
            if shape:
                ole.CoTaskMemFree(shape)
            ole.CoUninitialize()

    def _listen(self, enumerator, name, capture, shape):
        channels, rate, width, bits = shape
        frames, data, flags = C.c_uint32(), C.c_void_p(), W.DWORD()
        heard = checked = time.perf_counter()
        while self.wanted():
            now = time.perf_counter()
            need(call(capture, 5, [C.c_void_p], C.byref(frames)), "listening along")
            if frames.value:
                need(call(capture, 3, [C.c_void_p] * 5, C.byref(data), C.byref(frames), C.byref(flags), None, None),
                     "listening along")
                raw = bytes(frames.value * width) if flags.value & SILENT else C.string_at(data.value, frames.value * width)
                need(call(capture, 4, [C.c_uint32], frames.value), "listening along")
                samples = array("f" if bits == 32 else "h", raw)
                self.ears.hear(samples if bits == 32 else array("f", (v / 32768 for v in samples)))
                self.message, heard = "", now
                continue
            if now - heard > 0.05:  # nothing plays: Windows then sends nothing at all
                self.ears.hear(array("f", bytes(4 * channels * int(rate * min(0.5, now - heard)))))
                self.message, heard = "", now
            if now - checked > 2:  # another output was chosen, like a headset: follow it
                checked = now
                device, now_playing = self._output(enumerator)
                release(device)
                if now_playing != name:
                    return
            time.sleep(0.008)
