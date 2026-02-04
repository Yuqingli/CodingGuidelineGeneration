"""Integration tests: full pipeline on test fixtures with idempotency check."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from rgguide.config import RgGuideConfig
from rgguide.pipeline import run_pipeline


@pytest.fixture
def mini_repo(tmp_path: Path) -> Path:
    """Create a minimal C++ 'repo' with fixtures for integration testing."""
    # Create directory structure
    src = tmp_path / "mylib" / "src"
    api = tmp_path / "mylib" / "api"
    test = tmp_path / "mylib" / "unittest"
    src.mkdir(parents=True)
    api.mkdir(parents=True)
    test.mkdir(parents=True)

    # Source file with various patterns
    (src / "widget.cpp").write_text("""\
#include "widget.h"
#include <memory>
#include <string>

namespace mylib {

class WidgetImpl {
public:
    WidgetImpl() = default;
    ~WidgetImpl() = default;

    void DoSomething() {
        try {
            auto ptr = std::make_unique<int>(42);
            LOG_INFO("Widget doing something");
        } catch (const std::exception& e) {
            LOG_ERROR("Widget failed: {}", e.what());
        }
    }

private:
    std::string name_;
    int count_;
};

}  // namespace mylib
""")

    # Header with include guard
    (api / "widget.h").write_text("""\
#pragma once

#include <string>

namespace mylib {

class IWidget {
public:
    virtual ~IWidget() = default;
    virtual void DoSomething() = 0;
};

class Widget : public IWidget {
public:
    Widget();
    ~Widget() override;
    void DoSomething() override;

private:
    std::string name_;
};

}  // namespace mylib
""")

    # Another source file
    (src / "factory.cpp").write_text("""\
#include "widget.h"
#include <memory>

namespace mylib {

std::unique_ptr<IWidget> CreateWidget() {
    return std::make_unique<Widget>();
}

}  // namespace mylib
""")

    # Test file
    (test / "widget_unittest.cpp").write_text("""\
#include "widget.h"
#include <gtest/gtest.h>

class WidgetTest : public ::testing::Test {
protected:
    void SetUp() override {}
};

TEST_F(WidgetTest, CreateWidget) {
    auto w = mylib::CreateWidget();
    ASSERT_NE(w, nullptr);
}

TEST_F(WidgetTest, DoSomething) {
    auto w = mylib::CreateWidget();
    EXPECT_NO_THROW(w->DoSomething());
}

TEST(WidgetBasicTest, DefaultConstruction) {
    mylib::Widget w;
    EXPECT_TRUE(true);
}
""")

    # Initialize git repo for hotspot and sampling seed
    subprocess.run(["git", "init"], cwd=tmp_path, capture_output=True)
    subprocess.run(["git", "add", "."], cwd=tmp_path, capture_output=True)
    subprocess.run(
        ["git", "commit", "-m", "init", "--author", "Test <test@test.com>"],
        cwd=tmp_path, capture_output=True,
        env={**__import__("os").environ, "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@test.com"},
    )

    return tmp_path


class TestFullPipeline:
    def test_produces_all_outputs(self, mini_repo: Path, tmp_path: Path):
        """Run pipeline and verify all output files are produced."""
        output = tmp_path / "output"
        config = RgGuideConfig(
            repo_path=mini_repo,
            output_dir=output,
            sample_size=50,
            no_llm=True,
            min_confidence=0.0,  # Accept all rules for testing
        )
        config.apply_env()

        run_pipeline(config)

        assert (output / "coding-guidelines.md").exists()
        assert (output / "confidence-report.json").exists()
        assert (output / "hotspot-report.md").exists()

        # Verify guidelines has content (prescriptive format)
        guidelines = (output / "coding-guidelines.md").read_text(encoding="utf-8")
        assert "# RgManager C++ Coding Guidelines" in guidelines
        assert "adherence" in guidelines or "Contents" in guidelines

        # Verify analysis report also exists
        assert (output / "analysis-report.md").exists()

        # Verify JSON is valid
        report = json.loads((output / "confidence-report.json").read_text(encoding="utf-8"))
        assert "rules" in report
        assert "sampling_seed" in report
        assert len(report["rules"]) > 0

    def test_idempotency(self, mini_repo: Path, tmp_path: Path):
        """Run pipeline twice on same input, verify outputs are identical (FR-022)."""
        output = tmp_path / "output"
        config = RgGuideConfig(
            repo_path=mini_repo,
            output_dir=output,
            sample_size=50,
            no_llm=True,
            min_confidence=0.0,
        )

        # First run
        run_pipeline(config)
        guidelines_1 = (output / "coding-guidelines.md").read_text(encoding="utf-8")
        report_1 = json.loads((output / "confidence-report.json").read_text(encoding="utf-8"))

        # Second run (overwrites)
        run_pipeline(config)
        guidelines_2 = (output / "coding-guidelines.md").read_text(encoding="utf-8")
        report_2 = json.loads((output / "confidence-report.json").read_text(encoding="utf-8"))

        # Guidelines should be identical except for:
        # - timestamp line (*Auto-generated...)
        # - trend indicators (→, 🆕) added on second run
        # - trend summary section (only on second run)
        import re
        def _normalize(text: str) -> list[str]:
            """Strip timestamp, trend indicators, and trend section for comparison."""
            lines = []
            in_trends = False
            for line in text.splitlines():
                if line.startswith("*Auto-generated"):
                    continue
                if line.startswith("*Compared to previous"):
                    continue
                if "### Trends" in line:
                    in_trends = True
                    continue
                if in_trends and (line.startswith("- ") or line == ""):
                    continue
                if in_trends and line.startswith("#"):
                    in_trends = False
                # Strip trend symbols from rule headings
                line = re.sub(r"\s*[→↑↓🆕]+\s*$", "", line)
                lines.append(line)
            return lines

        norm_1 = [l for l in _normalize(guidelines_1) if l.strip()]
        norm_2 = [l for l in _normalize(guidelines_2) if l.strip()]
        assert norm_1 == norm_2, "Guidelines differ between runs (not idempotent)"

        # Rule data should be identical
        rules_1 = {r["id"]: r["confidence"] for r in report_1["rules"]}
        rules_2 = {r["id"]: r["confidence"] for r in report_2["rules"]}
        assert rules_1 == rules_2, "Confidence scores differ between runs"

    def test_second_run_has_trends(self, mini_repo: Path, tmp_path: Path):
        """Second run should detect trends from first run."""
        output = tmp_path / "output"
        config = RgGuideConfig(
            repo_path=mini_repo,
            output_dir=output,
            sample_size=50,
            no_llm=True,
            min_confidence=0.0,
        )

        # First run
        run_pipeline(config)

        # Second run
        run_pipeline(config)

        # Check analysis-report.md for trend indicators (prescriptive guidelines
        # only show trends when there are improving/declining rules)
        analysis = (output / "analysis-report.md").read_text(encoding="utf-8")
        assert "→" in analysis or "Trends" in analysis

    def test_changelog_on_rerun(self, mini_repo: Path, tmp_path: Path):
        """Re-run should produce changelog.md."""
        output = tmp_path / "output"
        config = RgGuideConfig(
            repo_path=mini_repo,
            output_dir=output,
            sample_size=50,
            no_llm=True,
            min_confidence=0.0,
        )

        # First run — no changelog
        run_pipeline(config)
        # Changelog may or may not exist on first run

        # Second run — should have changelog
        run_pipeline(config)
        changelog = output / "changelog.md"
        assert changelog.exists()
        content = changelog.read_text(encoding="utf-8")
        assert "# Changelog" in content

    def test_dry_run(self, mini_repo: Path, tmp_path: Path, capsys):
        """Dry run should report scope without producing output."""
        output = tmp_path / "output"
        config = RgGuideConfig(
            repo_path=mini_repo,
            output_dir=output,
            sample_size=50,
            no_llm=True,
            dry_run=True,
        )

        run_pipeline(config)

        captured = capsys.readouterr()
        assert "Dry Run Summary" in captured.out
        assert "Source files:" in captured.out
        assert "Sampling seed:" in captured.out

        # Should NOT produce guideline files
        assert not (output / "coding-guidelines.md").exists()


class TestCLI:
    def test_help(self):
        """CLI --help should work."""
        result = subprocess.run(
            ["python", "-m", "rgguide", "extract", "--help"],
            capture_output=True, text=True, timeout=10,
        )
        assert result.returncode == 0
        assert "--repo" in result.stdout
        assert "--dry-run" in result.stdout

    def test_version(self):
        """CLI --version should work."""
        result = subprocess.run(
            ["python", "-m", "rgguide", "--version"],
            capture_output=True, text=True, timeout=10,
        )
        assert result.returncode == 0
        assert "0.1.0" in result.stdout

    def test_missing_repo(self):
        """CLI should error on missing required --repo."""
        result = subprocess.run(
            ["python", "-m", "rgguide", "extract"],
            capture_output=True, text=True, timeout=10,
        )
        assert result.returncode != 0
