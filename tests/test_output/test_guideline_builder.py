"""Tests for guideline builder and hotspot cross-references."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from rgguide.analyzers.base import GuidelineRule
from rgguide.output.guideline_builder import (
    build_guidelines_markdown,
    build_hotspot_crossref,
    build_hotspot_report,
    build_confidence_report,
    write_outputs,
)
from rgguide.scoring.hotspot import HotspotFile, HotspotResult
from rgguide.scoring.trends import TrendResult


def _rule(
    rule_id: str = "naming-001",
    category: str = "Naming",
    confidence: float = 0.85,
    hotspot_relevance: float = 0.0,
    trend: str = "",
    evidence: list[str] | None = None,
    source: str = "codebase",
) -> GuidelineRule:
    return GuidelineRule(
        id=rule_id,
        category=category,
        description=f"Test rule {rule_id}",
        confidence=confidence,
        sample_size=100,
        evidence_files=evidence or [],
        source=source,
        hotspot_relevance=hotspot_relevance,
        trend=trend,
    )


def _hotspot_result(files: list[tuple[str, int, float]] | None = None) -> HotspotResult:
    """Create a HotspotResult from (path, changes, score) tuples."""
    hf = []
    if files:
        for path, changes, score in files:
            hf.append(HotspotFile(path=Path(path), change_count=changes, normalized_score=score))
    return HotspotResult(
        top_files=hf,
        total_changes=sum(f[1] for f in (files or [])),
        max_changes=max((f[1] for f in (files or [])), default=0),
    )


class TestBuildGuidelinesMarkdown:
    def test_basic_output(self):
        rules = [_rule()]
        md = build_guidelines_markdown(rules)
        assert "# RgManager C++ Coding Guidelines" in md
        assert "## Naming" in md
        assert "naming-001" in md
        assert "85%" in md

    def test_hotspot_badge(self):
        rules = [_rule(hotspot_relevance=0.8)]
        md = build_guidelines_markdown(rules)
        assert "🔥" in md

    def test_no_hotspot_badge_below_threshold(self):
        rules = [_rule(hotspot_relevance=0.5)]
        md = build_guidelines_markdown(rules)
        # The summary always contains 🔥 in "Hotspot-relevant (🔥)", 
        # but the rule heading should NOT have 🔥
        rule_line = [l for l in md.splitlines() if "naming-001" in l][0]
        assert "🔥" not in rule_line

    def test_trend_indicators(self):
        rules = [_rule(trend="↑")]
        md = build_guidelines_markdown(rules)
        assert "↑" in md

    def test_trend_summary_section(self):
        trend = TrendResult(
            improving=["r1"],
            declining=["r2"],
            stable=["r3"],
            previous_run_id="2026-01-15T10:00:00",
        )
        rules = [_rule()]
        md = build_guidelines_markdown(rules, trend_result=trend)
        assert "Trends" in md
        assert "1 improving" in md
        assert "1 declining" in md

    def test_hotspot_crossref_in_output(self):
        rules = [_rule(rule_id="mem-001", hotspot_relevance=0.5)]
        xref = {"mem-001": ["coordinator.cpp (18 changes)", "rg_server_main.cpp (16 changes)"]}
        md = build_guidelines_markdown(rules, hotspot_xref=xref)
        assert "📂 Frequently changed files:" in md
        assert "coordinator.cpp" in md

    def test_source_counts_in_summary(self):
        rules = [
            _rule(source="codebase"),
            _rule(rule_id="pr-001", source="pr_review"),
        ]
        md = build_guidelines_markdown(rules)
        assert "1 codebase" in md
        assert "1 PR review" in md

    def test_categories_sorted(self):
        rules = [
            _rule(rule_id="z-001", category="Zzz"),
            _rule(rule_id="a-001", category="Aaa"),
        ]
        md = build_guidelines_markdown(rules)
        aaa_pos = md.index("## Aaa")
        zzz_pos = md.index("## Zzz")
        assert aaa_pos < zzz_pos


class TestBuildHotspotCrossref:
    def test_no_hotspot_files(self):
        rules = [_rule(hotspot_relevance=0.5)]
        result = build_hotspot_crossref(rules, _hotspot_result())
        assert result == {}

    def test_crossref_by_evidence_match(self):
        rules = [_rule(
            hotspot_relevance=0.5,
            evidence=["coordinator.cpp:42 -> SomeClass"],
        )]
        hotspot = _hotspot_result([
            ("rgmanager/rgserver/coordinator/src/coordinator.cpp", 18, 0.34),
        ])
        result = build_hotspot_crossref(rules, hotspot)
        assert "naming-001" in result
        assert any("coordinator.cpp" in f for f in result["naming-001"])

    def test_below_threshold_excluded(self):
        rules = [_rule(hotspot_relevance=0.1)]
        hotspot = _hotspot_result([
            ("rgmanager/some/file.cpp", 5, 0.1),
        ])
        result = build_hotspot_crossref(rules, hotspot, threshold=0.3)
        assert "naming-001" not in result


class TestBuildHotspotReport:
    def test_basic_report(self):
        hotspot = _hotspot_result([
            ("rgmanager/rgserver/coordinator/src/coordinator.cpp", 18, 1.0),
            ("rgmanager/util/rg_otel/api/rg_log_messages.h", 53, 0.34),
        ])
        md = build_hotspot_report(hotspot)
        assert "# Hotspot Report" in md
        assert "coordinator.cpp" in md
        assert "Component Breakdown" in md

    def test_component_breakdown(self):
        hotspot = _hotspot_result([
            ("rgmanager/rgserver/src/file.cpp", 10, 1.0),
            ("rgmanager/rgagent/src/file.cpp", 5, 0.5),
        ])
        md = build_hotspot_report(hotspot)
        assert "rgserver" in md
        assert "rgagent" in md

    def test_rule_associations(self):
        hotspot = _hotspot_result([
            ("rgmanager/rgserver/coordinator/src/coordinator.cpp", 18, 1.0),
        ])
        rules = [_rule(evidence=["coordinator.cpp:42 -> SomeClass"])]
        md = build_hotspot_report(hotspot, rules)
        assert "naming-001" in md

    def test_empty_hotspot(self):
        md = build_hotspot_report(_hotspot_result())
        assert "No hotspot data" in md


class TestWriteOutputs:
    def test_writes_all_files(self, tmp_path: Path):
        rules = [_rule()]
        write_outputs(tmp_path, rules, "seed123", "# Hotspot")
        assert (tmp_path / "coding-guidelines.md").exists()
        assert (tmp_path / "confidence-report.json").exists()
        assert (tmp_path / "hotspot-report.md").exists()

    def test_confidence_report_json(self, tmp_path: Path):
        rules = [_rule()]
        write_outputs(tmp_path, rules, "seed123")
        data = json.loads((tmp_path / "confidence-report.json").read_text())
        assert data["sampling_seed"] == "seed123"
        assert len(data["rules"]) == 1
        assert data["rules"][0]["id"] == "naming-001"

    def test_creates_output_dir(self, tmp_path: Path):
        out = tmp_path / "nested" / "output"
        write_outputs(out, [_rule()], "seed")
        assert out.exists()
