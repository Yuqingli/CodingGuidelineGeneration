# Codex Tasks Review

## Coverage
- Generally good coverage of plan phases and spec requirements.
- Missing `--mine-prs` flag (spec uses it in acceptance scenario).
- Missing changelog integration into CLI pipeline (T035/T036 exist but no task wires them into T023 pipeline).
- Missing trend data plumbing into output/rule model (T033/T034 compute trends but no task adds trend fields to GuidelineRule or builder).

## Ordering
- T044 (LLM into abstractions) depends on T017 + T009 (hotspot) but dependency not called out.
- T034 (trend column) depends on trends being in data structures — no explicit task for that.

## Granularity
- T037 too large: bundles PR-Quality-Checklist, ADRs, RFCs, CMake parsing + ADO fetch. Split by source type.
- T023 large orchestration task: split into "pipeline assembly" and "CLI UX/progress".
- T025 mixes API client + caching + backoff + file items. Could split.
- T019/T020 tightly coupled, could use a "data model enrichment" task.

## Gaps
- Missing tests: test_confidence.py, test_trends.py, test_guideline_builder.py, test_markdown_renderer.py, test_changelog.py.
- Missing explicit handling for spec edge cases (invalid PAT, zero PRs, no git history, corrupted previous output).
- Missing conftest.py fixture setup task.
