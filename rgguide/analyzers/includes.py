"""Include pattern and header guard analysis."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from rgguide.analyzers.base import BaseAnalyzer, GuidelineRule
from rgguide.parsing.cpp_parser import CppParser
from rgguide.parsing.pattern_matcher import detect_header_guard


class IncludesAnalyzer(BaseAnalyzer):
    """Analyze include patterns and header guard conventions."""

    category = "Includes & Dependencies"

    def __init__(self, parser: CppParser):
        self._parser = parser

    def analyze(self, files: list[Path], **kwargs) -> list[GuidelineRule]:
        rules = []
        guard_styles: Counter[str] = Counter()
        include_order: Counter[str] = Counter()  # "system_first" or "local_first"
        total_headers = 0
        evidence_guard: list[str] = []

        for f in files:
            # Header guard analysis (headers only)
            if f.suffix.lower() in (".h", ".hpp", ".hxx"):
                total_headers += 1
                try:
                    content = f.read_text(errors="replace")
                except Exception:
                    continue
                style = detect_header_guard(content)
                guard_styles[style] += 1
                if len(evidence_guard) < 5 and style != "none":
                    evidence_guard.append(f"{f.name} → {style}")

            # Include order analysis
            result = self._parser.parse_file(f)
            if not result.success or not result.includes:
                continue

            # Check if system includes come before local includes
            found_local = False
            order = "system_first"
            for inc in result.includes:
                if not inc.is_system:
                    found_local = True
                elif found_local:
                    order = "mixed"
                    break
            include_order[order] += 1

        # Rule: Header guard style
        if total_headers > 0:
            dominant = guard_styles.most_common(1)
            if dominant:
                style_name = dominant[0][0]
                rules.append(GuidelineRule(
                    id="includes-001",
                    category=self.category,
                    description=f"Header guard style: {style_name}",
                    confidence=dominant[0][1] / total_headers,
                    sample_size=total_headers,
                    evidence_files=evidence_guard,
                    details=f"Distribution: {dict(guard_styles.most_common())}",
                ))

        # Rule: Include ordering
        total_order = sum(include_order.values())
        if total_order > 0:
            sys_first = include_order.get("system_first", 0)
            rules.append(GuidelineRule(
                id="includes-002",
                category=self.category,
                description="System includes (#include <...>) placed before local includes (#include \"...\")",
                confidence=sys_first / total_order,
                sample_size=total_order,
                details=f"Order patterns: {dict(include_order)}",
            ))

        return rules
