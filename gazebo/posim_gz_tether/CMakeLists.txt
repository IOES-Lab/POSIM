# Copyright 2026 POSIM contributors
# SPDX-License-Identifier: Apache-2.0
cmake_minimum_required(VERSION 3.16)
project(posim_gz_tether LANGUAGES CXX)

option(TETHERDYN_STANDALONE
  "Build and install the solver without Gazebo or ROS" OFF)
find_program(CARGO_EXECUTABLE cargo REQUIRED)

set(RUST_TARGET_DIR "${CMAKE_CURRENT_BINARY_DIR}/cargo_target")
set(RUST_LIB "${RUST_TARGET_DIR}/release/libposim_gz_tether.a")
file(GLOB RUST_SOURCES CONFIGURE_DEPENDS src/*.rs)
add_custom_command(
  OUTPUT "${RUST_LIB}"
  COMMAND ${CARGO_EXECUTABLE} build --release --locked --offline
    --target-dir "${RUST_TARGET_DIR}"
  DEPENDS ${RUST_SOURCES} Cargo.toml Cargo.lock
  WORKING_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}"
  COMMENT "Building the Rust tether solver"
  VERBATIM)
add_custom_target(tether_rust ALL
  DEPENDS "${RUST_LIB}"
  COMMENT "Checking the tether solver archive")

if(TETHERDYN_STANDALONE)
  include(CTest)
  include(GNUInstallDirs)
  include(CMakePackageConfigHelpers)
  set(_td_cmake "${CMAKE_INSTALL_LIBDIR}/cmake/TetherDyn")
  configure_package_config_file(cmake/TetherDynConfig.cmake.in
    "${CMAKE_CURRENT_BINARY_DIR}/TetherDynConfig.cmake"
    INSTALL_DESTINATION "${_td_cmake}"
    PATH_VARS CMAKE_INSTALL_LIBDIR CMAKE_INSTALL_INCLUDEDIR)
  write_basic_package_version_file(
    "${CMAKE_CURRENT_BINARY_DIR}/TetherDynConfigVersion.cmake"
    VERSION 1.2.0 COMPATIBILITY ExactVersion)
  install(FILES
    "${CMAKE_CURRENT_BINARY_DIR}/TetherDynConfig.cmake"
    "${CMAKE_CURRENT_BINARY_DIR}/TetherDynConfigVersion.cmake"
    DESTINATION "${_td_cmake}")
  install(FILES "${RUST_LIB}"
    DESTINATION "${CMAKE_INSTALL_LIBDIR}" RENAME libtetherdyn.a)
  install(FILES include/tetherdyn.h DESTINATION "${CMAKE_INSTALL_INCLUDEDIR}")
else()
  find_package(ament_cmake REQUIRED)
  find_package(gz-sim 10 REQUIRED)
  find_package(gz-common 7 REQUIRED COMPONENTS graphics)
  find_package(gz-transport 15 REQUIRED)
  find_package(gz-plugin 4 REQUIRED COMPONENTS register)
endif()

if(BUILD_TESTING)
  enable_language(C)
  find_package(Threads REQUIRED)
  add_executable(tether_example examples/tetherdyn.c)
  add_dependencies(tether_example tether_rust)
  target_include_directories(tether_example PRIVATE include)
  target_compile_features(tether_example PRIVATE c_std_11)
  target_link_libraries(tether_example PRIVATE
    "${RUST_LIB}" Threads::Threads ${CMAKE_DL_LIBS} m)
  add_test(NAME tether_c_example COMMAND tether_example)
  add_test(NAME tether_slack
    COMMAND ${CARGO_EXECUTABLE} run --locked --offline --example slack
      --target-dir "${RUST_TARGET_DIR}" -- 0.01
    WORKING_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}")
  add_test(NAME tether_rust_tests
    COMMAND ${CARGO_EXECUTABLE} test --locked --offline
      --target-dir "${RUST_TARGET_DIR}"
    WORKING_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}")
endif()

if(TETHERDYN_STANDALONE)
  return()
endif()

if(BUILD_TESTING)
  find_package(Python3 REQUIRED COMPONENTS Interpreter)
  add_test(NAME playground_navigation
    COMMAND "${Python3_EXECUTABLE}" -B
      "${CMAKE_CURRENT_SOURCE_DIR}/tests/navigation.py")
endif()

add_library(TetherSystem SHARED src/TetherSystem.cc)
target_include_directories(TetherSystem PRIVATE include)
add_dependencies(TetherSystem tether_rust)
target_compile_features(TetherSystem PRIVATE cxx_std_17)
target_link_libraries(TetherSystem PRIVATE
  "${RUST_LIB}" gz-sim::gz-sim gz-plugin::gz-plugin gz-transport::gz-transport
  gz-common::gz-common-graphics ${CMAKE_DL_LIBS})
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
