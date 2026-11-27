"""GitHub REST API client for reading PRs and posting COMMENT-only reviews."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Dict, List


@dataclass(frozen=True)
class PullRequestInfo:
    """Metadata for a GitHub pull request."""

    number: int
    title: str
    body: str
    head_sha: str
    base_sha: str
    is_draft: bool
    is_fork: bool
    labels: List[str]


@dataclass(frozen=True)
class PRFile:
    """A changed file in a pull request."""

    filename: str
    status: str
    additions: int
    deletions: int
    patch: str


@dataclass(frozen=True)
class ExistingComment:
    """An existing inline review comment on the PR."""

    path: str
    line: int
    body: str


class GitHubError(RuntimeError):
    """Raised when a GitHub API request fails."""


class GitHubClient:
    """Minimal GitHub REST API client using stdlib urllib."""

    def __init__(self, token: str, repository: str, api_url: str = "https://api.github.com") -> None:
        self.token = token
        self.repository = repository
        self.api_url = api_url.rstrip("/")

    def _request(self, method: str, path: str, payload: Any = None) -> Any:
        url = f"{self.api_url}{path}"
        headers = {
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {self.token}",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "pr-review-agent/0.1",
        }
        data = None
        if payload is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(payload).encode("utf-8")

        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw) if raw else None
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace") if exc.fp else str(exc)
            raise GitHubError(f"GitHub API {method} {path} failed ({exc.code}): {body[:500]}") from exc
        except urllib.error.URLError as exc:
            raise GitHubError(f"GitHub API network error for {path}: {exc}") from exc

    def get_pull_request(self, pr_number: int) -> PullRequestInfo:
        """Fetch pull request metadata."""
        data = self._request("GET", f"/repos/{self.repository}/pulls/{pr_number}")
        head_repo = (data.get("head") or {}).get("repo") or {}
        base_repo = (data.get("base") or {}).get("repo") or {}
        is_fork = head_repo.get("full_name") != base_repo.get("full_name")
        labels = [lbl.get("name", "") for lbl in data.get("labels", []) if lbl.get("name")]

        return PullRequestInfo(
            number=int(data["number"]),
            title=data.get("title") or "",
            body=data.get("body") or "",
            head_sha=(data.get("head") or {}).get("sha") or "",
            base_sha=(data.get("base") or {}).get("sha") or "",
            is_draft=bool(data.get("draft", False)),
            is_fork=is_fork,
            labels=labels,
        )

    def list_pr_files(self, pr_number: int) -> List[PRFile]:
        """List all changed files in the PR across pages."""
        files: List[PRFile] = []
        page = 1
        while True:
            batch = self._request(
                "GET",
                f"/repos/{self.repository}/pulls/{pr_number}/files?per_page=100&page={page}",
            )
            if not batch:
                break
            for item in batch:
                files.append(
                    PRFile(
                        filename=item["filename"],
                        status=item.get("status", "modified"),
                        additions=int(item.get("additions", 0)),
                        deletions=int(item.get("deletions", 0)),
                        patch=item.get("patch") or "",
                    )
                )
            if len(batch) < 100:
                break
            page += 1
        return files

    def list_review_comments(self, pr_number: int) -> List[ExistingComment]:
        """List existing inline review comments for incremental deduplication."""
        comments: List[ExistingComment] = []
        page = 1
        while True:
            batch = self._request(
                "GET",
                f"/repos/{self.repository}/pulls/{pr_number}/comments?per_page=100&page={page}",
            )
            if not batch:
                break
            for item in batch:
                line = item.get("line") or item.get("original_line")
                if item.get("path") and line:
                    comments.append(
                        ExistingComment(
                            path=item["path"],
                            line=int(line),
                            body=item.get("body") or "",
                        )
                    )
            if len(batch) < 100:
                break
            page += 1
        return comments

    def post_review(
        self,
        pr_number: int,
        commit_id: str,
        summary_body: str,
        inline_comments: List[Dict[str, Any]],
    ) -> None:
        """Submit a COMMENT-only review on the PR (never approves or requests changes)."""
        payload: Dict[str, Any] = {
            "commit_id": commit_id,
            "body": summary_body,
            "event": "COMMENT",
            "comments": inline_comments,
        }
        self._request("POST", f"/repos/{self.repository}/pulls/{pr_number}/reviews", payload=payload)
