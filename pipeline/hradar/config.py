"""全局配置：路径、时区、LLM 端点与确定性常量。

业务模块只从这里取路径与环境变量，禁止在别处硬编码仓库路径或模型名。
"""

from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

# --- 路径 -------------------------------------------------------------------
REPO_DIR = Path(__file__).resolve().parents[2]
PIPELINE_DIR = REPO_DIR / "pipeline"
INDUSTRY_DIR = REPO_DIR / "industry"
PROMPTS_DIR = INDUSTRY_DIR / "prompts"
WEB_DATA_DIR = REPO_DIR / "web" / "data"
CACHE_DIR = PIPELINE_DIR / ".cache"
STATE_DIR = PIPELINE_DIR / ".state"

# --- 时区 -------------------------------------------------------------------
BEIJING = ZoneInfo("Asia/Shanghai")
UTC = timezone.utc

# --- LLM --------------------------------------------------------------------
MAX_TOKENS = 32000
LLM_CONCURRENCY = 4
LLM_TIMEOUT = 300.0
LLM_BACKOFF = (10, 30, 60)  # 秒；重试间隔，用尽即放弃该条目
NEWS_HOURS = 48

OPENCODE_KEY_ENV = "OPENCODE_API_KEY"
OPENCODE_ENDPOINT = "https://opencode.ai/zen/go/v1/chat/completions"
OPENCODE_MODEL = "deepseek-v4.1-flash"

MAGPIE_KEY_ENV = "MAGPIE_API_KEY"
MAGPIE_ENDPOINT = "http://100.75.5.101:3425/v1/chat/completions"
MAGPIE_MODEL = "opencode-go/deepseek-v4.1-flash"

PROVIDERS = {
    "opencode-go": {
        "base_url": OPENCODE_ENDPOINT,
        "model": OPENCODE_MODEL,
        "key_env": OPENCODE_KEY_ENV,
    },
    "magpie": {
        "base_url": MAGPIE_ENDPOINT,
        "model": MAGPIE_MODEL,
        "key_env": MAGPIE_KEY_ENV,
    },
}

_PROVIDER_ALIASES = {
    "opencode": "opencode-go",
    "opencode-go": "opencode-go",
    "opencode_go": "opencode-go",
    "magpie": "magpie",
    "magpie-gateway": "magpie",
}


def _chat_endpoint(base: str) -> str:
    """把 base（可能是 .../v1 或完整端点）规范成 chat/completions 端点。"""
    base = (base or "").strip().rstrip("/")
    if not base:
        return ""
    if base.endswith("/chat/completions"):
        return base
    return base + "/chat/completions"


def resolve_llm_target() -> dict:
    """解析本轮要用的 LLM 端点。

    优先直连 OpenCode Go（OPENCODE_API_KEY），缺 key 回退 Magpie 网关
    （MAGPIE_API_KEY）。可用 HR_LLM_PROVIDER / HR_LLM_BASE / HR_MODEL 覆盖。
    """
    override = (os.environ.get("HR_LLM_PROVIDER") or "").strip().lower()
    provider = _PROVIDER_ALIASES.get(override)
    if provider is None:
        if os.environ.get(OPENCODE_KEY_ENV):
            provider = "opencode-go"
        elif os.environ.get(MAGPIE_KEY_ENV):
            provider = "magpie"
        else:
            provider = "opencode-go"

    spec = PROVIDERS[provider]
    api_key = (os.environ.get(spec["key_env"]) or "").strip()
    base = _chat_endpoint(os.environ.get("HR_LLM_BASE") or spec["base_url"])
    model = (os.environ.get("HR_MODEL") or spec["model"]).strip()

    return {
        "provider": provider,
        "base_url": base,
        "url": base,
        "model": model,
        "api_key": api_key,
        "configured": bool(api_key and base and model),
        "key_env": spec["key_env"],
        "api_key_env": spec["key_env"],
        "max_tokens": MAX_TOKENS,
        "timeout": LLM_TIMEOUT,
    }


def utc_now() -> datetime:
    """当前 UTC 时间（带时区）。"""
    return datetime.now(tz=UTC)


def utc_now_iso() -> str:
    """当前 UTC 时间的 ISO 字符串，精确到秒，形如 2026-11-26T00:05:00Z。"""
    return utc_now().strftime("%Y-%m-%dT%H:%M:%SZ")


def edition_date_today(now: datetime | None = None) -> str:
    """北京时间的版次日期（YYYY-MM-DD）。naive 时间按 UTC 解释。"""
    if now is None:
        moment = datetime.now(tz=BEIJING)
    elif now.tzinfo is None:
        moment = now.replace(tzinfo=UTC)
    else:
        moment = now
    return moment.astimezone(BEIJING).strftime("%Y-%m-%d")


def ensure_dirs() -> None:
    """确保缓存与状态目录存在。"""
    for path in (CACHE_DIR, STATE_DIR):
        path.mkdir(parents=True, exist_ok=True)
