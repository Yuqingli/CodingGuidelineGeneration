# Revision Notes — Plan (Round 1)

## Addressed

### From Codex
- [Critical] **Idempotence/deterministic sampling** — Changed "random sample" to deterministic seed from HEAD commit hash + sorted file paths. Sampling manifest stored in confidence-report.json.
- [Major] **CLI/config coverage** — Added full CLI interface design section with all flags, config file format (.rgguide.toml), and precedence rules (CLI > env > config > defaults).
- [Major] **FoundationTools CppGuidelines.md** — Added dedicated section explaining how it's fetched from ADO and cross-referenced against observed patterns.
- [Major] **Hotspot weighting** — Added concrete weighting scheme: normalized change frequency, hotspot_relevance per rule, 🔥 badge for hot rules, sorting formula.
- [Major] **Test pattern handling** — Clarified that test/ and unittest/ directories are scanned separately by analyzers/testing.py, excluded from main code pattern scan.
- [Minor] **Deterministic output ordering** — Added stable sort by (category, rule_id) for all rules and alphabetical sort for evidence lists.
- [Minor] **LLM provider configurability** — Added --llm-provider flag and --no-llm mode for reproducibility.
- [Minor] **ADO repo defaults** — Added defaults in CLI section and config file.
- [Suggestion] **Testing** — Will add explicit tests for deterministic sampling, weighting logic, PAT handling, and zero-PR scenarios during implementation.

### From Gemini
- [Major] **PR comment clustering validation** — Added validation approach section: generate CSV for manual review, 80% accuracy threshold, re-run if below.
- [Minor] **PR date range configuration** — Added --pr-time-window-days CLI flag.
- [Minor] **LLM auth** — Defined CLAUDE_OAUTH_TOKEN env var for Claude API auth.
- [Minor] **Stale grammar risk** — Added to risk assessment table with mitigation.
- [Suggestion] **--dry-run mode** — Added to CLI interface.
- [Suggestion] **Rule ignore mechanism** — Added `[rules] ignore` in .rgguide.toml config.

## Deferred
- None

## Rejected
- None
