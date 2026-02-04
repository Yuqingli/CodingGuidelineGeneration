"""CLI interface for rgguide."""

from __future__ import annotations

from pathlib import Path

import click
from rich.console import Console

from rgguide.config import RgGuideConfig

console = Console()


@click.group()
@click.version_option(version="0.1.0")
def cli():
    """RgGuide — Extract coding guidelines from C++ codebases."""
    pass


@cli.command()
@click.option("--repo", required=True, type=click.Path(exists=True), help="Path to repo checkout")
@click.option("--output", default="guidelines", type=click.Path(), help="Output directory")
@click.option("--pr-time-window-days", default=365, type=int, help="PR mining window in days")
@click.option("--ado-org", default=None, help="ADO org URL")
@click.option("--ado-project", default=None, help="ADO project name")
@click.option("--ado-repo", default=None, help="ADO repo name")
@click.option("--supplementary", multiple=True, type=click.Path(), help="Extra docs to include")
@click.option("--no-llm", is_flag=True, help="Skip LLM-assisted analysis")
@click.option("--llm-provider", default=None, type=click.Choice(["claude", "openai"]))
@click.option("--dry-run", is_flag=True, help="Report scope without executing")
@click.option("--config", "config_path", default=".rgguide.toml", type=click.Path())
@click.option("--verbose", is_flag=True, help="Verbose logging")
def extract(
    repo: str,
    output: str,
    pr_time_window_days: int,
    ado_org: str | None,
    ado_project: str | None,
    ado_repo: str | None,
    supplementary: tuple[str, ...],
    no_llm: bool,
    llm_provider: str | None,
    dry_run: bool,
    config_path: str,
    verbose: bool,
):
    """Extract coding guidelines from a C++ codebase."""
    # Load config: TOML file → env vars → CLI overrides
    config = RgGuideConfig.from_toml(Path(config_path))
    config.apply_env()

    # CLI overrides
    config.repo_path = Path(repo)
    config.output_dir = Path(output)
    config.pr_time_window_days = pr_time_window_days
    config.dry_run = dry_run
    config.verbose = verbose
    config.no_llm = no_llm

    if ado_org:
        config.ado_org = ado_org
    if ado_project:
        config.ado_project = ado_project
    if ado_repo:
        config.ado_repo = ado_repo
    if llm_provider:
        config.llm_provider = llm_provider
    if supplementary:
        config.supplementary_paths = list(supplementary)

    # Validate
    errors = config.validate()
    if errors:
        for err in errors:
            console.print(f"[red]Error:[/red] {err}")
        raise SystemExit(1)

    # Ensure output dir exists
    config.output_dir.mkdir(parents=True, exist_ok=True)

    if config.verbose:
        console.print(f"[dim]Repo: {config.repo_path}[/dim]")
        console.print(f"[dim]Output: {config.output_dir}[/dim]")
        console.print(f"[dim]PR window: {config.pr_time_window_days} days[/dim]")

    # Import here to avoid circular imports and speed up --help
    from rgguide.pipeline import run_pipeline

    run_pipeline(config)
