"""Tests for comment clustering into guideline themes."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from rgguide.miners.ado_client import ReviewComment
from rgguide.miners.comment_clusterer import CommentClusterer


def _comment(content: str, comment_id: int = 1, pr_id: int = 100, author: str = "Reviewer") -> ReviewComment:
    return ReviewComment(
        comment_id=comment_id,
        thread_id=1,
        pr_id=pr_id,
        author=author,
        content=content,
        comment_type="text",
        published_date=datetime.now(timezone.utc),
        file_path="/some/file.cpp",
        line_number=10,
    )


class TestClusterClassification:
    def test_naming_comment(self):
        clusterer = CommentClusterer()
        comments = [_comment("This variable name should follow snake_case convention.")]
        clusters = clusterer.cluster(comments)
        themes = {c.theme for c in clusters if c.frequency > 0}
        assert "naming" in themes

    def test_error_handling_comment(self):
        clusterer = CommentClusterer()
        comments = [_comment("The error handling here should use try/catch with specific exception types.")]
        clusters = clusterer.cluster(comments)
        themes = {c.theme for c in clusters if c.frequency > 0}
        assert "error_handling" in themes

    def test_performance_comment(self):
        clusterer = CommentClusterer()
        comments = [_comment("Consider using std::move here to avoid unnecessary copy overhead.")]
        clusters = clusterer.cluster(comments)
        themes = {c.theme for c in clusters if c.frequency > 0}
        assert "performance" in themes

    def test_testing_comment(self):
        clusterer = CommentClusterer()
        comments = [_comment("We should add a unit test for this edge case using TEST_F fixture.")]
        clusters = clusterer.cluster(comments)
        themes = {c.theme for c in clusters if c.frequency > 0}
        assert "testing" in themes

    def test_memory_comment(self):
        clusterer = CommentClusterer()
        comments = [_comment("Use unique_ptr for ownership here, raw new/delete is not RAII-safe.")]
        clusters = clusterer.cluster(comments)
        themes = {c.theme for c in clusters if c.frequency > 0}
        assert "memory" in themes

    def test_unclassified_goes_to_other(self):
        clusterer = CommentClusterer()
        comments = [_comment("The weather is nice today, completely unrelated to code.")]
        clusters = clusterer.cluster(comments)
        other = [c for c in clusters if c.theme == "other"]
        assert len(other) == 1
        assert other[0].frequency == 1

    def test_multi_theme_comment(self):
        clusterer = CommentClusterer()
        comments = [
            _comment("This error handling test should check for specific HRESULT codes.", comment_id=1)
        ]
        clusters = clusterer.cluster(comments)
        # Should match both error_handling and testing
        matched = {c.theme for c in clusters if c.frequency > 0}
        assert "error_handling" in matched
        assert "testing" in matched


class TestClustersToRules:
    def test_sufficient_frequency_creates_rule(self):
        clusterer = CommentClusterer()
        comments = [
            _comment(f"This naming is inconsistent with our convention (comment {i})", comment_id=i, author=f"Reviewer{i%3}")
            for i in range(5)
        ]
        clusters = clusterer.cluster(comments)
        rules = clusterer.clusters_to_rules(clusters, min_frequency=3)
        assert len(rules) >= 1
        rule = rules[0]
        assert rule.source == "pr_review"
        assert rule.category == "PR Review Standards"
        assert rule.sample_size >= 5

    def test_insufficient_frequency_no_rule(self):
        clusterer = CommentClusterer()
        comments = [_comment("Memory leak detected in this code section.")]
        clusters = clusterer.cluster(comments)
        rules = clusterer.clusters_to_rules(clusters, min_frequency=3)
        assert len(rules) == 0

    def test_other_cluster_excluded(self):
        clusterer = CommentClusterer()
        comments = [
            _comment(f"Random unrelated comment number {i}", comment_id=i)
            for i in range(10)
        ]
        clusters = clusterer.cluster(comments)
        rules = clusterer.clusters_to_rules(clusters, min_frequency=1)
        # "other" theme should not produce rules
        assert all("other" not in r.id for r in rules)


class TestValidationCsv:
    def test_writes_csv(self, tmp_path: Path):
        clusterer = CommentClusterer()
        comments = [
            _comment("Fix the naming convention here", comment_id=1),
            _comment("Add error handling for null case", comment_id=2),
        ]
        clusters = clusterer.cluster(comments)
        csv_path = tmp_path / "validation.csv"
        clusterer.write_validation_csv(comments, clusters, csv_path)
        assert csv_path.exists()

        content = csv_path.read_text(encoding="utf-8")
        lines = content.strip().split("\n")
        assert len(lines) == 3  # header + 2 rows
        assert "comment_id" in lines[0]
        assert "predicted_category" in lines[0]
