"""Naming convention analysis for C++ codebases."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from rgguide.analyzers.base import BaseAnalyzer, GuidelineRule
from rgguide.parsing.cpp_parser import CppParser
from rgguide.parsing.pattern_matcher import classify_naming


class NamingAnalyzer(BaseAnalyzer):
    """Extract naming conventions from C++ source files."""

    category = "Naming Conventions"

    def __init__(self, parser: CppParser):
        self._parser = parser

    def analyze(self, files: list[Path], **kwargs) -> list[GuidelineRule]:
        rules = []
        class_styles: Counter[str] = Counter()
        func_styles: Counter[str] = Counter()
        member_trailing: Counter[bool] = Counter()
        interface_prefix: Counter[bool] = Counter()
        file_styles: Counter[str] = Counter()
        total_classes = 0
        total_funcs = 0
        total_members = 0
        evidence: dict[str, list[str]] = {
            "class": [], "func": [], "member": [], "interface": [], "file": [],
        }

        for f in files:
            result = self._parser.parse_file(f)
            if not result.success:
                continue

            rel = str(f.name)

            # File naming
            stem = f.stem
            file_style = classify_naming(stem)
            file_styles[file_style] += 1

            # Class naming
            for cls in result.classes:
                total_classes += 1
                style = classify_naming(cls.name)
                class_styles[style] += 1
                if len(evidence["class"]) < 5:
                    evidence["class"].append(f"{rel}:{cls.line} → {cls.name}")

                # Interface prefix check
                is_interface = cls.name.startswith("I") and len(cls.name) > 1 and cls.name[1].isupper()
                interface_prefix[is_interface] += 1

            # Function naming
            for func in result.functions:
                total_funcs += 1
                # Strip class prefix for method names
                name = func.name.split("::")[-1] if "::" in func.name else func.name
                if name.startswith("~"):
                    continue  # Skip destructors
                style = classify_naming(name)
                func_styles[style] += 1
                if len(evidence["func"]) < 5:
                    evidence["func"].append(f"{rel}:{func.line} → {name}")

        # Generate rules
        if total_classes > 0:
            dominant_class = class_styles.most_common(1)[0] if class_styles else ("unknown", 0)
            conf = dominant_class[1] / total_classes if total_classes > 0 else 0
            rules.append(GuidelineRule(
                id="naming-001",
                category=self.category,
                description=f"Class names use {dominant_class[0]} convention",
                confidence=conf,
                sample_size=total_classes,
                evidence_files=evidence["class"][:5],
                details=f"Distribution: {dict(class_styles.most_common(5))}",
            ))

        if total_funcs > 0:
            dominant_func = func_styles.most_common(1)[0] if func_styles else ("unknown", 0)
            conf = dominant_func[1] / total_funcs if total_funcs > 0 else 0
            rules.append(GuidelineRule(
                id="naming-002",
                category=self.category,
                description=f"Function/method names use {dominant_func[0]} convention",
                confidence=conf,
                sample_size=total_funcs,
                evidence_files=evidence["func"][:5],
                details=f"Distribution: {dict(func_styles.most_common(5))}",
            ))

        # Interface prefix
        iface_count = interface_prefix.get(True, 0)
        non_iface = interface_prefix.get(False, 0)
        if iface_count > 0:
            rules.append(GuidelineRule(
                id="naming-003",
                category=self.category,
                description="Interface classes use 'I' prefix (e.g., IReactor, IRequestCoordinator)",
                confidence=iface_count / (iface_count + non_iface) if (iface_count + non_iface) > 0 else 0,
                sample_size=iface_count + non_iface,
                evidence_files=evidence.get("interface", [])[:5],
            ))

        # File naming
        if file_styles:
            dominant_file = file_styles.most_common(1)[0]
            total_files = sum(file_styles.values())
            rules.append(GuidelineRule(
                id="naming-004",
                category=self.category,
                description=f"Source file names use {dominant_file[0]} convention",
                confidence=dominant_file[1] / total_files,
                sample_size=total_files,
                details=f"Distribution: {dict(file_styles.most_common(5))}",
            ))

        return rules
