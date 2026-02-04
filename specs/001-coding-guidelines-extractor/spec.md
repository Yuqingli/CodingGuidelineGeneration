# Feature Specification: C++ Coding Guidelines Extractor

**Feature Branch**: `1-coding-guidelines-extractor`
**Created**: 2026-02-03
**Status**: Draft
**Input**: Build a re-runnable Python CLI tool that extracts coding guidelines from the RgManager C++ codebase by mining codebase patterns and PR review history.

## User Scenarios & Testing

### User Story 1 - Extract Guidelines from Codebase (Priority: P1)

A team lead wants to understand the actual coding patterns used across the RgManager C++ project. They run the tool pointing at the local repo checkout, and it analyzes source files to extract naming conventions, error handling patterns, logging usage, project structure conventions, and common abstractions — producing a comprehensive Markdown guidelines document.

**Why this priority**: This is the core value proposition — turning implicit codebase patterns into explicit, documented guidelines. Without this, there's no tool.

**Independent Test**: Can be tested by running the CLI against the local RgManager checkout and verifying a well-structured `coding-guidelines.md` is produced with categorized rules and confidence scores.

**Acceptance Scenarios**:

1. **Given** a local clone of RgManager, **When** the user runs `rgguide extract --repo Q:\src\Prelude\RgManager`, **Then** a `coding-guidelines.md` file is produced containing categorized guidelines with confidence percentages.
2. **Given** the same repo, **When** the user runs the tool twice without changes, **Then** the output is identical (idempotent).
3. **Given** a repo with 6000+ C++ files, **When** the tool runs, **Then** it completes within a reasonable time (under 30 minutes) using sampling and hotspot prioritization.

---

### User Story 2 - Mine PR Review Comments (Priority: P1)

A team lead wants to capture tribal knowledge from code reviews. The tool connects to Azure DevOps, fetches completed PRs merged to main in the past 12 months, extracts resolved review comment threads, and clusters them into guideline themes (naming, error handling, performance, etc.).

**Why this priority**: PR comments are the richest source of team-enforced standards. This is equally critical as codebase analysis — together they form the two pillars of the tool.

**Independent Test**: Can be tested by running the PR mining module with ADO credentials and verifying that review comments are fetched, filtered, and clustered into thematic groups.

**Acceptance Scenarios**:

1. **Given** valid ADO credentials (PAT), **When** the user runs `rgguide extract --repo Q:\src\Prelude\RgManager --mine-prs`, **Then** the tool fetches completed PRs from the past 12 months and incorporates PR comment insights into the guidelines document.
2. **Given** a PR with resolved review threads, **When** the tool processes it, **Then** only resolved/completed comment threads are extracted (not active/abandoned).
3. **Given** 178+ commits to main in 12 months, **When** the tool processes all associated PRs, **Then** it clusters recurring review themes and reports the frequency of each theme.

---

### User Story 3 - Hotspot-Weighted Guidelines (Priority: P2)

A developer wants to know which coding patterns matter most for the files they're likely to touch. The tool identifies "hotspot" files (most frequently changed in git history) and weights guideline coverage accordingly — patterns in hot files get higher visibility.

**Why this priority**: Not all files are equal. Guidelines for frequently-changed files have more practical impact than guidelines for dormant code.

**Independent Test**: Can be tested by running hotspot analysis on git log and verifying that a `hotspot-report.md` is produced ranking files by change frequency.

**Acceptance Scenarios**:

1. **Given** a repo with git history, **When** the tool runs, **Then** a `hotspot-report.md` is produced listing the top N most-changed files with change counts.
2. **Given** hotspot data, **When** the guidelines document is generated, **Then** guidelines observed in hotspot files are flagged or weighted higher in the output.

---

### User Story 4 - Confidence Scoring (Priority: P2)

A team lead reviewing the generated guidelines wants to know how strongly each rule is followed. Each guideline includes a confidence score showing what percentage of the codebase adheres to it, the sample size, and (on re-runs) a trend indicator.

**Why this priority**: Confidence scoring distinguishes this tool from a generic style guide — it provides evidence-based, quantitative backing for every rule.

**Independent Test**: Can be tested by checking that every rule in the output includes percentage, sample size, and that a `confidence-report.json` is produced.

**Acceptance Scenarios**:

1. **Given** an extracted guideline (e.g., "Use snake_case for local variables"), **When** the tool processes 1000 source files, **Then** the guideline shows "87% adherence (1000 files sampled)".
2. **Given** a previous run's `confidence-report.json` exists, **When** the tool runs again, **Then** each guideline shows a trend indicator (↑ improving, ↓ declining, → stable).

---

### User Story 5 - Incremental Updates & Changelog (Priority: P2)

A team lead runs the tool monthly. On subsequent runs, the tool compares against the previous output and produces a changelog highlighting what's new, what changed, and what was removed.

**Why this priority**: Re-runnability is a core requirement. Without incremental diffing, each run is a standalone snapshot with no sense of evolution.

**Independent Test**: Can be tested by running the tool twice (with a code change between runs) and verifying a `changelog.md` is produced with meaningful diffs.

**Acceptance Scenarios**:

1. **Given** a previous run output exists, **When** the tool runs again, **Then** a `changelog.md` is produced showing added, modified, and removed guidelines.
2. **Given** a new PR was merged since last run, **When** the tool runs, **Then** the changelog reflects any new patterns or review themes from that PR.

---

### User Story 6 - Supplementary Source Integration (Priority: P3)

A team lead wants the generated guidelines to incorporate existing team documentation — the PR-Quality-Checklist.md, ADRs, RFCs, and the FoundationTools CppGuidelines.md. These serve as baseline expectations that the tool validates against actual practice.

**Why this priority**: These documents represent the team's stated intentions. Comparing stated vs. actual practice reveals gaps and inconsistencies.

**Independent Test**: Can be tested by providing supplementary docs and verifying they appear as referenced baseline rules in the output.

**Acceptance Scenarios**:

1. **Given** a PR-Quality-Checklist.md exists in the repo, **When** the tool runs, **Then** checklist items appear in the guidelines with adherence scores showing how well the codebase follows them.
2. **Given** ADRs exist in `docs/adr/`, **When** the tool runs, **Then** architectural principles from ADRs are cross-referenced against code patterns.

---

### Edge Cases

- What happens when ADO API credentials are expired or invalid? → Clear error message with instructions to regenerate PAT.
- What happens when a source file can't be parsed (binary, corrupted, non-UTF8)? → Skip with a warning, don't fail the entire run.
- What happens when there are zero PRs in the timeframe? → Produce guidelines from codebase analysis only, note PR mining was skipped.
- What happens when the repo has no git history? → Hotspot analysis is skipped, other analyses proceed.
- What happens when the previous run output is corrupted? → Start fresh, note that incremental diff was unavailable.

## Requirements

### Functional Requirements

- **FR-001**: System MUST analyze C++ source files (.cpp, .h, .hpp) to extract naming conventions (variables, functions, classes, namespaces, files).
- **FR-002**: System MUST extract error handling patterns (exception types, error codes, HRESULT usage, try/catch patterns).
- **FR-003**: System MUST extract logging patterns (log levels, log macros, contextual information inclusion).
- **FR-004**: System MUST extract testing patterns (test framework, naming conventions, fixture patterns, mock usage).
- **FR-005**: System MUST extract project structure conventions (directory layout, file organization, header/source separation).
- **FR-006**: System MUST extract common abstractions (base classes, interfaces, design patterns in use).
- **FR-007**: System MUST connect to Azure DevOps REST API to fetch completed PRs merged to main branch.
- **FR-008**: System MUST filter PRs to the configurable time window (default: 12 months).
- **FR-009**: System MUST extract resolved review comment threads from PRs.
- **FR-010**: System MUST cluster PR comments into thematic categories (naming, error handling, performance, architecture, etc.).
- **FR-011**: System MUST perform git log analysis to identify hotspot files (most frequently changed).
- **FR-012**: System MUST weight guidelines by hotspot relevance.
- **FR-013**: System MUST compute confidence scores (percentage adherence + sample size) for each extracted guideline.
- **FR-014**: System MUST compute trend indicators when a previous confidence report exists.
- **FR-015**: System MUST produce a single `coding-guidelines.md` organized by category.
- **FR-016**: System MUST produce a `confidence-report.json` with machine-readable confidence data.
- **FR-017**: System MUST produce a `hotspot-report.md` listing most-changed files.
- **FR-018**: System MUST produce a `changelog.md` when a previous run output exists.
- **FR-019**: System MUST be invokable as a CLI tool with configurable parameters (repo path, output dir, time window, ADO credentials).
- **FR-020**: System MUST integrate supplementary sources (PR-Quality-Checklist.md, ADRs, RFCs) when available.
- **FR-021**: System MUST use LLM-assisted analysis for complex pattern recognition where regex is insufficient (e.g., classifying comment themes, identifying design patterns).
- **FR-022**: System MUST be idempotent — same input produces same output.

### Key Entities

- **Guideline Rule**: A single coding guideline with category, description, evidence, confidence score, and source (codebase/PR/supplementary).
- **Confidence Score**: Percentage adherence, sample size, and trend direction.
- **PR Comment Cluster**: A group of related review comments sharing a common theme, with frequency count and representative examples.
- **Hotspot File**: A source file ranked by change frequency, with associated guidelines.
- **Run Snapshot**: A timestamped output of a complete tool run, enabling incremental comparison.

## Success Criteria

### Measurable Outcomes

- **SC-001**: Tool produces a comprehensive coding guidelines document covering at least 5 distinct categories (naming, error handling, logging, testing, project structure) in a single run.
- **SC-002**: Each guideline rule includes a quantitative confidence score with percentage and sample size.
- **SC-003**: Tool completes a full extraction on the RgManager codebase (6000+ files, ~178 PRs) within 30 minutes.
- **SC-004**: PR comment mining captures and categorizes at least 80% of resolved review threads from the past 12 months.
- **SC-005**: On re-run with no code changes, the tool produces identical output (idempotent).
- **SC-006**: On re-run after changes, a meaningful changelog is produced highlighting what evolved.
- **SC-007**: Hotspot analysis correctly identifies the top 50 most-changed files and their associated patterns.
- **SC-008**: A new team member can read the generated guidelines document and understand the team's coding standards within 15 minutes.
