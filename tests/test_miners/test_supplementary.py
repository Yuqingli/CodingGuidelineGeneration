"""Tests for supplementary source mining."""

from __future__ import annotations

from pathlib import Path

import pytest

from rgguide.analyzers.base import GuidelineRule
from rgguide.miners.supplementary import (
    SupplementaryMiner,
    SupplementaryRule,
    cross_reference_supplementary,
)


@pytest.fixture
def repo_with_checklist(tmp_path: Path) -> Path:
    """Create a mock repo with PR-Quality-Checklist.md."""
    checklist = tmp_path / "PR-Quality-Checklist.md"
    checklist.write_text(
        "# PR Quality Checklist\n\n"
        "## Before Submitting\n"
        "- [x] All unit tests pass with no regressions\n"
        "- [ ] Code follows naming conventions (PascalCase classes, snake_case files)\n"
        "- [ ] Error handling includes proper HRESULT checks\n"
        "- [ ] No raw pointers — use smart pointers (unique_ptr, shared_ptr)\n"
        "- [ ] Log messages include component code and request context\n"
        "- [ ] Short item\n"  # Should be filtered (too short)
    )
    return tmp_path


@pytest.fixture
def repo_with_adr(tmp_path: Path) -> Path:
    """Create a mock repo with ADR documents."""
    adr_dir = tmp_path / "docs" / "adr"
    adr_dir.mkdir(parents=True)
    (adr_dir / "001-use-opentelemetry.md").write_text(
        "# ADR-001: Use OpenTelemetry\n\n"
        "## Decision\n"
        "- All services must emit traces via OpenTelemetry SDK\n"
        "- Metrics should use the OpenTelemetry metrics API\n"
        "- Legacy logging macros will be gradually migrated\n"
        "\n## Consequences\n"
        "- Need to add otel dependency to all components\n"
    )
    return tmp_path


class TestSupplementaryMiner:
    def test_mine_checklist(self, repo_with_checklist: Path):
        miner = SupplementaryMiner(repo_with_checklist)
        rules = miner.mine()
        assert len(rules) >= 4  # 5 items minus the short one
        assert any("naming conventions" in r.text.lower() for r in rules)
        assert any("unit tests" in r.text.lower() for r in rules)
        assert all(r.category == "PR Quality Checklist" for r in rules)

    def test_mine_adr(self, repo_with_adr: Path):
        miner = SupplementaryMiner(repo_with_adr)
        rules = miner.mine()
        assert len(rules) >= 3
        assert any("opentelemetry" in r.text.lower() for r in rules)
        assert rules[0].category == "Architecture Decisions"

    def test_mine_empty_repo(self, tmp_path: Path):
        miner = SupplementaryMiner(tmp_path)
        rules = miner.mine()
        assert rules == []

    def test_mine_external_content(self, tmp_path: Path):
        miner = SupplementaryMiner(tmp_path)
        external = {
            "CppGuidelines": (
                "# C++ Guidelines\n\n"
                "## Naming\n"
                "- Use PascalCase for class names and interfaces\n"
                "- Use snake_case for file names and variables\n"
                "## Memory\n"
                "- Prefer unique_ptr over shared_ptr for single ownership\n"
            )
        }
        rules = miner.mine(external_content=external)
        assert len(rules) >= 3
        assert rules[0].category == "External Guidelines"

    def test_mine_supplementary_paths(self, tmp_path: Path):
        custom = tmp_path / "custom-guidelines.md"
        custom.write_text(
            "# Custom Guidelines\n\n"
            "- Always add documentation for public APIs\n"
            "- Keep functions under 50 lines of code\n"
        )
        miner = SupplementaryMiner(tmp_path)
        rules = miner.mine(supplementary_paths=[str(custom)])
        assert len(rules) >= 2


class TestExtractChecklist:
    def test_extracts_checked_items(self):
        content = "- [x] This is a checked item with enough text\n"
        items = SupplementaryMiner._extract_checklist_items(content)
        assert len(items) == 1

    def test_extracts_unchecked_items(self):
        content = "- [ ] This is an unchecked item with enough text\n"
        items = SupplementaryMiner._extract_checklist_items(content)
        assert len(items) == 1

    def test_skips_short_items(self):
        content = "- [ ] Short\n"
        items = SupplementaryMiner._extract_checklist_items(content)
        assert len(items) == 0


class TestCrossReference:
    def test_aligned_rule(self):
        supp = [SupplementaryRule(
            id="checklist-001",
            text="Code follows naming conventions PascalCase classes",
            source_file="PR-Quality-Checklist.md",
        )]
        codebase = [GuidelineRule(
            id="naming-001",
            category="Naming",
            description="Class names use PascalCase convention",
            confidence=0.85,
            sample_size=100,
        )]
        result = cross_reference_supplementary(supp, codebase)
        assert len(result) == 1
        assert "✅" in result[0].details

    def test_inconsistent_rule(self):
        supp = [SupplementaryRule(
            id="checklist-002",
            text="Code follows naming conventions PascalCase classes",
            source_file="PR-Quality-Checklist.md",
        )]
        codebase = [GuidelineRule(
            id="naming-001",
            category="Naming",
            description="Class names use PascalCase convention",
            confidence=0.45,
            sample_size=100,
        )]
        result = cross_reference_supplementary(supp, codebase)
        assert len(result) == 1
        assert "⚠️" in result[0].details

    def test_no_match(self):
        supp = [SupplementaryRule(
            id="checklist-003",
            text="Deploy to staging before production release",
            source_file="checklist.md",
        )]
        result = cross_reference_supplementary(supp, [])
        assert len(result) == 1
        assert "📋" in result[0].details

    def test_empty_supplementary(self):
        result = cross_reference_supplementary([], [])
        assert result == []
