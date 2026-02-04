# Codex Plan Review

## Critical
- **Idempotence risk (FR-022, Constitution IV):** Plan uses "random sample (500 files)" without a deterministic seed. That can change outputs run-to-run even with identical inputs. Add a fixed seed derived from repo state (e.g., commit hash + path list) or store a sampling manifest in the run snapshot so reruns reproduce the same sample set.

## Major
- **CLI/config coverage incomplete (FR-019, FR-008, FR-007):** Plan mentions Click but doesn't specify parameters for repo path, output dir, time window, ADO org/project/repo, PAT source, or `--no-llm`. Add explicit CLI flags and config precedence (env > config file > CLI or vice‑versa), and document defaults (e.g., 12 months).
- **Supplementary source gap (FR-020, Constitution III):** Plan lists PR-Quality-Checklist, ADRs, RFCs, CMake but omits **FoundationTools CppGuidelines.md** explicitly required by the constitution. Add parser/input location and how it is integrated/validated.
- **Hotspot weighting undefined (FR-012, Constitution III):** Plan states "weight guidelines by hotspot" but no method. Define a weighting scheme (e.g., guideline confidence = base confidence × hotspot_weight where weight is normalized change frequency; or annotate with "hotspot relevance" badge) to make behavior testable.
- **Test pattern handling ambiguity (FR-004, Constitution III):** Sampling strategy says skip `test/` in main scan yet test patterns are required. Clarify that `test/` is analyzed by `analyzers/testing.py` with separate scanning rules to avoid dropping coverage.

## Minor
- **Deterministic output ordering (FR-022):** Ensure stable ordering of rules, categories, and evidence lists to keep idempotence even when source order changes (e.g., sort by rule id/category + description).
- **LLM provider mismatch to repo expectations (FR-021):** Plan hard‑codes "Claude API (OAuth)". The spec/constitution don't mandate provider, but you should either make provider configurable or align with any existing org standard. Add a `--llm-provider`/config option and an "LLM off" mode for reproducibility.
- **ADO repo defaults (FR-007, Constitution "ADO project"):** Constitution specifies org/project/repo; plan doesn't mention defaults. Add default ADO base URL and repo name, with overrides.

## Suggestion
- Add explicit tests for: deterministic sampling; weighting logic; missing/invalid PAT handling; and zero‑PR window behavior. These make FR‑022, FR‑012, and edge cases verifiable.
