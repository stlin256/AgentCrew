"""LLM providers used by AgentCrew task execution and evolution flows."""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass
from typing import Any, Protocol

from AgentCrew.config import AgentCrewConfig, load_config
from AgentCrew.errors import AgentCrewConfigError, AgentCrewError


@dataclass(slots=True)
class LLMResponse:
    """Normalized response from an LLM provider."""

    content: str
    provider: str
    model: str
    raw: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class LLMProvider(Protocol):
    """Minimal protocol implemented by LLM backends."""

    provider_name: str
    model: str

    def complete(self, messages: list[dict[str, str]], **kwargs: Any) -> LLMResponse:
        """Return a completion for chat-style messages."""


class MockLLMProvider:
    """Deterministic local provider for tests and offline runs."""

    provider_name = "mock"

    def __init__(self, model: str = "mock", response_prefix: str = "Mock response"):
        self.model = model
        self.response_prefix = response_prefix

    def complete(self, messages: list[dict[str, str]], **kwargs: Any) -> LLMResponse:
        user_content = ""
        for message in reversed(messages):
            if message.get("role") == "user":
                user_content = message.get("content", "")
                break
        content = f"{self.response_prefix}: {user_content}" if user_content else self.response_prefix
        return LLMResponse(content=content, provider=self.provider_name, model=self.model)


class HTTPJSONProvider:
    """Shared helper for JSON-over-HTTP LLM providers."""

    provider_name = "http-json"

    def __init__(self, model: str, base_url: str, api_key: str, temperature: float = 0.2, timeout: int = 60):
        if not api_key:
            raise AgentCrewConfigError(f"API key is required for {self.provider_name} provider.")
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.temperature = temperature
        self.timeout = timeout

    def _post_json(
        self,
        url: str,
        payload: dict[str, Any],
        headers: dict[str, str],
        timeout: int | None = None,
    ) -> dict[str, Any]:
        request = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", **headers},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout or self.timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise AgentCrewError(f"LLM request failed with HTTP {exc.code}: {body}") from exc
        except urllib.error.URLError as exc:
            raise AgentCrewError(f"LLM request failed: {exc.reason}") from exc


class OpenAICompatibleProvider(HTTPJSONProvider):
    """Provider for OpenAI-compatible /v1/chat/completions APIs."""

    provider_name = "openai-compatible"

    def complete(self, messages: list[dict[str, str]], **kwargs: Any) -> LLMResponse:
        payload = {
            "model": kwargs.get("model", self.model),
            "messages": messages,
            "temperature": kwargs.get("temperature", self.temperature),
        }
        raw = self._post_json(
            f"{self.base_url}/chat/completions",
            payload,
            {"Authorization": f"Bearer {self.api_key}"},
            timeout=kwargs.get("timeout"),
        )
        choices = raw.get("choices") or []
        if not choices:
            raise AgentCrewError("LLM response did not contain choices.")
        message = choices[0].get("message") or {}
        return LLMResponse(
            content=message.get("content", ""),
            provider=self.provider_name,
            model=payload["model"],
            raw=raw,
        )


class OpenAIResponsesProvider(HTTPJSONProvider):
    """Provider for OpenAI's /v1/responses API."""

    provider_name = "openai-responses"

    def complete(self, messages: list[dict[str, str]], **kwargs: Any) -> LLMResponse:
        payload = {
            "model": kwargs.get("model", self.model),
            "input": _messages_to_responses_input(messages),
            "temperature": kwargs.get("temperature", self.temperature),
        }
        raw = self._post_json(
            f"{self.base_url}/responses",
            payload,
            {"Authorization": f"Bearer {self.api_key}"},
            timeout=kwargs.get("timeout"),
        )
        return LLMResponse(
            content=_extract_openai_response_text(raw),
            provider=self.provider_name,
            model=payload["model"],
            raw=raw,
        )


class AnthropicProvider(HTTPJSONProvider):
    """Provider for Anthropic Messages API."""

    provider_name = "anthropic"

    def complete(self, messages: list[dict[str, str]], **kwargs: Any) -> LLMResponse:
        system, anthropic_messages = _messages_to_anthropic(messages)
        payload: dict[str, Any] = {
            "model": kwargs.get("model", self.model),
            "messages": anthropic_messages,
            "temperature": kwargs.get("temperature", self.temperature),
            "max_tokens": kwargs.get("max_tokens", 2048),
        }
        if system:
            payload["system"] = system
        raw = self._post_json(
            f"{self.base_url}/messages",
            payload,
            {"x-api-key": self.api_key, "anthropic-version": kwargs.get("anthropic_version", "2023-06-01")},
            timeout=kwargs.get("timeout"),
        )
        return LLMResponse(
            content=_extract_anthropic_text(raw),
            provider=self.provider_name,
            model=payload["model"],
            raw=raw,
        )


class GeminiProvider(HTTPJSONProvider):
    """Provider for Google Gemini generateContent API."""

    provider_name = "gemini"

    def complete(self, messages: list[dict[str, str]], **kwargs: Any) -> LLMResponse:
        payload = {
            "contents": _messages_to_gemini_contents(messages),
            "generationConfig": {"temperature": kwargs.get("temperature", self.temperature)},
        }
        query = urllib.parse.urlencode({"key": self.api_key})
        model = kwargs.get("model", self.model)
        raw = self._post_json(
            f"{self.base_url}/models/{urllib.parse.quote(model, safe='')}:generateContent?{query}",
            payload,
            {},
            timeout=kwargs.get("timeout"),
        )
        return LLMResponse(
            content=_extract_gemini_text(raw),
            provider=self.provider_name,
            model=model,
            raw=raw,
        )


def create_llm_provider(config: AgentCrewConfig | None = None) -> LLMProvider:
    """Create an LLM provider from AgentCrew runtime configuration."""
    config = config or load_config()
    provider = config.llm_provider.lower().replace("_", "-")
    if provider in {"mock", "none", "offline"}:
        return MockLLMProvider(model=config.llm_model)
    if provider in {"openai", "openai-compatible", "compatible", "chat-completions"}:
        return OpenAICompatibleProvider(
            model=config.llm_model,
            base_url=_provider_base_url(config, "https://api.openai.com/v1"),
            api_key=_provider_api_key(config, "OPENAI_API_KEY"),
            temperature=float(config.llm_temperature),
            timeout=int(config.llm_timeout),
        )
    if provider in {"openai-responses", "responses", "response"}:
        return OpenAIResponsesProvider(
            model=config.llm_model,
            base_url=_provider_base_url(config, "https://api.openai.com/v1"),
            api_key=_provider_api_key(config, "OPENAI_API_KEY"),
            temperature=float(config.llm_temperature),
            timeout=int(config.llm_timeout),
        )
    if provider in {"anthropic", "claude"}:
        return AnthropicProvider(
            model=config.llm_model,
            base_url=_provider_base_url(config, "https://api.anthropic.com/v1"),
            api_key=_provider_api_key(config, "ANTHROPIC_API_KEY"),
            temperature=float(config.llm_temperature),
            timeout=int(config.llm_timeout),
        )
    if provider in {"gemini", "google", "google-gemini"}:
        return GeminiProvider(
            model=config.llm_model,
            base_url=_provider_base_url(config, "https://generativelanguage.googleapis.com/v1beta"),
            api_key=_provider_api_key(config, "GEMINI_API_KEY"),
            temperature=float(config.llm_temperature),
            timeout=int(config.llm_timeout),
        )
    raise AgentCrewConfigError(f"Unsupported LLM provider: {config.llm_provider}")


def _provider_base_url(config: AgentCrewConfig, default: str) -> str:
    if not config.llm_base_url or config.llm_base_url == "https://api.openai.com/v1":
        return default
    return config.llm_base_url


def _provider_api_key(config: AgentCrewConfig, default_env: str) -> str:
    env_name = config.llm_api_key_env or default_env
    if env_name == "OPENAI_API_KEY" and default_env != "OPENAI_API_KEY":
        env_name = default_env
    return os.environ.get(env_name, "")


def _messages_to_responses_input(messages: list[dict[str, str]]) -> list[dict[str, Any]]:
    converted = []
    for message in messages:
        role = message.get("role", "user")
        if role not in {"system", "user", "assistant", "developer"}:
            role = "user"
        converted.append(
            {
                "role": role,
                "content": [{"type": "input_text", "text": message.get("content", "")}],
            }
        )
    return converted


def _extract_openai_response_text(raw: dict[str, Any]) -> str:
    if isinstance(raw.get("output_text"), str):
        return raw["output_text"]
    chunks: list[str] = []
    for item in raw.get("output", []) or []:
        for content in item.get("content", []) or []:
            text = content.get("text")
            if isinstance(text, str):
                chunks.append(text)
    return "".join(chunks)


def _messages_to_anthropic(messages: list[dict[str, str]]) -> tuple[str, list[dict[str, str]]]:
    system_parts: list[str] = []
    converted: list[dict[str, str]] = []
    for message in messages:
        role = message.get("role", "user")
        content = message.get("content", "")
        if role in {"system", "developer"}:
            system_parts.append(content)
        elif role == "assistant":
            converted.append({"role": "assistant", "content": content})
        else:
            converted.append({"role": "user", "content": content})
    return "\n\n".join(part for part in system_parts if part), converted or [{"role": "user", "content": ""}]


def _extract_anthropic_text(raw: dict[str, Any]) -> str:
    chunks: list[str] = []
    for item in raw.get("content", []) or []:
        if item.get("type") == "text":
            chunks.append(item.get("text", ""))
    return "".join(chunks)


def _messages_to_gemini_contents(messages: list[dict[str, str]]) -> list[dict[str, Any]]:
    contents: list[dict[str, Any]] = []
    system_parts: list[str] = []
    for message in messages:
        role = message.get("role", "user")
        content = message.get("content", "")
        if role in {"system", "developer"}:
            system_parts.append(content)
            continue
        gemini_role = "model" if role == "assistant" else "user"
        contents.append({"role": gemini_role, "parts": [{"text": content}]})
    if system_parts:
        system_text = "\n\n".join(system_parts)
        if contents and contents[0]["role"] == "user":
            contents[0]["parts"].insert(0, {"text": system_text})
        else:
            contents.insert(0, {"role": "user", "parts": [{"text": system_text}]})
    return contents or [{"role": "user", "parts": [{"text": ""}]}]


def _extract_gemini_text(raw: dict[str, Any]) -> str:
    chunks: list[str] = []
    for candidate in raw.get("candidates", []) or []:
        content = candidate.get("content") or {}
        for part in content.get("parts", []) or []:
            text = part.get("text")
            if isinstance(text, str):
                chunks.append(text)
    return "".join(chunks)
