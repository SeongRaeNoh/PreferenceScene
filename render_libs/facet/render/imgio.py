from __future__ import annotations

import struct
import zlib

import numpy as np

_PIXEL = {0: (np.dtype("<u4"), 4), 1: (np.dtype("<f2"), 2), 2: (np.dtype("<f4"), 4)}
_LINES_PER_CHUNK = {0: 1, 2: 1, 3: 16}
MAGIC = 20000630


def _undo_zip(raw: bytes) -> np.ndarray:
    t = np.frombuffer(zlib.decompress(raw), dtype=np.uint8).astype(np.int64)
    if t.size == 0:
        return t.astype(np.uint8)
    t[1:] -= 128
    t = np.cumsum(t) % 256
    out = np.empty_like(t)
    half = (t.size + 1) // 2
    out[0::2] = t[:half]
    out[1::2] = t[half:]
    return out.astype(np.uint8)


def read_exr(path: str) -> dict[str, np.ndarray]:
    with open(path, "rb") as fh:
        data = fh.read()
    magic, version = struct.unpack_from("<ii", data, 0)
    if magic != MAGIC:
        raise ValueError(f"{path}: not an OpenEXR file")
    if version & 0x200 or version & 0x1000:
        raise ValueError(f"{path}: tiled or multi-part EXR is not supported")
    pos = 8
    attrs: dict[str, bytes] = {}
    while True:
        end = data.index(b"\0", pos)
        name = data[pos:end].decode()
        pos = end + 1
        if not name:
            break
        end = data.index(b"\0", pos)
        pos = end + 1
        (size,) = struct.unpack_from("<i", data, pos)
        pos += 4
        attrs[name] = data[pos:pos + size]
        pos += size
    chl = attrs["channels"]
    channels = []
    p = 0
    while chl[p] != 0:
        e = chl.index(b"\0", p)
        nm = chl[p:e].decode()
        p = e + 1
        ptype, _linear, xs, ys = struct.unpack_from("<iB3xii", chl, p)
        p += 16
        if xs != 1 or ys != 1:
            raise ValueError(f"{path}: subsampled channels are not supported")
        channels.append((nm, ptype))
    comp = attrs["compression"][0]
    if comp not in _LINES_PER_CHUNK:
        raise ValueError(f"{path}: compression {comp} is not supported (use NONE, ZIPS or ZIP)")
    xmin, ymin, xmax, ymax = struct.unpack("<iiii", attrs["dataWindow"])
    W, H = xmax - xmin + 1, ymax - ymin + 1
    lpc = _LINES_PER_CHUNK[comp]
    n_chunks = (H + lpc - 1) // lpc
    offsets = struct.unpack_from(f"<{n_chunks}Q", data, pos)
    out = {nm: np.empty((H, W), dtype=_PIXEL[pt][0]) for nm, pt in channels}
    line_bytes = sum(_PIXEL[pt][1] for _, pt in channels) * W
    for off in offsets:
        y, size = struct.unpack_from("<ii", data, off)
        raw = data[off + 8: off + 8 + size]
        nl = min(lpc, ymax - y + 1)
        buf = np.frombuffer(raw, dtype=np.uint8) if (comp == 0 or size == line_bytes * nl) else _undo_zip(raw)
        if buf.size != line_bytes * nl:
            raise ValueError(f"{path}: chunk at y={y} has {buf.size} bytes, expected {line_bytes * nl}")
        o = 0
        for li in range(nl):
            row = y - ymin + li
            for nm, pt in channels:
                dt, nb = _PIXEL[pt]
                out[nm][row] = np.frombuffer(buf[o:o + nb * W].tobytes(), dtype=dt)
                o += nb * W
    return out


def read_single(path: str) -> np.ndarray:
    ch = read_exr(path)
    return next(iter(ch.values()))


def write_png16(path: str, arr: np.ndarray) -> None:
    a = np.ascontiguousarray(np.asarray(arr).astype(">u2"))
    if a.ndim != 2:
        raise ValueError("write_png16 expects a 2-D array")
    h, w = a.shape
    raw = b"".join(b"\x00" + a[i].tobytes() for i in range(h))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 16, 0, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)


def read_png16(path: str) -> np.ndarray:
    with open(path, "rb") as fh:
        data = fh.read()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"{path}: not a PNG")
    pos, idat = 8, b""
    w = h = 0
    while pos < len(data):
        (n,) = struct.unpack_from(">I", data, pos)
        tag = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + n]
        if tag == b"IHDR":
            w, h, depth, ctype = struct.unpack_from(">IIBB", body)
            if depth != 16 or ctype != 0:
                raise ValueError(f"{path}: not a 16-bit grayscale PNG")
        elif tag == b"IDAT":
            idat += body
        pos += 12 + n
    raw = np.frombuffer(zlib.decompress(idat), dtype=np.uint8).reshape(h, 1 + 2 * w)
    if raw[:, 0].any():
        raise ValueError(f"{path}: PNG row filters are not supported")
    return raw[:, 1:].copy().view(">u2").astype(np.uint16)
