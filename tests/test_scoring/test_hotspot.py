"""Tests for hotspot module."""

from pathlib import Path

from rgguide.scoring.hotspot import HotspotAnalyzer


def test_hotspot_with_git_repo(tmp_repo: Path):
    """Test hotspot analysis on a temporary git repo."""
    analyzer = HotspotAnalyzer(tmp_repo, window_days=365, top_n=10)
    result = analyzer.analyze()

    # Fresh repo with one commit — might have some changes
    assert isinstance(result.top_files, list)
    assert result.analysis_window_days == 365


def test_hotspot_without_git(tmp_path: Path):
    """Test graceful handling of non-git directory."""
    analyzer = HotspotAnalyzer(tmp_path, window_days=365)
    result = analyzer.analyze()
    assert result.top_files == []
    assert result.total_changes == 0


def test_hotspot_relevance_lookup(tmp_repo: Path):
    analyzer = HotspotAnalyzer(tmp_repo)
    result = analyzer.analyze()

    # Non-existent file should return 0.0
    relevance = analyzer.get_hotspot_relevance(Path("nonexistent.cpp"), result)
    assert relevance == 0.0
