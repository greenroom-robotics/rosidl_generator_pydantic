cmake_minimum_required(VERSION 3.5)

project(rosidl_generator_pydantic)

find_package(ament_cmake REQUIRED)
find_package(ament_cmake_python REQUIRED)
find_package(rosidl_cmake REQUIRED)

ament_export_dependencies(ament_cmake)
ament_export_dependencies(rmw)
ament_export_dependencies(rosidl_cmake)
ament_export_dependencies(rosidl_generator_py)

ament_index_register_resource("rosidl_generator_packages")

ament_python_install_package(${PROJECT_NAME})

ament_package(
  CONFIG_EXTRAS "cmake/register_pydantic.cmake"
    "rosidl_generator_pydantic-extras.cmake.in"
)

install(
  PROGRAMS bin/rosidl_generator_pydantic
  DESTINATION lib/rosidl_generator_pydantic
)
install(
  DIRECTORY cmake resource
  DESTINATION share/${PROJECT_NAME}
)

if(BUILD_TESTING)
  find_package(ament_cmake_pytest REQUIRED)
  ament_add_pytest_test(test_rosidl_generator_pydantic tests)
endif()
