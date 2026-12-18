# cmake

简体中文 | [English](./README_en.md)

## 🔥 Latest News

- [2026/3] cmake项目首次上线。


## 概述

**cmake** 是 CANN（Compute Architecture for Neural Networks）生态中提供**公共编译脚本、第三方开源软件编译脚本、公共打包与安装框架脚本**的仓库，实现多仓联合编译，统一打包和安装流程。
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

## 📂 目录结构

```
cmake/
├── docs/                           # 详细技术文档
│   ├── zh/                         # 中文文档
│   └── en/                         # 英文文档
├── scripts/                        # 脚本目录
│   ├── package/                    # 打包相关脚本
│   └── install/                    # 安装相关脚本
├── third_party/                    # 第三方开源软件编译脚本
├── function/                       # 功能模块目录
├── intf_pub/                       # 公共目录
├── superbuild/                     # 集成工程目录
├── toolchain/                      # 工具链目录
└── README.md                       # 项目说明文档
```


##  快速开始

<span style="font-size:16px;">  **重要说明**：本仓库是 CANN 组件的配套构建脚本，**不能独立使用**，需要与 CANN 下的其它组件（如 runtime、ops-transformer 等）配套使用。
</span>

在CANN其它组件引入本仓库方法如下：

1. **创建cmake/fetch_cann_cmake.cmake文件**

    粘贴以下代码。代码中以 `master-025` 版本为例，实际使用时可前往 [https://gitcode.com/cann/cmake/tags](https://gitcode.com/cann/cmake/tags) 获取具体版本，并使用 `sha256sum cmake-<tag>.tar.gz` 计算该版本压缩包的哈希值，替换示例中的 `URL_HASH SHA256` 校验值。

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

2. **添加include(cmake/fetch_cann_cmake.cmake)命令**

    根目录的CMakeLists.txt中，cmake_minimum_required命令之后，project命令之前，添加``include(cmake/fetch_cann_cmake.cmake)``。

3. **添加init_cann_project()命令**

    初始化cmake工程。init_cann_project中会执行一些初始化操作，设置公共参数等。

    ```cmake
    cmake_minimum_required(VERSION 3.16)
    include(cmake/fetch_cann_cmake.cmake)
    project(runtime)

    init_cann_project()
    ```

## 详细文档

更多内容请参阅 [docs/README.md](./docs/README.md)：

- **环境要求**：[docs/zh/requirements.md](./docs/zh/requirements.md)
- **子包接入与独立构建**：[docs/zh/framework/](./docs/zh/framework/)
- **多仓联合编译**：[docs/zh/superbuild/](./docs/zh/superbuild/)
- **整体架构**：[docs/zh/architecture.md](./docs/zh/architecture.md)

## 支持平台

由于CANN主要在Linux系统上运行，本仓代码主要考虑在Linux系统上的编译。

## 相关信息

- [贡献指南](./CONTRIBUTING.md)
- [安全声明](./SECURITY.md)
- [许可证](./LICENSE)
