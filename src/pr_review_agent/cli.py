"""CLI entrypoint for running Module A PR Review in GitHub Actions."""

from __future__ import annotations

import json
import sys
from typing import Any, Dict, Optional

from pr_review_agent.config import AgentConfig
from pr_review_agent.github.client import GitHubClient
from pr_review_agent.llm.gateway import create_llm_provider
from pr_review_agent.review.reviewer import (
    PRReviewer,
    format_inline_comment,
    format_summary_comment,
)


def extract_pr_number(event_payload: Dict[str, Any]) -> Optional[int]:
    """Extract PR number from pull_request or issue_comment GitHub event payloads."""
    if "pull_request" in event_payload and isinstance(event_payload["pull_request"], dict):
        num = event_payload["pull_request"].get("number")
        return int(num) if num is not None else None
    if "issue" in event_payload and isinstance(event_payload["issue"], dict):
        issue = event_payload["issue"]
        if "pull_request" in issue:
            num = issue.get("number")
            return int(num) if num is not None else None
    return None


def main() -> int:
    """Run the Module A PR review pipeline."""
    config = AgentConfig.from_env()
    if not config.enabled:
        print("Agent disabled via AGENT_ENABLED=false. Skipping.")
        return 0

    if not config.github_token or not config.github_repository or not config.github_event_path:
        print("Missing required GitHub Actions environment variables.", file=sys.stderr)
        return 1

    with open(config.github_event_path, "r", encoding="utf-8") as f:
        event_payload = json.load(f)

    pr_number = extract_pr_number(event_payload)
    if pr_number is None:
        print("Event is not associated with a pull request. Skipping.")
        return 0

    gh = GitHubClient(
        token=config.github_token,
        repository=config.github_repository,
        api_url=config.github_api_url,
    )
    pr = gh.get_pull_request(pr_number)

    if pr.is_draft:
        print(f"PR #{pr.number} is a draft. Skipping.")
        return 0
    if pr.is_fork:
        print(f"PR #{pr.number} is from a fork. Skipping per v1 guardrail.")
        return 0
    if "no-agent" in pr.labels:
        print(f"PR #{pr.number} has 'no-agent' label. Skipping.")
        return 0

    files = gh.list_pr_files(pr.number)
    existing_comments = gh.list_review_comments(pr.number)
    llm = create_llm_provider(config)

    reviewer = PRReviewer(config=config, llm=llm, repo_root=".")
    result = reviewer.review(pr=pr, files=files, existing_comments=existing_comments)

    summary_body = format_summary_comment(
        result,
        model_name=f"{config.llm_provider}/{config.llm_model}",
        input_cost_per_1m=config.llm_input_cost_per_1m,
        output_cost_per_1m=config.llm_output_cost_per_1m,
    )
    inline_comments = [
        {
            "path": f.path,
            "line": f.line,
            "side": "RIGHT",
            "body": format_inline_comment(f),
        }
        for f in result.findings
    ]

    if config.dry_run:
        print("=== DRY RUN: SUMMARY ===")
        print(summary_body)
        print(f"=== DRY RUN: INLINE COMMENTS ({len(inline_comments)}) ===")
        print(json.dumps(inline_comments, indent=2))
        return 0

    gh.post_review(
        pr_number=pr.number,
        commit_id=pr.head_sha,
        summary_body=summary_body,
        inline_comments=inline_comments,
    )
    print(f"Posted review on PR #{pr.number} with {len(inline_comments)} inline comment(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
