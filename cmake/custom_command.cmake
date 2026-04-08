add_custom_command(
  OUTPUT ${_generated_py_files}
  COMMAND ${PYTHON_EXECUTABLE} ${rosidl_generator_pydantic_BIN}
  --generator-arguments-file "${generator_arguments_file}"
  DEPENDS ${target_dependencies} ${rosidl_generate_interfaces_TARGET}
  COMMENT "Generating Pydantic models for ROS interfaces"
  VERBATIM
)

if(TARGET ${rosidl_generate_interfaces_TARGET}${_target_suffix})
  message(WARNING "Custom target ${rosidl_generate_interfaces_TARGET}${_target_suffix} already exists")
else()
  add_custom_target(
    ${rosidl_generate_interfaces_TARGET}${_target_suffix} ALL
    DEPENDS
    ${_generated_py_files}
  )
endif()
