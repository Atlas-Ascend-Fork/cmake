<!-- -----------------------------------------------------------------------------------------------------------
 Copyright (c) 2026 Huawei Technologies Co., Ltd.
 This program is free software, you can redistribute it and/or modify it under the terms and conditions of
 CANN Open Software License Agreement Version 2.0 (the "License").
 Please refer to the License for details. You may not use this file except in compliance with the License.
 THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND, EITHER EXPRESS OR IMPLIED,
 INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT, MERCHANTABILITY, OR FITNESS FOR A PARTICULAR PURPOSE.
 See LICENSE in the root of the software repository for the full text of the License.
----------------------------------------------------------------------------------------------------------- -->

# 环境要求

## 最低版本速览

| 工具 | 最低版本 | 用途 |
|------|---------|------|
| CMake | 3.16.3 | 工程配置、构建与打包 |
| make | 无版本要求 | 默认生成器（Unix Makefiles）的构建工具 |
| GCC | 7.3.0 | 编译 C++17 代码 |
| Python | 3.9 | 打包、版本信息生成、签名等脚本 |
| git | 无版本要求 | 生成版本信息时读取仓库地址与提交号；不可用时仅告警，不中断构建 |
| ccache | 无版本要求 | 编译缓存，默认启用，可通过 `ENABLE_CCACHE` 关闭 |
| pytest | 无版本要求 | 运行本仓库的单元测试：`python3 -m pytest scripts/` |
| pre-commit | 4.0.0 及以上 | 提交本仓库代码前的检查，安装后执行一次 `pre-commit install` 激活 git 钩子 |
| pylint、shellcheck | 可选 | 未安装时自动跳过对应检查 |

## Shell 脚本注意事项

本仓库的 Shell 脚本按运行环境分为两类，兼容性要求不同。

### 编译过程中运行的脚本

如 `build.sh`、`scripts/package/generate_version_header.sh`、`scripts/package/fix_deb_control.sh`，只在编译过程中由用户或 CMake 调用，要求满足 **Bash 兼容**：

- 以 `#!/bin/bash` 声明解释器，可以使用 `[[ ]]`、数组、`printf -v` 等 Bash 特性。
- `build.sh` 请以 `bash build.sh ...` 或 `./build.sh ...` 方式执行，不要使用 `sh build.sh`、`zsh build.sh`，也不要 `source` 执行。
- 调用方使用哪种登录 Shell 不影响构建：无论终端是 bash、zsh 还是其它 Shell，脚本始终由 Bash 解释执行。

### 在用户机器上运行的脚本

如 `scripts/install/*.sh`，编译过程中不使用，而是随安装包发布到用户机器上执行，要求满足 **POSIX sh 兼容**：

- 以 `#!/bin/sh` 声明解释器，不要使用 Bash 专有语法：用户机器上的 `/bin/sh` 可能是 bash、dash 或 BusyBox ash 等不同的 sh 实现。
