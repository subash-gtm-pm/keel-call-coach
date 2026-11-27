"""OpenAI, Anthropic, and Ollama over their HTTP APIs.

Requests are built as plain dicts so tests can inspect them without keys.
The live path posts with httpx and validates the JSON with pydantic.
"""

from __future__ import annotations

import copy
import json
from typing import Any

import httpx

from keel.config import Settings
from keel.llm.prompts import SYSTEM_PROMPT
from keel.models import LLMExtraction, Transcript

JSON_HEADERS = {"content-type": "application/json"}


class ProviderConfigError(RuntimeError):
    """The selected provider is missing a key or base URL."""


def tighten_schema(schema: dict) -> dict:
    """Mark object nodes as closed. OpenAI strict json_schema requires this."""
    schema = copy.deepcopy(schema)

    def walk(node: Any) -> None:
        if not isinstance(node, dict):
            return
        if node.get("type") == "object" or "properties" in node:
            node["additionalProperties"] = False
            props = node.get("properties") or {}
            node["required"] = list(props.keys())
            for child in props.values():
                walk(child)
        if "items" in node:
            walk(node["items"])
        for key in ("$defs", "definitions"):
            for child in (node.get(key) or {}).values():
                walk(child)
        for key in ("anyOf", "oneOf", "allOf"):
            for child in node.get(key) or []:
                walk(child)

    walk(schema)
    return schema


def extraction_schema() -> dict:
    return tighten_schema(LLMExtraction.model_json_schema())


def openai_body(prompt: str, model: str) -> dict:
    schema = extraction_schema()
    return {
        "model": model,
        "temperature": 0,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "CallExtraction", "strict": True, "schema": schema},
        },
    }


def anthropic_body(prompt: str, model: str) -> dict:
    schema = extraction_schema()
    return {
        "model": model,
        "max_tokens": 4096,
        "temperature": 0,
        "system": SYSTEM_PROMPT,
        "tools": [
            {
                "name": "record_call_extraction",
                "description": "Record objections, mentions, rebuttals, and outcome with verbatim quotes.",
                "input_schema": schema,
            }
        ],
        "tool_choice": {"type": "tool", "name": "record_call_extraction"},
        "messages": [{"role": "user", "content": prompt}],
    }


def ollama_body(prompt: str, model: str) -> dict:
    return {
        "model": model,
        "stream": False,
        "format": extraction_schema(),
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
    }


def parse_openai(payload: dict) -> LLMExtraction:
    content = payload["choices"][0]["message"]["content"]
    return LLMExtraction.model_validate_json(content)


def parse_anthropic(payload: dict) -> LLMExtraction:
    for block in payload.get("content", []):
        if block.get("type") == "tool_use" and block.get("name") == "record_call_extraction":
            return LLMExtraction.model_validate(block.get("input") or {})
    raise ValueError("Anthropic response did not include record_call_extraction.")


def parse_ollama(payload: dict) -> LLMExtraction:
    content = payload.get("message", {}).get("content") or payload.get("response") or ""
    if isinstance(content, dict):
        return LLMExtraction.model_validate(content)
    return LLMExtraction.model_validate_json(content)


class OpenAIProvider:
    name = "openai"

    def __init__(self, settings: Settings, client: httpx.Client | None = None) -> None:
        if not settings.openai_api_key:
            raise ProviderConfigError("OPENAI_API_KEY is not set. Keel stays on the mock provider.")
        self.settings = settings
        self._client = client

    def extract(self, prompt: str, transcript: Transcript) -> LLMExtraction:
        del transcript
        body = openai_body(prompt, self.settings.openai_model)
        response = self._post(
            "https://api.openai.com/v1/chat/completions",
            body,
            {"authorization": f"Bearer {self.settings.openai_api_key}", **JSON_HEADERS},
        )
        return parse_openai(response)

    def _post(self, url: str, body: dict, headers: dict) -> dict:
        if self._client is not None:
            response = self._client.post(url, json=body, headers=headers)
        else:
            response = httpx.post(url, json=body, headers=headers, timeout=60)
        response.raise_for_status()
        return response.json()


class AnthropicProvider:
    name = "anthropic"

    def __init__(self, settings: Settings, client: httpx.Client | None = None) -> None:
        if not settings.anthropic_api_key:
            raise ProviderConfigError(
                "ANTHROPIC_API_KEY is not set. Keel stays on the mock provider."
            )
        self.settings = settings
        self._client = client

    def extract(self, prompt: str, transcript: Transcript) -> LLMExtraction:
        del transcript
        body = anthropic_body(prompt, self.settings.anthropic_model)
        headers = {
            "x-api-key": self.settings.anthropic_api_key,
            "anthropic-version": "2023-06-01",
            **JSON_HEADERS,
        }
        if self._client is not None:
            response = self._client.post(
                "https://api.anthropic.com/v1/messages", json=body, headers=headers
            )
        else:
            response = httpx.post(
                "https://api.anthropic.com/v1/messages", json=body, headers=headers, timeout=60
            )
        response.raise_for_status()
        return parse_anthropic(response.json())


class OllamaProvider:
    name = "ollama"

    def __init__(self, settings: Settings, client: httpx.Client | None = None) -> None:
        self.settings = settings
        self._client = client

    def extract(self, prompt: str, transcript: Transcript) -> LLMExtraction:
        del transcript
        body = ollama_body(prompt, self.settings.ollama_model)
        url = self.settings.ollama_base_url.rstrip("/") + "/api/chat"
        if self._client is not None:
            response = self._client.post(url, json=body)
        else:
            response = httpx.post(url, json=body, timeout=120)
        response.raise_for_status()
        return parse_ollama(response.json())


def dumps_body(body: dict) -> str:
    return json.dumps(body, indent=2, sort_keys=True)
