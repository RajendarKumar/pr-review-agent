"""Model-agnostic LLM gateway supporting OpenAI, Anthropic, and Gemini."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Dict, Optional

from pr_review_agent.config import AgentConfig
from pr_review_agent.llm.redactor import redact_secrets


@dataclass(frozen=True)
class LLMResponse:
    """Normalized response from any LLM provider."""

    content: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0


class LLMError(RuntimeError):
    """Raised when an LLM call fails after retries."""


class LLMProvider(ABC):
    """Abstract interface for configurable LLM providers."""

    def __init__(self, model: str, api_key: str, timeout_seconds: int = 60, max_tokens: int = 4096) -> None:
        self.model = model
        self.api_key = api_key
        self.timeout_seconds = timeout_seconds
        self.max_tokens = max_tokens

    def complete(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        """Redact secrets from prompts and invoke the underlying provider with retries."""
        safe_system = redact_secrets(system_prompt)
        safe_user = redact_secrets(user_prompt)

        last_error: Optional[Exception] = None
        for attempt in range(3):
            try:
                return self._call_api(safe_system, safe_user)
            except urllib.error.HTTPError as exc:
                last_error = exc
                if exc.code in (429, 500, 502, 503, 504) and attempt < 2:
                    time.sleep(2**attempt)
                    continue
                body = exc.read().decode("utf-8", errors="replace") if exc.fp else str(exc)
                raise LLMError(f"LLM HTTP {exc.code}: {body[:500]}") from exc
            except (urllib.error.URLError, TimeoutError) as exc:
                last_error = exc
                if attempt < 2:
                    time.sleep(2**attempt)
                    continue
                raise LLMError(f"LLM network error: {exc}") from exc

        raise LLMError(f"LLM call failed: {last_error}")

    @abstractmethod
    def _call_api(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        """Execute provider-specific HTTP request."""

    def _post_json(self, url: str, headers: Dict[str, str], payload: Dict[str, Any]) -> Dict[str, Any]:
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
            return json.loads(resp.read().decode("utf-8"))


class OpenAIProvider(LLMProvider):
    """OpenAI (and OpenAI-compatible) Chat Completions provider."""

    def __init__(
        self,
        model: str,
        api_key: str,
        base_url: Optional[str] = None,
        timeout_seconds: int = 60,
        max_tokens: int = 4096,
    ) -> None:
        super().__init__(model=model, api_key=api_key, timeout_seconds=timeout_seconds, max_tokens=max_tokens)
        self.base_url = (base_url or "https://api.openai.com/v1").rstrip("/")

    def _call_api(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        url = f"{self.base_url}/chat/completions"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }
        payload = {
            "model": self.model,
            "temperature": 0.1,
            "max_tokens": self.max_tokens,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        raw = self._post_json(url, headers, payload)
        content = raw["choices"][0]["message"]["content"]
        usage = raw.get("usage", {})
        return LLMResponse(
            content=content,
            model=raw.get("model", self.model),
            input_tokens=int(usage.get("prompt_tokens", 0)),
            output_tokens=int(usage.get("completion_tokens", 0)),
        )


class AnthropicProvider(LLMProvider):
    """Anthropic Messages API provider."""

    def __init__(
        self,
        model: str,
        api_key: str,
        base_url: Optional[str] = None,
        timeout_seconds: int = 60,
        max_tokens: int = 4096,
    ) -> None:
        super().__init__(model=model, api_key=api_key, timeout_seconds=timeout_seconds, max_tokens=max_tokens)
        self.base_url = (base_url or "https://api.anthropic.com/v1").rstrip("/")

    def _call_api(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        url = f"{self.base_url}/messages"
        headers = {
            "Content-Type": "application/json",
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
        }
        payload = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "temperature": 0.1,
            "system": system_prompt,
            "messages": [{"role": "user", "content": user_prompt}],
        }
        raw = self._post_json(url, headers, payload)
        blocks = raw.get("content", [])
        text = "".join(b.get("text", "") for b in blocks if b.get("type") == "text")
        usage = raw.get("usage", {})
        return LLMResponse(
            content=text,
            model=raw.get("model", self.model),
            input_tokens=int(usage.get("input_tokens", 0)),
            output_tokens=int(usage.get("output_tokens", 0)),
        )


class GeminiProvider(LLMProvider):
    """Google Gemini generateContent API provider."""

    def __init__(
        self,
        model: str,
        api_key: str,
        base_url: Optional[str] = None,
        timeout_seconds: int = 60,
        max_tokens: int = 4096,
    ) -> None:
        super().__init__(model=model, api_key=api_key, timeout_seconds=timeout_seconds, max_tokens=max_tokens)
        self.base_url = (base_url or "https://generativelanguage.googleapis.com/v1beta").rstrip("/")

    def _call_api(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        url = f"{self.base_url}/models/{self.model}:generateContent?key={self.api_key}"
        headers = {"Content-Type": "application/json"}
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0.1,
                "maxOutputTokens": self.max_tokens,
                "responseMimeType": "application/json",
            },
        }
        raw = self._post_json(url, headers, payload)
        candidates = raw.get("candidates", [])
        parts = candidates[0].get("content", {}).get("parts", []) if candidates else []
        text = "".join(p.get("text", "") for p in parts)
        usage = raw.get("usageMetadata", {})
        return LLMResponse(
            content=text,
            model=self.model,
            input_tokens=int(usage.get("promptTokenCount", 0)),
            output_tokens=int(usage.get("candidatesTokenCount", 0)),
        )


def create_llm_provider(config: AgentConfig) -> LLMProvider:
    """Instantiate the configured LLM provider."""
    if not config.llm_api_key:
        raise LLMError(f"Missing API key for LLM provider '{config.llm_provider}'.")

    providers = {
        "openai": OpenAIProvider,
        "anthropic": AnthropicProvider,
        "gemini": GeminiProvider,
    }
    provider_cls = providers.get(config.llm_provider)
    if provider_cls is None:
        supported = ", ".join(sorted(providers))
        raise LLMError(f"Unsupported LLM_PROVIDER '{config.llm_provider}'. Supported: {supported}")

    return provider_cls(
        model=config.llm_model,
        api_key=config.llm_api_key,
        base_url=config.llm_base_url,
        timeout_seconds=config.llm_timeout_seconds,
        max_tokens=config.llm_max_tokens,
    )
