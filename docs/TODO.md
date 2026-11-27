# Project TODO & Deferred Scope

## Confirmed v1 Scope (Module A Only)
- **Module A (PR Review):** Inline diff comments + summary comment on the PR (`COMMENT`-only, never approves/blocks, no new branches created).
- **Scan Scope:** PR diff only (with full file, direct callers/interfaces/tests, and PR description for context).
- **LLM Provider:** Configurable via environment/settings (`openai`, `anthropic`, `gemini`, or custom OpenAI-compatible endpoint) so provider/model can be switched per need or budget.
- **Install Model:** Per-repo GitHub Actions workflow.
- **Visibility:** Public repositories first.

## Deferred / Backlog
- [ ] **Data-retention policy:** Define approved LLM providers and zero-retention / private-network requirements.
- [ ] **Private repo support & CodeQL licensing:** Evaluate GitHub Code Security (CodeQL) licensing vs. open-source analyzers when expanding to private repositories.
- [ ] **Build & sandbox registry access:** Determine build tools (Maven, Gradle, pip, npm) and private registry/secret access needed for sandboxed validation.
- [ ] **SCA dependency bumps:** Decide whether vulnerable dependency version-bump PRs are included in v1 (once Module B/C are in scope).
- [ ] **Module B (Static Analysis & Vulnerability Detection):** Deterministic analyzers (Semgrep, Bandit, SpotBugs, etc.), SARIF normalization, and LLM triage.
- [ ] **Module C (Auto-Fix & Fix PR):** Minimal patch generation, sandbox build/test/re-scan validation loop, and `agent/fix/*` PR creation.
- [ ] **Module A P1 Enhancements:** `.pr-agent.yml` per-repo config, `/agent explain` and `/agent ignore` follow-up commands, and feedback learning from 👍/👎 reactions.
