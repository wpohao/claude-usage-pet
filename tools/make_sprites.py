"""產生寵物像素素材：assets/cat.png（sprite sheet）＋ assets/cat.json（動畫清單）。

只用標準函式庫（zlib/struct）寫 PNG。畫法是「部件分層 + 自動描邊」：
每個部件（尾巴、身體、腳、頭）各自畫在一層、各自描一圈外框，再依序疊起來，
所以頭和身體之間會有分界線。臉部細節（眼睛、鼻子、腮紅）最後逐點蓋上。

執行：py -I tools/make_sprites.py   （在專案根目錄）
"""
import json
import os
import struct
import zlib

W = H = 32  # 單格尺寸

PAL = {
    "K": (59, 42, 58, 255),     # 外框
    "O": (245, 162, 93, 255),   # 橘色毛
    "D": (217, 119, 58, 255),   # 深橘斑紋
    "L": (255, 241, 220, 255),  # 奶油白（肚子、嘴邊、腳掌）
    "P": (247, 161, 181, 255),  # 粉紅（耳內、鼻子）
    "E": (43, 32, 48, 255),     # 眼睛
    "H": (255, 255, 255, 255),  # 眼睛反光
    "C": (247, 143, 143, 255),  # 腮紅
    "S": (124, 200, 255, 255),  # 汗滴
    "Z": (120, 130, 255, 255),  # 睡覺的 Z
    "Y": (255, 213, 74, 255),   # 問號
    "R": (240, 80, 100, 255),   # 愛心
}


def blank():
    return [[None] * W for _ in range(H)]


def put(g, x, y, c):
    if 0 <= x < W and 0 <= y < H:
        g[y][x] = c


def ellipse(g, cx, cy, rx, ry, c):
    for y in range(H):
        for x in range(W):
            dx = (x + 0.5 - cx) / rx
            dy = (y + 0.5 - cy) / ry
            if dx * dx + dy * dy <= 1.0:
                g[y][x] = c


def tri(g, pts, c):
    (x1, y1), (x2, y2), (x3, y3) = pts

    def sign(ax, ay, bx, by, px, py):
        return (px - bx) * (ay - by) - (ax - bx) * (py - by)

    for y in range(H):
        for x in range(W):
            px, py = x + 0.5, y + 0.5
            d1 = sign(x1, y1, x2, y2, px, py)
            d2 = sign(x2, y2, x3, y3, px, py)
            d3 = sign(x3, y3, x1, y1, px, py)
            neg = d1 < 0 or d2 < 0 or d3 < 0
            pos = d1 > 0 or d2 > 0 or d3 > 0
            if not (neg and pos):
                g[y][x] = c


def outline(g, c="K"):
    """在圖層外圍描一圈 1px 外框（4 鄰接）。"""
    out = [row[:] for row in g]
    for y in range(H):
        for x in range(W):
            if g[y][x] is None:
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < W and 0 <= ny < H and g[ny][nx] is not None:
                        out[y][x] = c
                        break
    return out


def stamp(g, x0, y0, rows, color_map=None):
    """rows 是字串陣列；'.' 透明，其餘字元查 color_map（預設直接當調色盤字元）。"""
    for j, row in enumerate(rows):
        for i, ch in enumerate(row):
            if ch != ".":
                put(g, x0 + i, y0 + j, (color_map or {}).get(ch, ch))


def compose(layers):
    g = blank()
    for layer in layers:
        for y in range(H):
            for x in range(W):
                if layer[y][x] is not None:
                    g[y][x] = layer[y][x]
    return g


def mirror(g):
    return [list(reversed(row)) for row in g]


# ---------------------------------------------------------------- 部件

def layer_tail(pose, phase):
    g = blank()
    if pose == "stand":
        sway = (0, 1, 0, -1)[phase % 4]
        pts = [(22.5, 26.5), (24.5, 25.5), (26, 23.5), (26.8 + sway * 0.4, 21), (27 + sway, 18.5)]
        for (x, y) in pts:
            ellipse(g, x, y, 1.6, 1.6, "O")
        ellipse(g, 27 + sway, 18, 1.4, 1.4, "D")  # 尾巴尖
    elif pose == "loaf":
        for x in range(6, 26, 2):
            ellipse(g, x + 0.5, 29.2, 1.5, 1.3, "O")
        ellipse(g, 6, 28.8, 1.4, 1.3, "D")
    elif pose == "flat":
        for i, x in enumerate(range(24, 31, 2)):
            ellipse(g, x + 0.5, 28.5 - (1 if i == 3 else 0) * phase, 1.4, 1.3, "O")
    return outline(g)


def layer_body(pose, bob):
    g = blank()
    if pose == "stand":
        ellipse(g, 16, 24.5 + bob, 7.2, 5.2, "O")
        ellipse(g, 16, 25.5 + bob, 4.2, 3.2, "L")
    elif pose == "loaf":
        ellipse(g, 16, 25.5 + bob * 0.5, 11.5, 5.2, "O")
        ellipse(g, 16, 27 + bob * 0.5, 6, 2.6, "L")
    elif pose == "flat":
        ellipse(g, 16, 27.3, 13.5, 3.6 + bob * 0.3, "O")
    return outline(g)


def layer_feet(pose, step):
    g = blank()
    if pose == "stand":
        lift_l = 1 if step == 1 else 0
        lift_r = 1 if step == 3 else 0
        ellipse(g, 12.5, 29.3 - lift_l, 2.2, 1.6, "L")
        ellipse(g, 19.5, 29.3 - lift_r, 2.2, 1.6, "L")
    elif pose == "flat":
        ellipse(g, 6, 28, 2.2, 1.5, "L")
        ellipse(g, 26, 28, 2.2, 1.5, "L")
    return outline(g) if any(c for row in g for c in row) else g


def layer_head(dy, droop=False, squash=0.0):
    g = blank()
    cy = 14 + dy
    if droop:  # 耳朵往外垂
        tri(g, [(3, cy - 1), (5, cy - 8), (11, cy - 5)], "O")
        tri(g, [(29, cy - 1), (27, cy - 8), (21, cy - 5)], "O")
        tri(g, [(5, cy - 3), (6, cy - 6.5), (9.5, cy - 5)], "P")
        tri(g, [(27, cy - 3), (26, cy - 6.5), (22.5, cy - 5)], "P")
    else:
        tri(g, [(5, cy - 4), (7.5, cy - 13), (13, cy - 7)], "O")
        tri(g, [(27, cy - 4), (24.5, cy - 13), (19, cy - 7)], "O")
        tri(g, [(7, cy - 6), (8, cy - 10.5), (11.5, cy - 7)], "P")
        tri(g, [(25, cy - 6), (24, cy - 10.5), (20.5, cy - 7)], "P")
    ellipse(g, 16, cy, 11.2, 8.4 - squash, "O")
    # 額頭斑紋
    for x in (13, 16, 19):
        for y in range(int(cy - 7), int(cy - 4)):
            if g[y][x] == "O" or g[y][x - 1] == "O":
                put(g, x if x != 16 else 15, y, "D")
                if x == 16:
                    put(g, 16, y, "D")
    # 臉頰兩側斑紋
    for y in (int(cy), int(cy + 2)):
        put(g, 5, y, "D"); put(g, 6, y, "D")
        put(g, 25, y, "D"); put(g, 26, y, "D")
    # 嘴邊
    ellipse(g, 16, cy + 3.6 - squash * 0.5, 4.2, 2.6, "L")
    return outline(g)


def face(g, dy, eyes, look=0, mouth="w", blush=True, squash=0):
    ey = 12 + dy  # 眼睛上緣
    lx, rx = 10 + look, 20 + look
    if eyes == "open":
        for x0 in (lx, rx):
            stamp(g, x0, ey, ["HE", "EE", "EE"])
    elif eyes == "blink":
        for x0 in (lx, rx):
            stamp(g, x0 - 1, ey + 2, ["KKKK"])
    elif eyes == "tired":  # 半睜眼
        for x0 in (lx, rx):
            stamp(g, x0 - 1, ey + 1, ["KKKK", ".EE.", ".EE."])
    elif eyes == "closed":  # 睡著 ‿
        for x0 in (lx, rx):
            stamp(g, x0 - 1, ey + 1, ["K..K", ".KK."])
    elif eyes == "happy":  # ^ ^
        for x0 in (lx, rx):
            stamp(g, x0 - 1, ey, [".KK.", "K..K"])
    elif eyes == "dizzy":  # x x
        for x0 in (lx, rx):
            stamp(g, x0 - 1, ey, ["K..K", ".KK.", ".KK.", "K..K"])
    elif eyes == "dot":
        for x0 in (lx, rx):
            stamp(g, x0, ey + 1, ["EE", "EE"])
    ny = 16 + dy - int(squash * 0.5)
    stamp(g, 15 + look, ny, ["PP"])
    if mouth == "w":
        stamp(g, 13 + look, ny + 1, ["K..K", ".KK."])
    elif mouth == "o":
        stamp(g, 14 + look, ny + 1, [".KK.", "KPPK", ".KK."])
    elif mouth == "tongue":
        stamp(g, 13 + look, ny + 1, ["KKKK", ".PP."])
    if blush:
        stamp(g, 7 + look, ny, ["CC"])
        stamp(g, 23 + look, ny, ["CC"])


# ---------------------------------------------------------------- 小道具

SWEAT = [".S.", "SSS", "SHS", ".S."]
ZBIG = ["ZZZZZ", "...Z.", "..Z..", ".Z...", "ZZZZZ"]
ZSMALL = ["ZZZZ", "..Z.", ".Z..", "ZZZZ"]
QMARK = [".YY.", "Y..Y", "..Y.", "....", "..Y."]
HEART = ["R.R", "RRR", ".R."]


def prop_layer(rows, x, y):
    g = blank()
    stamp(g, x, y, rows)
    return outline(g)


# ---------------------------------------------------------------- 影格

def frame_stand(bob=0, step=0, tail=0, eyes="open", look=0, mouth="w", props=()):
    head = layer_head(bob)
    face(head, bob, eyes, look, mouth)
    layers = [layer_tail("stand", tail), layer_body("stand", bob), layer_feet("stand", step), head]
    layers += [prop_layer(*p) for p in props]
    return compose(layers)


def frame_loaf(bob=0, props=()):
    dy = 5 + bob
    head = layer_head(dy, squash=0.5)
    face(head, dy, "closed", 0, "w", squash=0.5)
    layers = [layer_body("loaf", bob), layer_tail("loaf", 0), head]
    layers += [prop_layer(*p) for p in props]
    return compose(layers)


def frame_flat(bob=0, props=()):
    dy = 9
    head = layer_head(dy, droop=True, squash=1.5 + bob * 0.5)
    face(head, dy, "dizzy", 0, "tongue", blush=False, squash=1.5)
    layers = [layer_tail("flat", bob), layer_body("flat", bob), layer_feet("flat", 0), head]
    layers += [prop_layer(*p) for p in props]
    return compose(layers)


def build():
    walk = lambda eyes, mouth, props=(): [
        frame_stand(bob=b, step=s, tail=s, eyes=eyes, look=1, mouth=mouth, props=props)
        for b, s in ((0, 0), (-1, 1), (0, 2), (-1, 3))
    ]
    anims = {}
    anims["idle"] = ([frame_stand(0, tail=0), frame_stand(0, tail=1), frame_stand(1, tail=2), frame_stand(1, tail=3)], 3)
    anims["blink"] = ([frame_stand(0, eyes="blink")], 6)
    anims["walk_right"] = (walk("open", "w"), 6)
    anims["walk_left"] = ([mirror(f) for f in walk("open", "w")], 6)
    anims["tired"] = ([frame_stand(1, eyes="tired", mouth="o", props=[(SWEAT, 28, 8 + i)]) for i in range(3)], 3)
    anims["tired_walk_right"] = (walk("tired", "o", [(SWEAT, 28, 8)]), 4)
    anims["tired_walk_left"] = ([mirror(f) for f in walk("tired", "o", [(SWEAT, 28, 8)])], 4)
    anims["exhausted"] = ([frame_flat(0, props=[(SWEAT, 27, 10)]), frame_flat(1, props=[(SWEAT, 27, 12)])], 2)
    anims["sleep"] = ([
        frame_loaf(0, props=[(ZSMALL, 27, 9)]),
        frame_loaf(0, props=[(ZSMALL, 27, 9), (ZBIG, 26, 1)]),
        frame_loaf(1, props=[(ZBIG, 26, 1)]),
    ], 1.5)
    anims["happy"] = ([
        frame_stand(0, eyes="happy", props=[(HEART, 26, 1)]),
        frame_stand(-2, eyes="happy", tail=1, props=[(HEART, 27, 0)]),
    ], 5)
    anims["confused"] = ([
        frame_stand(0, eyes="dot", mouth="o", props=[(QMARK, 26, 0)]),
        frame_stand(0, eyes="dot", mouth="o", look=1, props=[(QMARK, 26, 1)]),
    ], 2)
    return anims


# ---------------------------------------------------------------- PNG

def write_png(path, pixels, w, h):
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        for x in range(w):
            raw.extend(pixels[y][x] or (0, 0, 0, 0))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)))
        f.write(chunk(b"IDAT", zlib.compress(bytes(raw), 9)))
        f.write(chunk(b"IEND", b""))


def main():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    assets = os.path.join(root, "assets")
    os.makedirs(assets, exist_ok=True)
    anims = build()
    cols = max(len(fr) for fr, _ in anims.values())
    rows = len(anims)
    sheet = [[None] * (cols * W) for _ in range(rows * H)]
    manifest = {"frame_width": W, "frame_height": H, "animations": {}}
    for r, (name, (frames, fps)) in enumerate(anims.items()):
        manifest["animations"][name] = {"row": r, "frames": len(frames), "fps": fps}
        for c, fr in enumerate(frames):
            for y in range(H):
                for x in range(W):
                    ch = fr[y][x]
                    sheet[r * H + y][c * W + x] = PAL[ch] if ch else None
    write_png(os.path.join(assets, "cat.png"), sheet, cols * W, rows * H)
    with open(os.path.join(assets, "cat.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    # 預覽圖：放大 6 倍、淺灰底，方便檢查
    s = 6
    bg = (225, 228, 235, 255)
    prev = [[bg] * (cols * W * s) for _ in range(rows * H * s)]
    for y in range(rows * H):
        for x in range(cols * W):
            p = sheet[y][x]
            if p:
                for yy in range(s):
                    row = prev[y * s + yy]
                    for xx in range(s):
                        row[x * s + xx] = p
    write_png(os.path.join(root, "tools", "preview.png"), prev, cols * W * s, rows * H * s)
    print("ok", cols, "x", rows, list(anims))


if __name__ == "__main__":
    main()
