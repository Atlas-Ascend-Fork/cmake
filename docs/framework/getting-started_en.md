<!-- -----------------------------------------------------------------------------------------------------------
 Copyright (c) 2026 Huawei Technologies Co., Ltd.
 This program is free software, you can redistribute it and/or modify it under the terms and conditions of
 CANN Open Software License Agreement Version 2.0 (the "License").
 Please refer to the License for details. You may not use this file except in compliance with the License.
 THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND, EITHER EXPRESS OR IMPLIED,
 INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT, MERCHANTABILITY, OR FITNESS FOR A PARTICULAR PURPOSE.
 See LICENSE in the root of the software repository for the full text of the License.
----------------------------------------------------------------------------------------------------------- -->

# Sub-package Integration and Standalone Build

This document is for CANN sub-package developers. It describes how to incorporate the cmake framework to obtain common build capabilities and how to build a sub-package standalone.

## When to Use

- During sub-package development, when only the current package needs to be compiled and other components do not need to be built jointly
- When debugging compilation problems of a single component
- When a single package needs to be verified in CI

When a sub-package is built standalone, `TOPLEVEL_PROJECT` is `ON`, and functions such as packaging, device cross-compilation, and dependency checks take effect.

## Integration Steps

### 1. Create fetch_cann_cmake.cmake

Paste the following code into `cmake/fetch_cann_cmake.cmake` in the sub-package repository to pull this repository through FetchContent. The sample code uses version `master-025` as an example. In actual use, obtain a specific version from [https://gitcode.com/cann/cmake/tags](https://gitcode.com/cann/cmake/tags), calculate the hash value of that version's archive using `sha256sum cmake-<tag>.tar.gz`, and replace the `URL_HASH SHA256` value in the example:
```cmake
if(NOT PROJECT_SOURCE_DIR)
    set(CANN_CMAKE_TAG "master-025")
    if(CANN_3RD_LIB_PATH AND IS_DIRECTORY "${CANN_3RD_LIB_PATH}/cann-cmake")
        include("${CANN_3RD_LIB_PATH}/cann-cmake/function/prepare.cmake")
    else()
        include(FetchContent)
        if(CANN_3RD_LIB_PATH AND EXISTS "${CANN_3RD_LIB_PATH}/cmake-${CANN_CMAKE_TAG}.tar.gz")
            FetchContent_Declare(
                cann-cmake
                URL "${CANN_3RD_LIB_PATH}/cmake-${CANN_CMAKE_TAG}.tar.gz"
                URL_HASH SHA256=1e8888249828083f059bdc9614ce09cdaefac8a682defe18b73b83cd45bde213
            )
        else()
            FetchContent_Declare(
                cann-cmake
                GIT_REPOSITORY https://gitcode.com/cann/cmake.git
                GIT_TAG        ${CANN_CMAKE_TAG}
                GIT_SHALLOW    TRUE
            )
        endif()
        FetchContent_GetProperties(cann-cmake)
        if(NOT cann-cmake_POPULATED)
            FetchContent_Populate(cann-cmake)
        endif()
        include("${cann-cmake_SOURCE_DIR}/function/prepare.cmake")
    endif()
endif()
```

> The `if(NOT PROJECT_SOURCE_DIR)` check ensures that when the sub-package is incorporated by the superbuild through `add_subdirectory` (`PROJECT_SOURCE_DIR` is set), FetchContent is skipped and the framework already loaded by the superbuild is reused.

### 2. Incorporate and Initialize in CMakeLists.txt

```cmake
cmake_minimum_required(VERSION 3.16)
include(cmake/fetch_cann_cmake.cmake)
project(runtime)

init_cann_project()
```

Key order: `include` comes before `project()`, and `init_cann_project()` comes after `project()`.

- **`include` before `project()`**: the framework uses whether `PROJECT_SOURCE_DIR` is empty to distinguish standalone builds from multi-repo joint builds. Before `project()`, the variable is empty and the framework identifies a standalone build. If it is placed after `project()`, the variable has been set and the framework misidentifies a multi-repo joint build, causing functions such as packaging, device build, and dependency checks to be skipped.
- **`init_cann_project()` after `project()`**: this function sets C++17, ccache, and more, and requires built-in variables initialized by `project()` (such as `CMAKE_SOURCE_DIR` and `CMAKE_SYSTEM_PROCESSOR`) to be ready.

### 3. Call Public APIs

After initialization, you can call the public APIs provided by the framework in CMakeLists.txt. See [public-api.md](public-api_en.md).

## What init_cann_project() Does

`init_cann_project()` performs the following initialization:

| Operation | Description |
|------|------|
| Sets the C++17 standard | `CMAKE_CXX_STANDARD 17`, `CMAKE_CXX_EXTENSIONS OFF` |
| Enables ccache | `ENABLE_CCACHE` defaults to `TRUE`; ccache is detected automatically and set as the compiler launcher |
| `__FILE__` path remapping | Effective only for single-repo builds and `ENABLE_UNIFIED_BUILD` joint builds: when the compiler supports it, `-fmacro-prefix-map` is injected through `intf_pub_base` (effective for targets linking the intf_pub family; compatible with Make/Ninja/PCH) and relative paths are output (a relative-form prefix is also injected per generator for compatibility with the case where paths are rewritten into `../../` form after ccache sets `CCACHE_BASEDIR`: Ninja works with any CMake version, and Make requires CMake 3.24+; with Make + CMake < 3.24, `__FILE__` still carries `../..`). The remap root can be overridden with `CANN_FILE_REMAP_ROOT`; with gcc 7.x or an old-framework joint build, the legacy Make rule override is restored (no remapping under Ninja, silent), and PCH is left untouched |
| Sets installation path variables | `INSTALL_LIBRARY_DIR`, `INSTALL_RUNTIME_DIR`, and more |
| Resolves the CANN package path | `ASCEND_INSTALL_PATH` ← `ASCEND_CANN_PACKAGE_PATH` |
| Sets the default third-party library path | `CANN_3RD_LIB_PATH` defaults to `${CMAKE_SOURCE_DIR}/third_party` |
| Adds the CMake module path | the `PREPEND_MODULE_PATH` parameter adds `modules/` to `CMAKE_MODULE_PATH` |
| Detects the target architecture | `TARGET_ARCH` is set to `x86_64` or `aarch64` |

This macro is idempotency-protected (`CANN_PROJECT_INITED`); in a joint build, only the first of multiple calls takes effect.

## Environment Variables

| Variable | Required | Description |
|------|------|------|
| `ASCEND_CANN_PACKAGE_PATH` | Yes | CANN package installation path (for example, `/usr/local/Ascend/cann`) |
| `CANN_3RD_LIB_PATH` | No | Third-party library path, defaults to `${CMAKE_SOURCE_DIR}/third_party` |
| `ENABLE_OPEN_SRC` | No | Open-source build mode flag, set to `TRUE` |

## Build Commands

```bash
# Configure
cmake -B build \
    -DENABLE_OPEN_SRC=TRUE \
    -DCMAKE_BUILD_TYPE=Release \
    -DASCEND_CANN_PACKAGE_PATH=/usr/local/Ascend/cann

# Build
cmake --build build -j8

# Install (optional)
cmake --install build --prefix /path/to/install
```

For single-configuration generators, the build type is specified through `CMAKE_BUILD_TYPE`. When CMake is used directly for standalone configuration, the framework does not set a default value for this variable, so it is recommended that you specify it explicitly in the first configuration; the multi-repo joint build entry `build.sh` passes in `Release` by default.

```bash
# Release
cmake -B build -DCMAKE_BUILD_TYPE=Release ...

# Debug
cmake -B build -DCMAKE_BUILD_TYPE=Debug ...
```

Common options:

| CMake Variable | Description | Default Value |
|-----------|------|--------|
| `ENABLE_OPEN_SRC` | Open-source build mode | `FALSE` |
| `ENABLE_CCACHE` | Enables ccache | `TRUE` |
| `ENABLE_ASAN` | Enables AddressSanitizer | `FALSE` |
| `ENABLE_GCOV` | Enables code coverage | `FALSE` |
| `ENABLE_STRICT_WARNINGS` | Enables enhanced warnings (must be set before the first include of `intf_pub`) | `FALSE` |
| `USE_CXX11_ABI` | Overrides the CXX11 ABI setting (host defaults to `0`, device defaults to `1`) | Automatic |
| `CMAKE_BUILD_TYPE` | Build type (single-configuration generators) | Determined by the component project, toolchain, or CMake initialization rules; not set by the framework |

## Host-side and Device-side Builds

By default, a sub-package builds only the host side. If device-side compilation is involved, add the device build as follows.

### Add the Device Entry (Optional)

If the sub-package involves device-side compilation, create a `cmake/device/` subdirectory under the sub-package repository root as the device build entry, and call `add_cann_device_project(component)` in the repository's CMakeLists.txt to register the device project. This function starts a separate cross-compilation process through ExternalProject and incorporates the CMakeLists.txt under `cmake/device/`.

### Trigger the Device Build

`ENABLE_BUILD_DEVICE` controls whether the device build runs. It is on by default and can be skipped with `-DENABLE_BUILD_DEVICE=FALSE`.

```bash
cmake -B build \
    -DENABLE_OPEN_SRC=TRUE \
    -DASCEND_CANN_PACKAGE_PATH=/usr/local/Ascend/cann \
    -DENABLE_BUILD_DEVICE=TRUE

cmake --build build -j8
```

### Differences Between host and device Builds

| Aspect | host | device |
|------|------|--------|
| Toolchain | System default GCC | hcc cross-compilation toolchain |
| `PRODUCT_SIDE` | `host` (or not set) | `device` |
| ABI | `_GLIBCXX_USE_CXX11_ABI=0` | `_GLIBCXX_USE_CXX11_ABI=1` |
| Source directory | `<pkg>/` | `<pkg>/cmake/device/` |

## Environment Dependencies

For the minimum version requirements of tools such as CMake, GCC, and Python, see [Environment Requirements](../requirements_en.md).

For joint compilation of multiple repositories, see [superbuild/getting-started.md](../superbuild/getting-started_en.md).
