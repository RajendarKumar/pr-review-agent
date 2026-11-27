"""Diff parsing, noise filtering, risk prioritization, and context loading."""

from __future__ import annotations

import os
import re
from pathlib import PurePosixPath
from typing import Set

from pr_review_agent.github.client import PRFile

_HUNK_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")

_LOCKFILES = {
    "package-lock.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    "poetry.lock",
    "pipfile.lock",
    "cargo.lock",
    "go.sum",
    "composer.lock",
    "gemfile.lock",
}

_SKIP_DIR_PARTS = {
    "node_modules",
    "vendor",
    "dist",
    "build",
    ".git",
    "__pycache__",
}

_SKIP_SUFFIXES = (
    ".min.js",
    ".min.css",
    ".map",
    ".svg",
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".pdf",
    ".lock",
)

_HIGH_RISK_KEYWORDS = ("auth", "security", "login", "token", "secret", "sql", "db", "query", "api", "controller")


def should_skip_file(filename: str) -> bool:
    """Return True if a file is generated, vendored, a lockfile, or binary/asset."""
    lower = filename.lower()
    path = PurePosixPath(lower)
    if path.name in _LOCKFILES:
        return True
    if any(part in _SKIP_DIR_PARTS for part in path.parts):
        return True
    if lower.endswith(_SKIP_SUFFIXES):
        return True
    if ".generated." in path.name or path.name.endswith("_pb2.py"):
        return True
    return False


def extract_added_lines(patch: str) -> Set[int]:
    """Return all RIGHT-side line numbers that appear as added or context lines in the diff."""
    valid_lines: Set[int] = set()
    if not patch:
        return valid_lines

    current_new_line = 0
    in_hunk = False
    for raw_line in patch.splitlines():
        match = _HUNK_RE.match(raw_line)
        if match:
            current_new_line = int(match.group(1))
            in_hunk = True
            continue
        if not in_hunk:
            continue
        if raw_line.startswith("+") and not raw_line.startswith("+++"):
            valid_lines.add(current_new_line)
            current_new_line += 1
        elif raw_line.startswith("-") and not raw_line.startswith("---"):
            continue
        elif raw_line.startswith("\\"):
            continue
        else:
            valid_lines.add(current_new_line)
            current_new_line += 1
    return valid_lines


def risk_score(pr_file: PRFile) -> int:
    """Heuristic score to prioritize high-risk source files on large PRs."""
    lower = pr_file.filename.lower()
    score = pr_file.additions + pr_file.deletions
    if any(kw in lower for kw in _HIGH_RISK_KEYWORDS):
        score += 500
    if "test" in lower or lower.endswith(".md"):
        score -= 100
    return score


def load_file_context(repo_root: str, filename: str, max_chars: int = 12000) -> str:
    """Read the full file from disk for surrounding context, bounded to max_chars."""
    full_path = os.path.normpath(os.path.join(repo_root, filename))
    root_abs = os.path.abspath(repo_root)
    if not os.path.abspath(full_path).startswith(root_abs):
        return ""
    if not os.path.isfile(full_path):
        return ""
    try:
        with open(full_path, "r", encoding="utf-8", errors="replace") as f:
            content = f.read(max_chars + 1)
    except OSError:
        return ""
    if len(content) > max_chars:
        return content[:max_chars] + "\n... [truncated]"
    return content
