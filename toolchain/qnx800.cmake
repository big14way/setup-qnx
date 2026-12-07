# CMake toolchain file for QNX 8.0, for use after setup-qnx has put the SDP on PATH.
#   cmake -B build -DCMAKE_TOOLCHAIN_FILE=$SETUP_QNX_TOOLCHAIN
# The target architecture comes from SETUP_QNX_ARCH (x86_64 or aarch64le).
set(CMAKE_SYSTEM_NAME QNX)
set(CMAKE_SYSTEM_VERSION 8.0.0)

if(NOT DEFINED ENV{QNX_HOST} OR NOT DEFINED ENV{QNX_TARGET})
  message(FATAL_ERROR "QNX_HOST and QNX_TARGET are not set. Run setup-qnx first.")
endif()

set(_arch "$ENV{SETUP_QNX_ARCH}")
if(_arch STREQUAL "" OR _arch STREQUAL "x86_64")
  set(CMAKE_SYSTEM_PROCESSOR x86_64)
  set(_variant gcc_ntox86_64)
elseif(_arch STREQUAL "aarch64le")
  set(CMAKE_SYSTEM_PROCESSOR aarch64)
  set(_variant gcc_ntoaarch64le)
else()
  message(FATAL_ERROR "Unsupported SETUP_QNX_ARCH: ${_arch}")
endif()

set(CMAKE_C_COMPILER qcc)
set(CMAKE_C_COMPILER_TARGET ${_variant})
set(CMAKE_CXX_COMPILER q++)
set(CMAKE_CXX_COMPILER_TARGET ${_variant})

set(CMAKE_SYSROOT "$ENV{QNX_TARGET}")
set(CMAKE_FIND_ROOT_PATH "$ENV{QNX_TARGET}" "$ENV{QNX_TARGET}/${_arch}")
set(CMAKE_FIND_ROOT_PATH_MODE_PROGRAM NEVER)
set(CMAKE_FIND_ROOT_PATH_MODE_LIBRARY ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_INCLUDE ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_PACKAGE ONLY)
