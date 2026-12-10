"""資料來源：
1. QuotaClient  — 官方用量 API（5 小時／每週百分比），只讀 ~/.claude/.credentials.json 的 token，
                  不刷新、不改寫憑證；token 過期就回報 expired，等 Claude Code 自己更新。
2. LocalUsage   — 掃本機 ~/.claude/projects/**/*.jsonl，增量累計「今天」的 tokens、費用、訊息數。
                  去重與訊息判定規則參照 growthjack.claude-code-usage 擴充套件。
"""
import datetime as dt
import json
import os
import re
import ssl
import time
import urllib.error
import urllib.request

import pricing

CLAUDE_DIR = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")
USAGE_URL = "https://api.anthropic.com/api/oauth/usage"


def _ssl_context():
    # 有些防毒軟體會用自簽根憑證重簽 HTTPS，該憑證可能不符合 Python 3.13+ 的 X509_STRICT 檢查；
    # 仍使用 Windows 憑證存放區驗證，只關掉 strict 旗標。
    ctx = ssl.create_default_context()
    ctx.verify_flags &= ~ssl.VERIFY_X509_STRICT
    return ctx


def _parse_time(s):
    if not s:
        return None
    try:
        return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone()
    except ValueError:
        return None


class QuotaClient:
    def __init__(self):
        self.ctx = _ssl_context()

    def fetch(self):
        """回傳 dict：status = ok / expired / no_credentials / error。"""
        path = os.path.join(CLAUDE_DIR, ".credentials.json")
        try:
            with open(path, encoding="utf-8") as f:
                oauth = json.load(f).get("claudeAiOauth") or {}
        except (OSError, ValueError):
            return {"status": "no_credentials"}
        token = oauth.get("accessToken")
        if not token:
            return {"status": "no_credentials"}
        if oauth.get("expiresAt") and oauth["expiresAt"] / 1000 < time.time():
            return {"status": "expired"}
        req = urllib.request.Request(USAGE_URL, headers={
            "Authorization": f"Bearer {token}",
            "anthropic-beta": "oauth-2025-04-20",
            "Content-Type": "application/json",
            "User-Agent": "claude-usage-pet/1.0",
        })
        try:
            with urllib.request.urlopen(req, context=self.ctx, timeout=20) as r:
                data = json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 401:
                return {"status": "expired"}
            return {"status": "error", "message": f"HTTP {e.code}", "retry_after": e.headers.get("Retry-After")}
        except Exception as e:  # 網路斷線、逾時等
            return {"status": "error", "message": type(e).__name__}

        def window(key):
            w = data.get(key) or {}
            if w.get("utilization") is None:
                return None
            return {
                "pct": float(w.get("utilization_precise", w["utilization"])),
                "resets_at": _parse_time(w.get("resets_at")),
                "locked": w.get("locked_reason"),
            }

        scoped = []
        for lim in data.get("limits") or []:
            if lim.get("kind") == "weekly_scoped" and lim.get("percent"):
                name = (((lim.get("scope") or {}).get("model") or {}).get("display_name")) or "scoped"
                scoped.append((name, float(lim.get("percent_precise", lim["percent"]))))
        return {
            "status": "ok",
            "five_hour": window("five_hour"),
            "seven_day": window("seven_day"),
            "scoped": scoped,
            "fetched_at": dt.datetime.now().astimezone(),
        }


_SYNTHETIC = [
    re.compile(r"^\[Request interrupted", re.I),
    re.compile(r"^This session is being continued from a previous conversation", re.I),
    re.compile(r"<system-reminder(?:\s|>)", re.I),
    re.compile(r"<command-(?:name|message)>", re.I),
    re.compile(r"<local-command-(?:stdout|caveat)>", re.I),
]


def _user_text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(b.get("text", "") for b in content
                       if isinstance(b, dict) and b.get("type") == "text" and isinstance(b.get("text"), str))
    return ""


class LocalUsage:
    def __init__(self):
        self.root = os.path.join(CLAUDE_DIR, "projects")
        self._reset(dt.date.today())

    def _reset(self, day):
        self.day = day
        self.offsets = {}    # path -> 已讀到的 byte offset
        self.records = {}    # 去重 key -> (model, in, out, cw_total, cw1h, cw5m, cr)
        self.prompts = set()  # 使用者訊息 uuid
        self.last_activity = None

    def _iter_files(self, since):
        stack = [self.root]
        while stack:
            d = stack.pop()
            try:
                with os.scandir(d) as it:
                    for e in it:
                        if e.is_dir(follow_symlinks=False):
                            stack.append(e.path)
                        elif e.name.endswith(".jsonl"):
                            st = e.stat()
                            if st.st_mtime >= since:
                                yield e.path, st
            except OSError:
                continue

    def refresh(self):
        today = dt.date.today()
        if today != self.day:
            self._reset(today)
        midnight = dt.datetime.combine(today, dt.time()).timestamp()
        for path, st in self._iter_files(midnight):
            if self.last_activity is None or st.st_mtime > self.last_activity:
                self.last_activity = st.st_mtime
            off = self.offsets.get(path, 0)
            if st.st_size < off:  # 檔案被截短：重讀（有去重，不會重複累加）
                off = 0
            if st.st_size == off:
                continue
            try:
                with open(path, "rb") as f:
                    f.seek(off)
                    chunk = f.read()
            except OSError:
                continue
            end = chunk.rfind(b"\n")
            if end < 0:
                continue
            self.offsets[path] = off + end + 1
            is_sub = re.search(r"[\\/]subagents[\\/]", path) is not None
            for line in chunk[:end].split(b"\n"):
                if line.strip():
                    self._line(line, path, is_sub)
        return self.summary()

    def _line(self, line, path, is_sub):
        try:
            o = json.loads(line)
        except ValueError:
            return
        ts = _parse_time(o.get("timestamp"))
        if not ts or ts.date() != self.day:
            return
        msg = o.get("message") if isinstance(o.get("message"), dict) else None
        if o.get("type") == "assistant" and msg and isinstance(msg.get("usage"), dict):
            model = msg.get("model")
            if not model or model == "<synthetic>":
                return
            u = msg["usage"]
            split = u.get("cache_creation") if isinstance(u.get("cache_creation"), dict) else {}
            rec = (
                model,
                u.get("input_tokens") or 0,
                u.get("output_tokens") or 0,
                u.get("cache_creation_input_tokens") or 0,
                split.get("ephemeral_1h_input_tokens") or 0,
                split.get("ephemeral_5m_input_tokens"),
                u.get("cache_read_input_tokens") or 0,
            )
            if msg.get("id"):
                key = f"m:{msg['id']}:{o.get('requestId') or ''}"
            else:
                key = f"l:{path}:{o.get('uuid')}"
            old = self.records.get(key)
            if old is None or (rec[2], sum(rec[1:5]) + rec[6]) >= (old[2], sum(old[1:5]) + old[6]):
                self.records[key] = rec
        elif (not is_sub and msg and msg.get("role") == "user" and not o.get("isMeta")
              and not o.get("isSidechain")):
            text = _user_text(msg.get("content")).strip()
            if text and not any(p.search(text) for p in _SYNTHETIC):
                self.prompts.add(o.get("uuid") or f"{path}:{o.get('timestamp')}")

    def summary(self):
        tot = {"cost": 0.0, "input": 0, "output": 0, "cache_write": 0, "cache_read": 0, "models": {}}
        for model, i, out, cw, cw1h, cw5m, cr in self.records.values():
            c = pricing.cost(model, i, out, cw, cw1h, cw5m, cr)
            tot["cost"] += c
            tot["input"] += i
            tot["output"] += out
            tot["cache_write"] += max(cw, cw1h + (cw5m or 0))
            tot["cache_read"] += cr
            tot["models"][model] = tot["models"].get(model, 0.0) + c
        tot["messages"] = len(self.prompts)
        tot["last_activity"] = self.last_activity
        return tot


if __name__ == "__main__":
    # 直接執行 = 印出目前數據，方便對照 VS Code 狀態列
    s = LocalUsage().refresh()
    s.pop("last_activity")
    print(json.dumps(s, indent=2, ensure_ascii=False))
    q = QuotaClient().fetch()
    print({k: (str(v) if k != "status" else v) for k, v in q.items()})
