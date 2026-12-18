"""True-To-Cost Gemini AI integration package.

Core Principle: Gemini reads. Code calculates. You approve.
- Model IDs are loaded strictly from AppConfig (ADR-006).
- All financial calculations execute deterministically in backend/app/engine/apr.py.
- Demo fallback mode is always explicitly badged (ADR-008).
"""

from .fallback import (
    FallbackExtractionResult,
    load_demo_fallback_extraction,
)
from .function_calling import (
    APRRoundTripResult,
    build_compute_apr_declaration,
    run_compute_apr_roundtrip,
)
from .gemini_client import (
    GeminiClient,
    GeminiClientError,
    GeminiMalformedResponseError,
    GeminiQuotaError,
    GeminiTimeoutError,
    GeminiUnavailableError,
    PromptTemplate,
    load_prompt_template,
    parse_json_response,
)

__all__ = [
    "APRRoundTripResult",
    "FallbackExtractionResult",
    "GeminiClient",
    "GeminiClientError",
    "GeminiMalformedResponseError",
    "GeminiQuotaError",
    "GeminiTimeoutError",
    "GeminiUnavailableError",
    "PromptTemplate",
    "build_compute_apr_declaration",
    "load_demo_fallback_extraction",
    "load_prompt_template",
    "parse_json_response",
    "run_compute_apr_roundtrip",
]
