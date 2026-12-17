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

set(target_dir "${CMAKE_CURRENT_BINARY_DIR}/cargo_target")
set(archive "${target_dir}/release/libposim_gz_tether.a")
file(GLOB rust_sources CONFIGURE_DEPENDS src/*.rs)
add_custom_command(
  OUTPUT "${archive}"
  COMMAND ${CARGO_EXECUTABLE} build --release --locked --offline --target-dir "${target_dir}"
  DEPENDS ${rust_sources} Cargo.toml Cargo.lock
  WORKING_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}"
  VERBATIM)
add_custom_target(tether_rust DEPENDS "${archive}")

add_library(TetherSystem SHARED src/TetherSystem.cc)
add_dependencies(TetherSystem tether_rust)
target_compile_features(TetherSystem PRIVATE cxx_std_17)
target_link_libraries(TetherSystem PRIVATE
  "${archive}" gz-sim::gz-sim gz-plugin::gz-plugin gz-transport::gz-transport
  gz-common::gz-common-graphics ${CMAKE_DL_LIBS})
install(TARGETS TetherSystem LIBRARY DESTINATION lib/${PROJECT_NAME})
ament_environment_hooks("${CMAKE_CURRENT_SOURCE_DIR}/hooks/${PROJECT_NAME}.dsv.in")
if(BUILD_TESTING)
  add_test(NAME tether_rust_tests
    COMMAND ${CARGO_EXECUTABLE} test --locked --offline --target-dir "${target_dir}"
    WORKING_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}")
endif()
ament_package()
