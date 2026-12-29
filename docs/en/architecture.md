<!-- -----------------------------------------------------------------------------------------------------------
 Copyright (c) 2026 Huawei Technologies Co., Ltd.
 This program is free software, you can redistribute it and/or modify it under the terms and conditions of
 CANN Open Software License Agreement Version 2.0 (the "License").
 Please refer to the License for details. You may not use this file except in compliance with the License.
 THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND, EITHER EXPRESS OR IMPLIED,
 INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT, MERCHANTABILITY, OR FITNESS FOR A PARTICULAR PURPOSE.
 See LICENSE in the root of the software repository for the full text of the License.
----------------------------------------------------------------------------------------------------------- -->

# Overall Architecture

## Repository Positioning

The cmake repository is the common build framework of the CANN ecosystem. It provides unified compilation, packaging, and installation capabilities for all CANN component repositories (runtime, metadef, ge, and more). It does not produce runnable artifacts itself; instead, it is referenced by component repositories as build infrastructure.

## Module Layering

```
┌─────────────────────────────────────────────────────────────┐
│                    *CANN component ecosystem*               │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐     │
│  │ runtime  │  │ metadef  │  │  hcomm   │  │   ...    │     │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └────┬─────┘     │
│       │             │             │             │           │
│       └─────────────┴──────┬──────┴─────────────┘           │
│                            ▼                                │
│                   ┌─────────────────┐                       │
│                   │      cmake      │  ← *this repository*  │
│                   └─────────────────┘                       │
└─────────────────────────────────────────────────────────────┘
```

Internally, this repository is divided into four layers by responsibility:

### Build Entry Layer

| Path | Responsibility |
|------|------|
| `build.sh` | Build entry script for joint compilation of multiple repositories; parses arguments and then invokes cmake for configuration and compilation |
| `superbuild/CMakeLists.txt` | cmake entry script of the superbuild; schedules host and device builds and coordinates joint compilation of multiple repositories |
| `superbuild/device/CMakeLists.txt` | Device-side superbuild project, triggered through ExternalProject |
| `superbuild/config.cmake` | Package name-to-source directory mapping and component definitions |

### Framework Core Layer

| Path | Responsibility |
|------|------|
| `function/prepare.cmake` | Common API definitions, referenced by both component repositories and the superbuild |
| `function/function.cmake` | Superbuild initialization, dependency resolution, and target filtering |
| `intf_pub/intf_pub_linux.cmake` | Shared compile/link options: security hardening, sanitizers, ABI |
| `toolchain/aarch64-hcc-toolchain.cmake` | Device cross-compilation toolchain (aarch64 through hcc) |
| `modules/Find<dep>.cmake` | CMake find modules, added to the search path through `PREPEND_MODULE_PATH` |

### Third-Party Dependency Layer

| Path | Responsibility |
|------|------|
| `third_party/<name>.cmake` | Third-party library build scripts (abseil, boost, grpc, protobuf, and more), incorporated through `add_cann_third_party(name)` |

### Script Tool Layer

| Path | Responsibility |
|------|------|
| `scripts/package/` | Python packaging logic + pytest tests, invoked at the CMake `package` stage |
| `scripts/version/` | Version information generation and build dependency checks |
| `scripts/sign/` | Code signing scripts |
| `scripts/signtool/` | Image packing/extraction/ESBC header tools |
| `scripts/install/` | Installation scripts, shipped in packages |
| `scripts/build_analysis/` | IWYU log parser for header dependency analysis |

## Core Concepts

### CANN_TOP_DIR

The common parent directory of all CANN component repositories. It is resolved automatically through relative paths in this repository:

- Host side: `CANN_TOP_DIR` = parent directory of the cmake repository
- Device side: because the device build starts from `superbuild/device/`, resolving `CANN_CMAKE_DIR` requires going back one more level (`../..`); `CANN_TOP_DIR` is still the parent directory of the cmake repository

During package dependency resolution, the version and dependency declarations of each package are read from `${CANN_TOP_DIR}/${pkg_dir}/version.cmake`. The package name-to-directory mapping is defined in `superbuild/config.cmake`.

### Two Integration Modes

The framework distinguishes two usage scenarios through the `TOPLEVEL_PROJECT` variable:

| Mode | TOPLEVEL_PROJECT | Trigger | Behavior |
|------|-----------------|----------|------|
| Single-repo build | `ON` | In the component repository's `CMakeLists.txt`, `include(fetch_cann_cmake.cmake)` comes before `project()`, and `PROJECT_SOURCE_DIR` is empty | Functions such as packaging, device build, and dependency checks take effect directly |
| Multi-repo joint build | `OFF` | In `superbuild/CMakeLists.txt`, `project()` comes before `include`, and `PROJECT_SOURCE_DIR` is set | The superbuild coordinates device builds. Each public API checks its own conditions |

The decision is based on whether `PROJECT_SOURCE_DIR` is set when `include(prepare.cmake)` runs: an empty value means no `project()` call has occurred yet, indicating the single-repo build mode; a set value means `project()` has been called, indicating the multi-repo joint build mode.

In a joint build, `ENABLE_UNIFIED_BUILD` enables component packaging configuration and third-party library integration. Dependency lookup has separate conditions. See [Superbuild internals](superbuild/internals.md).

### host/device Dual Builds

CANN components are divided into host and device parts, with separate build processes:

- **Host build**: directly incorporates the main CMakeLists.txt of each component repository through `add_subdirectory` in `superbuild/CMakeLists.txt`
- **Device build**: starts a separate CMake process through `ExternalProject_Add`, cross-compiles using `toolchain/aarch64-hcc-toolchain.cmake`, and incorporates the `cmake/device/` subdirectory of each component repository

The `PRODUCT_SIDE` variable (`host` / `device`) controls the current build side and affects source directory selection and compile options.

### Dependency Resolution

`build.sh --pkgs=npu-runtime,asc-devkit` specifies the packages to build. The framework recursively resolves the build dependency declarations in each package's `version.cmake` and automatically pulls in all dependent packages:

```
get_pkg_dependencies("npu-runtime")
  → *Reads ${CANN_TOP_DIR}/runtime/version.cmake*
  → *Obtains the build dependency list of the package*
  → *Recursively resolves each dependent package*
  → *Stores the result in CANN_DEPEND_PACKAGES*
```

For the detailed resolution process and examples, refer to [superbuild/internals.md](superbuild/internals.md).

### Public APIs

Functions in `function/prepare.cmake` are the framework's public APIs and are called from the CMakeLists.txt of component repositories:

| Function | Purpose |
|------|------|
| `init_cann_project()` | Initializes the project and sets C++17, ccache, module paths, and more |
| `set_cann_package(name)` | Declares the package name and version |
| `set_cann_build_dependencies(pkg dep)` | Declares build dependencies |
| `set_cann_run_dependencies(pkg dep)` | Declares run dependencies |
| `set_cann_cpack_config(component)` | Configures CPack packaging parameters |
| `add_cann_third_party(name)` | Incorporates a third-party library build script |
| `find_cann_package(name)` | Calls `find_package` in single-repo builds. Joint builds look up binary components and handle search paths for `ASC` and `asc` |
| `generate_cann_stub_library(name)` | Generates a stub library |
| `cann_pack_targets_and_files()` | Packs target files and regular files |
| `gen_cann_version_header(pkg)` | Generates the version header file |
| `add_cann_sign_file()` | Adds code signing |

Changing the signature or behavior of these functions is a cross-repo breaking change.

### Compile Option Conventions

`intf_pub/intf_pub_linux.cmake` defines global compile options:

- **Security hardening**: `-fstack-protector-strong`, `-fPIC`, `-Wall -Wextra`
- **Sanitizers**: ASan/TSan/UBSan, controlled through `ENABLE_ASAN`/`ENABLE_TSAN`/`ENABLE_UBSAN`
- **Strict warnings**: `-Wformat=2`/`-Wduplicated-cond`/`-Wlogical-op` and more, controlled through `ENABLE_STRICT_WARNINGS` (off by default). The variable must be set before `intf_pub` is included for the first time to take effect
- **ABI**: `CANN_CXX11_ABI` is computed once in `init_cann_project()` (`function/prepare.cmake`) and shared by `intf_pub` and third-party libraries. Host defaults to `_GLIBCXX_USE_CXX11_ABI=0` (old ABI), device defaults to `1`, and `USE_CXX11_ABI` overrides both
- **`__FILE__` path remapping** (effective only for single-repo `TOPLEVEL_PROJECT` and new-framework joint builds with `ENABLE_UNIFIED_BUILD`; old-framework joint builds fall back to the legacy behavior, which is unchanged): `init_cann_project()` probes `-fmacro-prefix-map` support at configure time (`check_c(XX)_compiler_flag`, result cached; all enabled C/CXX languages must support it). If supported, the prefix-map options are handed over through `CANN_FILE_REMAP_FLAGS` to `intf_pub_linux.cmake`, which attaches them to `intf_pub_base` (works with both Make and Ninja; `__FILE__` outputs paths relative to the source tree and is compatible with CMake PCH; effective only for targets linking the intf_pub family). The remap root is computed automatically by default (single-repo = repository root, joint build = `CANN_TOP_DIR`; `CMAKE_BINARY_DIR` is appended in both cases), and the cache variable `CANN_FILE_REMAP_ROOT` (semicolon-separated multiple roots) overrides the automatic source root entirely. After ccache is enabled with `CCACHE_BASEDIR` set, ccache rewrites paths such as source files and `-I` to paths relative to the compilation cwd (Make first cds into each subdirectory target's own binary directory before compiling, while Ninja always stays at the build root), producing paths like `../../../<pkg>/src/a.cc` that never match an absolute prefix. Therefore, a relative-form prefix is appended per generator: for Ninja, the compilation cwd is always the build root, so the prefix relative to `CMAKE_BINARY_DIR` is computed directly at configure time (any CMake version); for Make, each target is compiled after cd into its own binary directory, so with CMake 3.24+ the prefix is computed at generate time through `$<PATH:RELATIVE_PATH>` based on the consuming target's `BINARY_DIR`. When multiple maps overlap, GCC takes the last match; both absolute prefixes and relative prefixes are sorted so that shorter ones come first. Known limitations: with the Make generator and CMake < 3.24, no relative prefix can be generated, so in the ccache scenario above `__FILE__` still carries `../..`; generated source files inside a target's own directory contain no `../` segment after rewriting (for example, `CMakeFiles/<tgt>.dir/x.pb.cc`) and keep that form; when the flag is unsupported (gcc 7.x) or in an old-framework joint build, the legacy compile-rule override is restored (under the Make generator, `-D__FILE__` with the basename is injected through `CMAKE_C(XX)_COMPILE_OBJECT`; under Ninja, no remapping is performed; both silently), and PCH is left untouched (same as the legacy behavior). Device-side compilers are all newer than gcc 7 and always take the prefix-map path, and the toolchain file no longer overrides compile rules

### C++ Standard

C++17 (`CMAKE_CXX_STANDARD 17`, `CMAKE_CXX_EXTENSIONS OFF`), set in `init_cann_project`.

### ccache

Enabled by default (`ENABLE_CCACHE` defaults to `TRUE`); `ccache` is detected automatically and set as the compiler launcher.

After `CCACHE_BASEDIR` is set, ccache rewrites absolute paths under it to paths relative to the compilation cwd, and `__FILE__` remapping relies on the generator-specific relative-form prefixes to match (the Make generator requires CMake 3.24+). With the Make generator and CMake < 3.24, `__FILE__` carries `../..` (see Compile Option Conventions above).
