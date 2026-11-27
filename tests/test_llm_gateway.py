"""Unit tests for configurable LLM provider factory."""

import os
import unittest
from unittest.mock import patch

from pr_review_agent.config import AgentConfig
from pr_review_agent.llm.gateway import (
    AnthropicProvider,
    GeminiProvider,
    LLMError,
    OpenAIProvider,
    create_llm_provider,
)


class TestLLMGateway(unittest.TestCase):
    def test_selects_openai_by_default(self) -> None:
        with patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test-12345678901234567890"}, clear=True):
            cfg = AgentConfig.from_env()
            provider = create_llm_provider(cfg)
            self.assertIsInstance(provider, OpenAIProvider)
            self.assertEqual(provider.model, "gpt-4o-mini")

    def test_selects_anthropic_and_custom_model(self) -> None:
        env = {
            "LLM_PROVIDER": "anthropic",
            "LLM_MODEL": "claude-3-5-haiku-latest",
            "ANTHROPIC_API_KEY": "sk-ant-test-key",
        }
        with patch.dict(os.environ, env, clear=True):
            cfg = AgentConfig.from_env()
            provider = create_llm_provider(cfg)
            self.assertIsInstance(provider, AnthropicProvider)
            self.assertEqual(provider.model, "claude-3-5-haiku-latest")

    def test_selects_gemini(self) -> None:
        env = {
            "LLM_PROVIDER": "gemini",
            "GEMINI_API_KEY": "AIzaSyTestKey12345",
        }
        with patch.dict(os.environ, env, clear=True):
            cfg = AgentConfig.from_env()
            provider = create_llm_provider(cfg)
            self.assertIsInstance(provider, GeminiProvider)
            self.assertEqual(provider.model, "gemini-2.5-flash")

    def test_raises_on_unknown_provider(self) -> None:
        env = {"LLM_PROVIDER": "unknown", "LLM_API_KEY": "abc"}
        with patch.dict(os.environ, env, clear=True):
            cfg = AgentConfig.from_env()
            with self.assertRaises(LLMError):
                create_llm_provider(cfg)


if __name__ == "__main__":
    unittest.main()
