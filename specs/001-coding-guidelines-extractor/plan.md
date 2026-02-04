# Implementation Plan: C++ Coding Guidelines Extractor

**Branch**: `1-coding-guidelines-extractor` | **Date**: 2026-02-03 | **Spec**: [spec.md](spec.md)

## Summary

Build a Python CLI tool (`rgguide`) that extracts evidence-based coding guidelines from the RgManager C++ codebase. The tool mines two primary sources — static codebase pattern analysis and Azure DevOps PR review comments — supplemented by existing documentation, hotspot analysis, and confidence scoring. Output is a single Markdown guideline document with machine-readable confidence data, re-runnable for incremental updates.

## Technical Context

**Language/Version**: Python 3.11+
**Primary Dependencies**: `click` (CLI), `httpx` (ADO API), `tree-sitter` + `tree-sitter-cpp` (C++ parsing), `tiktoken` or token counter (for LLM batching)
**Storage**: File-based (JSON snapshots for state, Markdown for output)
**Testing**: `pytest` with fixtures for sample C++ files and mock ADO responses
**Target Platform**: Windows (primary dev environment), cross-platform compatible
**Performance Goals**: Full run on 6000+ files + ~178 PRs in under 30 minutes
**Constraints**: Must work with local repo checkout; ADO API rate limits; LLM token budget management
**Scale/Scope**: ~6077 C++ source files, ~178 PRs (12 months), ~500-2000 review comment threads

## Constitution Check

| Principle | Status | Notes |
|-----------|--------|-------|
| Evidence-Based Guidelines | ✅ | Every rule extracted from codebase or PR data with confidence scores |
| Two-Source Mining | ✅ | Codebase analyzer + PR comment miner as separate modules |
| Supplementary Sources | ✅ | Parsers for PR-Quality-Checklist.md, ADRs, RFCs, CMake config |
| Re-Runnability | ✅ | Snapshot-based design, deterministic analysis, changelog diffing |
| Confidence Scoring | ✅ | Per-rule percentage, sample size, trend computation |
| Single Markdown Output | ✅ | Jinja2-templated Markdown generation |

## Project Structure

### Source Code

```text
rgguide/
├── __init__.py
├── __main__.py              # Entry point: python -m rgguide
├── cli.py                   # Click CLI definition
├── config.py                # Configuration loading & defaults
│
├── analyzers/               # Codebase pattern extraction
│   ├── __init__.py
│   ├── base.py              # Abstract base analyzer
│   ├── naming.py            # Naming convention analysis
│   ├── error_handling.py    # Error/exception pattern analysis
│   ├── logging_patterns.py  # Logging macro/level analysis
│   ├── testing.py           # Test framework & pattern analysis
│   ├── structure.py         # Project structure/organization analysis
│   ├── abstractions.py      # Common abstractions, base classes, design patterns
│   └── includes.py          # Include patterns, header guards
│
├── miners/                  # External data mining
│   ├── __init__.py
│   ├── ado_client.py        # Azure DevOps REST API client
│   ├── pr_miner.py          # PR comment extraction & filtering
│   ├── comment_clusterer.py # Theme clustering of review comments
│   └── supplementary.py     # Parse PR-Quality-Checklist, ADRs, RFCs, CMake
│
├── scoring/                 # Confidence & hotspot scoring
│   ├── __init__.py
│   ├── confidence.py        # Confidence score computation
│   ├── hotspot.py           # Git log hotspot analysis
│   └── trends.py            # Trend computation across runs
│
├── output/                  # Output generation
│   ├── __init__.py
│   ├── guideline_builder.py # Assemble guidelines from all sources
│   ├── markdown_renderer.py # Jinja2-based Markdown rendering
│   ├── changelog.py         # Diff against previous run
│   └── templates/           # Jinja2 templates
│       ├── guidelines.md.j2
│       ├── hotspot.md.j2
│       └── changelog.md.j2
│
├── parsing/                 # C++ file parsing utilities
│   ├── __init__.py
│   ├── cpp_parser.py        # tree-sitter C++ parser wrapper
│   ├── file_scanner.py      # File discovery, filtering, sampling
│   └── pattern_matcher.py   # Regex + AST pattern matching utilities
│
└── llm/                     # LLM-assisted analysis
    ├── __init__.py
    ├── provider.py           # Claude API provider (OAuth)
    ├── prompts.py            # Prompt templates for pattern recognition
    └── batching.py           # Token-aware batching for LLM calls

tests/
├── conftest.py              # Shared fixtures (sample C++ files, mock ADO)
├── fixtures/                # Sample C++ files for testing
│   ├── sample_naming.cpp
│   ├── sample_error_handling.cpp
│   ├── sample_logging.cpp
│   └── sample_test.cpp
├── test_analyzers/
│   ├── test_naming.py
│   ├── test_error_handling.py
│   ├── test_logging.py
│   └── test_testing.py
├── test_miners/
│   ├── test_ado_client.py
│   ├── test_pr_miner.py
│   └── test_comment_clusterer.py
├── test_scoring/
│   ├── test_confidence.py
│   ├── test_hotspot.py
│   └── test_trends.py
└── test_output/
    ├── test_guideline_builder.py
    ├── test_markdown_renderer.py
    └── test_changelog.py
```

**Structure Decision**: Single-project layout. CLI tool with clear module separation: analyzers (codebase), miners (ADO/docs), scoring (confidence/hotspot), output (rendering), parsing (C++ utilities), and llm (AI-assisted analysis).

## Architecture Design

### Data Flow

```
┌─────────────────────────────────────────────────────────────────┐
│                          CLI Entry                               │
│  rgguide extract --repo <path> --output <dir> [--ado-pat ...]   │
└─────────────┬───────────────────────────────────────────────────┘
              │
              ▼
┌─────────────────────────┐     ┌─────────────────────────┐
│   File Scanner           │     │   ADO Client             │
│   - Discover .cpp/.h     │     │   - Fetch completed PRs  │
│   - Filter out/, build/  │     │   - Fetch PR threads     │
│   - Sample by hotspot    │     │   - Filter resolved      │
└─────────┬───────────────┘     └─────────┬───────────────┘
          │                               │
          ▼                               ▼
┌─────────────────────────┐     ┌─────────────────────────┐
│   Analyzers (parallel)   │     │   Comment Clusterer      │
│   - Naming               │     │   - Theme extraction     │
│   - Error handling       │     │   - LLM-assisted         │
│   - Logging              │     │   - Frequency counting   │
│   - Testing              │     └─────────┬───────────────┘
│   - Structure            │               │
│   - Abstractions         │               │
└─────────┬───────────────┘               │
          │                               │
          ▼                               ▼
┌─────────────────────────┐     ┌─────────────────────────┐
│   Supplementary Parser   │     │   Hotspot Analyzer       │
│   - PR-Quality-Checklist │     │   - git log --stat       │
│   - ADRs/RFCs            │     │   - File change freq     │
│   - CMake config         │     │   - Top N ranking        │
└─────────┬───────────────┘     └─────────┬───────────────┘
          │                               │
          └───────────┬───────────────────┘
                      ▼
        ┌─────────────────────────┐
        │   Guideline Builder      │
        │   - Merge all sources    │
        │   - Compute confidence   │
        │   - Compute trends       │
        │   - Weight by hotspot    │
        └─────────┬───────────────┘
                  ▼
        ┌─────────────────────────┐
        │   Output Generator       │
        │   - coding-guidelines.md │
        │   - confidence-report.json│
        │   - hotspot-report.md    │
        │   - changelog.md         │
        └─────────────────────────┘
```

### Key Design Decisions

#### 1. tree-sitter for C++ Parsing

Use `tree-sitter` with `tree-sitter-cpp` bindings for robust AST-level analysis rather than pure regex. This enables:
- Accurate function/class/namespace name extraction
- Proper scope-aware analysis (local vars vs member vars vs globals)
- Error handling pattern detection (try/catch blocks, HRESULT checks)
- Include pattern analysis

Regex is used as a supplement for patterns better caught lexically (log macros, pragma guards, comment styles).

#### 2. LLM-Assisted Analysis (Selective)

LLM calls are expensive and slow. Use them sparingly:
- **PR comment clustering**: Classify each comment thread into a theme category. Batch 20-50 comments per LLM call.
- **Design pattern recognition**: For sampled hotspot files, identify higher-level patterns (RAII, factory, observer, etc.).
- **Guideline synthesis**: Final step — synthesize raw extracted patterns into human-readable guideline prose.

All other analysis is deterministic (tree-sitter + regex + git log).

#### 3. Sampling Strategy

6000+ files is too many to analyze exhaustively with LLM. Strategy:
1. **Hotspot files** (top 200 by change frequency): Full analysis (tree-sitter + regex + LLM)
2. **Deterministic sample** (500 additional files): tree-sitter + regex analysis for statistical confidence. **Sampling uses a deterministic seed** derived from `HEAD` commit hash + sorted file path list, ensuring identical inputs produce identical samples (FR-022). The sampling manifest is stored in `confidence-report.json` for reproducibility.
3. **All source files**: Lightweight regex scan for naming conventions, includes, header guards
4. **Skip from main scan**: `out/`, `build/`, `dummy_cpp_files/`, third-party/vendored code
5. **Test files scanned separately**: `test/` and `unittest/` directories are analyzed by `analyzers/testing.py` with dedicated scanning rules to extract test patterns (FR-004). They are excluded from the main code pattern scan to avoid skewing confidence scores.

#### 4. ADO API Pagination & Rate Limiting

ADO REST API returns max 100 items per request. Strategy:
- Paginate PRs using `$top` and `$skip` parameters
- Fetch PR threads in parallel (max 10 concurrent) with rate limiting
- Cache API responses to disk (`.rgguide-cache/`) to avoid re-fetching on re-runs within 24h

#### 5. Snapshot-Based Diffing

Each run produces a `confidence-report.json` with timestamped data:
```json
{
  "run_id": "2026-02-03T17:00:00",
  "rules": [
    {
      "id": "naming-001",
      "category": "naming",
      "description": "Local variables use snake_case",
      "confidence": 0.87,
      "sample_size": 1200,
      "source": "codebase",
      "evidence_files": ["rgserver/src/policy.cpp:42", ...]
    }
  ]
}
```
All rules are sorted by `(category, rule_id)` for deterministic output ordering (FR-022). Evidence file lists are also sorted alphabetically.

On re-run, load previous snapshot and compute:
- **New rules**: Present in current, absent in previous
- **Removed rules**: Absent in current, present in previous
- **Changed confidence**: Δ > 5% triggers a changelog entry
- **Trend**: ↑ if confidence increased, ↓ if decreased, → if stable (±5%)

#### 6. Guideline Categories

Output organized into these sections:
1. **Naming Conventions** — variables, functions, classes, namespaces, files, macros
2. **Project Structure** — directory layout, api/src/mock/unittest pattern, header/source separation
3. **Error Handling** — exceptions, HRESULT, error codes, try/catch patterns
4. **Logging & Observability** — log macros, log levels, contextual info
5. **Testing** — GTest usage, test naming, fixture patterns, mock patterns
6. **Memory & Resource Management** — smart pointers, RAII, ownership patterns
7. **Includes & Dependencies** — include order, header guards, forward declarations
8. **Architecture & Design Patterns** — common abstractions, interface patterns
9. **PR Review Standards** — recurring reviewer feedback themes (from PR mining)
10. **Build & Configuration** — CMake conventions, compiler flags, vcpkg usage

## Implementation Phases

### Phase 1: Core Infrastructure (Foundation)
Set up project scaffolding, CLI, configuration, file scanner, and C++ parser.
- `cli.py`, `config.py`, `__main__.py`
- `parsing/file_scanner.py` — file discovery with filtering
- `parsing/cpp_parser.py` — tree-sitter wrapper
- `parsing/pattern_matcher.py` — regex utilities
- `scoring/hotspot.py` — git log analysis
- Basic tests and fixtures

### Phase 2: Codebase Analyzers
Implement all six analyzers using tree-sitter + regex.
- `analyzers/naming.py` — extract naming conventions
- `analyzers/error_handling.py` — exception/HRESULT patterns
- `analyzers/logging_patterns.py` — log macro analysis
- `analyzers/testing.py` — GTest patterns
- `analyzers/structure.py` — directory/file organization
- `analyzers/abstractions.py` — base classes, interfaces, design patterns
- `analyzers/includes.py` — include order, header guards
- Unit tests per analyzer with fixture C++ files

### Phase 3: PR Mining & Supplementary Sources
Implement ADO API integration and supplementary source parsers.
- `miners/ado_client.py` — ADO REST API client with pagination and caching
- `miners/pr_miner.py` — PR thread extraction and filtering
- `miners/comment_clusterer.py` — LLM-assisted theme clustering
- `miners/supplementary.py` — parse checklist, ADRs, RFCs, CMake
- Mock-based tests for ADO API

### Phase 4: Scoring & Output
Implement confidence scoring, guideline assembly, and Markdown rendering.
- `scoring/confidence.py` — per-rule confidence computation
- `scoring/trends.py` — cross-run trend calculation
- `output/guideline_builder.py` — merge all sources into unified guidelines
- `output/markdown_renderer.py` — Jinja2 templates
- `output/changelog.py` — diff against previous run
- `llm/provider.py`, `llm/prompts.py`, `llm/batching.py` — LLM integration
- Integration tests: full pipeline on sample data

### Phase 5: Polish & Integration Testing
End-to-end testing on actual RgManager repo, performance tuning, documentation.
- Run on real RgManager codebase
- Performance profiling and optimization
- CLI help text and README
- Edge case handling

## Dependencies & External Integrations

| Dependency | Purpose | Version |
|-----------|---------|---------|
| `click` | CLI framework | >=8.0 |
| `httpx` | HTTP client for ADO API | >=0.27 |
| `tree-sitter` | C++ AST parsing | >=0.23 |
| `tree-sitter-cpp` | C++ grammar for tree-sitter | latest |
| `jinja2` | Template rendering | >=3.0 |
| `rich` | CLI progress bars and formatting | >=13.0 |
| `pytest` | Testing | >=8.0 |
| `pytest-asyncio` | Async test support | >=0.23 |

### External APIs
- **Azure DevOps REST API** (`https://msdata.visualstudio.com/Database Systems/_apis/`)
  - Auth: Personal Access Token (PAT) via `AZURE_DEVOPS_EXT_PAT` env var
  - Endpoints: `git/repositories/{repo}/pullrequests`, `git/pullrequests/{id}/threads`
  - Rate limits: Respect 429 responses with exponential backoff

- **Claude API** (for LLM-assisted analysis)
  - Auth: OAuth token from subscription
  - Usage: PR comment clustering, design pattern recognition, guideline synthesis
  - Budget: ~50-100 API calls per full run (batched)

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| tree-sitter C++ grammar doesn't cover all patterns | Medium | Medium | Fall back to regex for edge cases; tree-sitter covers ~90% |
| ADO API rate limits hit during large PR fetches | Low | Medium | Response caching + exponential backoff + parallel limit |
| LLM costs exceed budget on large runs | Medium | Low | Strict batching, sampling limits, skip LLM with `--no-llm` flag |
| C++ patterns too diverse for confident rules | Medium | Medium | Higher confidence threshold (>70%) for inclusion; flag low-confidence rules separately |
| PR comments too sparse for meaningful clustering | Low | Low | Graceful degradation — produce guidelines from codebase only if PR data insufficient |
| tree-sitter-cpp grammar becomes stale for C++20/23 | Low | Medium | Periodic grammar updates + test suite with modern C++ syntax samples to monitor coverage |

## CLI Interface Design

### Command: `rgguide extract`

```
rgguide extract \
  --repo <path>                    # Required: path to repo checkout
  --output <dir>                   # Output directory (default: ./guidelines/)
  --pr-time-window-days <N>        # PR mining window (default: 365)
  --ado-org <url>                  # ADO org URL (default: msdata.visualstudio.com)
  --ado-project <name>             # ADO project (default: "Database Systems")
  --ado-repo <name>                # ADO repo name (default: "RgManager")
  --supplementary <path>           # Extra docs to include (repeatable)
  --no-llm                         # Skip LLM-assisted analysis (deterministic only)
  --llm-provider <name>            # LLM provider: claude|openai (default: claude)
  --dry-run                        # Report scope without executing analysis
  --config <path>                  # Config file path (default: .rgguide.toml)
  --verbose                        # Verbose logging
```

### Configuration Precedence
CLI flags > environment variables > config file (`.rgguide.toml`) > defaults.

**Environment variables:**
- `AZURE_DEVOPS_EXT_PAT` — ADO Personal Access Token
- `CLAUDE_OAUTH_TOKEN` — Claude API OAuth token (or set in config file)
- `RGGUIDE_LLM_PROVIDER` — Override LLM provider

### Config File (`.rgguide.toml`)
```toml
[ado]
org = "msdata.visualstudio.com"
project = "Database Systems"
repo = "RgManager"

[analysis]
pr_time_window_days = 365
hotspot_top_n = 200
sample_size = 500

[output]
min_confidence = 0.5      # Minimum confidence to include in guidelines
format = "markdown"

[rules]
ignore = ["naming-003", "legacy-pattern-001"]  # Rule IDs to exclude from output
```

## Hotspot Weighting Scheme

Guidelines observed in hotspot files receive a **hotspot relevance score**:
1. Compute file change frequency from `git log --stat` (past 12 months)
2. Normalize to 0.0–1.0 range (0 = never changed, 1 = most changed)
3. Each guideline rule gets a `hotspot_relevance` field:
   - `hotspot_relevance = avg(normalized_change_freq)` across all files where the rule was observed
4. In the output Markdown, rules with `hotspot_relevance > 0.7` are flagged with 🔥 ("Hot — frequently changed files")
5. Rules are sorted within each category by `confidence * (1 + hotspot_relevance)` to surface high-impact patterns first

## Supplementary Source: FoundationTools CppGuidelines.md

The FoundationTools CppGuidelines.md (referenced in PR-Quality-Checklist.md) is fetched from the linked ADO repo:
- **Source**: `msdata.visualstudio.com/Database Systems/_git/FoundationTools?path=/docs/CppGuidelines.md`
- **Fetch method**: ADO REST API `GET /git/repositories/{repo}/items?path=/docs/CppGuidelines.md`
- **Integration**: Each guideline from FoundationTools is cross-referenced against codebase patterns. If a FoundationTools rule is observed in practice, it gets a "✅ Aligned with org guidelines" badge. If not observed, it's flagged as "⚠️ Org guideline — not consistently followed (X% adherence)."

## PR Comment Clustering Validation

Per constitution quality gate: "PR comment clustering must be validated against manual samples."

**Validation approach:**
1. After initial clustering run, generate `reviews/clustering-validation.csv`:
   ```
   comment_id, comment_text, predicted_category, pr_id, confidence
   ```
2. User samples 50-100 rows and marks correctness
3. Tool computes accuracy score; threshold: ≥80% accuracy required
4. If below threshold, adjust clustering prompts and re-run
5. Validation results stored alongside `confidence-report.json`

## Open Questions

None — all decisions made based on codebase exploration and constitution requirements.
