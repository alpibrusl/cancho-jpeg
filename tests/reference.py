"""A second baseline JPEG decoder, in Python, for the judge: slow, plain, and sharing no code with src/jpeg.cho.

It reads a picture's segments, decodes the scan to coefficients, and turns them into pixels by libjpeg's default
method (jidctint.c's integer inverse DCT, the triangle upsampling of jdsample.c, jdcolor.c's fixed point). The judge
first shows that these pixels are Pillow's, picture by picture, and only then holds the cancho decoder's coefficients
to this one's. The standard Huffman tables are not typed here: they are read from a picture Pillow wrote.
"""
import io

import numpy as np
from PIL import Image

ZIGZAG = [0, 1, 8, 16, 9, 2, 3, 10, 17, 24, 32, 25, 18, 11, 4, 5, 12, 19, 26, 33, 40, 48, 41, 34, 27, 20, 13, 6, 7, 14, 21, 28, 35, 42, 49, 56,
          57, 50, 43, 36, 29, 22, 15, 23, 30, 37, 44, 51, 58, 59, 52, 45, 38, 31, 39, 46, 53, 60, 61, 54, 47, 55, 62, 63]
ALONE = {0xD8, 0xD9, 0x01} | set(range(0xD0, 0xD8))


def walk(data):
    """Every segment as (marker, where its contents begin, their length), up to EOI or the end of the bytes."""
    found, at, n = [], 0, len(data)
    while at + 2 <= n and data[at] == 0xFF:
        while at + 1 < n and data[at + 1] == 0xFF:
            at += 1
        if at + 2 > n or data[at + 1] == 0:
            break
        m = data[at + 1]
        if m in ALONE:
            found.append((m, at + 2, 0))
            at += 2
        else:
            if at + 4 > n:
                break
            length = data[at + 2] * 256 + data[at + 3]
            if length < 2 or at + 2 + length > n:
                break
            found.append((m, at + 4, length - 2))
            at += 2 + length
            if m == 0xDA:
                while at + 1 < n and not (data[at] == 0xFF and data[at + 1] not in (0, 0xFF) and not 0xD0 <= data[at + 1] <= 0xD7):
                    at += 1
                if at + 1 >= n:
                    break
        if m == 0xD9:
            break
    return found


def codes(counts, values):
    """{(length, code): value} of a Huffman table."""
    table, code, k = {}, 0, 0
    for length in range(1, 17):
        for _ in range(counts[length - 1]):
            table[(length, code)] = values[k]
            code += 1
            k += 1
        code <<= 1
    return table


def standard_tables():
    """libjpeg's standard tables, from a picture Pillow wrote without `optimize`."""
    out = io.BytesIO()
    Image.new("RGB", (16, 16)).save(out, "JPEG", quality=75)
    return tables_of(out.getvalue())


def tables_of(data):
    tables = {}
    for m, at, length in walk(data):
        if m == 0xC4:
            end = at + length
            while at < end:
                counts = list(data[at + 1:at + 17])
                total = sum(counts)
                tables[(data[at] >> 4, data[at] & 15)] = codes(counts, list(data[at + 17:at + 17 + total]))
                at += 17 + total
    return tables


def parse(data):
    """The frame: size, components [(id, h, v, tq, td, ta)], quantization tables in zigzag order, interval, scan."""
    frame = dict(q={}, interval=0, tables=tables_of(data), components=[])
    for m, at, length in walk(data):
        if m == 0xDB:
            end = at + length
            while at < end:
                frame["q"][data[at] & 15] = list(data[at + 1:at + 65])
                at += 65
        elif m == 0xC0:
            frame["height"], frame["width"] = data[at + 1] * 256 + data[at + 2], data[at + 3] * 256 + data[at + 4]
            frame["components"] = [[data[at + 6 + 3 * c], data[at + 7 + 3 * c] >> 4, data[at + 7 + 3 * c] & 15, data[at + 8 + 3 * c]] for c in range(data[at + 5])]
        elif m == 0xDD:
            frame["interval"] = data[at] * 256 + data[at + 1]
        elif m == 0xDA:
            for c in range(data[at]):
                frame["components"][c] += [data[at + 2 + 2 * c] >> 4, data[at + 2 + 2 * c] & 15]
            frame["scan"] = at + length
    if len(frame["components"]) == 1:
        frame["components"][0][1:3] = [1, 1]
    standard = None
    for comp in frame["components"]:
        for key in ((0, comp[4]), (1, comp[5])):
            if key not in frame["tables"]:
                standard = standard or standard_tables()
                frame["tables"][key] = standard[key]
    return frame


class Bits:
    def __init__(self, chunk):
        chunk = chunk.replace(b"\xff\x00", b"\xff")
        self.text = bin(int.from_bytes(b"\x01" + chunk, "big"))[3:] + "1" * 64
        self.at = 0

    def take(self, n):
        v = int(self.text[self.at:self.at + n], 2) if n else 0
        self.at += n
        return v

    def symbol(self, table):
        code = 0
        for length in range(1, 17):
            code = code * 2 + int(self.text[self.at + length - 1])
            if (length, code) in table:
                self.at += length
                return table[(length, code)]
        raise ValueError("no such code")


def extend(v, n):
    return v - (1 << n) + 1 if n and v < (1 << (n - 1)) else v


def coefficients(data, frame=None):
    """Every block of the scan, in its order: an array of blocks x 64, natural order, as coded."""
    f = frame or parse(data)
    comps = f["components"]
    hmax, vmax = comps[0][1], comps[0][2]
    mx, my = -(-f["width"] // (8 * hmax)), -(-f["height"] // (8 * vmax))
    end = f["scan"]
    while not (data[end] == 0xFF and data[end + 1] not in (0, 0xFF) and not 0xD0 <= data[end + 1] <= 0xD7):
        end += 1
    body = bytes(data[f["scan"]:end])
    chunks, start, i = [], 0, 0
    while i + 1 < len(body):
        if body[i] == 0xFF and 0xD0 <= body[i + 1] <= 0xD7:
            chunks.append(body[start:i])
            start = i + 2
            i += 2
        elif body[i] == 0xFF:
            i += 2
        else:
            i += 1
    chunks.append(body[start:])
    out = []
    done = 0
    bits = Bits(chunks[0])
    pred = [0] * len(comps)
    for _ in range(mx * my):
        if f["interval"] and done and done % f["interval"] == 0:
            bits = Bits(chunks[done // f["interval"]])
            pred = [0] * len(comps)
        for c, (_, h, v, _, td, ta) in enumerate(comps):
            dc, ac = f["tables"][(0, td)], f["tables"][(1, ta)]
            for _ in range(h * v):
                block = [0] * 64
                s = bits.symbol(dc)
                pred[c] += extend(bits.take(s), s)
                block[0] = pred[c]
                k = 1
                while k < 64:
                    rs = bits.symbol(ac)
                    r, s = rs >> 4, rs & 15
                    if s == 0:
                        if r != 15:
                            break
                        k += 16
                    else:
                        k += r
                        block[ZIGZAG[k]] = extend(bits.take(s), s)
                        k += 1
                out.append(block)
        done += 1
    return np.array(out, dtype=np.int64)


def islow(d):
    """jidctint.c's jpeg_idct_islow on blocks x 8 x 8 of coefficients already multiplied by their table."""
    def half(d, shift, axis):
        d = np.moveaxis(d, axis, -1)
        d0, d1, d2, d3, d4, d5, d6, d7 = [d[..., i] for i in range(8)]
        z1 = (d2 + d6) * 4433
        t2, t3 = z1 - d6 * 15137, z1 + d2 * 6270
        t0, t1 = (d0 + d4) << 13, (d0 - d4) << 13
        t10, t13, t11, t12 = t0 + t3, t0 - t3, t1 + t2, t1 - t2
        z1, z2, z3, z4 = d7 + d1, d5 + d3, d7 + d3, d5 + d1
        z5 = (z3 + z4) * 9633
        o0, o1, o2, o3 = d7 * 2446, d5 * 16819, d3 * 25172, d1 * 12299
        z1, z2, z3, z4 = z1 * -7373, z2 * -20995, z3 * -16069 + z5, z4 * -3196 + z5
        o0, o1, o2, o3 = o0 + z1 + z3, o1 + z2 + z4, o2 + z2 + z3, o3 + z1 + z4
        r = np.stack([t10 + o3, t11 + o2, t12 + o1, t13 + o0, t13 - o0, t12 - o1, t11 - o2, t10 - o3], -1)
        return np.moveaxis((r + (1 << (shift - 1))) >> shift, -1, axis)
    return np.clip(half(half(d, 11, 1), 18, 2) + 128, 0, 255)


def planes(data, frame=None, coefs=None):
    """Each component's samples, as high and as wide as its blocks."""
    f = frame or parse(data)
    coefs = coefficients(data, f) if coefs is None else coefs
    comps = f["components"]
    hmax, vmax = comps[0][1], comps[0][2]
    mx, my = -(-f["width"] // (8 * hmax)), -(-f["height"] // (8 * vmax))
    each = sum(c[1] * c[2] for c in comps)
    by_mcu = coefs.reshape(my, mx, each, 64)
    out, first = [], 0
    for _, h, v, tq, _, _ in comps:
        q = np.zeros(64, np.int64)
        q[ZIGZAG] = f["q"][tq]
        blocks = by_mcu[:, :, first:first + h * v].reshape(my, mx, v, h, 8, 8) * q.reshape(8, 8)
        first += h * v
        samples = islow(blocks.reshape(-1, 8, 8)).reshape(my, mx, v, h, 8, 8)
        out.append(samples.transpose(0, 2, 4, 1, 3, 5).reshape(my * v * 8, mx * h * 8))
    return out


def wider(p):
    """jdsample.c's h2v1_fancy_upsample on each row."""
    left = np.concatenate([p[:, :1], p[:, :-1]], 1)
    right = np.concatenate([p[:, 1:], p[:, -1:]], 1)
    out = np.empty((p.shape[0], p.shape[1] * 2), np.int64)
    out[:, 0::2] = (p * 3 + left + 1) >> 2
    out[:, 1::2] = (p * 3 + right + 2) >> 2
    out[:, 0], out[:, -1] = p[:, 0], p[:, -1]
    return out


def wider_and_higher(p):
    """jdsample.c's h2v2_fancy_upsample: the rows above the first and below the last are those rows again."""
    up = np.concatenate([p[:1], p[:-1]], 0)
    down = np.concatenate([p[1:], p[-1:]], 0)
    out = np.empty((p.shape[0] * 2, p.shape[1] * 2), np.int64)
    for row, other in ((0, up), (1, down)):
        s = p * 3 + other
        left = np.concatenate([s[:, :1], s[:, :-1]], 1)
        right = np.concatenate([s[:, 1:], s[:, -1:]], 1)
        out[row::2, 0::2] = (s * 3 + left + 8) >> 4
        out[row::2, 1::2] = (s * 3 + right + 7) >> 4
        out[row::2, 0] = (s[:, 0] * 4 + 8) >> 4
        out[row::2, -1] = (s[:, -1] * 4 + 7) >> 4
    return out


def pixels(data, frame=None, coefs=None):
    """The picture as Pillow gives it: height x width (grey) or height x width x 3."""
    f = frame or parse(data)
    p = planes(data, f, coefs)
    w, h = f["width"], f["height"]
    if len(p) == 1:
        return p[0][:h, :w].astype(np.uint8)
    hmax, vmax = f["components"][0][1], f["components"][0][2]
    cw, ch = -(-w // hmax), -(-h // vmax)
    colour = []
    for c in p[1:]:
        c = c[:ch, :cw]
        if hmax == 2 and vmax == 1:
            c = wider(c) if cw > 2 else np.repeat(c, 2, 1)
        elif hmax == 2 and vmax == 2:
            c = wider_and_higher(c) if cw > 2 else np.repeat(np.repeat(c, 2, 0), 2, 1)
        colour.append(c[:h, :w] - 128)
    y, cb, cr = p[0][:h, :w], colour[0], colour[1]
    r = y + ((91881 * cr + 32768) >> 16)
    g = y + ((-22554 * cb + 32768 - 46802 * cr) >> 16)
    b = y + ((116130 * cb + 32768) >> 16)
    return np.clip(np.stack([r, g, b], -1), 0, 255).astype(np.uint8)
