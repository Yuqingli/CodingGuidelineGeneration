"""Trend computation by comparing current vs previous confidence reports."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from rgguide.analyzers.base import GuidelineRule


@dataclass
class TrendResult:
    """Result of trend analysis comparing two runs."""
    improving: list[str] = field(default_factory=list)    # rule IDs with ↑
    declining: list[str] = field(default_factory=list)     # rule IDs with ↓
    stable: list[str] = field(default_factory=list)        # rule IDs with →
    new_rules: list[str] = field(default_factory=list)     # rules in current but not previous
    removed_rules: list[str] = field(default_factory=list) # rules in previous but not current
    previous_run_id: str = ""

    @property
    def summary(self) -> str:
        parts = []
        if self.improving:
            parts.append(f"{len(self.improving)} improving")
        if self.declining:
            parts.append(f"{len(self.declining)} declining")
        if self.stable:
            parts.append(f"{len(self.stable)} stable")
        if self.new_rules:
            parts.append(f"{len(self.new_rules)} new")
        if self.removed_rules:
            parts.append(f"{len(self.removed_rules)} removed")
        return ", ".join(parts) if parts else "No previous data"


# Threshold for trend detection (5% change)
TREND_THRESHOLD = 0.05


def load_previous_report(output_dir: Path) -> dict | None:
    """Load the previous confidence-report.json if it exists.
    
    Returns None if no previous report exists or it's unparseable.
    """
    report_path = output_dir / "confidence-report.json"
    if not report_path.exists():
        return None
    try:
        data = json.loads(report_path.read_text(encoding="utf-8"))
        if "rules" in data:
            return data
        return None
    except (json.JSONDecodeError, OSError):
        return None


def compute_trends(
    current_rules: list[GuidelineRule],
    previous_report: dict | None,
) -> TrendResult:
    """Compare current rules against previous report and assign trends.
    
    Mutates rules in-place to set their .trend field.
    Returns a TrendResult summary.
    """
    result = TrendResult()

    if previous_report is None:
        # No previous data — no trends to compute
        return result

    result.previous_run_id = previous_report.get("run_id", "unknown")

    # Build lookup of previous rules: id -> confidence
    prev_rules: dict[str, float] = {}
    for r in previous_report.get("rules", []):
        rule_id = r.get("id", "")
        confidence = r.get("confidence", 0.0)
        if rule_id:
            prev_rules[rule_id] = confidence

    current_ids = {r.id for r in current_rules}
    prev_ids = set(prev_rules.keys())

    # New rules (in current but not previous)
    result.new_rules = sorted(current_ids - prev_ids)

    # Removed rules (in previous but not current)
    result.removed_rules = sorted(prev_ids - current_ids)

    # Compare overlapping rules
    for rule in current_rules:
        if rule.id not in prev_rules:
            rule.trend = "🆕"  # New rule
            continue

        prev_confidence = prev_rules[rule.id]
        delta = rule.confidence - prev_confidence

        if delta > TREND_THRESHOLD:
            rule.trend = "↑"
            result.improving.append(rule.id)
        elif delta < -TREND_THRESHOLD:
            rule.trend = "↓"
            result.declining.append(rule.id)
        else:
            rule.trend = "→"
            result.stable.append(rule.id)

    return result
