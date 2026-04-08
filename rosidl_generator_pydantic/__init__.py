import os
import pathlib
from typing import Dict, List, Optional, Set, Tuple

from rosidl_cmake import (
    convert_camel_case_to_lower_case_underscore,
    generate_files,
    read_generator_arguments,
)
from rosidl_parser.definition import (
    AbstractGenericString,
    AbstractNestedType,
    AbstractSequence,
    AbstractType,
    Action,
    Array,
    BasicType,
    BoundedSequence,
    Constant,
    IdlContent,
    IdlLocator,
    Message,
    NamespacedType,
    Service,
)
from rosidl_parser.parser import parse_idl_file

# ROS IDL BasicType.typename -> Python types
# NOTE: BasicType only accepts names from rosidl_parser.definition.BASIC_TYPES
# (boolean, octet, char, wchar, float, double, long double, int8..uint64, short, etc.)
# String types are separate classes (UnboundedString, BoundedString, etc.)
BASIC_IDL_TYPES_TO_PYTHON = {
    "boolean": "bool",
    "octet": "bytes",
    "char": "str",
    "wchar": "str",
    "float": "float",
    "double": "float",
    "long double": "float",
    "int8": "int",
    "uint8": "int",
    "int16": "int",
    "uint16": "int",
    "int32": "int",
    "uint32": "int",
    "int64": "int",
    "uint64": "int",
    "short": "int",
    "unsigned short": "int",
    "long": "int",
    "unsigned long": "int",
    "long long": "int",
    "unsigned long long": "int",
}

# Numeric constraints for JSON schema generation
# Keys correspond to BasicType.typename values from rosidl_parser
NUMERIC_CONSTRAINTS = {
    "int8": {"ge": -128, "le": 127},
    "uint8": {"ge": 0, "le": 255},
    "int16": {"ge": -32768, "le": 32767},
    "uint16": {"ge": 0, "le": 65535},
    "int32": {"ge": -2147483648, "le": 2147483647},
    "uint32": {"ge": 0, "le": 4294967295},
    "int64": {"ge": -9223372036854775808, "le": 9223372036854775807},
    "uint64": {"ge": 0, "le": 18446744073709551615},
    "octet": {"ge": 0, "le": 255},
    "short": {"ge": -32768, "le": 32767},
    "unsigned short": {"ge": 0, "le": 65535},
    "long": {"ge": -2147483648, "le": 2147483647},
    "unsigned long": {"ge": 0, "le": 4294967295},
    "long long": {"ge": -9223372036854775808, "le": 9223372036854775807},
    "unsigned long long": {"ge": 0, "le": 18446744073709551615},
}

# Default values for basic types
BASIC_TYPE_DEFAULTS = {
    "bool": "False",
    "int": "0",
    "float": "0.0",
    "str": "''",
    "bytes": "b''",
}

# BasicType.typename values that ROS stores as numpy/array.array internally
# (these need special conversion in to_msg/from_msg)
SPECIAL_NESTED_BASIC_TYPES = {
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
    "octet",
    "char",
    "wchar",
    "boolean",
    "short",
    "unsigned short",
    "long",
    "unsigned long",
    "long long",
    "unsigned long long",
}

# Numpy dtype mapping for to_msg() conversion of Array types
NUMPY_DTYPE_MAP = {
    "float": "numpy.float32",
    "double": "numpy.float64",
    "long double": "numpy.float64",
    "int8": "numpy.int8",
    "uint8": "numpy.uint8",
    "int16": "numpy.int16",
    "uint16": "numpy.uint16",
    "int32": "numpy.int32",
    "uint32": "numpy.uint32",
    "int64": "numpy.int64",
    "uint64": "numpy.uint64",
    "octet": "numpy.uint8",
    "char": "numpy.uint8",
    "wchar": "numpy.uint16",
    "boolean": "numpy.bool_",
    "short": "numpy.int16",
    "unsigned short": "numpy.uint16",
    "long": "numpy.int32",
    "unsigned long": "numpy.uint32",
    "long long": "numpy.int64",
    "unsigned long long": "numpy.uint64",
}


def generate(generator_arguments_file: str) -> List[str]:
    mapping = {
        "_idl.py.em": "_%s.py",
    }
    generated_files: List[str] = generate_files(generator_arguments_file, mapping)

    args = read_generator_arguments(generator_arguments_file)
    package_name = args["package_name"]

    modules: Dict[str, Set[str]] = {}
    idl_content = IdlContent()
    for idl_tuple in args.get("idl_tuples", []):
        idl_parts = idl_tuple.rsplit(":", 1)
        assert len(idl_parts) == 2

        idl_rel_path = pathlib.Path(idl_parts[1])
        idl_stems = modules.setdefault(str(idl_rel_path.parent), set())
        idl_stems.add(idl_rel_path.stem)

        locator = IdlLocator(*idl_parts)
        idl_file = parse_idl_file(locator)
        idl_content.elements += idl_file.content.elements

    for subfolder in modules.keys():
        with open(os.path.join(args["output_dir"], subfolder, "__init__.py"), "w") as f:
            for idl_stem in sorted(modules[subfolder]):
                module_name = "_{}".format(
                    convert_camel_case_to_lower_case_underscore(idl_stem)
                )
                f.write(
                    f"from {package_name}.pydantic.{subfolder}.{module_name} import "
                    f"{idl_stem} as {idl_stem}  # noqa: F401\n"
                )

    return generated_files


def get_defined_classes_msg(msg: Message) -> Set[str]:
    return {msg.structure.namespaced_type.name}


def get_defined_classes_srv(srv: Service) -> Set[str]:
    ret: Set[str] = {srv.namespaced_type.name}
    ret.update(get_defined_classes_msg(srv.request_message))
    ret.update(get_defined_classes_msg(srv.response_message))
    return ret


def get_defined_classes_action(action: Action) -> Set[str]:
    ret: Set[str] = {action.namespaced_type.name}
    ret.update(get_defined_classes_msg(action.goal))
    ret.update(get_defined_classes_msg(action.result))
    ret.update(get_defined_classes_msg(action.feedback))
    ret.update(get_defined_classes_srv(action.send_goal_service))
    ret.update(get_defined_classes_srv(action.get_result_service))
    ret.update(get_defined_classes_msg(action.feedback_message))
    return ret


def get_defined_classes(content: IdlContent) -> Set[str]:
    ret: Set[str] = set()
    for item in content.elements:
        if isinstance(item, Message):
            ret.update(get_defined_classes_msg(item))
        elif isinstance(item, Service):
            ret.update(get_defined_classes_srv(item))
        elif isinstance(item, Action):
            ret.update(get_defined_classes_action(item))
    return ret


def get_basic_python_type(type_: AbstractType) -> Optional[str]:
    """Get the Python type string for a basic ROS IDL type."""
    if isinstance(type_, BasicType):
        return BASIC_IDL_TYPES_TO_PYTHON.get(type_.typename)
    if isinstance(type_, AbstractGenericString):
        return "str"
    return None


def to_pydantic_type(
    current_namespace: NamespacedType, defined_classes: Set[str], type_: AbstractType
) -> str:
    """Convert a ROS IDL type to a Pydantic-compatible Python type annotation string."""
    if isinstance(type_, NamespacedType):
        if (
            type_.namespaces == current_namespace.namespaces
            and type_.name in defined_classes
        ):
            return type_.name

        return "{}.pydantic.{}.{}".format(
            type_.namespaces[0],
            ".".join(type_.namespaces[1:]),
            type_.name,
        )

    basic_type = get_basic_python_type(type_)
    if basic_type is not None:
        return basic_type

    if isinstance(type_, (Array, AbstractSequence)):
        inner_type = to_pydantic_type(
            current_namespace, defined_classes, type_.value_type
        )
        return "list[{}]".format(inner_type)

    return str(type_)


def to_pydantic_field_kwargs(type_: AbstractType) -> Dict:
    """Return Field() keyword arguments for constraints based on the ROS IDL type."""
    kwargs: Dict = {}

    if isinstance(type_, BasicType):
        constraints = NUMERIC_CONSTRAINTS.get(type_.typename)
        if constraints:
            kwargs.update(constraints)
    elif isinstance(type_, Array):
        kwargs["min_length"] = type_.size
        kwargs["max_length"] = type_.size
    elif isinstance(type_, BoundedSequence):
        kwargs["max_length"] = type_.maximum_size

    return kwargs


def to_pydantic_default_with_constraints(
    current_namespace: NamespacedType,
    defined_classes: Set[str],
    type_: AbstractType,
) -> str:
    """Return default value expression including Field() constraints when applicable."""
    kwargs = to_pydantic_field_kwargs(type_)

    if isinstance(type_, NamespacedType):
        pydantic_ref = to_pydantic_type(current_namespace, defined_classes, type_)
        kwargs_str = ", ".join(f"{k}={v}" for k, v in kwargs.items())
        if kwargs_str:
            return "Field(default_factory={}, {})".format(pydantic_ref, kwargs_str)
        return "Field(default_factory={})".format(pydantic_ref)

    if isinstance(type_, (Array, AbstractSequence)):
        kwargs_str = ", ".join(f"{k}={v}" for k, v in kwargs.items())
        if kwargs_str:
            return "Field(default_factory=list, {})".format(kwargs_str)
        return "Field(default_factory=list)"

    basic_type = get_basic_python_type(type_)
    default_val = BASIC_TYPE_DEFAULTS.get(basic_type, "None") if basic_type else "None"

    if kwargs:
        kwargs_str = ", ".join(f"{k}={v}" for k, v in kwargs.items())
        return "Field(default={}, {})".format(default_val, kwargs_str)

    return default_val


def is_namespaced_type(type_: AbstractType) -> bool:
    """Check if a type is a NamespacedType (nested ROS message)."""
    return isinstance(type_, NamespacedType)


def is_sequence_type(type_: AbstractType) -> bool:
    """Check if a type is an Array or AbstractSequence."""
    return isinstance(type_, (Array, AbstractSequence))


def is_nested_namespaced_sequence(type_: AbstractType) -> bool:
    """Check if a type is a sequence of NamespacedType (nested messages)."""
    if isinstance(type_, (Array, AbstractSequence)):
        return isinstance(type_.value_type, NamespacedType)
    return False


def needs_numpy_conversion(type_: AbstractType) -> bool:
    """Check if this type needs numpy conversion in to_msg() (Array of numeric types)."""
    if isinstance(type_, Array):
        if isinstance(type_.value_type, BasicType):
            return type_.value_type.typename in SPECIAL_NESTED_BASIC_TYPES
    return False


def needs_list_conversion(type_: AbstractType) -> bool:
    """Check if from_msg() needs list() to convert ROS internal types to plain list."""
    if isinstance(type_, (Array, AbstractSequence)):
        if isinstance(type_.value_type, BasicType):
            return type_.value_type.typename in SPECIAL_NESTED_BASIC_TYPES
    return False


def get_numpy_dtype(type_: AbstractType) -> str:
    """Get the numpy dtype string for a basic type in an Array."""
    if isinstance(type_, Array) and isinstance(type_.value_type, BasicType):
        return NUMPY_DTYPE_MAP.get(type_.value_type.typename, "numpy.float64")
    return "numpy.float64"


def get_ros_msg_ref(namespace: NamespacedType) -> str:
    """Return the fully qualified reference to the ROS message class."""
    return "{}.{}".format(".".join(namespace.namespaces), namespace.name)


def get_pydantic_ref(
    namespace: NamespacedType,
    current_namespace: NamespacedType,
    defined_classes: Set[str],
) -> str:
    """Return the reference to the Pydantic model for a NamespacedType."""
    return to_pydantic_type(current_namespace, defined_classes, namespace)


def has_numpy_fields(msg: Message) -> bool:
    """Check if a message has any fields that need numpy conversion."""
    if msg.structure is None or msg.structure.members is None:
        return False
    for member in msg.structure.members:
        if needs_numpy_conversion(member.type):
            return True
    return False


def _get_import_statements(
    current_namespace: NamespacedType, defined_classes: Set[str], type_: AbstractType
) -> List[Tuple[str, bool]]:
    """Return list of (import_statement, is_firstparty) tuples needed for a type."""
    results = []

    if isinstance(type_, NamespacedType):
        is_firstparty = type_.namespaces == current_namespace.namespaces

        if is_firstparty and type_.name in defined_classes:
            return results

        # Import pydantic model package
        pydantic_pkg = "import {}.pydantic.{}".format(
            type_.namespaces[0], ".".join(type_.namespaces[1:])
        )
        results.append((pydantic_pkg, is_firstparty))

        # Import ROS message package (for to_msg/from_msg)
        ros_pkg = "import {}".format(".".join(type_.namespaces))
        results.append((ros_pkg, is_firstparty))

        return results

    if isinstance(type_, AbstractNestedType):
        return _get_import_statements(
            current_namespace, defined_classes, type_.value_type
        )

    return results


def append_import_statements_msg(
    msg: Message,
    defined_classes: Set[str],
    third_parties: Set[str],
    first_parties: Set[str],
) -> None:
    if msg.structure is None or msg.structure.members is None:
        return None

    for member in msg.structure.members:
        for statement, is_first_party in _get_import_statements(
            msg.structure.namespaced_type, defined_classes, member.type
        ):
            if is_first_party:
                first_parties.add(statement)
            else:
                third_parties.add(statement)


def append_import_statements_srv(
    srv: Service,
    defined_classes: Set[str],
    third_parties: Set[str],
    first_parties: Set[str],
) -> None:
    append_import_statements_msg(
        srv.request_message, defined_classes, third_parties, first_parties
    )
    append_import_statements_msg(
        srv.response_message, defined_classes, third_parties, first_parties
    )


def get_enum_field_mapping(msg: Message) -> Dict[str, List[Constant]]:
    """Map member field names to their associated constants for Literal type generation.

    Groups constants by BasicType.typename, then assigns each group to a member
    field if exactly one non-array, non-sequence member shares that typename.
    """
    if msg.structure is None or msg.structure.members is None:
        return {}
    if not hasattr(msg, "constants") or not msg.constants:
        return {}

    # Group constants by their BasicType typename
    groups: Dict[str, List[Constant]] = {}
    for constant in msg.constants:
        if isinstance(constant.type, BasicType):
            groups.setdefault(constant.type.typename, []).append(constant)

    if not groups:
        return {}

    result: Dict[str, List[Constant]] = {}
    for typename, constants in groups.items():
        # Find non-array, non-sequence members with matching BasicType
        matching_fields = [
            m
            for m in msg.structure.members
            if isinstance(m.type, BasicType) and m.type.typename == typename
        ]
        if len(matching_fields) == 1:
            sorted_constants = sorted(constants, key=lambda c: c.value)
            result[matching_fields[0].name] = sorted_constants

    return result


def to_pydantic_enum_type(constants: List[Constant]) -> str:
    """Generate a typing.Literal[...] type annotation from a list of Constants."""
    values = ", ".join(repr(c.value) for c in constants)
    return "typing.Literal[{}]".format(values)


def to_pydantic_enum_default(constants: List[Constant], type_: AbstractType) -> str:
    """Generate a Field() expression with enumNames for a Literal-typed enum field."""
    names = [c.name for c in constants]
    values = [c.value for c in constants]

    # Use the type's natural default if it's a valid enum value, otherwise first constant
    basic_type = get_basic_python_type(type_)
    natural_default = (
        {"bool": False, "int": 0, "float": 0.0, "str": "", "bytes": b""}.get(basic_type)
        if basic_type
        else None
    )

    default = natural_default if natural_default in values else values[0]

    return 'Field(default={}, json_schema_extra={{"enumNames": {}}})'.format(
        repr(default), repr(names)
    )


def append_import_statements_action(
    action: Action,
    defined_classes: Set[str],
    third_parties: Set[str],
    first_parties: Set[str],
) -> None:
    append_import_statements_msg(
        action.goal, defined_classes, third_parties, first_parties
    )
    append_import_statements_msg(
        action.result, defined_classes, third_parties, first_parties
    )
    append_import_statements_msg(
        action.feedback, defined_classes, third_parties, first_parties
    )
    append_import_statements_srv(
        action.send_goal_service, defined_classes, third_parties, first_parties
    )
    append_import_statements_srv(
        action.get_result_service, defined_classes, third_parties, first_parties
    )
    append_import_statements_msg(
        action.feedback_message, defined_classes, third_parties, first_parties
    )
