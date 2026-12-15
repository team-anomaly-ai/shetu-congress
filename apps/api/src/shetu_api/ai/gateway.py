"""The only module that talks to a language model.

Providers share one method: generate(task, system, prompt, schema) -> validated schema instance.
- GeminiProvider and AnthropicProvider call hosted models with schema-constrained output.
- ReplayProvider serves recorded replies from fixtures/replay, for tests and offline work.
- RecordingProvider wraps a live provider and saves each reply so it can be replayed later.
- Embedder turns text into vectors for the meaning search in retrieval.py (it never writes text).
"""

import hashlib
import json
import re
from functools import lru_cache
from importlib import resources
from pathlib import Path
from typing import Any, Protocol, TypeVar, cast

import structlog
from pydantic import BaseModel, ValidationError

from shetu_api.config import Settings, get_settings

log = structlog.get_logger()
T = TypeVar("T", bound=BaseModel)
MAX_ATTEMPTS = 2
# Tokens the Anthropic provider has used in this process (input and output), for cost watching.
TOKEN_USE: dict[str, int] = {"input": 0, "output": 0}


class AIError(RuntimeError):
    """The model could not produce a valid reply."""


class Provider(Protocol):
    name: str

    def generate(self, *, task: str, system: str, prompt: str, schema: type[T]) -> T: ...


def _key(task: str, system: str, prompt: str) -> str:
    return hashlib.sha256(f"{task}\n{system}\n{prompt}".encode()).hexdigest()[:16]


class GeminiProvider:
    name = "gemini"

    def __init__(self, api_key: str, model: str) -> None:
        from google import genai
        from google.genai import types

        # Fail fast instead of hanging when the service is overloaded; the fallback takes over.
        self._client = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=45_000))
        self._model = model

    def generate(self, *, task: str, system: str, prompt: str, schema: type[T]) -> T:
        from google.genai import types

        response = self._client.models.generate_content(
            model=self._model,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=system,
                response_mime_type="application/json",
                response_schema=schema,
                temperature=0.3,
            ),
        )
        if isinstance(response.parsed, schema):
            return response.parsed
        return schema.model_validate_json(response.text or "")


class AnthropicProvider:
    name = "anthropic"

    def __init__(self, api_key: str, model: str) -> None:
        import anthropic

        self._client = anthropic.Anthropic(api_key=api_key)
        self._model = model

    def generate(self, *, task: str, system: str, prompt: str, schema: type[T]) -> T:
        response = self._client.messages.parse(
            model=self._model,
            max_tokens=8000,
            system=system,
            messages=[{"role": "user", "content": prompt}],
            output_format=schema,
        )
        usage = getattr(response, "usage", None)
        if usage is not None:  # running total, so a paid run can be watched against its budget
            TOKEN_USE["input"] += int(getattr(usage, "input_tokens", 0) or 0)
            TOKEN_USE["output"] += int(getattr(usage, "output_tokens", 0) or 0)
        if response.stop_reason == "refusal":
            raise AIError(f"{task}: the model declined the request")
        parsed = response.parsed_output
        if not isinstance(parsed, schema):
            raise AIError(f"{task}: no structured output returned")
        return parsed


_THINK = re.compile(r"<think>.*?</think>", re.DOTALL)
_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$")


def _clean_json(text: str) -> str:
    """Small local models sometimes wrap JSON in reasoning tags or code fences."""
    text = _THINK.sub("", text).strip()
    return _FENCE.sub("", text).strip()


class OpenAICompatibleProvider:
    """Any server speaking the OpenAI chat API: Groq in the cloud, or a local model through
    Ollama, LM Studio, llama.cpp or vLLM. Requests a JSON schema; falls back to JSON mode for
    servers that do not support schemas. The schema is also stated in the system prompt, which
    keeps small models on track."""

    def __init__(self, name: str, base_url: str, api_key: str, model: str) -> None:
        from openai import OpenAI

        self.name = name
        self._client = OpenAI(base_url=base_url, api_key=api_key, timeout=120)
        self._model = model
        self._schema_mode = True
        # AI NOTE: Qwen3 models "think" at length before answering, which makes a 4B model on a
        # laptop take minutes per reply. Ollama turns that off with reasoning_effort "none".
        self._extra: dict[str, Any] = {"reasoning_effort": "none"} if name == "local" else {}

    def generate(self, *, task: str, system: str, prompt: str, schema: type[T]) -> T:
        json_schema = schema.model_json_schema()
        messages = [
            {
                "role": "system",
                "content": f"{system}\n\nReply with one JSON object only, matching this JSON "
                f"schema exactly:\n{json.dumps(json_schema, ensure_ascii=False)}",
            },
            {"role": "user", "content": prompt},
        ]
        content = self._complete(task, messages, json_schema)
        reply = json.loads(_clean_json(content))
        tidy = _tidy_keys(reply)
        if tidy != reply:
            log.warning("ai.keys_repaired", task=task, provider=self.name)
        return schema.model_validate_json(json.dumps(tidy))

    def _complete(
        self, task: str, messages: list[dict[str, str]], json_schema: dict[str, object]
    ) -> str:
        from openai import BadRequestError

        if self._schema_mode:
            shaped = {"type": "json_schema", "json_schema": {"name": task, "schema": json_schema}}
            try:
                try:
                    return self._ask(messages, shaped)
                except BadRequestError as exc:
                    if not _bad_reply(exc):
                        raise
                    return self._ask(messages, shaped)  # one bad reply: ask again
            except BadRequestError as exc:
                # AI NOTE: Groq answers 400 both when a model cannot take a schema and when one
                # reply failed its check, and words the second in more than one way. So the
                # schema is switched off only after plain JSON mode has worked. Plain mode fails
                # every time on our Qwen model, so switching on the error alone took the main
                # model out until the server restarted.
                if _bad_reply(exc):
                    raise
                log.info("ai.schema_refused", provider=self.name, task=task, error=str(exc)[:300])
                content = self._ask(messages, {"type": "json_object"})
                self._schema_mode = False
                return content
        return self._ask(messages, {"type": "json_object"})

    def _ask(self, messages: list[dict[str, str]], response_format: dict[str, Any]) -> str:
        response = self._client.chat.completions.create(
            model=self._model,
            messages=cast(Any, messages),
            temperature=0.3,
            response_format=cast(Any, response_format),
            extra_body=self._extra,
        )
        return response.choices[0].message.content or ""


def _tidy_keys(value: Any) -> Any:
    """AI NOTE: our Groq model sometimes writes a key as "duty_ref " or "duty_ref null". A schema
    ignores a key it does not know, so the value was lost without a word and a change report came
    out with no duty. A correctly spelled key is never overwritten by a repaired one."""
    if isinstance(value, list):
        return [_tidy_keys(v) for v in value]
    if not isinstance(value, dict):
        return value
    out: dict[str, Any] = {}
    for key, v in value.items():
        name = key.strip()
        if v is None:
            name = name.removesuffix(" null").strip()
        if name == key or name not in value:
            out[name] = _tidy_keys(v)
    return out


def _bad_reply(error: Exception) -> bool:
    """A 400 about this one reply, not about what the server supports."""
    return "failed to validate" in str(error).lower()


class ReplayProvider:
    """Serves fixtures/replay/<task>/<key>.json, falling back to <task>/default.json."""

    name = "replay"

    def __init__(self, directory: Path) -> None:
        self._dir = directory

    def generate(self, *, task: str, system: str, prompt: str, schema: type[T]) -> T:
        exact = self._dir / task / f"{_key(task, system, prompt)}.json"
        fallback = self._dir / task / "default.json"
        path = exact if exact.exists() else fallback
        if not path.exists():
            raise AIError(f"{task}: no recorded reply at {exact.name} or default.json")
        return schema.model_validate_json(path.read_text(encoding="utf-8"))


class RecordingProvider:
    def __init__(self, inner: Provider, directory: Path) -> None:
        self._inner = inner
        self._dir = directory
        self.name = f"{inner.name}+record"

    def generate(self, *, task: str, system: str, prompt: str, schema: type[T]) -> T:
        result = self._inner.generate(task=task, system=system, prompt=prompt, schema=schema)
        out = self._dir / task / f"{_key(task, system, prompt)}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(result.model_dump_json(indent=2), encoding="utf-8")
        return result


class HouseRules:
    """Adds the rules every live model follows (prompts/house_rules.md) to each task's own prompt.
    A recorded reply is found by the task prompt alone, so recordings keep matching."""

    def __init__(self, inner: Provider) -> None:
        self._inner = inner
        self.name = inner.name

    def generate(self, *, task: str, system: str, prompt: str, schema: type[T]) -> T:
        rules = (resources.files("shetu_api.ai") / "prompts" / "house_rules.md").read_text("utf-8")
        return self._inner.generate(
            task=task, system=f"{system}\n\n{rules}", prompt=prompt, schema=schema
        )


class Gateway:
    def __init__(self, provider: Provider) -> None:
        self.provider = provider

    def run(self, *, task: str, system: str, prompt: str, schema: type[T]) -> T:
        last: Exception | None = None
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                result = self.provider.generate(
                    task=task, system=system, prompt=prompt, schema=schema
                )
                log.info("ai.call", task=task, provider=self.provider.name, attempt=attempt)
                return result
            except (ValidationError, json.JSONDecodeError) as exc:
                last = exc
                log.warning("ai.invalid_reply", task=task, attempt=attempt, error=str(exc)[:300])
            except AIError:
                raise
            except Exception as exc:  # provider SDK errors: network, quota, auth
                log.error("ai.provider_error", task=task, error=str(exc)[:300])
                raise AIError(f"{task}: provider error: {exc}") from exc
        raise AIError(f"{task}: no valid reply after {MAX_ATTEMPTS} attempts") from last


def _single(name: str, settings: Settings) -> Provider:
    if name == "gemini":
        if not settings.gemini_api_key:
            raise AIError("SHETU_GEMINI_API_KEY is not set")
        return GeminiProvider(settings.gemini_api_key, settings.gemini_model)
    if name == "anthropic":
        if not settings.anthropic_api_key:
            raise AIError("SHETU_ANTHROPIC_API_KEY is not set")
        return AnthropicProvider(settings.anthropic_api_key, settings.anthropic_model)
    if name == "groq":
        if not settings.groq_api_key:
            raise AIError("SHETU_GROQ_API_KEY is not set")
        return OpenAICompatibleProvider(
            "groq", settings.groq_base_url, settings.groq_api_key, settings.groq_model
        )
    if name == "openrouter":
        if not settings.openrouter_api_key:
            raise AIError("SHETU_OPENROUTER_API_KEY is not set")
        return OpenAICompatibleProvider(
            "openrouter",
            settings.openrouter_base_url,
            settings.openrouter_api_key,
            settings.openrouter_model,
        )
    if name == "local":
        return OpenAICompatibleProvider(
            "local", settings.local_base_url, settings.local_api_key, settings.local_model
        )
    return ReplayProvider(settings.replay_dir)


class FallbackProvider:
    """Tries each provider in order; moves on when one fails (overloaded, rate-limited, down)."""

    def __init__(self, providers: list[Provider]) -> None:
        self._providers = providers
        self.name = "+".join(p.name for p in providers)

    def generate(self, *, task: str, system: str, prompt: str, schema: type[T]) -> T:
        last: Exception | None = None
        invalid: Exception | None = None
        for provider in self._providers:
            try:
                return provider.generate(task=task, system=system, prompt=prompt, schema=schema)
            except (ValidationError, json.JSONDecodeError) as exc:
                invalid = exc  # an unusable reply: another model may read it properly
                log.warning("ai.fallback", task=task, failed=provider.name, error=str(exc)[:200])
            except Exception as exc:  # provider errors: overload, quota, network, timeout
                last = exc
                log.warning("ai.fallback", task=task, failed=provider.name, error=str(exc)[:200])
        if invalid is not None:
            raise invalid  # the gateway tries the chain once more
        raise AIError(f"{task}: every provider failed; last error: {last}") from last


def build_provider(settings: Settings) -> Provider:
    if settings.ai_provider == "replay":
        return ReplayProvider(settings.replay_dir)
    names = [settings.ai_provider] + [
        n.strip()
        for n in settings.ai_fallback.split(",")
        if n.strip() and n.strip() != settings.ai_provider
    ]
    chain: list[Provider] = []
    for name in names:
        try:
            chain.append(_single(name, settings))
        except AIError:
            if name == settings.ai_provider:
                raise
            log.warning("ai.fallback_unavailable", provider=name)
    provider: Provider = HouseRules(chain[0] if len(chain) == 1 else FallbackProvider(chain))
    if settings.ai_record:
        provider = RecordingProvider(provider, settings.replay_dir)
    return provider


@lru_cache
def get_gateway() -> Gateway:
    return Gateway(build_provider(get_settings()))


class Embedder:
    """Turns text into vectors through any OpenAI-compatible embeddings endpoint: Ollama on the
    organization's own machine, or OpenRouter. Used only to find passages, never to answer.
    min_cosine is the lowest similarity that still counts as relevant for this model."""

    def __init__(
        self, name: str, base_url: str, api_key: str, model: str, min_cosine: float
    ) -> None:
        from openai import OpenAI

        self.name = name
        self.min_cosine = min_cosine
        self._client = OpenAI(base_url=base_url, api_key=api_key, timeout=30)
        self._model = model

    def embed(self, texts: list[str]) -> list[list[float]]:
        response = self._client.embeddings.create(model=self._model, input=texts)
        return [row.embedding for row in sorted(response.data, key=lambda r: r.index)]


@lru_cache
def get_embedder() -> Embedder | None:
    """The configured embedder, or None when only keyword search is wanted or possible."""
    s = get_settings()
    if s.embedding_provider == "local":
        return Embedder(
            "local",
            s.local_base_url,
            s.local_api_key,
            s.embedding_model_local,
            s.embedding_min_cosine,
        )
    if s.embedding_provider == "openrouter":
        if not s.openrouter_api_key:
            log.warning("ai.embedder_unavailable", reason="SHETU_OPENROUTER_API_KEY is not set")
            return None
        return Embedder(
            "openrouter",
            s.openrouter_base_url,
            s.openrouter_api_key,
            s.embedding_model_openrouter,
            s.embedding_min_cosine,
        )
    return None
