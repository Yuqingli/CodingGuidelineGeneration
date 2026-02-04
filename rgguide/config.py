"""Configuration loading and management for rgguide."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field
from pathlib import Path

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib


@dataclass
class RgGuideConfig:
    """Central configuration for rgguide."""

    # Required
    repo_path: Path = field(default_factory=lambda: Path("."))

    # Output
    output_dir: Path = field(default_factory=lambda: Path("guidelines"))

    # ADO settings
    ado_org: str = "msdata.visualstudio.com"
    ado_project: str = "Database Systems"
    ado_repo: str = "RgManager"
    ado_pat: str = ""

    # Analysis settings
    pr_time_window_days: int = 365
    hotspot_top_n: int = 200
    sample_size: int = 500
    min_confidence: float = 0.5

    # LLM settings
    no_llm: bool = False
    llm_provider: str = "claude"
    llm_token: str = ""

    # Modes
    dry_run: bool = False
    verbose: bool = False

    # Supplementary sources
    supplementary_paths: list[str] = field(default_factory=list)

    # Rule ignore list
    ignore_rules: list[str] = field(default_factory=list)

    @classmethod
    def from_toml(cls, path: Path) -> RgGuideConfig:
        """Load config from a TOML file."""
        if not path.exists():
            return cls()

        with open(path, "rb") as f:
            data = tomllib.load(f)

        config = cls()

        # ADO section
        ado = data.get("ado", {})
        if "org" in ado:
            config.ado_org = ado["org"]
        if "project" in ado:
            config.ado_project = ado["project"]
        if "repo" in ado:
            config.ado_repo = ado["repo"]

        # Analysis section
        analysis = data.get("analysis", {})
        if "pr_time_window_days" in analysis:
            config.pr_time_window_days = analysis["pr_time_window_days"]
        if "hotspot_top_n" in analysis:
            config.hotspot_top_n = analysis["hotspot_top_n"]
        if "sample_size" in analysis:
            config.sample_size = analysis["sample_size"]

        # Output section
        output = data.get("output", {})
        if "min_confidence" in output:
            config.min_confidence = output["min_confidence"]

        # Rules section
        rules = data.get("rules", {})
        if "ignore" in rules:
            config.ignore_rules = rules["ignore"]

        return config

    def apply_env(self) -> None:
        """Apply environment variable overrides."""
        if pat := os.environ.get("AZURE_DEVOPS_EXT_PAT"):
            self.ado_pat = pat
        if token := os.environ.get("CLAUDE_OAUTH_TOKEN"):
            self.llm_token = token
        if provider := os.environ.get("RGGUIDE_LLM_PROVIDER"):
            self.llm_provider = provider

    def validate(self) -> list[str]:
        """Validate config and return list of errors."""
        errors = []
        if not self.repo_path.exists():
            errors.append(f"Repository path does not exist: {self.repo_path}")
        if self.pr_time_window_days < 1:
            errors.append("PR time window must be at least 1 day")
        if self.sample_size < 10:
            errors.append("Sample size must be at least 10")
        return errors
