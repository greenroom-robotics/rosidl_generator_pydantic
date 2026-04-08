@# Included from rosidl_generator_pydantic/resource/*.py.em
@{
third_party_imports = set()
first_party_imports = set()
generator(component, defined_classes, third_party_imports, first_party_imports)

# Check if any message fields need numpy conversion
from rosidl_generator_pydantic import has_numpy_fields
from rosidl_parser.definition import Message, Service, Action

needs_numpy = False
_messages_to_check = []
if isinstance(component, Message):
    _messages_to_check = [component]
elif isinstance(component, Service):
    _messages_to_check = [component.request_message, component.response_message]
elif isinstance(component, Action):
    _messages_to_check = [
        component.goal, component.result, component.feedback,
        component.send_goal_service.request_message,
        component.send_goal_service.response_message,
        component.get_result_service.request_message,
        component.get_result_service.response_message,
        component.feedback_message,
    ]
for _msg in _messages_to_check:
    if has_numpy_fields(_msg):
        needs_numpy = True
        break
}@

from __future__ import annotations
import typing
from pydantic import BaseModel, ConfigDict, Field
@[if needs_numpy]@
import numpy
@[end if]@
@[if len(third_party_imports) > 0]@

@[for statement in sorted(third_party_imports)]@
@(statement)
@[end for]@
@[  end if]@
@[if len(first_party_imports) > 0]@

@[for statement in sorted(first_party_imports)]@
@(statement)
@[end for]@
@[  end if]@
