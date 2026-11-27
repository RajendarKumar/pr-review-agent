"""Unit tests for diff parsing and file filtering."""

import unittest

from pr_review_agent.github.client import PRFile
from pr_review_agent.review.diff import extract_added_lines, risk_score, should_skip_file


class TestDiffHelpers(unittest.TestCase):
    def test_should_skip_lockfiles_and_generated(self) -> None:
        self.assertTrue(should_skip_file("package-lock.json"))
        self.assertTrue(should_skip_file("web/dist/app.min.js"))
        self.assertTrue(should_skip_file("proto/service_pb2.py"))
        self.assertFalse(should_skip_file("src/auth/login.py"))

    def test_extract_added_lines(self) -> None:
        patch = (
            "@@ -10,4 +10,5 @@ def foo():\n"
            "     x = 1\n"
            "-    y = 2\n"
            "+    y = 3\n"
            "+    z = 4\n"
            "     return x + y\n"
        )
        lines = extract_added_lines(patch)
        self.assertEqual(lines, {10, 11, 12, 13})

    def test_risk_score_prioritizes_security_and_api_files(self) -> None:
        auth_file = PRFile("src/auth/token.py", "modified", 10, 2, "")
        test_file = PRFile("tests/test_token.py", "modified", 30, 0, "")
        self.assertGreater(risk_score(auth_file), risk_score(test_file))


if __name__ == "__main__":
    unittest.main()
