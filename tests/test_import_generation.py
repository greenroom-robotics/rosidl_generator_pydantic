"""Tests for import statement generation."""

from __future__ import annotations

from typing import Set

from rosidl_parser.definition import (
    Action,
    Array,
    BasicType,
    Member,
    Message,
    NamespacedType,
    Service,
    UnboundedSequence,
)

from rosidl_generator_pydantic import (
    _get_import_statements,
    append_import_statements_action,
    append_import_statements_msg,
    append_import_statements_srv,
)

from .conftest import make_member, make_message, make_service

# ---------------------------------------------------------------------------
# _get_import_statements
# ---------------------------------------------------------------------------


class TestGetImportStatements:
    """Tests for the low-level import statement generator."""

    def test_basic_type_needs_no_imports(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        result = _get_import_statements(current_ns, defined_classes, BasicType("int32"))
        assert result == []

    def test_external_namespaced_type_generates_two_imports(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        ext = NamespacedType(["std_msgs", "msg"], "Header")
        result = _get_import_statements(current_ns, defined_classes, ext)
        assert len(result) == 2
        statements = [s for s, _ in result]
        assert "from std_msgs.pydantic.msg._header import Header" in statements
        assert "import std_msgs.msg" in statements

    def test_external_type_is_thirdparty(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        ext = NamespacedType(["std_msgs", "msg"], "Header")
        result = _get_import_statements(current_ns, defined_classes, ext)
        # Pydantic import is third-party, ROS msg import is also third-party
        for _, is_firstparty in result:
            assert is_firstparty is False

    def test_same_namespace_defined_class_needs_no_imports(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        """Type defined in the same file needs no import."""
        local = NamespacedType(["my_pkg", "msg"], "OtherLocalType")
        result = _get_import_statements(current_ns, defined_classes, local)
        assert result == []

    def test_same_namespace_not_defined_is_firstparty(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        local = NamespacedType(["my_pkg", "msg"], "SomeOtherMsg")
        result = _get_import_statements(current_ns, defined_classes, local)
        assert len(result) == 2
        for _, is_firstparty in result:
            assert is_firstparty is True

    def test_same_namespace_not_defined_import_paths(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        local = NamespacedType(["my_pkg", "msg"], "SomeOtherMsg")
        result = _get_import_statements(current_ns, defined_classes, local)
        statements = [s for s, _ in result]
        assert "from ._some_other_msg import SomeOtherMsg" in statements
        assert "import my_pkg.msg" in statements

    def test_array_of_namespaced_generates_imports(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        """Array wrapping a NamespacedType should recurse to the inner type."""
        arr = Array(NamespacedType(["geometry_msgs", "msg"], "Point"), 3)
        result = _get_import_statements(current_ns, defined_classes, arr)
        statements = [s for s, _ in result]
        assert "from geometry_msgs.pydantic.msg._point import Point" in statements
        assert "import geometry_msgs.msg" in statements

    def test_sequence_of_namespaced_generates_imports(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        seq = UnboundedSequence(NamespacedType(["geometry_msgs", "msg"], "Point"))
        result = _get_import_statements(current_ns, defined_classes, seq)
        statements = [s for s, _ in result]
        assert "from geometry_msgs.pydantic.msg._point import Point" in statements

    def test_array_of_basic_needs_no_imports(
        self, current_ns: NamespacedType, defined_classes: Set[str]
    ) -> None:
        arr = Array(BasicType("double"), 3)
        result = _get_import_statements(current_ns, defined_classes, arr)
        assert result == []

    def test_srv_namespace(self, defined_classes: Set[str]) -> None:
        current = NamespacedType(["my_pkg", "srv"], "MySrv_Request")
        ext = NamespacedType(["other_pkg", "msg"], "SomeMsg")
        result = _get_import_statements(current, defined_classes, ext)
        statements = [s for s, _ in result]
        assert "from other_pkg.pydantic.msg._some_msg import SomeMsg" in statements
        assert "import other_pkg.msg" in statements


# ---------------------------------------------------------------------------
# append_import_statements_msg
# ---------------------------------------------------------------------------


class TestAppendImportStatementsMsg:
    def test_message_with_external_dep(self, defined_classes: Set[str]) -> None:
        msg = make_message(
            ["my_pkg", "msg"],
            "MyMsg",
            [
                Member(NamespacedType(["std_msgs", "msg"], "Header"), "header"),
                make_member("double", "data"),
            ],
        )
        third: Set[str] = set()
        first: Set[str] = set()
        append_import_statements_msg(msg, defined_classes, third, first)

        assert "from std_msgs.pydantic.msg._header import Header" in third
        assert "import std_msgs.msg" in third
        assert len(first) == 0

    def test_message_with_only_basic_types(
        self, simple_msg: Message, defined_classes: Set[str]
    ) -> None:
        third: Set[str] = set()
        first: Set[str] = set()
        append_import_statements_msg(simple_msg, defined_classes, third, first)
        assert len(third) == 0
        assert len(first) == 0

    def test_message_with_local_dep(self) -> None:
        defined = {"MyMsg", "LocalDep"}
        msg = make_message(
            ["my_pkg", "msg"],
            "MyMsg",
            [
                Member(NamespacedType(["my_pkg", "msg"], "LocalDep"), "dep"),
            ],
        )
        third: Set[str] = set()
        first: Set[str] = set()
        append_import_statements_msg(msg, defined, third, first)
        # LocalDep is in defined_classes, so no import needed
        assert len(third) == 0
        assert len(first) == 0

    def test_message_with_same_package_different_file(self) -> None:
        defined = {"MyMsg"}
        msg = make_message(
            ["my_pkg", "msg"],
            "MyMsg",
            [
                Member(NamespacedType(["my_pkg", "msg"], "OtherFileMsg"), "other"),
            ],
        )
        third: Set[str] = set()
        first: Set[str] = set()
        append_import_statements_msg(msg, defined, third, first)
        # Same namespace but not in defined_classes -> first party, relative import
        assert "from ._other_file_msg import OtherFileMsg" in first
        assert "import my_pkg.msg" in first

    def test_message_with_sequence_of_external(self, defined_classes: Set[str]) -> None:
        msg = make_message(
            ["my_pkg", "msg"],
            "MyMsg",
            [
                Member(
                    UnboundedSequence(
                        NamespacedType(["geometry_msgs", "msg"], "Point")
                    ),
                    "points",
                ),
            ],
        )
        third: Set[str] = set()
        first: Set[str] = set()
        append_import_statements_msg(msg, defined_classes, third, first)
        assert "from geometry_msgs.pydantic.msg._point import Point" in third
        assert "import geometry_msgs.msg" in third

    def test_deduplicates_imports(self, defined_classes: Set[str]) -> None:
        """Multiple fields of same type should not duplicate imports."""
        msg = make_message(
            ["my_pkg", "msg"],
            "MyMsg",
            [
                Member(NamespacedType(["std_msgs", "msg"], "Header"), "header1"),
                Member(NamespacedType(["std_msgs", "msg"], "Header"), "header2"),
            ],
        )
        third: Set[str] = set()
        first: Set[str] = set()
        append_import_statements_msg(msg, defined_classes, third, first)
        # Sets deduplicate automatically — only one import per type
        assert "from std_msgs.pydantic.msg._header import Header" in third
        assert "import std_msgs.msg" in third
        assert len(third) == 2


# ---------------------------------------------------------------------------
# append_import_statements_srv
# ---------------------------------------------------------------------------


class TestAppendImportStatementsSrv:
    def test_service_collects_request_and_response_imports(
        self, defined_classes: Set[str]
    ) -> None:
        srv = make_service(
            ["my_pkg", "srv"],
            "MySrv",
            request_members=[
                Member(NamespacedType(["std_msgs", "msg"], "Header"), "header"),
            ],
            response_members=[
                Member(NamespacedType(["geometry_msgs", "msg"], "Pose"), "pose"),
            ],
        )
        third: Set[str] = set()
        first: Set[str] = set()
        append_import_statements_srv(srv, defined_classes, third, first)
        assert "from std_msgs.pydantic.msg._header import Header" in third
        assert "from geometry_msgs.pydantic.msg._pose import Pose" in third

    def test_service_with_basic_types_only(
        self, simple_srv: Service, defined_classes: Set[str]
    ) -> None:
        third: Set[str] = set()
        first: Set[str] = set()
        append_import_statements_srv(simple_srv, defined_classes, third, first)
        assert len(third) == 0
        assert len(first) == 0


# ---------------------------------------------------------------------------
# append_import_statements_action
# ---------------------------------------------------------------------------


class TestAppendImportStatementsAction:
    def test_action_collects_all_sub_imports(self, defined_classes: Set[str]) -> None:
        from .conftest import make_action

        action = make_action(
            ["my_pkg", "action"],
            "MyAction",
            goal_members=[
                Member(NamespacedType(["std_msgs", "msg"], "Header"), "header"),
            ],
            result_members=[
                Member(NamespacedType(["geometry_msgs", "msg"], "Pose"), "pose"),
            ],
        )
        third: Set[str] = set()
        first: Set[str] = set()
        append_import_statements_action(action, defined_classes, third, first)
        assert "from std_msgs.pydantic.msg._header import Header" in third
        assert "from geometry_msgs.pydantic.msg._pose import Pose" in third

    def test_action_with_basic_types_generates_auto_deps(
        self, simple_action: Action, defined_classes: Set[str]
    ) -> None:
        """Even 'basic' actions generate imports for auto-created services
        (SendGoal/GetResult use builtin_interfaces and unique_identifier_msgs)."""
        third: Set[str] = set()
        first: Set[str] = set()
        append_import_statements_action(simple_action, defined_classes, third, first)
        # Action auto-generates SendGoal/GetResult services that reference
        # builtin_interfaces.Time and unique_identifier_msgs.UUID
        assert "from builtin_interfaces.pydantic.msg._time import Time" in third
        assert "from unique_identifier_msgs.pydantic.msg._uuid import UUID" in third
