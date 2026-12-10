"""產生單檔 HTML 說明（圖片內嵌），輸出到桌面。

執行：py -I tools/make_guide.py   （先跑過 make_docs.py 產生 docs/images）
"""
import base64, os, sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
IMG = os.path.join(os.path.dirname(TOOLS), "docs", "images")
OUT = os.path.join(os.path.expanduser("~"), "Desktop", "Claude用量寵物說明.html")


def uri(name):
    with open(os.path.join(IMG, name), "rb") as f:
        data = f.read()
    mime = "image/svg+xml" if name.endswith(".svg") else "image/png"
    return f"data:{mime};base64,{base64.b64encode(data).decode()}"


def img(name, alt, w=None):
    ws = f' style="width:{w}px;max-width:100%"' if w else ""
    return f'<img src="{uri(name)}" alt="{alt}"{ws}>'


ARCH = """
<svg viewBox="0 0 860 380" class="diagram" role="img" aria-label="資料流程圖">
 <defs><marker id="ar" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0L10,5L0,10z" fill="#3b2a3a"/></marker></defs>
 <g font-family="inherit" font-size="13">
  <!-- 來源 -->
  <rect x="10" y="30" width="220" height="70" rx="10" fill="#e9f2ff" stroke="#6b8fd6"/>
  <text x="120" y="58" text-anchor="middle" font-weight="bold">Claude Code 登入憑證</text>
  <text x="120" y="80" text-anchor="middle" fill="#555">.credentials.json（只讀 token）</text>
  <rect x="10" y="250" width="220" height="70" rx="10" fill="#e9f2ff" stroke="#6b8fd6"/>
  <text x="120" y="278" text-anchor="middle" font-weight="bold">本機對話紀錄</text>
  <text x="120" y="300" text-anchor="middle" fill="#555">projects 資料夾裡的 .jsonl</text>
  <!-- 處理 -->
  <rect x="300" y="20" width="240" height="90" rx="10" fill="#fff4e0" stroke="#d98a00"/>
  <text x="420" y="48" text-anchor="middle" font-weight="bold">查詢官方用量 API</text>
  <text x="420" y="70" text-anchor="middle" fill="#555">每 5 分鐘一次</text>
  <text x="420" y="90" text-anchor="middle" fill="#555">→ 5h／每週百分比、重置時間</text>
  <rect x="300" y="215" width="240" height="140" rx="10" fill="#fff4e0" stroke="#d98a00"/>
  <text x="420" y="243" text-anchor="middle" font-weight="bold">增量掃描今天的紀錄</text>
  <text x="420" y="266" text-anchor="middle" fill="#555">每 60 秒，只讀新增的部分</text>
  <text x="420" y="288" text-anchor="middle" fill="#555">① 同一則回覆去重</text>
  <text x="420" y="310" text-anchor="middle" fill="#555">② 依模型單價換算費用</text>
  <text x="420" y="332" text-anchor="middle" fill="#555">③ 計算你送出的訊息數</text>
  <!-- 寵物 -->
  <rect x="620" y="110" width="230" height="150" rx="12" fill="#eaf7ef" stroke="#2e9e5b"/>
  <text x="735" y="140" text-anchor="middle" font-weight="bold">桌面小貓</text>
  <text x="735" y="166" text-anchor="middle" fill="#555">泡泡：費用 · 5h · 週</text>
  <text x="735" y="188" text-anchor="middle" fill="#555">明細面板</text>
  <text x="735" y="210" text-anchor="middle" fill="#555">心情／動作</text>
  <text x="735" y="238" text-anchor="middle" fill="#888" font-size="12">（背景執行緒取資料，畫面不卡）</text>
  <line x1="230" y1="65" x2="296" y2="65" stroke="#3b2a3a" stroke-width="1.6" marker-end="url(#ar)"/>
  <line x1="230" y1="285" x2="296" y2="285" stroke="#3b2a3a" stroke-width="1.6" marker-end="url(#ar)"/>
  <path d="M540,65 C590,65 590,150 616,160" fill="none" stroke="#3b2a3a" stroke-width="1.6" marker-end="url(#ar)"/>
  <path d="M540,285 C590,285 590,215 616,210" fill="none" stroke="#3b2a3a" stroke-width="1.6" marker-end="url(#ar)"/>
  <text x="250" y="57" fill="#888" font-size="11">token</text>
  <text x="420" y="140" text-anchor="middle" fill="#6b8fd6" font-size="12">HTTPS → api.anthropic.com</text>
  <text x="420" y="160" text-anchor="middle" fill="#888" font-size="12">token 過期：不刷新，等 Claude Code 自己更新</text>
 </g>
</svg>"""

MOOD = """
<svg viewBox="0 0 860 300" class="diagram" role="img" aria-label="心情判斷順序">
 <defs><marker id="ar2" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0L10,5L0,10z" fill="#3b2a3a"/></marker></defs>
 <g font-family="inherit" font-size="13">
  <text x="10" y="20" fill="#888" font-size="12">由上往下判斷，符合第一個條件就決定心情</text>
  %ROWS%
 </g>
</svg>"""

rows = [
    ("完全讀不到額度？", "疑惑", "#8a7b88"),
    ("5h 或 週 達 100%，或被鎖？", "睡覺（額度用完）", "#6b7cff"),
    ("5h ≥ 80% 或 週 ≥ 90%？", "累趴", "#d64545"),
    ("超過 30 分鐘沒用 Claude Code？", "打瞌睡", "#6b7cff"),
    ("5h ≥ 50% 或 週 ≥ 75%？", "流汗", "#d98a00"),
    ("以上都不是", "正常", "#2e9e5b"),
]
parts = []
for i, (cond, res, col) in enumerate(rows):
    y = 35 + i * 43
    parts.append(f'<rect x="10" y="{y}" width="380" height="34" rx="8" fill="#fff" stroke="#c9bfd0"/>')
    parts.append(f'<text x="24" y="{y + 22}">{cond}</text>')
    parts.append(f'<line x1="390" y1="{y + 17}" x2="476" y2="{y + 17}" stroke="#3b2a3a" stroke-width="1.5" marker-end="url(#ar2)"/>')
    if i < len(rows) - 1:
        parts.append(f'<text x="412" y="{y + 12}" fill="#888" font-size="11">是</text>')
        parts.append(f'<line x1="200" y1="{y + 34}" x2="200" y2="{y + 43}" stroke="#c9bfd0" stroke-width="1.5"/>')
        parts.append(f'<text x="208" y="{y + 42}" fill="#aaa" font-size="10">否</text>')
    parts.append(f'<rect x="480" y="{y}" width="200" height="34" rx="17" fill="{col}"/>')
    parts.append(f'<text x="580" y="{y + 22}" text-anchor="middle" fill="#fff" font-weight="bold">{res}</text>')
MOOD = MOOD.replace("%ROWS%", "".join(parts))

TIMELINE = """
<svg viewBox="0 0 860 200" class="diagram" role="img" aria-label="各項更新頻率">
 <g font-family="inherit" font-size="13">
  %BARS%
 </g>
</svg>"""
bars = [
    ("動畫影格", "每 0.05 秒", "依影格速度切換圖片、走路時移動視窗", 70),
    ("滑鼠位置檢查", "每 0.12 秒", "判斷要不要展開／收起明細", 110),
    ("本機紀錄掃描", "每 60 秒", "今日費用、Tokens、訊息數", 250),
    ("官方額度查詢", "每 5 分鐘", "5h／每週百分比；失敗 1～2 分鐘後重試", 360),
    ("重新置頂", "每 30 秒", "避免被其他置頂視窗蓋住", 200),
]
bp = []
for i, (name, freq, desc, w) in enumerate(bars):
    y = 12 + i * 37
    bp.append(f'<text x="10" y="{y + 19}" font-weight="bold">{name}</text>')
    bp.append(f'<rect x="130" y="{y + 4}" width="{w}" height="22" rx="5" fill="#f5a25d" opacity="{0.45 + i * 0.1:.2f}"/>')
    bp.append(f'<text x="138" y="{y + 20}" fill="#3b2a3a" font-weight="bold">{freq}</text>')
    bp.append(f'<text x="{140 + w}" y="{y + 20}" fill="#555">{desc}</text>')
TIMELINE = TIMELINE.replace("%BARS%", "".join(bp))

WINDOW = """
<svg viewBox="0 0 860 300" class="diagram" role="img" aria-label="透明視窗原理">
 <g font-family="inherit" font-size="13">
  <text x="20" y="22" font-weight="bold">程式畫的樣子</text>
  <rect x="20" y="35" width="200" height="250" fill="#ff00fe" stroke="#3b2a3a"/>
  <rect x="60" y="80" width="120" height="34" rx="4" fill="#fffaf2" stroke="#3b2a3a" stroke-width="2"/>
  <text x="120" y="102" text-anchor="middle" font-size="12" fill="#3b2a3a">$15.89 5h 17%</text>
  <image x="72" y="160" width="96" height="96" style="image-rendering:pixelated" href="%CAT%"/>
  <text x="120" y="275" text-anchor="middle" fill="#fff" font-size="11">整個視窗底色是「洋紅色」</text>
  <text x="300" y="150" font-size="26" fill="#3b2a3a">→</text>
  <text x="270" y="185" fill="#555" font-size="12">Windows 把洋紅色</text>
  <text x="270" y="203" fill="#555" font-size="12">當成透明處理</text>
  <text x="420" y="22" font-weight="bold">你看到的樣子</text>
  <rect x="420" y="35" width="200" height="250" fill="url(#desk)" stroke="#bbb" stroke-dasharray="4 4"/>
  <defs><pattern id="desk" width="16" height="16" patternUnits="userSpaceOnUse"><rect width="16" height="16" fill="#dfe8f5"/><rect width="8" height="8" fill="#d3deee"/><rect x="8" y="8" width="8" height="8" fill="#d3deee"/></pattern></defs>
  <rect x="460" y="80" width="120" height="34" rx="4" fill="#fffaf2" stroke="#3b2a3a" stroke-width="2"/>
  <text x="520" y="102" text-anchor="middle" font-size="12" fill="#3b2a3a">$15.89 5h 17%</text>
  <image x="472" y="160" width="96" height="96" style="image-rendering:pixelated" href="%CAT%"/>
  <text x="650" y="90" fill="#3b2a3a" font-weight="bold">● 透明區：</text>
  <text x="650" y="112" fill="#555">看得到底下的桌面</text>
  <text x="650" y="132" fill="#555">滑鼠點擊會直接穿過去</text>
  <text x="650" y="180" fill="#3b2a3a" font-weight="bold">● 小貓與泡泡：</text>
  <text x="650" y="202" fill="#555">可以拖曳、點擊、右鍵</text>
  <text x="650" y="240" fill="#3b2a3a" font-weight="bold">● 無邊框＋永遠在最上層</text>
  <text x="650" y="262" fill="#555">不佔工作列</text>
 </g>
</svg>"""

# 用小貓第一格當圖示
sys.path.insert(0, TOOLS)
import make_docs as md, make_sprites as ms
cat = md.data_uri(ms.build()["idle"][0][0])
WINDOW = WINDOW.replace("%CAT%", cat)

moods = [
    ("mood-idle.png", "正常", "5h 未滿 50% 且週未滿 75%", "散步、偶爾眨眼"),
    ("mood-tired.png", "流汗", "5h ≥ 50% 或週 ≥ 75%", "半瞇眼冒汗，走得比較慢"),
    ("mood-exhausted.png", "累趴", "5h ≥ 80% 或週 ≥ 90%", "攤在地上不動"),
    ("mood-sleep.png", "睡覺", "額度用完，或 30 分鐘沒用 Claude Code", "窩成一團冒 Z"),
    ("mood-confused.png", "疑惑", "完全讀不到額度", "頭上冒問號"),
    ("mood-happy.png", "開心", "你點了牠一下", "冒愛心"),
]
mood_cards = "".join(
    f'<div class="mood"><div class="mimg">{img(f, n, 112)}</div><h4>{n}</h4><p class="cond">{c}</p><p>{d}</p></div>'
    for f, n, c, d in moods)

html = f"""<!DOCTYPE html>
<html lang="zh-Hant"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Claude 用量桌面小寵物｜說明</title>
<meta name="description" content="一隻待在 Windows 桌面上的像素小貓，頭上顯示 Claude Code 的今日費用與 5 小時／每週額度，額度用得越兇牠越累。介紹畫面、心情變化、操作方式，以及資料來源、去重計費、心情判斷與透明視窗的運作原理。">
<link rel="icon" href="{cat}">
<style>
:root{{--ink:#3b2a3a;--muted:#7d6f7b;--paper:#fffaf2;--accent:#f5a25d;--line:#eadfd6;--bg:#f6f2ee}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--ink);font-family:'Microsoft JhengHei UI','Microsoft JhengHei','PingFang TC','Noto Sans TC',sans-serif;line-height:1.75}}
header{{background:linear-gradient(135deg,#ffe3c7,#fff6ec 60%,#e9f2ff);padding:48px 24px 36px;border-bottom:1px solid var(--line)}}
.wrap{{max-width:980px;margin:0 auto;padding:0 24px}}
header .wrap{{display:flex;gap:32px;align-items:center;flex-wrap:wrap}}
header h1{{font-size:34px;margin:0 0 8px}}
header p{{margin:0;color:var(--muted);font-size:16px}}
.hero-img{{flex:0 0 auto;text-align:center}}
nav{{position:sticky;top:0;z-index:5;background:rgba(255,250,242,.95);backdrop-filter:blur(6px);border-bottom:1px solid var(--line)}}
nav .wrap{{display:flex;gap:4px;flex-wrap:wrap;padding:8px 24px}}
nav a{{color:var(--ink);text-decoration:none;padding:4px 12px;border-radius:999px;font-size:14px}}
nav a:hover{{background:#ffe3c7}}
section{{padding:36px 0 8px}}
h2{{font-size:24px;margin:0 0 6px;display:flex;align-items:center;gap:10px}}
h2 .num{{background:var(--accent);color:#fff;border-radius:8px;width:32px;height:32px;display:inline-flex;align-items:center;justify-content:center;font-size:16px}}
h3{{font-size:18px;margin:26px 0 8px}}
.lead{{color:var(--muted);margin:0 0 18px}}
.card{{background:#fff;border:1px solid var(--line);border-radius:14px;padding:20px 22px;margin:14px 0;box-shadow:0 1px 3px rgba(59,42,58,.05)}}
.row{{display:flex;gap:24px;align-items:flex-start;flex-wrap:wrap}}
.row>.fig{{flex:0 0 auto;text-align:center}}
.row>.txt{{flex:1 1 320px}}
.fig .cap{{font-size:12px;color:var(--muted);margin-top:4px}}
table{{border-collapse:collapse;width:100%;font-size:14.5px}}
th,td{{text-align:left;padding:8px 10px;border-bottom:1px solid var(--line);vertical-align:top}}
th{{background:#fbf6f1;font-weight:bold}}
.pill{{display:inline-block;padding:0 10px;border-radius:999px;color:#fff;font-size:13px;font-weight:bold}}
.g{{background:#2e9e5b}}.a{{background:#d98a00}}.r{{background:#d64545}}.m{{background:#8a7b88}}
.moods{{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:14px}}
.mood{{background:#fff;border:1px solid var(--line);border-radius:14px;padding:12px;text-align:center}}
.mood .mimg{{background:#f3eef8;border-radius:10px;padding:6px}}
.mood h4{{margin:8px 0 2px;font-size:16px}}
.mood p{{margin:0;font-size:13px}}
.mood .cond{{color:var(--muted)}}
.diagram{{width:100%;height:auto;display:block}}
.steps{{counter-reset:s;list-style:none;padding:0;margin:0}}
.steps li{{counter-increment:s;position:relative;padding:4px 0 10px 42px}}
.steps li::before{{content:counter(s);position:absolute;left:0;top:4px;width:28px;height:28px;border-radius:50%;background:var(--ink);color:#fff;display:flex;align-items:center;justify-content:center;font-size:14px}}
.note{{background:#fff8e6;border-left:4px solid #d98a00;padding:10px 14px;border-radius:6px;font-size:14px;margin:12px 0}}
.safe{{background:#eaf7ef;border-left:4px solid #2e9e5b}}
.mono{{font-family:Consolas,'Cascadia Mono',monospace;font-size:13px;background:#f3eef8;padding:1px 6px;border-radius:4px;word-break:break-all}}
details{{background:#fff;border:1px solid var(--line);border-radius:10px;padding:10px 16px;margin:8px 0}}
summary{{cursor:pointer;font-weight:bold}}
.gh{{display:inline-block;background:var(--ink);color:#fff;text-decoration:none;padding:6px 14px;border-radius:999px;font-size:14px}}
.gh:hover{{background:#5a4358}}
footer{{color:var(--muted);font-size:13px;text-align:center;padding:40px 0}}
</style></head><body>

<header><div class="wrap">
 <div style="flex:1 1 380px">
  <h1>🐱 Claude 用量桌面小寵物</h1>
  <p>一隻待在桌面上的像素小貓，頭上隨時顯示 Claude Code 的<b>今日費用</b>與 <b>5 小時／每週額度</b>。<br>額度用得越兇，牠就越累。</p>
  <p style="margin-top:14px"><a class="gh" href="https://github.com/wpohao/claude-usage-pet" target="_blank" rel="noopener">GitHub：wpohao/claude-usage-pet ↗</a></p>
 </div>
 <div class="hero-img">{img("hero.svg", "泡泡示意", 300)}</div>
</div></header>

<nav><div class="wrap">
 <a href="#start">快速開始</a><a href="#screens">畫面導覽</a><a href="#moods">心情變化</a><a href="#ops">操作</a><a href="#how">運作原理</a><a href="#privacy">資料與安全</a><a href="#faq">常見問題</a>
</div></nav>

<main class="wrap">

<section id="start">
 <h2><span class="num">1</span>快速開始</h2>
 <p class="lead">需要 Windows 和 Python 3（內建 tkinter 即可），不用額外安裝任何套件。</p>
 <div class="card"><ol class="steps">
  <li>從 GitHub 下載程式：<a href="https://github.com/wpohao/claude-usage-pet" target="_blank" rel="noopener">wpohao/claude-usage-pet</a>（<span class="mono">git clone https://github.com/wpohao/claude-usage-pet.git</span>，或在頁面上按 Code → Download ZIP 後解壓縮）</li>
  <li>打開專案資料夾 <span class="mono">claude-usage-pet</span></li>
  <li>雙擊 <b>pet.pyw</b>（如果問你用什麼開啟，選 Python／pythonw.exe）</li>
  <li>小貓會出現在主螢幕右下角，用滑鼠拖到喜歡的位置，牠會記住</li>
  <li>想每次開機都出現：在小貓身上按<b>右鍵</b> → 勾選「<b>開機自動啟動</b>」</li>
 </ol>
 <div class="note">同一時間只會有一隻小貓，重複開啟不會多出第二隻。剛啟動時泡泡會先顯示「讀取中…」，幾秒內就會出現數字。</div>
 </div>
 <div class="card" style="text-align:center">{img("walk.png", "小貓走來走去", 360)}<div class="fig"><div class="cap">開啟「散步」時，小貓會在螢幕下方來回走動</div></div></div>
</section>

<section id="screens">
 <h2><span class="num">2</span>畫面導覽</h2>
 <p class="lead">平常只看泡泡，想看細節時把滑鼠移上去。以下介面圖依程式版面繪製，數字為範例。</p>

 <div class="card"><div class="row">
  <div class="fig">{img("hero.svg", "泡泡", 300)}<div class="cap">頭上泡泡</div></div>
  <div class="txt">
   <h3 style="margin-top:0">頭上泡泡：一眼看重點</h3>
   <p>一行顯示 <b>今日費用 · 5h 額度 · 每週額度</b>。百分比會依用量變色：</p>
   <table>
    <tr><td><span class="pill g">綠</span></td><td>低於 50%</td></tr>
    <tr><td><span class="pill a">橘</span></td><td>50% ～ 未滿 80%</td></tr>
    <tr><td><span class="pill r">紅</span></td><td>80% 以上</td></tr>
    <tr><td><span class="pill m">灰</span></td><td>資料暫時沒更新（例如 token 過期），顯示最後一次讀到的數字</td></tr>
   </table>
  </div>
 </div></div>

 <div class="card"><div class="row">
  <div class="fig">{img("panel.svg", "明細面板", 300)}<div class="cap">滑鼠移上去展開</div></div>
  <div class="txt">
   <h3 style="margin-top:0">明細面板：完整數字</h3>
   <table>
    <tr><th>區塊</th><th>內容</th></tr>
    <tr><td>今日用量</td><td>Cost、Input／Output Tokens、Cache 寫入 (Miss)、Cache 讀取 (Hit)、Messages（你今天送出的訊息數）</td></tr>
    <tr><td>各模型</td><td>今天每個模型各花了多少錢</td></tr>
    <tr><td>額度</td><td>5 小時與每週的進度條、重置時間、還剩多久重置</td></tr>
    <tr><td>頁尾</td><td>額度最後更新的時間；有狀況時改成提示文字</td></tr>
   </table>
   <p style="font-size:14px;color:var(--muted)">滑鼠離開約 0.35 秒後自動收回成泡泡。</p>
  </div>
 </div></div>

 <div class="card">
  <h3 style="margin-top:0">各種狀態下的泡泡</h3>
  <img src="{uri("bubble-states.svg")}" alt="各狀態泡泡" style="width:100%">
 </div>
</section>

<section id="moods">
 <h2><span class="num">3</span>心情變化</h2>
 <p class="lead">小貓的樣子反映額度用量，不用看數字也知道目前用得兇不兇。</p>
 <div class="moods">{mood_cards}</div>
</section>

<section id="ops">
 <h2><span class="num">4</span>操作方式</h2>
 <div class="card"><div class="row">
  <div class="fig">{img("menu.svg", "右鍵選單", 330)}<div class="cap">右鍵選單</div></div>
  <div class="txt">
   <table>
    <tr><th>動作</th><th>效果</th></tr>
    <tr><td>滑鼠移上去</td><td>展開明細面板</td></tr>
    <tr><td>左鍵拖曳</td><td>搬家，位置會記住</td></tr>
    <tr><td>左鍵點一下</td><td>摸摸頭，牠會開心冒愛心</td></tr>
    <tr><td>右鍵 → 立即更新</td><td>馬上重新讀取額度和今日用量</td></tr>
    <tr><td>右鍵 → 散步</td><td>取消勾選後乖乖待在原地</td></tr>
    <tr><td>右鍵 → 大小</td><td>2x／3x／4x，腳的位置不變</td></tr>
    <tr><td>右鍵 → 開機自動啟動</td><td>在 Windows「啟動」資料夾建立或移除捷徑</td></tr>
    <tr><td>右鍵 → 結束</td><td>關閉小貓，並記住目前位置</td></tr>
   </table>
  </div>
 </div></div>
</section>

<section id="how">
 <h2><span class="num">5</span>運作原理</h2>
 <p class="lead">小貓背後做三件事：取資料、判斷心情、在桌面上畫出來。</p>

 <div class="card">
  <h3 style="margin-top:0">① 資料從哪裡來</h3>
  {ARCH}
  <table style="margin-top:12px">
   <tr><th>顯示的數字</th><th>來源</th><th>怎麼算</th></tr>
   <tr><td>5h／每週額度<br>重置時間</td><td>Anthropic 官方用量 API</td><td>用這台電腦 Claude Code 的登入 token 向官方查詢，直接顯示官方回傳的百分比</td></tr>
   <tr><td>今日費用<br>Tokens</td><td>本機 Claude Code 對話紀錄</td><td>只看<b>今天</b>（本機時區）的紀錄。每則 Claude 回覆都記有用了多少 token，依模型的官方 API 單價換算成金額後加總</td></tr>
   <tr><td>Messages</td><td>同上</td><td>只算你親手送出的訊息；系統自動插入的內容、指令回顯、子代理的訊息不算</td></tr>
  </table>
  <div class="note"><b>為什麼要去重？</b>Claude Code 會把同一則回覆分成好幾行寫進紀錄，每行都帶著同一份用量。小貓以「回覆編號＋請求編號」辨認，同一則只算一次，避免費用被重複計算。</div>
  <div class="note"><b>為什麼只讀新增的部分？</b>對話紀錄檔可能很大。小貓會記住每個檔案上次讀到哪裡，下次只讀新增的內容，所以每分鐘掃描一次也幾乎不耗資源；過了午夜就自動歸零重算。</div>
 </div>

 <div class="card">
  <h3 style="margin-top:0">② 多久更新一次</h3>
  {TIMELINE}
  <p style="font-size:14px;color:var(--muted)">取資料在背景進行，網路慢或掃描檔案時，小貓的動作不會卡住。</p>
 </div>

 <div class="card">
  <h3 style="margin-top:0">③ 心情怎麼決定</h3>
  {MOOD}
  <p style="font-size:14px">心情決定後，小貓每隔幾秒隨機挑下一個動作：正常時約一半機率去散步，流汗時比較懶得動也走得慢；累趴、睡覺時就待在原地。資料一更新，會馬上重新判斷心情。</p>
 </div>

 <div class="card">
  <h3 style="margin-top:0">④ 怎麼「站」在桌面上</h3>
  {WINDOW}
  <p style="font-size:14px">小貓其實是一個沒有邊框、永遠置頂的小視窗。視窗底色用一個平常不會出現的洋紅色，Windows 會把這個顏色當成透明，所以你只看到小貓和泡泡，旁邊的空白不會擋到你點其他東西。散步就是一點一點移動這個視窗，碰到螢幕邊緣（不含工作列）就轉身。</p>
 </div>

 <div class="card">
  <h3 style="margin-top:0">⑤ 小貓的圖從哪來</h3>
  <p>小貓是一張像素風的「sprite sheet」：一張大圖裡，每一列是一種動作，每一格是一張影格。程式依照說明檔知道每個動作在第幾列、有幾格、每秒播幾格，依序切換就成了動畫。</p>
  <div style="overflow-x:auto">{img("spritesheet.svg", "sprite sheet")}</div>
  <p style="font-size:14px">想換造型，只要準備一張同樣排法的透明背景 PNG，並改好說明檔即可，不用改程式。缺少的動作會自動用相近的代替。</p>
 </div>
</section>

<section id="privacy">
 <h2><span class="num">6</span>資料與安全</h2>
 <div class="card">
  <div class="note safe"><b>只讀不寫：</b>小貓只讀取登入 token 去查額度，<b>不會刷新、不會改寫</b>任何憑證；token 過期時就等 Claude Code 自己更新，1 分鐘內自動恢復。</div>
  <div class="note safe"><b>不外傳對話內容：</b>對外連線只有查詢官方額度這一項；對話紀錄只在本機讀取用量數字，不會送到任何地方。</div>
  <div class="note"><b>共用帳號注意：</b>額度百分比是<b>整個帳號</b>（所有共用的人）的用量；費用只計算<b>這台電腦</b>上的紀錄。</div>
  <div class="note"><b>費用是估算：</b>依官方 API 單價換算，不是帳單。計算規則與 VS Code 擴充套件「Claude Code Usage」相同，兩邊數字應一致；官方調價時需要更新價目表。新模型若不在價目表內，依同家族推估（例如 Haiku 5.5 以 Haiku 4.5 單價計算）。</div>
 </div>
</section>

<section id="faq">
 <h2><span class="num">7</span>常見問題</h2>
 <details><summary>雙擊 pet.pyw 沒反應？</summary><p>確認 .pyw 檔的開啟方式是 Python（pythonw.exe）。如果已經有一隻小貓在跑，新開的會自動結束——找找看螢幕角落是不是已經有一隻。</p></details>
 <details><summary>頭上冒問號，泡泡顯示「額度讀不到」？</summary><p>把滑鼠移上去看頁尾提示：<br>・「token 已過期」：打開 Claude Code 隨便用一次讓它更新登入，1 分鐘內就會恢復。<br>・「找不到 Claude 登入憑證」：這台電腦的 Claude Code 還沒登入。<br>・「額度讀取失敗」：多半是網路問題，會自動重試，也可以右鍵「立即更新」。</p></details>
 <details><summary>泡泡的百分比變成灰色？</summary><p>代表最近一次查詢沒成功，顯示的是上一次的數字。等查詢恢復就會回到彩色。</p></details>
 <details><summary>費用和 VS Code 狀態列不一樣？</summary><p>兩邊各自定時更新，會有幾分鐘時間差。右鍵「立即更新」後再比對；若仍不同，可能是官方調價、價目表需要更新。</p></details>
 <details><summary>小貓跑到奇怪的位置或螢幕外面？</summary><p>打開資料夾裡的 config.json，把 x、y 改成 null 後重新啟動，小貓會回到主螢幕右下角。</p></details>
 <details><summary>覺得小貓走來走去很干擾？</summary><p>右鍵取消勾選「散步」，牠就會待在原地，數字照常更新。</p></details>
</section>

</main>
<footer>Claude 用量桌面小寵物 · 說明文件 · 介面圖為示意，數字為範例</footer>
</body></html>"""

with open(OUT, "w", encoding="utf-8") as f:
    f.write(html)
print(OUT, len(html))
