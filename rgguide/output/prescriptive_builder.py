"""Build prescriptive, actionable coding guidelines from analyzed rules.

This produces a clean guideline document suitable for humans and LLMs
performing PR generation and reviews. Rules are merged across sources
(codebase, PR reviews, supplementary) into unified topics.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone

from rgguide.analyzers.base import GuidelineRule
from rgguide.scoring.trends import TrendResult


# ── Topic definitions ──────────────────────────────────────────────
# Maps rule IDs to unified topics with prescriptive guidance templates.
# Each topic merges codebase evidence + PR review signals + org standards.

TOPIC_ORDER = [
    "naming",
    "error_handling",
    "memory",
    "testing",
    "includes",
    "logging",
    "concurrency",
    "architecture",
    "structure",
    "documentation",
    "performance",
    "style",
    "security",
    "abstractions",
    "checklist",
    "adr",
]

TOPIC_TITLES = {
    "naming": "Naming Conventions",
    "error_handling": "Error Handling",
    "memory": "Memory & Resource Management",
    "testing": "Testing Standards",
    "includes": "Headers & Includes",
    "logging": "Logging & Observability",
    "concurrency": "Concurrency & Threading",
    "architecture": "Architecture & Design",
    "structure": "Project Structure",
    "documentation": "Documentation",
    "performance": "Performance",
    "style": "Code Style",
    "security": "Security",
    "abstractions": "Abstractions & Interfaces",
    "checklist": "PR Quality Checklist",
    "adr": "Architecture Decision Records",
}

# Rule ID prefix → topic mapping
RULE_TOPIC_MAP: list[tuple[str, str]] = [
    ("naming-", "naming"),
    ("pr-naming-", "naming"),
    ("error-", "error_handling"),
    ("pr-error", "error_handling"),
    ("memory-", "memory"),
    ("pr-memory-", "memory"),
    ("testing-", "testing"),
    ("pr-testing-", "testing"),
    ("includes-", "includes"),
    ("logging-", "logging"),
    ("pr-logging-", "logging"),
    ("pr-concurrency-", "concurrency"),
    ("pr-architecture-", "architecture"),
    ("structure-", "structure"),
    ("pr-documentation-", "documentation"),
    ("pr-performance-", "performance"),
    ("pr-style-", "style"),
    ("pr-security-", "security"),
    ("pattern-", "abstractions"),
    ("checklist-", "checklist"),
    ("adr-", "adr"),
]


def _classify_topic(rule_id: str) -> str:
    """Map a rule ID to its unified topic."""
    for prefix, topic in RULE_TOPIC_MAP:
        if rule_id.startswith(prefix):
            return topic
    return "other"


# ── Prescriptive text generators ──────────────────────────────────

def _prescriptive_naming(rules: list[GuidelineRule]) -> list[str]:
    """Generate prescriptive naming guidelines."""
    lines = []
    for r in rules:
        if r.id == "naming-004":
            lines.extend([
                f"**Use `snake_case` for all source file names.** ({r.confidence:.0%} adherence)",
                "",
                "```",
                "✅ rg_instance_group_pod.cpp, storage_manager.h",
                "❌ RgInstanceGroupPod.cpp, StorageManager.h",
                "```",
                "",
            ])
        elif r.id == "naming-001":
            lines.extend([
                f"**Use `PascalCase` for class and struct names.** ({r.confidence:.0%} adherence)",
                "",
                "```cpp",
                "✅ class RgInstanceGroupPod {};",
                "✅ struct IpFetchResult {};",
                "❌ class rg_instance_group_pod {};",
                "```",
                "",
                "- Prefix interfaces with `I` (e.g., `IRequestCoordinator`, `IWidget`).",
                "- Use trailing underscore for member variables (e.g., `name_`, `count_`).",
                "",
            ])
        elif "naming" in r.id and r.source == "pr_review":
            lines.extend([
                f"**Naming is a top reviewer concern** — {r.sample_size} comments in the past year.",
                f"Top reviewers enforcing this: {_extract_reviewers(r)}",
                "",
            ])
    return lines


def _prescriptive_error_handling(rules: list[GuidelineRule]) -> list[str]:
    lines = []
    for r in rules:
        if r.id == "error-003":
            lines.extend([
                f"**Always catch specific exception types — never use bare `catch (...)`** ({r.confidence:.0%} adherence)",
                "",
                "```cpp",
                "✅ catch (const std::runtime_error& e) { ... }",
                "✅ catch (const RgException& e) { ... }",
                "❌ catch (...) { /* swallow everything */ }",
                "```",
                "",
            ])
        elif r.id.startswith("error-") and "HRESULT" in r.description:
            lines.extend([
                f"**Check HRESULT return codes explicitly.** ({r.confidence:.0%} adherence)",
                "",
            ])
        elif "error" in r.id and r.source == "pr_review":
            lines.extend([
                f"**Error handling is actively reviewed** — {r.sample_size} reviewer comments.",
                f"Top reviewers: {_extract_reviewers(r)}",
                "",
            ])
    return lines


def _prescriptive_memory(rules: list[GuidelineRule]) -> list[str]:
    lines = []
    for r in rules:
        if r.id == "memory-002":
            lines.extend([
                f"**Prefer `std::unique_ptr` over `std::shared_ptr`** unless ownership is genuinely shared. ({r.confidence:.0%} adherence)",
                "",
                "```cpp",
                "✅ auto widget = std::make_unique<Widget>();",
                "⚠️ auto widget = std::make_shared<Widget>();  // Only if shared ownership needed",
                "```",
                "",
            ])
        elif r.id == "memory-003":
            lines.extend([
                f"**Avoid raw `new`/`delete` — use smart pointers and RAII.** ({r.confidence:.0%} adherence)",
                "",
                "```cpp",
                "✅ auto p = std::make_unique<Resource>();",
                "❌ Resource* p = new Resource();  // Who deletes this?",
                "❌ delete p;",
                "```",
                "",
            ])
        elif "memory" in r.id and r.source == "pr_review":
            lines.extend([
                f"**Memory management is heavily reviewed** — {r.sample_size} comments.",
                f"Top reviewers: {_extract_reviewers(r)}",
                "",
            ])
    return lines


def _prescriptive_testing(rules: list[GuidelineRule]) -> list[str]:
    lines = []
    for r in rules:
        if r.id == "testing-001":
            lines.extend([
                f"**Use Google Test (GTest) for all unit tests.** ({r.confidence:.0%} adherence)",
                "",
            ])
        elif r.id == "testing-002":
            lines.extend([
                f"**Prefer `TEST_F` (test fixtures) over standalone `TEST`.** ({r.confidence:.0%} adherence)",
                "",
                "```cpp",
                "✅ class WidgetTest : public ::testing::Test { ... };",
                "   TEST_F(WidgetTest, HandlesNullInput) { ... }",
                "",
                "⚠️ TEST(WidgetBasicTest, SimpleCheck) { ... }  // OK for trivial cases",
                "```",
                "",
            ])
        elif r.id == "testing-004":
            lines.extend([
                f"**Name test files with `_unittest` suffix.** ({r.confidence:.0%} adherence)",
                "",
                "```",
                "✅ coordinator_unittest.cpp",
                "✅ pod_ip_mapper_test.cpp",
                "❌ test_coordinator.cpp",
                "```",
                "",
            ])
        elif "testing" in r.id and r.source == "pr_review":
            lines.extend([
                f"**Testing is a top reviewer focus** — {r.sample_size} comments.",
                f"Top reviewers: {_extract_reviewers(r)}",
                "",
            ])
    return lines


def _prescriptive_includes(rules: list[GuidelineRule]) -> list[str]:
    lines = []
    for r in rules:
        if r.id == "includes-002":
            lines.extend([
                f"**Place system includes (`#include <...>`) before local includes (`#include \"...\"`).** ({r.confidence:.0%} adherence)",
                "",
                "```cpp",
                "✅",
                "#include <memory>",
                "#include <string>",
                "#include <vector>",
                "",
                '#include "widget.h"',
                '#include "config.h"',
                "```",
                "",
            ])
        elif r.id == "includes-001":
            lines.extend([
                f"**Header guard style is mixed** — `#ifndef` ({r.confidence:.0%}) and `#pragma once` both used.",
                "",
                "- Newer code trends toward `#pragma once`.",
                "- Either is acceptable; be consistent within a component.",
                "",
            ])
    return lines


def _prescriptive_logging(rules: list[GuidelineRule]) -> list[str]:
    lines = []
    for r in rules:
        if r.id == "logging-002":
            lines.extend([
                "**Use structured logging with appropriate levels.**",
                "",
                "- `TRACE` — detailed debugging (most common in codebase)",
                "- `INFO` — significant state changes",
                "- `WARN` — unexpected but recoverable situations",
                "- `ERROR` — failures requiring attention",
                "",
                "Include contextual information (tenant ID, request ID) in log messages.",
                "",
            ])
        elif "logging" in r.id and r.source == "pr_review":
            lines.extend([
                f"**Logging quality is actively reviewed** — {r.sample_size} comments.",
                f"Top reviewers: {_extract_reviewers(r)}",
                "",
            ])
    return lines


def _prescriptive_generic(rules: list[GuidelineRule], topic: str) -> list[str]:
    """Generic prescriptive text for topics without custom generators."""
    lines = []
    for r in rules:
        if r.source == "pr_review":
            lines.extend([
                f"**Reviewers actively comment on {TOPIC_TITLES.get(topic, topic).lower()}** — {r.sample_size} comments in the past year.",
                f"Top reviewers: {_extract_reviewers(r)}",
                "",
            ])
        elif r.source == "codebase":
            lines.extend([
                f"**{r.description}** ({r.confidence:.0%} adherence, {r.sample_size} samples)",
                "",
            ])
    return lines


def _prescriptive_checklist(rules: list[GuidelineRule]) -> list[str]:
    """Generate prescriptive checklist from PR-Quality-Checklist items."""
    lines = [
        "Before submitting a PR, verify the following (from [PR-Quality-Checklist.md](PR-Quality-Checklist.md)):",
        "",
    ]
    for r in rules:
        badge = ""
        if r.details:
            if "✅" in r.details:
                badge = " ✅"
            elif "⚠️" in r.details:
                badge = " ⚠️"
        lines.append(f"- [ ] {r.description}{badge}")
    lines.append("")
    return lines


def _prescriptive_adr(rules: list[GuidelineRule]) -> list[str]:
    """Generate prescriptive text from ADR principles (deduplicated)."""
    lines = [
        "The following architectural decisions are documented and should be respected:",
        "",
    ]
    seen_texts: set[str] = set()
    for r in rules:
        # Deduplicate (case-insensitive path issue on Windows)
        text_key = r.description.lower()
        if text_key in seen_texts:
            continue
        seen_texts.add(text_key)
        source = r.evidence_files[0] if r.evidence_files else ""
        lines.append(f"- {r.description}")
        if source:
            lines.append(f"  *Source: {source}*")
    lines.append("")
    return lines


# Topic → generator mapping
TOPIC_GENERATORS = {
    "naming": _prescriptive_naming,
    "error_handling": _prescriptive_error_handling,
    "memory": _prescriptive_memory,
    "testing": _prescriptive_testing,
    "includes": _prescriptive_includes,
    "logging": _prescriptive_logging,
    "checklist": _prescriptive_checklist,
    "adr": _prescriptive_adr,
}


def _extract_reviewers(rule: GuidelineRule) -> str:
    """Extract top reviewer names from rule details."""
    details = rule.details or ""
    if "Top reviewers:" in details:
        return details.split("Top reviewers:")[1].split(".")[0].strip()
    return ""


# ── Main builder ──────────────────────────────────────────────────

def build_prescriptive_guidelines(
    rules: list[GuidelineRule],
    trend_result: TrendResult | None = None,
) -> str:
    """Build a clean, prescriptive coding guidelines document.

    Groups rules by topic, merges sources, sorts by confidence,
    and generates actionable DO/DON'T guidance.
    """
    lines = [
        "# RgManager C++ Coding Guidelines",
        "",
        f"*Auto-generated by rgguide on {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}*",
        "",
        "> These guidelines are extracted from codebase analysis, PR review patterns,",
        "> and team documentation. Use them for PR reviews and code generation.",
        "",
        "---",
        "",
    ]

    # Group rules by topic
    topics: dict[str, list[GuidelineRule]] = defaultdict(list)
    for rule in rules:
        topic = _classify_topic(rule.id)
        topics[topic].append(rule)

    # Sort topics by order, then by max confidence within topic
    ordered_topics: list[tuple[str, list[GuidelineRule]]] = []
    for topic_key in TOPIC_ORDER:
        if topic_key in topics:
            ordered_topics.append((topic_key, topics[topic_key]))
    # Add any remaining topics not in TOPIC_ORDER
    for topic_key, topic_rules in topics.items():
        if topic_key not in {t[0] for t in ordered_topics}:
            ordered_topics.append((topic_key, topic_rules))

    # Sort by highest confidence rule in each topic (descending)
    ordered_topics.sort(key=lambda t: max(r.confidence for r in t[1]), reverse=True)

    # Build table of contents
    lines.append("## Contents")
    lines.append("")
    for i, (topic_key, topic_rules) in enumerate(ordered_topics, 1):
        title = TOPIC_TITLES.get(topic_key, topic_key.replace("_", " ").title())
        max_conf = max(r.confidence for r in topic_rules)
        pr_comments = sum(r.sample_size for r in topic_rules if r.source == "pr_review")
        extras = []
        if pr_comments > 0:
            extras.append(f"{pr_comments} PR comments")
        extras.append(f"up to {max_conf:.0%} confidence")
        lines.append(f"{i}. [{title}](#{topic_key}) — {', '.join(extras)}")
    lines.extend(["", "---", ""])

    # Build each topic section
    for topic_key, topic_rules in ordered_topics:
        title = TOPIC_TITLES.get(topic_key, topic_key.replace("_", " ").title())

        # Compute topic-level stats
        max_conf = max(r.confidence for r in topic_rules)
        sources = set(r.source for r in topic_rules)
        source_str = " + ".join(sorted(sources))
        pr_comments = sum(r.sample_size for r in topic_rules if r.source == "pr_review")

        lines.append(f'## {title} <a id="{topic_key}"></a>')
        lines.append("")

        # Sort rules within topic by confidence descending
        sorted_rules = sorted(topic_rules, key=lambda r: r.confidence, reverse=True)

        # Use custom generator if available, otherwise generic
        generator = TOPIC_GENERATORS.get(topic_key)
        if generator:
            content = generator(sorted_rules)
        else:
            content = _prescriptive_generic(sorted_rules, topic_key)

        if content:
            lines.extend(content)
        else:
            # Fallback for empty generators
            for r in sorted_rules:
                lines.append(f"- **{r.description}** ({r.confidence:.0%})")
            lines.append("")

        lines.extend(["---", ""])

    # Summary
    total = len(rules)
    codebase = sum(1 for r in rules if r.source == "codebase")
    pr_review = sum(1 for r in rules if r.source == "pr_review")
    supplementary = sum(1 for r in rules if r.source == "supplementary")
    total_pr_comments = sum(r.sample_size for r in rules if r.source == "pr_review")

    lines.extend([
        "## About This Document",
        "",
        f"- **{total} guidelines** from {codebase} codebase patterns, "
        f"{pr_review} PR review themes ({total_pr_comments} comments), "
        f"and {supplementary} org standards",
        "- Sorted by confidence (highest first within each topic)",
        "- Re-run monthly with `rgguide extract` for updated trends",
        "",
    ])

    if trend_result and (trend_result.improving or trend_result.declining):
        lines.extend([
            "### Trends",
            "",
        ])
        if trend_result.improving:
            lines.append(f"- **Improving:** {', '.join(trend_result.improving)}")
        if trend_result.declining:
            lines.append(f"- **Declining:** {', '.join(trend_result.declining)}")
        lines.append("")

    return "\n".join(lines)
