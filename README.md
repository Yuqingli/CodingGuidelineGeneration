# rgguide

Extract coding guidelines from C++ codebases by mining source patterns and PR review comments.

Produces a single Markdown guideline document with confidence scoring, hotspot analysis, and trend tracking.

## Features

- **Codebase pattern mining** — tree-sitter AST + regex analysis across naming, error handling, logging, testing, structure, abstractions, includes, memory management
- **PR review comment mining** — Azure DevOps REST API integration to surface what reviewers actually enforce
- **Supplementary sources** — auto-discovers PR-Quality-Checklist.md, ADRs, RFCs, and cross-references with observed patterns
- **Confidence scoring** — evidence-based scoring with hotspot weighting for frequently changed files
- **Trend analysis** — re-runnable with trend indicators (↑↓→) comparing to previous runs
- **Changelog** — auto-generated diff of new/removed/changed rules between runs
- **Deterministic sampling** — SHA256 seed from HEAD hash ensures idempotent results

## Quick Start

```bash
# Install
cd Q:\src\Personal\RgGuide
pip install -e .

# Basic run (codebase analysis only)
rgguide extract --repo /path/to/cpp/repo --no-llm

# With ADO PR mining (set PAT first)
set AZURE_DEVOPS_EXT_PAT=your-pat-here
rgguide extract --repo /path/to/repo

# Dry run (scope check without analysis)
rgguide extract --repo /path/to/repo --dry-run

# Verbose output
rgguide extract --repo /path/to/repo --no-llm --verbose
```

## Output Files

| File | Description |
|------|-------------|
| `guidelines/coding-guidelines.md` | Main guideline document with categorized rules |
| `guidelines/confidence-report.json` | Machine-readable rule data with scores |
| `guidelines/hotspot-report.md` | Most frequently changed files with component breakdown |
| `guidelines/changelog.md` | Diff from previous run (on re-runs) |
| `guidelines/reviews/clustering-validation.csv` | PR comment classification audit trail |

## CLI Reference

```
rgguide extract [OPTIONS]

Options:
  --repo PATH                 Path to C++ repo checkout (required)
  --output PATH               Output directory (default: guidelines)
  --pr-time-window-days INT   PR mining window (default: 365)
  --ado-org TEXT               ADO org URL (default: msdata.visualstudio.com)
  --ado-project TEXT           ADO project (default: Database Systems)
  --ado-repo TEXT              ADO repo name (default: RgManager)
  --supplementary PATH        Additional markdown docs to include (repeatable)
  --no-llm                    Skip LLM-assisted analysis
  --llm-provider [claude|openai]  LLM provider
  --dry-run                   Report scope without executing
  --config PATH               Config file path (default: .rgguide.toml)
  --verbose                   Verbose logging
  --version                   Show version
  --help                      Show help
```

## Configuration

Create `.rgguide.toml` in the repo root:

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
min_confidence = 0.5

[rules]
ignore = ["naming-002", "logging-001"]  # Rules to exclude from output
```

Environment variables:
- `AZURE_DEVOPS_EXT_PAT` — ADO Personal Access Token
- `CLAUDE_OAUTH_TOKEN` — Claude API token (for LLM features)
- `RGGUIDE_LLM_PROVIDER` — Override LLM provider

## Architecture

```
rgguide/
├── analyzers/        # 8 codebase analyzers (naming, error_handling, etc.)
├── miners/           # ADO client, PR miner, comment clusterer, supplementary
├── scoring/          # Confidence, hotspot, trends
├── output/           # Guideline builder, changelog, markdown rendering
├── parsing/          # File scanner, tree-sitter parser, regex patterns
├── config.py         # Configuration loading (TOML + env + CLI)
├── cli.py            # Click CLI
└── pipeline.py       # Pipeline orchestrator
```

### Data Flow

```
repo → file_scanner → [sampled files] → analyzers → rules
                    → hotspot_analyzer → weighting
ADO  → pr_miner → comment_clusterer → PR rules
repo → supplementary_miner → org standard rules
                                          ↓
                              confidence scoring + trends
                                          ↓
                              guideline_builder → markdown output
```

## Guideline Categories

| Category | Source | What it detects |
|----------|--------|----------------|
| Naming Conventions | Codebase | PascalCase, snake_case, I-prefix, file naming |
| Error Handling | Codebase | try/catch patterns, HRESULT, exception types |
| Logging & Observability | Codebase | Log macros, trace levels, context info |
| Memory Management | Codebase | Smart pointers vs raw, RAII patterns |
| Testing | Codebase | GTest usage, fixtures, test naming |
| Project Structure | Codebase | api/src/mock/unittest conventions |
| Abstractions | Codebase | Interfaces, virtual methods, design patterns |
| Includes | Codebase | Header guards, include order, grouping |
| PR Review Standards | PR Mining | Reviewer comment themes and frequency |
| PR Quality Checklist | Supplementary | Org checklist cross-referenced with codebase |
| Architecture Decisions | Supplementary | ADR/RFC principles |

## Re-runnability

rgguide is designed for monthly incremental updates:

1. **Deterministic sampling** — same HEAD commit = same file sample
2. **Response caching** — ADO API responses cached 24h in `.rgguide-cache/`
3. **Trend tracking** — compares `confidence-report.json` across runs
4. **Changelog** — auto-generates diff of what changed

## Development

```bash
# Install dev dependencies
pip install -e ".[dev]"

# Run tests
pytest tests/ -v

# Run on RgManager
rgguide extract --repo Q:\src\Prelude\RgManager --no-llm --verbose
```

## License

Internal tool.
