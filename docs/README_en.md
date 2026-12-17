<!-- -----------------------------------------------------------------------------------------------------------
 Copyright (c) 2026 Huawei Technologies Co., Ltd.
 This program is free software, you can redistribute it and/or modify it under the terms and conditions of
 CANN Open Software License Agreement Version 2.0 (the "License").
 Please refer to the License for details. You may not use this file except in compliance with the License.
 THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND, EITHER EXPRESS OR IMPLIED,
 INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT, MERCHANTABILITY, OR FITNESS FOR A PARTICULAR PURPOSE.
 See LICENSE in the root of the software repository for the full text of the License.
----------------------------------------------------------------------------------------------------------- -->

# CANN cmake Documentation

English | [简体中文](./README.md)

This repository has two main uses:

1. **Provides common build capabilities for CANN sub-packages** — a sub-package incorporates the framework through `fetch_cann_cmake.cmake` and calls common APIs to complete compilation, packaging, and installation.
2. **Joint compilation of multiple repositories** — with `superbuild/CMakeLists.txt` as the entry point and driven by `build.sh`, it compiles and packages multiple CANN components at once.

## Documentation Navigation

### Sub-package Integration and Standalone Build

→ [framework/getting-started_en.md](framework/getting-started_en.md): incorporating the framework and building sub-packages standalone

→ [framework/public-api_en.md](framework/public-api_en.md): common API reference

### Joint Compilation of Multiple Repositories

→ [superbuild/getting-started_en.md](superbuild/getting-started_en.md): how to use the superbuild

→ [superbuild/internals_en.md](superbuild/internals_en.md): superbuild mechanisms and workflows

### Environment Requirements

→ [requirements_en.md](requirements_en.md): minimum versions and runtime environment requirements for tools such as CMake, Python, and Shell

### Overall Architecture

→ [architecture_en.md](architecture_en.md): module layering, two integration modes, and host/device dual builds

### Installation Permissions

→ [install/permissions_en.md](install/permissions_en.md): CANN installation permission specifications (installation scenarios, permission bit mapping, and the least privilege principle)

### Auxiliary Tools

→ [scripts/build-analysis_en.md](scripts/build-analysis_en.md): IWYU header dependency analysis

→ [scripts/sign-guide_en.md](scripts/sign-guide_en.md): code signing user guide

→ [scripts/sign-internals_en.md](scripts/sign-internals_en.md): code signing implementation notes

## Developing This Repository

```bash
# Run all tests (in the repository root directory)
python3 -m pytest scripts/

# Run a single test
python3 -m pytest scripts/package/tests/test_package.py::TestGetComments -v
```
