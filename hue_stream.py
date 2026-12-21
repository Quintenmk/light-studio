"""Real-time Hue streaming (the channel Hue Sync uses), with only Python and Windows.

The bridge takes color updates over DTLS 1.2 with a pre-shared key
(TLS_PSK_WITH_AES_128_GCM_SHA256). Python has no DTLS, so this file does the handshake itself;
AES-GCM comes from Windows (bcrypt.dll), the rest from hashlib/hmac.

    python hue_stream.py      connect, fade both bars red > green > blue for 6 s, disconnect
"""
import ctypes as C
import hashlib
import hmac
import json
import os
import socket
import struct
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
PORT = 2100
VERSION = b"\xfe\xfd"  # DTLS 1.2
SUITE = 0x00A8         # TLS_PSK_WITH_AES_128_GCM_SHA256
CHANGE_CIPHER, ALERT, HANDSHAKE, DATA = 20, 21, 22, 23


# ---- AES-GCM from Windows ---------------------------------------------------------
class _AuthInfo(C.Structure):
    _fields_ = [("cbSize", C.c_ulong), ("dwInfoVersion", C.c_ulong),
                ("pbNonce", C.c_void_p), ("cbNonce", C.c_ulong),
                ("pbAuthData", C.c_void_p), ("cbAuthData", C.c_ulong),
                ("pbTag", C.c_void_p), ("cbTag", C.c_ulong),
                ("pbMacContext", C.c_void_p), ("cbMacContext", C.c_ulong),
                ("cbAAD", C.c_ulong), ("cbData", C.c_ulonglong), ("dwFlags", C.c_ulong)]


_bc = C.WinDLL("bcrypt")
_bc.BCryptOpenAlgorithmProvider.argtypes = [C.POINTER(C.c_void_p), C.c_wchar_p, C.c_wchar_p, C.c_ulong]
_bc.BCryptSetProperty.argtypes = [C.c_void_p, C.c_wchar_p, C.c_void_p, C.c_ulong, C.c_ulong]
_bc.BCryptGenerateSymmetricKey.argtypes = [C.c_void_p, C.POINTER(C.c_void_p), C.c_void_p, C.c_ulong,
                                           C.c_char_p, C.c_ulong, C.c_ulong]
for _f in (_bc.BCryptEncrypt, _bc.BCryptDecrypt):
    _f.argtypes = [C.c_void_p, C.c_char_p, C.c_ulong, C.c_void_p, C.c_void_p, C.c_ulong,
                   C.c_void_p, C.c_ulong, C.POINTER(C.c_ulong), C.c_ulong]
    _f.restype = C.c_long


def _ok(status, what):
    if status:
        raise OSError(f"{what} failed (0x{status & 0xFFFFFFFF:08X})")


class AesGcm:
    def __init__(self, key):
        alg = C.c_void_p()
        _ok(_bc.BCryptOpenAlgorithmProvider(C.byref(alg), "AES", None, 0), "AES")
        mode = C.create_unicode_buffer("ChainingModeGCM")
        _ok(_bc.BCryptSetProperty(alg, "ChainingMode", mode, C.sizeof(mode), 0), "GCM mode")
        self.key = C.c_void_p()
        _ok(_bc.BCryptGenerateSymmetricKey(alg, C.byref(self.key), None, 0, key, len(key), 0), "AES key")

    def _run(self, fn, nonce, aad, data, tag):
        n, a, t = (C.create_string_buffer(x, len(x)) for x in (nonce, aad, tag))
        info = _AuthInfo(C.sizeof(_AuthInfo), 1, C.cast(n, C.c_void_p), len(nonce), C.cast(a, C.c_void_p),
                         len(aad), C.cast(t, C.c_void_p), len(tag), None, 0, 0, 0, 0)
        out, size = C.create_string_buffer(max(1, len(data))), C.c_ulong()
        status = fn(self.key, data, len(data), C.byref(info), None, 0, out, len(data), C.byref(size), 0)
        return status, out.raw[:size.value], t.raw

    def seal(self, nonce, aad, plain):
        status, cipher, tag = self._run(_bc.BCryptEncrypt, nonce, aad, plain, bytes(16))
        _ok(status, "encrypt")
        return cipher + tag

    def open(self, nonce, aad, sealed):
        status, plain, _ = self._run(_bc.BCryptDecrypt, nonce, aad, sealed[:-16], sealed[-16:])
        _ok(status, "decrypt")
        return plain


def prf(secret, label, seed, size):
    """TLS 1.2 pseudo-random function (SHA-256)."""
    seed, out, a = label + seed, b"", label + seed
    while len(out) < size:
        a = hmac.new(secret, a, hashlib.sha256).digest()
        out += hmac.new(secret, a + seed, hashlib.sha256).digest()
    return out[:size]


# ---- DTLS 1.2 PSK client ------------------------------------------------------------
class Dtls:
    def __init__(self, host, identity, psk, timeout=1.0):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.settimeout(timeout)
        self.sock.connect((host, PORT))
        self.identity, self.psk = identity, psk
        self.epoch, self.seqs, self.keys = 0, {0: 0, 1: 0}, None
        self.msg_seq, self.transcript, self.seen = 0, b"", set()
        self._handshake()

    # building
    def _record(self, kind, body):
        seq = self.seqs[self.epoch]
        self.seqs[self.epoch] += 1
        number = struct.pack(">H", self.epoch) + seq.to_bytes(6, "big")
        if self.epoch:
            aes, iv = self.keys[0]
            aad = number + bytes([kind]) + VERSION + struct.pack(">H", len(body))
            body = number + aes.seal(iv + number, aad, body)  # explicit nonce = record number
        return bytes([kind]) + VERSION + number + struct.pack(">H", len(body)) + body

    def _message(self, kind, body, keep=True):
        size = len(body).to_bytes(3, "big")
        msg = bytes([kind]) + size + struct.pack(">H", self.msg_seq) + b"\0\0\0" + size + body
        self.msg_seq += 1
        if keep:
            self.transcript += msg
        return msg

    # receiving
    def _receive(self, done):
        """Read the bridge's reply until a message type in `done` arrives; returns what came in."""
        got = []
        while True:
            data = self.sock.recv(4096)
            pos = 0
            while pos + 13 <= len(data):
                kind, epoch = data[pos], int.from_bytes(data[pos + 3:pos + 5], "big")
                size = int.from_bytes(data[pos + 11:pos + 13], "big")
                header, body = data[pos:pos + 13], data[pos + 13:pos + 13 + size]
                pos += 13 + size
                if kind == ALERT:
                    raise ConnectionError(f"bridge refused the connection (alert {body.hex() if not epoch else 'encrypted'})")
                if kind == HANDSHAKE and epoch == 1:
                    got.append(("finished", header, body))
                    continue
                if kind != HANDSHAKE:
                    continue
                p = 0
                while p + 12 <= len(body):
                    mtype, mlen = body[p], int.from_bytes(body[p + 1:p + 4], "big")
                    mseq = int.from_bytes(body[p + 4:p + 6], "big")
                    offset, flen = int.from_bytes(body[p + 6:p + 9], "big"), int.from_bytes(body[p + 9:p + 12], "big")
                    if offset or flen != mlen:
                        raise ConnectionError("bridge sent a split handshake message; not supported")
                    msg, p = body[p:p + 12 + flen], p + 12 + flen
                    if mseq not in self.seen:  # skip resent copies
                        self.seen.add(mseq)
                        got.append((mtype, msg, msg[12:]))
            if any(item[0] in done for item in got):
                return got

    def _flight(self, build, done, tries=4):
        """Send a flight of records (rebuilt each try) and wait for the answer."""
        for _ in range(tries):
            self.sock.send(build())
            try:
                return self._receive(done)
            except socket.timeout:
                continue
        raise ConnectionError("Hue bridge did not answer the streaming handshake")

    def _handshake(self):
        client_random = struct.pack(">I", int(time.time())) + os.urandom(28)

        def hello(cookie):
            return (VERSION + client_random + b"\x00" + bytes([len(cookie)]) + cookie
                    + struct.pack(">HH", 2, SUITE) + b"\x01\x00")

        first = self._message(1, hello(b""), keep=False)
        got = self._flight(lambda: self._record(HANDSHAKE, first), {3, 14})
        if got[0][0] == 3:  # HelloVerifyRequest: say hello again with its cookie
            body = got[0][2]
            cookie = body[3:3 + body[2]]
            self.seen.clear()  # the server may number its next messages from 0 again
            second = self._message(1, hello(cookie))
            got = self._flight(lambda: self._record(HANDSHAKE, second), {14})
        else:
            self.transcript = first + self.transcript
        server_random = None
        for mtype, msg, body in got:
            if mtype in (2, 12, 14):
                self.transcript += msg
            if mtype == 2:
                server_random = body[2:34]
                at = 35 + body[34]
                if int.from_bytes(body[at:at + 2], "big") != SUITE:
                    raise ConnectionError("bridge chose an unexpected cipher suite")
        if server_random is None:
            raise ConnectionError("no ServerHello from the bridge")

        n = len(self.psk)
        premaster = struct.pack(">H", n) + bytes(n) + struct.pack(">H", n) + self.psk
        master = prf(premaster, b"master secret", client_random + server_random, 48)
        block = prf(master, b"key expansion", server_random + client_random, 40)
        self.keys = ((AesGcm(block[0:16]), block[32:36]), (AesGcm(block[16:32]), block[36:40]))

        key_exchange = self._message(16, struct.pack(">H", len(self.identity)) + self.identity)
        verify = prf(master, b"client finished", hashlib.sha256(self.transcript).digest(), 12)
        finished = self._message(20, verify)

        def last_flight():
            self.epoch = 0
            out = self._record(HANDSHAKE, key_exchange) + self._record(CHANGE_CIPHER, b"\x01")
            self.epoch = 1
            return out + self._record(HANDSHAKE, finished)

        got = self._flight(last_flight, {"finished"})
        header, body = next(item[1:] for item in got if item[0] == "finished")
        aes, iv = self.keys[1]
        number = header[3:11]
        aad = number + bytes([HANDSHAKE]) + VERSION + struct.pack(">H", len(body) - 24)
        reply = aes.open(iv + body[:8], aad, body[8:])
        expected = prf(master, b"server finished", hashlib.sha256(self.transcript).digest(), 12)
        if reply[12:] != expected:
            raise ConnectionError("bridge's handshake check did not match")
        self.sock.settimeout(None)

    def send(self, payload):
        self.sock.send(self._record(DATA, payload))

    def close(self):
        try:
            self.sock.send(self._record(ALERT, b"\x01\x00"))  # close_notify
        except OSError:
            pass
        self.sock.close()


# ---- Hue side ------------------------------------------------------------------------
def config():
    return json.loads((HERE / "hue.json").read_text(encoding="utf-8"))


def set_streaming(conf, on):
    """Claim (or release) the entertainment area for streaming."""
    url = f"http://{conf['bridge']}/api/{conf['key']}/groups/{conf.get('area', '200')}"
    body = json.dumps({"stream": {"active": on}}).encode()
    reply = json.loads(urllib.request.urlopen(urllib.request.Request(url, body, method="PUT"), timeout=3).read())
    errors = [item["error"]["description"] for item in reply if "error" in item]
    if errors:
        raise ConnectionError(errors[0])


def frame(lights):
    """lights: (light id, (r, g, b) from 0 to 1). Version 1 stream message, RGB."""
    out = b"HueStream" + bytes([1, 0, 0, 0, 0, 0, 0])
    for light, color in lights:
        out += bytes([0]) + struct.pack(">HHHH", light, *(round(65535 * min(1.0, max(0.0, v))) for v in color))
    return out


def connect(conf):
    """Claim the area and open the encrypted link. Release it again with disconnect()."""
    set_streaming(conf, True)
    for attempt in range(3):  # the bridge sometimes needs a moment after the area is claimed
        try:
            return Dtls(conf["bridge"], conf["key"].encode(), bytes.fromhex(conf["clientkey"]))
        except (OSError, ConnectionError):
            if attempt == 2:
                set_streaming(conf, False)
                raise
            time.sleep(0.5)


def disconnect(conf, link):
    link.close()
    try:
        set_streaming(conf, False)
    except (OSError, ConnectionError):
        pass


if __name__ == "__main__":
    conf = config()
    ids = [int(conf[side]) for side in ("left", "right")]
    started = time.monotonic()
    link = connect(conf)
    print(f"Connected in {(time.monotonic() - started) * 1000:.0f} ms. Fading red > green > blue...", flush=True)
    sent, start = 0, time.monotonic()
    try:
        while (t := time.monotonic() - start) < 6:
            phase = t / 2
            k, f = int(phase) % 3, phase - int(phase)
            color = [0.0, 0.0, 0.0]
            color[k], color[(k + 1) % 3] = 1 - f, f
            link.send(frame([(ids[0], color), (ids[1], color[::-1])]))
            sent += 1
            time.sleep(0.02)
    finally:
        disconnect(conf, link)
    print(f"Sent {sent} updates in 6 s ({sent / 6:.0f} per second). Released the bars.")
