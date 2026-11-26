"""OpenAI 兼容 LLM 客户端：直连 OpenCode Go、Magpie 回退、prompt 版本化磁盘缓存、离线回退。

缓存键包含 prompt 版本哈希（`prompt_version`），prompt 一改缓存即失效，
避免"改了提示词却复用旧结果"这种最难排查的问题。
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Callable, Sequence

from . import config

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
)
DEFAULT_MODEL = "deepseek-v4.1-flash"
DEFAULT_BASE_URL = "https://opencode.ai/zen/go/v1/chat/completions"


class LLMError(RuntimeError):
    """一次调用在重试与回退后仍然失败。"""


def text_hash(text: str, size: int = 12) -> str:
    """prompt 版本哈希（默认 12 位十六进制）。"""
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()[:size]


def prompt_key(model: str, system: str, user: str, prompt_version: str = "") -> str:
    """缓存键 = 模型 + system + user + prompt 版本。"""
    raw = "\x00".join([model, system, user, prompt_version]).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:40]


def _is_private_host(url: str) -> bool:
    """host 是本机或私网/Tailscale（localhost、127.*、10.*、100.*、192.168.*、172.16-31.*）。"""
    host = (urllib.parse.urlparse(str(url)).hostname or "").lower().strip("[]")
    if host == "localhost" or host == "::1" or host.endswith(".localhost"):
        return True
    parts = host.split(".")
    if len(parts) != 4:
        return False
    try:
        a, b = int(parts[0]), int(parts[1])
    except ValueError:
        return False
    return a in (10, 100, 127) or (a == 192 and b == 168) or (a == 172 and 16 <= b <= 31)


def prune_cache_dir(path: str | Path, max_age_days: float = 7.0) -> int:
    """删掉缓存目录里 mtime 超过 max_age_days 的文件，返回删除数；异常静默返回 0。"""
    try:
        directory = Path(path)
        if not directory.is_dir():
            return 0
        cutoff = time.time() - float(max_age_days) * 86400
        removed = 0
        for entry in directory.rglob("*"):
            try:
                if entry.is_file() and entry.stat().st_mtime < cutoff:
                    entry.unlink()
                    removed += 1
            except OSError:
                continue
        return removed
    except OSError:
        return 0


def _strip_json(text: str) -> dict:
    """模型偶尔加 ``` 或前后废话；截取第一个 { 到最后一个 }，顶层是数组则包一层。"""
    body = (text or "").strip()
    if not body:
        raise ValueError("empty content")
    body = re.sub(r"^```(?:json)?\s*|\s*```$", "", body).strip()
    start, end = body.find("{"), body.rfind("}")
    if start >= 0 and end > start:
        data = json.loads(body[start : end + 1])
    else:
        arr_start, arr_end = body.find("["), body.rfind("]")
        if arr_start < 0 or arr_end <= arr_start:
            raise ValueError("no JSON object in content")
        data = json.loads(body[arr_start : arr_end + 1])
        if isinstance(data, list):
            data = {"items": data}
    if not isinstance(data, dict):
        raise ValueError("JSON root is not an object")
    return data


def _log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


class LLMClient:
    """线程安全的 LLM 客户端；并发由内部信号量控制。"""

    def __init__(
        self,
        model: str | None = None,
        base_url: str | None = None,
        api_key: str | None = None,
        cache_dir: str | Path | None = None,
        concurrency: int | None = None,
        max_tokens: int | None = None,
        timeout: float | None = None,
        backoff: Sequence[int] | None = None,
        temperature: float = 0.3,
        cache: bool = True,
        provider: str | None = None,
        dry_run: bool = False,
    ):
        target = None
        if api_key is None or base_url is None:
            try:
                target = config.resolve_llm_target()
            except (SystemExit, Exception):  # 缺 key 时配置层可能直接退出
                target = None
        target = target or {}
        self.model = model or target.get("model") or getattr(config, "OPENCODE_MODEL", DEFAULT_MODEL)
        self.base_url = base_url or target.get("base_url") or getattr(
            config, "OPENCODE_ENDPOINT", DEFAULT_BASE_URL
        )
        if api_key is not None:
            self.api_key = api_key
        elif target.get("api_key"):
            self.api_key = str(target["api_key"]).strip()
        elif target.get("key_env") or target.get("api_key_env"):
            self.api_key = os.environ.get(str(target.get("key_env") or target.get("api_key_env")), "").strip()
        else:
            self.api_key = (
                os.environ.get("OPENCODE_API_KEY") or os.environ.get("MAGPIE_API_KEY") or ""
            ).strip()
        self.provider = provider or target.get("provider") or self._infer_provider(self.base_url)
        self._session_id = f"hradar-{os.getpid()}-{int(time.time())}"
        self.cache_dir = Path(cache_dir or getattr(config, "CACHE_DIR", "cache"))
        self.concurrency = max(1, int(concurrency or getattr(config, "LLM_CONCURRENCY", 2)))
        self.max_tokens = max(32000, int(max_tokens or target.get("max_tokens") or getattr(config, "MAX_TOKENS", 32000)))
        self.timeout = float(timeout or target.get("timeout") or getattr(config, "LLM_TIMEOUT", 180.0))
        self.backoff = tuple(backoff or getattr(config, "LLM_BACKOFF", (5, 20, 60)))
        self.temperature = temperature
        self.use_cache = bool(cache)
        self.dry_run = bool(dry_run)
        self.offline = self.dry_run or not self.api_key
        self._sem = threading.BoundedSemaphore(self.concurrency)
        self.stats = {"calls": 0, "cache_hits": 0, "retries": 0, "failures": 0, "offline": 0}
        self._failover = self._build_failover()
        if self.use_cache:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
        if self.offline:
            _log("  [llm] 无可用 API key 或 dry_run：进入确定性离线回退模式")

    # ---------- 目标与路由 ----------
    def _infer_provider(self, base_url: str) -> str:
        host = (urllib.parse.urlparse(base_url).hostname or "").lower()
        if "opencode" in host:
            return "opencode"
        return "custom"

    def _is_opencode(self, base_url: str | None = None) -> bool:
        host = (urllib.parse.urlparse(base_url or self.base_url).hostname or "").lower()
        return self.provider == "opencode" or "opencode" in host

    def _build_failover(self) -> dict | None:
        """OpenCode 鉴权失败时回退 Magpie；URL 只从 config/env 读取，绝不臆造。"""
        if not self._is_opencode():
            return None
        key = (os.environ.get("MAGPIE_API_KEY") or "").strip()
        url = (
            getattr(config, "MAGPIE_ENDPOINT", None)
            or getattr(config, "MAGPIE_BASE_URL", None)
            or os.environ.get("MAGPIE_BASE_URL", "")
        )
        if not (key and url):
            return None
        return {
            "base_url": url,
            "api_key": key,
            "model": getattr(config, "MAGPIE_MODEL", None) or os.environ.get("MAGPIE_MODEL") or self.model,
            "label": "magpie",
        }

    def _targets(self) -> list[dict]:
        targets = [
            {
                "base_url": self.base_url,
                "api_key": self.api_key,
                "model": self.model,
                "label": self.provider,
            }
        ]
        if self._failover:
            targets.append(dict(self._failover))
        return targets

    # ---------- 缓存 ----------
    def _cache_path(self, key: str) -> Path:
        return self.cache_dir / f"{key}.json"

    def _read_cache(self, key: str) -> dict | None:
        if not self.use_cache:
            return None
        path = self._cache_path(key)
        if not path.exists():
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else None
        except (OSError, ValueError):
            return None

    def _write_cache(self, key: str, data: dict) -> None:
        if not self.use_cache:
            return
        path = self._cache_path(key)
        tmp = path.with_suffix(f".{threading.get_ident()}.tmp")
        try:
            tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            tmp.replace(path)
        except OSError as exc:  # 缓存写失败不影响主流程
            _log(f"  [llm] 缓存写入失败 {exc}")
            tmp.unlink(missing_ok=True)

    # ---------- 单次调用 ----------
    def _post(self, target: dict, system: str, user: str) -> str:
        body = json.dumps(
            {
                "model": target["model"],
                "temperature": self.temperature,
                "max_tokens": self.max_tokens,
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
            }
        ).encode("utf-8")
        headers = {
            "Authorization": f"Bearer {target['api_key']}",
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,  # OpenCode Go 无 UA 会 403
        }
        if self._is_opencode(target["base_url"]):
            headers["x-opencode-session"] = self._session_id  # 缺了会 400 MissingSessionID
        opener = (
            urllib.request.build_opener(urllib.request.ProxyHandler({}))
            if _is_private_host(target["base_url"])
            else urllib.request.build_opener()
        )
        req = urllib.request.Request(target["base_url"], body, headers)
        with self._sem:
            raw = opener.open(req, timeout=self.timeout).read()
        payload = json.loads(raw)
        return (payload.get("choices") or [{}])[0].get("message", {}).get("content") or ""

    def _call_with_retries(self, target: dict, system: str, user: str, tag: str) -> dict:
        last = "unknown"
        for attempt in range(len(self.backoff) + 1):
            try:
                self.stats["calls"] += 1
                content = self._post(target, system, user)
                data = _strip_json(content)
                _log(f"  [llm] {tag} 完成（{len(content)} 字符）")
                return data
            except urllib.error.HTTPError as exc:
                last = f"HTTP {exc.code}"
                if exc.code in (401, 403, 404):
                    raise LLMError(f"{tag}: {last}")  # 鉴权/路由问题，交给上层切换目标
                if exc.code != 429 and exc.code < 500:
                    raise LLMError(f"{tag}: {last}")
            except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as exc:
                last = f"{type(exc).__name__}: {exc}"
            except (ValueError, json.JSONDecodeError) as exc:
                last = f"内容不可用: {exc}"
            except LLMError:
                raise
            except Exception as exc:  # 未知错误也只重试有限次
                last = f"{type(exc).__name__}: {exc}"

            self.stats["retries"] += 1
            if attempt >= len(self.backoff):
                break
            wait = self.backoff[attempt]
            _log(f"  [llm] {tag} 第 {attempt + 1} 次失败（{last}），{wait}s 后重试")
            time.sleep(wait)
        raise LLMError(f"{tag}: {last}")

    def chat_json(
        self,
        system: str,
        user: str,
        tag: str = "",
        prompt_version: str = "",
        fallback: Callable[[], dict] | None = None,
    ) -> dict:
        """返回解析后的 JSON 对象；离线且提供 fallback 时走确定性回退。失败抛 LLMError。"""
        tag = tag or prompt_key(self.model, system, user, prompt_version)[:8]
        key = prompt_key(self.model, system, user, prompt_version)
        cached = self._read_cache(key)
        if cached is not None:
            self.stats["cache_hits"] += 1
            _log(f"  [llm] {tag} 缓存命中")
            return cached

        if self.offline:
            self.stats["offline"] += 1
            if fallback is None:
                raise LLMError(f"{tag}: 离线模式且未提供 fallback")
            _log(f"  [llm] {tag} 离线回退")
            return fallback()

        errors: list[str] = []
        targets = self._targets()
        for idx, target in enumerate(targets):
            try:
                data = self._call_with_retries(target, system, user, tag)
                self._write_cache(key, data)
                return data
            except LLMError as exc:
                errors.append(str(exc))
                if idx + 1 < len(targets):
                    _log(f"  [llm] {tag} {target['label']} 不可用，切换到 {targets[idx + 1]['label']}")
                    continue
                break
        self.stats["failures"] += 1
        raise LLMError("; ".join(errors) or f"{tag}: unknown error")
