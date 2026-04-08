find_package(rmw REQUIRED)

find_package(Python3 REQUIRED COMPONENTS Interpreter)

# Output into pydantic/ subdirectory so files install to {pkg}/pydantic/{msg|srv|action}/
set(_output_path
  "${CMAKE_CURRENT_BINARY_DIR}/rosidl_generator_pydantic/${PROJECT_NAME}/pydantic")
set(_generated_py_files "")

# list the file names of generated py files
foreach(_abs_idl_file ${rosidl_generate_interfaces_ABS_IDL_FILES})
  get_filename_component(_parent_folder "${_abs_idl_file}" DIRECTORY)
  get_filename_component(_parent_folder "${_parent_folder}" NAME)
  get_filename_component(_idl_name "${_abs_idl_file}" NAME_WE)
  string_camel_case_to_lower_case_underscore("${_idl_name}" _module_name)
  list(APPEND _generated_py_files
    "${_output_path}/${_parent_folder}/_${_module_name}.py")
endforeach()

# create __init__.py for the pydantic subpackage
file(MAKE_DIRECTORY "${_output_path}")
file(WRITE "${_output_path}/__init__.py" "")

# NOTE: create a list of directories that have one or more py files
# Also add `__init__.py` of each package directory to `_generated_py_files`
set(_generated_py_dirs "")
foreach(_generated_py_file ${_generated_py_files})
  get_filename_component(_parent_folder "${_generated_py_file}" DIRECTORY)
  set(_init_module "${_parent_folder}/__init__.py")
  list(FIND _generated_py_files "${_init_module}" _index)
  if(_index EQUAL -1)
    list(APPEND _generated_py_files "${_init_module}")

    string(LENGTH "${_output_path}" _length)
    math(EXPR _index "${_length} + 1")
    string(SUBSTRING "${_parent_folder}" ${_index} -1 _relative_directory)
    list(APPEND _generated_py_dirs "${_relative_directory}")
  endif()
endforeach()

# get a list of dependency files of idl files to set target_dependencies properly
set(_dependency_files "")
set(_dependencies "")
foreach(_pkg_name ${rosidl_generate_interfaces_DEPENDENCY_PACKAGE_NAMES})
  foreach(_idl_file ${${_pkg_name}_IDL_FILES})
    set(_abs_idl_file "${${_pkg_name}_DIR}/../${_idl_file}")
    normalize_path(_abs_idl_file "${_abs_idl_file}")
    list(APPEND _dependency_files "${_abs_idl_file}")
    list(APPEND _dependencies "${_pkg_name}:${_abs_idl_file}")
  endforeach()
endforeach()

set(target_dependencies
  "${rosidl_generator_pydantic_BIN}"
  ${rosidl_generator_pydantic_GENERATOR_FILES}
  "${rosidl_generator_pydantic_TEMPLATE_DIR}/_action.py.em"
  "${rosidl_generator_pydantic_TEMPLATE_DIR}/_idl.py.em"
  "${rosidl_generator_pydantic_TEMPLATE_DIR}/_imports.py.em"
  "${rosidl_generator_pydantic_TEMPLATE_DIR}/_msg.py.em"
  "${rosidl_generator_pydantic_TEMPLATE_DIR}/_srv.py.em"
  ${rosidl_generate_interfaces_ABS_IDL_FILES}
  ${_dependency_files})
foreach(dep ${target_dependencies})
  if(NOT EXISTS "${dep}")
    message(FATAL_ERROR "Target dependency '${dep}' does not exist")
  endif()
endforeach()

# write build arguments into a json, then pass the file to our script
set(generator_arguments_file "${CMAKE_CURRENT_BINARY_DIR}/rosidl_generator_pydantic__arguments.json")
rosidl_write_generator_arguments(
  "${generator_arguments_file}"
  PACKAGE_NAME "${PROJECT_NAME}"
  IDL_TUPLES "${rosidl_generate_interfaces_IDL_TUPLES}"
  ROS_INTERFACE_DEPENDENCIES "${_dependencies}"
  OUTPUT_DIR "${_output_path}"
  TEMPLATE_DIR "${rosidl_generator_pydantic_TEMPLATE_DIR}"
  TARGET_DEPENDENCIES ${target_dependencies}
)

if(NOT rosidl_generate_interfaces_SKIP_INSTALL)
  # Install the pydantic __init__.py for the pydantic subpackage
  install(FILES "${_output_path}/__init__.py"
    DESTINATION "${PYTHON_INSTALL_DIR}/${PROJECT_NAME}/pydantic"
  )

  foreach(_generated_py_dir ${_generated_py_dirs})
    install(DIRECTORY "${_output_path}/${_generated_py_dir}/"
      DESTINATION "${PYTHON_INSTALL_DIR}/${PROJECT_NAME}/pydantic/${_generated_py_dir}"
      PATTERN "*.py"
    )
  endforeach()
endif()

set(_target_suffix "__pydantic")

# NOTE: See https://github.com/ros2/rosidl/issues/124 and https://github.com/ros2/rosidl/pull/135 for the
# rationale behind the following logic. Use the same logic as the one in rosidl_python:
# https://github.com/ros2/rosidl_python/blob/5b9fe9cad6876e877cbbcf17950c47a9e753c6e6/rosidl_generator_py/cmake/rosidl_generator_py_generate_interfaces.cmake#L146-L155
set(_subdir "${CMAKE_CURRENT_BINARY_DIR}/${rosidl_generate_interfaces_TARGET}${_target_suffix}")
file(MAKE_DIRECTORY "${_subdir}")
file(READ "${rosidl_generator_pydantic_DIR}/custom_command.cmake" _custom_command)
file(WRITE "${_subdir}/CMakeLists.txt" "${_custom_command}")
add_subdirectory("${_subdir}" ${rosidl_generate_interfaces_TARGET}${_target_suffix})
set_property(
  SOURCE
  ${_generated_py_files}
  PROPERTY GENERATED 1)
