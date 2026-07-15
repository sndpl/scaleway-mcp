"""Error handling for tools.

Wraps Scaleway SDK exceptions in FastMCP :class:`ToolError`s with a clean
message, and redacts any credential values that might leak into it.
"""

from __future__ import annotations

import functools
import os
from collections.abc import Awaitable, Callable
from typing import Any, TypeVar

from fastmcp.exceptions import ToolError
from scaleway_core.api import ScalewayException

from .client import peek_credentials

T = TypeVar("T")

_SECRET_ENV_VARS = ("SCW_SECRET_KEY", "SCW_ACCESS_KEY")


def _known_secrets() -> list[str]:
    """Collect credential values to scrub, from env and the live client.

    Config-file/profile auth leaves the ``SCW_*`` env vars unset, so the active
    client's credentials are the authoritative source.
    """
    values = [os.environ.get(var) for var in _SECRET_ENV_VARS]
    values.extend(peek_credentials())
    return [value for value in values if value]


def redact(message: str) -> str:
    """Replace known credential values in a message with ``***``."""
    for secret in _known_secrets():
        if secret in message:
            message = message.replace(secret, "***")
    return message


def scaleway_tool(fn: Callable[..., Awaitable[T]]) -> Callable[..., Awaitable[T]]:
    """Decorate an async tool so SDK/validation errors become clean ToolErrors.

    :class:`ToolError` raised inside the tool (e.g. by guardrails) passes
    through untouched.
    """

    @functools.wraps(fn)
    async def wrapper(*args: Any, **kwargs: Any) -> T:
        try:
            return await fn(*args, **kwargs)
        except ToolError:
            raise
        except ScalewayException as exc:
            raise ToolError(redact(f"Scaleway API error: {exc}")) from exc
        except (ValueError, TypeError) as exc:
            raise ToolError(redact(f"Invalid request: {exc}")) from exc

    return wrapper
