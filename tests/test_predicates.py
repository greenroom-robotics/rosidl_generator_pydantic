"""Tests for type predicates and utility functions."""

from __future__ import annotations

from typing import Set

import pytest
from rosidl_parser.definition import (
    Array,
    BasicType,
    BoundedSequence,
    Member,
    Message,
    NamespacedType,
    UnboundedSequence,
    UnboundedString,
)

from rosidl_generator_pydantic import (
    NUMPY_DTYPE_MAP,
    get_numpy_dtype,
    get_pydantic_ref,
    get_ros_msg_ref,
    has_numpy_fields,
    is_namespaced_type,
    is_nested_namespaced_sequence,
    is_sequence_type,
    needs_list_conversion,
    needs_numpy_conversion,
)

from .conftest import make_message

# ---------------------------------------------------------------------------
# is_namespaced_type
# ---------------------------------------------------------------------------


class TestIsNamespacedType:
    def test_basic_type_is_not_namespaced(self) -> None:
        assert is_namespaced_type(BasicType("int32")) is False

    def test_namespaced_type_is_namespaced(self) -> None:
        assert is_namespaced_type(NamespacedType(["pkg", "msg"], "Foo")) is True

    def test_array_is_not_namespaced(self) -> None:
        assert is_namespaced_type(Array(BasicType("double"), 3)) is False

    def test_sequence_is_not_namespaced(self) -> None:
        assert is_namespaced_type(UnboundedSequence(BasicType("int32"))) is False


# ---------------------------------------------------------------------------
# is_sequence_type
# ---------------------------------------------------------------------------


class TestIsSequenceType:
    def test_array_is_sequence(self) -> None:
        assert is_sequence_type(Array(BasicType("double"), 3)) is True

    def test_unbounded_sequence_is_sequence(self) -> None:
        assert is_sequence_type(UnboundedSequence(BasicType("int32"))) is True

    def test_bounded_sequence_is_sequence(self) -> None:
        assert is_sequence_type(BoundedSequence(BasicType("uint8"), 10)) is True

    def test_basic_type_is_not_sequence(self) -> None:
        assert is_sequence_type(BasicType("int32")) is False

    def test_namespaced_is_not_sequence(self) -> None:
        ns = NamespacedType(["pkg", "msg"], "Foo")
        assert is_sequence_type(ns) is False


# ---------------------------------------------------------------------------
# is_nested_namespaced_sequence
# ---------------------------------------------------------------------------


class TestIsNestedNamespacedSequence:
    def test_array_of_namespaced(self) -> None:
        arr = Array(NamespacedType(["pkg", "msg"], "Foo"), 3)
        assert is_nested_namespaced_sequence(arr) is True

    def test_sequence_of_namespaced(self) -> None:
        seq = UnboundedSequence(NamespacedType(["pkg", "msg"], "Foo"))
        assert is_nested_namespaced_sequence(seq) is True

    def test_array_of_basic(self) -> None:
        arr = Array(BasicType("double"), 3)
        assert is_nested_namespaced_sequence(arr) is False

    def test_sequence_of_basic(self) -> None:
        seq = UnboundedSequence(BasicType("int32"))
        assert is_nested_namespaced_sequence(seq) is False

    def test_basic_type(self) -> None:
        assert is_nested_namespaced_sequence(BasicType("int32")) is False

    def test_namespaced_type_not_a_sequence(self) -> None:
        ns = NamespacedType(["pkg", "msg"], "Foo")
        assert is_nested_namespaced_sequence(ns) is False


# ---------------------------------------------------------------------------
# needs_numpy_conversion
# ---------------------------------------------------------------------------


class TestNeedsNumpyConversion:
    """Only Array of numeric basic types needs numpy conversion."""

    @pytest.mark.parametrize(
        "typename",
        ["float", "double", "int32", "uint8", "int64", "boolean"],
    )
    def test_array_of_numeric_needs_numpy(self, typename: str) -> None:
        arr = Array(BasicType(typename), 3)
        assert needs_numpy_conversion(arr) is True

    def test_array_of_string_no_numpy(self) -> None:
        arr = Array(UnboundedString(), 3)
        assert needs_numpy_conversion(arr) is False

    def test_unbounded_sequence_never_needs_numpy(self) -> None:
        """UnboundedSequence uses array.array, not numpy."""
        seq = UnboundedSequence(BasicType("double"))
        assert needs_numpy_conversion(seq) is False

    def test_bounded_sequence_never_needs_numpy(self) -> None:
        seq = BoundedSequence(BasicType("double"), 10)
        assert needs_numpy_conversion(seq) is False

    def test_array_of_namespaced_no_numpy(self) -> None:
        arr = Array(NamespacedType(["pkg", "msg"], "Foo"), 3)
        assert needs_numpy_conversion(arr) is False

    def test_basic_type_no_numpy(self) -> None:
        assert needs_numpy_conversion(BasicType("double")) is False


# ---------------------------------------------------------------------------
# needs_list_conversion
# ---------------------------------------------------------------------------


class TestNeedsListConversion:
    """Array/Sequence of numeric types need list() conversion in from_msg."""

    @pytest.mark.parametrize(
        "typename",
        ["double", "int32", "uint8", "boolean"],
    )
    def test_array_of_numeric_needs_list(self, typename: str) -> None:
        arr = Array(BasicType(typename), 3)
        assert needs_list_conversion(arr) is True

    @pytest.mark.parametrize(
        "typename",
        ["double", "int32", "uint8"],
    )
    def test_unbounded_sequence_of_numeric_needs_list(self, typename: str) -> None:
        seq = UnboundedSequence(BasicType(typename))
        assert needs_list_conversion(seq) is True

    def test_sequence_of_string_no_conversion(self) -> None:
        seq = UnboundedSequence(UnboundedString())
        assert needs_list_conversion(seq) is False

    def test_sequence_of_namespaced_no_conversion(self) -> None:
        seq = UnboundedSequence(NamespacedType(["pkg", "msg"], "Foo"))
        assert needs_list_conversion(seq) is False

    def test_basic_type_no_conversion(self) -> None:
        assert needs_list_conversion(BasicType("int32")) is False


# ---------------------------------------------------------------------------
# get_numpy_dtype
# ---------------------------------------------------------------------------


class TestGetNumpyDtype:
    @pytest.mark.parametrize(
        "typename, expected",
        [
            ("float", "numpy.float32"),
            ("double", "numpy.float64"),
            ("int8", "numpy.int8"),
            ("uint8", "numpy.uint8"),
            ("int32", "numpy.int32"),
            ("uint64", "numpy.uint64"),
            ("boolean", "numpy.bool_"),
            ("octet", "numpy.uint8"),
        ],
    )
    def test_known_dtypes(self, typename: str, expected: str) -> None:
        arr = Array(BasicType(typename), 3)
        assert get_numpy_dtype(arr) == expected

    def test_all_mapped_types_have_dtype(self) -> None:
        for typename in NUMPY_DTYPE_MAP:
            arr = Array(BasicType(typename), 1)
            result = get_numpy_dtype(arr)
            assert result == NUMPY_DTYPE_MAP[typename]

    def test_non_array_returns_default(self) -> None:
        seq = UnboundedSequence(BasicType("double"))
        assert get_numpy_dtype(seq) == "numpy.float64"


# ---------------------------------------------------------------------------
# get_ros_msg_ref
# ---------------------------------------------------------------------------


class TestGetRosMsgRef:
    def test_simple_msg(self) -> None:
        ns = NamespacedType(["std_msgs", "msg"], "Header")
        assert get_ros_msg_ref(ns) == "std_msgs.msg.Header"

    def test_srv(self) -> None:
        ns = NamespacedType(["my_pkg", "srv"], "AddTwoInts")
        assert get_ros_msg_ref(ns) == "my_pkg.srv.AddTwoInts"

    def test_action(self) -> None:
        ns = NamespacedType(["nav2_msgs", "action"], "NavigateToPose")
        assert get_ros_msg_ref(ns) == "nav2_msgs.action.NavigateToPose"


# ---------------------------------------------------------------------------
# get_pydantic_ref
# ---------------------------------------------------------------------------


class TestGetPydanticRef:
    def test_external_type(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        ext = NamespacedType(["std_msgs", "msg"], "Header")
        result = get_pydantic_ref(ext, current_ns, defined_classes)
        assert result == "std_msgs.pydantic.msg.Header"

    def test_local_defined_type(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        local = NamespacedType(["my_pkg", "msg"], "OtherLocalType")
        result = get_pydantic_ref(local, current_ns, defined_classes)
        assert result == "OtherLocalType"


# ---------------------------------------------------------------------------
# has_numpy_fields
# ---------------------------------------------------------------------------


class TestHasNumpyFields:
    def test_msg_with_array_of_float(self) -> None:
        msg = make_message(
            ["pkg", "msg"],
            "Msg",
            [Member(Array(BasicType("double"), 3), "data")],
        )
        assert has_numpy_fields(msg) is True

    def test_msg_with_only_scalars(self, simple_msg: Message) -> None:
        assert has_numpy_fields(simple_msg) is False

    def test_msg_with_unbounded_sequence(self) -> None:
        msg = make_message(
            ["pkg", "msg"],
            "Msg",
            [Member(UnboundedSequence(BasicType("double")), "data")],
        )
        assert has_numpy_fields(msg) is False

    def test_msg_with_mixed_fields(self) -> None:
        msg = make_message(
            ["pkg", "msg"],
            "Msg",
            [
                Member(UnboundedString(), "name"),
                Member(Array(BasicType("int32"), 4), "values"),
            ],
        )
        assert has_numpy_fields(msg) is True

    def test_empty_msg(self, empty_msg: Message) -> None:
        assert has_numpy_fields(empty_msg) is False
