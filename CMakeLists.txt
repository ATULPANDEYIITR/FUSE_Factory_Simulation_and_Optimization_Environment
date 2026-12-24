cmake_minimum_required(VERSION 3.20)
project(FUSE_Factory_Simulation_and_Optimization_Environment VERSION 1.0.0 LANGUAGES CXX)

add_executable(fuse_native main.cpp)
target_compile_features(fuse_native PRIVATE cxx_std_17)

if(MSVC)
    target_compile_options(fuse_native PRIVATE /W4 /permissive-)
else()
    target_compile_options(fuse_native PRIVATE -Wall -Wextra -Wpedantic -Wconversion)
endif()

enable_testing()
add_test(NAME native_self_test COMMAND fuse_native --self-test)
