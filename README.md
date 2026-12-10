# 🐱 Claude 用量桌面小寵物

一隻待在桌面上的像素小貓。頭上的泡泡顯示**今日費用**和 **5 小時／每週額度**，滑鼠移上去會展開完整明細。額度用得越兇，牠就越累。

<p align="center">
  <img src="docs/images/hero.svg" alt="頭上泡泡顯示今日費用與額度" width="300">
  <img src="docs/images/walk.png" alt="小貓在桌面上走來走去" width="360">
</p>

> 本文件的介面圖是依照程式版面繪製的**示意圖**，數字是範例值；動畫圖直接取自寵物素材。

---

## 目錄

- [快速開始](#快速開始)
- [畫面導覽](#畫面導覽)
- [心情變化](#心情變化)
- [操作方式](#操作方式)
- [資料從哪裡來](#資料從哪裡來)
- [換成自己的素材](#換成自己的素材)
- [常見問題](#常見問題)
- [檔案結構](#檔案結構)

---

## 快速開始

```
git clone https://github.com/wpohao/claude-usage-pet.git
```

只需要 Windows 上的 Python 3（內建 tkinter），**不用安裝任何套件**。挑一種方式啟動：

| 方式 | 做法 |
|---|---|
| 雙擊 | 在檔案總管雙擊 `pet.pyw`（若詢問開啟方式，選 Python / `pythonw.exe`） |
| Claude Code 對話框 | `! pyw "<專案資料夾>\pet.pyw"` |
| PowerShell | `pyw "<專案資料夾>\pet.pyw"` |

> `<專案資料夾>` 換成你 clone 下來的位置，例如 `C:\Projects\claude-usage-pet`。

第一次會出現在**主螢幕右下角**。想每次開機都出現：在小貓身上按右鍵 → 勾選「**開機自動啟動**」。

同一時間只會有一隻，重複啟動不會多出第二隻。

---

## 畫面導覽

### 頭上泡泡

平常只顯示一行重點：**今日費用 · 5h 額度 · 每週額度**。

<p align="center"><img src="docs/images/hero.svg" alt="泡泡" width="300"></p>

百分比會變色：

| 顏色 | 範圍 |
|---|---|
| 🟢 綠 | 低於 50% |
| 🟠 橘 | 50% ～ 未滿 80% |
| 🔴 紅 | 80% 以上 |
| ⚪ 灰 | 資料暫時沒更新（例如 token 過期），顯示的是最後一次讀到的數字 |

### 滑鼠移上去：完整明細

<p align="center"><img src="docs/images/panel.svg" alt="明細面板" width="300"></p>

| 區塊 | 內容 |
|---|---|
| 今日用量 | Cost、Input／Output Tokens、Cache 寫入 (Miss)、Cache 讀取 (Hit)、Messages（你送出的訊息數） |
| 各模型 | 今天每個模型各花了多少 |
| 額度 | 5 小時、每週的進度條，加上重置時間和倒數 |
| 頁尾 | 額度最後更新時間；有狀況時改顯示提示（例如 token 過期） |

滑鼠離開約 0.35 秒後收回成泡泡。

---

## 心情變化

小貓的樣子跟著額度走：

| | 心情 | 什麼時候 | 行為 |
|:-:|---|---|---|
| <img src="docs/images/mood-idle.png" width="96"> | **正常** | 5h < 50% 且 週 < 75% | 散步、偶爾眨眼 |
| <img src="docs/images/mood-tired.png" width="96"> | **流汗** | 5h ≥ 50% 或 週 ≥ 75% | 半瞇眼、冒汗，走得比較慢 |
| <img src="docs/images/mood-exhausted.png" width="96"> | **累趴** | 5h ≥ 80% 或 週 ≥ 90% | 攤在地上不動 |
| <img src="docs/images/mood-sleep.png" width="96"> | **睡覺** | 額度用完（100% 或被鎖），或 30 分鐘沒用 Claude Code | 窩成一團冒 Z（沒在用時泡泡會多一個 zZ） |
| <img src="docs/images/mood-confused.png" width="96"> | **疑惑** | 完全讀不到額度（例如一開機 token 就過期） | 頭上冒問號 |
| <img src="docs/images/mood-happy.png" width="96"> | **開心** | 你點了牠一下 | 冒愛心 |

各種狀態下的泡泡長這樣：

<p align="center"><img src="docs/images/bubble-states.svg" alt="各狀態的泡泡" width="100%"></p>

---

## 操作方式

| 動作 | 效果 |
|---|---|
| 滑鼠移上去 | 展開明細 |
| 左鍵拖曳 | 搬家，位置會記住 |
| 左鍵點一下 | 摸摸頭（開心冒愛心） |
| 右鍵 | 開啟選單 |

<p align="center"><img src="docs/images/menu.svg" alt="右鍵選單" width="330"></p>

| 選單項目 | 說明 |
|---|---|
| 立即更新 | 馬上重新讀取額度和今日用量 |
| 散步 | 關掉後小貓會乖乖待在原地 |
| 大小 | 2x／3x／4x，腳的位置不變 |
| 開機自動啟動 | 在 Windows「啟動」資料夾建立／移除捷徑 |
| 結束 | 關閉小貓（會記住目前位置） |

小貓身體以外的透明區域，滑鼠點擊會直接穿過去，不會擋到底下的視窗。

---

## 資料從哪裡來

| 數字 | 來源 | 更新頻率 |
|---|---|---|
| 5h／每週額度、重置時間 | Anthropic 官方用量 API（`api.anthropic.com/api/oauth/usage`），用 `~/.claude/.credentials.json` 裡的登入 token 查詢 | 每 5 分鐘；失敗時 1～2 分鐘後重試 |
| 今日費用、Tokens、Messages | 本機 Claude Code 對話紀錄 `~/.claude/projects/**/*.jsonl`，只算**今天**（本機時區） | 每 60 秒，只讀新增的部分 |

幾個要知道的地方：

- **token 只讀不寫**：不會刷新也不會改寫憑證。token 過期時，泡泡數字會變灰、明細頁尾會提示，等 Claude Code 自己更新 token 後就會恢復。
- **共用帳號**：額度百分比是**整個帳號**的用量；費用只算**這台電腦**的紀錄。
- **費用是估算**：依官方 API 單價換算（`pricing.py`），不是帳單。去重方式、訊息判定和單價都照 VS Code 擴充套件 `growthjack.claude-code-usage` 2.5.2，兩邊數字應該一致。官方調價時要更新 `pricing.py`。
- 價目表裡沒有的新模型，依家族推估單價（例如 Haiku 5.5 用 Haiku 4.5 的單價）。

想核對數字，可以執行 `py usage_data.py`，它會印出目前讀到的值，方便跟 VS Code 狀態列比對。

---

## 換成自己的素材

素材是一張 sprite sheet（`assets/cat.png`）加一份說明檔（`assets/cat.json`）。每一**列**是一種動畫，每一**格**是一張影格：

<p align="center"><img src="docs/images/spritesheet.svg" alt="sprite sheet 結構"></p>

`cat.json` 的格式：

```json
{
  "frame_width": 32,
  "frame_height": 32,
  "animations": {
    "idle":       { "row": 0, "frames": 4, "fps": 3 },
    "walk_right": { "row": 2, "frames": 4, "fps": 6 }
  }
}
```

| 動畫名稱 | 用在哪裡 |
|---|---|
| `idle`、`blink` | 正常站著、眨眼 |
| `walk_left`、`walk_right` | 散步 |
| `tired`、`tired_walk_left`、`tired_walk_right` | 流汗 |
| `exhausted` | 累趴 |
| `sleep` | 睡覺、打瞌睡 |
| `happy` | 被摸頭 |
| `confused` | 讀不到額度 |

- 不一定要每種都有：缺的會自動退回相近的（沒有 `tired_walk_left` 就用 `walk_left`，再沒有就用 `idle`）。
- 背景要**透明**，建議用不帶半透明邊緣的像素圖，邊緣才不會有雜色。
- 換完素材重新啟動小貓即可。

內建的小貓由 `tools/make_sprites.py` 產生；README 的圖由 `tools/make_docs.py` 產生。改了素材或介面後重跑：

```
py -I tools/make_sprites.py
py -I tools/make_docs.py
```

---

## 常見問題

**雙擊 `pet.pyw` 沒反應？**
確認 `.pyw` 的開啟方式是 `pythonw.exe`；或改用上面的 `pyw` 指令啟動。若已經有一隻在跑，新的會自動結束。

**頭上一直冒問號、泡泡顯示「額度讀不到」？**
滑鼠移上去看頁尾提示：
- 「token 已過期」：開一下 Claude Code 隨便用一次，讓它更新 token，1 分鐘內就會恢復。
- 「找不到 Claude 登入憑證」：這台電腦的 Claude Code 尚未登入。
- 「額度讀取失敗」：通常是網路問題，會自動重試；也可以右鍵 →「立即更新」。

**泡泡一直顯示「讀取中…」？**
啟動後幾秒內就會有數字。若持續很久，多半是網路連不到 Anthropic。

**費用和 VS Code 狀態列不一樣？**
兩邊每隔一段時間才各自更新，會有時間差。右鍵「立即更新」後再比對；若仍有落差，可能是官方調價，需要更新 `pricing.py`。

**小貓跑到奇怪的位置或螢幕外？**
編輯 `config.json`，把 `x`、`y` 改成 `null` 後重新啟動，小貓會回到主螢幕右下角。

---

## 檔案結構

```
claude-usage-pet/
├─ pet.pyw              主程式（視窗、動畫、泡泡、選單）
├─ usage_data.py        讀取額度 API 與本機對話紀錄
├─ pricing.py           各模型單價
├─ config.json          位置、散步、大小等設定（自動產生，不進 git）
├─ assets/
│  ├─ cat.png           寵物素材（sprite sheet）
│  └─ cat.json          動畫說明
├─ tools/
│  ├─ make_sprites.py   產生內建小貓素材
│  ├─ make_docs.py      產生 README 圖片
│  └─ make_guide.py     產生單檔 HTML 說明（輸出到桌面）
└─ docs/images/         README 用的圖
```
