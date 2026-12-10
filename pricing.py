"""模型單價（USD / token）。

照抄 VS Code 擴充套件 growthjack.claude-code-usage 2.5.2 的 out/pricing.js
（它標註的查核來源：https://platform.claude.com/docs/en/about-claude/pricing），
讓兩邊算出的「今日費用」一致。官方調價時要同步更新這裡。

cw5m = 5 分鐘快取寫入，cw1h = 1 小時快取寫入，cr = 快取讀取。
"""
import re

M = 1_000_000


def _p(inp, out, cw5m, cw1h, cr):
    return {"in": inp / M, "out": out / M, "cw5m": cw5m / M, "cw1h": cw1h / M, "cr": cr / M}


FABLE_5_1 = _p(10, 50, 12.5, 20, 0.25)
FABLE_5 = _p(10, 50, 12.5, 20, 1)
OPUS_CURRENT = _p(5, 25, 6.25, 10, 0.5)
OPUS_55 = _p(4, 20, 5, 8, 0.2)
OPUS_LEGACY = _p(15, 75, 18.75, 30, 1.5)
SONNET = _p(3, 15, 3.75, 6, 0.3)
SONNET_55 = _p(2, 10, 2.5, 4, 0.2)
HAIKU_45 = _p(1, 5, 1.25, 2, 0.1)
HAIKU_35 = _p(0.8, 4, 1.0, 1.6, 0.08)

EXACT = {
    "claude-fable-5-1": FABLE_5_1, "claude-mythos-5-1": FABLE_5_1,
    "claude-fable-5": FABLE_5, "claude-mythos-5": FABLE_5,
    "claude-opus-5": OPUS_CURRENT, "claude-opus-5-5": OPUS_55,
    "claude-opus-4-8": OPUS_CURRENT, "claude-opus-4-7": OPUS_CURRENT,
    "claude-opus-4-6": OPUS_CURRENT, "claude-opus-4-5": OPUS_CURRENT,
    "claude-opus-4-5-20251101": OPUS_CURRENT,
    "claude-opus-4-1": OPUS_LEGACY, "claude-opus-4-1-20250805": OPUS_LEGACY,
    "claude-opus-4-20250514": OPUS_LEGACY,
    "claude-sonnet-5": SONNET, "claude-sonnet-5-5": SONNET_55,
    "claude-sonnet-4-6": SONNET, "claude-sonnet-4-5": SONNET,
    "claude-sonnet-4-5-20250929": SONNET, "claude-sonnet-4-20250514": SONNET,
    "claude-3-5-sonnet-20241022": SONNET,
    "claude-haiku-4-5": HAIKU_45, "claude-haiku-4-5-20251001": HAIKU_45,
    "claude-3-5-haiku-20241022": HAIKU_35,
}


def pricing_for(model):
    """回傳單價；未知模型依家族推斷（與擴充套件相同），完全不認得就用 Sonnet。"""
    if not model:
        return None
    name = re.sub(r"\[[^\]]*\]\s*$", "", model)
    for v in (name, f"claude-{name}"):
        if v in EXACT:
            return EXACT[v]
    n = name.lower()
    if "fable" in n or "mythos" in n:
        return FABLE_5_1 if re.search(r"\b(?:fable|mythos)[._ -]+5[._ -]+1(?:\b|[._ -])", n) else FABLE_5
    if "haiku" in n:
        return HAIKU_35 if ("haiku-3" in n or "-3-5-haiku" in n or "-3-haiku" in n) else HAIKU_45
    if "opus" in n:
        return OPUS_55 if re.search(r"\bopus[._ -]+5[._ -]+5(?:\b|[._ -])", n) else OPUS_CURRENT
    if "sonnet" in n:
        return SONNET_55 if re.search(r"\bsonnet[._ -]+5[._ -]+5(?:\b|[._ -])", n) else SONNET
    return SONNET


def cost(model, inp, out, cw_total, cw1h, cw5m_explicit, cr):
    p = pricing_for(model)
    if not p:
        return 0.0
    # 快取寫入：有 1h/5m 拆分就各算各的，否則全部當 5 分鐘（同擴充套件 cacheCreationCost）
    total = max(cw_total, cw1h + (cw5m_explicit or 0))
    cw5m = cw5m_explicit if cw5m_explicit is not None else max(0, total - cw1h)
    return inp * p["in"] + out * p["out"] + cw5m * p["cw5m"] + cw1h * p["cw1h"] + cr * p["cr"]
