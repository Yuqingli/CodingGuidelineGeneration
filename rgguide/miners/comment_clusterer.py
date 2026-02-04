"""Cluster PR review comments into guideline theme categories."""

from __future__ import annotations

import csv
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from rgguide.analyzers.base import GuidelineRule
from rgguide.miners.ado_client import ReviewComment


# ── Theme definitions ──────────────────────────────────────────────

@dataclass
class CommentCluster:
    """A cluster of review comments grouped by theme."""
    theme: str
    display_name: str
    comments: list[ReviewComment] = field(default_factory=list)
    sub_themes: dict[str, int] = field(default_factory=dict)

    @property
    def frequency(self) -> int:
        return len(self.comments)

    @property
    def representative_examples(self) -> list[str]:
        """Return top 5 representative comment texts."""
        # Pick longest/most detailed comments as examples
        sorted_comments = sorted(
            self.comments, key=lambda c: len(c.content), reverse=True
        )
        return [c.content[:300] for c in sorted_comments[:5]]


# Theme classification rules: (theme_key, display_name, patterns)
THEME_RULES: list[tuple[str, str, list[str]]] = [
    (
        "naming",
        "Naming Conventions",
        [
            r"\bnam(e|ing)\b", r"\brename\b", r"\bcamelCase\b",
            r"\bPascalCase\b", r"\bsnake_case\b", r"\bprefix\b",
            r"\bsuffix\b", r"\btypo\b", r"\bspelling\b",
            r"\bvariable name\b", r"\bfunction name\b", r"\bclass name\b",
        ],
    ),
    (
        "error_handling",
        "Error Handling",
        [
            r"\berror\s*handl", r"\bexception\b", r"\btry\b.*\bcatch\b",
            r"\bHRESULT\b", r"\bthrow\b", r"\berror\s*code\b",
            r"\bfail(ure|ed)?\b.*\bhandl", r"\breturn\s*code\b",
            r"\berror\s*message\b", r"\bgraceful\b",
        ],
    ),
    (
        "performance",
        "Performance",
        [
            r"\bperformance\b", r"\befficiency\b", r"\boptimiz",
            r"\boverhead\b", r"\bmemory\b.*\bleak\b", r"\bcache\b",
            r"\blatency\b", r"\bbottleneck\b", r"\bprofile\b",
            r"\bO\(n\b", r"\bcomplexity\b", r"\bstd::move\b",
            r"\bcopy\b.*\bavoid\b", r"\bunnecessary\s*cop",
        ],
    ),
    (
        "architecture",
        "Architecture & Design",
        [
            r"\barchitect", r"\bdesign\s*pattern\b", r"\babstract",
            r"\binterface\b", r"\bdecouple\b", r"\bseparation\b",
            r"\bsingle\s*responsib", r"\bSOLID\b", r"\bdependency\b",
            r"\brefactor\b", r"\bmodular\b", r"\bencapsulat",
        ],
    ),
    (
        "testing",
        "Testing",
        [
            r"\btest\b", r"\bunittest\b", r"\bunit\s*test\b",
            r"\bmock\b", r"\bfixture\b", r"\bassert\b",
            r"\bcoverage\b", r"\bGTest\b", r"\bTEST_F\b",
            r"\bEXPECT_\b", r"\bASSERT_\b", r"\btest\s*case\b",
        ],
    ),
    (
        "logging",
        "Logging & Observability",
        [
            r"\blog(ging)?\b", r"\btrace\b", r"\btelemetry\b",
            r"\bobservab", r"\bmetric\b", r"\bspan\b",
            r"\bLOG_\b", r"\bTRACE_\b", r"\blog\s*level\b",
            r"\blog\s*message\b",
        ],
    ),
    (
        "style",
        "Code Style",
        [
            r"\bstyle\b", r"\bformat(ting)?\b", r"\bindent",
            r"\bwhitespace\b", r"\bbrace\b", r"\bparenthes",
            r"\bline\s*length\b", r"\bclang-format\b",
            r"\bconsisten(t|cy)\b.*\bstyle\b",
        ],
    ),
    (
        "documentation",
        "Documentation",
        [
            r"\bdoc(ument)?\b", r"\bcomment\b", r"\bREADME\b",
            r"\bdoxygen\b", r"\bexplain\b", r"\bdescri(be|ption)\b",
            r"\bTODO\b", r"\bFIXME\b", r"\bclarity\b",
        ],
    ),
    (
        "security",
        "Security",
        [
            r"\bsecur(ity|e)\b", r"\bvulnerab", r"\bauth(entic|oriz)",
            r"\bencrypt", r"\bsaniti[sz]", r"\binject(ion)?\b",
            r"\bpermission\b", r"\baccess\s*control\b",
            r"\bsecret\b", r"\bcredential\b",
        ],
    ),
    (
        "concurrency",
        "Concurrency & Threading",
        [
            r"\bthread\b", r"\bconcurren", r"\bmutex\b",
            r"\block\b.*\bread\b|\bread\b.*\block\b",
            r"\brace\s*condition\b", r"\bdeadlock\b",
            r"\batomic\b", r"\basync\b", r"\bparallel\b",
        ],
    ),
    (
        "memory",
        "Memory Management",
        [
            r"\bmemory\b", r"\bsmart\s*pointer\b", r"\bunique_ptr\b",
            r"\bshared_ptr\b", r"\bnew\b.*\bdelete\b",
            r"\bleak\b", r"\bownership\b", r"\bRAII\b",
            r"\bresource\b.*\bmanag",
        ],
    ),
]


class CommentClusterer:
    """Cluster review comments into theme-based categories."""

    def __init__(self, verbose: bool = False) -> None:
        self.verbose = verbose
        # Compile regex patterns
        self._compiled_rules: list[tuple[str, str, list[re.Pattern]]] = []
        for key, display, patterns in THEME_RULES:
            compiled = [re.compile(p, re.IGNORECASE) for p in patterns]
            self._compiled_rules.append((key, display, compiled))

    def cluster(self, comments: list[ReviewComment]) -> list[CommentCluster]:
        """Cluster comments by theme using regex classification.

        Each comment can match multiple themes (added to each).
        Comments matching no theme go into "other".
        """
        clusters: dict[str, CommentCluster] = {}

        # Initialize all theme clusters
        for key, display, _ in self._compiled_rules:
            clusters[key] = CommentCluster(theme=key, display_name=display)
        clusters["other"] = CommentCluster(theme="other", display_name="Other Review Feedback")

        unclassified = 0

        for comment in comments:
            content = comment.content or ""
            matched_themes = []

            for key, display, patterns in self._compiled_rules:
                for pattern in patterns:
                    if pattern.search(content):
                        matched_themes.append(key)
                        break  # One match per theme is enough

            if not matched_themes:
                clusters["other"].comments.append(comment)
                unclassified += 1
            else:
                for theme in matched_themes:
                    clusters[theme].comments.append(comment)

        # Remove empty clusters
        active = {k: v for k, v in clusters.items() if v.frequency > 0}

        if self.verbose:
            total = len(comments)
            classified = total - unclassified
            print(f"    Classified {classified}/{total} comments ({unclassified} unclassified)")
            for key, cluster in sorted(active.items(), key=lambda x: -x[1].frequency):
                print(f"      {cluster.display_name}: {cluster.frequency} comments")

        return list(active.values())

    def clusters_to_rules(self, clusters: list[CommentCluster], min_frequency: int = 3) -> list[GuidelineRule]:
        """Convert comment clusters into GuidelineRule objects for the pipeline.

        Only creates rules for themes with enough comments to be meaningful.
        """
        rules = []

        for cluster in clusters:
            if cluster.theme == "other":
                continue  # Skip unclassified bucket
            if cluster.frequency < min_frequency:
                continue

            # Confidence based on frequency relative to total
            # More comments = higher confidence that this is a real concern
            confidence = min(1.0, cluster.frequency / 20.0)  # 20+ comments = 100%

            # Build evidence from representative examples
            evidence = []
            for comment in cluster.comments[:5]:
                if comment.file_path:
                    evidence.append(
                        f"{comment.file_path}:{comment.line_number} (PR #{comment.pr_id})"
                    )

            # Create description from sub-themes or frequency
            top_authors = Counter(c.author for c in cluster.comments).most_common(3)
            author_note = ", ".join(f"{a} ({n})" for a, n in top_authors)

            rule = GuidelineRule(
                id=f"pr-{cluster.theme}-001",
                category="PR Review Standards",
                description=(
                    f"Reviewers frequently comment on {cluster.display_name.lower()} "
                    f"({cluster.frequency} comments in reviewed PRs)"
                ),
                confidence=confidence,
                sample_size=cluster.frequency,
                evidence_files=evidence,
                source="pr_review",
                details=f"Top reviewers: {author_note}. Example: {cluster.representative_examples[0][:150]}..." if cluster.representative_examples else "",
            )
            rules.append(rule)

        return rules

    def write_validation_csv(
        self,
        comments: list[ReviewComment],
        clusters: list[CommentCluster],
        output_path: Path,
    ) -> None:
        """Write clustering validation CSV for quality review (T028).

        Columns: comment_id, comment_text, predicted_category, pr_id, confidence
        """
        # Build reverse lookup: comment_id -> themes
        comment_themes: dict[int, list[str]] = defaultdict(list)
        for cluster in clusters:
            for comment in cluster.comments:
                comment_themes[comment.comment_id].append(cluster.theme)

        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                "comment_id", "comment_text", "predicted_category",
                "pr_id", "file_path", "author",
            ])

            for comment in comments:
                themes = comment_themes.get(comment.comment_id, ["unclassified"])
                # Truncate long comments for readability
                text = (comment.content or "")[:500].replace("\n", " ").replace("\r", "")
                writer.writerow([
                    comment.comment_id,
                    text,
                    "|".join(themes),
                    comment.pr_id,
                    comment.file_path,
                    comment.author,
                ])

        if self.verbose:
            print(f"    Wrote validation CSV: {output_path} ({len(comments)} rows)")
