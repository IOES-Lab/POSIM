# Copyright 2026 POSIM contributors
# SPDX-License-Identifier: Apache-2.0
cmake_minimum_required(VERSION 3.16)
project(posim_gz_tether LANGUAGES CXX)

find_package(ament_cmake REQUIRED)
find_package(gz-sim 10 REQUIRED)
find_package(gz-common 7 REQUIRED COMPONENTS graphics)
find_package(gz-transport 15 REQUIRED)
find_package(gz-plugin 4 REQUIRED COMPONENTS register)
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
add_custom_target(tether_rust
  DEPENDS "${RUST_LIB}"
  COMMENT "Checking the tether solver archive")

add_library(TetherSystem SHARED src/TetherSystem.cc)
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
  PATTERN "*.cc" EXCLUDE PATTERN "__pycache__" EXCLUDE)
ament_environment_hooks(
  "${CMAKE_CURRENT_SOURCE_DIR}/hooks/${PROJECT_NAME}.dsv.in")
if(BUILD_TESTING)
  add_test(NAME tether_rust_tests
    COMMAND ${CARGO_EXECUTABLE} test --locked --offline
      --target-dir "${RUST_TARGET_DIR}"
    WORKING_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}")
endif()
ament_package()
