"""校验闸门入口：先确定性修复，再跑规则表。"""

from __future__ import annotations

import copy

from .normalizers import normalize_edition
from .rules import run_rules


def validate_and_repair(
    edition: dict,
    raw_evidence_pool: list[dict] | None = None,
    taxonomy: dict | None = None,
) -> tuple[dict, list[dict]]:
    """返回 ``(cleaned_edition, issues)``，不修改调用方传入的对象。

    顺序固定为 normalizers -> rules：能确定性修复的先修复，无法修复或违反
    契约/溯源要求的问题以 issue 形式返回给流水线决定是否降级或阻断。
    """
    cleaned = copy.deepcopy(edition)
    if not isinstance(cleaned, dict):
        return cleaned, [{
            "rule": "schema_required", "scope": "edition", "severity": "error",
            "path": "$", "message": "版次必须是 JSON 对象",
        }]
    cleaned = normalize_edition(cleaned, taxonomy)
    issues = run_rules(cleaned, raw_evidence_pool=raw_evidence_pool, taxonomy=taxonomy)
    return cleaned, issues


def validate_catalog(catalog: dict) -> list[dict]:
    """校验 catalog.json；catalog 是人工/底库维护的慢变量，不做自动改写。"""
    from .schema import validate_catalog_contract

    return [
        {"rule": "schema_required", "scope": "catalog", "severity": err.get("severity", "error"),
         "path": err["path"], "message": err["message"]}
        for err in validate_catalog_contract(catalog)
    ]
