"""hotel-radar 数据契约校验与防幻觉闸门。"""

from .gate import validate_and_repair, validate_catalog
from .normalizers import compute_metrics, normalize_edition, scrub_banlist
from .rules import RULES, Rule, run_rules

__all__ = [
    "RULES",
    "Rule",
    "compute_metrics",
    "normalize_edition",
    "run_rules",
    "scrub_banlist",
    "validate_and_repair",
    "validate_catalog",
]
