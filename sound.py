"""Finds the beat in whatever this PC plays, by listening along with its sound output (WASAPI loopback).

It never touches the microphone, and it only keeps a few numbers: how loud it is, and when the last beats were.
"""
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
    """Give it sound as it comes in; it keeps the beats and how loud it is, whatever the volume is set to."""
    BASS = 140       # a beat is a sudden rise below this many Hz
    STEP = 0.01      # it judges this many seconds at a time, looking at three of them together:
    #                  a deep note takes that long to go up and down once
    REST = 0.17      # two beats are at least this far apart
    FLOOR = 0.0002   # anything softer counts as silence

    def __init__(self, rate=48000, channels=2):
        self.beats, self.bass, self.loud, self.sense = (), 0.0, 0.0, 0.5
        self.count, self.last, self.hit = 0, -9.0, 0.0  # the last beat, and how loud it was
        self.steps, self.energy = (0.0,) * 7, 0.0
        self.usual = 0.0  # the usual bass over the last second
        self.top_bass = self.top_loud = self.FLOOR  # the loudest of the last seconds: that counts as full
        self.tune(rate, channels)

    def tune(self, rate, channels):
        """How the sound comes in. Averaging neighbors to about 6000 per second is plenty for bass."""
        group = max(1, round(rate / 6000))
        self.chunk, self.rate, self.rest = group * channels, rate / group, array("f")
        self.size = max(1, round(self.rate * self.STEP))
        turn = 2 * math.pi * self.BASS / self.rate  # a standard second-order low-pass filter
        alpha, cos = math.sin(turn) / math.sqrt(2), math.cos(turn)
        self.b, self.a1, self.a2 = (1 - cos) / 2 / (1 + alpha), -2 * cos / (1 + alpha), (1 - alpha) / (1 + alpha)
        self.x1 = self.x2 = self.y1 = self.y2 = 0.0
        self.sum_bass = self.sum_all = 0.0
        self.seen = 0

    def hears(self):
        """Did anything play in the last half minute?"""
        return self.top_loud > self.FLOOR

    def hear(self, samples, now):
        """samples: an array of floats, all channels in turn; the last of them was played at `now`."""
        if self.rest:
            samples = self.rest + samples
        chunk, whole = self.chunk, len(samples) // self.chunk * self.chunk
        self.rest = samples[whole:]
        left = whole // chunk
        b, a1, a2, x1, x2, y1, y2 = self.b, self.a1, self.a2, self.x1, self.x2, self.y1, self.y2
        for i in range(0, whole, chunk):
            x = sum(samples[i:i + chunk]) / chunk
            y = b * (x + 2 * x1 + x2) - a1 * y1 - a2 * y2
            x2, x1, y2, y1 = x1, x, y1, y
            self.sum_bass += y * y
            self.sum_all += x * x
            self.seen += 1
            left -= 1
            if self.seen >= self.size:
                self._judge(self.sum_bass / self.seen, self.sum_all / self.seen, now - left / self.rate)
                self.sum_bass = self.sum_all = 0.0
                self.seen = 0
        self.x1, self.x2, self.y1, self.y2 = x1, x2, y1, y2

    def _judge(self, bass, loud, at):
        """bass and loud: the energy in this step."""
        self.steps = (bass, *self.steps[:6])
        bass, before = math.sqrt(sum(self.steps[:3]) / 3), math.sqrt(sum(self.steps[4:7]) / 3)
        self.energy += (loud - self.energy) * 0.25
        loud = math.sqrt(self.energy)
        self.top_bass = max(bass, self.top_bass * 0.998, self.FLOOR)  # halves in about 3.5 seconds
        self.top_loud = max(loud, self.top_loud * 0.998, self.FLOOR)
        level, since = bass / self.top_bass, at - self.last
        self.bass = max(level, self.bass * 0.95)
        self.loud += (loud / self.top_loud - self.loud) * 0.06
        # A beat rises suddenly, stands out from the usual bass, is more than noise, and isn't an echo of the
        # beat before it: right after a loud beat only an equally loud one counts, and less is needed after that
        echo = self.hit * math.exp(-since / (0.9 - 0.6 * self.sense))
        if since > self.REST and level > 0.25 and bass > 1.3 * before and bass > max(1.25 * self.usual, echo, 0.3 * loud):
            self.beats = ((at, level, self.count), *self.beats[:7])
            self.count, self.last, self.hit = self.count + 1, at, bass
        elif self.beats and since < 0.08 and bass > self.hit:  # it was still getting louder
            self.hit = bass
            self.beats = ((self.last, level, self.beats[0][2]), *self.beats[1:])
        self.usual += (bass - self.usual) * 0.012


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
                self.ears.hear(samples if bits == 32 else array("f", (v / 32768 for v in samples)), now)
                self.message, heard = "", now
                continue
            if now - heard > 0.05:  # nothing plays: Windows then sends nothing at all
                self.ears.hear(array("f", bytes(4 * channels * int(rate * min(0.5, now - heard)))), now)
                self.message, heard = "", now
            if now - checked > 2:  # another output was chosen, like a headset: follow it
                checked = now
                device, now_playing = self._output(enumerator)
                release(device)
                if now_playing != name:
                    return
            time.sleep(0.008)
