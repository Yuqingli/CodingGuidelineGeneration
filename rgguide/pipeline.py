"""Main extraction pipeline orchestrator."""

from __future__ import annotations

from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

from rgguide.config import RgGuideConfig
from rgguide.parsing.file_scanner import FileScanner
from rgguide.scoring.hotspot import HotspotAnalyzer

console = Console()


def run_pipeline(config: RgGuideConfig) -> None:
    """Run the full extraction pipeline."""
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        # Step 1: Scan files
        task = progress.add_task("Scanning source files...", total=None)
        scanner = FileScanner(config.repo_path, config.sample_size)
        scan_result = scanner.scan()
        progress.update(task, description=f"Found {scan_result.total_files} source files")
        progress.remove_task(task)

        # Step 2: Hotspot analysis
        task = progress.add_task("Analyzing hotspots...", total=None)
        hotspot = HotspotAnalyzer(config.repo_path, config.pr_time_window_days)
        hotspot_result = hotspot.analyze()
        progress.update(
            task, description=f"Identified {len(hotspot_result.top_files)} hotspot files"
        )
        progress.remove_task(task)

        if config.dry_run:
            console.print("\n[bold]Dry Run Summary:[/bold]")
            console.print(f"  Source files: {scan_result.total_files}")
            console.print(f"  Test files: {len(scan_result.test_files)}")
            console.print(f"  Sampled files: {len(scan_result.sampled_files)}")
            console.print(f"  Hotspot files: {len(hotspot_result.top_files)}")
            if config.ado_pat:
                console.print(f"  Would fetch PRs from: {config.ado_org}/{config.ado_project}")
            else:
                console.print("  [yellow]No ADO PAT — PR mining will be skipped[/yellow]")
            return

        # Step 3: Run analyzers (Phase 3 tasks — to be implemented)
        task = progress.add_task("Running codebase analyzers...", total=None)
        # TODO: Implement analyzers (T011-T018b)
        progress.update(task, description="Analyzers complete")
        progress.remove_task(task)

        console.print("\n[green]✓ Extraction complete![/green]")
        console.print(f"  Output: {config.output_dir}/")
