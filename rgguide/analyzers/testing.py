"""Testing pattern analysis for C++ codebases."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from rgguide.analyzers.base import BaseAnalyzer, GuidelineRule
from rgguide.parsing.pattern_matcher import find_gtest_macros, GMOCK_PATTERN


class TestingAnalyzer(BaseAnalyzer):
    """Extract testing patterns from C++ test files."""

    category = "Testing"

    def analyze(self, files: list[Path], **kwargs) -> list[GuidelineRule]:
        """Analyze test files (unittest/ and test/ directories)."""
        rules = []
        gtest_macros: Counter[str] = Counter()
        files_with_gtest = 0
        files_with_gmock = 0
        test_naming: Counter[str] = Counter()
        fixture_count = 0
        evidence: list[str] = []
        total_files = len(files)

        for f in files:
            try:
                content = f.read_text(errors="replace")
            except Exception:
                continue

            macros = find_gtest_macros(content)
            if macros:
                files_with_gtest += 1
                for line, name in macros:
                    gtest_macros[name] += 1
                if len(evidence) < 5:
                    evidence.append(f"{f.name}:{macros[0][0]}")

                # Count TEST_F (fixture-based) vs TEST (standalone)
                for _, name in macros:
                    if name == "TEST_F":
                        fixture_count += 1
                    elif name == "TEST":
                        test_naming["standalone"] += 1

            # GMock usage
            if GMOCK_PATTERN.search(content):
                files_with_gmock += 1

            # Test file naming pattern
            fname = f.stem
            if fname.endswith("_unittest"):
                test_naming["_unittest suffix"] += 1
            elif fname.endswith("_test"):
                test_naming["_test suffix"] += 1
            elif fname.startswith("test_"):
                test_naming["test_ prefix"] += 1

        # Rule: GTest framework
        if files_with_gtest > 0:
            rules.append(GuidelineRule(
                id="testing-001",
                category=self.category,
                description=f"Google Test (GTest) is the standard test framework ({files_with_gtest}/{total_files} test files)",
                confidence=files_with_gtest / total_files if total_files > 0 else 0,
                sample_size=total_files,
                evidence_files=evidence,
                details=f"GTest macro usage: {dict(gtest_macros.most_common(10))}",
            ))

        # Rule: Test fixture usage
        if fixture_count > 0:
            total_tests = fixture_count + test_naming.get("standalone", 0)
            fixture_ratio = fixture_count / total_tests if total_tests > 0 else 0
            rules.append(GuidelineRule(
                id="testing-002",
                category=self.category,
                description=f"Test fixtures (TEST_F) preferred over standalone tests (TEST)",
                confidence=fixture_ratio,
                sample_size=total_tests,
                details=f"Fixture-based: {fixture_count}, Standalone: {test_naming.get('standalone', 0)}",
            ))

        # Rule: GMock usage
        if files_with_gmock > 0:
            rules.append(GuidelineRule(
                id="testing-003",
                category=self.category,
                description=f"Google Mock (GMock) used for mocking ({files_with_gmock}/{total_files} test files)",
                confidence=files_with_gmock / total_files if total_files > 0 else 0,
                sample_size=total_files,
            ))

        # Rule: Test file naming
        if test_naming:
            dominant = max(
                [(k, v) for k, v in test_naming.items() if k not in ("standalone",)],
                key=lambda x: x[1],
                default=("unknown", 0),
            )
            if dominant[1] > 0:
                naming_total = sum(v for k, v in test_naming.items() if k not in ("standalone",))
                rules.append(GuidelineRule(
                    id="testing-004",
                    category=self.category,
                    description=f"Test files use '{dominant[0]}' naming convention",
                    confidence=dominant[1] / naming_total if naming_total > 0 else 0,
                    sample_size=naming_total,
                ))

        return rules
