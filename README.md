# AI PR Review Agent (Module A)

A lightweight, per-repo GitHub Actions service in Python that reviews pull request diffs and posts high-signal inline comments and a summary comment—never approving, blocking, or creating new branches.

## Features (Module A)
- **Diff-only review** with full-file and related-context loading.
- **Configurable LLM provider** (`openai`, `anthropic`, `gemini`, or any OpenAI-compatible endpoint) via environment variables so you can switch models/providers based on need or budget.
- **Secret redaction** before any code leaves the runner.
- **Noise control:** skips generated/lock/vendored files, enforces confidence thresholds and a per-PR comment cap (default `20`), and prioritizes highest-risk files on large PRs.
- **Incremental reviews:** skips already-posted comments on new commits.
- **Guardrails:** `AGENT_ENABLED` kill switch, `no-agent` PR label opt-out, draft PR skip, same-repo PRs only, and `dry-run` mode for shadow evaluation.

## Quick Start

1. Copy `.github/workflows/pr-review.yml` into your repository.
2. Add your LLM API key as a repository secret (e.g. `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, or `GEMINI_API_KEY`).
3. Optionally configure repository variables:
   - `AGENT_ENABLED`: `"true"` (default) or `"false"` to disable immediately
   - `LLM_PROVIDER`: `"openai"` | `"anthropic"` | `"gemini"`
   - `LLM_MODEL`: e.g. `"gpt-4o-mini"`, `"claude-3-5-sonnet-latest"`, `"gemini-2.5-flash"`
   - `AGENT_DRY_RUN`: `"true"` to log review output without posting to GitHub

## Local Development & Tests

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```
