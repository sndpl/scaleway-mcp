"""Tests for the SDK-object serializer."""

from __future__ import annotations

import datetime
import enum
from dataclasses import dataclass
from decimal import Decimal

from scaleway_mcp.serialization import serialize_list, to_dict


class Color(enum.Enum):
    RED = "red"
    BLUE = "blue"


@dataclass
class Inner:
    value: int
    color: Color


@dataclass
class Outer:
    name: str
    created_at: datetime.datetime
    price: Decimal
    inner: Inner
    tags: list[str]


def test_primitives_passthrough():
    assert to_dict(None) is None
    assert to_dict(42) == 42
    assert to_dict(True) is True
    assert to_dict("x") == "x"


def test_enum_and_datetime_and_decimal():
    assert to_dict(Color.RED) == "red"
    assert to_dict(datetime.date(2026, 7, 15)) == "2026-07-15"
    assert to_dict(Decimal("3.50")) == "3.50"


def test_nested_dataclass():
    obj = Outer(
        name="srv",
        created_at=datetime.datetime(2026, 7, 15, 12, 0, 0),
        price=Decimal("1.5"),
        inner=Inner(value=1, color=Color.BLUE),
        tags=["a", "b"],
    )
    result = to_dict(obj)
    assert result == {
        "name": "srv",
        "created_at": "2026-07-15T12:00:00",
        "price": "1.5",
        "inner": {"value": 1, "color": "blue"},
        "tags": ["a", "b"],
    }


def test_dict_and_collections():
    assert to_dict({"k": Color.RED}) == {"k": "red"}
    assert to_dict((1, 2)) == [1, 2]
    assert sorted(to_dict({Color.RED, Color.BLUE})) == ["blue", "red"]


def test_bytes_decoded():
    assert to_dict(b"hello") == "hello"


def test_unknown_falls_back_to_str():
    class Weird:
        def __str__(self):
            return "weird"

    assert to_dict(Weird()) == "weird"


def test_serialize_list():
    assert serialize_list([Inner(1, Color.RED), Inner(2, Color.BLUE)]) == [
        {"value": 1, "color": "red"},
        {"value": 2, "color": "blue"},
    ]
