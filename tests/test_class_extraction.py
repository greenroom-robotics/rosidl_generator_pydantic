"""Tests for get_defined_classes_* functions."""

from __future__ import annotations

from rosidl_parser.definition import (
    Action,
    IdlContent,
    Member,
    Message,
    Service,
    UnboundedString,
)

from rosidl_generator_pydantic import (
    get_defined_classes,
    get_defined_classes_action,
    get_defined_classes_msg,
    get_defined_classes_srv,
)

from .conftest import make_action, make_member, make_message, make_service

# ---------------------------------------------------------------------------
# get_defined_classes_msg
# ---------------------------------------------------------------------------


class TestGetDefinedClassesMsg:
    def test_extracts_message_name(self, simple_msg: Message) -> None:
        result = get_defined_classes_msg(simple_msg)
        assert result == {"SimpleMsg"}

    def test_single_element_set(self, nested_msg: Message) -> None:
        result = get_defined_classes_msg(nested_msg)
        assert len(result) == 1
        assert "NestedMsg" in result

    def test_empty_msg(self, empty_msg: Message) -> None:
        result = get_defined_classes_msg(empty_msg)
        assert result == {"EmptyMsg"}


# ---------------------------------------------------------------------------
# get_defined_classes_srv
# ---------------------------------------------------------------------------


class TestGetDefinedClassesSrv:
    def test_extracts_service_and_request_response(self, simple_srv: Service) -> None:
        result = get_defined_classes_srv(simple_srv)
        assert "AddTwoInts" in result
        assert "AddTwoInts_Request" in result
        assert "AddTwoInts_Response" in result
        assert len(result) == 3

    def test_custom_service(self) -> None:
        srv = make_service(
            ["my_pkg", "srv"],
            "SetBool",
            request_members=[make_member("boolean", "data")],
            response_members=[
                make_member("boolean", "success"),
                Member(UnboundedString(), "message"),
            ],
        )
        result = get_defined_classes_srv(srv)
        assert result == {"SetBool", "SetBool_Request", "SetBool_Response"}


# ---------------------------------------------------------------------------
# get_defined_classes_action
# ---------------------------------------------------------------------------


class TestGetDefinedClassesAction:
    def test_extracts_all_action_classes(self, simple_action: Action) -> None:
        result = get_defined_classes_action(simple_action)
        # Action itself
        assert "Fibonacci" in result
        # Goal, Result, Feedback
        assert "Fibonacci_Goal" in result
        assert "Fibonacci_Result" in result
        assert "Fibonacci_Feedback" in result
        # SendGoal service and its Request/Response
        assert "Fibonacci_SendGoal" in result
        assert "Fibonacci_SendGoal_Request" in result
        assert "Fibonacci_SendGoal_Response" in result
        # GetResult service and its Request/Response
        assert "Fibonacci_GetResult" in result
        assert "Fibonacci_GetResult_Request" in result
        assert "Fibonacci_GetResult_Response" in result
        # FeedbackMessage
        assert "Fibonacci_FeedbackMessage" in result

    def test_custom_action(self) -> None:
        action = make_action(
            ["nav_msgs", "action"],
            "Navigate",
            goal_members=[make_member("double", "x")],
        )
        result = get_defined_classes_action(action)
        assert "Navigate" in result
        assert "Navigate_Goal" in result
        assert "Navigate_Result" in result
        assert "Navigate_Feedback" in result


# ---------------------------------------------------------------------------
# get_defined_classes (combined)
# ---------------------------------------------------------------------------


class TestGetDefinedClasses:
    def test_empty_content(self) -> None:
        content = IdlContent()
        assert get_defined_classes(content) == set()

    def test_content_with_messages(self) -> None:
        content = IdlContent()
        content.elements.append(
            make_message(["pkg", "msg"], "Foo", [make_member("int32", "x")])
        )
        content.elements.append(
            make_message(["pkg", "msg"], "Bar", [make_member("int32", "y")])
        )
        result = get_defined_classes(content)
        assert result == {"Foo", "Bar"}

    def test_content_with_service(self) -> None:
        content = IdlContent()
        content.elements.append(make_service(["pkg", "srv"], "MySrv"))
        result = get_defined_classes(content)
        assert "MySrv" in result
        assert "MySrv_Request" in result
        assert "MySrv_Response" in result

    def test_content_with_action(self) -> None:
        content = IdlContent()
        content.elements.append(make_action(["pkg", "action"], "MyAction"))
        result = get_defined_classes(content)
        assert "MyAction" in result
        assert "MyAction_Goal" in result

    def test_mixed_content(self) -> None:
        content = IdlContent()
        content.elements.append(
            make_message(["pkg", "msg"], "Foo", [make_member("int32", "x")])
        )
        content.elements.append(make_service(["pkg", "srv"], "Bar"))
        result = get_defined_classes(content)
        assert "Foo" in result
        assert "Bar" in result
        assert "Bar_Request" in result
        assert "Bar_Response" in result
