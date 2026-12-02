"""Integration tests verifying generated Pydantic code is valid and functional.

These tests construct the same data structures the EmPy templates use,
then assemble Python source code and exec() it to verify:
  - The generated code is syntactically valid
  - Pydantic models can be instantiated with defaults
  - JSON schemas can be generated
  - Field constraints are enforced
  - Subclassing with custom Field() works
"""

from __future__ import annotations

import textwrap
import warnings
from typing import Any, Dict, Set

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
    to_pydantic_default_with_constraints,
    to_pydantic_type,
)

# ---------------------------------------------------------------------------
# Helpers to build generated code strings
# ---------------------------------------------------------------------------


def build_model_source(
    class_name: str,
    fields: list[tuple[str, str, str]],
    constants: list[tuple[str, str, Any]] | None = None,
) -> str:
    """Build a Pydantic model class source string.

    Args:
        class_name: The model class name.
        fields: List of (field_name, type_annotation, default_expression).
        constants: List of (const_name, type_str, value).
    """
    lines = [
        "from __future__ import annotations",
        "import typing",
        "import math",
        "from pydantic import BaseModel, ConfigDict, Field, ValidationError",
        "",
        f"class {class_name}(BaseModel):",
        "    model_config = ConfigDict(arbitrary_types_allowed=True)",
    ]

    if constants:
        lines.append("")
        for name, type_str, value in constants:
            lines.append(f"    {name}: typing.ClassVar[{type_str}] = {value}")

    if fields:
        lines.append("")
        for name, type_ann, default in fields:
            lines.append(f"    {name}: {type_ann} = {default}")

    return "\n".join(lines)


def exec_model(source: str) -> Dict[str, Any]:
    """Execute generated source and return the resulting namespace."""
    ns: Dict[str, Any] = {}
    exec(source, ns)
    return ns


# ---------------------------------------------------------------------------
# Syntactic validity
# ---------------------------------------------------------------------------


class TestGeneratedSyntax:
    """Verify generated code is syntactically valid Python."""

    def test_simple_scalar_fields(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        types = [
            (BasicType("uint32"), "count"),
            (BasicType("double"), "value"),
            (UnboundedString(), "label"),
            (BasicType("boolean"), "active"),
        ]
        fields = []
        for type_obj, field_name in types:
            type_ann = to_pydantic_type(current_ns, defined_classes, type_obj)
            default = to_pydantic_default_with_constraints(
                current_ns, defined_classes, type_obj
            )
            fields.append((field_name, type_ann, default))

        source = build_model_source("SimpleMsg", fields)
        # Should not raise SyntaxError
        compile(source, "<test>", "exec")

    def test_array_fields(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        arr = Array(BasicType("double"), 3)
        type_ann = to_pydantic_type(current_ns, defined_classes, arr)
        default = to_pydantic_default_with_constraints(current_ns, defined_classes, arr)
        source = build_model_source("ArrayMsg", [("data", type_ann, default)])
        compile(source, "<test>", "exec")

    def test_bounded_sequence_fields(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        seq = BoundedSequence(BasicType("uint8"), 256)
        type_ann = to_pydantic_type(current_ns, defined_classes, seq)
        default = to_pydantic_default_with_constraints(current_ns, defined_classes, seq)
        source = build_model_source("BoundedMsg", [("data", type_ann, default)])
        compile(source, "<test>", "exec")

    def test_constants(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        source = build_model_source(
            "StatusMsg",
            [("status", "int", "Field(default=0, ge=0, le=255)")],
            constants=[("OK", "int", 0), ("ERROR", "int", 1)],
        )
        compile(source, "<test>", "exec")


# ---------------------------------------------------------------------------
# Runtime model behavior
# ---------------------------------------------------------------------------


class TestGeneratedModelRuntime:
    """Execute generated code and test Pydantic model behavior."""

    def test_instantiate_with_defaults(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        types = [
            (BasicType("uint32"), "count"),
            (BasicType("double"), "value"),
            (UnboundedString(), "label"),
            (BasicType("boolean"), "active"),
        ]
        fields = []
        for type_obj, field_name in types:
            type_ann = to_pydantic_type(current_ns, defined_classes, type_obj)
            default = to_pydantic_default_with_constraints(
                current_ns, defined_classes, type_obj
            )
            fields.append((field_name, type_ann, default))

        source = build_model_source("SimpleMsg", fields)
        ns = exec_model(source)
        model_cls = ns["SimpleMsg"]

        instance = model_cls()
        assert instance.count == 0
        assert instance.value == 0.0
        assert instance.label == ""
        assert instance.active is False

    def test_instantiate_with_values(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        bt_int = BasicType("uint32")
        bt_str = UnboundedString()
        fields = [
            (
                "count",
                to_pydantic_type(current_ns, defined_classes, bt_int),
                to_pydantic_default_with_constraints(
                    current_ns, defined_classes, bt_int
                ),
            ),
            (
                "name",
                to_pydantic_type(current_ns, defined_classes, bt_str),
                to_pydantic_default_with_constraints(
                    current_ns, defined_classes, bt_str
                ),
            ),
        ]
        source = build_model_source("MyMsg", fields)
        ns = exec_model(source)
        instance = ns["MyMsg"](count=42, name="test")
        assert instance.count == 42
        assert instance.name == "test"

    def test_list_field_defaults_to_empty(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        seq = UnboundedSequence(BasicType("int32"))
        type_ann = to_pydantic_type(current_ns, defined_classes, seq)
        default = to_pydantic_default_with_constraints(current_ns, defined_classes, seq)
        source = build_model_source("ListMsg", [("values", type_ann, default)])
        ns = exec_model(source)
        instance = ns["ListMsg"]()
        assert instance.values == []

    def test_list_field_with_values(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        seq = UnboundedSequence(BasicType("double"))
        type_ann = to_pydantic_type(current_ns, defined_classes, seq)
        default = to_pydantic_default_with_constraints(current_ns, defined_classes, seq)
        source = build_model_source("ListMsg", [("data", type_ann, default)])
        ns = exec_model(source)
        instance = ns["ListMsg"](data=[1.0, 2.0, 3.0])
        assert instance.data == [1.0, 2.0, 3.0]


# ---------------------------------------------------------------------------
# JSON schema generation
# ---------------------------------------------------------------------------


class TestGeneratedJsonSchema:
    """Verify generated models produce valid JSON schemas."""

    def test_basic_schema(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        bt = BasicType("uint32")
        type_ann = to_pydantic_type(current_ns, defined_classes, bt)
        default = to_pydantic_default_with_constraints(current_ns, defined_classes, bt)
        source = build_model_source("MyMsg", [("value", type_ann, default)])
        ns = exec_model(source)
        schema = ns["MyMsg"].model_json_schema()

        assert "properties" in schema
        assert "value" in schema["properties"]
        prop = schema["properties"]["value"]
        assert prop["type"] == "integer"

    def test_uint8_constraints_in_schema(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        bt = BasicType("uint8")
        type_ann = to_pydantic_type(current_ns, defined_classes, bt)
        default = to_pydantic_default_with_constraints(current_ns, defined_classes, bt)
        source = build_model_source("ConstrainedMsg", [("status", type_ann, default)])
        ns = exec_model(source)
        schema = ns["ConstrainedMsg"].model_json_schema()
        prop = schema["properties"]["status"]
        assert prop["minimum"] == 0
        assert prop["maximum"] == 255

    def test_int16_constraints_in_schema(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        bt = BasicType("int16")
        type_ann = to_pydantic_type(current_ns, defined_classes, bt)
        default = to_pydantic_default_with_constraints(current_ns, defined_classes, bt)
        source = build_model_source("Msg", [("val", type_ann, default)])
        ns = exec_model(source)
        schema = ns["Msg"].model_json_schema()
        prop = schema["properties"]["val"]
        assert prop["minimum"] == -32768
        assert prop["maximum"] == 32767

    def test_list_schema(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        seq = UnboundedSequence(BasicType("double"))
        type_ann = to_pydantic_type(current_ns, defined_classes, seq)
        default = to_pydantic_default_with_constraints(current_ns, defined_classes, seq)
        source = build_model_source("ListMsg", [("data", type_ann, default)])
        ns = exec_model(source)
        schema = ns["ListMsg"].model_json_schema()
        prop = schema["properties"]["data"]
        assert prop["type"] == "array"

    def test_bounded_sequence_max_items_in_schema(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        seq = BoundedSequence(BasicType("uint8"), 100)
        type_ann = to_pydantic_type(current_ns, defined_classes, seq)
        default = to_pydantic_default_with_constraints(current_ns, defined_classes, seq)
        source = build_model_source("BMsg", [("data", type_ann, default)])
        ns = exec_model(source)
        schema = ns["BMsg"].model_json_schema()
        prop = schema["properties"]["data"]
        assert prop.get("maxItems") == 100

    def test_array_fixed_size_in_schema(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        arr = Array(BasicType("double"), 3)
        type_ann = to_pydantic_type(current_ns, defined_classes, arr)
        default = to_pydantic_default_with_constraints(current_ns, defined_classes, arr)
        source = build_model_source("ArrMsg", [("pos", type_ann, default)])
        ns = exec_model(source)
        schema = ns["ArrMsg"].model_json_schema()
        prop = schema["properties"]["pos"]
        assert prop.get("minItems") == 3
        assert prop.get("maxItems") == 3

    def test_constants_not_in_schema(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        source = build_model_source(
            "StatusMsg",
            [("status", "int", "Field(default=0, ge=0, le=255)")],
            constants=[("OK", "int", 0), ("ERROR", "int", 1)],
        )
        ns = exec_model(source)
        schema = ns["StatusMsg"].model_json_schema()
        # ClassVar fields should NOT appear in the schema
        assert "OK" not in schema.get("properties", {})
        assert "ERROR" not in schema.get("properties", {})


# ---------------------------------------------------------------------------
# Constraint enforcement
# ---------------------------------------------------------------------------


class TestConstraintEnforcement:
    """Verify that generated constraints actually reject invalid values."""

    def test_uint8_rejects_negative(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        bt = BasicType("uint8")
        type_ann = to_pydantic_type(current_ns, defined_classes, bt)
        default = to_pydantic_default_with_constraints(current_ns, defined_classes, bt)
        source = build_model_source("Msg", [("val", type_ann, default)])
        ns = exec_model(source)
        with pytest.raises(ns["ValidationError"]):
            ns["Msg"](val=-1)

    def test_uint8_rejects_too_large(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        bt = BasicType("uint8")
        type_ann = to_pydantic_type(current_ns, defined_classes, bt)
        default = to_pydantic_default_with_constraints(current_ns, defined_classes, bt)
        source = build_model_source("Msg", [("val", type_ann, default)])
        ns = exec_model(source)
        with pytest.raises(ns["ValidationError"]):
            ns["Msg"](val=256)

    def test_uint8_accepts_valid(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        bt = BasicType("uint8")
        type_ann = to_pydantic_type(current_ns, defined_classes, bt)
        default = to_pydantic_default_with_constraints(current_ns, defined_classes, bt)
        source = build_model_source("Msg", [("val", type_ann, default)])
        ns = exec_model(source)
        instance = ns["Msg"](val=200)
        assert instance.val == 200

    def test_int16_rejects_out_of_range(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        bt = BasicType("int16")
        type_ann = to_pydantic_type(current_ns, defined_classes, bt)
        default = to_pydantic_default_with_constraints(current_ns, defined_classes, bt)
        source = build_model_source("Msg", [("val", type_ann, default)])
        ns = exec_model(source)
        with pytest.raises(ns["ValidationError"]):
            ns["Msg"](val=40000)

    def test_bounded_sequence_rejects_too_many(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        seq = BoundedSequence(BasicType("uint8"), 3)
        type_ann = to_pydantic_type(current_ns, defined_classes, seq)
        default = to_pydantic_default_with_constraints(current_ns, defined_classes, seq)
        source = build_model_source("Msg", [("data", type_ann, default)])
        ns = exec_model(source)
        with pytest.raises(ns["ValidationError"]):
            ns["Msg"](data=[1, 2, 3, 4])

    def test_array_rejects_wrong_size(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        arr = Array(BasicType("double"), 3)
        type_ann = to_pydantic_type(current_ns, defined_classes, arr)
        default = to_pydantic_default_with_constraints(current_ns, defined_classes, arr)
        source = build_model_source("Msg", [("pos", type_ann, default)])
        ns = exec_model(source)
        with pytest.raises(ns["ValidationError"]):
            ns["Msg"](pos=[1.0, 2.0])  # too few


# ---------------------------------------------------------------------------
# Subclassing with custom Field() constraints
# ---------------------------------------------------------------------------


class TestSubclassingWithConstraints:
    """The primary user use-case: subclass generated models to add constraints."""

    def test_subclass_adds_field_constraints(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        """User subclasses generated model to add roll/pitch/yaw constraints."""
        bt = BasicType("double")
        type_ann = to_pydantic_type(current_ns, defined_classes, bt)
        default = to_pydantic_default_with_constraints(current_ns, defined_classes, bt)

        base_source = build_model_source(
            "Attitude",
            [
                ("roll", type_ann, default),
                ("pitch", type_ann, default),
                ("yaw", type_ann, default),
            ],
        )

        full_source = base_source + textwrap.dedent("""

        class StrictAttitude(Attitude):
            roll: float = Field(
                default=0.0,
                ge=-math.pi,
                le=math.pi,
                description="Roll angle",
                json_schema_extra={"units": "radians"},
            )
            pitch: float = Field(
                default=0.0,
                ge=-math.pi / 2,
                le=math.pi / 2,
                description="Pitch angle",
            )
        """)

        ns = exec_model(full_source)

        # Base model has no constraints on float64
        base = ns["Attitude"](roll=100.0)
        assert base.roll == 100.0

        # Subclass enforces constraints
        strict = ns["StrictAttitude"](roll=1.0, pitch=0.5)
        assert strict.roll == 1.0

        with pytest.raises(ns["ValidationError"]):
            ns["StrictAttitude"](roll=10.0)  # exceeds pi

    def test_subclass_json_schema_includes_constraints(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        bt = BasicType("double")
        type_ann = to_pydantic_type(current_ns, defined_classes, bt)
        default = to_pydantic_default_with_constraints(current_ns, defined_classes, bt)

        source = build_model_source(
            "Attitude",
            [("roll", type_ann, default), ("pitch", type_ann, default)],
        ) + textwrap.dedent("""

        class StrictAttitude(Attitude):
            roll: float = Field(
                default=0.0,
                ge=-math.pi,
                le=math.pi,
                description="Roll angle",
                json_schema_extra={"units": "radians"},
            )
        """)

        ns = exec_model(source)
        schema = ns["StrictAttitude"].model_json_schema()
        roll_prop = schema["properties"]["roll"]
        assert "description" in roll_prop
        assert roll_prop["description"] == "Roll angle"
        assert "units" in roll_prop
        assert roll_prop["units"] == "radians"

    def test_subclass_inherits_non_overridden_fields(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        bt_str = UnboundedString()
        bt_int = BasicType("uint8")

        source = build_model_source(
            "Base",
            [
                (
                    "name",
                    to_pydantic_type(current_ns, defined_classes, bt_str),
                    to_pydantic_default_with_constraints(
                        current_ns, defined_classes, bt_str
                    ),
                ),
                (
                    "priority",
                    to_pydantic_type(current_ns, defined_classes, bt_int),
                    to_pydantic_default_with_constraints(
                        current_ns, defined_classes, bt_int
                    ),
                ),
            ],
        ) + textwrap.dedent("""

        class Extended(Base):
            name: str = Field(default='', min_length=1, description="Must not be empty")
        """)

        ns = exec_model(source)
        # priority constraints should still work from the base
        schema = ns["Extended"].model_json_schema()
        assert "name" in schema["properties"]
        assert "priority" in schema["properties"]
        # priority should retain uint8 constraints
        priority_prop = schema["properties"]["priority"]
        assert priority_prop.get("minimum") == 0
        assert priority_prop.get("maximum") == 255


# ---------------------------------------------------------------------------
# Serialization round-trip
# ---------------------------------------------------------------------------


class TestSerializationRoundTrip:
    """Verify model_dump / model_validate round-trips."""

    def test_json_round_trip(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        types = [
            (BasicType("uint32"), "count"),
            (BasicType("double"), "value"),
            (UnboundedString(), "label"),
        ]
        fields = []
        for type_obj, name in types:
            fields.append(
                (
                    name,
                    to_pydantic_type(current_ns, defined_classes, type_obj),
                    to_pydantic_default_with_constraints(
                        current_ns, defined_classes, type_obj
                    ),
                )
            )

        source = build_model_source("Msg", fields)
        ns = exec_model(source)
        original = ns["Msg"](count=10, value=3.14, label="hello")
        data = original.model_dump()
        restored = ns["Msg"].model_validate(data)
        assert restored.count == original.count
        assert restored.value == original.value
        assert restored.label == original.label

    def test_json_string_round_trip(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        bt = BasicType("uint32")
        source = build_model_source(
            "Msg",
            [
                (
                    "val",
                    to_pydantic_type(current_ns, defined_classes, bt),
                    to_pydantic_default_with_constraints(
                        current_ns, defined_classes, bt
                    ),
                )
            ],
        )
        ns = exec_model(source)
        original = ns["Msg"](val=42)
        json_str = original.model_dump_json()
        restored = ns["Msg"].model_validate_json(json_str)
        assert restored.val == 42


# ---------------------------------------------------------------------------
# Enum (Literal + enumNames) integration tests
# ---------------------------------------------------------------------------


class TestGeneratedEnumSchema:
    """Verify IntEnum fields produce correct JSON schemas with enumNames."""

    _ENUM_SOURCE = textwrap.dedent("""\
        from __future__ import annotations
        import typing
        from enum import IntEnum, Enum
        from pydantic import BaseModel, ConfigDict, Field, ValidationError

        class Status(IntEnum):
            OK = 0
            ERROR = 1

            @classmethod
            def __get_pydantic_json_schema__(cls, source, handler):
                schema = handler(source)
                schema["enumNames"] = [e.name for e in cls]
                return schema

        class StatusMsg(BaseModel):
            model_config = ConfigDict(arbitrary_types_allowed=True)

            Status: typing.ClassVar[typing.Type[Status]] = Status

            OK: typing.ClassVar[int] = 0
            ERROR: typing.ClassVar[int] = 1

            status: Status = Field(default=Status.OK)
    """)

    def _build_enum_ns(self) -> Dict[str, Any]:
        ns = exec_model(self._ENUM_SOURCE)
        ns["StatusMsg"].model_rebuild(_types_namespace=ns)
        return ns

    def test_schema_has_enum_and_enum_names(self) -> None:
        ns = self._build_enum_ns()
        schema = ns["StatusMsg"].model_json_schema()
        enum_def = schema["$defs"]["Status"]
        assert enum_def["enum"] == [0, 1]
        assert enum_def["enumNames"] == ["OK", "ERROR"]

    def test_rejects_invalid_value(self) -> None:
        ns = self._build_enum_ns()
        with pytest.raises(ns["ValidationError"]):
            ns["StatusMsg"](status=2)

    def test_accepts_valid_values(self) -> None:
        ns = self._build_enum_ns()
        assert ns["StatusMsg"](status=0).status == 0
        assert ns["StatusMsg"](status=1).status == 1

    def test_classvar_constants_accessible(self) -> None:
        ns = self._build_enum_ns()
        assert ns["StatusMsg"].OK == 0
        assert ns["StatusMsg"].ERROR == 1

    def test_classvar_constants_not_in_schema(self) -> None:
        ns = self._build_enum_ns()
        schema = ns["StatusMsg"].model_json_schema()
        assert "OK" not in schema.get("properties", {})
        assert "ERROR" not in schema.get("properties", {})

    def test_default_is_the_enum_member(self) -> None:
        ns = self._build_enum_ns()
        assert ns["StatusMsg"]().status is ns["Status"].OK

    def test_default_serializes_without_warnings(self) -> None:
        ns = self._build_enum_ns()
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            assert ns["StatusMsg"]().model_dump_json() == '{"status":0}'

    def test_enum_attribute_beside_a_field_named_type(self) -> None:
        # A field named `type` hides the builtin in the class body
        ns = exec_model(
            textwrap.dedent("""\
                from __future__ import annotations
                import typing
                from enum import IntEnum
                from pydantic import BaseModel, Field

                class Type(IntEnum):
                    UNKNOWN = 0

                class ValueMsg(BaseModel):
                    Type: typing.ClassVar[typing.Type[Type]] = Type

                    type: Type = Field(default=Type.UNKNOWN)
            """)
        )
        ns["ValueMsg"].model_rebuild(_types_namespace=ns)
        assert ns["ValueMsg"]().type is ns["Type"].UNKNOWN
        assert ns["ValueMsg"].Type is ns["Type"]

    def test_enum_is_reachable_from_the_model_and_not_a_field(self) -> None:
        ns = self._build_enum_ns()
        assert ns["StatusMsg"].Status is ns["Status"]
        assert list(ns["StatusMsg"].model_fields) == ["status"]

    def test_serialization_round_trip(self) -> None:
        ns = self._build_enum_ns()
        original = ns["StatusMsg"](status=1)
        data = original.model_dump()
        restored = ns["StatusMsg"].model_validate(data)
        assert restored.status == 1

    def test_json_string_round_trip(self) -> None:
        ns = self._build_enum_ns()
        original = ns["StatusMsg"](status=1)
        json_str = original.model_dump_json()
        restored = ns["StatusMsg"].model_validate_json(json_str)
        assert restored.status == 1


class TestGeneratedStringEnumSchema:
    """Verify str Enum fields work correctly."""

    _STRING_ENUM_SOURCE = textwrap.dedent("""\
        from __future__ import annotations
        import typing
        from enum import IntEnum, Enum
        from pydantic import BaseModel, ConfigDict, Field, ValidationError

        class Mode(str, Enum):
            MANEUVER = 'maneuver'
            MAX = 'max'
            NONE = 'none'

            @classmethod
            def __get_pydantic_json_schema__(cls, source, handler):
                schema = handler(source)
                schema["enumNames"] = [e.name for e in cls]
                return schema

        class ModeMsg(BaseModel):
            model_config = ConfigDict(arbitrary_types_allowed=True)

            Mode: typing.ClassVar[typing.Type[Mode]] = Mode

            MODE_NONE: typing.ClassVar[str] = 'none'
            MODE_MANEUVER: typing.ClassVar[str] = 'maneuver'
            MODE_MAX: typing.ClassVar[str] = 'max'

            mode: Mode = Field(default=Mode.MANEUVER)
    """)

    def _build_string_enum_ns(self) -> Dict[str, Any]:
        ns = exec_model(self._STRING_ENUM_SOURCE)
        ns["ModeMsg"].model_rebuild(_types_namespace=ns)
        return ns

    def test_schema_has_string_enum_and_names(self) -> None:
        ns = self._build_string_enum_ns()
        schema = ns["ModeMsg"].model_json_schema()
        enum_def = schema["$defs"]["Mode"]
        assert enum_def["enum"] == ["maneuver", "max", "none"]
        assert enum_def["enumNames"] == ["MANEUVER", "MAX", "NONE"]

    def test_rejects_invalid_string(self) -> None:
        ns = self._build_string_enum_ns()
        with pytest.raises(ns["ValidationError"]):
            ns["ModeMsg"](mode="invalid")

    def test_accepts_valid_strings(self) -> None:
        ns = self._build_string_enum_ns()
        assert ns["ModeMsg"](mode="none").mode == "none"
        assert ns["ModeMsg"](mode="maneuver").mode == "maneuver"
        assert ns["ModeMsg"](mode="max").mode == "max"

    def test_serialization_round_trip(self) -> None:
        ns = self._build_string_enum_ns()
        original = ns["ModeMsg"](mode="none")
        data = original.model_dump()
        restored = ns["ModeMsg"].model_validate(data)
        assert restored.mode == "none"
