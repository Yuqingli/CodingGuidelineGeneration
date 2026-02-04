"""Logging pattern analysis for C++ codebases."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from rgguide.analyzers.base import BaseAnalyzer, GuidelineRule
from rgguide.parsing.pattern_matcher import find_log_macros


class LoggingAnalyzer(BaseAnalyzer):
    """Extract logging patterns from C++ source files."""

    category = "Logging & Observability"

    def analyze(self, files: list[Path], **kwargs) -> list[GuidelineRule]:
        rules = []
        macro_counts: Counter[str] = Counter()
        files_with_logging = 0
        total_files = len(files)
        evidence: list[str] = []

        for f in files:
            try:
                content = f.read_text(errors="replace")
            except Exception:
                continue

            macros = find_log_macros(content)
            if macros:
                files_with_logging += 1
                for line, name in macros:
                    macro_counts[name] += 1
                if len(evidence) < 5:
                    evidence.append(f"{f.name}:{macros[0][0]} → {macros[0][1]}")

        # Rule: Logging framework usage
        if total_files > 0 and files_with_logging > 0:
            log_ratio = files_with_logging / total_files

            # Determine dominant logging framework
            log_prefix_counts: Counter[str] = Counter()
            for macro, count in macro_counts.items():
                if macro.startswith("LOG_"):
                    log_prefix_counts["LOG_*"] += count
                elif macro.startswith("TRACE_"):
                    log_prefix_counts["TRACE_*"] += count
                elif "spdlog" in macro.lower():
                    log_prefix_counts["spdlog"] += count
                else:
                    log_prefix_counts["other"] += count

            dominant = log_prefix_counts.most_common(1)
            framework = dominant[0][0] if dominant else "mixed"

            rules.append(GuidelineRule(
                id="logging-001",
                category=self.category,
                description=f"Primary logging framework: {framework} macros ({files_with_logging}/{total_files} files use logging)",
                confidence=log_ratio,
                sample_size=total_files,
                evidence_files=evidence,
                details=f"Macro distribution: {dict(macro_counts.most_common(10))}",
            ))

            # Rule: Log level usage
            levels: Counter[str] = Counter()
            for macro in macro_counts:
                macro_upper = macro.upper()
                for level in ("INFO", "WARN", "WARNING", "ERROR", "DEBUG", "TRACE", "FATAL", "VERBOSE"):
                    if level in macro_upper:
                        levels[level] += macro_counts[macro]
                        break

            if levels:
                rules.append(GuidelineRule(
                    id="logging-002",
                    category=self.category,
                    description="Log level distribution across codebase",
                    confidence=1.0,
                    sample_size=sum(levels.values()),
                    details=f"Level counts: {dict(levels.most_common())}",
                ))

        return rules
