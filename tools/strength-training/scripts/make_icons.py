"""生成 PWA 图标（纯 Python，无第三方依赖）：深色底 + 白色哑铃 + 青色握把。
用法：python3 scripts/make_icons.py"""
import math, struct, zlib
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "icons"

def png(path, w, h, px):
    raw = b"".join(b"\x00" + bytes(px[y * w * 4:(y + 1) * w * 4]) for y in range(h))
    def chunk(t, d): return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))

def seg_dist(px, py, ax, ay, bx, by):
    vx, vy = bx - ax, by - ay; L = vx * vx + vy * vy
    t = max(0, min(1, ((px - ax) * vx + (py - ay) * vy) / L)) if L else 0
    return math.hypot(px - (ax + t * vx), py - (ay + t * vy))

def render(size, maskable):
    # 设计坐标 0..100；maskable 图标内容缩到中间 80% 安全区
    k = 0.72 if maskable else 0.9; off = (1 - k) * 50
    bg = (34, 34, 34); white = (255, 255, 255); green = (105, 219, 124)
    teal = (59, 201, 219)
    shapes = [  # (类型, 参数, 颜色, 线宽)：哑铃
        ("poly", [(30, 50), (70, 50)], teal, 7),     # 握把
        ("poly", [(31, 32), (31, 68)], white, 11),   # 内侧铃片
        ("poly", [(69, 32), (69, 68)], white, 11),
        ("poly", [(19, 39), (19, 61)], white, 8),    # 外侧铃片
        ("poly", [(81, 39), (81, 61)], white, 8),
    ]
    ss = 3; px = bytearray(size * size * 4)
    for y in range(size):
        for x in range(size):
            acc = [0, 0, 0]; a_tot = 0
            for sy in range(ss):
                for sx in range(ss):
                    u = (x + (sx + .5) / ss) / size * 100; v = (y + (sy + .5) / ss) / size * 100
                    # 圆角背景（maskable 铺满）
                    r = 0 if maskable else 20
                    cx = min(max(u, r), 100 - r); cy = min(max(v, r), 100 - r)
                    if math.hypot(u - cx, v - cy) > r: continue
                    col = bg
                    du, dv = (u - off) / k, (v - off) / k
                    for sh in shapes:
                        if sh[0] == "circle":
                            if math.hypot(du - sh[1][0], dv - sh[1][1]) <= sh[1][2]: col = sh[2]
                        else:
                            pts, w = sh[1], sh[3]
                            if any(seg_dist(du, dv, *pts[i], *pts[i + 1]) <= w / 2 for i in range(len(pts) - 1)): col = sh[2]
                    acc = [acc[i] + col[i] for i in range(3)]; a_tot += 1
            n = ss * ss; o = (y * size + x) * 4
            if a_tot:
                px[o:o + 3] = bytes(int(c / a_tot) for c in acc); px[o + 3] = int(255 * a_tot / n)
    return px

for size, mask, name in [(180, True, "icon-180.png"), (192, False, "icon-192.png"), (512, False, "icon-512.png"), (512, True, "icon-maskable-512.png")]:
    png(OUT / name, size, size, render(size, mask)); print(name)
