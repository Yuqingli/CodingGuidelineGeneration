# Tasks: C++ Coding Guidelines Extractor

**Input**: Design documents from `/specs/001-coding-guidelines-extractor/`
**Prerequisites**: plan.md, spec.md, research.md

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Project scaffolding, dependencies, and basic CLI skeleton

- [ ] T001 Create project structure per plan: `rgguide/` package with `analyzers/`, `miners/`, `scoring/`, `output/`, `parsing/`, `llm/` subpackages. Create all `__init__.py` files. Create `tests/` with `fixtures/`, `test_analyzers/`, `test_miners/`, `test_scoring/`, `test_output/` dirs.
- [ ] T002 [P] Initialize Python project: `pyproject.toml` with dependencies (click, httpx, tree-sitter, tree-sitter-cpp, jinja2, rich, pytest, pytest-asyncio). Setup `uv` or `pip` virtualenv. Add `.gitignore` for Python.
- [ ] T003 [P] Implement `rgguide/config.py`: Configuration loading from CLI flags, env vars, and `.rgguide.toml` (TOML parsing). Define `RgGuideConfig` dataclass with all settings from plan's CLI Interface Design section. Implement precedence: CLI > env > config > defaults.
- [ ] T004 Implement `rgguide/cli.py`: Click CLI with `rgguide extract` command. Wire all flags from plan (--repo, --output, --pr-time-window-days, --ado-org, --ado-project, --ado-repo, --supplementary, --no-llm, --llm-provider, --dry-run, --config, --verbose). Load config via `config.py`. Add `rgguide/__main__.py` entry point.
- [ ] T005 [P] Create test fixtures in `tests/fixtures/`: Write 4-6 sample C++ files exercising different patterns (naming conventions, error handling with try/catch and HRESULT, logging macros, GTest test file, interface with I-prefix, platform-specific ifdef). These fixtures are used by all analyzer tests.

**Checkpoint**: `rgguide extract --help` works. Config loading tested. Fixtures ready.

---

## Phase 2: C++ Parsing Foundation

**Purpose**: File scanning, tree-sitter parser, and hotspot analysis — needed by all analyzers.

- [ ] T006 Implement `rgguide/parsing/file_scanner.py`: Discover .cpp/.h/.hpp files under repo path. Exclude `out/`, `build/`, `dummy_cpp_files/`, vendored code. Separate test files (`unittest/`, `test/`) into a dedicated list. Implement deterministic sampling: seed from HEAD commit hash + sorted path list, select N files (configurable, default 500). Store sampling manifest.
- [ ] T007 [P] Implement `rgguide/parsing/cpp_parser.py`: Wrapper around tree-sitter + tree-sitter-cpp. Parse a C++ file into AST. Provide helpers to extract: function declarations, class declarations, namespace blocks, variable declarations, include directives, try/catch blocks, macro invocations. Handle parse errors gracefully (skip unparsable files with warning).
- [ ] T008 [P] Implement `rgguide/parsing/pattern_matcher.py`: Regex-based pattern matching utilities for patterns better caught lexically: log macros (e.g., `LOG_INFO`, `TRACE_*`), header guards (`#pragma once` vs `#ifndef`), HRESULT checks, comment styles (Doxygen `///` vs `//`).
- [ ] T009 [P] Implement `rgguide/scoring/hotspot.py`: Run `git log --stat --since=<N>days` on repo path. Parse output to count per-file change frequency. Normalize to 0.0–1.0 range. Return ranked list of top N hotspot files. Write `hotspot-report.md` via simple template.
- [ ] T010 [P] Write unit tests: `tests/test_parsing/test_file_scanner.py` (deterministic sampling, exclusion filters), `tests/test_parsing/test_cpp_parser.py` (parse fixture files, extract declarations), `tests/test_scoring/test_hotspot.py` (mock git log output).

**Checkpoint**: Can scan repo, parse C++ files into AST, identify hotspots. All parsing tests pass.

---

## Phase 3: User Story 1 — Codebase Pattern Extraction (P1) 🎯 MVP

**Goal**: Analyze C++ source files to extract naming, error handling, logging, testing, structure, and abstraction patterns with confidence scores.

**Independent Test**: Run `rgguide extract --repo <path> --no-llm` and verify `coding-guidelines.md` is produced with categorized rules.

- [ ] T011 Implement `rgguide/analyzers/base.py`: Abstract base class `BaseAnalyzer` with interface: `analyze(files: list[Path], parser: CppParser) -> list[GuidelineRule]`. Define `GuidelineRule` dataclass: `id, category, description, confidence, sample_size, evidence_files, source, hotspot_relevance`.
- [ ] T012 [P] Implement `rgguide/analyzers/naming.py`: Extract naming conventions using tree-sitter AST. Detect: class names (PascalCase), function names, variable names (snake_case), member variables (trailing underscore), interface prefix (I*), namespace style, file naming, macro naming (UPPER_CASE). Compute adherence % per convention.
- [ ] T013 [P] Implement `rgguide/analyzers/error_handling.py`: Detect try/catch blocks, HRESULT usage, error code patterns, exception types thrown/caught. Use tree-sitter for try/catch + regex for HRESULT macros. Compute frequency and consistency.
- [ ] T014 [P] Implement `rgguide/analyzers/logging_patterns.py`: Detect logging macros/calls via regex (LOG_INFO, LOG_ERROR, TRACE_*, etc.). Analyze log levels used, contextual info patterns (tenant ID, request ID in log messages). Compute usage consistency.
- [ ] T015 [P] Implement `rgguide/analyzers/testing.py`: Scan `unittest/` and `test/` directories separately. Detect GTest usage (TEST, TEST_F, EXPECT_*, ASSERT_*), test naming patterns, mock patterns (mock/ directories, GMock usage), fixture patterns. Compute coverage metrics.
- [ ] T016 [P] Implement `rgguide/analyzers/structure.py`: Analyze directory layout patterns: api/src/mock/unittest convention, platform-specific dirs (linux/, win/), header/source separation, CMakeLists.txt organization. Report consistency of structure across components.
- [ ] T017 [P] Implement `rgguide/analyzers/abstractions.py`: Use tree-sitter to detect: abstract base classes (pure virtual methods), interface patterns (I-prefix + all virtual), common design patterns (RAII via constructor/destructor pairs, factory methods). Report most-used abstractions.
- [ ] T018 [P] Implement `rgguide/analyzers/includes.py`: Detect include order patterns, header guard style (#pragma once vs #ifndef), forward declarations, include grouping (system vs project vs local).
- [ ] T018b [P] Implement `rgguide/analyzers/memory_management.py`: Detect smart pointer usage (unique_ptr, shared_ptr, raw pointers), RAII patterns (constructor/destructor resource management), ownership transfer patterns (std::move), memory allocation patterns (new/delete vs smart pointers). Compute adherence percentages for modern C++ memory practices.
- [ ] T019 Implement `rgguide/scoring/confidence.py`: Take list of `GuidelineRule` from all analyzers. Compute final confidence = adherence %. Apply hotspot weighting: `display_score = confidence * (1 + hotspot_relevance)`. Sort rules by (category, rule_id) for deterministic output.
- [ ] T020 Implement `rgguide/output/guideline_builder.py`: Merge rules from all analyzers into unified guideline structure grouped by category (10 categories from plan). Deduplicate similar rules. Flag rules with hotspot_relevance > 0.7 with 🔥. **Filter out rules listed in config `[rules] ignore` list.** Accept trend data from `trends.py` and attach trend indicators (↑↓→) to each rule.
- [ ] T021 [P] Create Jinja2 templates: `rgguide/output/templates/guidelines.md.j2` (main guidelines doc), `rgguide/output/templates/hotspot.md.j2` (hotspot report).
- [ ] T022 Implement `rgguide/output/markdown_renderer.py`: Load Jinja2 templates. Render `coding-guidelines.md` and `hotspot-report.md`. Write `confidence-report.json` with full machine-readable data including sampling manifest.
- [ ] T023 Wire Phase 3 into CLI pipeline: In `cli.py`, assemble the extraction pipeline: config loading → file_scanner → hotspot → run all analyzers → confidence scoring → trends (if previous run exists) → guideline_builder → markdown_renderer → changelog (if previous run exists). Handle edge cases: invalid PAT (clear error message), zero PRs (skip PR mining gracefully), missing git history (skip hotspot), corrupted previous output (start fresh with warning).
- [ ] T023b [P] Add CLI UX: `rich` progress bars for each pipeline stage, verbose logging when `--verbose`, dry-run output summary.
- [ ] T024 [P] Write analyzer unit tests: One test file per analyzer (including memory_management) in `tests/test_analyzers/` using fixture C++ files. Verify correct pattern detection and confidence computation.
- [ ] T024b [P] Write `tests/conftest.py`: Shared pytest fixtures for sample C++ files, mock ADO responses, temp output directories. Used across all test modules.
- [ ] T024c [P] Write output/scoring tests: `tests/test_scoring/test_confidence.py`, `tests/test_scoring/test_trends.py`, `tests/test_output/test_guideline_builder.py`, `tests/test_output/test_markdown_renderer.py`, `tests/test_output/test_changelog.py`.

**Checkpoint**: `rgguide extract --repo Q:\src\Prelude\RgManager --no-llm` produces `coding-guidelines.md` with codebase-only rules. ✅ MVP functional.

---

## Phase 4: User Story 2 — PR Comment Mining (P1)

**Goal**: Connect to ADO, fetch PR review comments, cluster into guideline themes.

**Independent Test**: Run with `--repo` and valid ADO PAT, verify PR-derived rules appear in guidelines.

- [ ] T025 Implement `rgguide/miners/ado_client.py`: Azure DevOps REST API client using httpx. Auth via PAT from env var. Endpoints: list completed PRs (paginated, $top/$skip), fetch PR threads, fetch file items (for FoundationTools). Handle 429 rate limits with exponential backoff. Cache responses to `.rgguide-cache/` dir (24h TTL).
- [ ] T026 Implement `rgguide/miners/pr_miner.py`: Fetch all completed PRs merged to main within time window. For each PR, fetch threads. Filter to resolved comment threads only. Extract: comment text, author, file context, resolution status. Return structured list of `ReviewComment` objects.
- [ ] T027 Implement `rgguide/miners/comment_clusterer.py`: Cluster review comments into theme categories (naming, error handling, performance, architecture, testing, logging, style, documentation, security). Use regex keyword matching as primary classifier. If LLM enabled, batch 20-50 ambiguous comments per LLM call for classification. Output: `CommentCluster` with theme, frequency, representative examples.
- [ ] T028 Generate clustering validation CSV: After clustering, write `reviews/clustering-validation.csv` with columns: comment_id, comment_text, predicted_category, pr_id, confidence. Per constitution quality gate.
- [ ] T029 Integrate PR mining into guideline_builder: Convert `CommentCluster` results into `GuidelineRule` objects (source="pr_review"). Merge with codebase rules in guideline_builder. Add "PR Review Standards" category to output.
- [ ] T030 [P] Write miner tests: `tests/test_miners/test_ado_client.py` (mock httpx responses, pagination, caching), `tests/test_miners/test_pr_miner.py` (filter logic), `tests/test_miners/test_comment_clusterer.py` (classification accuracy on sample comments).

**Checkpoint**: Full run with `--repo` + ADO PAT produces guidelines with both codebase patterns and PR review insights.

---

## Phase 5: User Story 3 — Hotspot-Weighted Guidelines (P2)

**Goal**: Already partially implemented in Phase 2 (T009) and Phase 3 (T019, T020). This phase completes the integration.

- [ ] T031 Enhance `hotspot-report.md` template: Add top 50 files with change counts, associated guideline rules per file, and trend data. Include per-component breakdown (rgagent, rgserver, rgclient, etc.).
- [ ] T032 Add hotspot cross-reference to guidelines: In `coding-guidelines.md`, each rule with hotspot_relevance > 0.7 gets a "📂 Frequently changed files" subsection listing the hotspot files where this pattern was observed.

**Checkpoint**: `hotspot-report.md` produced with ranked files. Guidelines show 🔥 badges and file cross-references.

---

## Phase 6: User Story 4 — Confidence Scoring (P2)

**Goal**: Already partially implemented in Phase 3 (T019, T022). This phase adds trend computation.

- [ ] T033 Implement `rgguide/scoring/trends.py`: Load previous `confidence-report.json` (if exists). Compare rule-by-rule: compute Δ confidence. Assign trend: ↑ if Δ > +5%, ↓ if Δ < -5%, → if stable. Handle new/removed rules.
- [ ] T034 Integrate trends into output: Add trend column to `coding-guidelines.md` rule tables. Add trend summary section ("3 rules improving, 1 declining, 42 stable").

**Checkpoint**: Second run produces guidelines with trend indicators.

---

## Phase 7: User Story 5 — Incremental Updates & Changelog (P2)

**Goal**: Diff against previous run output.

- [ ] T035 Implement `rgguide/output/changelog.py`: Compare current vs previous `confidence-report.json`. Generate changelog entries: added rules, removed rules, significantly changed rules (Δ > 5%), new PR themes. Write `changelog.md` using Jinja2 template.
- [ ] T036 [P] Create `rgguide/output/templates/changelog.md.j2`: Template for changelog with sections: New Guidelines, Removed Guidelines, Changed Confidence, New PR Review Themes.

**Checkpoint**: Second run produces `changelog.md` with meaningful diffs.

---

## Phase 8: User Story 6 — Supplementary Sources (P3)

**Goal**: Integrate PR-Quality-Checklist.md, ADRs, RFCs, FoundationTools CppGuidelines.md.

- [ ] T037 Implement `rgguide/miners/supplementary.py`: Parse PR-Quality-Checklist.md (extract checklist items as expected rules). Parse ADR/RFC markdown files (extract architectural principles). Parse CMakeLists.txt (extract compiler flags, warnings). Fetch FoundationTools CppGuidelines.md via ADO REST API.
- [ ] T038 Cross-reference supplementary rules: For each supplementary rule, check if it's observed in codebase patterns. Add badges: "✅ Aligned with org guidelines" or "⚠️ Org guideline — not consistently followed (X% adherence)". Add to guidelines output under appropriate categories.
- [ ] T039 [P] Write supplementary tests: `tests/test_miners/test_supplementary.py` with sample checklist/ADR content.

**Checkpoint**: Guidelines include cross-referenced org standards with adherence scores.

---

## Phase 9: LLM Integration (Cross-cutting)

**Goal**: Add LLM-assisted analysis for pattern recognition and guideline synthesis.

- [ ] T040 Implement `rgguide/llm/provider.py`: Claude API provider using OAuth token. Support for configurable provider (claude/openai). Respect `--no-llm` flag. Handle auth errors gracefully.
- [ ] T041 [P] Implement `rgguide/llm/prompts.py`: Prompt templates for: PR comment classification (batch 20-50), design pattern recognition (per hotspot file), guideline prose synthesis (final polish).
- [ ] T042 [P] Implement `rgguide/llm/batching.py`: Token-aware batching. Count tokens per comment/file. Group into batches under token limit. Parallel execution with concurrency cap.
- [ ] T043 Integrate LLM into comment_clusterer: When `--no-llm` is off, use LLM for ambiguous comments that regex couldn't classify confidently.
- [ ] T044 Integrate LLM into abstractions analyzer: For top 50 hotspot files, use LLM to identify higher-level design patterns (RAII, factory, observer, etc.).
- [ ] T045 Add LLM guideline synthesis: Final pass — send raw extracted rules to LLM for human-readable prose polishing. Optional, skipped with `--no-llm`.

**Checkpoint**: Run with LLM produces higher-quality guidelines with better prose and more accurate PR clustering.

---

## Phase 10: Polish & Integration Testing

**Purpose**: End-to-end testing, dry-run mode, README.

- [ ] T046 Implement `--dry-run` mode: When set, scan files + count PRs + report scope without executing analysis. Output: "Found X source files, Y hotspot files, would fetch Z PRs from ADO."
- [ ] T047 [P] Write integration test: Full pipeline on a small sample (test fixtures + mock ADO). Verify all 4 output files are produced correctly. **Include idempotency check: run pipeline twice on same input, assert outputs are byte-identical (FR-022).**
- [ ] T048 [P] Write README.md: Installation, quick start, CLI reference, configuration guide, example output.
- [ ] T049 Run on real RgManager codebase: End-to-end validation. Profile performance. Tune sampling sizes if needed to stay under 30-minute target.
- [ ] T050 Final cleanup: Code formatting (ruff), type hints, docstrings.

**Checkpoint**: Tool is production-ready. Full run on RgManager produces comprehensive guidelines.

---

## Dependencies & Execution Order

### Phase Dependencies
- **Phase 1 (Setup)**: No dependencies
- **Phase 2 (Parsing)**: Depends on Phase 1
- **Phase 3 (Codebase — MVP)**: Depends on Phase 2
- **Phase 4 (PR Mining)**: Depends on Phase 1 + Phase 2 (T006 for file context). Can run **in parallel with Phase 3**.
- **Phase 5 (Hotspot)**: Depends on Phase 3
- **Phase 6 (Confidence/Trends)**: Depends on Phase 3
- **Phase 7 (Changelog)**: Depends on Phase 6
- **Phase 8 (Supplementary)**: Depends on Phase 3 + T025 (ADO client)
- **Phase 9 (LLM)**: Depends on Phase 3 + Phase 4 (can be done last)
- **Phase 10 (Polish)**: Depends on all above

### Parallel Opportunities
- T002, T003, T005 can run in parallel (Phase 1)
- T007, T008, T009, T010 can run in parallel (Phase 2)
- T012–T018b, T021, T024, T024b, T024c can run in parallel (Phase 3 analyzers + tests)
- Phase 3 and Phase 4 can run in parallel (different modules, no overlap)
- T031, T032 can run in parallel with Phase 6/7
- T040, T041, T042 can run in parallel (Phase 9)

### Critical Path
Setup → Parsing → Analyzers + Scoring + Output (MVP) → PR Mining → Supplementary → LLM → Polish

### Estimated Effort
- **Phase 1–2**: Foundation (~4-5 tasks each, medium complexity)
- **Phase 3**: MVP — largest phase (14 tasks, high complexity)
- **Phase 4**: PR Mining (6 tasks, medium-high complexity)
- **Phase 5–8**: Incremental features (2-3 tasks each, medium)
- **Phase 9**: LLM (6 tasks, medium complexity)
- **Phase 10**: Polish (5 tasks, low-medium)
- **Total**: 55 tasks (T001-T050 + T018b, T023b, T024b, T024c, implicit sub-tasks)
