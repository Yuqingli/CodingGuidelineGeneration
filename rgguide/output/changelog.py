"""Changelog generation by diffing current vs previous confidence reports."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from rgguide.scoring.trends import TrendResult


def build_changelog(
    trend_result: TrendResult,
    current_rules: dict[str, dict],
    previous_rules: dict[str, dict],
) -> str:
    """Build changelog.md content from trend analysis.

    Args:
        trend_result: Computed trends from trends.py
        current_rules: {rule_id: {description, confidence, category, source}} for current run
        previous_rules: {rule_id: {description, confidence, category, source}} for previous run
    """
    lines = [
        "# Changelog",
        "",
        f"*Generated on {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}*",
        "",
        f"*Compared to previous run: {trend_result.previous_run_id[:19] if trend_result.previous_run_id else 'unknown'}*",
        "",
        "---",
        "",
    ]

    has_changes = (
        trend_result.new_rules
        or trend_result.removed_rules
        or trend_result.improving
        or trend_result.declining
    )

    if not has_changes:
        lines.append("No significant changes since last run.")
        lines.append("")
        lines.append(f"- **{len(trend_result.stable)} rules stable** (confidence within ±5%)")
        return "\n".join(lines)

    # New Guidelines
    if trend_result.new_rules:
        lines.append("## 🆕 New Guidelines")
        lines.append("")
        for rule_id in sorted(trend_result.new_rules):
            info = current_rules.get(rule_id, {})
            desc = info.get("description", rule_id)
            conf = info.get("confidence", 0)
            cat = info.get("category", "")
            source = info.get("source", "codebase")
            lines.append(f"- **{rule_id}**: {desc}")
            lines.append(f"  - Category: {cat} | Confidence: {conf:.0%} | Source: {source}")
        lines.append("")

    # Removed Guidelines
    if trend_result.removed_rules:
        lines.append("## 🗑️ Removed Guidelines")
        lines.append("")
        for rule_id in sorted(trend_result.removed_rules):
            info = previous_rules.get(rule_id, {})
            desc = info.get("description", rule_id)
            conf = info.get("confidence", 0)
            lines.append(f"- **{rule_id}**: {desc}")
            lines.append(f"  - Previous confidence: {conf:.0%}")
        lines.append("")

    # Changed Confidence (improving)
    if trend_result.improving:
        lines.append("## ↑ Improved Confidence")
        lines.append("")
        for rule_id in sorted(trend_result.improving):
            cur = current_rules.get(rule_id, {})
            prev = previous_rules.get(rule_id, {})
            cur_conf = cur.get("confidence", 0)
            prev_conf = prev.get("confidence", 0)
            delta = cur_conf - prev_conf
            lines.append(f"- **{rule_id}**: {prev_conf:.0%} → {cur_conf:.0%} (+{delta:.0%})")
        lines.append("")

    # Changed Confidence (declining)
    if trend_result.declining:
        lines.append("## ↓ Declined Confidence")
        lines.append("")
        for rule_id in sorted(trend_result.declining):
            cur = current_rules.get(rule_id, {})
            prev = previous_rules.get(rule_id, {})
            cur_conf = cur.get("confidence", 0)
            prev_conf = prev.get("confidence", 0)
            delta = cur_conf - prev_conf
            lines.append(f"- **{rule_id}**: {prev_conf:.0%} → {cur_conf:.0%} ({delta:.0%})")
        lines.append("")

    # PR Review Themes (new PR-sourced rules)
    pr_new = [r for r in trend_result.new_rules if r.startswith("pr-")]
    if pr_new:
        lines.append("## 💬 New PR Review Themes")
        lines.append("")
        for rule_id in sorted(pr_new):
            info = current_rules.get(rule_id, {})
            desc = info.get("description", rule_id)
            lines.append(f"- **{rule_id}**: {desc}")
        lines.append("")

    # Summary
    lines.extend([
        "## Summary",
        "",
        f"- **New:** {len(trend_result.new_rules)}",
        f"- **Removed:** {len(trend_result.removed_rules)}",
        f"- **Improving:** {len(trend_result.improving)}",
        f"- **Declining:** {len(trend_result.declining)}",
        f"- **Stable:** {len(trend_result.stable)}",
    ])

    return "\n".join(lines)


def write_changelog(
    output_dir: Path,
    trend_result: TrendResult,
    current_rules: dict[str, dict],
    previous_rules: dict[str, dict],
) -> Path | None:
    """Write changelog.md if there's a previous run to compare against.

    Returns the path if written, None if no previous data.
    """
    if not trend_result.previous_run_id:
        return None

    content = build_changelog(trend_result, current_rules, previous_rules)
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / "changelog.md"
    path.write_text(content, encoding="utf-8")
    return path
