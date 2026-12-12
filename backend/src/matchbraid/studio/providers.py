"""Provider-neutral Studio generation with a bounded OpenAI structured-output adapter."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Protocol
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from pydantic import ValidationError

from matchbraid.studio.contracts import StudioModelResponse, StudioUsage

OPENAI_CHAT_COMPLETIONS = "https://api.openai.com/v1/chat/completions"

SYSTEM_PROMPT = """
You compile coaching intent into a MatchBraid workspace proposal using only the supplied manifest.
Return JSON that matches the provided schema. Never invent metrics, components, capabilities,
filters, champions, teams, evidence, historical statistics, or real-data access.
If the request needs an unavailable capability, real GRID data, historical bans, draft order, or
an unavailable game, set status to "unsupported", list specific reasons, and set workspace to null.
Do not present a different metric as if it satisfies an unsupported request.
For a candidate, use only registered IDs, versions, parameters, and filters from the manifest.
For revisions, start from base_workspace and change only what the coach requested.
Keep titles and descriptions concise and factual. Do not include SQL, code, URLs, or source data.
""".strip()


class StudioError(Exception):
    code = "STUDIO_PROVIDER_ERROR"
    retryable = False

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class StudioDisabledError(StudioError):
    code = "STUDIO_DISABLED"

    def __init__(self) -> None:
        super().__init__("Runtime AI is disabled. Configure a provider on the server to use Braid Studio.")


class StudioTimeoutError(StudioError):
    code = "STUDIO_PROVIDER_TIMEOUT"
    retryable = True

    def __init__(self) -> None:
        super().__init__("The AI provider did not respond within the configured timeout.")


class StudioQuotaExceededError(StudioError):
    code = "STUDIO_QUOTA_EXCEEDED"
    retryable = True

    def __init__(self) -> None:
        super().__init__("The AI provider quota or usage limit was reached.")


class StudioProviderAuthError(StudioError):
    code = "STUDIO_PROVIDER_AUTH_FAILED"

    def __init__(self) -> None:
        super().__init__("The AI provider rejected the server credential.")


class StudioProviderUnavailableError(StudioError):
    code = "STUDIO_PROVIDER_UNAVAILABLE"
    retryable = True

    def __init__(self) -> None:
        super().__init__("The AI provider is currently unavailable.")


class StudioMalformedOutputError(StudioError):
    code = "STUDIO_OUTPUT_INVALID"

    def __init__(self) -> None:
        super().__init__("The AI provider returned malformed or oversized structured output.")


class StudioIntentTooLargeError(StudioError):
    code = "STUDIO_INTENT_TOO_LARGE"

    def __init__(self) -> None:
        super().__init__("The coaching request exceeds the configured Studio intent limit.")


class StudioSessionLimitError(StudioError):
    code = "STUDIO_SESSION_LIMIT_EXCEEDED"

    def __init__(self) -> None:
        super().__init__("This Studio session reached its configured request or token limit.")


class StudioGameMismatchError(StudioError):
    code = "STUDIO_GAME_MISMATCH"

    def __init__(self) -> None:
        super().__init__("The generated workspace game does not match the selected game.")


@dataclass(frozen=True)
class ProviderRequest:
    intent: str
    game: str
    manifest: dict[str, Any]
    base_workspace: dict[str, Any] | None
    response_schema: dict[str, Any]


@dataclass(frozen=True)
class ProviderResult:
    response: StudioModelResponse
    usage: StudioUsage
    provider: str
    model: str | None


class StudioProvider(Protocol):
    name: str
    model: str | None
    enabled: bool

    def generate(self, request: ProviderRequest) -> ProviderResult:
        """Return structured output only. Implementations must not persist prompts or secrets."""
        ...


class DisabledStudioProvider:
    name = "disabled"
    model: str | None = None
    enabled = False

    def generate(self, request: ProviderRequest) -> ProviderResult:
        raise StudioDisabledError()


class OpenAIProvider:
    name = "openai"
    enabled = True
    model: str | None

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        timeout_seconds: float,
        max_output_tokens: int,
        max_output_bytes: int,
    ) -> None:
        self._api_key = api_key
        self.model = model
        self._timeout_seconds = timeout_seconds
        self._max_output_tokens = max_output_tokens
        self._max_output_bytes = max_output_bytes

    def generate(self, request: ProviderRequest) -> ProviderResult:
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": json.dumps(
                        {
                            "intent": request.intent,
                            "game": request.game,
                            "manifest": request.manifest,
                            "base_workspace": request.base_workspace,
                        },
                        sort_keys=True,
                        separators=(",", ":"),
                    ),
                },
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "matchbraid_workspace_candidate",
                    "schema": request.response_schema,
                    "strict": True,
                },
            },
            "max_completion_tokens": self._max_output_tokens,
            "temperature": 0,
            "store": False,
        }
        body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        http_request = Request(
            OPENAI_CHAT_COMPLETIONS,
            data=body,
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urlopen(http_request, timeout=self._timeout_seconds) as response:  # noqa: S310 - fixed OpenAI endpoint
                raw = response.read(self._max_output_bytes + 1)
        except HTTPError as error:
            if error.code in (401, 403):
                raise StudioProviderAuthError() from error
            if error.code == 429:
                raise StudioQuotaExceededError() from error
            if error.code == 408:
                raise StudioTimeoutError() from error
            if error.code >= 500:
                raise StudioProviderUnavailableError() from error
            raise StudioError("The AI provider rejected the generation request.") from error
        except TimeoutError as error:
            raise StudioTimeoutError() from error
        except URLError as error:
            raise StudioProviderUnavailableError() from error
        if len(raw) > self._max_output_bytes:
            raise StudioMalformedOutputError()
        try:
            envelope = json.loads(raw)
            choices = envelope["choices"]
            choice = choices[0]
            if choice.get("finish_reason") not in (None, "stop"):
                raise StudioMalformedOutputError()
            message = choice["message"]
            if message.get("refusal"):
                raise StudioMalformedOutputError()
            content = message["content"]
            parsed = json.loads(content) if isinstance(content, str) else content
            response = StudioModelResponse.model_validate(parsed)
            usage_data = envelope.get("usage") or {}
            usage = StudioUsage(
                prompt_tokens=usage_data.get("prompt_tokens"),
                completion_tokens=usage_data.get("completion_tokens"),
                total_tokens=usage_data.get("total_tokens"),
            )
        except (
            AttributeError,
            KeyError,
            IndexError,
            TypeError,
            ValueError,
            json.JSONDecodeError,
            ValidationError,
        ) as error:
            raise StudioMalformedOutputError() from error
        return ProviderResult(response=response, usage=usage, provider=self.name, model=self.model)
