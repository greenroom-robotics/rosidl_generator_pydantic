"""Tests for type conversion: get_basic_python_type and to_pydantic_type."""

from __future__ import annotations

from typing import Set

import pytest
from rosidl_parser.definition import (
    Array,
    BasicType,
    BoundedSequence,
    NamespacedType,
    UnboundedSequence,
    UnboundedString,
    UnboundedWString,
)

from rosidl_generator_pydantic import (
    BASIC_IDL_TYPES_TO_PYTHON,
    get_basic_python_type,
    to_pydantic_type,
)

from .conftest import ALL_BASIC_TYPENAMES

# ---------------------------------------------------------------------------
# get_basic_python_type
# ---------------------------------------------------------------------------


class TestGetBasicPythonType:
    """Tests for get_basic_python_type()."""

    @pytest.mark.parametrize("typename", ALL_BASIC_TYPENAMES)
    def test_all_basic_types_are_mapped(self, typename: str) -> None:
        bt = BasicType(typename)
        result = get_basic_python_type(bt)
        assert result is not None
        assert result == BASIC_IDL_TYPES_TO_PYTHON[typename]

    @pytest.mark.parametrize(
        "typename, expected",
        [
            ("boolean", "bool"),
            ("int8", "int"),
            ("uint8", "int"),
            ("int32", "int"),
            ("uint64", "int"),
            ("float", "float"),
            ("double", "float"),
            ("octet", "bytes"),
            ("char", "str"),
        ],
    )
    def test_specific_mappings(self, typename: str, expected: str) -> None:
        assert get_basic_python_type(BasicType(typename)) == expected

    def test_unbounded_string_maps_to_str(self) -> None:
        assert get_basic_python_type(UnboundedString()) == "str"

    def test_unbounded_wstring_maps_to_str(self) -> None:
        assert get_basic_python_type(UnboundedWString()) == "str"

    def test_namespaced_type_returns_none(self) -> None:
        ns = NamespacedType(["std_msgs", "msg"], "String")
        assert get_basic_python_type(ns) is None

    def test_array_type_returns_none(self) -> None:
        arr = Array(BasicType("double"), 3)
        assert get_basic_python_type(arr) is None

    def test_sequence_type_returns_none(self) -> None:
        seq = UnboundedSequence(BasicType("int32"))
        assert get_basic_python_type(seq) is None


# ---------------------------------------------------------------------------
# to_pydantic_type — basic types
# ---------------------------------------------------------------------------


class TestToPydanticTypeBasic:
    """Tests for to_pydantic_type() with basic types."""

    @pytest.mark.parametrize("typename", ALL_BASIC_TYPENAMES)
    def test_all_basic_types_produce_python_type(
        self, current_ns: NamespacedType, defined_classes: Set[str], typename: str
    ) -> None:
        result = to_pydantic_type(current_ns, defined_classes, BasicType(typename))
        assert result in ("bool", "int", "float", "str", "bytes")

    @pytest.mark.parametrize(
        "typename, expected",
        [
            ("boolean", "bool"),
            ("uint32", "int"),
            ("double", "float"),
            ("octet", "bytes"),
        ],
    )
    def test_basic_type_values(
        self,
        current_ns: NamespacedType,
        defined_classes: Set[str],
        typename: str,
        expected: str,
    ) -> None:
        result = to_pydantic_type(current_ns, defined_classes, BasicType(typename))
        assert result == expected

    def test_string_type_value(
        self,
        current_ns: NamespacedType,
        defined_classes: Set[str],
    ) -> None:
        result = to_pydantic_type(current_ns, defined_classes, UnboundedString())
        assert result == "str"


# ---------------------------------------------------------------------------
# to_pydantic_type — namespaced types
# ---------------------------------------------------------------------------


class TestToPydanticTypeNamespaced:
    """Tests for to_pydantic_type() with NamespacedType."""

    def test_same_namespace_defined_class_returns_bare_name(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        """Type defined in the same file -> bare class name (forward ref)."""
        same_ns_type = NamespacedType(["my_pkg", "msg"], "OtherLocalType")
        result = to_pydantic_type(current_ns, defined_classes, same_ns_type)
        assert result == "OtherLocalType"

    def test_same_namespace_not_defined_returns_pydantic_ref(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        """Type in same namespace but not in defined_classes -> full pydantic path."""
        other_type = NamespacedType(["my_pkg", "msg"], "NotInThisFile")
        result = to_pydantic_type(current_ns, defined_classes, other_type)
        assert result == "my_pkg.pydantic.msg.NotInThisFile"

    def test_different_package_returns_full_pydantic_path(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        ext_type = NamespacedType(["std_msgs", "msg"], "Header")
        result = to_pydantic_type(current_ns, defined_classes, ext_type)
        assert result == "std_msgs.pydantic.msg.Header"

    def test_service_namespace(self, defined_classes: Set[str]) -> None:
        current = NamespacedType(["my_pkg", "srv"], "MySrv")
        ext_type = NamespacedType(["other_pkg", "srv"], "OtherSrv")
        result = to_pydantic_type(current, defined_classes, ext_type)
        assert result == "other_pkg.pydantic.srv.OtherSrv"


# ---------------------------------------------------------------------------
# to_pydantic_type — collection types
# ---------------------------------------------------------------------------


class TestToPydanticTypeCollections:
    """Tests for to_pydantic_type() with Array, Sequence types."""

    def test_array_of_basic(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        arr = Array(BasicType("double"), 3)
        result = to_pydantic_type(current_ns, defined_classes, arr)
        assert result == "list[float]"

    def test_array_of_namespaced(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        arr = Array(NamespacedType(["std_msgs", "msg"], "Header"), 5)
        result = to_pydantic_type(current_ns, defined_classes, arr)
        assert result == "list[std_msgs.pydantic.msg.Header]"

    def test_unbounded_sequence_of_basic(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        seq = UnboundedSequence(BasicType("int32"))
        result = to_pydantic_type(current_ns, defined_classes, seq)
        assert result == "list[int]"

    def test_bounded_sequence_of_basic(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        seq = BoundedSequence(BasicType("uint8"), 256)
        result = to_pydantic_type(current_ns, defined_classes, seq)
        assert result == "list[int]"

    def test_unbounded_sequence_of_namespaced(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        seq = UnboundedSequence(NamespacedType(["geometry_msgs", "msg"], "Point"))
        result = to_pydantic_type(current_ns, defined_classes, seq)
        assert result == "list[geometry_msgs.pydantic.msg.Point]"

    def test_array_of_local_defined_class(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        arr = Array(NamespacedType(["my_pkg", "msg"], "OtherLocalType"), 2)
        result = to_pydantic_type(current_ns, defined_classes, arr)
        assert result == "list[OtherLocalType]"
