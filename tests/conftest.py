"""Shared pytest fixtures for rgguide tests."""

from __future__ import annotations

from pathlib import Path

import pytest

FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture
def fixtures_dir() -> Path:
    """Path to test fixtures directory."""
    return FIXTURES_DIR


@pytest.fixture
def sample_naming_cpp(fixtures_dir: Path) -> Path:
    return fixtures_dir / "sample_naming.cpp"


@pytest.fixture
def sample_error_cpp(fixtures_dir: Path) -> Path:
    return fixtures_dir / "sample_error_handling.cpp"


@pytest.fixture
def sample_logging_cpp(fixtures_dir: Path) -> Path:
    return fixtures_dir / "sample_logging.cpp"


@pytest.fixture
def sample_test_cpp(fixtures_dir: Path) -> Path:
    return fixtures_dir / "sample_test.cpp"


@pytest.fixture
def sample_interface_h(fixtures_dir: Path) -> Path:
    return fixtures_dir / "sample_interface.h"


@pytest.fixture
def all_fixture_files(fixtures_dir: Path) -> list[Path]:
    """All C++ fixture files."""
    return sorted(fixtures_dir.glob("*.cpp")) + sorted(fixtures_dir.glob("*.h"))


@pytest.fixture
def tmp_repo(tmp_path: Path) -> Path:
    """Create a temporary directory structure mimicking a C++ repo."""
    import subprocess

    # Create directory structure
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "api").mkdir()
    (tmp_path / "src" / "impl").mkdir()
    (tmp_path / "unittest").mkdir()
    (tmp_path / "out" / "build").mkdir(parents=True)

    # Create some C++ files
    (tmp_path / "src" / "api" / "interface.h").write_text("#pragma once\nclass IFoo {};")
    (tmp_path / "src" / "impl" / "foo.cpp").write_text('#include "interface.h"\nvoid foo() {}')
    (tmp_path / "src" / "impl" / "bar.cpp").write_text("void bar() {}")
    (tmp_path / "unittest" / "foo_unittest.cpp").write_text("#include <gtest/gtest.h>")
    (tmp_path / "out" / "build" / "generated.cpp").write_text("// should be excluded")

    # Init git repo
    subprocess.run(["git", "init"], cwd=tmp_path, capture_output=True)
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, capture_output=True)
    subprocess.run(
        ["git", "commit", "-m", "init", "--allow-empty"],
        cwd=tmp_path,
        capture_output=True,
        env={**__import__("os").environ, "GIT_AUTHOR_NAME": "test", "GIT_AUTHOR_EMAIL": "t@t.com",
             "GIT_COMMITTER_NAME": "test", "GIT_COMMITTER_EMAIL": "t@t.com"},
    )

    return tmp_path
