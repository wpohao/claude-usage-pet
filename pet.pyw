"""Claude 用量桌面小寵物。

- 頭上小泡泡：今日費用、5h／每週額度百分比
- 滑鼠移上去：展開完整明細
- 左鍵拖曳搬家、點一下摸摸頭、右鍵選單（立即更新／散步／大小／開機自動啟動／結束）
- 心情跟著額度走：正常 → 流汗（5h≥50% 或週≥75%）→ 累趴（5h≥80% 或週≥90%）→ 睡覺（額度用完）
  一段時間沒用 Claude 也會打瞌睡。

啟動：pyw pet.pyw
"""
import ctypes
import datetime as dt
import json
import os
import queue
import random
import subprocess
import sys
import threading
import time
import tkinter as tk
import tkinter.font as tkfont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import usage_data  # noqa: E402

CONFIG_PATH = os.path.join(HERE, "config.json")
SPRITE_PNG = os.path.join(HERE, "assets", "cat.png")
SPRITE_JSON = os.path.join(HERE, "assets", "cat.json")
STARTUP_LNK = os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs\Startup",
                           "Claude 用量寵物.lnk")

KEY = "#ff00fe"          # 透明色（這個顏色的像素會變透明、滑鼠可穿透）
INK = "#3b2a3a"          # 文字／外框
PAPER = "#fffaf2"        # 泡泡底色
MUTED = "#8a7b88"
GREEN, AMBER, RED = "#2e9e5b", "#d98a00", "#d64545"
FONT = "Microsoft JhengHei UI"

LOCAL_INTERVAL = 60      # 秒：本機 transcript 掃描
QUOTA_INTERVAL = 300     # 秒：官方額度 API
NAP_AFTER = 30 * 60      # 秒：多久沒用 Claude 開始打瞌睡
FORCE_HOVER = os.environ.get("PET_FORCE_HOVER") == "1"  # 測試用：固定展開明細
BASE_WIN_W = 300        # 96 DPI 下的視窗寬度；實際依縮放比例換算，不夠時自動撐大
BASE_PANEL_ROOM = 400   # 96 DPI 下，寵物上方預留給明細面板的高度


def pct_color(p):
    return GREEN if p < 50 else AMBER if p < 80 else RED


def fmt_left(t):
    if not t:
        return ""
    sec = int((t - dt.datetime.now().astimezone()).total_seconds())
    if sec <= 0:
        return "即將重置"
    d, rem = divmod(sec, 86400)
    h, rem = divmod(rem, 3600)
    m = rem // 60
    return f"{d}天{h}時後" if d else f"{h}時{m:02d}分後" if h else f"{m}分後"


def work_area(x, y):
    """(left, top, right, bottom)：取得 (x, y) 所在螢幕扣掉工作列的範圍。"""
    try:
        class RECT(ctypes.Structure):
            _fields_ = [("l", ctypes.c_long), ("t", ctypes.c_long), ("r", ctypes.c_long), ("b", ctypes.c_long)]

        class MONITORINFO(ctypes.Structure):
            _fields_ = [("cbSize", ctypes.c_ulong), ("rcMonitor", RECT), ("rcWork", RECT), ("dwFlags", ctypes.c_ulong)]

        class POINT(ctypes.Structure):
            _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

        u = ctypes.windll.user32
        u.MonitorFromPoint.restype = ctypes.c_void_p
        u.MonitorFromPoint.argtypes = [POINT, ctypes.c_ulong]
        mon = u.MonitorFromPoint(POINT(int(x), int(y)), 2)
        mi = MONITORINFO()
        mi.cbSize = ctypes.sizeof(MONITORINFO)
        u.GetMonitorInfoW(ctypes.c_void_p(mon), ctypes.byref(mi))
        w = mi.rcWork
        return w.l, w.t, w.r, w.b
    except Exception:
        return None


class DataWorker(threading.Thread):
    def __init__(self, out):
        super().__init__(daemon=True)
        self.out = out
        self.kick = threading.Event()
        self.local = usage_data.LocalUsage()
        self.quota = usage_data.QuotaClient()

    def run(self):
        next_local = next_quota = 0.0
        while True:
            now = time.time()
            force = self.kick.is_set()
            self.kick.clear()
            if force or now >= next_local:
                try:
                    self.out.put(("local", self.local.refresh()))
                except Exception as e:
                    self.out.put(("local_error", repr(e)))
                next_local = now + LOCAL_INTERVAL
            if force or now >= next_quota:
                q = self.quota.fetch()
                self.out.put(("quota", q))
                wait = QUOTA_INTERVAL
                if q["status"] == "error":
                    try:
                        wait = max(60, int(q.get("retry_after") or 120))
                    except ValueError:
                        wait = 120
                elif q["status"] in ("expired", "no_credentials"):
                    wait = 60  # 等 Claude Code 刷新 token，比較常回來看
                next_quota = now + wait
            self.kick.wait(timeout=max(1.0, min(next_local, next_quota) - time.time()))


class Pet:
    def __init__(self):
        self.cfg = {"x": None, "y": None, "walk": True, "scale": 3}
        try:
            with open(CONFIG_PATH, encoding="utf-8") as f:
                self.cfg.update(json.load(f))
        except (OSError, ValueError):
            pass

        self.root = tk.Tk()
        self.root.title("Claude 用量寵物")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.config(bg=KEY)
        self.root.attributes("-transparentcolor", KEY)
        self.dpi = self.root.winfo_fpixels("1i") / 96.0  # Windows 顯示比例 100% = 1.0、150% = 1.5
        self.fonts = {}
        self.win_w = self.px(BASE_WIN_W)
        self.panel_room = self.px(BASE_PANEL_ROOM)
        self.canvas = tk.Canvas(self.root, width=self.win_w, height=100, bg=KEY, highlightthickness=0, bd=0)
        self.canvas.pack()

        self.load_sprites()
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        x = self.cfg["x"] if self.cfg["x"] is not None else sw - self.win_w - 40
        y = self.cfg["y"] if self.cfg["y"] is not None else sh - self.win_h - 60
        self.win_x, self.win_y = float(x), int(y)
        self.apply_size()

        self.local = None
        self.quota = None          # 最後一次成功的額度資料
        self.quota_status = "loading"
        self.quota_msg = ""

        self.anim = "idle"
        self.anim_t0 = time.time()
        self.action = "idle"
        self.action_until = time.time() + 2
        self.direction = 1
        self.override = None       # (動畫, 結束時間)：摸頭、眨眼等短暫動作
        self.hover = False
        self.hover_off_since = None
        self.drag = None

        self.pet_item = self.canvas.create_image(self.win_w // 2, self.win_h - 2, anchor="s")
        self.last_ui_refresh = time.time()
        self.ui_items = []
        self.ui_bbox = (0, 0, 0, 0)

        self.canvas.bind("<ButtonPress-1>", self.on_press)
        self.canvas.bind("<B1-Motion>", self.on_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_release)
        self.canvas.bind("<Button-3>", self.on_menu)
        self.build_menu()

        self.q = queue.Queue()
        self.worker = DataWorker(self.q)
        self.worker.start()

        self.redraw_ui()
        self.tick()
        self.poll_queue()
        self.poll_hover()
        self.keep_on_top()

    # ------------------------------------------------------------ sprites
    def load_sprites(self):
        with open(SPRITE_JSON, encoding="utf-8") as f:
            man = json.load(f)
        sheet = tk.PhotoImage(file=SPRITE_PNG)
        fw, fh, s = man["frame_width"], man["frame_height"], int(self.cfg["scale"])
        self.frames, self.fps = {}, {}
        for name, a in man["animations"].items():
            imgs = []
            for i in range(a["frames"]):
                img = tk.PhotoImage()
                x0, y0 = i * fw, a["row"] * fh
                img.tk.call(img, "copy", sheet, "-from", x0, y0, x0 + fw, y0 + fh, "-zoom", s, s)
                imgs.append(img)
            self.frames[name] = imgs
            self.fps[name] = a.get("fps", 4)
        self.pet_w, self.pet_h = fw * s, fh * s
        self.win_h = self.panel_room + self.pet_h

    def apply_size(self):
        self.canvas.config(width=self.win_w, height=self.win_h)
        self.root.geometry(f"{self.win_w}x{self.win_h}+{int(self.win_x)}+{self.win_y}")
        if hasattr(self, "pet_item"):
            self.canvas.coords(self.pet_item, self.win_w // 2, self.win_h - 2)

    def anim_name(self, want):
        """素材沒有的動畫就退回比較接近的，方便換成自己的素材。"""
        for n in (want, want.replace("tired_", ""), "idle"):
            if n in self.frames:
                return n
        return next(iter(self.frames))

    # ------------------------------------------------------------ mood
    def mood(self):
        if self.quota is None and self.quota_status not in ("loading",):
            return "confused"
        five = (self.quota or {}).get("five_hour") or {}
        week = (self.quota or {}).get("seven_day") or {}
        p5, pw = five.get("pct", 0), week.get("pct", 0)
        if p5 >= 100 or pw >= 100 or five.get("locked") or week.get("locked"):
            return "sleep"
        if p5 >= 80 or pw >= 90:
            return "exhausted"
        if self.local and self.local.get("last_activity") and time.time() - self.local["last_activity"] > NAP_AFTER:
            return "nap"
        if p5 >= 50 or pw >= 75:
            return "tired"
        return "normal"

    def choose_action(self):
        m = self.mood()
        now = time.time()
        if m in ("sleep", "nap"):
            self.action, dur = "sleep", 10
        elif m == "exhausted":
            self.action, dur = "exhausted", 10
        elif m == "confused":
            self.action, dur = "confused", 6
        else:
            walk_chance = 0.45 if m == "normal" else 0.2
            if self.cfg["walk"] and random.random() < walk_chance:
                self.action = "walk"
                self.direction = random.choice((-1, 1))
                dur = random.uniform(2, 5)
            else:
                self.action = "idle"
                dur = random.uniform(3, 8)
        self.action_until = now + dur

    # ------------------------------------------------------------ main loop
    def tick(self):
        now = time.time()
        if self.drag is None and now >= self.action_until:
            self.choose_action()
        m = self.mood()
        tired = m == "tired"

        if self.override and now < self.override[1]:
            want = self.override[0]
        else:
            self.override = None
            if self.action == "walk" and self.drag is None:
                want = ("tired_walk_" if tired else "walk_") + ("right" if self.direction > 0 else "left")
                self.step_walk(0.35 if tired else 0.7)
            elif self.action == "idle":
                want = "tired" if tired else "idle"
                if not tired and random.random() < 0.006:
                    self.override = ("blink", now + 0.18)
            else:
                want = self.action

        name = self.anim_name(want)
        if name != self.anim:
            self.anim, self.anim_t0 = name, now
        frames = self.frames[name]
        idx = int((now - self.anim_t0) * self.fps[name]) % len(frames)
        self.canvas.itemconfigure(self.pet_item, image=frames[idx])
        self.root.after(50, self.tick)

    def step_walk(self, speed):
        dx = speed * int(self.cfg["scale"]) * self.direction
        area = work_area(self.win_x + self.win_w / 2, self.win_y + self.win_h - 10)
        left, right = (area[0], area[2]) if area else (0, self.root.winfo_screenwidth())
        nx = self.win_x + dx
        if nx < left or nx + self.win_w > right:
            self.direction *= -1
            nx = min(max(nx, left), right - self.win_w)
        self.win_x = nx
        self.root.geometry(f"+{int(self.win_x)}+{self.win_y}")

    def keep_on_top(self):
        # 無邊框視窗偶爾會被其他置頂視窗蓋掉，定期重新置頂
        self.root.attributes("-topmost", True)
        self.root.after(30000, self.keep_on_top)

    # ------------------------------------------------------------ data
    def poll_queue(self):
        changed = False
        while True:
            try:
                kind, payload = self.q.get_nowait()
            except queue.Empty:
                break
            changed = True
            if kind == "local":
                self.local = payload
            elif kind == "quota":
                self.quota_status = payload["status"]
                self.quota_msg = payload.get("message", "")
                if payload["status"] == "ok":
                    self.quota = payload
        if changed:
            self.action_until = 0  # 心情可能變了，馬上重選動作
            self.redraw_ui()
        self.root.after(500, self.poll_queue)

    # ------------------------------------------------------------ UI
    def redraw_ui(self):
        c = self.canvas
        self.last_ui_refresh = time.time()
        for it in self.ui_items:
            c.delete(it)
        self.ui_items = []
        if self.hover:
            self.draw_panel()
        else:
            self.draw_bubble()

    def px(self, v):
        """設計稿以 96 DPI 為準，依實際螢幕縮放換算像素。"""
        return int(round(v * self.dpi))

    def font(self, size=9, bold=False):
        key = (size, bold)
        if key not in self.fonts:
            self.fonts[key] = tkfont.Font(root=self.root, family=FONT, size=size,
                                          weight="bold" if bold else "normal")
        return self.fonts[key]

    def ensure_room(self, need_w, need_h):
        """泡泡／面板需要的空間比視窗大時，把視窗往左右、往上撐大，寵物的位置不動。"""
        dw = max(0, need_w - self.win_w)
        dh = max(0, need_h - self.panel_room)
        if not dw and not dh:
            return
        dw += dw % 2
        self.win_w += dw
        self.panel_room += dh
        self.win_h += dh
        self.win_x -= dw / 2
        self.win_y -= dh
        self.apply_size()

    def text(self, x, y, s, color=INK, size=9, bold=False, anchor="nw"):
        it = self.canvas.create_text(x, y, text=s, fill=color, anchor=anchor, font=self.font(size, bold))
        self.ui_items.append(it)
        return it

    def box(self, x0, y0, x1, y1, tail=True):
        """像素風對話框：切角矩形 + 往下指的小尾巴。"""
        P = self.px
        k = P(4)
        pts = [x0 + k, y0, x1 - k, y0, x1, y0 + k, x1, y1 - k, x1 - k, y1]
        if tail:
            mx = (x0 + x1) // 2
            pts += [mx + P(6), y1, mx, y1 + P(8), mx - P(6), y1]
        pts += [x0 + k, y1, x0, y1 - k, x0, y0 + k]
        self.ui_items.append(self.canvas.create_polygon(pts, fill=PAPER, outline=INK, width=max(2, P(2))))

    def draw_bubble(self):
        P = self.px
        segs = []
        if self.local:
            segs.append((f"${self.local['cost']:.2f}", INK))
        q = self.quota
        if q:
            stale = self.quota_status != "ok"
            for label, w in (("5h", q.get("five_hour")), ("週", q.get("seven_day"))):
                if w:
                    segs.append((f"{label} {w['pct']:.0f}%", MUTED if stale else pct_color(w["pct"])))
        elif self.quota_status == "loading":
            segs.append(("讀取中…", MUTED))
        else:
            segs.append(("額度讀不到", RED))
        if self.mood() == "nap":
            segs.append(("zZ", MUTED))
        f = self.font(9, True)
        gap, padx, pady = P(8), P(9), P(3)
        widths = [f.measure(s) for s, _ in segs]
        total = sum(widths) + gap * (len(segs) - 1)
        h = f.metrics("linespace") + pady * 2
        self.ensure_room(total + padx * 2 + P(16), h + P(24))
        bottom = self.win_h - self.pet_h - 2  # 泡泡尾巴貼著寵物頭頂
        x0 = (self.win_w - total) // 2 - padx
        x1 = x0 + total + padx * 2
        y1 = bottom - P(10)
        y0 = y1 - h
        self.box(x0, y0, x1, y1)
        x = x0 + padx
        for (s, color), w in zip(segs, widths):
            self.text(x, y0 + pady, s, color, 9, True)
            x += w + gap
        self.ui_bbox = (x0, y0, x1, y1 + P(8))

    def draw_panel(self):
        P = self.px
        f9, f9b, f8, f10b = self.font(9), self.font(9, True), self.font(8), self.font(10, True)

        def ls(f):
            return f.metrics("linespace")

        L = self.local
        q = self.quota
        today = dt.date.today()
        rows_top = []
        if L:
            rows_top = [
                ("Cost", f"${L['cost']:.2f}"),
                ("Input Tokens", f"{L['input']:,}"),
                ("Output Tokens", f"{L['output']:,}"),
                ("Cache 寫入 (Miss)", f"{L['cache_write']:,}"),
                ("Cache 讀取 (Hit)", f"{L['cache_read']:,}"),
                ("Messages", f"{L['messages']:,}"),
            ]
        models = [(m.replace("claude-", ""), f"${c:.2f}")
                  for m, c in sorted((L or {}).get("models", {}).items(), key=lambda kv: -kv[1])]
        quota_rows = []
        for label, key in (("5 小時", "five_hour"), ("每週", "seven_day")):
            wv = (q or {}).get(key)
            ra = wv.get("resets_at") if wv else None
            reset = f"重置 {ra:%m/%d %H:%M}（{fmt_left(ra)}）" if ra else ""
            quota_rows.append((label, wv, reset))
        status = {
            "ok": "",
            "loading": "額度讀取中…",
            "expired": "token 已過期，等 Claude Code 更新後自動恢復",
            "no_credentials": "找不到 Claude 登入憑證",
            "error": f"額度讀取失敗（{self.quota_msg}），稍後重試",
        }.get(self.quota_status, "")
        foot = f"額度更新於 {q['fetched_at']:%H:%M:%S}" if q and q.get("fetched_at") else ""
        hint = "右鍵：選單"
        title = f"今日用量  {today:%m/%d}"

        # ---- 先量尺寸
        pad, gapc = P(12), P(20)
        lh, lh8 = ls(f9b) + P(3), ls(f8) + P(2)
        label_w = max(f9.measure(lb) for lb, _, _ in quota_rows) + P(10)
        pct_w = f9b.measure("100.0%") + P(8)
        bar_w = P(110)
        inner = max(
            f10b.measure(title),
            max([f9.measure(k) + gapc + f9b.measure(v) for k, v in rows_top] or [f9.measure("讀取中…")]),
            max([P(8) + f8.measure(m) + gapc + f8.measure(c) for m, c in models] or [0]),
            label_w + bar_w + pct_w,
            label_w + max(f8.measure(r) for _, _, r in quota_rows),
            f8.measure(status) if status else f8.measure(foot) + gapc + f8.measure(hint),
        )
        w = inner + pad * 2
        h = (pad + ls(f10b) + P(6) + lh * max(len(rows_top), 1)
             + (P(4) + lh8 * len(models) if models else 0)
             + P(12) + ls(f10b) + P(6)
             + len(quota_rows) * (lh + lh8 + P(6))
             + lh8 + pad)
        self.ensure_room(w + P(16), h + P(24))

        # ---- 再畫
        c = self.canvas
        bottom = self.win_h - self.pet_h - 2
        x0 = (self.win_w - w) // 2
        x1 = x0 + w
        y1 = bottom - P(10)
        y0 = y1 - h
        self.box(x0, y0, x1, y1)
        x, y, xr = x0 + pad, y0 + pad, x1 - pad
        self.text(x, y, title, INK, 10, True)
        y += ls(f10b) + P(6)
        if not rows_top:
            self.text(x, y, "讀取中…", MUTED)
            y += lh
        for k, v in rows_top:
            self.text(x, y, k, MUTED)
            self.text(xr, y, v, INK, 9, True, "ne")
            y += lh
        if models:
            y += P(4)
            for m, cost in models:
                self.text(x + P(8), y, m, MUTED, 8)
                self.text(xr, y, cost, MUTED, 8, False, "ne")
                y += lh8
        y += P(6)
        self.ui_items.append(c.create_line(x, y, xr, y, fill="#e3d6cf", width=1))
        y += P(6)
        self.text(x, y, "額度", INK, 10, True)
        y += ls(f10b) + P(6)
        for label, wv, reset in quota_rows:
            self.text(x, y, label, MUTED)
            if wv:
                p = wv["pct"]
                self.text(xr, y, f"{p:.1f}%", pct_color(p), 9, True, "ne")
                bx0, bx1 = x + label_w, xr - pct_w
                bh = P(8)
                by0 = y + (ls(f9) - bh) // 2
                self.ui_items.append(c.create_rectangle(bx0, by0, bx1, by0 + bh, fill="#efe6df", outline=INK))
                fillw = int((bx1 - bx0) * min(p, 100) / 100)
                if fillw > 1:
                    self.ui_items.append(c.create_rectangle(bx0 + 1, by0 + 1, bx0 + fillw, by0 + bh,
                                                            fill=pct_color(p), outline=""))
                if reset:
                    self.text(x + label_w, y + lh, reset, MUTED, 8)
            else:
                self.text(xr, y, "—", MUTED, 9, False, "ne")
            y += lh + lh8 + P(6)
        if status:  # 狀態訊息比較長，獨佔一行
            self.text(x, y, status, MUTED if self.quota_status == "loading" else RED, 8)
        else:
            self.text(x, y, foot, MUTED, 8)
            self.text(xr, y, hint, MUTED, 8, False, "ne")
        self.ui_bbox = (x0, y0, x1, y1 + P(8))

    def poll_hover(self):
        px, py = self.root.winfo_pointerxy()
        cx, cy = px - self.root.winfo_rootx(), py - self.root.winfo_rooty()
        pet_box = (self.win_w // 2 - self.pet_w // 2, self.win_h - self.pet_h, self.win_w // 2 + self.pet_w // 2, self.win_h)
        if FORCE_HOVER:
            inside = True
        else:
            inside = any(b[0] <= cx <= b[2] and b[1] <= cy <= b[3] for b in (pet_box, self.ui_bbox))
        now = time.time()
        if inside and self.drag is None:
            self.hover_off_since = None
            if not self.hover:
                self.hover = True
                self.redraw_ui()
        elif self.hover:
            if self.hover_off_since is None:
                self.hover_off_since = now
            elif now - self.hover_off_since > 0.35:
                self.hover = False
                self.redraw_ui()
        elif now - self.last_ui_refresh > 30:
            self.redraw_ui()  # 倒數時間等定期刷新
        self.root.after(120, self.poll_hover)

    # ------------------------------------------------------------ 滑鼠
    def on_press(self, e):
        self.drag = (e.x_root, e.y_root, self.win_x, self.win_y, False)

    def on_drag(self, e):
        if not self.drag:
            return
        sx, sy, wx, wy, moved = self.drag
        dx, dy = e.x_root - sx, e.y_root - sy
        if moved or abs(dx) + abs(dy) > 4:
            self.drag = (sx, sy, wx, wy, True)
            self.win_x, self.win_y = wx + dx, int(wy + dy)
            self.root.geometry(f"+{int(self.win_x)}+{self.win_y}")

    def on_release(self, e):
        moved = self.drag and self.drag[4]
        self.drag = None
        if moved:
            self.save_cfg()
        else:  # 點一下 = 摸摸頭
            self.override = ("happy", time.time() + 1.6)

    def build_menu(self):
        self.walk_var = tk.BooleanVar(value=bool(self.cfg["walk"]))
        self.scale_var = tk.IntVar(value=int(self.cfg["scale"]))
        self.startup_var = tk.BooleanVar(value=os.path.exists(STARTUP_LNK))
        m = tk.Menu(self.root, tearoff=0, font=(FONT, 9))
        m.add_command(label="立即更新", command=self.worker_kick)
        m.add_checkbutton(label="散步", variable=self.walk_var, command=self.toggle_walk)
        sub = tk.Menu(m, tearoff=0, font=(FONT, 9))
        for s in (2, 3, 4):
            sub.add_radiobutton(label=f"{s}x", value=s, variable=self.scale_var, command=self.change_scale)
        m.add_cascade(label="大小", menu=sub)
        m.add_checkbutton(label="開機自動啟動", variable=self.startup_var, command=self.toggle_startup)
        m.add_separator()
        m.add_command(label="結束", command=self.quit)
        self.menu = m

    def on_menu(self, e):
        self.startup_var.set(os.path.exists(STARTUP_LNK))
        self.menu.tk_popup(e.x_root, e.y_root)

    def worker_kick(self):
        self.worker.kick.set()

    def toggle_walk(self):
        self.cfg["walk"] = self.walk_var.get()
        self.action_until = 0
        self.save_cfg()

    def change_scale(self):
        self.cfg["scale"] = self.scale_var.get()
        old_h = self.win_h
        self.load_sprites()
        self.win_y += old_h - self.win_h  # 腳的位置不變
        self.apply_size()
        self.anim = ""
        self.redraw_ui()
        self.save_cfg()

    def toggle_startup(self):
        if self.startup_var.get():
            pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
            ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut($args[0]);"
                  "$s.TargetPath=$args[1];$s.Arguments='\"'+$args[2]+'\"';$s.WorkingDirectory=$args[3];$s.Save()")
            subprocess.run(["powershell", "-NoProfile", "-Command", ps, STARTUP_LNK, pyw,
                            os.path.abspath(__file__), HERE], creationflags=0x08000000)
        elif os.path.exists(STARTUP_LNK):
            os.remove(STARTUP_LNK)
        self.startup_var.set(os.path.exists(STARTUP_LNK))

    def save_cfg(self):
        self.cfg["x"], self.cfg["y"] = int(self.win_x), int(self.win_y)
        try:
            with open(CONFIG_PATH, "w", encoding="utf-8") as f:
                json.dump(self.cfg, f, indent=2)
        except OSError:
            pass

    def quit(self):
        self.save_cfg()
        self.root.destroy()


def main():
    # 只允許一隻：已經有在跑就直接結束
    ctypes.windll.kernel32.CreateMutexW(None, False, "ClaudeUsagePet.SingleInstance")
    if ctypes.windll.kernel32.GetLastError() == 183:
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)  # 高 DPI 下像素不糊
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass
    Pet().root.mainloop()


if __name__ == "__main__":
    main()
