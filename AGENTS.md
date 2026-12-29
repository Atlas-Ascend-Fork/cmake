# AGENTS.md

[English](AGENTS_en.md)

本指南供在 `cann/cmake` 中工作的编程助手使用。先按任务查阅相关文档，再核对对应实现和测试。

## 仓库与构建

这里维护 CANN 组件共用的构建、打包和安装框架。仓库根目录没有 `CMakeLists.txt`。联编从 [build.sh](build.sh) 进入 [superbuild/CMakeLists.txt](superbuild/CMakeLists.txt)，从仓库父目录 `CANN_TOP_DIR` 查找组件源码。

在仓库根目录运行下列示例前，准备好 CANN 工具包、`runtime` 仓及其依赖仓。按实际环境替换包名和并行度。

```bash
bash build.sh --pkgs=npu-runtime -j4
```

`--pkgs` 必填，多个包名用逗号分隔。中间文件位于 `build/`，产物位于 `build_out/`。缺少组件仓或工具包时，先运行相关单元测试或最小 CMake 示例，并说明尚未验证的联编场景。不要为绕过缺失的依赖改造构建入口。

## 按任务查阅

| 任务 | 先读 | 主要入口 |
|---|---|---|
| 环境、工具版本、Shell 兼容性 | [环境要求](docs/zh/requirements.md) | [build.sh](build.sh) |
| 单仓接入、公共接口、版本信息 | [接入指南](docs/zh/framework/getting-started.md)、[公共 API](docs/zh/framework/public-api.md) | [prepare.cmake](function/prepare.cmake)、[版本脚本](scripts/version/) |
| 联编、依赖、设备构建 | [联编指南](docs/zh/superbuild/getting-started.md)、[联编机制](docs/zh/superbuild/internals.md) | [联编函数](function/function.cmake)、[包映射](superbuild/config.cmake) |
| 编译选项、ABI、源路径重映射 | [架构](docs/zh/architecture.md) | [公共编译选项](intf_pub/intf_pub_linux.cmake)、[工具链](toolchain/) |
| 打包、安装与权限 | [打包安装](docs/zh/package/package_install.md)、[权限规范](docs/zh/install/permissions.md) | [打包脚本](scripts/package/)、[安装脚本](scripts/install/) |
| 签名、构建分析 | [签名机制](docs/zh/scripts/sign-internals.md)、[构建分析](docs/zh/scripts/build-analysis.md) | [签名脚本](scripts/sign/)、[分析脚本](scripts/build_analysis/) |

## 修改时要保持的行为

- **单仓与联编**。单仓在 `project()` 前引入 `prepare.cmake`，之后调用 `init_cann_project()`。联编先调用 `project()`。修改公共接口前检查下游调用，以及 `TOPLEVEL_PROJECT` 和 `ENABLE_UNIFIED_BUILD` 在各函数中的判断条件。`find_cann_package()` 按二进制组件配置和 ASC 特例决定是否查找，不能仅根据 `ENABLE_UNIFIED_BUILD` 判断。
- **设备构建**。联编由 superbuild 统一启动交叉编译。它保存用户的设备构建开关，再将传给子包的 `ENABLE_BUILD_DEVICE` 设为 `FALSE`。判断是否启动设备构建时查看 `SUPERBUILD_ENABLE_DEVICE`。
- **组件安装**。联编引入要安装的组件目录时，不要给 `add_subdirectory()` 加 `EXCLUDE_FROM_ALL`，否则会跳过安装规则。使用 `set_cann_all_targets()` 在目标级别控制构建范围。
- **依赖与打包**。构建和运行依赖按包名、版本约束成对存储。更改格式时同步检查 CMake 和 Python 消费方。在 `set_cann_cpack_config()` 前声明该组件的运行依赖，确保兄弟目录重新生成 CPack 配置时仍能按组件读取。新增包时核对源码目录和二进制组件映射。
- **版本信息**。仓库信息由 `gen_repo_info.py` 或指定的生产脚本生成，`generate_version_info.py` 校验并消费 JSON。调整字段时一起检查生产者、消费者和版本测试。
- **编译与生成文件**。沿用 `init_cann_project()` 的 C++17 和 `CANN_CXX11_ABI` 设置。修改 `__FILE__` 重映射时检查 Make、Ninja、ccache 和不支持编译选项时的回退路径。保持生成的版本头优先于 SDK 头，归档输入变化能触发重建，生成的 protobuf 文件名保留原文件名中的点。

## 测试与验证

在已安装 pytest 的 Python 环境中，从仓库根目录按改动范围选择测试。公共接口或跨模块改动应覆盖相关调用方。

```bash
python3 -m pytest -rs scripts/cmake/tests/
python3 -m pytest -rs scripts/package/tests/ scripts/install/tests/
python3 -m pytest -rs scripts/
```

版本、签名和构建分析的测试分别位于 `scripts/version/tests/`、`scripts/sign/tests/` 和 `scripts/build_analysis/tests/`。查看 `-rs` 列出的跳过原因，说明缺少的工具、权限或平台条件，区分已验证与未覆盖的场景。

## 提交前检查

- 新增源文件沿用同类文件的 CANN-2.0 许可头及中文注释风格。构建脚本使用 Bash，随包在用户机器执行的安装脚本保持 POSIX sh 兼容。
- 修改公共行为时同步更新上表中的相应文档。工具版本下限统一维护在环境要求中。中英文文档成对更新，包括 `docs/zh/` 与 `docs/en/`、根目录的 `<name>.md` 与 `<name>_en.md`。仅在开发流程或关键约束变化时更新本指南。
- 首次启用钩子可执行 `pre-commit install`。提交前对本次修改的文件执行 `pre-commit run --files`，在命令末尾列出文件路径。检查自动修复的差异，重新暂存并复查。以 [钩子配置](.pre-commit-config.yaml) 为准，缺少 pylint 或 shellcheck 时对应脚本会跳过检查。
