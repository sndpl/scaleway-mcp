"""Convert Scaleway SDK objects into JSON-safe structures.

The SDK returns dataclasses whose fields may hold enums, datetimes, Decimals
and nested dataclasses. :func:`to_dict` normalises all of these into plain
JSON-serialisable Python values so tools can return structured output.
"""

from __future__ import annotations

import dataclasses
import datetime
import enum
from decimal import Decimal
from typing import Any


def to_dict(obj: Any) -> Any:
    """Recursively convert an SDK object into JSON-safe primitives."""
    if obj is None or isinstance(obj, (str, int, float, bool)):
        return obj
    if isinstance(obj, enum.Enum):
        return obj.value
    if isinstance(obj, (datetime.datetime, datetime.date, datetime.time)):
        return obj.isoformat()
    if isinstance(obj, Decimal):
        return str(obj)
    if isinstance(obj, (bytes, bytearray)):
        return bytes(obj).decode("utf-8", errors="replace")
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        return {f.name: to_dict(getattr(obj, f.name)) for f in dataclasses.fields(obj)}
    if isinstance(obj, dict):
        return {str(k): to_dict(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple, set, frozenset)):
        return [to_dict(item) for item in obj]
    return str(obj)


def serialize_list(items: Any) -> list[Any]:
    """Serialize an iterable of SDK objects into a list of JSON-safe values."""
    return [to_dict(item) for item in items]
