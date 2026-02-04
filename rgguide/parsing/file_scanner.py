"""File discovery, filtering, and deterministic sampling for C++ codebases."""

from __future__ import annotations

import hashlib
import random
import subprocess
from dataclasses import dataclass, field
from pathlib import Path


# Directories to exclude from main source scan
EXCLUDE_DIRS = {"out", "build", "dummy_cpp_files", ".git", "node_modules", "__pycache__"}

# Extensions to include
CPP_EXTENSIONS = {".cpp", ".h", ".hpp", ".cc", ".cxx", ".hxx"}

# Patterns that indicate test files
TEST_DIR_PATTERNS = {"unittest", "test", "integration_tests", "tests"}


@dataclass
class ScanResult:
    """Result of scanning a repository."""

    all_files: list[Path] = field(default_factory=list)
    test_files: list[Path] = field(default_factory=list)
    source_files: list[Path] = field(default_factory=list)  # non-test
    sampled_files: list[Path] = field(default_factory=list)
    sampling_seed: str = ""
    total_files: int = 0


class FileScanner:
    """Discover and sample C++ source files with deterministic sampling."""

    def __init__(self, repo_path: Path, sample_size: int = 500):
        self.repo_path = repo_path
        self.sample_size = sample_size

    def scan(self) -> ScanResult:
        """Scan the repository and return categorized file lists."""
        result = ScanResult()

        # Discover all C++ files
        all_files = self._discover_files()
        result.all_files = sorted(all_files)
        result.total_files = len(all_files)

        # Separate test files from source files
        for f in result.all_files:
            if self._is_test_file(f):
                result.test_files.append(f)
            else:
                result.source_files.append(f)

        # Deterministic sampling
        result.sampling_seed = self._compute_seed()
        result.sampled_files = self._sample(result.source_files, result.sampling_seed)

        return result

    def _discover_files(self) -> list[Path]:
        """Walk the repo and find all C++ source files, excluding build artifacts."""
        files = []
        for path in self.repo_path.rglob("*"):
            if not path.is_file():
                continue
            if path.suffix.lower() not in CPP_EXTENSIONS:
                continue
            # Check if any parent directory is excluded
            if self._should_exclude(path):
                continue
            files.append(path)
        return files

    def _should_exclude(self, path: Path) -> bool:
        """Check if a file should be excluded based on its directory path."""
        rel = path.relative_to(self.repo_path)
        parts = set(rel.parts[:-1])  # directory parts only
        return bool(parts & EXCLUDE_DIRS)

    def _is_test_file(self, path: Path) -> bool:
        """Determine if a file is a test file based on directory patterns."""
        rel = path.relative_to(self.repo_path)
        parts = set(rel.parts[:-1])
        return bool(parts & TEST_DIR_PATTERNS)

    def _compute_seed(self) -> str:
        """Compute a deterministic seed from HEAD commit hash + sorted file paths."""
        # Get HEAD commit hash
        try:
            result = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                capture_output=True,
                text=True,
                cwd=self.repo_path,
                timeout=10,
            )
            commit_hash = result.stdout.strip() if result.returncode == 0 else "no-git"
        except (subprocess.TimeoutExpired, FileNotFoundError):
            commit_hash = "no-git"

        # Hash commit + sorted file paths for deterministic seed
        hasher = hashlib.sha256()
        hasher.update(commit_hash.encode())
        for f in sorted(self._discover_files()):
            hasher.update(str(f.relative_to(self.repo_path)).encode())
        return hasher.hexdigest()[:16]

    def _sample(self, files: list[Path], seed: str) -> list[Path]:
        """Deterministically sample files using the given seed."""
        if len(files) <= self.sample_size:
            return list(files)

        rng = random.Random(seed)
        return sorted(rng.sample(files, self.sample_size))
