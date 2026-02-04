"""Main extraction pipeline orchestrator."""

from __future__ import annotations

import sys
from pathlib import Path

from rgguide.analyzers.base import GuidelineRule
from rgguide.config import RgGuideConfig
from rgguide.parsing.cpp_parser import CppParser
from rgguide.parsing.file_scanner import FileScanner
from rgguide.scoring.hotspot import HotspotAnalyzer


def _print(msg: str) -> None:
    """Print with safe encoding for Windows."""
    try:
        print(msg)
    except UnicodeEncodeError:
        print(msg.encode("ascii", errors="replace").decode())


def run_pipeline(config: RgGuideConfig) -> None:
    """Run the full extraction pipeline."""
    total_steps = 8 if config.ado_pat and not config.no_llm else (7 if config.ado_pat else 6)
    step = 0

    def _step(label: str) -> None:
        nonlocal step
        step += 1
        _print(f"  [{step}/{total_steps}] {label}")

    # Step 1: Scan files
    _step("Scanning source files...")
    scanner = FileScanner(config.repo_path, config.sample_size)
    scan_result = scanner.scan()
    _print(f"    -> {scan_result.total_files} source files, {len(scan_result.test_files)} test files, {len(scan_result.sampled_files)} sampled")

    # Step 2: Hotspot analysis
    _step("Analyzing hotspots...")
    hotspot_analyzer = HotspotAnalyzer(
        config.repo_path, config.pr_time_window_days, config.hotspot_top_n
    )
    hotspot_result = hotspot_analyzer.analyze()
    _print(f"    -> {len(hotspot_result.top_files)} hotspot files identified")

    if config.dry_run:
        _print("\nDry Run Summary:")
        _print(f"  Source files: {scan_result.total_files}")
        _print(f"  Test files: {len(scan_result.test_files)}")
        _print(f"  Sampled files: {len(scan_result.sampled_files)}")
        _print(f"  Hotspot files: {len(hotspot_result.top_files)}")
        if config.ado_pat:
            _print(f"  Would fetch PRs from: {config.ado_org}/{config.ado_project}")
        else:
            _print("  No ADO PAT -- PR mining will be skipped")
        return

    # Step 3: Run analyzers
    _step("Running codebase analyzers...")
    parser = CppParser()
    all_rules: list[GuidelineRule] = []

    from rgguide.analyzers.naming import NamingAnalyzer
    from rgguide.analyzers.error_handling import ErrorHandlingAnalyzer
    from rgguide.analyzers.logging_patterns import LoggingAnalyzer
    from rgguide.analyzers.testing import TestingAnalyzer
    from rgguide.analyzers.structure import StructureAnalyzer
    from rgguide.analyzers.abstractions import AbstractionsAnalyzer
    from rgguide.analyzers.includes import IncludesAnalyzer
    from rgguide.analyzers.memory_management import MemoryManagementAnalyzer

    analyzers = [
        ("Naming", NamingAnalyzer(parser)),
        ("Error Handling", ErrorHandlingAnalyzer(parser)),
        ("Logging", LoggingAnalyzer()),
        ("Includes", IncludesAnalyzer(parser)),
        ("Memory Mgmt", MemoryManagementAnalyzer()),
        ("Abstractions", AbstractionsAnalyzer(parser)),
        ("Structure", StructureAnalyzer()),
    ]

    source_files = scan_result.sampled_files or scan_result.source_files
    for name, analyzer in analyzers:
        try:
            rules = analyzer.analyze(source_files, repo_path=config.repo_path)
            all_rules.extend(rules)
            _print(f"    -> {name}: {len(rules)} rules")
        except Exception as e:
            _print(f"    -> {name}: FAILED ({e})")

    # Run testing analyzer on test files
    _step("Analyzing test patterns...")
    testing_analyzer = TestingAnalyzer()
    try:
        test_rules = testing_analyzer.analyze(scan_result.test_files)
        all_rules.extend(test_rules)
        _print(f"    -> Testing: {len(test_rules)} rules")
    except Exception as e:
        _print(f"    -> Testing: FAILED ({e})")

    # Step 5: PR comment mining (if ADO PAT available)
    if config.ado_pat:
        _step("Mining PR review comments...")
        try:
            from rgguide.miners.ado_client import AdoConfig
            from rgguide.miners.pr_miner import PrMiner
            from rgguide.miners.comment_clusterer import CommentClusterer

            ado_config = AdoConfig(
                org=config.ado_org,
                project=config.ado_project,
                repo=config.ado_repo,
                pat=config.ado_pat,
                cache_dir=config.output_dir / ".rgguide-cache",
            )

            miner = PrMiner(ado_config, config.pr_time_window_days, verbose=config.verbose)
            mining_result = miner.mine(
                progress_callback=lambda cur, tot: (
                    _print(f"    -> PR {cur}/{tot}...") if cur % 25 == 0 else None
                )
            )
            _print(f"    -> {mining_result.total_prs} PRs, {mining_result.total_comments} review comments, {len(mining_result.unique_authors)} reviewers")

            if mining_result.review_comments:
                clusterer = CommentClusterer(verbose=config.verbose)
                clusters = clusterer.cluster(mining_result.review_comments)

                # Write validation CSV
                csv_path = config.output_dir / "reviews" / "clustering-validation.csv"
                clusterer.write_validation_csv(
                    mining_result.review_comments, clusters, csv_path
                )
                _print(f"    -> Validation CSV: {csv_path}")

                # Convert clusters to rules
                pr_rules = clusterer.clusters_to_rules(clusters, min_frequency=3)
                all_rules.extend(pr_rules)
                _print(f"    -> {len(pr_rules)} PR review guidelines extracted")
            else:
                _print("    -> No review comments found (check PAT permissions)")

        except Exception as e:
            _print(f"    -> PR mining FAILED: {e}")
            if config.verbose:
                import traceback
                traceback.print_exc()

    # Step 6: Apply hotspot weighting and scoring
    _step("Computing confidence scores...")
    from rgguide.scoring.confidence import apply_hotspot_weighting, sort_rules, filter_rules

    all_rules = apply_hotspot_weighting(all_rules, hotspot_result)
    all_rules = sort_rules(all_rules)
    all_rules = filter_rules(all_rules, config.min_confidence, config.ignore_rules)
    _print(f"    -> {len(all_rules)} rules after filtering (min confidence: {config.min_confidence:.0%})")

    # Step 7: Generate hotspot report
    hotspot_md = _build_hotspot_report(hotspot_result)

    # Step 8: Write outputs
    _step("Writing output files...")
    from rgguide.output.guideline_builder import write_outputs

    write_outputs(config.output_dir, all_rules, scan_result.sampling_seed, hotspot_md)

    # Count sources
    codebase_rules = sum(1 for r in all_rules if r.source == "codebase")
    pr_rules = sum(1 for r in all_rules if r.source == "pr_review")

    _print(f"\nExtraction complete!")
    _print(f"  {config.output_dir}/coding-guidelines.md")
    _print(f"  {config.output_dir}/confidence-report.json")
    _print(f"  {config.output_dir}/hotspot-report.md")
    if pr_rules:
        _print(f"  {config.output_dir}/reviews/clustering-validation.csv")
    _print(f"  {len(all_rules)} guidelines extracted ({codebase_rules} codebase, {pr_rules} PR review)")


def _build_hotspot_report(hotspot_result) -> str:
    """Build hotspot-report.md content."""
    lines = [
        "# Hotspot Report",
        "",
        f"*Files most frequently changed in the past {hotspot_result.analysis_window_days} days*",
        "",
        "| Rank | File | Changes | Score |",
        "|------|------|---------|-------|",
    ]
    for i, hf in enumerate(hotspot_result.top_files[:50], 1):
        score_pct = f"{hf.normalized_score:.0%}"
        lines.append(f"| {i} | `{hf.path}` | {hf.change_count} | {score_pct} |")

    lines.extend([
        "",
        f"**Total files tracked:** {len(hotspot_result.top_files)}",
        f"**Total changes:** {hotspot_result.total_changes}",
        f"**Max changes per file:** {hotspot_result.max_changes}",
    ])
    return "\n".join(lines)
