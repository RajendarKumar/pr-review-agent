"""Unit tests for secret redaction."""

import unittest

from pr_review_agent.llm.redactor import redact_secrets


class TestRedactor(unittest.TestCase):
    def test_redacts_common_tokens_and_keys(self) -> None:
        raw = (
            "aws=AKIAIOSFODNN7EXAMPLE\n"
            "gh=ghp_1234567890abcdefghij1234567890\n"
            "openai=sk-proj1234567890abcdefghij123456\n"
            "api_key = 'super_secret_value_123'\n"
            "Authorization: Bearer my.jwt.token_value\n"
        )
        redacted = redact_secrets(raw)
        self.assertNotIn("AKIAIOSFODNN7EXAMPLE", redacted)
        self.assertNotIn("ghp_1234567890", redacted)
        self.assertNotIn("sk-proj1234567890", redacted)
        self.assertNotIn("super_secret_value_123", redacted)
        self.assertNotIn("my.jwt.token_value", redacted)
        self.assertIn("[REDACTED_AWS_KEY]", redacted)
        self.assertIn("[REDACTED_GITHUB_TOKEN]", redacted)
        self.assertIn("[REDACTED_API_KEY]", redacted)

    def test_preserves_normal_code(self) -> None:
        code = "def add(a: int, b: int) -> int:\n    return a + b\n"
        self.assertEqual(redact_secrets(code), code)


if __name__ == "__main__":
    unittest.main()
