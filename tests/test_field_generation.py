"""Tests for Field() generation: constraints, defaults, and combined expressions."""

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
)

from rosidl_generator_pydantic import (
    NUMERIC_CONSTRAINTS,
    to_pydantic_default_with_constraints,
    to_pydantic_field_kwargs,
)

from .conftest import FLOAT_TYPENAMES, NUMERIC_TYPENAMES

# ---------------------------------------------------------------------------
# to_pydantic_field_kwargs
# ---------------------------------------------------------------------------


class TestToPydanticFieldKwargs:
    """Tests for constraint extraction from ROS IDL types."""

    @pytest.mark.parametrize("typename", NUMERIC_TYPENAMES)
    def test_integer_types_have_ge_le(self, typename: str) -> None:
        kwargs = to_pydantic_field_kwargs(BasicType(typename))
        assert "ge" in kwargs
        assert "le" in kwargs
        assert kwargs["ge"] <= kwargs["le"]

    @pytest.mark.parametrize("typename", NUMERIC_TYPENAMES)
    def test_constraints_match_table(self, typename: str) -> None:
        kwargs = to_pydantic_field_kwargs(BasicType(typename))
        expected = NUMERIC_CONSTRAINTS[typename]
        assert kwargs == expected

    def test_uint8_constraints(self) -> None:
        kwargs = to_pydantic_field_kwargs(BasicType("uint8"))
        assert kwargs == {"ge": 0, "le": 255}

    def test_int16_constraints(self) -> None:
        kwargs = to_pydantic_field_kwargs(BasicType("int16"))
        assert kwargs == {"ge": -32768, "le": 32767}

    def test_uint64_constraints(self) -> None:
        kwargs = to_pydantic_field_kwargs(BasicType("uint64"))
        assert kwargs == {"ge": 0, "le": 18446744073709551615}

    @pytest.mark.parametrize("typename", FLOAT_TYPENAMES)
    def test_float_types_have_no_constraints(self, typename: str) -> None:
        kwargs = to_pydantic_field_kwargs(BasicType(typename))
        assert kwargs == {}

    def test_string_has_no_constraints(self) -> None:
        assert to_pydantic_field_kwargs(UnboundedString()) == {}

    def test_boolean_has_no_constraints(self) -> None:
        assert to_pydantic_field_kwargs(BasicType("boolean")) == {}

    def test_array_has_min_max_length(self) -> None:
        arr = Array(BasicType("double"), 3)
        kwargs = to_pydantic_field_kwargs(arr)
        assert kwargs == {"min_length": 3, "max_length": 3}

    def test_bounded_sequence_has_max_length(self) -> None:
        seq = BoundedSequence(BasicType("uint8"), 256)
        kwargs = to_pydantic_field_kwargs(seq)
        assert kwargs == {"max_length": 256}

    def test_unbounded_sequence_has_no_constraints(self) -> None:
        seq = UnboundedSequence(BasicType("int32"))
        kwargs = to_pydantic_field_kwargs(seq)
        assert kwargs == {}

    def test_namespaced_type_has_no_constraints(self) -> None:
        ns = NamespacedType(["std_msgs", "msg"], "Header")
        kwargs = to_pydantic_field_kwargs(ns)
        assert kwargs == {}


# ---------------------------------------------------------------------------
# to_pydantic_default_with_constraints
# ---------------------------------------------------------------------------


class TestToPydanticDefaultWithConstraints:
    """Tests for default value + Field() expression generation."""

    def test_uint8_produces_field_with_constraints(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        result = to_pydantic_default_with_constraints(
            current_ns, defined_classes, BasicType("uint8")
        )
        assert "Field(" in result
        assert "default=0" in result
        assert "ge=0" in result
        assert "le=255" in result

    def test_int32_produces_field_with_constraints(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        result = to_pydantic_default_with_constraints(
            current_ns, defined_classes, BasicType("int32")
        )
        assert "Field(" in result
        assert "default=0" in result
        assert "ge=-2147483648" in result

    def test_float64_produces_plain_default(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        result = to_pydantic_default_with_constraints(
            current_ns, defined_classes, BasicType("double")
        )
        assert result == "0.0"

    def test_string_produces_plain_default(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        result = to_pydantic_default_with_constraints(
            current_ns, defined_classes, UnboundedString()
        )
        assert result == "''"

    def test_boolean_produces_plain_default(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        result = to_pydantic_default_with_constraints(
            current_ns, defined_classes, BasicType("boolean")
        )
        assert result == "False"

    def test_namespaced_type_uses_default_factory(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        ns = NamespacedType(["std_msgs", "msg"], "Header")
        result = to_pydantic_default_with_constraints(current_ns, defined_classes, ns)
        assert "Field(default_factory=" in result
        assert "std_msgs.pydantic.msg.Header" in result

    def test_local_namespaced_type_uses_bare_name(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        local = NamespacedType(["my_pkg", "msg"], "OtherLocalType")
        result = to_pydantic_default_with_constraints(
            current_ns, defined_classes, local
        )
        assert result == "Field(default_factory=OtherLocalType)"

    def test_unbounded_sequence_uses_default_factory_list(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        seq = UnboundedSequence(BasicType("int32"))
        result = to_pydantic_default_with_constraints(current_ns, defined_classes, seq)
        assert result == "Field(default_factory=list)"

    def test_array_uses_default_factory_list_with_length(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        arr = Array(BasicType("double"), 3)
        result = to_pydantic_default_with_constraints(current_ns, defined_classes, arr)
        assert "Field(default_factory=list" in result
        assert "min_length=3" in result
        assert "max_length=3" in result

    def test_bounded_sequence_uses_default_factory_list_with_max(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        seq = BoundedSequence(BasicType("uint8"), 100)
        result = to_pydantic_default_with_constraints(current_ns, defined_classes, seq)
        assert "Field(default_factory=list" in result
        assert "max_length=100" in result

    def test_octet_produces_field_with_constraints(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        result = to_pydantic_default_with_constraints(
            current_ns, defined_classes, BasicType("octet")
        )
        assert "Field(" in result
        assert "default=b''" in result
        assert "ge=0" in result
        assert "le=255" in result


# ---------------------------------------------------------------------------
# Verify generated expressions are syntactically valid Python
# ---------------------------------------------------------------------------


class TestFieldExpressionValidity:
    """Verify the generated Field() expressions are valid Python syntax."""

    @pytest.mark.parametrize(
        "typename",
        ["uint8", "int16", "uint32", "int64", "double", "boolean"],
    )
    def test_basic_type_expression_is_valid_python(
        self, current_ns: NamespacedType, defined_classes: Set[str], typename: str
    ) -> None:
        expr = to_pydantic_default_with_constraints(
            current_ns, defined_classes, BasicType(typename)
        )
        # Should be compilable as a Python expression
        compile(expr, "<test>", "eval")

    def test_string_expression_is_valid_python(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        expr = to_pydantic_default_with_constraints(
            current_ns, defined_classes, UnboundedString()
        )
        compile(expr, "<test>", "eval")

    def test_array_expression_is_valid_python(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        arr = Array(BasicType("double"), 3)
        expr = to_pydantic_default_with_constraints(current_ns, defined_classes, arr)
        compile(expr, "<test>", "eval")

    def test_bounded_sequence_expression_is_valid_python(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        seq = BoundedSequence(BasicType("uint8"), 256)
        expr = to_pydantic_default_with_constraints(current_ns, defined_classes, seq)
        compile(expr, "<test>", "eval")

    def test_namespaced_expression_is_valid_python(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        ns = NamespacedType(["std_msgs", "msg"], "Header")
        expr = to_pydantic_default_with_constraints(current_ns, defined_classes, ns)
        compile(expr, "<test>", "eval")
