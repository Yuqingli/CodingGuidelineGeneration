"""Tests for file_scanner module."""

from pathlib import Path

from rgguide.parsing.file_scanner import FileScanner


def test_scan_discovers_cpp_files(tmp_repo: Path):
    scanner = FileScanner(tmp_repo, sample_size=100)
    result = scanner.scan()

    assert result.total_files >= 3  # at least our 3 source + 1 test file
    assert len(result.source_files) >= 2  # interface.h, foo.cpp, bar.cpp
    assert len(result.test_files) >= 1  # foo_unittest.cpp


def test_scan_excludes_build_dirs(tmp_repo: Path):
    scanner = FileScanner(tmp_repo, sample_size=100)
    result = scanner.scan()

    for f in result.all_files:
        assert "out" not in f.parts
        assert "build" not in f.parts


def test_scan_deterministic_sampling(tmp_repo: Path):
    """Same repo state should produce same sample (FR-022 idempotency)."""
    scanner = FileScanner(tmp_repo, sample_size=100)
    result1 = scanner.scan()
    result2 = scanner.scan()

    assert result1.sampling_seed == result2.sampling_seed
    assert result1.sampled_files == result2.sampled_files


def test_scan_separates_test_files(tmp_repo: Path):
    scanner = FileScanner(tmp_repo, sample_size=100)
    result = scanner.scan()

    # Test files should not be in source_files
    test_names = {f.name for f in result.test_files}
    source_names = {f.name for f in result.source_files}
    assert not test_names & source_names

    # unittest file should be in test_files
    assert any("unittest" in f.name for f in result.test_files)
