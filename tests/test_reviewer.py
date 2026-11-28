"""Unit tests for PRReviewer filtering, deduplication, and formatting."""

import json
import os
import unittest
from unittest.mock import patch

from pr_review_agent.config import AgentConfig
from pr_review_agent.github.client import ExistingComment, PRFile, PullRequestInfo
from pr_review_agent.llm.gateway import LLMProvider, LLMResponse
from pr_review_agent.review.reviewer import PRReviewer, format_inline_comment, format_summary_comment


class FakeLLM(LLMProvider):
    def __init__(self, payload: dict) -> None:
        super().__init__(model="fake-model", api_key="fake-key")
        self._payload = payload

    def _call_api(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        return LLMResponse(
            content=json.dumps(self._payload),
            model=self.model,
            input_tokens=100,
            output_tokens=50,
        )


class TestPRReviewer(unittest.TestCase):
    def _make_config(self) -> AgentConfig:
        with patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test", "AGENT_MAX_COMMENTS": "2"}, clear=True):
            return AgentConfig.from_env()

    def test_filters_confidence_invalid_lines_and_duplicates(self) -> None:
        cfg = self._make_config()
        pr = PullRequestInfo(
            number=12,
            title="Fix user lookup",
            body="Handles missing user",
            head_sha="abc123",
            base_sha="def456",
            is_draft=False,
            is_fork=False,
            labels=[],
        )
        files = [
            PRFile(
                filename="src/users.py",
                status="modified",
                additions=3,
                deletions=1,
                patch="@@ -1,3 +1,4 @@\n def get_user(uid):\n+    if uid is None:\n+        return None\n     return db.find(uid)\n",
            ),
            PRFile(filename="package-lock.json", status="modified", additions=100, deletions=50, patch="@@ -1 +1 @@\n+x"),
        ]
        existing = [
            ExistingComment(
                path="src/users.py",
                line=2,
                body="**[Medium] Already posted** (logic)\n\nOld reason",
            )
        ]
        llm_payload = {
            "pr_purpose": "Handle null user IDs in get_user.",
            "risk_level": "Low",
            "findings": [
                {
                    "path": "src/users.py",
                    "line": 2,
                    "severity": "Medium",
                    "category": "logic",
                    "title": "Already posted",
                    "reason": "Duplicate finding",
                    "suggestion": None,
                    "confidence": 0.9,
                },
                {
                    "path": "src/users.py",
                    "line": 3,
                    "severity": "High",
                    "category": "error_handling",
                    "title": "Raise ValueError instead of silent None",
                    "reason": "Callers expect a User or exception.",
                    "suggestion": "        raise ValueError('uid required')",
                    "confidence": 0.92,
                },
                {
                    "path": "src/users.py",
                    "line": 999,
                    "severity": "High",
                    "category": "logic",
                    "title": "Out of diff line",
                    "reason": "Should be dropped",
                    "suggestion": None,
                    "confidence": 0.95,
                },
                {
                    "path": "src/users.py",
                    "line": 4,
                    "severity": "Low",
                    "category": "logic",
                    "title": "Low confidence",
                    "reason": "Below threshold",
                    "suggestion": None,
                    "confidence": 0.4,
                },
            ],
        }

        reviewer = PRReviewer(config=cfg, llm=FakeLLM(llm_payload), repo_root=".")
        result = reviewer.review(pr=pr, files=files, existing_comments=existing)

        self.assertEqual(len(result.findings), 1)
        self.assertEqual(result.findings[0].line, 3)
        self.assertEqual(len(result.skipped_files), 1)
        self.assertEqual(result.skipped_files[0][0], "package-lock.json")

        inline_md = format_inline_comment(result.findings[0])
        self.assertIn("```suggestion", inline_md)
        summary_md = format_summary_comment(result, model_name="gemini/gemini-2.5-flash")
        self.assertIn("| High | 1 |", summary_md)
        self.assertIn("package-lock.json", summary_md)
        self.assertIn("| Input tokens | 100 |", summary_md)
        self.assertIn("| Output tokens | 50 |", summary_md)
        self.assertIn("| Total tokens | 150 |", summary_md)
        self.assertIn("| Estimated cost | ~$0.000045 |", summary_md)

        unknown_summary = format_summary_comment(result, model_name="custom/local-llm")
        self.assertIn("| Estimated cost | N/A |", unknown_summary)

        override_summary = format_summary_comment(
            result,
            model_name="custom/local-llm",
            input_cost_per_1m=1.0,
            output_cost_per_1m=2.0,
        )
        self.assertIn("| Estimated cost | ~$0.000200 |", override_summary)


if __name__ == "__main__":
    unittest.main()
