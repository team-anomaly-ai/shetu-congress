"""What happens when a model service answers badly."""

from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from openai import BadRequestError
from pydantic import BaseModel

from shetu_api.ai.gateway import AIError, FallbackProvider, Gateway, OpenAICompatibleProvider


class Reply(BaseModel):
    summary: str


def _refusal(message: str) -> BadRequestError:
    response = httpx.Response(400, request=httpx.Request("POST", "http://test"))
    return BadRequestError(message, response=response, body=None)


def _provider(outcomes: list[Any]) -> tuple[OpenAICompatibleProvider, list[str]]:
    """A provider whose server gives the listed outcomes in turn; records the formats asked."""
    provider = OpenAICompatibleProvider("groq", "http://test", "test-key", "test-model")
    asked: list[str] = []

    def create(**kwargs: Any) -> Any:
        asked.append(kwargs["response_format"]["type"])
        outcome = outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        message = SimpleNamespace(content=outcome)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])

    provider._client = SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=create))
    )
    return provider, asked


def _run(provider: Any) -> Reply:
    return Gateway(provider).run(task="t", system="s", prompt="p", schema=Reply)


GOOD = '{"summary": "ok"}'
BAD = "Failed to validate JSON. Please adjust your prompt."


def test_one_bad_reply_is_asked_again_and_the_schema_stays_on() -> None:
    provider, asked = _provider([_refusal(BAD), GOOD, GOOD])
    assert _run(provider).summary == "ok"
    assert _run(provider).summary == "ok"
    assert asked == ["json_schema"] * 3


def test_a_server_without_schema_support_gets_plain_json_mode() -> None:
    provider, asked = _provider(
        [_refusal("response_format json_schema is not supported"), GOOD, GOOD]
    )
    assert _run(provider).summary == "ok"
    assert _run(provider).summary == "ok"
    assert asked == ["json_schema", "json_object", "json_object"]


def test_an_unusable_reply_moves_to_the_next_model() -> None:
    first, _ = _provider(["{}"])
    second, _ = _provider([GOOD])
    assert _run(FallbackProvider([first, second])).summary == "ok"


def test_when_no_model_gives_a_usable_reply_the_gateway_gives_up() -> None:
    first, _ = _provider(["{}", "{}"])
    second, _ = _provider(["{}", "{}"])
    with pytest.raises(AIError, match="no valid reply"):
        _run(FallbackProvider([first, second]))


def test_an_unfamiliar_400_does_not_switch_the_schema_off_when_plain_mode_also_fails() -> None:
    odd = "Failed to generate the object."
    provider, asked = _provider([_refusal(odd), _refusal(odd), GOOD])
    with pytest.raises(AIError):
        _run(provider)
    assert _run(provider).summary == "ok"
    assert asked == ["json_schema", "json_object", "json_schema"]
