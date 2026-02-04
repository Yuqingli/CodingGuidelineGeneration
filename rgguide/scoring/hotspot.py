"""Git log-based hotspot analysis for identifying frequently changed files."""

from __future__ import annotations

import subprocess
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from rgguide.parsing.file_scanner import CPP_EXTENSIONS


@dataclass
class HotspotFile:
    """A file ranked by change frequency."""

    path: Path
    change_count: int
    normalized_score: float = 0.0  # 0.0 to 1.0


@dataclass
class HotspotResult:
    """Result of hotspot analysis."""

    top_files: list[HotspotFile] = field(default_factory=list)
    total_changes: int = 0
    max_changes: int = 0
    analysis_window_days: int = 365


class HotspotAnalyzer:
    """Analyze git log to identify frequently changed files."""

    def __init__(self, repo_path: Path, window_days: int = 365, top_n: int = 200):
        self.repo_path = repo_path
        self.window_days = window_days
        self.top_n = top_n

    def analyze(self) -> HotspotResult:
        """Run hotspot analysis on the repository."""
        result = HotspotResult(analysis_window_days=self.window_days)

        change_counts = self._get_change_counts()
        if not change_counts:
            return result

        # Filter to C++ files only
        cpp_counts = {
            path: count
            for path, count in change_counts.items()
            if Path(path).suffix.lower() in CPP_EXTENSIONS
        }

        if not cpp_counts:
            return result

        max_count = max(cpp_counts.values())
        result.max_changes = max_count
        result.total_changes = sum(cpp_counts.values())

        # Sort by count descending, take top N
        sorted_files = sorted(cpp_counts.items(), key=lambda x: x[1], reverse=True)

        for path_str, count in sorted_files[: self.top_n]:
            normalized = count / max_count if max_count > 0 else 0.0
            result.top_files.append(
                HotspotFile(
                    path=Path(path_str),
                    change_count=count,
                    normalized_score=normalized,
                )
            )

        return result

    def _get_change_counts(self) -> Counter[str]:
        """Parse git log to count per-file changes."""
        try:
            cmd = [
                "git",
                "log",
                "--name-only",
                "--pretty=format:",
                f"--since={self.window_days} days ago",
                "--diff-filter=AMRC",  # Added, Modified, Renamed, Copied
            ]
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                cwd=self.repo_path,
                timeout=60,
            )

            if result.returncode != 0:
                return Counter()

            counts: Counter[str] = Counter()
            for line in result.stdout.splitlines():
                line = line.strip()
                if line:
                    counts[line] += 1

            return counts

        except (subprocess.TimeoutExpired, FileNotFoundError):
            return Counter()

    def get_hotspot_relevance(self, file_path: Path, hotspot_result: HotspotResult) -> float:
        """Get the hotspot relevance score for a given file (0.0 to 1.0)."""
        rel_path = str(file_path)
        for hf in hotspot_result.top_files:
            if str(hf.path) == rel_path:
                return hf.normalized_score
        return 0.0
