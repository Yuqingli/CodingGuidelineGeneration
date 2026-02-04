# RgGuide Constitution

## Mission

Build a re-runnable tool that extracts coding guidelines from the RgManager C++ codebase by mining two primary sources — codebase patterns and PR review history — and produces a single Markdown guideline document with confidence scoring.

## Core Principles

### I. Evidence-Based Guidelines
Every guideline rule MUST be backed by evidence from the codebase or PR history. No aspirational rules — only patterns that are actually practiced or enforced by the team. Each rule includes a confidence score (percentage of files/PRs that follow it).

### II. Two-Source Mining
1. **Codebase Pattern Extraction:** Static analysis of the RgManager C++ source tree to identify naming conventions, error handling, logging patterns, testing patterns, project structure, and common abstractions.
2. **PR Comment Mining:** ADO API to fetch completed PRs (past 12 months, merged to main), extract resolved review comment threads, and cluster recurring feedback into guideline rules.

### III. Supplementary Sources
- **PR-Quality-Checklist.md** — existing team expectations (baseline input)
- **ADRs & RFCs** — architectural principles from `docs/adr/` and `docs/rfcs/`
- **FoundationTools CppGuidelines.md** — org-level C++ standards (referenced in checklist)
- **CMake/build config** — compiler flags, warnings, build conventions
- **Hotspot analysis** — files changed most frequently get weighted guideline coverage
- **Test patterns** — existing test framework usage, naming, structure

### IV. Re-Runnability
The tool MUST be idempotent and re-runnable. Running it again (e.g., monthly) produces updated guidelines reflecting the latest codebase state and recent PRs. Support incremental updates: diff against a previous guideline run and highlight what changed.

### V. Confidence Scoring
Every extracted guideline includes a confidence metric:
- **Percentage adherence** — e.g., "92% of source files use `snake_case` for local variables"
- **Sample size** — how many files/PRs the score is based on
- **Trend** (on re-runs) — ↑ improving, ↓ declining, → stable

### VI. Single Markdown Output
The primary output is a single, well-structured Markdown document organized by category (naming, structure, error handling, testing, logging, architecture, etc.). Suitable for inclusion in a repo wiki or onboarding docs.

## Technical Constraints

### Language & Runtime
- **Tool language:** Python 3.11+ (available on the dev machine)
- **Target codebase:** C++ (RgManager at `Q:\src\Prelude\RgManager`)
- **ADO API:** Azure DevOps REST API for PR/comment mining (PAT auth via `AZURE_DEVOPS_EXT_PAT` env var)
- **ADO project:** `msdata.visualstudio.com/Database Systems`, repo: `RgManager`

### Codebase Analysis Approach
- Use file system traversal + regex/AST-lite parsing for C++ pattern extraction (no full compiler required)
- Sample strategically: prioritize hotspot files (most-changed in git history)
- Use LLM summarization for complex pattern recognition where regex is insufficient

### PR Mining Approach
- ADO REST API: `GET /git/repositories/{repo}/pullrequests?status=completed&targetRefName=refs/heads/main`
- Fetch PR threads: `GET /git/pullrequests/{id}/threads`
- Filter: resolved threads with comments, past 12 months
- Cluster comments by theme (naming, error handling, performance, etc.)

### Output Structure
```
guidelines/
├── coding-guidelines.md      # The main output document
├── confidence-report.json    # Machine-readable confidence data
├── hotspot-report.md         # Most-changed files analysis
└── changelog.md              # Diff from previous run (if exists)
```

## Quality Gates

- Tool must have unit tests for core extraction logic
- PR comment clustering must be validated against manual samples
- Confidence scores must be verifiable (reproducible from raw data)
- Output Markdown must render correctly in ADO wiki and GitHub

## Governance

This constitution defines the scope and principles for RgGuide. All specs, plans, and implementations must align with these principles. Amendments require documentation and rationale.

**Version:** 1.0.0 | **Ratified:** 2026-02-03 | **Last Amended:** 2026-02-03
