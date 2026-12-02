"""Shared fixtures for rosidl_generator_pydantic tests.

Constructs rosidl_parser.definition types directly — no ROS workspace needed.
"""

from __future__ import annotations

from typing import Set

import pytest
from rosidl_parser.definition import (
    Action,
    Array,
    BasicType,
    BoundedSequence,
    Constant,
    Member,
    Message,
    NamespacedType,
    Service,
    Structure,
    UnboundedSequence,
    UnboundedString,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def make_member(typename: str, name: str) -> Member:
    """Create a Member with a BasicType."""
    return Member(BasicType(typename), name)


def make_ns_member(namespaces: list[str], type_name: str, field_name: str) -> Member:
    """Create a Member with a NamespacedType."""
    return Member(NamespacedType(namespaces, type_name), field_name)


def make_message(
    namespaces: list[str],
    name: str,
    members: list[Member] | None = None,
    constants: list[Constant] | None = None,
) -> Message:
    """Build a Message from namespace, name, and optional members/constants."""
    ns = NamespacedType(namespaces, name)
    struct = Structure(ns, members)
    if constants:
        msg = Message(struct)
        msg.constants = constants
        return msg
    return Message(struct)


def make_service(
    namespaces: list[str],
    name: str,
    request_members: list[Member] | None = None,
    response_members: list[Member] | None = None,
) -> Service:
    """Build a Service with optional request/response members."""
    ns = NamespacedType(namespaces, name)
    req = make_message(namespaces, f"{name}_Request", request_members)
    resp = make_message(namespaces, f"{name}_Response", response_members)
    return Service(ns, req, resp)


def make_action(
    namespaces: list[str],
    name: str,
    goal_members: list[Member] | None = None,
    result_members: list[Member] | None = None,
    feedback_members: list[Member] | None = None,
) -> Action:
    """Build an Action with optional goal/result/feedback members."""
    ns = NamespacedType(namespaces, name)
    goal = make_message(namespaces, f"{name}_Goal", goal_members)
    result = make_message(namespaces, f"{name}_Result", result_members)
    feedback = make_message(namespaces, f"{name}_Feedback", feedback_members)
    return Action(ns, goal, result, feedback)


# ---------------------------------------------------------------------------
# Common namespaces
# ---------------------------------------------------------------------------


@pytest.fixture
def std_msgs_ns() -> NamespacedType:
    return NamespacedType(["std_msgs", "msg"], "String")


@pytest.fixture
def geometry_ns() -> NamespacedType:
    return NamespacedType(["geometry_msgs", "msg"], "Pose")


@pytest.fixture
def current_ns() -> NamespacedType:
    """A 'current' namespace used as context for type resolution."""
    return NamespacedType(["my_pkg", "msg"], "MyMessage")


@pytest.fixture
def defined_classes() -> Set[str]:
    """A set of class names 'defined in the same file'."""
    return {"MyMessage", "OtherLocalType"}


# ---------------------------------------------------------------------------
# Basic types
# ---------------------------------------------------------------------------

# Valid BasicType.typename values (from rosidl_parser.definition.BASIC_TYPES)
ALL_BASIC_TYPENAMES = [
    "boolean",
    "octet",
    "char",
    "wchar",
    "float",
    "double",
    "long double",
    "int8",
    "uint8",
    "int16",
    "uint16",
    "int32",
    "uint32",
    "int64",
    "uint64",
]

# Integer types that have numeric constraints
NUMERIC_TYPENAMES = [
    "int8",
    "uint8",
    "int16",
    "uint16",
    "int32",
    "uint32",
    "int64",
    "uint64",
    # "octet" excluded: maps to Python bytes, not int
]

FLOAT_TYPENAMES = [
    "float",
    "double",
    "long double",
]


# ---------------------------------------------------------------------------
# Composite message fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def simple_msg() -> Message:
    """A message with basic scalar fields."""
    return make_message(
        ["my_pkg", "msg"],
        "SimpleMsg",
        [
            make_member("uint32", "count"),
            make_member("double", "value"),
            Member(UnboundedString(), "label"),
            make_member("boolean", "active"),
        ],
    )


@pytest.fixture
def nested_msg() -> Message:
    """A message with a nested NamespacedType field."""
    return make_message(
        ["my_pkg", "msg"],
        "NestedMsg",
        [
            make_ns_member(["std_msgs", "msg"], "Header", "header"),
            make_member("double", "data"),
        ],
    )


@pytest.fixture
def array_msg() -> Message:
    """A message with Array (fixed-size) and Sequence fields."""
    return make_message(
        ["my_pkg", "msg"],
        "ArrayMsg",
        [
            Member(Array(BasicType("double"), 3), "position"),
            Member(UnboundedSequence(BasicType("int32")), "values"),
            Member(BoundedSequence(BasicType("uint8"), 256), "data"),
            Member(
                UnboundedSequence(NamespacedType(["geometry_msgs", "msg"], "Point")),
                "points",
            ),
        ],
    )


@pytest.fixture
def empty_msg() -> Message:
    """A message with the empty structure sentinel member."""
    return make_message(
        ["my_pkg", "msg"],
        "EmptyMsg",
        [make_member("uint8", "structure_needs_at_least_one_member")],
    )


@pytest.fixture
def constant_msg() -> Message:
    """A message with constants."""
    return make_message(
        ["my_pkg", "msg"],
        "StatusMsg",
        [make_member("uint8", "status")],
        constants=[
            Constant("OK", BasicType("uint8"), 0),
            Constant("ERROR", BasicType("uint8"), 1),
        ],
    )


@pytest.fixture
def ambiguous_constants_msg() -> Message:
    """A message with constants but two fields of the same type (ambiguous mapping)."""
    return make_message(
        ["my_pkg", "msg"],
        "AmbiguousMsg",
        [
            make_member("uint8", "status"),
            make_member("uint8", "priority"),
        ],
        constants=[
            Constant("OK", BasicType("uint8"), 0),
            Constant("ERROR", BasicType("uint8"), 1),
        ],
    )


@pytest.fixture
def multi_group_constants_msg() -> Message:
    """A message with two constant groups, each matching one field."""
    return make_message(
        ["my_pkg", "msg"],
        "MultiGroupMsg",
        [
            make_member("uint8", "status"),
            make_member("int32", "mode"),
        ],
        constants=[
            Constant("OK", BasicType("uint8"), 0),
            Constant("ERROR", BasicType("uint8"), 1),
            Constant("MANUAL", BasicType("int32"), 0),
            Constant("AUTO", BasicType("int32"), 1),
        ],
    )


@pytest.fixture
def no_matching_field_msg() -> Message:
    """A message with uint8 constants but only a string field (no match)."""
    return make_message(
        ["my_pkg", "msg"],
        "NoMatchMsg",
        [Member(UnboundedString(), "label")],
        constants=[
            Constant("OK", BasicType("uint8"), 0),
            Constant("ERROR", BasicType("uint8"), 1),
        ],
    )


@pytest.fixture
def prefix_constants_msg() -> Message:
    """A message with multiple fields and prefix-named constants (windlass-style)."""
    return make_message(
        ["my_pkg", "msg"],
        "WindlassMsg",
        [
            make_member("uint8", "sid"),
            make_member("uint8", "direction"),
            make_member("uint8", "speed_type"),
        ],
        constants=[
            Constant("DIRECTION_OFF", BasicType("uint8"), 0),
            Constant("DIRECTION_DOWN", BasicType("uint8"), 1),
            Constant("DIRECTION_UP", BasicType("uint8"), 2),
            Constant("SPEED_TYPE_SINGLE", BasicType("uint8"), 0),
            Constant("SPEED_TYPE_DUAL", BasicType("uint8"), 1),
        ],
    )


@pytest.fixture
def string_constant_msg() -> Message:
    """A message with string constants (e.g., mode names)."""
    return make_message(
        ["my_pkg", "msg"],
        "ModeMsg",
        [Member(UnboundedString(), "mode")],
        constants=[
            Constant("MODE_NONE", UnboundedString(), "none"),
            Constant("MODE_MANEUVER", UnboundedString(), "maneuver"),
            Constant("MODE_MAX", UnboundedString(), "max"),
        ],
    )


@pytest.fixture
def simple_srv() -> Service:
    """A service with basic request/response."""
    return make_service(
        ["my_pkg", "srv"],
        "AddTwoInts",
        request_members=[
            make_member("int64", "a"),
            make_member("int64", "b"),
        ],
        response_members=[
            make_member("int64", "sum"),
        ],
    )


@pytest.fixture
def simple_action() -> Action:
    """An action with basic goal/result/feedback."""
    return make_action(
        ["my_pkg", "action"],
        "Fibonacci",
        goal_members=[make_member("int32", "order")],
        result_members=[
            Member(UnboundedSequence(BasicType("int32")), "sequence"),
        ],
        feedback_members=[
            Member(UnboundedSequence(BasicType("int32")), "partial_sequence"),
        ],
    )
