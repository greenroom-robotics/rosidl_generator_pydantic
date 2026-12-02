"""Tests for enum field mapping: grouping constants and assigning to fields."""

from __future__ import annotations

from rosidl_parser.definition import (
    Array,
    BasicType,
    Constant,
    Member,
    Message,
    UnboundedSequence,
    UnboundedString,
)

from rosidl_generator_pydantic import (
    _constant_matches_field,
    _strip_field_prefix,
    get_enum_field_mapping,
    to_enum_class_name,
    to_pydantic_enum_base_class,
    to_pydantic_enum_default,
    to_pydantic_enum_members,
)

from .conftest import make_member, make_message

# ---------------------------------------------------------------------------
# get_enum_field_mapping
# ---------------------------------------------------------------------------


class TestGetEnumFieldMapping:
    """Tests for constant-to-field mapping logic."""

    def test_single_field_matches(self, constant_msg: Message) -> None:
        mapping = get_enum_field_mapping(constant_msg)
        assert "status" in mapping
        assert len(mapping["status"]) == 2
        assert mapping["status"][0].name == "OK"
        assert mapping["status"][0].value == 0
        assert mapping["status"][1].name == "ERROR"
        assert mapping["status"][1].value == 1

    def test_no_constants_returns_empty(self, simple_msg: Message) -> None:
        mapping = get_enum_field_mapping(simple_msg)
        assert mapping == {}

    def test_no_matching_field_returns_empty(
        self, no_matching_field_msg: Message
    ) -> None:
        mapping = get_enum_field_mapping(no_matching_field_msg)
        assert mapping == {}

    def test_ambiguous_fields_returns_empty(
        self, ambiguous_constants_msg: Message
    ) -> None:
        mapping = get_enum_field_mapping(ambiguous_constants_msg)
        assert mapping == {}

    def test_multi_group_maps_each_field(
        self, multi_group_constants_msg: Message
    ) -> None:
        mapping = get_enum_field_mapping(multi_group_constants_msg)
        assert "status" in mapping
        assert "mode" in mapping
        assert [c.name for c in mapping["status"]] == ["OK", "ERROR"]
        assert [c.name for c in mapping["mode"]] == ["MANUAL", "AUTO"]

    def test_array_fields_excluded(self) -> None:
        """Array/sequence fields should not match constants."""
        msg = make_message(
            ["my_pkg", "msg"],
            "ArrayConstMsg",
            [Member(Array(BasicType("uint8"), 3), "data")],
            constants=[Constant("A", BasicType("uint8"), 0)],
        )
        mapping = get_enum_field_mapping(msg)
        assert mapping == {}

    def test_sequence_fields_excluded(self) -> None:
        msg = make_message(
            ["my_pkg", "msg"],
            "SeqConstMsg",
            [Member(UnboundedSequence(BasicType("uint8")), "data")],
            constants=[Constant("A", BasicType("uint8"), 0)],
        )
        mapping = get_enum_field_mapping(msg)
        assert mapping == {}

    def test_constants_sorted_by_value(self) -> None:
        """Constants should be sorted by value regardless of definition order."""
        msg = make_message(
            ["my_pkg", "msg"],
            "SortedMsg",
            [make_member("uint8", "level")],
            constants=[
                Constant("HIGH", BasicType("uint8"), 2),
                Constant("LOW", BasicType("uint8"), 0),
                Constant("MED", BasicType("uint8"), 1),
            ],
        )
        mapping = get_enum_field_mapping(msg)
        assert [c.value for c in mapping["level"]] == [0, 1, 2]
        assert [c.name for c in mapping["level"]] == ["LOW", "MED", "HIGH"]


# ---------------------------------------------------------------------------
# Enum class helpers
# ---------------------------------------------------------------------------


class TestToEnumClassName:
    """Tests for enum class name generation."""

    def test_simple_field(self) -> None:
        assert to_enum_class_name("status") == "Status"

    def test_multi_word_field(self) -> None:
        assert (
            to_enum_class_name("windlass_direction_control")
            == "WindlassDirectionControl"
        )

    def test_single_char_parts(self) -> None:
        assert to_enum_class_name("a_b") == "AB"


class TestToPydanticEnumMembers:
    """Tests for enum member generation."""

    def test_strips_prefix(self) -> None:
        constants = [
            Constant("DIRECTION_OFF", BasicType("uint8"), 0),
            Constant("DIRECTION_UP", BasicType("uint8"), 1),
        ]
        result = to_pydantic_enum_members(constants, "direction")
        assert result == [("OFF", 0), ("UP", 1)]

    def test_no_prefix_keeps_full_name(self) -> None:
        constants = [
            Constant("OK", BasicType("uint8"), 0),
            Constant("ERROR", BasicType("uint8"), 1),
        ]
        result = to_pydantic_enum_members(constants, "status")
        assert result == [("OK", 0), ("ERROR", 1)]

    def test_string_members(self) -> None:
        constants = [
            Constant("MODE_NONE", UnboundedString(), "none"),
            Constant("MODE_MAX", UnboundedString(), "max"),
        ]
        result = to_pydantic_enum_members(constants, "mode")
        assert result == [("NONE", "none"), ("MAX", "max")]


class TestToPydanticEnumBaseClass:
    """Tests for enum base class selection."""

    def test_integer_type(self) -> None:
        assert to_pydantic_enum_base_class(BasicType("uint8")) == "IntEnum"

    def test_string_type(self) -> None:
        assert to_pydantic_enum_base_class(UnboundedString()) == "str, Enum"


class TestToPydanticEnumDefault:
    """Tests for enum Field() expression generation."""

    def test_default_uses_natural_zero(self) -> None:
        constants = [
            Constant("OK", BasicType("uint8"), 0),
            Constant("ERROR", BasicType("uint8"), 1),
        ]
        result = to_pydantic_enum_default(constants, BasicType("uint8"), "status")
        assert result == "Field(default=Status.OK)"

    def test_default_uses_first_constant_when_no_natural(self) -> None:
        constants = [
            Constant("LOW", BasicType("uint8"), 10),
            Constant("HIGH", BasicType("uint8"), 20),
        ]
        result = to_pydantic_enum_default(constants, BasicType("uint8"), "level")
        assert result == "Field(default=Level.LOW)"

    def test_no_ge_le_constraints(self) -> None:
        constants = [
            Constant("OK", BasicType("uint8"), 0),
            Constant("ERROR", BasicType("uint8"), 1),
        ]
        result = to_pydantic_enum_default(constants, BasicType("uint8"), "status")
        assert "ge=" not in result
        assert "le=" not in result

    def test_expression_is_valid_python(self) -> None:
        constants = [
            Constant("OK", BasicType("uint8"), 0),
            Constant("ERROR", BasicType("uint8"), 1),
        ]
        expr = to_pydantic_enum_default(constants, BasicType("uint8"), "status")
        compile(expr, "<test>", "eval")

    def test_string_default_uses_first_constant(self) -> None:
        constants = [
            Constant("MODE_NONE", UnboundedString(), "none"),
            Constant("MODE_MAX", UnboundedString(), "max"),
        ]
        result = to_pydantic_enum_default(constants, UnboundedString(), "mode")
        assert result == "Field(default=Mode.NONE)"


# ---------------------------------------------------------------------------
# String constant support
# ---------------------------------------------------------------------------


class TestStringEnumMapping:
    """Tests for string constant enum mapping."""

    def test_string_constants_map_to_string_field(
        self, string_constant_msg: Message
    ) -> None:
        mapping = get_enum_field_mapping(string_constant_msg)
        assert "mode" in mapping
        assert len(mapping["mode"]) == 3


# ---------------------------------------------------------------------------
# Prefix matching helpers
# ---------------------------------------------------------------------------


class TestConstantMatchesField:
    """Tests for _constant_matches_field."""

    def test_exact_prefix_match(self) -> None:
        assert _constant_matches_field("DIRECTION_OFF", "direction")

    def test_multi_word_field(self) -> None:
        assert _constant_matches_field(
            "WINDLASS_DIRECTION_CONTROL_OFF", "windlass_direction_control"
        )

    def test_no_match(self) -> None:
        assert not _constant_matches_field("SPEED_TYPE_SINGLE", "direction")

    def test_partial_overlap_not_match(self) -> None:
        # "DIRECTION" doesn't start with "DIRECTION_CONTROL_"
        assert not _constant_matches_field("DIRECTION_OFF", "direction_control")

    def test_field_name_is_prefix_of_constant(self) -> None:
        assert _constant_matches_field("MODE_NONE", "mode")


class TestStripFieldPrefix:
    """Tests for _strip_field_prefix."""

    def test_strips_prefix(self) -> None:
        assert _strip_field_prefix("DIRECTION_OFF", "direction") == "OFF"

    def test_strips_multi_word_prefix(self) -> None:
        assert (
            _strip_field_prefix(
                "WINDLASS_DIRECTION_CONTROL_UP", "windlass_direction_control"
            )
            == "UP"
        )

    def test_no_prefix_returns_full_name(self) -> None:
        assert _strip_field_prefix("SOMETHING_ELSE", "direction") == "SOMETHING_ELSE"

    def test_multi_word_suffix(self) -> None:
        assert (
            _strip_field_prefix("SPEED_TYPE_DUAL_SPEED", "speed_type") == "DUAL_SPEED"
        )


# ---------------------------------------------------------------------------
# Prefix-based field mapping
# ---------------------------------------------------------------------------


class TestPrefixBasedMapping:
    """Tests for prefix-based constant-to-field mapping."""

    def test_prefix_matches_multiple_groups(
        self, prefix_constants_msg: Message
    ) -> None:
        mapping = get_enum_field_mapping(prefix_constants_msg)
        assert "direction" in mapping
        assert "speed_type" in mapping
        # sid has no matching constants
        assert "sid" not in mapping

    def test_prefix_match_values(self, prefix_constants_msg: Message) -> None:
        mapping = get_enum_field_mapping(prefix_constants_msg)
        assert [c.value for c in mapping["direction"]] == [0, 1, 2]
        assert [c.value for c in mapping["speed_type"]] == [0, 1]

    def test_prefix_match_names(self, prefix_constants_msg: Message) -> None:
        mapping = get_enum_field_mapping(prefix_constants_msg)
        assert [c.name for c in mapping["direction"]] == [
            "DIRECTION_OFF",
            "DIRECTION_DOWN",
            "DIRECTION_UP",
        ]

    def test_enum_members_use_short_names(self) -> None:
        constants = [
            Constant("DIRECTION_OFF", BasicType("uint8"), 0),
            Constant("DIRECTION_DOWN", BasicType("uint8"), 1),
            Constant("DIRECTION_UP", BasicType("uint8"), 2),
        ]
        result = to_pydantic_enum_members(constants, "direction")
        assert [name for name, _ in result] == ["OFF", "DOWN", "UP"]
