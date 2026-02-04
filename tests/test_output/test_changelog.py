"""Tests for changelog generation."""

from __future__ import annotations

from pathlib import Path

import pytest

from rgguide.output.changelog import build_changelog, write_changelog
from rgguide.scoring.trends import TrendResult


def _trend(
    improving: list[str] | None = None,
    declining: list[str] | None = None,
    stable: list[str] | None = None,
    new_rules: list[str] | None = None,
    removed_rules: list[str] | None = None,
    prev_id: str = "2026-01-15T10:00:00+00:00",
) -> TrendResult:
    return TrendResult(
        improving=improving or [],
        declining=declining or [],
        stable=stable or [],
        new_rules=new_rules or [],
        removed_rules=removed_rules or [],
        previous_run_id=prev_id,
    )


class TestBuildChangelog:
    def test_no_changes(self):
        trend = _trend(stable=["r1", "r2"])
        md = build_changelog(trend, {}, {})
        assert "No significant changes" in md
        assert "2 rules stable" in md

    def test_new_rules(self):
        trend = _trend(new_rules=["naming-005"])
        current = {"naming-005": {"description": "New naming rule", "confidence": 0.9, "category": "Naming", "source": "codebase"}}
        md = build_changelog(trend, current, {})
        assert "🆕 New Guidelines" in md
        assert "naming-005" in md
        assert "New naming rule" in md

    def test_removed_rules(self):
        trend = _trend(removed_rules=["old-001"])
        previous = {"old-001": {"description": "Old rule", "confidence": 0.7}}
        md = build_changelog(trend, {}, previous)
        assert "🗑️ Removed Guidelines" in md
        assert "old-001" in md

    def test_improving(self):
        trend = _trend(improving=["r1"])
        current = {"r1": {"description": "Rule 1", "confidence": 0.9, "category": "Test", "source": "codebase"}}
        previous = {"r1": {"description": "Rule 1", "confidence": 0.7}}
        md = build_changelog(trend, current, previous)
        assert "↑ Improved Confidence" in md
        assert "70%" in md
        assert "90%" in md

    def test_declining(self):
        trend = _trend(declining=["r2"])
        current = {"r2": {"description": "Rule 2", "confidence": 0.5, "category": "Test", "source": "codebase"}}
        previous = {"r2": {"description": "Rule 2", "confidence": 0.8}}
        md = build_changelog(trend, current, previous)
        assert "↓ Declined Confidence" in md

    def test_new_pr_themes(self):
        trend = _trend(new_rules=["pr-memory-001"])
        current = {"pr-memory-001": {"description": "Memory comments", "confidence": 0.6, "category": "PR Review", "source": "pr_review"}}
        md = build_changelog(trend, current, {})
        assert "💬 New PR Review Themes" in md

    def test_summary_section(self):
        trend = _trend(improving=["r1"], declining=["r2"], stable=["r3"], new_rules=["r4"], removed_rules=["r5"])
        current = {
            "r1": {"description": "R1", "confidence": 0.9, "category": "T", "source": "codebase"},
            "r4": {"description": "R4", "confidence": 0.8, "category": "T", "source": "codebase"},
        }
        previous = {
            "r2": {"description": "R2", "confidence": 0.8},
            "r5": {"description": "R5", "confidence": 0.6},
        }
        md = build_changelog(trend, current, previous)
        assert "**New:** 1" in md
        assert "**Removed:** 1" in md
        assert "**Improving:** 1" in md
        assert "**Declining:** 1" in md
        assert "**Stable:** 1" in md


class TestWriteChangelog:
    def test_writes_file(self, tmp_path: Path):
        trend = _trend(new_rules=["r1"])
        current = {"r1": {"description": "Rule", "confidence": 0.8, "category": "T", "source": "codebase"}}
        path = write_changelog(tmp_path, trend, current, {})
        assert path is not None
        assert path.exists()
        assert "r1" in path.read_text()

    def test_no_previous_returns_none(self, tmp_path: Path):
        trend = TrendResult()  # No previous_run_id
        path = write_changelog(tmp_path, trend, {}, {})
        assert path is None
