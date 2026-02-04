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
    has_ado = bool(config.ado_pat)
    has_supp = bool(config.supplementary_paths) or True  # always check for built-in supplementary
    total_steps = 7 + (1 if has_ado else 0) + (1 if has_supp else 0) + 3  # +trends +xref +write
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
        _print("\n--- Dry Run Summary ---")
        _print(f"  Repository:     {config.repo_path}")
        _print(f"  Output dir:     {config.output_dir}")
        _print(f"  Source files:   {scan_result.total_files}")
        _print(f"  Test files:     {len(scan_result.test_files)}")
        _print(f"  Sampled files:  {len(scan_result.sampled_files)}")
        _print(f"  Sampling seed:  {scan_result.sampling_seed}")
        _print(f"  Hotspot files:  {len(hotspot_result.top_files)}")
        _print(f"  Time window:    {config.pr_time_window_days} days")
        if config.ado_pat:
            _print(f"  ADO:            {config.ado_org}/{config.ado_project}/{config.ado_repo}")
            _print(f"  Would fetch PRs from ADO (PAT configured)")
        else:
            _print("  ADO:            No PAT -- PR mining will be skipped")
        # Check for supplementary sources
        from rgguide.miners.supplementary import SupplementaryMiner
        supp_miner = SupplementaryMiner(config.repo_path)
        supp_rules = supp_miner.mine(supplementary_paths=config.supplementary_paths)
        _print(f"  Supplementary:  {len(supp_rules)} rules found")
        # Check for previous run
        from rgguide.scoring.trends import load_previous_report
        prev = load_previous_report(config.output_dir)
        if prev:
            prev_count = len(prev.get("rules", []))
            _print(f"  Previous run:   {prev.get('run_id', 'unknown')[:19]} ({prev_count} rules)")
        else:
            _print("  Previous run:   None (first run)")
        _print(f"  LLM:            {'disabled' if config.no_llm else config.llm_provider}")
        _print(f"  Min confidence: {config.min_confidence:.0%}")
        if config.ignore_rules:
            _print(f"  Ignored rules:  {', '.join(config.ignore_rules)}")
        _print("---")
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

    # Supplementary sources
    _step("Mining supplementary sources...")
    try:
        from rgguide.miners.supplementary import SupplementaryMiner, cross_reference_supplementary

        supp_miner = SupplementaryMiner(config.repo_path, verbose=config.verbose)
        supp_rules_raw = supp_miner.mine(
            supplementary_paths=config.supplementary_paths,
        )

        if supp_rules_raw:
            supp_guidelines = cross_reference_supplementary(supp_rules_raw, all_rules)
            all_rules.extend(supp_guidelines)
            aligned = sum(1 for r in supp_guidelines if "✅" in (r.details or ""))
            warning = sum(1 for r in supp_guidelines if "⚠️" in (r.details or ""))
            _print(f"    -> {len(supp_rules_raw)} supplementary rules ({aligned} aligned, {warning} inconsistent)")
        else:
            _print("    -> No supplementary sources found")
    except Exception as e:
        _print(f"    -> Supplementary mining FAILED: {e}")
        if config.verbose:
            import traceback
            traceback.print_exc()

    # Apply hotspot weighting and scoring
    _step("Computing confidence scores...")
    from rgguide.scoring.confidence import apply_hotspot_weighting, sort_rules, filter_rules

    all_rules = apply_hotspot_weighting(all_rules, hotspot_result)
    all_rules = sort_rules(all_rules)
    all_rules = filter_rules(all_rules, config.min_confidence, config.ignore_rules)
    _print(f"    -> {len(all_rules)} rules after filtering (min confidence: {config.min_confidence:.0%})")

    # Step 7: Compute trends (compare to previous run)
    _step("Computing trends...")
    from rgguide.scoring.trends import load_previous_report, compute_trends

    previous_report = load_previous_report(config.output_dir)
    trend_result = compute_trends(all_rules, previous_report)

    if previous_report:
        _print(f"    -> {trend_result.summary}")
    else:
        _print("    -> No previous run found (first run, no trends)")

    # Step 8: Build hotspot cross-references and report
    _step("Building hotspot cross-references...")
    from rgguide.output.guideline_builder import (
        build_hotspot_crossref,
        build_hotspot_report,
        write_outputs,
    )

    hotspot_xref = build_hotspot_crossref(all_rules, hotspot_result)
    hotspot_md = build_hotspot_report(hotspot_result, all_rules)
    xref_count = sum(len(v) for v in hotspot_xref.values())
    _print(f"    -> {len(hotspot_xref)} rules with hotspot cross-references ({xref_count} file links)")

    # Step 9: Write outputs
    _step("Writing output files...")

    write_outputs(
        config.output_dir,
        all_rules,
        scan_result.sampling_seed,
        hotspot_md,
        trend_result=trend_result,
        hotspot_xref=hotspot_xref,
    )

    # Write changelog if we have previous data
    changelog_path = None
    if previous_report:
        from rgguide.output.changelog import write_changelog

        current_lookup = {
            r.id: {"description": r.description, "confidence": r.confidence,
                   "category": r.category, "source": r.source}
            for r in all_rules
        }
        prev_lookup = {
            r["id"]: r for r in previous_report.get("rules", [])
        }
        changelog_path = write_changelog(
            config.output_dir, trend_result, current_lookup, prev_lookup
        )

    # Count sources
    codebase_rules = sum(1 for r in all_rules if r.source == "codebase")
    pr_rules = sum(1 for r in all_rules if r.source == "pr_review")
    supp_count = sum(1 for r in all_rules if r.source == "supplementary")

    _print(f"\nExtraction complete!")
    _print(f"  {config.output_dir}/coding-guidelines.md  (prescriptive, for reviews)")
    _print(f"  {config.output_dir}/analysis-report.md     (detailed data & evidence)")
    _print(f"  {config.output_dir}/confidence-report.json")
    _print(f"  {config.output_dir}/hotspot-report.md")
    if pr_rules:
        _print(f"  {config.output_dir}/reviews/clustering-validation.csv")
    if changelog_path:
        _print(f"  {config.output_dir}/changelog.md")
    sources = f"{codebase_rules} codebase, {pr_rules} PR review"
    if supp_count:
        sources += f", {supp_count} supplementary"
    _print(f"  {len(all_rules)} guidelines extracted ({sources})")
