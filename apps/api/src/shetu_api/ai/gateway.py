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
import time
import unicodedata
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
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


@dataclass(frozen=True)
class Answered:
    """Who wrote a reply. backup: not the first provider in the chain."""

    provider: str
    backup: bool = False


# A request puts a list here and finds in it who answered, so the screen can say so.
ANSWERS: ContextVar[list[Answered] | None] = ContextVar("ai_answers", default=None)
_DEADLINE: ContextVar[float | None] = ContextVar("ai_deadline", default=None)
_ANSWERED: ContextVar[Answered | None] = ContextVar("ai_answered", default=None)
# The end of a whole user operation that needs several model steps (an interview reply).
_OPERATION: ContextVar[float | None] = ContextVar("ai_operation", default=None)
# A provider is not asked with less time than this left.
MIN_CALL_SECONDS = 3.0


def _allowed(timeout: float) -> float:
    """How long this call may take: its own limit, or less if the whole step is nearly out."""
    deadline = _DEADLINE.get()
    return timeout if deadline is None else max(1.0, min(timeout, deadline - time.monotonic()))


def _out_of_time() -> bool:
    deadline = _DEADLINE.get()
    return deadline is not None and deadline - time.monotonic() < MIN_CALL_SECONDS


# Hangul, kana and Chinese characters: our users write Bangla, English or Banglish.
_FOREIGN = re.compile("[\u1100-\u11ff\u3040-\u30ff\u3130-\u318f\u3400-\u9fff\uac00-\ud7af]")


class StrayScriptError(ValueError):
    """A live model slipped a character from another script into its reply. Ask again."""


class Provider(Protocol):
    name: str

    def generate(self, *, task: str, system: str, prompt: str, schema: type[T]) -> T: ...


def _key(task: str, system: str, prompt: str) -> str:
    return hashlib.sha256(f"{task}\n{system}\n{prompt}".encode()).hexdigest()[:16]


class GeminiProvider:
    name = "gemini"

    def __init__(self, api_key: str, model: str, timeout: float = 20) -> None:
        from google import genai
        from google.genai import types

        self._timeout = timeout

        # Fail fast instead of hanging when the service is overloaded; the fallback takes over.
        # AI NOTE: no SDK retries (attempts=1): the next provider is the retry, and waiting counts.
        self._client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                timeout=45_000, retry_options=types.HttpRetryOptions(attempts=1)
            ),
        )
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
                http_options=types.HttpOptions(timeout=int(_allowed(self._timeout) * 1000)),
            ),
        )
        if isinstance(response.parsed, schema):
            return response.parsed
        return schema.model_validate_json(response.text or "")


class AnthropicProvider:
    name = "anthropic"

    def __init__(self, api_key: str, model: str, timeout: float = 20) -> None:
        import anthropic

        # No retries inside the SDK: the next provider is the retry, and waiting counts.
        self._client = anthropic.Anthropic(api_key=api_key, max_retries=0)
        self._timeout = timeout
        self._model = model

    def generate(self, *, task: str, system: str, prompt: str, schema: type[T]) -> T:
        response = self._client.messages.parse(
            model=self._model,
            max_tokens=8000,
            system=system,
            messages=[{"role": "user", "content": prompt}],
            output_format=schema,
            timeout=_allowed(self._timeout),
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

    def __init__(
        self, name: str, base_url: str, api_key: str, model: str, timeout: float = 20
    ) -> None:
        from openai import OpenAI

        self.name = name
        self._client = OpenAI(base_url=base_url, api_key=api_key, max_retries=0)
        self._timeout = timeout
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
            timeout=_allowed(self._timeout),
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


# Tasks whose one general default would read as a real answer to anything it was asked.
NO_GENERAL_REPLY = {"answer_handover", "explain_return", "parse_change"}

# Tasks that answer one sentence a person wrote: where that sentence starts in the prompt.
_ASKED = {"answer_handover": "QUESTION:\n", "parse_change": "SENTENCE: "}
_WRITTEN_BY = re.compile(r"^\(written by [^)]*\)\s*")


def _same_words(text: str) -> str:
    """For comparing a sentence: case, spacing and Unicode form do not matter, words do."""
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def _asked(task: str, prompt: str) -> str | None:
    """The sentence a person wrote, as the prompt carries it, or None for a task that has none.
    The first marker is the real one: the sentence comes last, after anything it quotes."""
    marker = _ASKED.get(task)
    if marker is None or marker not in prompt:
        return None
    text = prompt.split(marker, 1)[1]
    return _WRITTEN_BY.sub("", text) if task == "parse_change" else text


class ReplayProvider:
    """Serves a prepared reply: <task>/<key>.json for that exact prompt, else an entry of
    <task>/scripted.json, else <task>/default.json.

    A scripted entry for a task that answers a sentence needs an "input": the sentence it was
    prepared for. It is used only when the sentence asked is that one (case and spacing aside) and
    every string in "when" is in the prompt, which pins the scenario (the people, passages and
    duties it was prepared against). A scripted question with more words added is a different
    question and gets no prepared answer. Other tasks match on "when" alone.
    strict (the offline demonstration): no general default for tasks that answer a question."""

    name = "replay"

    def __init__(self, directory: Path, strict: bool = False) -> None:
        self._dir = directory
        self._strict = strict

    def generate(self, *, task: str, system: str, prompt: str, schema: type[T]) -> T:
        exact = self._dir / task / f"{_key(task, system, prompt)}.json"
        if exact.exists():
            return schema.model_validate_json(exact.read_text(encoding="utf-8"))
        scripted = self._dir / task / "scripted.json"
        if scripted.exists():
            asked = _asked(task, prompt)
            for entry in json.loads(scripted.read_text(encoding="utf-8"))["replies"]:
                if task in _ASKED and (
                    asked is None or _same_words(asked) != _same_words(entry.get("input", "\0"))
                ):
                    continue
                if all(words in prompt for words in entry["when"]):
                    return schema.model_validate(entry["reply"])
        fallback = self._dir / task / "default.json"
        if not fallback.exists() or (self._strict and task in NO_GENERAL_REPLY):
            raise AIError(
                f"{task}: the offline demonstration has no prepared reply for this. "
                "It answers the steps in docs/demo.md."
            )
        return schema.model_validate_json(fallback.read_text(encoding="utf-8"))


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
        result = self._inner.generate(
            task=task, system=f"{system}\n\n{rules}", prompt=prompt, schema=schema
        )
        # Seen for real: a Korean syllable in the middle of a Bangla explanation. A name written
        # that way in the input is not stray.
        if stray := set(_FOREIGN.findall(result.model_dump_json())) - set(prompt):
            raise StrayScriptError(f"{task}: unexpected characters in the reply: {sorted(stray)}")
        return result


class Gateway:
    """total_seconds: the most one step (one call to run) may take, retry and backups included.
    operation_seconds: the most a whole user operation may take when it needs several steps and
    wraps them in operation(). Each step is held to whichever ends first."""

    def __init__(
        self,
        provider: Provider,
        total_seconds: float | None = None,
        operation_seconds: float | None = None,
    ) -> None:
        self.provider = provider
        self._total = total_seconds
        self._operation = operation_seconds

    @contextmanager
    def operation(self) -> Iterator[None]:
        """Several steps for one request share one budget. Inside, a step is given only the time
        that is left, and no step starts with almost none left."""
        if not self._operation or _OPERATION.get() is not None:
            yield
            return
        token = _OPERATION.set(time.monotonic() + self._operation)
        try:
            yield
        finally:
            _OPERATION.reset(token)

    def run(self, *, task: str, system: str, prompt: str, schema: type[T]) -> T:
        started = time.monotonic()
        ends = [e for e in (started + self._total if self._total else None, _OPERATION.get()) if e]
        deadline = _DEADLINE.set(min(ends) if ends else None)
        answered = _ANSWERED.set(None)
        try:
            if _out_of_time():
                raise AIError(f"{task}: no time left for this step")
            result = self._attempts(task=task, system=system, prompt=prompt, schema=schema)
            who = _ANSWERED.get() or Answered(self.provider.name.removesuffix("+record"))
            if (answers := ANSWERS.get()) is not None:
                answers.append(who)
            log.info(
                "ai.call",
                task=task,
                provider=who.provider,
                backup=who.backup,
                seconds=round(time.monotonic() - started, 2),
            )
            return result
        finally:
            _ANSWERED.reset(answered)
            _DEADLINE.reset(deadline)

    def _attempts(self, *, task: str, system: str, prompt: str, schema: type[T]) -> T:
        last: Exception | None = None
        for attempt in range(1, MAX_ATTEMPTS + 1):
            if attempt > 1 and _out_of_time():
                break
            try:
                return self.provider.generate(
                    task=task, system=system, prompt=prompt, schema=schema
                )
            except (ValidationError, json.JSONDecodeError, StrayScriptError) as exc:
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
        return GeminiProvider(
            settings.gemini_api_key, settings.gemini_model, settings.ai_timeout_seconds
        )
    if name == "anthropic":
        if not settings.anthropic_api_key:
            raise AIError("SHETU_ANTHROPIC_API_KEY is not set")
        return AnthropicProvider(
            settings.anthropic_api_key, settings.anthropic_model, settings.ai_timeout_seconds
        )
    if name == "groq":
        if not settings.groq_api_key:
            raise AIError("SHETU_GROQ_API_KEY is not set")
        return OpenAICompatibleProvider(
            "groq",
            settings.groq_base_url,
            settings.groq_api_key,
            settings.groq_model,
            settings.ai_timeout_seconds,
        )
    if name == "openrouter":
        if not settings.openrouter_api_key:
            raise AIError("SHETU_OPENROUTER_API_KEY is not set")
        return OpenAICompatibleProvider(
            "openrouter",
            settings.openrouter_base_url,
            settings.openrouter_api_key,
            settings.openrouter_model,
            settings.ai_timeout_seconds,
        )
    if name == "local":
        return OpenAICompatibleProvider(
            "local",
            settings.local_base_url,
            settings.local_api_key,
            settings.local_model,
            settings.local_timeout_seconds,
        )
    return ReplayProvider(settings.replay_dir, settings.replay_strict)


class FallbackProvider:
    """Tries each provider in order; moves on when one fails (overloaded, rate-limited, down)."""

    def __init__(self, providers: list[Provider]) -> None:
        self._providers = providers
        self.name = "+".join(p.name for p in providers)

    def generate(self, *, task: str, system: str, prompt: str, schema: type[T]) -> T:
        last: Exception | None = None
        invalid: Exception | None = None
        for i, provider in enumerate(self._providers):
            if i and _out_of_time():
                log.warning("ai.out_of_time", task=task, skipped=provider.name)
                break
            try:
                result = provider.generate(task=task, system=system, prompt=prompt, schema=schema)
                _ANSWERED.set(Answered(provider.name, backup=i > 0))
                return result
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
        return ReplayProvider(settings.replay_dir, settings.replay_strict)
    names = [settings.ai_provider] + [
        n.strip()
        for n in settings.ai_fallback.split(",")
        if n.strip() and n.strip() != settings.ai_provider
    ]
    paid = {n.strip() for n in settings.ai_paid_providers.split(",") if n.strip()}
    chain: list[Provider] = []
    for name in names:
        if name != settings.ai_provider and name in paid and not settings.ai_paid_fallback:
            # A backup that costs money is switched off (SHETU_AI_PAID_FALLBACK=false). A provider
            # chosen as the main one is never dropped: that is a deliberate choice.
            log.warning("ai.paid_fallback_off", provider=name)
            continue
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
    settings = get_settings()
    # A model on the organization's own machine can take minutes and costs nothing to wait for.
    total = None if settings.ai_provider == "local" else settings.ai_total_seconds
    operation = None if settings.ai_provider == "local" else settings.ai_operation_seconds
    return Gateway(build_provider(settings), total, operation)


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
