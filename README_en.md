# cmake

English | [简体中文](./README.md)

## 🔥 Latest News

- [2026/3] The cmake repository was first released.


## Overview

**cmake** is a repository that provides **common build scripts, third-party open-source software build scripts, and common packaging and installation framework scripts** for the CANN (Compute Architecture for Neural Networks) ecosystem. It enables joint compilation of multiple repositories and unifies the packaging and installation processes.
```
┌─────────────────────────────────────────────────────────────┐
│                       CANN Ecosystem                        │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐     │
│  │ runtime  │  │ metadef  │  │  hcomm   │  │   ...    │     │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └────┬─────┘     │
│       │             │             │             │           │
│       └─────────────┴──────┬──────┴─────────────┘           │
│                            ▼                                │
│                   ┌─────────────────┐                       │
│                   │      cmake      │                       │
│                   └─────────────────┘                       │
└─────────────────────────────────────────────────────────────┘
```

## 📂 Directory Structure

```
cmake/
├── docs/                           # Detailed technical documentation
│   ├── zh/                         # Chinese documentation
│   └── en/                         # English documentation
├── scripts/                        # Script directory
│   ├── package/                    # Packaging scripts
│   └── install/                    # Installation scripts
├── third_party/                    # Build scripts for third-party open-source software
├── function/                       # Function module directory
├── intf_pub/                       # Common directory
├── superbuild/                     # Superbuild directory
├── toolchain/                      # Toolchain directory
└── README.md                       # Project description document
```


## Quick Start

<span style="font-size:16px;">  **Important**: This repository provides the companion build scripts for CANN components and **cannot be used standalone**; it must be used together with other components under CANN (such as runtime and ops-transformer).
</span>

Other CANN components incorporate this repository as follows:

1. **Create the cmake/fetch_cann_cmake.cmake file**

    Paste the following code. The code uses version `master-025` as an example. In actual use, obtain a specific version from [https://gitcode.com/cann/cmake/tags](https://gitcode.com/cann/cmake/tags), calculate the hash value of that version's archive using `sha256sum cmake-<tag>.tar.gz`, and replace the `URL_HASH SHA256` value in the example.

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

2. **Add the include(cmake/fetch_cann_cmake.cmake) command**

    In the CMakeLists.txt of the root directory, add ``include(cmake/fetch_cann_cmake.cmake)`` after the cmake_minimum_required command and before the project command.

3. **Add the init_cann_project() command**

    Initialize the cmake project. init_cann_project performs some initialization operations and sets common parameters.

    ```cmake
    cmake_minimum_required(VERSION 3.16)
    include(cmake/fetch_cann_cmake.cmake)
    project(runtime)

    init_cann_project()
    ```

## Detailed Documentation

For more information, refer to [docs/README_en.md](./docs/README_en.md):

- **Environment requirements**: [docs/en/requirements.md](./docs/en/requirements.md)
- **Sub-package integration and standalone build**: [docs/en/framework/](./docs/en/framework/)
- **Joint compilation of multiple repositories**: [docs/en/superbuild/](./docs/en/superbuild/)
- **Overall architecture**: [docs/en/architecture.md](./docs/en/architecture.md)

## Supported Platforms

Because CANN runs mainly on Linux, the code in this repository is designed mainly for compilation on Linux systems.

## Related Information

- [Contribution guidelines](./CONTRIBUTING_en.md)
- [Security statement](./SECURITY_en.md)
- [License](./LICENSE)
