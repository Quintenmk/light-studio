"""Talking to Windows' own sound and graphics parts (COM objects) with only ctypes."""
import ctypes as C
import uuid

HRESULT = C.c_long


class ComError(OSError):
    def __init__(self, code, action):
        self.code = code & 0xFFFFFFFF
        super().__init__(f"{action} failed (0x{self.code:08X})")


def guid(text):
    return (C.c_ubyte * 16).from_buffer_copy(uuid.UUID(text).bytes_le)


def call(obj, index, types, *args, result=HRESULT):
    """Call method number `index` of an object."""
    table = C.cast(obj, C.POINTER(C.POINTER(C.c_void_p))).contents
    return C.WINFUNCTYPE(result, C.c_void_p, *types)(table[index])(obj, *args)


def need(code, action):
    if code < 0:
        raise ComError(code, action)


def query(obj, name, action):
    out = C.c_void_p()
    need(call(obj, 0, [C.c_void_p, C.c_void_p], C.byref(guid(name)), C.byref(out)), action)
    return out


def release(*objects):
    for obj in objects:
        if obj:
            call(obj, 2, [], result=C.c_ulong)
