<!-- -----------------------------------------------------------------------------------------------------------
 Copyright (c) 2026 Huawei Technologies Co., Ltd.
 This program is free software, you can redistribute it and/or modify it under the terms and conditions of
 CANN Open Software License Agreement Version 2.0 (the "License").
 Please refer to the License for details. You may not use this file except in compliance with the License.
 THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND, EITHER EXPRESS OR IMPLIED,
 INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT, MERCHANTABILITY, OR FITNESS FOR A PARTICULAR PURPOSE.
 See LICENSE in the root of the software repository for the full text of the License.
----------------------------------------------------------------------------------------------------------- -->

# Joint Compilation User Guide

This document is for build/release engineers. It describes how to use `build.sh` for joint compilation of multiple repositories.

## Environment Preparation

### 1. Repository Layout

This repository and the CANN component repositories must be under the same parent directory:

```
CANN_TOP_DIR/                     ← *parent directory (CANN_TOP_DIR)*
├── cmake/                        ← *this repository*
├── runtime/                      ← *CANN runtime component*
├── metadef/                      ← *CANN metadef component*
├── ge/                           ← *CANN ge component*
└── ...                           ← *other components*
```

`CANN_TOP_DIR` is resolved automatically as the parent directory of this repository during framework initialization; no manual setup is required.

### 2. CANN Package (Optional)

The CANN package needs to be installed only when device cross-compilation is involved, to provide the hcc cross-compilation toolchain. Specify the path through `ASCEND_CANN_PACKAGE_PATH`:

- Default lookup order:
  1. The `--cann_path` / `-p` parameter
  2. The `ASCEND_HOME_PATH` environment variable
  3. The parent directory of the `ASCEND_OPP_PATH` environment variable
  4. `~/Ascend/cann` (non-root users)
  5. `/usr/local/Ascend/cann` (root users)

If you need only the host-side build (such as `--build_host_only`), the CANN package does not need to be installed.

### 3. Build Tools

For the minimum versions of tools such as CMake, GCC, and Python, and the Shell requirements of `build.sh`, see [Environment Requirements](../requirements_en.md).

## Build Commands

```bash
# --pkgs is a required parameter; package names are comma-separated
bash build.sh --pkgs=<PACKAGES> [-j<N>] [-v] [--pkg-type=run|rpm|deb] [--build-type=Release|Debug]
```

### Examples

```bash
# Build the runtime package
bash build.sh --pkgs=npu-runtime

# Build runtime and asc-devkit with 16 threads and verbose output
bash build.sh --pkgs=npu-runtime,asc-devkit -j16 -v

# Build an rpm package
bash build.sh --pkgs=npu-runtime --pkg-type=rpm

# Build deb and rpm packages at the same time
bash build.sh --pkgs=npu-runtime --pkg-type=deb,rpm

# Build run, deb, and rpm packages at the same time
bash build.sh --pkgs=npu-runtime --pkg-type=all

# Debug build
bash build.sh --pkgs=npu-runtime --build-type=Debug

# Build only the host side, skipping device cross-compilation
bash build.sh --pkgs=npu-runtime --build_host_only
```

### Parameter Description

| Parameter | Description | Default Value |
|------|------|--------|
| `--pkgs=<PACKAGES>` | **Required**. Package names to build, comma-separated | — |
| `-j<N>` | Number of build threads | CPU cores |
| `-v` / `--verbose` | Shows full compile commands | Off |
| `--build-type=<TYPE>` | Build type: `Release` / `Debug` | `Release` |
| `--pkg-type=<TYPE>` | Package type: `run` / `rpm` / `deb` / `deb,rpm` / `all` | `run` |
| `--build_host_only` | Builds only the host side, skipping device cross-compilation | Off |
| `--asan` | Enables AddressSanitizer | Off |
| `--cov` | Enables code coverage | Off |
| `-p` / `--cann_path` | Specifies the CANN package installation path | Auto-detected |
| `--cann_3rd_lib_path` | Third-party library path | `./output/third_party` |
| `--cann-version=<VERSION>` | Specifies the unified CANN version, overriding the version in the component repository's `version.cmake` (passed in as `CANN_UNIFIED_VERSION`) | None |
| `--binary-pkgs=<PACKAGES>` | Uses the binary artifacts of the specified packages instead of compiling them | — |
| `--enable-sign` | Enables code signing | Off |
| `--sign-script <PATH>` | Specifies the signing script path | Built-in default |
| `--superbuild-config=<PATH>` | Custom superbuild configuration file | None |
| `--rule-launch <TOOL>` | Sets the compiler and linker launch rules | None |
| `--make-profiler <TOOL>` | Runs the build step with the specified tool, while the configure and package steps run as usual | None |
| `--cmake-extra-args <ARGS>` | Additional arguments passed to the cmake project; each item must use `KEY=VALUE`, where the key cannot be empty but the value can. Separate multiple items with commas, for example `--cmake-extra-args ENABLE_BUILD_DEVICE=OFF,USE_CXX_API=1` | None |
| `--host-toolchain=<PATH>` | Specifies the host-side `CMAKE_TOOLCHAIN_FILE` | None |
| `--host-toolchain-dir=<PATH>` | Specifies the host-side `TOOLCHAIN_DIR` (the compiler root directory referenced inside the toolchain file) | None |
| `--device-toolchain=<PATH>` | Specifies the device-side `CMAKE_TOOLCHAIN_FILE` | Built-in `aarch64-hcc-toolchain.cmake` |
| `--device-toolchain-dir=<PATH>` | Specifies the device-side `TOOLCHAIN_DIR` (the compiler root directory referenced inside the toolchain file) | `${ASCEND_INSTALL_PATH}/toolkit/toolchain/hcc` |

The `repository_url` / `commit_id` fields of `version.info` are collected automatically by the producer script at build time: by default, `origin` and HEAD are taken from the component repository's git, with URL normalization (conversion to https, credential stripping, and `.git` removal) and `commit_id` lowercasing. For special scenarios (where the information source differs from a normal git repository), a user-defined producer script can be hooked in through `--cmake-extra-args CANN_REPO_INFO_GEN_SCRIPT=/abs/path/producer.py` (use an **absolute path**: relative paths are normalized against `CMAKE_SOURCE_DIR` and are easily confused with the build.sh execution directory); when the component repository's standalone `build.sh` has no pass-through parameters, you can `export CANN_REPO_INFO_GEN_SCRIPT=/abs/path/producer.py` (priority: `-D` > environment variable).

The `release_channel` field of `version.info` identifies the release channel (weekly family/pre-release family/official): development/weekly pipelines must set `CANN_RELEASE_CHANNEL=weekly` (or nightly) explicitly; pre-release and official versions are derived automatically from the `Version` suffix or the default, so the pipelines need no changes; the freshness check of development artifacts depends on this field (see `check_cann_pkg_build_deps` in `docs/framework/public-api.md`).

## Build Artifacts

- Build directory: `build/`
- Packaging artifacts: `build_out/`

The artifact format depends on `--pkg-type`:

| Type | Artifact Format |
|------|---------|
| `run` (default) | `.run` self-extracting installation package |
| `rpm` | `.rpm` package |
| `deb` | `.deb` package |

## Build Flow

`build.sh` uses the directory of the script as `BASEPATH`, sets `BUILD_PATH` to `${BASEPATH}/build` and `OUTPUT_PATH` to `${BASEPATH}/build_out`, and then runs the following steps in order.

1. Initializes directories and the File API. Creates the `build/` and `build_out/` directories and writes `codemodel-v2` under `build/.cmake/api/v1/query/` (enables the CMake File API for IDEs/clangd).
2. Configures. Runs `cmake -S "$BASEPATH/superbuild" -B "$BUILD_PATH"` with the CMake arguments generated by the script.
3. Builds. By default runs `cmake --build "$BUILD_PATH" "-j${THREAD_NUM}"`, appending `--verbose` when `-v` or `--verbose` is used. When `--make-profiler <TOOL>` is specified, this step instead runs `<TOOL> -C "$BUILD_PATH" "-j${THREAD_NUM}"`, appending `VERBOSE=1` in verbose mode.
4. Packages. After the build succeeds, separately runs `cpack -B "$BUILD_PATH" --config "$BUILD_PATH/CPackConfig.cmake"` to output artifacts to `build_out/`.

If any step fails, the script prints `execute command: … failed.` and exits with status code `1`. Use the command shown in the log to determine whether the failure occurred in the configure, build, or package step.

The configure stage:
- Resolves the packages specified by `--pkgs` and their dependency chains
- Incorporates all related component repositories through `add_subdirectory`
- Determines whether device cross-compilation is needed

For the detailed mechanisms, see [internals.md](internals_en.md).

## Custom Toolchains

The built-in `toolchain/aarch64-hcc-toolchain.cmake` is used for hcc cross-compilation on the device side. To use a clang/LLVM toolchain, specify the `--device-toolchain` file name `aarch64-clang-toolchain.cmake`:

```bash
bash build.sh --pkgs=npu-runtime \
  --device-toolchain=aarch64-clang-toolchain.cmake \
  --device-toolchain-dir=/usr/lib/llvm-15
```

`TOOLCHAIN_DIR` points to the LLVM installation root directory, whose `bin/` should contain tools such as `clang`, `clang++`, `lld`, and `llvm-ar`.

## Available Package Names

The package name-to-source directory mapping is defined in `superbuild/config.cmake`:

| Package Name | Source Directory |
|------|---------|
| `npu-runtime` | `runtime` |
| `asc-devkit` | `asc/asc-devkit` |
| `asc-tools` | `asc/asc-tools` |
| `ge-executor` | `ge` |
| `ge-compiler` | `ge` |
| `dflow-executor` | `ge` |

For package names not defined in the mapping, the package name itself is used as the directory name by default.
