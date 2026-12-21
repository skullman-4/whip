"""Draws whip.ico (Whip's desktop icon) with the standard library only: a rounded square with the
accent gradient and a white W, anti-aliased by supersampling. Run: python make_icon.py"""
import os
import struct
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
W_POLY = [(50, 66), (88, 66), (104, 146), (122, 92), (134, 92), (152, 146), (168, 66), (206, 66),
          (168, 192), (144, 192), (128, 140), (112, 192), (88, 192)]


def inside(px, py, poly):
    c = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > py) != (y2 > py) and px < (x2 - x1) * (py - y1) / (y2 - y1) + x1:
            c = not c
    return c


def in_rounded(px, py, size, r):
    x = min(px, size - px)
    y = min(py, size - py)
    if x >= r or y >= r:
        return 0 <= px <= size and 0 <= py <= size
    return (x - r) ** 2 + (y - r) ** 2 <= r * r


def render(size):
    ss = 4
    k = 256 / size
    rows = []
    c1, c2 = (255, 77, 94), (255, 138, 92)
    for y in range(size):
        row = bytearray([0])
        for x in range(size):
            bg = wt = 0
            for sy in range(ss):
                for sx in range(ss):
                    X = (x + (sx + .5) / ss) * k
                    Y = (y + (sy + .5) / ss) * k
                    if in_rounded(X, Y, 256, 58):
                        bg += 1
                        if inside(X, Y, W_POLY):
                            wt += 1
            n = ss * ss
            a = bg / n
            t = (x + y) / (2 * size)
            r, g, b = (round(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))
            # darken the lower edge a little for depth
            shade = 1 - 0.18 * (y / size) ** 2
            r, g, b = int(r * shade), int(g * shade), int(b * shade)
            f = wt / max(1, bg)                 # white W over the gradient
            r, g, b = (round(v + (255 - v) * f) for v in (r, g, b))
            row += bytes((r, g, b, round(255 * a)))
        rows.append(bytes(row))
    raw = b"".join(rows)

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def main():
    sizes = [256, 64, 48, 32, 16]
    pngs = [render(s) for s in sizes]
    header = struct.pack("<HHH", 0, 1, len(sizes))
    offset = 6 + 16 * len(sizes)
    entries = b""
    for s, png in zip(sizes, pngs):
        entries += struct.pack("<BBBBHHII", s % 256, s % 256, 0, 0, 1, 32, len(png), offset)
        offset += len(png)
    with open(os.path.join(HERE, "whip.ico"), "wb") as f:
        f.write(header + entries + b"".join(pngs))
    with open(os.path.join(HERE, "whip.png"), "wb") as f:
        f.write(pngs[0])
    print("whip.ico written")


if __name__ == "__main__":
    main()
