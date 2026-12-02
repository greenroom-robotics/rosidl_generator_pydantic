# rosidl_generator_pydantic

Generate [Pydantic](https://docs.pydantic.dev/) `BaseModel` classes for ROS 2 interfaces (messages, services, and actions).

Each generated model includes:
- Typed fields with default values matching ROS defaults
- Numeric constraints from the IDL type system (e.g. `uint8` -> `Field(ge=0, le=255)`)
- Length constraints for bounded sequences and fixed-size arrays
- Real Python `IntEnum` / `str, Enum` classes for message constants, with `enumNames` in JSON schema
- `to_msg()` / `from_msg()` methods for converting to and from native ROS messages
- Full JSON schema support via `model_json_schema()`

## Why?

ROS 2 message classes use a custom metaclass and `__slots__`, making them incompatible with Pydantic's `BaseModel` (metaclass conflict). This generator produces standalone Pydantic models that mirror every ROS interface, giving you:

- **JSON schema generation** for API documentation, validation, and code generation
- **Enum support** with `enumNames` for human-readable labels in JSON schemas
- **Serialization** via `model_dump()` / `model_dump_json()` / `model_validate()`
- **Custom validation** by subclassing and adding `Field()` constraints
- **Type safety** with standard Python type annotations

## Installation

```sh
cd your_workspace/src
git clone https://github.com/Greenroom-Robotics/rosidl_generator_pydantic.git
```

Build your workspace with `colcon build`. The generator registers itself as a `rosidl_generate_idl_interfaces` extension and runs automatically for any package that depends on it.

## Usage

Add `rosidl_generator_pydantic` as a build dependency so it runs during code generation:

**CMakeLists.txt:**
```cmake
find_package(rosidl_generator_pydantic REQUIRED)
```

**package.xml:**
```xml
<build_depend>rosidl_generator_pydantic</build_depend>
```

After building, import models from the `pydantic` subpackage of any ROS package:

```python
from std_msgs.pydantic.msg import Header, String
from geometry_msgs.pydantic.msg import Pose, Point
from my_package.pydantic.srv import AddTwoInts
```

## Examples

### Basic usage

```python
from std_msgs.pydantic.msg import String

# Instantiate with defaults or values
msg_model = String(data="hello world")

# Convert to a native ROS message
ros_msg = msg_model.to_msg()

# Convert back from a ROS message
msg_model = String.from_msg(ros_msg)

# JSON round-trip
json_str = msg_model.model_dump_json()
restored = String.model_validate_json(json_str)
```

### JSON schema generation

```python
from geometry_msgs.pydantic.msg import Twist

schema = Twist.model_json_schema()
# {
#   "properties": {
#     "linear": { "$ref": "#/$defs/Vector3" },
#     "angular": { "$ref": "#/$defs/Vector3" }
#   },
#   "$defs": {
#     "Vector3": {
#       "properties": {
#         "x": { "default": 0.0, "type": "number" },
#         "y": { "default": 0.0, "type": "number" },
#         "z": { "default": 0.0, "type": "number" }
#       }
#     }
#   }
# }
```

### Custom validation via subclassing

The generated models are designed to be subclassed. Override fields with stricter `Field()` definitions:

```python
import math
from pydantic import Field
from my_package.pydantic.msg import Attitude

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

# Validates at construction time
attitude = StrictAttitude(roll=0.5, pitch=0.1)  # ok
attitude = StrictAttitude(roll=10.0)             # raises ValidationError
```

### Enum support for constants

When a ROS message defines constants, the generator creates real Python enum classes. Constants are matched to fields by naming convention: a constant prefixed with the field's UPPER_CASE name is assigned to that field, and the prefix is stripped for the enum member name.

Given a message like:
```
# WindlassControl.msg
uint8 DIRECTION_OFF=0
uint8 DIRECTION_DOWN=1
uint8 DIRECTION_UP=2
uint8 direction
```

The generator produces:
```python
from enum import IntEnum

class Direction(IntEnum):
    OFF = 0
    DOWN = 1
    UP = 2

class WindlassControl(BaseModel):
    Direction: ClassVar[Type[Direction]] = Direction

    DIRECTION_OFF: ClassVar[int] = 0
    DIRECTION_DOWN: ClassVar[int] = 1
    DIRECTION_UP: ClassVar[int] = 2

    direction: Direction = Field(default=Direction.OFF)
```

Each enum is also a class attribute of its model, so import the model and use
`WindlassControl.Direction.UP`. Enum names can repeat across messages, so the generated
`msg` package does not export them.

The JSON schema includes `enumNames` alongside the enum values:
```json
{
  "$defs": {
    "Direction": {
      "enum": [0, 1, 2],
      "enumNames": ["OFF", "DOWN", "UP"],
      "type": "integer"
    }
  }
}
```

String constants work the same way, generating `str, Enum` classes:
```
# ModeSpeed.msg
string MODE_NONE="none"
string MODE_MANEUVER="maneuver"
string mode
```

Produces a `Mode(str, Enum)` with members `NONE = 'none'` and `MANEUVER = 'maneuver'`.

When constants can't be unambiguously matched to a field (e.g. multiple fields of the same type with no naming convention), they are kept as `ClassVar` constants without generating an enum.

### Services and actions

Services generate `Request` and `Response` models accessible as class attributes:

```python
from my_package.pydantic.srv import AddTwoInts

req = AddTwoInts.Request(a=1, b=2)
ros_req = req.to_msg()
```

## Generated output

For a ROS message like `geometry_msgs/msg/Vector3`, the generator produces:

```python
from __future__ import annotations
from pydantic import BaseModel, ConfigDict, Field
import geometry_msgs.msg

class Vector3(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    x: float = 0.0
    y: float = 0.0
    z: float = 0.0

    def to_msg(self) -> geometry_msgs.msg.Vector3:
        msg = geometry_msgs.msg.Vector3()
        msg.x = self.x
        msg.y = self.y
        msg.z = self.z
        return msg

    @classmethod
    def from_msg(cls, msg: geometry_msgs.msg.Vector3) -> Vector3:
        return cls(x=msg.x, y=msg.y, z=msg.z)
```

Integer fields include range constraints automatically:

```python
    status: int = Field(default=0, ge=0, le=255)  # uint8
```

Fields with matching constants use enum types instead:

```python
    direction: Direction = Field(default=0)  # IntEnum generated from constants
```

## License

Apache License 2.0
