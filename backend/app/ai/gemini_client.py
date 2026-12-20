"""Gemini SDK client wrapper for True-To-Cost (google-genai 2.x).

Mandatory rules:
- Load model IDs strictly from `AppConfig` (ADR-006). NEVER hardcode model IDs.
- Temperature `0.0` where supported (compatibility guard if a model rejects it).
- Handle missing API key, missing model ID, timeout, quota/429, and malformed JSON safely.
- Log redacted telemetry ONLY — never raw PDF bytes, base64, API keys, or PII.
"""

from __future__ import annotations

import json
import logging
import re
import secrets
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..config import AppConfig, get_config
from ..security.redaction import redact_text

logger = logging.getLogger(__name__)

_PROMPTS_DIR = Path(__file__).resolve().parents[1] / "prompts"
_FENCED_BLOCK_RE = re.compile(r"```(?:text|json|markdown)?\s*\n(.*?)```", re.DOTALL)
_JSON_FENCE_RE = re.compile(
    r"^\s*```(?:json)?\s*\n?(.*?)\n?\s*```\s*$", re.DOTALL | re.IGNORECASE
)
_TEMPLATE_VAR_RE = re.compile(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}")

DEFAULT_MAX_RETRIES = 2
_TRANSIENT_STATUS_TOKENS = (
    "429",
    "503",
    "504",
    "RESOURCE_EXHAUSTED",
    "UNAVAILABLE",
    "DEADLINE_EXCEEDED",
)


class GeminiClientError(Exception):
    """Base error raised by GeminiClient."""

    def __init__(
        self, reason: str, message: str, *, status_code: int | None = None
    ) -> None:
        super().__init__(message)
        self.reason = reason
        self.message = message
        self.status_code = status_code


class GeminiUnavailableError(GeminiClientError):
    """Raised when Gemini is not configured or cannot be reached."""


class GeminiTimeoutError(GeminiClientError):
    """Raised when a Gemini request exceeds the configured timeout."""


class GeminiQuotaError(GeminiClientError):
    """Raised when Gemini returns quota/rate-limit exhaustion (HTTP 429)."""


class GeminiMalformedResponseError(GeminiClientError):
    """Raised when Gemini returns non-JSON or structurally invalid output."""


@dataclass(frozen=True)
class PromptTemplate:
    """Loaded markdown prompt template with extracted sections."""

    name: str
    path: Path
    system_instruction: str
    user_template: str
    raw_markdown: str

    def render_user_prompt(self, **variables: Any) -> str:
        """Substitute ``{{var}}`` placeholders safely without executing expressions."""

        def _replace(match: re.Match[str]) -> str:
            key = match.group(1)
            if key not in variables:
                return match.group(0)
            val = variables[key]
            if isinstance(val, (dict, list)):
                return json.dumps(val, ensure_ascii=False)
            return str(val)

        return _TEMPLATE_VAR_RE.sub(_replace, self.user_template)


def _extract_section_block(markdown: str, heading_keywords: tuple[str, ...]) -> str:
    """Extract the first fenced code block following a markdown heading matching keywords."""
    sections = re.split(r"(?m)^##\s+", markdown)
    for section in sections[1:]:
        first_line = section.splitlines()[0].lower() if section.splitlines() else ""
        if any(kw in first_line for kw in heading_keywords):
            match = _FENCED_BLOCK_RE.search(section)
            if match:
                return match.group(1).strip()
    return ""


def load_prompt_template(
    name: str, *, prompts_dir: Path | None = None
) -> PromptTemplate:
    """Load a prompt template from ``backend/app/prompts/<name>.md``."""
    base_dir = prompts_dir or _PROMPTS_DIR
    filename = name if name.endswith(".md") else f"{name}.md"
    path = (base_dir / filename).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Prompt template not found: {filename}")

    raw = path.read_text(encoding="utf-8")
    system_instruction = _extract_section_block(raw, ("system instruction",))
    user_template = _extract_section_block(
        raw,
        ("user prompt template", "verification prompt", "turn-2 verification"),
    )
    return PromptTemplate(
        name=path.stem,
        path=path,
        system_instruction=system_instruction,
        user_template=user_template,
        raw_markdown=raw,
    )


def parse_json_response(raw_text: str | None) -> dict[str, Any]:
    """Parse a JSON object from Gemini's response text safely."""
    if not raw_text or not raw_text.strip():
        raise GeminiMalformedResponseError(
            "empty_response", "Gemini returned an empty response."
        )

    cleaned = raw_text.strip()
    fence_match = _JSON_FENCE_RE.match(cleaned)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise GeminiMalformedResponseError(
            "invalid_json",
            f"Gemini response was not valid JSON (pos={exc.pos}).",
        ) from exc

    if not isinstance(parsed, dict):
        raise GeminiMalformedResponseError(
            "invalid_json_type",
            f"Expected JSON object from Gemini, got {type(parsed).__name__}.",
        )
    return parsed


def _is_temperature_unsupported_error(exc: Exception) -> bool:
    text = str(exc).lower()
    return "temperature" in text and (
        "not supported" in text or "unsupported" in text or "invalid" in text
    )


def _classify_sdk_error(exc: Exception) -> tuple[str, int | None, bool]:
    """Classify an SDK exception as ``(reason, status_code, retryable)``."""
    text = str(exc)
    upper = text.upper()
    status_code: int | None = getattr(exc, "code", None)
    if not isinstance(status_code, int):
        status_code = getattr(exc, "status_code", None)
    if not isinstance(status_code, int):
        status_code = None

    if (
        status_code == 429
        or "RESOURCE_EXHAUSTED" in upper
        or "QUOTA" in upper
        or "RATE LIMIT" in upper
    ):
        return "quota_exceeded", status_code or 429, True
    if (
        status_code == 504
        or "TIMEOUT" in upper
        or "TIMED OUT" in upper
        or "DEADLINE_EXCEEDED" in upper
    ):
        return "timeout", status_code or 504, True
    if status_code == 503 or any(
        tok in upper for tok in ("UNAVAILABLE", "CONNECTION", "RESET")
    ):
        return "service_unavailable", status_code or 503, True
    if any(tok in upper for tok in _TRANSIENT_STATUS_TOKENS):
        return "transient_error", status_code, True
    return "sdk_error", status_code, False


class GeminiClient:
    """Thin, defensive wrapper around the ``google-genai`` SDK client."""

    def __init__(
        self,
        config: AppConfig | None = None,
        *,
        sdk_client: Any | None = None,
        max_retries: int = DEFAULT_MAX_RETRIES,
    ) -> None:
        self._config = config or get_config()
        self._sdk_client = sdk_client
        self._max_retries = max(0, int(max_retries))

    @property
    def config(self) -> AppConfig:
        return self._config

    @property
    def is_configured(self) -> bool:
        """True when an injected mock SDK client is present or a real API key is configured."""
        return self._sdk_client is not None or self._config.gemini_configured

    def get_model_id(self, role: str) -> str:
        """Return the configured model ID for ``'extraction'`` or ``'drafting'``.

        Raises ``GeminiUnavailableError`` if the model ID env var is unset.
        Never substitutes a hardcoded model ID (ADR-006).
        """
        if role == "extraction":
            model_id = self._config.gemini_model_extraction.strip()
            env_name = "GEMINI_MODEL_EXTRACTION"
        elif role == "drafting":
            model_id = self._config.gemini_model_drafting.strip()
            env_name = "GEMINI_MODEL_DRAFTING"
        else:
            raise ValueError(f"Unknown Gemini model role: {role!r}")

        if not model_id:
            raise GeminiUnavailableError(
                "missing_model_id",
                f"{env_name} is not configured in environment / AppConfig.",
            )
        return model_id

    def _get_sdk_client(self) -> Any:
        if self._sdk_client is not None:
            return self._sdk_client

        if not self._config.gemini_configured:
            raise GeminiUnavailableError(
                "missing_api_key",
                "GEMINI_API_KEY is not configured.",
            )

        from google import genai
        from google.genai import types

        timeout_ms = int(self._config.gemini_timeout_seconds * 1000)
        http_options = types.HttpOptions(timeout=timeout_ms)
        self._sdk_client = genai.Client(
            api_key=self._config.gemini_api_key,
            http_options=http_options,
        )
        return self._sdk_client

    def _build_generate_config(
        self,
        *,
        system_instruction: str | None = None,
        response_mime_type: str | None = None,
        tools: list[Any] | None = None,
        include_temperature: bool = True,
    ) -> Any:
        from google.genai import types

        kwargs: dict[str, Any] = {}
        if system_instruction:
            kwargs["system_instruction"] = system_instruction
        if response_mime_type:
            kwargs["response_mime_type"] = response_mime_type
        if tools:
            kwargs["tools"] = tools
        if include_temperature:
            kwargs["temperature"] = 0.0
        return types.GenerateContentConfig(**kwargs)

    def generate_content(
        self,
        *,
        model_role: str,
        contents: Any,
        system_instruction: str | None = None,
        response_mime_type: str | None = None,
        tools: list[Any] | None = None,
        case_id: str | None = None,
        document_id: str | None = None,
    ) -> Any:
        """Invoke ``models.generate_content`` with bounded retry, timeout & redacted logging."""
        model_id = self.get_model_id(model_role)
        client = self._get_sdk_client()

        include_temp = True
        attempt = 0
        start = time.monotonic()

        while True:
            attempt += 1
            gen_config = self._build_generate_config(
                system_instruction=system_instruction,
                response_mime_type=response_mime_type,
                tools=tools,
                include_temperature=include_temp,
            )
            try:
                response = client.models.generate_content(
                    model=model_id,
                    contents=contents,
                    config=gen_config,
                )
                latency_ms = int((time.monotonic() - start) * 1000)
                logger.info(
                    "gemini_call_ok case_id=%s document_id=%s model_id=%s role=%s latency_ms=%d attempt=%d",
                    case_id or "-",
                    document_id or "-",
                    model_id,
                    model_role,
                    latency_ms,
                    attempt,
                )
                return response
            except GeminiClientError:
                raise
            except Exception as exc:
                if include_temp and _is_temperature_unsupported_error(exc):
                    include_temp = False
                    logger.info(
                        "gemini_temperature_omitted model_id=%s role=%s",
                        model_id,
                        model_role,
                    )
                    continue

                reason, status_code, retryable = _classify_sdk_error(exc)
                latency_ms = int((time.monotonic() - start) * 1000)
                safe_err = redact_text(str(exc))[:200]
                logger.warning(
                    "gemini_call_error case_id=%s document_id=%s model_id=%s role=%s reason=%s status=%s latency_ms=%d attempt=%d msg=%s",
                    case_id or "-",
                    document_id or "-",
                    model_id,
                    model_role,
                    reason,
                    status_code,
                    latency_ms,
                    attempt,
                    safe_err,
                )

                if retryable and attempt <= self._max_retries:
                    backoff = (0.5 * (2 ** (attempt - 1))) + secrets.SystemRandom().uniform(
                        0.0, 0.25
                    )
                    time.sleep(backoff)
                    continue

                if reason == "quota_exceeded":
                    raise GeminiQuotaError(
                        reason,
                        "Gemini API quota or rate limit exceeded.",
                        status_code=status_code,
                    ) from exc
                if reason == "timeout":
                    raise GeminiTimeoutError(
                        reason,
                        "Gemini API request timed out.",
                        status_code=status_code,
                    ) from exc
                raise GeminiUnavailableError(
                    reason,
                    f"Gemini API call failed ({reason}).",
                    status_code=status_code,
                ) from exc

    def generate_json(
        self,
        *,
        model_role: str,
        contents: Any,
        system_instruction: str | None = None,
        case_id: str | None = None,
        document_id: str | None = None,
        repair_on_malformed: bool = True,
    ) -> dict[str, Any]:
        """Call Gemini with ``response_mime_type='application/json'`` and parse a JSON object."""
        response = self.generate_content(
            model_role=model_role,
            contents=contents,
            system_instruction=system_instruction,
            response_mime_type="application/json",
            case_id=case_id,
            document_id=document_id,
        )
        raw_text = getattr(response, "text", None)
        try:
            return parse_json_response(raw_text)
        except GeminiMalformedResponseError:
            if not repair_on_malformed:
                raise
            repair_contents = [
                contents
                if isinstance(contents, str)
                else "Return the extracted JSON object strictly.",
                "Your previous output was not valid JSON. Return ONLY a single valid JSON object with no markdown fences or commentary.",
            ]
            repair_response = self.generate_content(
                model_role=model_role,
                contents=repair_contents,
                system_instruction=system_instruction,
                response_mime_type="application/json",
                case_id=case_id,
                document_id=document_id,
            )
            return parse_json_response(getattr(repair_response, "text", None))
