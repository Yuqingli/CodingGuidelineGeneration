"""Tests for PR miner comment filtering logic."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from rgguide.miners.ado_client import ReviewComment, ReviewThread
from rgguide.miners.pr_miner import PrMiner, MiningResult


@pytest.fixture
def miner():
    """PrMiner with a fake config (no real ADO calls)."""
    from rgguide.miners.ado_client import AdoConfig
    config = AdoConfig(
        org="test.visualstudio.com",
        project="TestProject",
        repo="TestRepo",
        pat="fake-pat",
    )
    return PrMiner(config)


def _make_comment(
    content: str,
    author: str = "Human Reviewer",
    comment_type: str = "text",
    comment_id: int = 1,
    pr_id: int = 100,
) -> ReviewComment:
    return ReviewComment(
        comment_id=comment_id,
        thread_id=1,
        pr_id=pr_id,
        author=author,
        content=content,
        comment_type=comment_type,
        published_date=datetime.now(timezone.utc),
    )


def _make_thread(
    comments: list[ReviewComment],
    status: str = "fixed",
    file_path: str = "/some/file.cpp",
) -> ReviewThread:
    return ReviewThread(
        thread_id=1,
        pr_id=100,
        status=status,
        comments=comments,
        file_path=file_path,
        line_number=10,
    )


class TestCommentFiltering:
    def test_meaningful_comment_passes(self, miner: PrMiner):
        comment = _make_comment("This should use unique_ptr instead of shared_ptr for clarity.")
        assert miner._is_meaningful(comment) is True

    def test_short_comment_filtered(self, miner: PrMiner):
        comment = _make_comment("LGTM")
        assert miner._is_meaningful(comment) is False

    def test_system_comment_filtered(self, miner: PrMiner):
        comment = _make_comment(
            "Build completed successfully with all tests passing",
            comment_type="system",
        )
        assert miner._is_meaningful(comment) is False

    def test_bot_author_filtered(self, miner: PrMiner):
        comment = _make_comment(
            "This is an automated code review finding from the pipeline",
            author="Pipeline Bot",
        )
        assert miner._is_meaningful(comment) is False

    def test_vote_noise_filtered(self, miner: PrMiner):
        comment = _make_comment("voted 10 on the pull request")
        assert miner._is_meaningful(comment) is False

    def test_approval_noise_filtered(self, miner: PrMiner):
        comment = _make_comment("approved this pull request for merge")
        assert miner._is_meaningful(comment) is False


class TestThreadExtraction:
    def test_resolved_thread_extracts(self, miner: PrMiner):
        comment = _make_comment("Consider using RAII pattern here for resource management.")
        thread = _make_thread([comment], status="fixed")
        result = miner._extract_review_comments(thread)
        assert len(result) == 1
        assert result[0].file_path == "/some/file.cpp"
        assert result[0].line_number == 10

    def test_active_thread_skipped(self, miner: PrMiner):
        comment = _make_comment("This is still under discussion and unresolved.")
        thread = _make_thread([comment], status="active")
        result = miner._extract_review_comments(thread)
        assert len(result) == 0

    def test_mixed_comments_in_thread(self, miner: PrMiner):
        comments = [
            _make_comment("The error handling here is inconsistent with the rest of the codebase.", comment_id=1),
            _make_comment("OK", comment_id=2),  # Too short
            _make_comment("Build succeeded", author="Pipeline Bot", comment_id=3),  # Bot
            _make_comment("Good point, I'll fix the error handling pattern.", comment_id=4),
        ]
        thread = _make_thread(comments, status="fixed")
        result = miner._extract_review_comments(thread)
        # Should only get the 2 meaningful human comments
        assert len(result) == 2
        assert result[0].comment_id == 1
        assert result[1].comment_id == 4

    def test_wontfix_thread_extracts(self, miner: PrMiner):
        comment = _make_comment("This naming doesn't follow our convention but it's legacy code.")
        thread = _make_thread([comment], status="wontFix")
        result = miner._extract_review_comments(thread)
        assert len(result) == 1

    def test_bydesign_thread_extracts(self, miner: PrMiner):
        comment = _make_comment("The shared_ptr is intentional here due to shared ownership across threads.")
        thread = _make_thread([comment], status="byDesign")
        result = miner._extract_review_comments(thread)
        assert len(result) == 1
