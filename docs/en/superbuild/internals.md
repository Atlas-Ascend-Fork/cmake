<!-- -----------------------------------------------------------------------------------------------------------
 Copyright (c) 2026 Huawei Technologies Co., Ltd.
 This program is free software, you can redistribute it and/or modify it under the terms and conditions of
 CANN Open Software License Agreement Version 2.0 (the "License").
 Please refer to the License for details. You may not use this file except in compliance with the License.
 THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND, EITHER EXPRESS OR IMPLIED,
 INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT, MERCHANTABILITY, OR FITNESS FOR A PARTICULAR PURPOSE.
 See LICENSE in the root of the software repository for the full text of the License.
----------------------------------------------------------------------------------------------------------- -->

# superbuild Build Mechanisms

This document describes the design principles and workflow of the superbuild project. For the user guide, see [getting-started.md](getting-started.md).

## 1. Design Principles

### 1.1 Problem Background

The CANN ecosystem consists of multiple independent component repositories (runtime, metadef, ge, and more). Each repository can be compiled independently, but cross-repository dependency relationships exist in joint builds. Compiling each repository independently has the following problems:

- Dependency order requires manual maintenance
- Dependencies are compiled repeatedly
- host/device artifacts must be managed separately
- Packaging requires collecting artifacts across repositories

### 1.2 Design Goals

The superbuild project serves as a "meta-build" layer and solves the following problems:

1. **Automatic dependency resolution**: automatically computes the complete build dependency chain based on the `--pkgs` parameter and the dependency declarations in each repository's `version.cmake`
2. **Unified build entry**: one `build.sh` command compiles and packages all components
3. **host/device separation**: the host side is compiled directly, and the device side is cross-compiled through ExternalProject
4. **Artifact aggregation**: automatically collects the installation artifacts of all components and packs them uniformly

### 1.3 Core Design Decisions

| Decision | Reason |
|------|------|
| The host side uses `add_subdirectory` to incorporate each repository (instead of ExternalProject) | The repositories share the same CMake context, and targets can reference each other directly |
| The device side uses ExternalProject | Cross-compilation is needed, with a separate CMake process and toolchain |
| Dependencies are declared through `version.cmake` | Dependency information is bound to the component version, avoiding centralized maintenance |
| The `cann_all_targets` aggregate target | `EXCLUDE_FROM_ALL` provides precise control so that only the specified packages and their dependencies are compiled |

## 2. File Structure

```
superbuild/
├── CMakeLists.txt      # Host-side superbuild entry
├── config.cmake        # Package name → source directory mapping and component definitions
├── device/
│   └── CMakeLists.txt  # Device-side superbuild entry
└── libraries/
    └── .gitkeep        # Placeholder reserved for external repositories
```

### 2.1 Package Mapping (config.cmake)

Defines two mappings:

**Package name → source directory:** maps the package names specified by `--pkgs` to the actual source directories under `CANN_TOP_DIR`. For package names not defined in the mapping, the package name itself is used as the directory name by default.

**Package → component list:** defines the components contained in each package, used to distinguish `COMPONENT` at packaging time. A package can contain multiple components.

### 2.2 Custom Configuration

`build.sh --superbuild-config=<PATH>` specifies an additional configuration file loaded after the default `config.cmake`, used to override the default mappings or add new packages.

## 3. Host-side Build Flow

The host-side superbuild build proceeds through the following steps:

### Step 1: Initialization

Invokes `init_cann_superbuild_project` (with `PRODUCT_SIDE` set to `"host"`) to:

1. Resolve `CANN_CMAKE_DIR` (the root directory of this repository) and `CANN_TOP_DIR` (the parent directory of this repository, that is, the common parent directory of the component repositories)
2. Invoke `init_cann_project()` to set the common configuration: the C++17 standard, ccache, `CMAKE_MODULE_PATH`, and more
3. Load `superbuild/config.cmake` (the package mappings)
4. Compute the list of binary components

### Step 2: Set Global Variables

After initialization, the superbuild sets several global variables, the most important being the switch variables that control the **two build modes**.

#### Two Build Modes

The framework distinguishes the two modes through the `TOPLEVEL_PROJECT` variable:

| Mode | Trigger | `TOPLEVEL_PROJECT` | Typical Scenario |
|------|---------|-------------------|---------|
| Single-repo build | `PROJECT_SOURCE_DIR` is empty when `include(prepare.cmake)` runs | `ON` | Standalone compilation of a component repository |
| Multi-repo joint build | `PROJECT_SOURCE_DIR` is set when `include(prepare.cmake)` runs | `OFF` | superbuild joint build |

Decision logic in `prepare.cmake`:

```cmake
if(NOT PROJECT_SOURCE_DIR)
    set(TOPLEVEL_PROJECT ON)    # Single-repo build
else()
    set(TOPLEVEL_PROJECT OFF)   # Multi-repo joint build
endif()
```

#### Role of `TOPLEVEL_PROJECT`

`TOPLEVEL_PROJECT` controls whether the framework's public API functions execute. In a multi-repo joint build (`OFF`), some functions return early to avoid conflicting with the superbuild's centralized management:

| Function | Behavior When `TOPLEVEL_PROJECT OFF` | Reason |
|------|-------------------------------|------|
| `set_cann_cpack_config` | Configures packaging for requested packages in unified builds | Matches `BELONG_TO` or the component name against `CANN_PACKAGES` |
| `add_cann_device_project` | Returns directly | Device builds are managed uniformly by the superbuild's ExternalProject |
| `check_cann_pkg_build_deps` | Returns directly | Dependency checks are performed uniformly by the superbuild |
| `set_cann_subprj_package` | Runs only with the `SUPERBUILD` argument | The device entry point uses it to package subprojects together |
| `add_cann_third_party` | Runs only when `ENABLE_UNIFIED_BUILD` is set | In a joint build, third-party libraries are incorporated uniformly by the superbuild |
| `find_cann_package` | Looks up binary components and handles `ASC` and `asc` specially | Source builds provide the other targets |
| `init_cann_project` | Runs normally | Idempotency-protected; only the first of multiple calls takes effect |
| `set_cann_package` | Runs normally | Version declarations are needed in every mode |
| `set_cann_build_dependencies` | Runs normally | Dependency declarations are needed in every mode |
| `set_cann_run_dependencies` | Runs normally | Dependency declarations are needed in every mode |

#### `ENABLE_UNIFIED_BUILD`

`build.sh` sets `ENABLE_UNIFIED_BUILD=TRUE` for joint builds. This enables `add_cann_third_party()` and `set_cann_cpack_config()`. The latter checks the package named by `BELONG_TO`, falling back to the component name. It continues only if that name is in `CANN_PACKAGES`.

`find_cann_package()` checks dependencies separately. In a joint build it applies these rules in order.

1. If the component is in `CANN_BINARY_COMPONENTS` or `CANN_BINARY_COMPONENTS_ALL` is true, call `find_package()` with the original arguments.
2. Otherwise, for `ASC` or `asc`, add `CUSTOM_ASC_CMAKE_PATH` to `PATHS` and call `find_package()`.
3. For all other components, skip lookup and use the targets provided by the source build.

#### Other Global Variables

| Variable | Description |
|------|------|
| `BUILD_OPEN_PROJECT` | Marks the open-source build mode, passed through to the device build |
| `ENABLE_PACKAGE` | Packaging is on by default |

### Step 3: Dependency Resolution

#### Dependency Declaration Format

Each component repository declares build dependencies through `set_cann_build_dependencies` in its own `version.cmake`. For example, `hcomm/version.cmake`:

```cmake
set_cann_package(hcomm VERSION "9.1.0")

set_cann_build_dependencies(runtime "CUR_MAJOR_MINOR_VER")
set_cann_build_dependencies(metadef "CUR_MAJOR_MINOR_VER")
set_cann_build_dependencies(bisheng-compiler "CUR_MAJOR_MINOR_VER")
set_cann_build_dependencies(asc-devkit "CUR_MAJOR_MINOR_VER")
```

Each `set_cann_build_dependencies(dep "version_spec")` call appends the dependent package name and version constraint as a **pair** to the `CANN_VERSION_<pkg>_BUILD_DEPS` list, in the form `"runtime;9.1;metadef;9.1"`. Package names are then extracted with a stride of 2.

#### Recursive Resolution Process

`get_pkg_dependencies` invokes `do_get_pkg_dependencies` for a recursive breadth-first resolution. The algorithm is as follows:

1. For each package at the current level, reads its `version.cmake` and extracts the build dependency list
2. For each dependent package, checks the skip conditions:
   - Already in the result list `all_pkgs` (avoiding duplicates and cycles)
   - Already in the pending queue `pkgs_next` (avoiding duplicate enqueueing)
   - Belongs to the binary packages `CANN_BINARY_PACKAGES` (binary packages are not compiled; prebuilt artifacts are used directly)
   - `bisheng-compiler` (special handling; not involved in source compilation)
3. Dependencies that are not skipped are added to the next-level pending queue `pkgs_next`
4. Merges `pkgs_next` into the result list and recurses on `pkgs_next` until there are no new dependencies

#### Example

Assume the following dependency relationships among the component repositories:

```
runtime          (no dependencies)
metadef          → runtime
asc-devkit       → runtime
ge-executor      → metadef, runtime
hcomm            → runtime, metadef, bisheng-compiler, asc-devkit
```

Resolution process when `bash build.sh --pkgs=hcomm` is executed:

```
*Initial*:  CANN_PACKAGES = [hcomm]
       all_pkgs      = [hcomm]

*Level 1*: *process* [hcomm]
  *Reads hcomm/version.cmake* → BUILD_DEPS = [runtime, metadef, bisheng-compiler, asc-devkit]
  runtime          → *not skipped, added to pkgs_next*
  metadef          → *not skipped, added to pkgs_next*
  bisheng-compiler → *skipped (special handling)*
  asc-devkit       → *not skipped, added to pkgs_next*
  *Result*: all_pkgs = [hcomm, runtime, metadef, asc-devkit]
        pkgs_next = [runtime, metadef, asc-devkit]

*Level 2*: *process* [runtime, metadef, asc-devkit]
  runtime     → *no dependencies*
  metadef     → BUILD_DEPS = [runtime]  → *runtime is already in all_pkgs, skipped*
  asc-devkit  → BUILD_DEPS = [runtime]  → *runtime is already in all_pkgs, skipped*
  *Result*: *pkgs_next is empty, recursion ends*

*Final*: CANN_DEPEND_PACKAGES = [hcomm, runtime, metadef, asc-devkit]
```

After resolution, `CANN_DEPEND_PACKAGES` contains the target packages and all their indirect dependencies; later steps use it to incorporate source directories and set build targets.

#### Device Package Filtering

**`calc_device_packages`**: iterates `CANN_DEPEND_PACKAGES` and adds all packages that have a `cmake/device/` subdirectory to `DEVICE_CANN_DEPEND_PACKAGES`; among these, those that are target packages (in `CANN_PACKAGES`) are additionally added to `DEVICE_CANN_PACKAGES`. That is, `DEVICE_CANN_PACKAGES` ⊆ `DEVICE_CANN_DEPEND_PACKAGES`. `ge-executor`/`ge-compiler` are pure host-side packages (sharing the `ge` repository source directory with `dflow-executor`) and are skipped during the iteration, never appearing in either list. The two lists are used in step 7 to decide whether to start device cross-compilation.

Continuing the example: if `runtime` and `hcomm` have `cmake/device/` directories and `metadef` and `asc-devkit` do not:

```
DEVICE_CANN_DEPEND_PACKAGES = [hcomm, runtime]  (all packages with a device directory)
DEVICE_CANN_PACKAGES        = [hcomm]            (of which those that are target packages)
```

### Step 4: Device Build Switch

1. The superbuild saves the user's `ENABLE_BUILD_DEVICE` value in `CANN_SUPERBUILD_BUILD_DEVICE`. An unspecified value defaults to `TRUE`. `build.sh --build_host_only` explicitly passes `OFF`.
2. Before adding component directories, the superbuild sets `ENABLE_BUILD_DEVICE` to `FALSE` for subprojects to prevent duplicate cross-compilation.
3. The superbuild sets `SUPERBUILD_ENABLE_DEVICE` to true and starts the device build only if `CANN_SUPERBUILD_BUILD_DEVICE` is true and `DEVICE_CANN_PACKAGES` is nonempty. `calc_device_packages()` already excludes `ge-executor` and `ge-compiler`.

### Step 5: Incorporate Dependent Packages

The source directories of all dependent packages are incorporated into the current CMake project through `add_subdirectory`. `EXCLUDE_FROM_ALL` must **not** be used here, because CMake would then exclude the `install` commands, causing the installation artifacts of dependent packages to be missing.

### Step 6: Incorporate Target Packages and Set Build Targets

#### Problem

Step 5 incorporates all dependent packages through `add_subdirectory`, and step 6 incorporates the target packages. At this point, the CMake project contains all targets of **all packages**. CMake includes these targets in the `all` target by default, so `cmake --build build` compiles **all targets of all packages**, including targets in dependent packages that the target packages do not need at all (such as test targets and other components' targets).

#### Solution: `set_cann_all_targets`

The core idea has three steps:

**Step 1: collect the build targets of the target packages**

Scans the source directories of the packages specified by `--pkgs` and recursively collects all "real" build targets, filtering out `INTERFACE_LIBRARY` targets (which have no compile output) and targets already marked `EXCLUDE_FROM_ALL`:

```cmake
# get_build_targets_in_directory: recursively scans all targets under the directory and filters out
# INTERFACE_LIBRARY and EXCLUDE_FROM_ALL targets
foreach(pkg_dir IN LISTS pkg_dirs)
    get_build_targets_in_directory(pkg_targets ${CANN_TOP_DIR}/${pkg_dir})
    list(APPEND build_targets ${pkg_targets})
endforeach()
```

**Step 2: collect all targets in the entire build tree**

Starting from the superbuild project root directory, recursively scans all subdirectories incorporated through `add_subdirectory` and collects all "real" build targets (including those of the target packages, dependent packages, and the superbuild itself):

```cmake
get_build_targets_in_directory(all_targets "${CMAKE_SOURCE_DIR}")
```

**Step 3: mark all of them EXCLUDE_FROM_ALL, then create the aggregate target**

**All** targets collected in step 2 are marked `EXCLUDE_FROM_ALL` so that they leave the default `all` target. Then the `cann_all_targets` pseudo target (with the `ALL` property, still in `all`) is created to depend only on the build targets of the target packages collected in step 1:

```cmake
# All targets leave all, preventing redundant compilation
foreach(target IN LISTS all_targets)
    set_target_properties(${target} PROPERTIES EXCLUDE_FROM_ALL TRUE)
endforeach()

# cann_all_targets stays in all and pulls up only the target packages' targets
add_custom_target(cann_all_targets ALL)
if(build_targets)
    add_dependencies(cann_all_targets ${build_targets})
endif()
```

#### Why It Works

The key is CMake's semantics of `EXCLUDE_FROM_ALL`: the property only removes a target from the default `all` target; it **does not prevent the target from being compiled as a dependency of other targets**.

Build chain when `cmake --build build` is executed:

```
all (*default target*)
 └── cann_all_targets          ← *ALL property, stays in all*
      ├── target_pkg_target_a   ← *pulled up through add_dependencies*
      ├── target_pkg_target_b
      │    └── (link dependency) dep_pkg_target_x  ← *link dependency, compiled automatically*
      └── target_pkg_target_c

dep_pkg_target_y  ← *EXCLUDE_FROM_ALL with no target depending on it, not compiled*
dep_pkg_target_z  ← *same as above, not compiled*
```

- **Targets of the target packages**: although marked `EXCLUDE_FROM_ALL`, they are explicitly depended on by `cann_all_targets` through `add_dependencies`, so they are compiled
- **Linked targets in dependent packages**: compiled automatically as `target_link_libraries` dependencies of the target packages' targets
- **Unlinked targets in dependent packages**: `EXCLUDE_FROM_ALL` with nothing depending on them, not compiled

This way, `cmake --build build` compiles only the targets of the packages specified by `--pkgs` and their link dependencies, without redundantly compiling unrelated targets in dependent packages.

#### Directory Scanning Details

When recursing through subdirectories, `get_build_targets_in_directory` skips subdirectories with directory-level `EXCLUDE_FROM_ALL` set. This allows component repositories to keep their targets from being scanned and collected by setting `EXCLUDE_FROM_ALL` on directories such as tests in their own CMakeLists.txt.

### Step 7: Device Cross-compilation

When the device build is on, the device sub-build is started through `ExternalProject_Add`:

- **List passing**: ExternalProject does not support CMake lists (semicolon-separated); the list must be converted into a `::`-separated string and converted back to a list on the device side
- **Toolchain**: specifies `aarch64-hcc-toolchain.cmake` for cross-compilation
- **Parameter pass-through**: host-side build parameters are passed to the device build through `CMAKE_ARGS`
- **codemodel query**: creates the codemodel-v2 query file before configure, for IDEs to obtain build target information
- **Artifact aggregation**: device-side packaging artifacts (`device-<pkg>.tar.gz`) are registered into the corresponding host-side components through `install(FILES ...)` and automatically included when the host side packages

## 4. Device-side Build Flow

The device-side superbuild entry has a structure similar to but simpler than the host side. Main differences:

| Aspect | Host Side | Device Side |
|------|---------|-----------|
| `PRODUCT_SIDE` | `"host"` | `"device"` |
| Source directory suffix | None (incorporates `<pkg>` directly) | `cmake/device` (incorporates `<pkg>/cmake/device`) |
| Packaging | `set_cann_cpack_config` configures each component independently | `set_cann_subprj_package(SUPERBUILD)` packs uniformly |
| Artifact name | `cann-<component>_<version>_<platform>-<arch>.run` | `device-<pkg>.tar.gz` |

The device side specifies the subdirectory suffix through the third parameter `"cmake/device"` of `get_package_dirs`, so that the incorporated source directories become `<pkg>/cmake/device`.

## 5. host/device Build Relationship

```
build.sh --pkgs=npu-runtime
    │
    ├── *Creates build/ and build_out/ and writes build/.cmake/api/v1/query/codemodel-v2 (enables the CMake File API for IDEs/clangd)*
    │
    ▼
cmake -S "$BASEPATH/superbuild" -B "$BUILD_PATH" [CMake arguments]  ← *host-side configuration*
    │
    ├── init_cann_superbuild_project(PRODUCT_SIDE "host")
    ├── get_pkg_dependencies("npu-runtime") → CANN_DEPEND_PACKAGES
    ├── calc_device_packages() → DEVICE_CANN_PACKAGES
    ├── add_subdirectory(${CANN_TOP_DIR}/runtime)   ← *incorporates the runtime source*
    ├── set_cann_all_targets(...)                   ← *sets the precise build targets*
    │
    └── *[if the device build is needed]*
        ├── ExternalProject_Add(cann_device)        ← *starts the device sub-build*
        │   │
        │   ▼
        │   cmake -S superbuild/device -B build/device_build
        │   -DCMAKE_TOOLCHAIN_FILE=${DEVICE_TOOLCHAIN_FILE}
        │   -DTOOLCHAIN_DIR=${DEVICE_TOOLCHAIN_DIR}
        │       │
        │       ├── init_cann_superbuild_project(PRODUCT_SIDE "device")
        │       ├── add_subdirectory(${CANN_TOP_DIR}/runtime/cmake/device)
        │       └── set_cann_subprj_package(SUPERBUILD)
        │           → *artifact*: build/device_build/device-runtime.tar.gz
        │
        └── install(FILES .../device-runtime.tar.gz COMPONENT runtime)
                                                         ↑ *incorporated into this component when the host side packages*

cmake --build "$BUILD_PATH" "-j${THREAD_NUM}"    ← *default build command*
    │
    ├── *Compiles the host targets depended on by cann_all_targets*
    ├── *Runs the device sub-build if cann_device is configured*
    │
    ▼
cpack -B "$BUILD_PATH" --config "$BUILD_PATH/CPackConfig.cmake"  ← *standalone packaging*
    │
    └── *cpack packages* → build_out/cann-runtime_<version>_<platform>-<arch>.run
```

`--make-profiler <TOOL>` only replaces the build command with `<TOOL> -C "$BUILD_PATH" "-j${THREAD_NUM}"`. `-v` or `--verbose` appends `--verbose` to the default build command, or `VERBOSE=1` to the profiler command.

Configuration, build, and packaging run in order, and each step runs only after the previous one succeeds. If any step fails, `build.sh` exits with status code `1`. When troubleshooting a failure, check the command and its output in `execute command: … failed.`.

## 6. Key Variables

| Variable | Source | Description |
|------|------|------|
| `CANN_PACKAGES` | `build.sh --pkgs` | List of package names specified by the user for building |
| `CANN_DEPEND_PACKAGES` | Computed by `get_pkg_dependencies()` | Complete list of dependent packages (including indirect dependencies) |
| `DEVICE_CANN_PACKAGES` | Computed by `calc_device_packages()` | Target packages with a device directory (excluding ge-executor/ge-compiler) |
| `DEVICE_CANN_DEPEND_PACKAGES` | Computed by `calc_device_packages()` | Dependent packages with a device directory (excluding ge-executor/ge-compiler) |
| `CANN_SUPERBUILD_BUILD_DEVICE` | Saved by `superbuild/CMakeLists.txt` | Raw command-line value of `ENABLE_BUILD_DEVICE` (default TRUE) |
| `SUPERBUILD_ENABLE_DEVICE` | Determined by the host-side CMakeLists | Whether to start the device build |
| `CANN_TOP_DIR` | Resolved automatically by `init_cann_superbuild_project` | Common parent directory of the component repositories |
| `CANN_CMAKE_DIR` | Resolved automatically by `init_cann_superbuild_project` | Root directory of this repository |
| `PRODUCT_SIDE` | Parameter of `init_cann_superbuild_project` | `"host"` or `"device"` |
| `TOOLCHAIN_DIR` | `${ASCEND_INSTALL_PATH}/toolkit/toolchain/hcc` | hcc cross-compilation toolchain path (device side; overridden by `DEVICE_TOOLCHAIN_DIR`) |
| `DEVICE_TOOLCHAIN_DIR` | `build.sh --device-toolchain-dir` | Device-side compiler root directory; falls back to the `TOOLCHAIN_DIR` default when unspecified |
| `DEVICE_TOOLCHAIN_FILE` | `build.sh --device-toolchain` | Device-side `CMAKE_TOOLCHAIN_FILE`; falls back to the built-in `aarch64-hcc-toolchain.cmake` when unspecified |
| `EP_DEVICE_CANN_PACKAGES` | `::`-separated string | For ExternalProject pass-through |

## 7. Packaging Flow

### 7.1 Host-side Packaging

Each component repository calls `set_cann_cpack_config(component)` in its own CMakeLists.txt to configure CPack parameters. This function takes effect only when `TOPLEVEL_PROJECT` is `ON` or `ENABLE_UNIFIED_BUILD` is set.

Three package types are supported (`build.sh --pkg-type`):

| Type | CPack Generator | Artifact |
|------|----------------|------|
| `run` (default) | External (makeself) | `.run` self-extracting installation package |
| `rpm` | RPM | `.rpm` package |
| `deb` | DEB | `.deb` package |

### 7.2 Device-side Packaging

`set_cann_subprj_package(SUPERBUILD)` packs all device packages uniformly into a TGZ, producing `device-<pkg>.tar.gz`, which is registered into the corresponding components by the host side.

## 8. Extension Guide

### 8.1 Adding a New Build Package

Suppose you want to add a component repository named `newpkg`:

1. **Create the component repository directory**: create `newpkg/` under `CANN_TOP_DIR`, containing `CMakeLists.txt` and `version.cmake`

2. **(Optional) Add the directory mapping**: if the package name differs from the directory name, add it in `superbuild/config.cmake`:
   ```cmake
   set(CANN_PACKAGE_DIR_newpkg "newpkg")  # Can be omitted if the directory name is the same as the package name
   ```

3. **(Optional) Add the component mapping**: if the package contains multiple components:
   ```cmake
   set(CANN_PACKAGE_COMPONENTS_newpkg "comp_a" "comp_b")
   ```

4. **Declare dependencies in the component repository's `version.cmake`**:
   ```cmake
   set_cann_package(newpkg VERSION "8.0.0")
    set_cann_build_dependencies(runtime "8.0.0")
   ```

5. **Build**:
   ```bash
   bash build.sh --pkgs=newpkg
   ```

### 8.2 Adding a Device-side Build

Create a `cmake/device/` subdirectory in the component repository, containing the device-side `CMakeLists.txt`. `calc_device_packages()` detects this directory automatically and adds it to the device build list.

### 8.3 Debugging the superbuild

To view the complete cmake configuration command:

```bash
bash build.sh --pkgs=npu-runtime -v
```

To inspect the generated build system:

```bash
# View the dependency resolution result
grep "CANN_DEPEND_PACKAGES" build/CMakeCache.txt

# View the device build configuration
ls build/device_build/

# View the target list
cmake --build build --target help | grep cann
```

### 8.4 Using a Custom superbuild Configuration

```bash
bash build.sh --pkgs=npu-runtime --superbuild-config=/path/to/custom_config.cmake
```

The custom configuration file is loaded after `config.cmake` and can override package mappings or add new definitions.
