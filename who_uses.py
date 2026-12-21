"""Poll for 12 s: can each keyboard HID channel be opened exclusively? Sends nothing to the device."""
import collections
import ctypes as C
import time

import apex

k32 = C.WinDLL("kernel32", use_last_error=True)
k32.CreateFileW.restype = C.c_void_p
k32.CreateFileW.argtypes = [C.c_wchar_p, C.c_uint32, C.c_uint32, C.c_void_p, C.c_uint32, C.c_uint32, C.c_void_p]
k32.CloseHandle.argtypes = [C.c_void_p]
INVALID = C.c_void_p(-1).value
MEANING = {0: "free", 5: "access denied (normal for typing channels)", 32: "IN USE by another program"}

apex.hid.hid_init()
first = apex.hid.hid_enumerate(apex.VID, apex.PID)
channels, node = [], first
while node:
    n = node.contents
    channels.append((n.interface, n.usage_page, n.usage, n.path.decode()))
    node = n.next
apex.hid.hid_free_enumeration(first)

results = collections.defaultdict(collections.Counter)
end = time.monotonic() + 12
while time.monotonic() < end:
    for ch in channels:
        handle = k32.CreateFileW(ch[3], 0xC0000000, 0, None, 3, 0, None)
        if handle == INVALID:
            results[ch][C.get_last_error()] += 1
        else:
            k32.CloseHandle(handle)
            results[ch][0] += 1
    time.sleep(0.01)
for ch in sorted(channels):
    summary = ", ".join(f"{MEANING.get(code, f'error {code}')}: {n}x" for code, n in results[ch].items())
    print(f"interface {ch[0]} usage {ch[1]:04x}:{ch[2]:04x} -> {summary}")
