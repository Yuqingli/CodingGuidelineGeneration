"""Base analyzer interface and shared data types."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class GuidelineRule:
    """A single extracted coding guideline with evidence."""

    id: str
    category: str
    description: str
    confidence: float  # 0.0 to 1.0
    sample_size: int
    evidence_files: list[str] = field(default_factory=list)
    source: str = "codebase"  # "codebase", "pr_review", "supplementary"
    hotspot_relevance: float = 0.0
    trend: str = ""  # "↑", "↓", "→", or "" (no previous data)
    details: str = ""  # Additional context or examples


class BaseAnalyzer(ABC):
    """Abstract base class for all codebase analyzers."""

    @abstractmethod
    def analyze(self, files: list[Path], **kwargs) -> list[GuidelineRule]:
        """Analyze files and return extracted guideline rules."""
        ...

    @property
    @abstractmethod
    def category(self) -> str:
        """The guideline category this analyzer produces rules for."""
        ...
