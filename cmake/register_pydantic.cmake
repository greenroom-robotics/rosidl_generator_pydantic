macro(rosidl_generator_pydantic_extras BIN GENERATOR_FILES TEMPLATE_DIR)
  find_package(ament_cmake_core QUIET REQUIRED)
  # Ensures ROS Python message classes exist (needed for to_msg/from_msg references)
  find_package(rosidl_generator_py QUIET REQUIRED)

  ament_register_extension(
    "rosidl_generate_idl_interfaces"
    "rosidl_generator_pydantic"
    "rosidl_generator_pydantic_generate_interfaces.cmake")

  normalize_path(BIN "${BIN}")
  set(rosidl_generator_pydantic_BIN "${BIN}")

  set(rosidl_generator_pydantic_GENERATOR_FILES "")
  foreach(_generator_file ${GENERATOR_FILES})
    normalize_path(_generator_file "${_generator_file}")
    list(APPEND rosidl_generator_pydantic_GENERATOR_FILES "${_generator_file}")
  endforeach()

  normalize_path(TEMPLATE_DIR "${TEMPLATE_DIR}")
  set(rosidl_generator_pydantic_TEMPLATE_DIR "${TEMPLATE_DIR}")
endmacro()
