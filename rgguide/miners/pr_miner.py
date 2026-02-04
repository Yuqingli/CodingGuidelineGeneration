"""PR review comment mining from Azure DevOps."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

from rgguide.miners.ado_client import AdoClient, AdoConfig, ReviewComment, ReviewThread


@dataclass
class MiningResult:
    """Result of PR comment mining."""
    total_prs: int = 0
    total_threads: int = 0
    total_comments: int = 0
    review_comments: list[ReviewComment] = field(default_factory=list)
    unique_authors: set[str] = field(default_factory=set)
    time_window_days: int = 365


class PrMiner:
    """Mines PR review comments from ADO for guideline extraction."""

    # Comment types to exclude (system/automated noise)
    EXCLUDED_COMMENT_TYPES = {"system", "codeChange"}

    # Authors to exclude (bots, service accounts)
    EXCLUDED_AUTHOR_PATTERNS = [
        "build", "pipeline", "service", "automation",
        "bot", "[bot]", "azure devops",
    ]

    # Content patterns to exclude (auto-generated/noise)
    EXCLUDED_CONTENT_PATTERNS = [
        "voted",
        "approved this pull request",
        "completed pull request",
        "updated the pull request",
        "marked the pull request as",
        "reset all code reviewer votes",
        "has pushed an update",
    ]

    # Minimum comment length to consider meaningful
    MIN_COMMENT_LENGTH = 20

    def __init__(
        self,
        ado_config: AdoConfig,
        time_window_days: int = 365,
        verbose: bool = False,
    ) -> None:
        self.ado_config = ado_config
        self.time_window_days = time_window_days
        self.verbose = verbose

    def mine(self, progress_callback=None) -> MiningResult:
        """Mine review comments from completed PRs.

        Args:
            progress_callback: Optional callable(current, total) for progress updates
        """
        result = MiningResult(time_window_days=self.time_window_days)
        since = datetime.now(timezone.utc) - timedelta(days=self.time_window_days)

        with AdoClient(self.ado_config, verbose=self.verbose) as client:
            # Fetch completed PRs
            prs = client.list_pull_requests(
                status="completed",
                target_branch="refs/heads/main",
                since=since,
            )
            result.total_prs = len(prs)

            if self.verbose:
                print(f"    Found {len(prs)} completed PRs in last {self.time_window_days} days")

            # Fetch threads for each PR
            for i, pr in enumerate(prs):
                if progress_callback:
                    progress_callback(i + 1, len(prs))

                threads = client.get_pr_threads(pr.pr_id)
                result.total_threads += len(threads)

                for thread in threads:
                    comments = self._extract_review_comments(thread)
                    result.review_comments.extend(comments)
                    result.total_comments += len(comments)

                    for c in comments:
                        if c.author:
                            result.unique_authors.add(c.author)

        if self.verbose:
            print(f"    Extracted {result.total_comments} review comments from {result.total_threads} threads")
            print(f"    {len(result.unique_authors)} unique reviewers")

        return result

    def _extract_review_comments(self, thread: ReviewThread) -> list[ReviewComment]:
        """Extract meaningful review comments from a thread.

        Filters out:
        - System/automated comments
        - Bot authors
        - Very short comments
        - Status update noise
        - Only keeps resolved/fixed threads (these represent enforced standards)
        """
        # Only consider threads that were resolved — these represent
        # review feedback that was actually acted upon
        if thread.status not in ("fixed", "closed", "byDesign", "wontFix"):
            return []

        meaningful = []

        for comment in thread.comments:
            if not self._is_meaningful(comment):
                continue

            # Enrich with thread-level file context
            if not comment.file_path and thread.file_path:
                comment.file_path = thread.file_path
            if not comment.line_number and thread.line_number:
                comment.line_number = thread.line_number

            meaningful.append(comment)

        return meaningful

    def _is_meaningful(self, comment: ReviewComment) -> bool:
        """Check if a comment is meaningful (not noise)."""
        # Filter by type
        if comment.comment_type in self.EXCLUDED_COMMENT_TYPES:
            return False

        # Filter by content length
        content = (comment.content or "").strip()
        if len(content) < self.MIN_COMMENT_LENGTH:
            return False

        # Filter by author (bots)
        author_lower = (comment.author or "").lower()
        for pattern in self.EXCLUDED_AUTHOR_PATTERNS:
            if pattern in author_lower:
                return False

        # Filter by content patterns (noise)
        content_lower = content.lower()
        for pattern in self.EXCLUDED_CONTENT_PATTERNS:
            if content_lower.startswith(pattern):
                return False

        return True
