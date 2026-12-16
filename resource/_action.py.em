@# Included from rosidl_generator_pydantic/resource/_idl.py.em
@{
if generate_imports:
    from rosidl_generator_pydantic import append_import_statements_action

    TEMPLATE(
        '_imports.py.em',
        component=action, defined_classes=defined_classes, generator=append_import_statements_action)
}@
@#>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>
@{
from rosidl_pycommon import convert_camel_case_to_lower_case_underscore

action_name = '_' + convert_camel_case_to_lower_case_underscore(action.namespaced_type.name)
module_name = '_' + convert_camel_case_to_lower_case_underscore(interface_path.stem)

TEMPLATE(
    '_msg.py.em',
    package_name=package_name, interface_path=interface_path,
    message=action.goal, generate_imports=False, defined_classes=defined_classes)
TEMPLATE(
    '_msg.py.em',
    package_name=package_name, interface_path=interface_path,
    message=action.result, generate_imports=False, defined_classes=defined_classes)
TEMPLATE(
    '_msg.py.em',
    package_name=package_name, interface_path=interface_path,
    message=action.feedback, generate_imports=False, defined_classes=defined_classes)
TEMPLATE(
    '_srv.py.em',
    package_name=package_name, interface_path=interface_path,
    service=action.send_goal_service, generate_imports=False, defined_classes=defined_classes)
TEMPLATE(
    '_srv.py.em',
    package_name=package_name, interface_path=interface_path,
    service=action.get_result_service, generate_imports=False, defined_classes=defined_classes)
TEMPLATE(
    '_msg.py.em',
    package_name=package_name, interface_path=interface_path,
    message=action.feedback_message, generate_imports=False, defined_classes=defined_classes)
}@

@#>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>
@{

def assert_namespace_equals(action, structure):
    assert structure.namespaced_type.namespaces == action.namespaced_type.namespaces

# Make sure that all required messages are in a single file
assert_namespace_equals(action, action.goal.structure)
assert_namespace_equals(action, action.result.structure)
assert_namespace_equals(action, action.feedback.structure)

assert_namespace_equals(action, action.send_goal_service)
assert_namespace_equals(action, action.get_result_service)
assert_namespace_equals(action, action.feedback_message.structure)

}@
@#>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>
class @(action.namespaced_type.name):
    Goal = @(action.goal.structure.namespaced_type.name)
    Result = @(action.result.structure.namespaced_type.name)
    Feedback = @(action.feedback.structure.namespaced_type.name)

    class Impl:
        SendGoalService = @(action.send_goal_service.namespaced_type.name)
        GetResultService = @(action.get_result_service.namespaced_type.name)
        FeedbackMessage = @(action.feedback_message.structure.namespaced_type.name)

        from action_msgs.pydantic.srv import CancelGoal as CancelGoalService
        from action_msgs.pydantic.msg import GoalStatusArray as GoalStatusMessage
