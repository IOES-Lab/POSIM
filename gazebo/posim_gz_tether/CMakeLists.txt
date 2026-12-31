# Copyright 2026 POSIM contributors
# SPDX-License-Identifier: Apache-2.0
cmake_minimum_required(VERSION 3.18)
project(posim_gz_tether LANGUAGES CXX)

option(TETHERDYN_STANDALONE
  "Build and install the solver without Gazebo or ROS" OFF)
if(NOT EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/tetherdyn/CMakeLists.txt")
  message(FATAL_ERROR
    "Missing TetherDyn. From the POSIM root run "
    "git submodule update --init -- gazebo/posim_gz_tether/tetherdyn")
endif()

include(CTest)
if(TETHERDYN_STANDALONE)
  add_subdirectory(tetherdyn)
  return()
endif()

add_subdirectory(tetherdyn EXCLUDE_FROM_ALL)
get_directory_property(RUST_LIB DIRECTORY tetherdyn DEFINITION RUST_LIB)
find_package(ament_cmake REQUIRED)
find_package(gz-sim 10 REQUIRED)
find_package(gz-common 7 REQUIRED COMPONENTS graphics)
find_package(gz-transport 15 REQUIRED)
find_package(gz-plugin 4 REQUIRED COMPONENTS register)

if(BUILD_TESTING)
  set_property(TARGET tether_example PROPERTY EXCLUDE_FROM_ALL FALSE)
  find_package(Python3 REQUIRED COMPONENTS Interpreter)
  add_test(NAME playground_navigation
    COMMAND "${Python3_EXECUTABLE}" -B
      "${CMAKE_CURRENT_SOURCE_DIR}/tests/navigation.py")
endif()

add_library(TetherSystem SHARED src/TetherSystem.cc)
target_include_directories(TetherSystem PRIVATE tetherdyn/include)
add_dependencies(TetherSystem tether_rust)
target_compile_features(TetherSystem PRIVATE cxx_std_17)
target_link_libraries(TetherSystem PRIVATE
  "${RUST_LIB}" gz-sim::gz-sim gz-plugin::gz-plugin gz-transport::gz-transport
  gz-common::gz-common-graphics ${CMAKE_DL_LIBS})
if(BUILD_TESTING)
  add_test(NAME tether_plugin_load
    COMMAND "${Python3_EXECUTABLE}" -c
      "import ctypes, sys; ctypes.CDLL(sys.argv[1])"
      "$<TARGET_FILE:TetherSystem>")
endif()
install(TARGETS TetherSystem LIBRARY DESTINATION lib/${PROJECT_NAME})

add_executable(tunnel_server examples/bluerov2_playground/server.cc)
target_compile_features(tunnel_server PRIVATE cxx_std_17)
target_link_libraries(tunnel_server PRIVATE gz-sim::gz-sim)
install(TARGETS tunnel_server RUNTIME DESTINATION lib/${PROJECT_NAME})

add_library(IceSurvey SHARED examples/ice_survey/IceSurvey.cc)
target_compile_features(IceSurvey PRIVATE cxx_std_17)
target_link_libraries(IceSurvey PRIVATE
  gz-sim::gz-sim gz-transport::gz-transport gz-plugin::gz-plugin)
install(TARGETS IceSurvey LIBRARY DESTINATION lib/${PROJECT_NAME})
install(DIRECTORY examples DESTINATION share/${PROJECT_NAME}
  PATTERN "*.rs" EXCLUDE PATTERN "*.cc" EXCLUDE PATTERN "*.c" EXCLUDE
  PATTERN "__pycache__" EXCLUDE)
ament_environment_hooks(
  "${CMAKE_CURRENT_SOURCE_DIR}/hooks/${PROJECT_NAME}.dsv.in")
ament_package()
