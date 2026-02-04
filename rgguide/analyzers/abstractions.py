"""Common abstractions and design pattern analysis."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from rgguide.analyzers.base import BaseAnalyzer, GuidelineRule
from rgguide.parsing.cpp_parser import CppParser
from rgguide.parsing.pattern_matcher import classify_naming


class AbstractionsAnalyzer(BaseAnalyzer):
    """Detect common abstractions, interfaces, and design patterns."""

    category = "Architecture & Design Patterns"

    def __init__(self, parser: CppParser):
        self._parser = parser

    def analyze(self, files: list[Path], **kwargs) -> list[GuidelineRule]:
        rules = []
        interfaces = 0
        abstract_classes = 0
        total_classes = 0
        virtual_destructors = 0
        evidence_iface: list[str] = []
        evidence_raii: list[str] = []

        for f in files:
            result = self._parser.parse_file(f)
            if not result.success:
                continue

            rel = str(f.name)

            for cls in result.classes:
                total_classes += 1

                # Interface detection: I-prefix + likely all pure virtual
                if classify_naming(cls.name) == "interface_prefix":
                    interfaces += 1
                    if len(evidence_iface) < 5:
                        evidence_iface.append(f"{rel}:{cls.line} → {cls.name}")

                # Check for virtual functions indicating abstract classes
                has_virtual = False
                for func in result.functions:
                    if func.is_virtual and "::" in func.name and cls.name in func.name:
                        has_virtual = True
                        break

                if has_virtual or cls.base_classes:
                    abstract_classes += 1

            # RAII detection: classes with constructor + destructor
            content = f.read_text(errors="replace")
            if "~" in content and ("unique_ptr" in content or "ScopedHandle" in content or "RAII" in content.upper()):
                if len(evidence_raii) < 5:
                    evidence_raii.append(rel)

        # Rule: Interface pattern
        if interfaces > 0:
            rules.append(GuidelineRule(
                id="pattern-001",
                category=self.category,
                description=f"Interface classes (I-prefix) define public API contracts ({interfaces} found)",
                confidence=interfaces / total_classes if total_classes > 0 else 0,
                sample_size=total_classes,
                evidence_files=evidence_iface,
            ))

        # Rule: Inheritance usage
        if abstract_classes > 0 and total_classes > 0:
            rules.append(GuidelineRule(
                id="pattern-002",
                category=self.category,
                description=f"Virtual methods and inheritance used for polymorphism ({abstract_classes}/{total_classes} classes)",
                confidence=abstract_classes / total_classes,
                sample_size=total_classes,
            ))

        # Rule: RAII pattern
        if evidence_raii:
            rules.append(GuidelineRule(
                id="pattern-003",
                category=self.category,
                description="RAII pattern used for resource management (scoped handles, smart pointers)",
                confidence=len(evidence_raii) / len(files) if files else 0,
                sample_size=len(files),
                evidence_files=evidence_raii,
            ))

        return rules
