@# Included from rosidl_generator_pydantic/resource/_idl.py.em
@#>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>
@{
import builtins
import inspect

from rosidl_parser.definition import (
    EMPTY_STRUCTURE_REQUIRED_MEMBER_NAME,
    BasicType,
    NamespacedType,
    Array,
    AbstractSequence,
)

from rosidl_generator_pydantic import (
    to_pydantic_type,
    to_pydantic_default_with_constraints,
    to_pydantic_enum_default,
    to_pydantic_enum_members,
    to_pydantic_enum_base_class,
    to_enum_class_name,
    get_basic_python_type,
    get_enum_field_mapping,
    is_namespaced_type,
    is_nested_namespaced_sequence,
    needs_numpy_conversion,
    needs_list_conversion,
    get_numpy_dtype,
    get_ros_msg_ref,
    get_pydantic_ref,
    has_numpy_fields,
)

builtin_items = set(dict(inspect.getmembers(builtins)).keys())
current_namespace = message.structure.namespaced_type
msg_name = message.structure.namespaced_type.name
ros_msg_ref = get_ros_msg_ref(current_namespace)

enum_field_map = get_enum_field_mapping(message)

# Build enum class definitions for fields that have matching constants
enum_classes = []
for field_name, constants in enum_field_map.items():
    # Find the member to get its type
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
    if len(message.structure.members) == 1 and member.name == EMPTY_STRUCTURE_REQUIRED_MEMBER_NAME:
        continue

    noqa_string = ''
    if member.name in builtin_items:
        noqa_string = '  # noqa: A003'

    if member.name in enum_field_map:
        pydantic_type = to_enum_class_name(member.name)
        default_expr = to_pydantic_enum_default(enum_field_map[member.name], member.type, member.name)
    else:
        pydantic_type = to_pydantic_type(current_namespace, defined_classes, member.type)
        default_expr = to_pydantic_default_with_constraints(current_namespace, defined_classes, member.type)

    members.append((member.name, member.type, pydantic_type, default_expr, noqa_string))

_needs_numpy = has_numpy_fields(message)
}@
@#>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>
@{
if generate_imports:
    from rosidl_generator_pydantic import append_import_statements_msg

    TEMPLATE(
        '_imports.py.em',
        component=message, defined_classes=defined_classes, generator=append_import_statements_msg)
}@
@#>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>
@# Also need to import the ROS message for this package (for to_msg/from_msg)
@{
# Determine the ROS message import for the current package
_ros_pkg_import = ".".join(current_namespace.namespaces)
}@
import @(_ros_pkg_import)
@[if len(enum_classes) > 0]@

from enum import Enum, IntEnum
@[for class_name, base_class, members_list in enum_classes]@

class @(class_name)(@(base_class)):
@[for member_name, member_value in members_list]@
    @(member_name) = @(repr(member_value))
@[end for]@

    @@classmethod
    def __get_pydantic_json_schema__(cls, source, handler):
        schema = handler(source)
        schema["enumNames"] = [e.name for e in cls]
        return schema
@[end for]@
@[end if]@

class @(msg_name)(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)
@[if len(enum_classes) > 0]@

@[for class_name, base_class, members_list in enum_classes]@
    @(class_name): typing.ClassVar[typing.Type[@(class_name)]] = @(class_name)
@[end for]@
@[end if]@
@[if len(message.constants) > 0]@

@[for constant in message.constants]@
@{const_type = to_pydantic_type(current_namespace, defined_classes, constant.type)}@
    @(constant.name): typing.ClassVar[@(const_type)] = @(repr(constant.value))
@[end for]@
@[end if]@
@[if len(members) > 0]@

@[for name, type_, pydantic_type, default_expr, noqa_string in members]@
    @(name): @(pydantic_type) = @(default_expr)@(noqa_string)
@[end for]@
@[end if]@

    def to_msg(self) -> @(ros_msg_ref):
        msg = @(ros_msg_ref)()
@[for name, type_, pydantic_type, default_expr, noqa_string in members]@
@[  if is_namespaced_type(type_)]@
        msg.@(name) = self.@(name).to_msg()
@[  elif is_nested_namespaced_sequence(type_)]@
        msg.@(name) = [item.to_msg() for item in self.@(name)]
@[  elif needs_numpy_conversion(type_)]@
        msg.@(name) = numpy.array(self.@(name), dtype=@(get_numpy_dtype(type_)))
@[  else]@
        msg.@(name) = self.@(name)
@[  end if]@
@[end for]@
        return msg

    @@classmethod
    def from_msg(cls, msg: @(ros_msg_ref)) -> @(msg_name):
        return cls(
@[for name, type_, pydantic_type, default_expr, noqa_string in members]@
@[  if is_namespaced_type(type_)]@
@{pydantic_ref = get_pydantic_ref(type_, current_namespace, defined_classes)}@
            @(name)=@(pydantic_ref).from_msg(msg.@(name)),
@[  elif is_nested_namespaced_sequence(type_)]@
@{pydantic_ref = get_pydantic_ref(type_.value_type, current_namespace, defined_classes)}@
            @(name)=[@(pydantic_ref).from_msg(item) for item in msg.@(name)],
@[  elif needs_list_conversion(type_)]@
            @(name)=list(msg.@(name)),
@[  else]@
            @(name)=msg.@(name),
@[  end if]@
@[end for]@
        )
