"""Parse supplementary sources: PR-Quality-Checklist, ADRs, RFCs, CppGuidelines."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from rgguide.analyzers.base import GuidelineRule


@dataclass
class SupplementaryRule:
    """A rule extracted from supplementary documentation."""
    id: str
    text: str
    source_file: str
    category: str = "Supplementary"


class SupplementaryMiner:
    """Mine supplementary documentation sources for expected coding standards."""

    def __init__(self, repo_path: Path, verbose: bool = False) -> None:
        self.repo_path = repo_path
        self.verbose = verbose

    def mine(
        self,
        supplementary_paths: list[str] | None = None,
        external_content: dict[str, str] | None = None,
    ) -> list[SupplementaryRule]:
        """Mine all supplementary sources.

        Args:
            supplementary_paths: Additional markdown files to parse
            external_content: Pre-fetched external content {name: markdown_text}
        """
        rules: list[SupplementaryRule] = []

        # Auto-discover standard supplementary files
        rules.extend(self._mine_pr_checklist())
        rules.extend(self._mine_adrs())
        rules.extend(self._mine_rfcs())

        # User-specified supplementary paths
        if supplementary_paths:
            for path_str in supplementary_paths:
                path = Path(path_str)
                if not path.is_absolute():
                    path = self.repo_path / path
                if path.exists():
                    rules.extend(self._mine_markdown(path, "supplementary"))

        # External content (e.g., FoundationTools CppGuidelines fetched via ADO API)
        if external_content:
            for name, content in external_content.items():
                rules.extend(self._parse_guidelines_markdown(content, name))

        if self.verbose:
            print(f"    Found {len(rules)} supplementary rules")

        return rules

    def _mine_pr_checklist(self) -> list[SupplementaryRule]:
        """Parse PR-Quality-Checklist.md for expected review standards."""
        rules = []
        candidates = [
            self.repo_path / "PR-Quality-Checklist.md",
            self.repo_path / "docs" / "PR-Quality-Checklist.md",
            self.repo_path / ".github" / "PR-Quality-Checklist.md",
        ]

        for path in candidates:
            if path.exists():
                content = path.read_text(encoding="utf-8", errors="replace")
                items = self._extract_checklist_items(content)
                for i, item in enumerate(items, 1):
                    rules.append(SupplementaryRule(
                        id=f"checklist-{i:03d}",
                        text=item,
                        source_file=str(path.relative_to(self.repo_path)),
                        category="PR Quality Checklist",
                    ))
                if self.verbose and rules:
                    print(f"    PR-Quality-Checklist: {len(items)} items from {path.name}")
                break  # Only use the first found

        return rules

    def _mine_adrs(self) -> list[SupplementaryRule]:
        """Parse ADR (Architecture Decision Records) markdown files."""
        rules = []
        adr_dirs = [
            self.repo_path / "docs" / "adr",
            self.repo_path / "docs" / "ADR",
            self.repo_path / "adr",
            self.repo_path / "docs" / "architecture",
        ]

        for adr_dir in adr_dirs:
            if not adr_dir.exists():
                continue
            for md_file in sorted(adr_dir.glob("*.md")):
                content = md_file.read_text(encoding="utf-8", errors="replace")
                principles = self._extract_decision_principles(content, md_file.name)
                for i, principle in enumerate(principles, 1):
                    rules.append(SupplementaryRule(
                        id=f"adr-{md_file.stem}-{i:02d}",
                        text=principle,
                        source_file=str(md_file.relative_to(self.repo_path)),
                        category="Architecture Decisions",
                    ))

        if self.verbose and rules:
            print(f"    ADRs: {len(rules)} principles")

        return rules

    def _mine_rfcs(self) -> list[SupplementaryRule]:
        """Parse RFC markdown files."""
        rules = []
        rfc_dirs = [
            self.repo_path / "docs" / "rfc",
            self.repo_path / "docs" / "RFC",
            self.repo_path / "rfcs",
        ]

        for rfc_dir in rfc_dirs:
            if not rfc_dir.exists():
                continue
            for md_file in sorted(rfc_dir.glob("*.md")):
                content = md_file.read_text(encoding="utf-8", errors="replace")
                principles = self._extract_decision_principles(content, md_file.name)
                for i, principle in enumerate(principles, 1):
                    rules.append(SupplementaryRule(
                        id=f"rfc-{md_file.stem}-{i:02d}",
                        text=principle,
                        source_file=str(md_file.relative_to(self.repo_path)),
                        category="RFCs",
                    ))

        if self.verbose and rules:
            print(f"    RFCs: {len(rules)} principles")

        return rules

    def _mine_markdown(self, path: Path, source_type: str) -> list[SupplementaryRule]:
        """Parse a generic markdown file for guideline items."""
        if not path.exists():
            return []
        content = path.read_text(encoding="utf-8", errors="replace")
        items = self._extract_checklist_items(content)
        items.extend(self._extract_bullet_points(content))

        rules = []
        seen = set()
        for i, item in enumerate(items, 1):
            if item not in seen:
                seen.add(item)
                rules.append(SupplementaryRule(
                    id=f"{source_type}-{path.stem}-{i:03d}",
                    text=item,
                    source_file=str(path),
                    category="Supplementary Guidelines",
                ))
        return rules

    def _parse_guidelines_markdown(self, content: str, source_name: str) -> list[SupplementaryRule]:
        """Parse a coding guidelines markdown document (e.g., CppGuidelines.md)."""
        rules = []
        # Extract section headers + first sentence/bullet under each
        current_section = ""
        idx = 0

        for line in content.splitlines():
            line = line.strip()
            if line.startswith("#"):
                current_section = re.sub(r"^#+\s*", "", line)
                continue

            if not line or not current_section:
                continue

            # Capture bullet points and bold statements as rules
            if line.startswith(("- ", "* ", "1. ", "- [ ]", "- [x]")):
                text = re.sub(r"^[-*\d.]+\s*(\[[ x]\]\s*)?", "", line).strip()
                if len(text) > 15:  # Skip trivially short items
                    idx += 1
                    rules.append(SupplementaryRule(
                        id=f"ext-{source_name[:20]}-{idx:03d}",
                        text=text,
                        source_file=source_name,
                        category="External Guidelines",
                    ))

        return rules

    # ── Extraction helpers ─────────────────────────────────────────────

    @staticmethod
    def _extract_checklist_items(content: str) -> list[str]:
        """Extract markdown checklist items (- [ ] or - [x])."""
        items = []
        for match in re.finditer(r"^[-*]\s*\[[ x]\]\s*(.+)$", content, re.MULTILINE):
            text = match.group(1).strip()
            if len(text) > 10:
                items.append(text)
        return items

    @staticmethod
    def _extract_bullet_points(content: str) -> list[str]:
        """Extract meaningful bullet points (not checklist items)."""
        items = []
        for match in re.finditer(r"^[-*]\s+(?!\[[ x]\])(.+)$", content, re.MULTILINE):
            text = match.group(1).strip()
            # Filter out trivial items
            if len(text) > 20 and not text.startswith(("#", "http", "![", "```")):
                items.append(text)
        return items

    @staticmethod
    def _extract_decision_principles(content: str, filename: str) -> list[str]:
        """Extract architectural principles from ADR/RFC documents.

        Looks for content in Decision/Consequences/Guidelines sections.
        """
        principles = []
        in_decision_section = False

        for line in content.splitlines():
            stripped = line.strip()

            # Track sections
            if stripped.startswith("#"):
                section = stripped.lower()
                in_decision_section = any(
                    kw in section
                    for kw in ["decision", "consequence", "guideline", "rule", "standard", "requirement"]
                )
                continue

            if in_decision_section and stripped.startswith(("- ", "* ", "1. ")):
                text = re.sub(r"^[-*\d.]+\s*", "", stripped).strip()
                if len(text) > 15:
                    principles.append(text)

        return principles


def cross_reference_supplementary(
    supplementary_rules: list[SupplementaryRule],
    codebase_rules: list[GuidelineRule],
) -> list[GuidelineRule]:
    """Convert supplementary rules to GuidelineRules with alignment badges.

    For each supplementary rule, checks if it's observed in the codebase.
    - If a matching codebase rule has confidence >= 0.7: "✅ Aligned"
    - If matching but low confidence: "⚠️ Not consistently followed (X%)"
    - If no match: Added as informational
    """
    if not supplementary_rules:
        return []

    # Build keyword index from codebase rules (all words 3+ chars, lowercased)
    codebase_index: dict[str, list[GuidelineRule]] = {}
    for rule in codebase_rules:
        words = set(re.findall(r"\b\w{3,}\b", rule.description.lower()))
        for w in words:
            codebase_index.setdefault(w, []).append(rule)

    output_rules: list[GuidelineRule] = []

    for supp in supplementary_rules:
        # Try to find a matching codebase rule via word overlap
        supp_words = set(re.findall(r"\b\w{3,}\b", supp.text.lower()))
        best_match: GuidelineRule | None = None
        best_overlap = 0

        # Score each codebase rule by word overlap with this supplementary rule
        candidates: dict[str, int] = {}  # rule.id -> overlap count
        rule_lookup: dict[str, GuidelineRule] = {}
        for word in supp_words:
            for candidate in codebase_index.get(word, []):
                candidates[candidate.id] = candidates.get(candidate.id, 0) + 1
                rule_lookup[candidate.id] = candidate

        for rule_id, overlap in candidates.items():
            if overlap > best_overlap:
                best_overlap = overlap
                best_match = rule_lookup[rule_id]

        # Determine alignment badge
        if best_match and best_overlap >= 1:
            if best_match.confidence >= 0.7:
                badge = f"✅ Aligned with org guidelines ({best_match.id}: {best_match.confidence:.0%})"
            else:
                badge = f"⚠️ Org guideline — not consistently followed ({best_match.confidence:.0%} adherence)"
        else:
            badge = "📋 Org guideline (no codebase measurement)"

        rule = GuidelineRule(
            id=supp.id,
            category=supp.category,
            description=supp.text,
            confidence=1.0 if best_match else 0.5,
            sample_size=0,
            evidence_files=[supp.source_file],
            source="supplementary",
            details=badge,
        )
        output_rules.append(rule)

    return output_rules
