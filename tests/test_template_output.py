"""End-to-end snapshot tests for generated code output.

Simulates the _msg.py.em template logic in Python and asserts the
generated class body matches expected strings exactly.
"""

from __future__ import annotations

import textwrap
from typing import Set

from rosidl_parser.definition import (
    EMPTY_STRUCTURE_REQUIRED_MEMBER_NAME,
    Message,
)

from rosidl_generator_pydantic import (
    get_enum_field_mapping,
    get_numpy_dtype,
    get_pydantic_ref,
    get_ros_msg_ref,
    is_namespaced_type,
    is_nested_namespaced_sequence,
    needs_list_conversion,
    needs_numpy_conversion,
    to_enum_class_name,
    to_pydantic_default_with_constraints,
    to_pydantic_enum_base_class,
    to_pydantic_enum_default,
    to_pydantic_enum_members,
    to_pydantic_type,
)

# ---------------------------------------------------------------------------
# Helper: simulate _msg.py.em template output
# ---------------------------------------------------------------------------


def render_msg_class(message: Message, defined_classes: Set[str]) -> str:
    """Reproduce the _msg.py.em template output for a Message.

    Returns only the class body (no imports block), matching exactly
    what the template would emit.
    """
    current_namespace = message.structure.namespaced_type
    msg_name = message.structure.namespaced_type.name
    ros_msg_ref = get_ros_msg_ref(current_namespace)
    enum_field_map = get_enum_field_mapping(message)

    # Build enum class definitions
    enum_classes = []
    for field_name, constants in enum_field_map.items():
        member_type = None
        for m in message.structure.members:
            if m.name == field_name:
                member_type = m.type
                break
        if member_type is None:
            continue
        class_name = to_enum_class_name(field_name)
        base_class = to_pydantic_enum_base_class(member_type)
        members_list = to_pydantic_enum_members(constants, field_name)
        enum_classes.append((class_name, base_class, members_list))

    members = []
    for member in message.structure.members:
        if (
            len(message.structure.members) == 1
            and member.name == EMPTY_STRUCTURE_REQUIRED_MEMBER_NAME
        ):
            continue

        if member.name in enum_field_map:
            pydantic_type = to_enum_class_name(member.name)
            default_expr = to_pydantic_enum_default(
                enum_field_map[member.name], member.type, member.name
            )
        else:
            pydantic_type = to_pydantic_type(
                current_namespace, defined_classes, member.type
            )
            default_expr = to_pydantic_default_with_constraints(
                current_namespace, defined_classes, member.type
            )

        members.append((member.name, member.type, pydantic_type, default_expr))

    # Build output
    lines = []

    # Enum classes before the BaseModel
    for class_name, base_class, members_list in enum_classes:
        lines.append(f"class {class_name}({base_class}):")
        for member_name, member_value in members_list:
            lines.append(f"    {member_name} = {repr(member_value)}")
        lines.append("")

    lines.append(f"class {msg_name}(BaseModel):")
    lines.append("    model_config = ConfigDict(arbitrary_types_allowed=True)")

    # Enum classes as class attributes, so they are reachable from the model
    if enum_classes:
        lines.append("")
        for class_name, _, _ in enum_classes:
            lines.append(
                f"    {class_name}: typing.ClassVar[typing.Type[{class_name}]] = {class_name}"
            )

    # Constants
    if hasattr(message, "constants") and message.constants:
        lines.append("")
        for constant in message.constants:
            const_type = to_pydantic_type(
                current_namespace, defined_classes, constant.type
            )
            lines.append(
                f"    {constant.name}: typing.ClassVar[{const_type}] = {repr(constant.value)}"
            )

    # Fields
    if members:
        lines.append("")
        for name, type_, pydantic_type, default_expr in members:
            lines.append(f"    {name}: {pydantic_type} = {default_expr}")

    # to_msg()
    lines.append("")
    lines.append(f"    def to_msg(self) -> {ros_msg_ref}:")
    lines.append(f"        msg = {ros_msg_ref}()")
    for name, type_, pydantic_type, default_expr in members:
        if is_namespaced_type(type_):
            lines.append(f"        msg.{name} = self.{name}.to_msg()")
        elif is_nested_namespaced_sequence(type_):
            lines.append(
                f"        msg.{name} = [item.to_msg() for item in self.{name}]"
            )
        elif needs_numpy_conversion(type_):
            dtype = get_numpy_dtype(type_)
            lines.append(
                f"        msg.{name} = numpy.array(self.{name}, dtype={dtype})"
            )
        else:
            lines.append(f"        msg.{name} = self.{name}")
    lines.append("        return msg")

    # from_msg()
    lines.append("")
    lines.append("    @classmethod")
    lines.append(f"    def from_msg(cls, msg: {ros_msg_ref}) -> {msg_name}:")
    lines.append("        return cls(")
    for name, type_, pydantic_type, default_expr in members:
        if is_namespaced_type(type_):
            pydantic_ref = get_pydantic_ref(type_, current_namespace, defined_classes)
            lines.append(f"            {name}={pydantic_ref}.from_msg(msg.{name}),")
        elif is_nested_namespaced_sequence(type_):
            pydantic_ref = get_pydantic_ref(
                type_.value_type, current_namespace, defined_classes
            )
            lines.append(
                f"            {name}=[{pydantic_ref}.from_msg(item) for item in msg.{name}],"
            )
        elif needs_list_conversion(type_):
            lines.append(f"            {name}=list(msg.{name}),")
        else:
            lines.append(f"            {name}=msg.{name},")
    lines.append("        )")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Snapshot tests
# ---------------------------------------------------------------------------


class TestSimpleMsgOutput:
    def test_simple_msg(self, simple_msg: Message) -> None:
        output = render_msg_class(simple_msg, {"SimpleMsg"})
        expected = textwrap.dedent("""\
            class SimpleMsg(BaseModel):
                model_config = ConfigDict(arbitrary_types_allowed=True)

                count: int = Field(default=0, ge=0, le=4294967295)
                value: float = 0.0
                label: str = ''
                active: bool = False

                def to_msg(self) -> my_pkg.msg.SimpleMsg:
                    msg = my_pkg.msg.SimpleMsg()
                    msg.count = self.count
                    msg.value = self.value
                    msg.label = self.label
                    msg.active = self.active
                    return msg

                @classmethod
                def from_msg(cls, msg: my_pkg.msg.SimpleMsg) -> SimpleMsg:
                    return cls(
                        count=msg.count,
                        value=msg.value,
                        label=msg.label,
                        active=msg.active,
                    )""")
        assert output == expected


class TestConstantMsgOutput:
    def test_constant_msg_has_enum_class(self, constant_msg: Message) -> None:
        output = render_msg_class(constant_msg, {"StatusMsg"})
        expected = textwrap.dedent("""\
            class Status(IntEnum):
                OK = 0
                ERROR = 1

            class StatusMsg(BaseModel):
                model_config = ConfigDict(arbitrary_types_allowed=True)

                Status: typing.ClassVar[typing.Type[Status]] = Status

                OK: typing.ClassVar[int] = 0
                ERROR: typing.ClassVar[int] = 1

                status: Status = Field(default=Status.OK)

                def to_msg(self) -> my_pkg.msg.StatusMsg:
                    msg = my_pkg.msg.StatusMsg()
                    msg.status = self.status
                    return msg

                @classmethod
                def from_msg(cls, msg: my_pkg.msg.StatusMsg) -> StatusMsg:
                    return cls(
                        status=msg.status,
                    )""")
        assert output == expected

    def test_ambiguous_constants_fall_back_to_plain_int(
        self, ambiguous_constants_msg: Message
    ) -> None:
        output = render_msg_class(ambiguous_constants_msg, {"AmbiguousMsg"})
        # Both fields should be plain int with ge/le, NOT Literal
        assert "typing.Literal" not in output
        assert "enumNames" not in output
        assert "status: int = Field(default=0, ge=0, le=255)" in output
        assert "priority: int = Field(default=0, ge=0, le=255)" in output
        # Constants still rendered as ClassVar
        assert "OK: typing.ClassVar[int] = 0" in output
        assert "ERROR: typing.ClassVar[int] = 1" in output

    def test_no_matching_field_keeps_classvar_only(
        self, no_matching_field_msg: Message
    ) -> None:
        output = render_msg_class(no_matching_field_msg, {"NoMatchMsg"})
        assert "typing.Literal" not in output
        assert "enumNames" not in output
        assert "OK: typing.ClassVar[int] = 0" in output
        assert "label: str = ''" in output

    def test_multi_group_constants(self, multi_group_constants_msg: Message) -> None:
        output = render_msg_class(multi_group_constants_msg, {"MultiGroupMsg"})
        expected = textwrap.dedent("""\
            class Status(IntEnum):
                OK = 0
                ERROR = 1

            class Mode(IntEnum):
                MANUAL = 0
                AUTO = 1

            class MultiGroupMsg(BaseModel):
                model_config = ConfigDict(arbitrary_types_allowed=True)

                Status: typing.ClassVar[typing.Type[Status]] = Status
                Mode: typing.ClassVar[typing.Type[Mode]] = Mode

                OK: typing.ClassVar[int] = 0
                ERROR: typing.ClassVar[int] = 1
                MANUAL: typing.ClassVar[int] = 0
                AUTO: typing.ClassVar[int] = 1

                status: Status = Field(default=Status.OK)
                mode: Mode = Field(default=Mode.MANUAL)

                def to_msg(self) -> my_pkg.msg.MultiGroupMsg:
                    msg = my_pkg.msg.MultiGroupMsg()
                    msg.status = self.status
                    msg.mode = self.mode
                    return msg

                @classmethod
                def from_msg(cls, msg: my_pkg.msg.MultiGroupMsg) -> MultiGroupMsg:
                    return cls(
                        status=msg.status,
                        mode=msg.mode,
                    )""")
        assert output == expected


class TestStringConstantMsgOutput:
    def test_string_constant_msg(self, string_constant_msg: Message) -> None:
        output = render_msg_class(string_constant_msg, {"ModeMsg"})
        expected = textwrap.dedent("""\
            class Mode(str, Enum):
                MANEUVER = 'maneuver'
                MAX = 'max'
                NONE = 'none'

            class ModeMsg(BaseModel):
                model_config = ConfigDict(arbitrary_types_allowed=True)

                Mode: typing.ClassVar[typing.Type[Mode]] = Mode

                MODE_NONE: typing.ClassVar[str] = 'none'
                MODE_MANEUVER: typing.ClassVar[str] = 'maneuver'
                MODE_MAX: typing.ClassVar[str] = 'max'

                mode: Mode = Field(default=Mode.MANEUVER)

                def to_msg(self) -> my_pkg.msg.ModeMsg:
                    msg = my_pkg.msg.ModeMsg()
                    msg.mode = self.mode
                    return msg

                @classmethod
                def from_msg(cls, msg: my_pkg.msg.ModeMsg) -> ModeMsg:
                    return cls(
                        mode=msg.mode,
                    )""")
        assert output == expected


class TestNestedMsgOutput:
    def test_nested_msg(self, nested_msg: Message) -> None:
        output = render_msg_class(nested_msg, {"NestedMsg"})
        expected = textwrap.dedent("""\
            class NestedMsg(BaseModel):
                model_config = ConfigDict(arbitrary_types_allowed=True)

                header: Header = Field(default_factory=Header)
                data: float = 0.0

                def to_msg(self) -> my_pkg.msg.NestedMsg:
                    msg = my_pkg.msg.NestedMsg()
                    msg.header = self.header.to_msg()
                    msg.data = self.data
                    return msg

                @classmethod
                def from_msg(cls, msg: my_pkg.msg.NestedMsg) -> NestedMsg:
                    return cls(
                        header=Header.from_msg(msg.header),
                        data=msg.data,
                    )""")
        assert output == expected


class TestArrayMsgOutput:
    def test_array_msg(self, array_msg: Message) -> None:
        output = render_msg_class(array_msg, {"ArrayMsg"})
        expected = textwrap.dedent("""\
            class ArrayMsg(BaseModel):
                model_config = ConfigDict(arbitrary_types_allowed=True)

                position: list[float] = Field(default_factory=list, min_length=3, max_length=3)
                values: list[int] = Field(default_factory=list)
                data: list[int] = Field(default_factory=list, max_length=256)
                points: list[Point] = Field(default_factory=list)

                def to_msg(self) -> my_pkg.msg.ArrayMsg:
                    msg = my_pkg.msg.ArrayMsg()
                    msg.position = numpy.array(self.position, dtype=numpy.float64)
                    msg.values = self.values
                    msg.data = self.data
                    msg.points = [item.to_msg() for item in self.points]
                    return msg

                @classmethod
                def from_msg(cls, msg: my_pkg.msg.ArrayMsg) -> ArrayMsg:
                    return cls(
                        position=list(msg.position),
                        values=list(msg.values),
                        data=list(msg.data),
                        points=[Point.from_msg(item) for item in msg.points],
                    )""")
        assert output == expected


class TestEmptyMsgOutput:
    def test_empty_msg(self, empty_msg: Message) -> None:
        output = render_msg_class(empty_msg, {"EmptyMsg"})
        expected = textwrap.dedent("""\
            class EmptyMsg(BaseModel):
                model_config = ConfigDict(arbitrary_types_allowed=True)

                def to_msg(self) -> my_pkg.msg.EmptyMsg:
                    msg = my_pkg.msg.EmptyMsg()
                    return msg

                @classmethod
                def from_msg(cls, msg: my_pkg.msg.EmptyMsg) -> EmptyMsg:
                    return cls(
                    )""")
        assert output == expected
