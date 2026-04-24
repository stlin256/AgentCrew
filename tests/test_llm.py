"""Tests for LLM provider configuration and task execution."""
from __future__ import annotations

from AgentCrew.config import load_config
from AgentCrew.executor import TaskExecutor
from AgentCrew.llm import MockLLMProvider, create_llm_provider
from AgentCrew.llm.providers import (
    _extract_anthropic_text,
    _extract_gemini_text,
    _extract_openai_response_text,
    _messages_to_anthropic,
    _messages_to_gemini_contents,
)


def test_load_config_includes_llm_fields(tmp_path):
    config_path = tmp_path / "agentcrew.yaml"
    config_path.write_text(
        "llm_provider: openai-responses\nllm_model: gpt-4.1-mini\nllm_temperature: 0.4\nllm_timeout: 30\n",
        encoding="utf-8",
    )

    config = load_config(config_path, env={})

    assert config.llm_provider == "openai-responses"
    assert config.llm_model == "gpt-4.1-mini"
    assert config.llm_temperature == 0.4
    assert config.llm_timeout == 30


def test_llm_env_overrides_are_typed():
    config = load_config(
        env={
            "AGENTCREW_LLM_PROVIDER": "mock",
            "AGENTCREW_LLM_TEMPERATURE": "0.7",
            "AGENTCREW_LLM_TIMEOUT": "10",
        }
    )

    assert config.llm_provider == "mock"
    assert config.llm_temperature == 0.7
    assert config.llm_timeout == 10


def test_create_mock_provider_from_config():
    provider = create_llm_provider(load_config(env={"AGENTCREW_LLM_PROVIDER": "mock", "AGENTCREW_LLM_MODEL": "offline"}))
    response = provider.complete([{"role": "user", "content": "hello"}])

    assert response.provider == "mock"
    assert response.model == "offline"
    assert response.content == "Mock response: hello"


def test_executor_runs_llm_task_with_provider():
    executor = TaskExecutor(llm_provider=MockLLMProvider(response_prefix="LLM"))
    task = executor.create_task("Write release notes", "Mention tests", task_type="llm")

    result = executor.execute_task(task.id)

    assert result["status"] == "ok"
    assert result["result"]["content"] == "LLM: Write release notes\n\nMention tests"
    assert result["result"]["llm"]["provider"] == "mock"


def test_provider_message_transforms_and_extractors():
    messages = [
        {"role": "system", "content": "be concise"},
        {"role": "user", "content": "hello"},
        {"role": "assistant", "content": "hi"},
    ]

    system, anthropic = _messages_to_anthropic(messages)
    gemini = _messages_to_gemini_contents(messages)

    assert system == "be concise"
    assert anthropic == [{"role": "user", "content": "hello"}, {"role": "assistant", "content": "hi"}]
    assert gemini[0]["parts"][0]["text"] == "be concise"
    assert _extract_openai_response_text({"output_text": "ok"}) == "ok"
    assert _extract_anthropic_text({"content": [{"type": "text", "text": "ok"}]}) == "ok"
    assert _extract_gemini_text({"candidates": [{"content": {"parts": [{"text": "ok"}]}}]}) == "ok"


def test_python_module_entrypoint_exists():
    from AgentCrew.__main__ import main

    assert callable(main)
