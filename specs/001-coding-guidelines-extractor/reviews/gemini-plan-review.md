# Gemini Plan Review

## Major
- **[Alignment] Plan for Manual Validation of PR Comment Clustering is Missing:** The constitution's "Quality Gates" section explicitly requires that "PR comment clustering must be validated against manual samples." The plan creates `comment_clusterer.py` using LLM but does not describe the process or tooling for this validation. Suggest creating a validation script that outputs a mapping of each comment to its AI-assigned category for human review.

## Minor
- **[Completeness] PR Date Range Configuration Not Exposed:** Spec requires configurable time window (FR-008, FR-019) with default 12 months. CLI design doesn't include a parameter for this. Add `--pr-time-window-days` option.
- **[Gaps] LLM Provider Authentication Is Undefined:** Plan mentions "OAuth token from subscription" for Claude API but doesn't define a clear mechanism. Suggest explicit env var (e.g., `CLAUDE_API_KEY`) to maintain consistency with ADO PAT handling.
- **[Technical Feasibility] Risk of Stale C++ Grammar Not Captured:** Grammar could become stale as codebase adopts C++20/23. Add this to risk assessment with mitigation: periodic grammar updates + test suite with modern syntax samples.

## Suggestions
- **Add a `--dry-run` Mode:** Users can verify configuration and scope before committing to a full run. Report file counts, hotspot files, PR counts without executing expensive analysis.
- **Consider a Mechanism to Ignore Rules:** Add a config file (e.g., `.rgguide.toml`) where users can list rule IDs to exclude from output. Gives teams control over the final document.
