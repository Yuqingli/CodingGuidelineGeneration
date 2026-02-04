"""Memory and resource management pattern analysis."""

from __future__ import annotations

from pathlib import Path

from rgguide.analyzers.base import BaseAnalyzer, GuidelineRule
from rgguide.parsing.pattern_matcher import find_smart_pointer_usage, find_raw_new_delete


class MemoryManagementAnalyzer(BaseAnalyzer):
    """Detect smart pointer usage, RAII, and memory management patterns."""

    category = "Memory & Resource Management"

    def analyze(self, files: list[Path], **kwargs) -> list[GuidelineRule]:
        rules = []
        files_with_smart_ptr = 0
        files_with_raw_new = 0
        smart_ptr_types: dict[str, int] = {}
        total_files = len(files)
        evidence_smart: list[str] = []
        evidence_raw: list[str] = []

        for f in files:
            try:
                content = f.read_text(errors="replace")
            except Exception:
                continue

            rel = f.name

            smart = find_smart_pointer_usage(content)
            if smart:
                files_with_smart_ptr += 1
                for line, stype in smart:
                    smart_ptr_types[stype] = smart_ptr_types.get(stype, 0) + 1
                if len(evidence_smart) < 5:
                    evidence_smart.append(f"{rel}:{smart[0][0]} → {smart[0][1]}")

            raw = find_raw_new_delete(content)
            if raw:
                files_with_raw_new += 1
                if len(evidence_raw) < 5:
                    evidence_raw.append(f"{rel}:{raw[0][0]}")

        # Rule: Smart pointer adoption
        if total_files > 0 and files_with_smart_ptr > 0:
            rules.append(GuidelineRule(
                id="memory-001",
                category=self.category,
                description=f"Smart pointers used for memory management ({files_with_smart_ptr}/{total_files} files)",
                confidence=files_with_smart_ptr / total_files,
                sample_size=total_files,
                evidence_files=evidence_smart,
                details=f"Smart pointer types: {smart_ptr_types}",
            ))

        # Rule: unique_ptr vs shared_ptr preference
        unique = smart_ptr_types.get("std::unique_ptr", 0) + smart_ptr_types.get("std::make_unique", 0)
        shared = smart_ptr_types.get("std::shared_ptr", 0) + smart_ptr_types.get("std::make_shared", 0)
        if unique + shared > 0:
            rules.append(GuidelineRule(
                id="memory-002",
                category=self.category,
                description=f"Prefer std::unique_ptr over std::shared_ptr (unique: {unique}, shared: {shared})",
                confidence=unique / (unique + shared),
                sample_size=unique + shared,
            ))

        # Rule: Raw new/delete avoidance
        if total_files > 0:
            no_raw_ratio = (total_files - files_with_raw_new) / total_files
            rules.append(GuidelineRule(
                id="memory-003",
                category=self.category,
                description=f"Avoid raw new/delete — use smart pointers instead ({files_with_raw_new}/{total_files} files still use raw allocation)",
                confidence=no_raw_ratio,
                sample_size=total_files,
                evidence_files=evidence_raw,
            ))

        return rules
