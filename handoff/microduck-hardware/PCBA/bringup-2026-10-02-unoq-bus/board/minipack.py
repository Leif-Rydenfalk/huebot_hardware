"""Minimal MessagePack pack/unpack - stdlib only.

Covers exactly what the Arduino RouterBridge RPC needs: nil, bool, int,
float, str, bin, array, map. No extension types.
"""
import struct


def packb(o):
    out = bytearray()
    _pack(o, out)
    return bytes(out)


def _pack(o, out):
    if o is None:
        out.append(0xC0)
    elif o is True:
        out.append(0xC3)
    elif o is False:
        out.append(0xC2)
    elif isinstance(o, int):
        _pack_int(o, out)
    elif isinstance(o, float):
        out.append(0xCB)
        out.extend(struct.pack(">d", o))
    elif isinstance(o, str):
        b = o.encode("utf-8")
        n = len(b)
        if n < 32:
            out.append(0xA0 | n)
        elif n < 256:
            out.append(0xD9)
            out.append(n)
        elif n < 65536:
            out.append(0xDA)
            out.extend(struct.pack(">H", n))
        else:
            out.append(0xDB)
            out.extend(struct.pack(">I", n))
        out.extend(b)
    elif isinstance(o, (bytes, bytearray)):
        n = len(o)
        if n < 256:
            out.append(0xC4)
            out.append(n)
        elif n < 65536:
            out.append(0xC5)
            out.extend(struct.pack(">H", n))
        else:
            out.append(0xC6)
            out.extend(struct.pack(">I", n))
        out.extend(o)
    elif isinstance(o, (list, tuple)):
        n = len(o)
        if n < 16:
            out.append(0x90 | n)
        elif n < 65536:
            out.append(0xDC)
            out.extend(struct.pack(">H", n))
        else:
            out.append(0xDD)
            out.extend(struct.pack(">I", n))
        for x in o:
            _pack(x, out)
    elif isinstance(o, dict):
        n = len(o)
        if n < 16:
            out.append(0x80 | n)
        elif n < 65536:
            out.append(0xDE)
            out.extend(struct.pack(">H", n))
        else:
            out.append(0xDF)
            out.extend(struct.pack(">I", n))
        for k, v in o.items():
            _pack(k, out)
            _pack(v, out)
    else:
        raise TypeError("minipack cannot pack %r" % type(o))


def _pack_int(o, out):
    if 0 <= o < 128:
        out.append(o)
    elif -32 <= o < 0:
        out.append(o + 256)
    elif 0 <= o < 256:
        out.append(0xCC)
        out.append(o)
    elif 0 <= o < 65536:
        out.append(0xCD)
        out.extend(struct.pack(">H", o))
    elif 0 <= o < 2**32:
        out.append(0xCE)
        out.extend(struct.pack(">I", o))
    elif 0 <= o < 2**64:
        out.append(0xCF)
        out.extend(struct.pack(">Q", o))
    elif -128 <= o < 0:
        out.append(0xD0)
        out.extend(struct.pack(">b", o))
    elif -32768 <= o < 0:
        out.append(0xD1)
        out.extend(struct.pack(">h", o))
    elif -(2**31) <= o < 0:
        out.append(0xD2)
        out.extend(struct.pack(">i", o))
    else:
        out.append(0xD3)
        out.extend(struct.pack(">q", o))


class Incomplete(Exception):
    """Not enough bytes yet."""


class Unpacker:
    """Streaming unpacker: feed() bytes, iterate to get whole objects."""

    def __init__(self):
        self.buf = bytearray()

    def feed(self, data):
        self.buf.extend(data)

    def __iter__(self):
        return self

    def __next__(self):
        if not self.buf:
            raise StopIteration
        try:
            obj, n = _unpack(self.buf, 0)
        except Incomplete:
            raise StopIteration
        del self.buf[:n]
        return obj


def unpackb(data):
    obj, _ = _unpack(memoryview(bytes(data)), 0)
    return obj


def _need(b, i, n):
    if len(b) < i + n:
        raise Incomplete()


def _unpack(b, i):
    _need(b, i, 1)
    c = b[i]
    i += 1
    if c <= 0x7F:
        return c, i
    if c >= 0xE0:
        return c - 256, i
    if 0x80 <= c <= 0x8F:
        return _map(b, i, c & 0x0F)
    if 0x90 <= c <= 0x9F:
        return _arr(b, i, c & 0x0F)
    if 0xA0 <= c <= 0xBF:
        return _str(b, i, c & 0x1F)
    if c == 0xC0:
        return None, i
    if c == 0xC2:
        return False, i
    if c == 0xC3:
        return True, i
    if c in (0xC4, 0xC5, 0xC6):
        w = {0xC4: 1, 0xC5: 2, 0xC6: 4}[c]
        _need(b, i, w)
        n = int.from_bytes(bytes(b[i:i + w]), "big")
        i += w
        _need(b, i, n)
        return bytes(b[i:i + n]), i + n
    if c == 0xCA:
        _need(b, i, 4)
        return struct.unpack(">f", bytes(b[i:i + 4]))[0], i + 4
    if c == 0xCB:
        _need(b, i, 8)
        return struct.unpack(">d", bytes(b[i:i + 8]))[0], i + 8
    if c in (0xCC, 0xCD, 0xCE, 0xCF):
        w = 1 << (c - 0xCC)
        _need(b, i, w)
        return int.from_bytes(bytes(b[i:i + w]), "big"), i + w
    if c in (0xD0, 0xD1, 0xD2, 0xD3):
        w = 1 << (c - 0xD0)
        _need(b, i, w)
        return int.from_bytes(bytes(b[i:i + w]), "big", signed=True), i + w
    if c in (0xD9, 0xDA, 0xDB):
        w = {0xD9: 1, 0xDA: 2, 0xDB: 4}[c]
        _need(b, i, w)
        n = int.from_bytes(bytes(b[i:i + w]), "big")
        return _str(b, i + w, n)
    if c in (0xDC, 0xDD):
        w = 2 if c == 0xDC else 4
        _need(b, i, w)
        n = int.from_bytes(bytes(b[i:i + w]), "big")
        return _arr(b, i + w, n)
    if c in (0xDE, 0xDF):
        w = 2 if c == 0xDE else 4
        _need(b, i, w)
        n = int.from_bytes(bytes(b[i:i + w]), "big")
        return _map(b, i + w, n)
    raise ValueError("minipack: unsupported msgpack byte 0x%02X" % c)


def _str(b, i, n):
    _need(b, i, n)
    return bytes(b[i:i + n]).decode("utf-8", "replace"), i + n


def _arr(b, i, n):
    out = []
    for _ in range(n):
        v, i = _unpack(b, i)
        out.append(v)
    return out, i


def _map(b, i, n):
    out = {}
    for _ in range(n):
        k, i = _unpack(b, i)
        v, i = _unpack(b, i)
        out[k] = v
    return out, i
