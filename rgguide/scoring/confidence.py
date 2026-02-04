"""Confidence score computation and hotspot weighting."""

from __future__ import annotations

from rgguide.analyzers.base import GuidelineRule
from rgguide.scoring.hotspot import HotspotResult


def apply_hotspot_weighting(
    rules: list[GuidelineRule],
    hotspot_result: HotspotResult,
    evidence_file_map: dict[str, float] | None = None,
) -> list[GuidelineRule]:
    """Apply hotspot relevance scores to guideline rules.
    
    For each rule, compute hotspot_relevance as the average normalized score
    of its evidence files that appear in the hotspot list.
    """
    if not hotspot_result.top_files:
        return rules

    # Build lookup: relative path -> normalized score
    hotspot_lookup: dict[str, float] = {}
    for hf in hotspot_result.top_files:
        hotspot_lookup[str(hf.path)] = hf.normalized_score
        # Also store just the filename for partial matching
        hotspot_lookup[hf.path.name] = hf.normalized_score

    for rule in rules:
        if rule.evidence_files:
            scores = []
            for ef in rule.evidence_files:
                # Evidence files are like "filename.cpp:42 → something"
                fname = ef.split(":")[0].strip()
                if fname in hotspot_lookup:
                    scores.append(hotspot_lookup[fname])
            if scores:
                rule.hotspot_relevance = sum(scores) / len(scores)

    return rules


def sort_rules(rules: list[GuidelineRule]) -> list[GuidelineRule]:
    """Sort rules deterministically by (category, rule_id) for FR-022 idempotency."""
    return sorted(rules, key=lambda r: (r.category, r.id))


def filter_rules(rules: list[GuidelineRule], min_confidence: float, ignore_ids: list[str]) -> list[GuidelineRule]:
    """Filter rules by minimum confidence and ignore list."""
    return [
        r for r in rules
        if r.confidence >= min_confidence and r.id not in ignore_ids
    ]
