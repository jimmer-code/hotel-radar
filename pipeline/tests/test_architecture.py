from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HRADAR = ROOT / "pipeline" / "hradar"
WEB = ROOT / "web"


def test_hradar_modules_respect_soft_line_count_guardrail() -> None:
    modules = sorted(path for path in HRADAR.rglob("*.py") if "__pycache__" not in path.parts)
    assert modules, "pipeline/hradar 下应有 Python 模块"
    too_long = {str(path.relative_to(ROOT)): sum(1 for _ in path.open(encoding="utf-8")) for path in modules}
    too_long = {name: count for name, count in too_long.items() if count >= 450}
    assert too_long == {}, f"模块超过 450 行软上限：{too_long}"


def test_worker3_validation_and_edition_modules_stay_under_400_lines() -> None:
    owned = [
        HRADAR / "validation" / "__init__.py",
        HRADAR / "validation" / "schema.py",
        HRADAR / "validation" / "normalizers.py",
        HRADAR / "validation" / "rules.py",
        HRADAR / "validation" / "gate.py",
        HRADAR / "edition.py",
    ]
    counts = {str(path.relative_to(ROOT)): sum(1 for _ in path.open(encoding="utf-8")) for path in owned}
    too_long = {name: count for name, count in counts.items() if count >= 400}
    assert too_long == {}, f"Worker 3 模块超过 400 行要求：{too_long}"


def test_web_index_has_no_external_cdn_or_google_fonts() -> None:
    index = WEB / "index.html"
    if not index.exists():
        return
    html = index.read_text(encoding="utf-8")
    external_assets = re.findall(r"(?:src|href)=[\"'](https?://[^\"']+)[\"']", html, flags=re.I)
    forbidden = [
        url for url in external_assets
        if not url.startswith("https://analytics.kangupiao.cn/")  # 项目明确允许的自建 Umami 统计
    ]
    assert forbidden == [], f"index.html 引用外部静态资源 / CDN / Google Fonts：{forbidden}"


def test_all_web_data_json_files_are_valid_json() -> None:
    files = (
        sorted((WEB / "data").glob("*.json"))
        + sorted((WEB / "data" / "editions").glob("*.json"))
        + sorted((WEB / "data" / "monthly").glob("*.json"))
    )
    assert files, "web/data 下应有 JSON 数据文件"
    invalid: dict[str, str] = {}
    for path in files:
        try:
            json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            invalid[str(path.relative_to(ROOT))] = str(exc)
    assert invalid == {}, f"存在无效 JSON：{invalid}"
