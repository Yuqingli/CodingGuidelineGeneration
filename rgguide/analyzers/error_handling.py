"""Error handling pattern analysis for C++ codebases."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from rgguide.analyzers.base import BaseAnalyzer, GuidelineRule
from rgguide.parsing.cpp_parser import CppParser
from rgguide.parsing.pattern_matcher import find_hresult_usage


class ErrorHandlingAnalyzer(BaseAnalyzer):
    """Extract error handling patterns from C++ source files."""

    category = "Error Handling"

    def __init__(self, parser: CppParser):
        self._parser = parser

    def analyze(self, files: list[Path], **kwargs) -> list[GuidelineRule]:
        rules = []
        files_with_try_catch = 0
        files_with_hresult = 0
        total_try_catches = 0
        catch_types: Counter[str] = Counter()
        hresult_patterns: Counter[str] = Counter()
        evidence_tc: list[str] = []
        evidence_hr: list[str] = []
        total_files = len(files)

        for f in files:
            result = self._parser.parse_file(f)
            if not result.success:
                continue

            rel = str(f.name)

            # Try/catch analysis
            if result.try_catches:
                files_with_try_catch += 1
                total_try_catches += len(result.try_catches)
                for tc in result.try_catches:
                    for ct in tc.catch_types:
                        catch_types[ct.strip()] += 1
                    if len(evidence_tc) < 5:
                        evidence_tc.append(f"{rel}:{tc.line}")

            # HRESULT analysis
            content = f.read_text(errors="replace")
            hr_matches = find_hresult_usage(content)
            if hr_matches:
                files_with_hresult += 1
                for _, pattern in hr_matches:
                    hresult_patterns[pattern] += 1
                if len(evidence_hr) < 5:
                    evidence_hr.append(f"{rel}:{hr_matches[0][0]}")

        # Rule: Try/catch usage
        if total_files > 0:
            tc_ratio = files_with_try_catch / total_files
            rules.append(GuidelineRule(
                id="error-001",
                category=self.category,
                description=f"Try/catch blocks used for exception handling ({files_with_try_catch}/{total_files} files)",
                confidence=tc_ratio,
                sample_size=total_files,
                evidence_files=evidence_tc,
                details=f"Total try/catch blocks: {total_try_catches}. "
                        f"Common catch types: {dict(catch_types.most_common(5))}",
            ))

        # Rule: HRESULT usage
        if total_files > 0:
            hr_ratio = files_with_hresult / total_files
            if files_with_hresult > 0:
                rules.append(GuidelineRule(
                    id="error-002",
                    category=self.category,
                    description=f"HRESULT error codes used for COM/Win32 error handling ({files_with_hresult}/{total_files} files)",
                    confidence=hr_ratio,
                    sample_size=total_files,
                    evidence_files=evidence_hr,
                    details=f"Common patterns: {dict(hresult_patterns.most_common(5))}",
                ))

        # Rule: Catch-all patterns
        catch_all = catch_types.get("...", 0)
        specific = sum(v for k, v in catch_types.items() if k != "...")
        if catch_all + specific > 0:
            specific_ratio = specific / (catch_all + specific)
            rules.append(GuidelineRule(
                id="error-003",
                category=self.category,
                description="Prefer specific exception types over catch-all (...)",
                confidence=specific_ratio,
                sample_size=catch_all + specific,
                details=f"Specific catches: {specific}, Catch-all: {catch_all}",
            ))

        return rules
