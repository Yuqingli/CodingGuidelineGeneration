"""Tests for trend computation between runs."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from rgguide.analyzers.base import GuidelineRule
from rgguide.scoring.trends import compute_trends, load_previous_report, TrendResult


def _rule(rule_id: str, confidence: float, source: str = "codebase") -> GuidelineRule:
    return GuidelineRule(
        id=rule_id,
        category="Test",
        description=f"Test rule {rule_id}",
        confidence=confidence,
        sample_size=100,
        source=source,
    )


def _prev_report(rules: list[dict]) -> dict:
    return {
        "run_id": "2026-01-15T10:00:00+00:00",
        "sampling_seed": "abc123",
        "rules": rules,
    }


class TestLoadPreviousReport:
    def test_no_file(self, tmp_path: Path):
        result = load_previous_report(tmp_path)
        assert result is None

    def test_valid_report(self, tmp_path: Path):
        report = _prev_report([{"id": "naming-001", "confidence": 0.8}])
        (tmp_path / "confidence-report.json").write_text(json.dumps(report))
        result = load_previous_report(tmp_path)
        assert result is not None
        assert len(result["rules"]) == 1

    def test_corrupt_json(self, tmp_path: Path):
        (tmp_path / "confidence-report.json").write_text("{broken json")
        result = load_previous_report(tmp_path)
        assert result is None

    def test_missing_rules_key(self, tmp_path: Path):
        (tmp_path / "confidence-report.json").write_text('{"run_id": "x"}')
        result = load_previous_report(tmp_path)
        assert result is None


class TestComputeTrends:
    def test_no_previous_report(self):
        rules = [_rule("naming-001", 0.8)]
        result = compute_trends(rules, None)
        assert isinstance(result, TrendResult)
        assert not result.improving
        assert not result.declining
        assert rules[0].trend == ""  # No change

    def test_stable_rule(self):
        rules = [_rule("naming-001", 0.80)]
        prev = _prev_report([{"id": "naming-001", "confidence": 0.82}])
        result = compute_trends(rules, prev)
        assert "naming-001" in result.stable
        assert rules[0].trend == "→"

    def test_improving_rule(self):
        rules = [_rule("naming-001", 0.90)]
        prev = _prev_report([{"id": "naming-001", "confidence": 0.70}])
        result = compute_trends(rules, prev)
        assert "naming-001" in result.improving
        assert rules[0].trend == "↑"

    def test_declining_rule(self):
        rules = [_rule("naming-001", 0.60)]
        prev = _prev_report([{"id": "naming-001", "confidence": 0.80}])
        result = compute_trends(rules, prev)
        assert "naming-001" in result.declining
        assert rules[0].trend == "↓"

    def test_new_rule(self):
        rules = [_rule("naming-001", 0.80), _rule("testing-001", 0.90)]
        prev = _prev_report([{"id": "naming-001", "confidence": 0.80}])
        result = compute_trends(rules, prev)
        assert "testing-001" in result.new_rules
        assert rules[1].trend == "🆕"

    def test_removed_rule(self):
        rules = [_rule("naming-001", 0.80)]
        prev = _prev_report([
            {"id": "naming-001", "confidence": 0.80},
            {"id": "old-rule-001", "confidence": 0.60},
        ])
        result = compute_trends(rules, prev)
        assert "old-rule-001" in result.removed_rules

    def test_summary_text(self):
        rules = [
            _rule("r1", 0.90),  # improving (was 0.70)
            _rule("r2", 0.80),  # stable (was 0.78)
            _rule("r3", 0.50),  # declining (was 0.70)
        ]
        prev = _prev_report([
            {"id": "r1", "confidence": 0.70},
            {"id": "r2", "confidence": 0.78},
            {"id": "r3", "confidence": 0.70},
        ])
        result = compute_trends(rules, prev)
        summary = result.summary
        assert "improving" in summary
        assert "declining" in summary
        assert "stable" in summary
