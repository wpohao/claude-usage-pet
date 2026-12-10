"""產生 README 用的圖：docs/images/*

- 動畫（APNG，透明背景）：每種心情一張 + 走來走去
- 介面示意（SVG）：泡泡、明細面板、右鍵選單、sprite sheet 說明
  版面、顏色、字型照 pet.pyw 的 draw_bubble / draw_panel；數字是範例值。

執行：py -I tools/make_docs.py   （在專案根目錄；改了素材或介面後重跑）
"""
import base64
import os
import struct
import sys
import zlib
from xml.sax.saxutils import escape

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_sprites as ms  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "images")

# 與 pet.pyw 相同的配色
INK, PAPER, MUTED = "#3b2a3a", "#fffaf2", "#8a7b88"
GREEN, AMBER, RED = "#2e9e5b", "#d98a00", "#d64545"
FONT = "'Microsoft JhengHei UI','Microsoft JhengHei','PingFang TC','Noto Sans TC',sans-serif"
PT = 96 / 72  # tkinter 字級是 pt，SVG 用 px


def pct_color(p):
    return GREEN if p < 50 else AMBER if p < 80 else RED


# ---------------------------------------------------------------- PNG / APNG

def _chunk(tag, data):
    c = struct.pack(">I", len(data)) + tag + data
    return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


def _raw(pixels, w, h):
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        for x in range(w):
            raw.extend(pixels[y][x] or (0, 0, 0, 0))
    return zlib.compress(bytes(raw), 9)


def png_bytes(pixels, w, h):
    return (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
            + _chunk(b"IDAT", _raw(pixels, w, h)) + _chunk(b"IEND", b""))


def write_apng(path, frames, w, h, delay_ms):
    out = bytearray(b"\x89PNG\r\n\x1a\n")
    out += _chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
    out += _chunk(b"acTL", struct.pack(">II", len(frames), 0))
    seq = 0
    for i, fr in enumerate(frames):
        # dispose_op=1（清成透明）、blend_op=0（整格取代）
        out += _chunk(b"fcTL", struct.pack(">IIIIIHHBB", seq, w, h, 0, 0, int(delay_ms), 1000, 1, 0))
        seq += 1
        data = _raw(fr, w, h)
        if i == 0:
            out += _chunk(b"IDAT", data)
        else:
            out += _chunk(b"fdAT", struct.pack(">I", seq) + data)
            seq += 1
    out += _chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(out)


def render(grid, scale, w=None, h=None, ox=0, oy=0):
    """把調色盤格子放大後畫到 w×h 的透明畫布上 (ox, oy) 位置。"""
    w = w or ms.W * scale
    h = h or ms.H * scale
    img = [[None] * w for _ in range(h)]
    for y in range(ms.H):
        for x in range(ms.W):
            ch = grid[y][x]
            if not ch:
                continue
            col = ms.PAL[ch]
            for yy in range(scale):
                py = oy + y * scale + yy
                if 0 <= py < h:
                    row = img[py]
                    for xx in range(scale):
                        px = ox + x * scale + xx
                        if 0 <= px < w:
                            row[px] = col
    return img


def data_uri(grid):
    return "data:image/png;base64," + base64.b64encode(png_bytes(render(grid, 1), ms.W, ms.H)).decode()


# ---------------------------------------------------------------- SVG 小工具

def text_w(s, size_pt, bold=False):
    """估算文字寬度（px）：中文全形、英數半形。"""
    px = size_pt * PT
    w = 0.0
    for ch in s:
        if ord(ch) > 0x2E80:
            w += px
        elif ch in "il.,:;|!'()（）":
            w += px * 0.32
        elif ch in "mwMW%":
            w += px * 0.85
        elif ch == " ":
            w += px * 0.3
        else:
            w += px * 0.58
    return w * (1.06 if bold else 1)


def t(x, y, s, color=INK, size=9, bold=False, anchor="start"):
    # y 是文字上緣（和 tkinter anchor=nw 一樣），換算成 baseline
    return (f'<text x="{x:.1f}" y="{y + size * PT * 0.95:.1f}" fill="{color}" font-family="{FONT}" '
            f'font-size="{size * PT:.1f}" font-weight="{"bold" if bold else "normal"}" '
            f'text-anchor="{anchor}">{escape(s)}</text>')


def box(x0, y0, x1, y1, tail=True):
    k = 4
    pts = [x0 + k, y0, x1 - k, y0, x1, y0 + k, x1, y1 - k, x1 - k, y1]
    if tail:
        mx = (x0 + x1) // 2
        pts += [mx + 6, y1, mx, y1 + 8, mx - 6, y1]
    pts += [x0 + k, y1, x0, y1 - k, x0, y0 + k]
    p = " ".join(f"{v:.0f}" for v in pts)
    return f'<polygon points="{p}" fill="{PAPER}" stroke="{INK}" stroke-width="2" stroke-linejoin="miter"/>'


def pet(grid, cx, bottom, scale=3):
    s = ms.W * scale
    return (f'<image x="{cx - s / 2:.0f}" y="{bottom - s:.0f}" width="{s}" height="{s}" '
            f'style="image-rendering:pixelated" href="{data_uri(grid)}"/>')


def svg(w, h, body, bg=None):
    b = f'<rect width="{w}" height="{h}" rx="12" fill="{bg}"/>' if bg else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
            f'{b}{"".join(body)}</svg>')


def save(name, content):
    with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
        f.write(content)


def bubble(cx, bottom_of_bubble, segs):
    """segs = [(文字, 顏色)]；照 draw_bubble：9pt 粗體、間距 8、左右留白 9、高 22。"""
    widths = [text_w(s, 9, True) for s, _ in segs]
    total = sum(widths) + 8 * (len(segs) - 1)
    x0 = cx - total / 2 - 9
    x1 = x0 + total + 18
    y1 = bottom_of_bubble
    y0 = y1 - 22
    body = [box(x0, y0, x1, y1)]
    x = x0 + 9
    for (s, col), w in zip(segs, widths):
        body.append(t(x, y0 + 3, s, col, 9, True))
        x += w + 8
    return body


# ---------------------------------------------------------------- 各張圖

def make_hero(anims):
    w, h = 300, 170
    body = bubble(150, 60, [("$15.89", INK), ("5h 17%", GREEN), ("週 58%", AMBER)])
    body.append(pet(anims["idle"][0][0], 150, h - 6))
    save("hero.svg", svg(w, h, body))


def make_states(anims):
    cases = [
        ("正常", "idle", [("$3.20", INK), ("5h 12%", GREEN), ("週 30%", GREEN)]),
        ("流汗", "tired", [("$9.75", INK), ("5h 62%", AMBER), ("週 58%", AMBER)]),
        ("累趴", "exhausted", [("$21.4", INK), ("5h 86%", RED), ("週 91%", RED)]),
        ("打瞌睡", "sleep", [("$0.85", INK), ("5h 3%", GREEN), ("週 31%", GREEN), ("zZ", MUTED)]),
        ("token 過期（顯示舊數字）", "idle", [("$4.10", INK), ("5h 17%", MUTED), ("週 58%", MUTED)]),
        ("讀不到額度", "confused", [("$4.10", INK), ("額度讀不到", RED)]),
    ]
    cw, h = 200, 200
    body = []
    for i, (label, anim, segs) in enumerate(cases):
        cx = cw * i + cw / 2
        body += bubble(cx, 60, segs)
        body.append(pet(anims[anim][0][0], cx, 172))
        body.append(t(cx, 178, label, INK, 9, True, "middle"))
    save("bubble-states.svg", svg(cw * len(cases), h, body, bg="#eef0f5"))


def make_panel(anims):
    W = 300
    pad, w, lh = 12, 264, 18
    rows = [("Cost", "$15.89"), ("Input Tokens", "592"), ("Output Tokens", "224,903"),
            ("Cache 寫入 (Miss)", "1,537,298"), ("Cache 讀取 (Hit)", "25,296,229"), ("Messages", "15")]
    models = [("opus-5-5", "$11.95"), ("sonnet-5-5", "$3.87"), ("haiku-5-5", "$0.08")]
    h = pad + 20 + lh * len(rows) + 8 + lh * len(models) + 8 + 20 + 2 * 36 + 22 + pad
    y0 = 8
    y1 = y0 + h
    x0 = (W - w) // 2
    x1 = x0 + w
    body = [box(x0, y0, x1, y1)]
    x, y = x0 + pad, y0 + pad
    body.append(t(x, y, "今日用量  12/10", INK, 10, True))
    y += 22
    for k, v in rows:
        body += [t(x, y, k, MUTED), t(x1 - pad, y, v, INK, 9, True, "end")]
        y += lh
    y += 4
    for m, c in models:
        body += [t(x + 8, y, m, MUTED, 8), t(x1 - pad, y, c, MUTED, 8, False, "end")]
        y += lh
    y += 6
    body.append(f'<line x1="{x}" y1="{y}" x2="{x1 - pad}" y2="{y}" stroke="#e3d6cf"/>')
    y += 6
    body.append(t(x, y, "額度", INK, 10, True))
    y += 20
    for label, p, reset in (("5 小時", 17.4, "重置 12/10 15:59（2時29分後）"),
                            ("每週", 57.5, "重置 12/17 14:59（6天23時後）")):
        body += [t(x, y, label, MUTED), t(x1 - pad, y, f"{p:.1f}%", pct_color(p), 9, True, "end")]
        bx0, by0, bx1 = x + 52, y + 5, x1 - pad - 52
        body.append(f'<rect x="{bx0}" y="{by0}" width="{bx1 - bx0}" height="8" fill="#efe6df" stroke="{INK}"/>')
        body.append(f'<rect x="{bx0 + 1}" y="{by0 + 1}" width="{int((bx1 - bx0) * p / 100)}" height="7" '
                    f'fill="{pct_color(p)}"/>')
        body.append(t(x + 52, y + 17, reset, MUTED, 8))
        y += 36
    body += [t(x, y, "額度更新於 13:30:02", MUTED, 8), t(x1 - pad, y, "右鍵：選單", MUTED, 8, False, "end")]
    # 滑鼠游標
    body.append(pet(anims["idle"][0][0], W / 2, y1 + 18 + 96))
    cx, cy = W / 2 + 20, y1 + 18 + 60
    body.append(f'<path d="M{cx},{cy} l0,18 l4.5,-4.5 l3.5,8 l3,-1.4 l-3.5,-7.6 l6.5,0 z" fill="#fff" '
                f'stroke="#000" stroke-width="1.2" stroke-linejoin="round"/>')
    save("panel.svg", svg(W, y1 + 18 + 96 + 6, body))


def make_menu(anims):
    W, H = 330, 230
    body = [pet(anims["happy"][0][0], 70, H - 10)]
    mx, my, mw = 120, 14, 150
    items = [("立即更新", ""), ("散步", "✓"), ("大小", "▸"), ("開機自動啟動", ""), ("-", ""), ("結束", "")]
    ih = 26
    mh = sum(9 if s == "-" else ih for s, _ in items) + 8
    body.append(f'<rect x="{mx}" y="{my}" width="{mw}" height="{mh}" rx="6" fill="#f9f9f9" stroke="#cfcfcf"/>')
    y = my + 4
    for s, mark in items:
        if s == "-":
            body.append(f'<line x1="{mx + 8}" y1="{y + 4}" x2="{mx + mw - 8}" y2="{y + 4}" stroke="#d8d8d8"/>')
            y += 9
            continue
        if s == "大小":
            body.append(f'<rect x="{mx + 4}" y="{y}" width="{mw - 8}" height="{ih}" rx="4" fill="#e5eefc"/>')
        if mark == "✓":
            body.append(t(mx + 12, y + 5, "✓", INK, 9))
        body.append(t(mx + 30, y + 5, s, "#1f1f1f", 9))
        if mark == "▸":
            body.append(t(mx + mw - 14, y + 5, "▸", "#555", 9, False, "middle"))
            sy = y - 4
            sx = mx + mw - 4
            body.append(f'<rect x="{sx}" y="{sy}" width="64" height="{3 * ih + 8}" rx="6" fill="#f9f9f9" stroke="#cfcfcf"/>')
            for j, sc in enumerate(("2x", "3x", "4x")):
                if sc == "3x":
                    body.append(f'<circle cx="{sx + 15}" cy="{sy + 4 + j * ih + ih / 2}" r="3" fill="{INK}"/>')
                body.append(t(sx + 28, sy + 4 + j * ih + 5, sc, "#1f1f1f", 9))
        y += ih
    save("menu.svg", svg(W, H, body))


def make_sheet():
    import json
    with open(os.path.join(ROOT, "assets", "cat.json"), encoding="utf-8") as f:
        man = json.load(f)
    with open(os.path.join(ROOT, "assets", "cat.png"), "rb") as f:
        sheet_uri = "data:image/png;base64," + base64.b64encode(f.read()).decode()
    s = 2
    fw, fh = man["frame_width"] * s, man["frame_height"] * s
    anims = man["animations"]
    cols = max(a["frames"] for a in anims.values())
    lx = 200
    W = lx + cols * fw + 20
    H = 40 + len(anims) * fh + 10
    body = [t(16, 12, "動畫名稱", INK, 9, True), t(130, 12, "格數 / fps", INK, 9, True)]
    for c in range(cols):
        body.append(t(lx + c * fw + fw / 2, 12, f"格 {c}", MUTED, 8, False, "middle"))
    for name, a in anims.items():
        y = 40 + a["row"] * fh
        if a["row"] % 2 == 0:
            body.append(f'<rect x="8" y="{y}" width="{W - 16}" height="{fh}" fill="#f3f0f6"/>')
        body.append(t(16, y + fh / 2 - 8, name, INK, 9, True))
        body.append(t(130, y + fh / 2 - 8, f"{a['frames']} / {a['fps']}", MUTED, 9))
    sw, sh = cols * man["frame_width"], len(anims) * man["frame_height"]
    body.append(f'<image x="{lx}" y="40" width="{sw * s}" height="{sh * s}" style="image-rendering:pixelated" '
                f'href="{sheet_uri}"/>')
    for c in range(cols + 1):
        body.append(f'<line x1="{lx + c * fw}" y1="40" x2="{lx + c * fw}" y2="{40 + len(anims) * fh}" '
                    f'stroke="#c9bfd0" stroke-dasharray="3 3"/>')
    save("spritesheet.svg", svg(W, H, body, bg="#ffffff"))


def make_animations(anims):
    scale = 4
    size = ms.W * scale
    tick = 80  # ms
    for name in ("idle", "tired", "exhausted", "sleep", "happy", "confused"):
        frames, fps = anims[name]
        n = max(len(frames), round(len(frames) / fps * 1000 / tick))
        seq = [render(frames[int(i * tick / 1000 * fps) % len(frames)], scale) for i in range(n)]
        write_apng(os.path.join(OUT, f"mood-{name}.png"), seq, size, size, tick)
    # 走來走去：往右走到底、轉身往左走回來
    wr, fps = anims["walk_right"]
    wl, _ = anims["walk_left"]
    W = 360
    steps = (W - size) // 5
    seq = []
    for i in range(steps):
        seq.append(render(wr[int(i * tick / 1000 * fps) % 4], scale, W, size, i * 5, 0))
    for i in range(steps):
        seq.append(render(wl[int(i * tick / 1000 * fps) % 4], scale, W, size, (steps - i) * 5, 0))
    write_apng(os.path.join(OUT, "walk.png"), seq, W, size, tick)


def main():
    os.makedirs(OUT, exist_ok=True)
    anims = ms.build()
    make_hero(anims)
    make_states(anims)
    make_panel(anims)
    make_menu(anims)
    make_sheet()
    make_animations(anims)
    for f in sorted(os.listdir(OUT)):
        print(f, os.path.getsize(os.path.join(OUT, f)))


if __name__ == "__main__":
    main()
