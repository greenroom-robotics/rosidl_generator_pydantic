@# Included from rosidl_generator_pydantic/resource/_idl.py.em
@{
if generate_imports:
    from rosidl_generator_pydantic import append_import_statements_srv

    TEMPLATE(
        '_imports.py.em',
        component=service, defined_classes=defined_classes, generator=append_import_statements_srv)
}@
@#>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>
@{
from rosidl_pycommon import convert_camel_case_to_lower_case_underscore

service_name = '_' + convert_camel_case_to_lower_case_underscore(service.namespaced_type.name)
module_name = '_' + convert_camel_case_to_lower_case_underscore(interface_path.stem)

TEMPLATE(
    '_msg.py.em',
    package_name=package_name, interface_path=interface_path,
    message=service.request_message, generate_imports=False,
    defined_classes=defined_classes)
TEMPLATE(
    '_msg.py.em',
    package_name=package_name, interface_path=interface_path,
    message=service.response_message, generate_imports=False,
    defined_classes=defined_classes)
}@

@#>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>
@{
# Make sure that all required messages are in a single file
assert service.request_message.structure.namespaced_type.namespaces == service.namespaced_type.namespaces
assert service.response_message.structure.namespaced_type.namespaces == service.namespaced_type.namespaces
# Then, emit member names without namespace for Request and Response as follows
}@
@#>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>
class @(service.namespaced_type.name):
    Request = @(service.request_message.structure.namespaced_type.name)
    Response = @(service.response_message.structure.namespaced_type.name)
