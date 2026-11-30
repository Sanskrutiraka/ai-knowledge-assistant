"""Utilities for resilient LLM calls with retry, exponential backoff, jitter, and fallback."""

from __future__ import annotations

import asyncio
import logging
import random
import re
from typing import Any, Callable, Coroutine

logger = logging.getLogger(__name__)

# Status codes that must NOT be retried
NON_RETRYABLE_STATUS_CODES = {400, 401, 403}

# Status codes that MUST be retried
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


class LLMUnavailableError(RuntimeError):
    """Raised when all retry and fallback attempts fail."""
    pass


def is_retryable_error(exc: Exception) -> bool:
    """Determine if an exception is retryable (429, 500, 502, 503, 504, or timeout/network).

    Must return False for 400, 401, 403.
    """
    # Check for asyncio/TimeoutError
    if isinstance(exc, (asyncio.TimeoutError, TimeoutError)):
        return True

    exc_str = str(exc)
    exc_type = type(exc).__name__

    # Look for HTTP status codes in exception string or attributes
    status_code = getattr(exc, "status_code", None) or getattr(exc, "code", None)

    if status_code is not None:
        try:
            status_code = int(status_code)
            if status_code in NON_RETRYABLE_STATUS_CODES:
                return False
            if status_code in RETRYABLE_STATUS_CODES:
                return True
        except (ValueError, TypeError):
            pass

    # Search for status codes in text representation
    for non_ret in NON_RETRYABLE_STATUS_CODES:
        # Match standalone code e.g. "403" or "403 Forbidden" or "code: 403"
        if re.search(rf"\b{non_ret}\b", exc_str):
            return False

    for ret in RETRYABLE_STATUS_CODES:
        if re.search(rf"\b{ret}\b", exc_str):
            return True

    # Check for common network/connection/timeout error names
    if any(term in exc_type.lower() or term in exc_str.lower() for term in [
        "timeout", "timed out", "connect", "connection", "rate limit", "resource exhausted", "unavailable"
    ]):
        return True

    return False


async def call_with_retry_and_fallback(
    execute_fn: Callable[[str], Coroutine[Any, Any, Any]],
    primary_model: str,
    fallback_model: str | None,
    on_fallback_used: Callable[[], None] | None = None,
    max_primary_attempts: int = 4,
) -> Any:
    """Call execute_fn(model_name) with exponential backoff & jitter on retryable errors.

    - Up to 4 attempts on primary model.
    - First wait ~1s, backoff with jitter, total wait < 20s.
    - If primary fails on all attempts with retryable errors, attempt once on fallback_model.
    - If non-retryable error (e.g. 400, 401, 403), raises immediately without retry.
    - If all attempts fail, raises LLMUnavailableError.
    """
    last_exc: Exception | None = None

    # Attempts on primary model
    for attempt in range(1, max_primary_attempts + 1):
        try:
            return await execute_fn(primary_model)
        except Exception as exc:
            last_exc = exc
            if not is_retryable_error(exc):
                logger.warning("Non-retryable LLM error on attempt %d: %s", attempt, exc)
                raise exc

            logger.warning("Retryable LLM error on %s (attempt %d/%d): %s", primary_model, attempt, max_primary_attempts, exc)
            if attempt < max_primary_attempts:
                # Exponential backoff: ~1s base, multiplied by 2^(attempt - 1), plus jitter [0, 0.5s]
                # attempt 1: 1.0s + jitter (~1.0s - 1.5s)
                # attempt 2: 2.0s + jitter (~2.0s - 2.5s)
                # attempt 3: 4.0s + jitter (~4.0s - 4.5s)
                # Total extra wait ~ 7s to 8.5s (well under 20s)
                base_wait = 1.0 * (2 ** (attempt - 1))
                jitter = random.uniform(0.0, 0.5)
                wait_time = base_wait + jitter
                await asyncio.sleep(wait_time)

    # Primary attempts exhausted; try fallback model if available
    if fallback_model and fallback_model != primary_model:
        logger.warning("Primary model %s exhausted with retryable errors. Attempting fallback model %s.", primary_model, fallback_model)
        if on_fallback_used:
            on_fallback_used()
        try:
            return await execute_fn(fallback_model)
        except Exception as fallback_exc:
            logger.error("Fallback model %s failed: %s", fallback_model, fallback_exc)
            raise LLMUnavailableError(f"All LLM attempts failed (fallback error: {fallback_exc})") from fallback_exc

    raise LLMUnavailableError(f"All LLM attempts failed: {last_exc}") from last_exc
