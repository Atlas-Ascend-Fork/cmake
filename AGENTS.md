# AGENTS.md

Guidance for OpenCode sessions working in this repo.

## What this repo is

Shared CMake/Python build, packaging, and install framework for the CANN ecosystem. It is **not a standalone buildable project** — it is consumed by sibling CANN component repos (runtime, metadef, ge, etc.) checked out alongside it under a common parent (`CANN_TOP_DIR` = parent of this repo). There is no root `CMakeLists.txt`; the build entry point is `superbuild/CMakeLists.txt`, driven by `build.sh`.

## Build

```bash
# --pkgs is REQUIRED. Comma-separated package names (e.g. npu-runtime,asc-devkit).
bash build.sh --pkgs=<PACKAGES> [-j<N>] [-v] [--pkg-type=run|rpm|deb|deb,rpm|all] [--build-type=Release|Debug] [--build_host_only] [--asan]
```

- Build dir: `build/`. Output (packaged artifacts): `build_out/`.
- `build.sh` creates `build/`, `build_out/`, and `build/.cmake/api/v1/query/codemodel-v2`, then runs `cmake -S superbuild -B build`, builds with `cmake --build build -j<N>` (or `<TOOL> -C build -j<N>` when `--make-profiler <TOOL>` is set), and finally runs `cpack -B build --config build/CPackConfig.cmake`.
- A full build requires the sibling CANN repos present under `CANN_TOP_DIR` and a CANN toolkit install. Without these the superbuild cannot resolve dependencies — do not attempt to "fix" this by making the repo standalone.
- `ASCEND_CANN_PACKAGE_PATH` (toolkit install) resolution order in `build.sh`: `-p/--cann_path` → `ASCEND_HOME_PATH` → `ASCEND_OPP_PATH` → default dirs (`~/Ascend/cann` non-root, `/usr/local/Ascend/cann` root).
- `--build_host_only` skips the device cross-compile step by setting `ENABLE_BUILD_DEVICE=FALSE`; when `build.sh` is not used, `ENABLE_BUILD_DEVICE` defaults to `TRUE` (see host/device split below).

## Tests

```bash
python3 -m pytest scripts/                        # all tests (package, version, sign, build_analysis, cmake)
python3 -m pytest scripts/package/tests/          # packaging tests (from repo root)
python3 -m pytest scripts/version/tests/          # version info generation tests
python3 -m pytest scripts/build_analysis/tests/   # IWYU log parser tests
python3 -m pytest scripts/sign/tests/             # signing script tests
python3 -m pytest scripts/cmake/tests/              # CMake packaging helper tests
python3 -m pytest scripts/package/tests/test_package.py::TestGetComments -v   # single test
```

- No `pytest.ini`/`pyproject.toml`. Each test dir has its own `conftest.py` that prepends its parent to `sys.path` so modules import without install.
- `classify_rule.yaml` sets `llt.ut_check: true` — keep tests green when changing `scripts/package/**`.

## Pre-commit

```bash
pre-commit install          # one-time setup, activates git hook
pre-commit run --all-files  # manual full-repo check
```

- Config in `.pre-commit-config.yaml`. Before committing, run `pre-commit run --files <changed files>` to verify hooks pass.
- Hooks: trailing-whitespace, end-of-file-fixer, check-yaml, check-added-large-files, check-merge-conflict, detect-private-key, check-json (pre-commit-hooks); ruff-check + ruff-format (Python); pylint R1710/R0801/W0621 (rules ruff cannot cover, config in `.pylintrc`); codespell; OAT compliance (remote hook `oat-check` from `gitcode.com/HiAgent/compliance`, pinned by `rev`).
- Some hooks auto-fix (trailing-whitespace, end-of-file-fixer, ruff-check `--fix`, ruff-format); re-stage after they run.
- Existing code may have pre-existing violations — only files you touch are checked at commit time.

## Architecture notes that are not obvious from filenames

- **Two integration modes, gated by `TOPLEVEL_PROJECT`** (`function/prepare.cmake:13-19`): ON only when `prepare.cmake` is included *before* `project()` (single-repo standalone build, per the README integration pattern). In the superbuild, `project(cann_superbuild)` runs first, so `TOPLEVEL_PROJECT` is OFF; `build.sh` always passes `ENABLE_UNIFIED_BUILD=TRUE`, which re-enables functions guarded by `TOPLEVEL_PROJECT OR ENABLE_UNIFIED_BUILD` (`set_cann_cpack_config`, `add_cann_third_party`, `find_cann_package`). Functions guarded by `TOPLEVEL_PROJECT` only (`add_cann_device_project`, `check_cann_pkg_build_deps`) stay disabled in superbuild mode — the superbuild handles device builds via its own `ExternalProject_Add` in `superbuild/CMakeLists.txt`. Always check each function's guard condition when editing `function/prepare.cmake`.
- **`CANN_TOP_DIR`** is resolved as the parent of this repo (`function/function.cmake:31`). Package dependency resolution reads `version.cmake` files from `${CANN_TOP_DIR}/${pkg_dir}` — `superbuild/config.cmake` maps both package→source dir (`CANN_PACKAGE_DIR_*`) and package→components (`CANN_PACKAGE_COMPONENTS_*`); update both when adding a package.
- **Device cross-compile** uses `toolchain/aarch64-hcc-toolchain.cmake` (aarch64 target via hcc; compiler is `${TOOLCHAIN_DIR}/bin/aarch64-target-linux-gnu-gcc`, where `TOOLCHAIN_DIR` defaults to `${ASCEND_INSTALL_PATH}/toolkit/toolchain/hcc`). Host builds compile in-process via `add_subdirectory` of each sibling repo under `CANN_TOP_DIR`; only device builds run as a separate `ExternalProject_Add` step. `PRODUCT_SIDE` (`host`/`device`) controls which source dirs are added — host adds `<pkg>`, device adds `<pkg>/cmake/device` (the `cmake/device` subdir arg passed to `get_package_dirs` at `superbuild/device/CMakeLists.txt:17`). Device cross-compile is auto-skipped when no selected package has a `cmake/device` subdir; `calc_device_packages` also excludes `ge-executor`/`ge-compiler` (pure host-side packages sharing the `ge` repo with `dflow-executor`) so they never trigger device build. `--build_host_only` forces it off via `ENABLE_BUILD_DEVICE=FALSE`; when `build.sh` is not used, `ENABLE_BUILD_DEVICE` defaults to `TRUE` (`superbuild/CMakeLists.txt:43-47`).
- **`__FILE__` path remap** (only single-repo `TOPLEVEL_PROJECT` and new-framework superbuild `ENABLE_UNIFIED_BUILD`; old-framework superbuild without `ENABLE_UNIFIED_BUILD` keeps the legacy behavior unchanged): `init_cann_project()` probes `-fmacro-prefix-map` at configure time (mode guard and probe precede all prefix computation; all enabled C/CXX languages must support it) and exports `CANN_FILE_REMAP_FLAGS`, which `intf_pub/intf_pub_linux.cmake` attaches to `intf_pub_base` (generator-agnostic, PCH-compatible, repo-relative output; only targets linking the intf_pub family are remapped). The remap root is auto-computed (single-repo = repo root, superbuild = `CANN_TOP_DIR`, plus `CMAKE_BINARY_DIR`); the cache variable `CANN_FILE_REMAP_ROOT` (semicolon-separated multi-root) overrides the auto source root entirely. Running ccache with `CCACHE_BASEDIR` rewrites source/`-I` paths relative to the compile cwd (Make `cd`s into each subdir target's binary dir, Ninja stays at the build root), producing leading `../..` paths that never match an absolute prefix; Ninja also passes shallow relative source paths. To cover this, a relative-form prefix is appended per generator: for Ninja the compile cwd is always the build root, so the prefix is computed at configure time from `CMAKE_BINARY_DIR` (any CMake version); for Make the cwd is each consuming target's `BINARY_DIR`, so with CMake ≥ 3.24 the prefix is computed at generate time via `$<PATH:RELATIVE_PATH,root,$<TARGET_PROPERTY:BINARY_DIR>>` (commas in a root are spelled `$<COMMA>`). GCC matches maps by literal string prefix and uses the last match, so both the absolute roots and the relative prefixes are ordered so that a shorter prefix precedes any string extending it. A relative result of `.` or empty carries no mappable prefix and is skipped (an empty prefix would match every path). `-fcanon-prefix-map` is deliberately not used: Clang-based tools (clang-tidy/IWYU) reject it as an unknown argument. Known limitations: Make + CMake < 3.24 cannot generate relative prefixes, so `__FILE__` keeps the `../..` form under `CCACHE_BASEDIR`; generated sources inside a target's own directory are rewritten without a leading `../` (e.g. `CMakeFiles/<tgt>.dir/x.pb.cc`) and stay in that form. When the compiler lacks the flag (gcc 7.x) or the mode is old-framework superbuild, the legacy compile-rule override is restored verbatim (Make-only `-D__FILE__` via `CMAKE_C(XX)_COMPILE_OBJECT`; under Ninja `__FILE__` is simply not remapped, silently; PCH is left untouched, same as the old behavior). Device toolchain compilers are all newer than gcc 7, so device builds always take the prefix-map path; the toolchain file no longer overrides compile rules itself.
- **ABI:** `CANN_CXX11_ABI` is computed once in `init_cann_project()` (`function/prepare.cmake`) and consumed by `intf_pub` + all third-party scripts. Host defaults to `_GLIBCXX_USE_CXX11_ABI=0` (old ABI); device defaults to `1`. `USE_CXX11_ABI` overrides either. See `intf_pub/intf_pub_linux.cmake:57`.
- `check_cann_build_tool` searches again on reconfiguration if the cached tool path no longer exists.
- **ccache** is on by default (`ENABLE_CCACHE`).
- **Dependency pairs are stride-2 lists:** `set_cann_build_dependencies`/`set_cann_run_dependencies` append `pkg;version` pairs to `CANN_VERSION_*_BUILD_DEPS`/`_RUN_DEPS`. Consumers (`get_build_pkg_deps` in `function/function.cmake`, `scripts/version/generate_version_info.py`) walk the list 2 at a time, so changing the call format requires updating both (flagged in code comments).
- `gen_cann_version_header` places generated headers before SDK headers on `cann_version_headers` regardless of discovery order.
- **`version.info` 仓库字段（生产者→JSON→消费者两级流水线）：** 构建期生产者脚本采集仓库信息写入 `repo_info.<pkg>.json`（schema 为分组 JSON，支持多包条目），`scripts/version/generate_version_info.py` 只做 schema 校验并直接消费，生成 `repository_url`/`commit_id`（位于 `timestamp` 前，同进同出）。生产者：自定义脚本 `CANN_REPO_INFO_GEN_SCRIPT`（特殊场景由使用方自行实现，本仓不提供、不维护；支持同名环境变量兜底，`-D`/cache > env > 框架内置，env 值不回写 cache）> 框架默认 `scripts/version/gen_repo_info.py`（git 仓 origin+HEAD）。值处理在生产者完成：URL 归一化（`git@`/`ssh://git@` 转 https、丢 ssh 端口、剥 userinfo 凭据、去 `.git`）与 `commit_id` 统一小写（仅 `git@`/`ssh://git@` 保证转 https，其余形态原样保留）；生产者契约：探测失败写 `{}` 告警后退出 0、构建继续，数据残缺等硬错误非零退出、构建失败；缺本包条目时消费者告警（含包名与文件路径）并省略两字段。`add_cann_version_info_targets(EXTRA_FIELDS <key=value>...)` 可追加组件专有字段（如 `host_only`），位于 `timestamp` 之后，框架不解释其语义；保留键（`Version`/`version_dir`/`release_channel`/`timestamp`/`repository_url`/`commit_id`/`required_package_*`）禁止注入，关键词拼错或缺少值会 configure 失败。`release_channel` 发布渠道字段按 Version 预发布后缀 > `CANN_RELEASE_CHANNEL` 环境变量 > 缺省 `release` 派生（预发布版本恒按后缀标注、环境变量仅作用于无后缀版本；非法值构建失败；变量名带 `CANN_` 前缀防与无关工具链同名变量冲突），消费方为 `check_build_dependencies.py` 的基底时效检查（weekly 族 7 天、beta 族 30 天容差，仅告警不阻断）。联编下组件仓目录按 `CANN_PACKAGE_DIR_<pkg>` 解析；schema 非法、未知键、重复键、值内换行时构建失败。
- `set_cann_cpack_config` 将当前组件的运行依赖保存在全局属性 `CANN_CPACK_RUN_DEPS_<component>` 中；后续兄弟目录重新生成 CPack 配置时按组件读取。运行依赖须在对应组件的打包配置调用之前声明，同一组件再次调用时更新其依赖记录。
- **Never set `EXCLUDE_FROM_ALL` on `add_subdirectory`** — CMake then skips that dir's `install()` rules, silently dropping components from packages. `set_cann_all_targets` (`function/function.cmake:182`) instead marks individual *targets* `EXCLUDE_FROM_ALL` and aggregates wanted ones under `cann_all_targets`; the `add_subdirectory` calls in `superbuild/CMakeLists.txt:67` deliberately omit it for the same reason.

## Public API consumed by CANN repos

Functions in `function/prepare.cmake` are the framework's public API: `init_cann_project`, `set_cann_package`, `set_cann_build_dependencies`, `set_cann_run_dependencies`, `check_cann_build_tool`, `set_cann_cpack_config`, `add_cann_third_party`, `find_cann_package`, `generate_cann_stub_library`, `cann_pack_targets_and_files`, `gen_cann_version_header`, `add_cann_sign_file`. Consumer repos call these from their own `CMakeLists.txt`; changing signatures or behavior is a cross-repo breaking change. Files passed through `FILES` to `cann_pack_targets_and_files` are build dependencies, so edits regenerate the archive.

## Directory map

| Path | Purpose |
|------|---------|
| `function/` | Core framework: `prepare.cmake` (public API), `function.cmake` (superbuild init + dep resolution) |
| `superbuild/` | Superbuild entrypoints (`CMakeLists.txt` host, `device/CMakeLists.txt` device, `config.cmake` package→dir map) |
| `modules/` | `Find<dep>.cmake` modules; added to `CMAKE_MODULE_PATH` via `PREPEND_MODULE_PATH` |
| `third_party/` | `<name>.cmake` scripts for building external deps (abseil, boost, grpc, protobuf, ...), included via `add_cann_third_party(name)` |
| `intf_pub/` | `intf_pub_linux.cmake` — shared compile/link flags (security hardening, sanitizers, ABI) applied via `add_cann_target_options` |
| `toolchain/` | `aarch64-hcc-toolchain.cmake` for device cross-compile |
| `docs/` | Bilingual docs: Chinese under `docs/zh/`, English under `docs/en/` (`architecture.md`, `framework/`, `superbuild/`, `install/`, ...) |
| `scripts/package/` | Python packaging logic + pytest suite; invoked by CMake at `package` time |
| `scripts/version/` | `check_build_dependencies.py`, `gen_repo_info.py` (repo info producer), `generate_version_info.py` — invoked by CMake functions; pytest suite in `tests/` |
| `scripts/sign/` | Code signing scripts invoked by `add_cann_sign_file`; pytest suite in `tests/` |
| `scripts/signtool/` | Python image pack/extract/ESBC-header tools used by the sign flow |
| `scripts/build_analysis/` | IWYU log parser (`iwyu_log_parser.py`) + pytest suite in `tests/` |
| `scripts/install/` | Shell install scripts shipped in the packages; permission behavior must follow `docs/zh/install/permissions.md` (install permission spec); must stay POSIX sh compatible (no Bash-only syntax), see `docs/zh/requirements.md` |

## Conventions

- **License header required** on every source file (CANN-2.0), enforced by `OAT.xml`. Copy the header block from any existing file when creating new `.cmake`/`.py`/`.sh` files.
- **C++ standard is C++17** (`CMAKE_CXX_STANDARD 17`, no extensions), set in `init_cann_project`.
- Comments throughout the framework are in Chinese — match this when editing existing files.
- **Docs must stay in sync with code changes:** when modifying `build.sh` parameters/options, `superbuild/CMakeLists.txt` behavior, `config.cmake` package mappings, or any public API in `function/prepare.cmake`, update the corresponding docs (`docs/zh/superbuild/getting-started.md`, `docs/zh/superbuild/internals.md`, `docs/zh/framework/public-api.md`, `AGENTS.md` Build/Architecture sections) in the same change. Do not leave docs describing stale behavior. When changing install/permission logic in `scripts/install/**` or `scripts/package/**`, update `docs/zh/install/permissions.md` in the same change. When changing tool version floors (`cmake_minimum_required`, Python syntax/stdlib features used by `scripts/`) or the shell dependencies of `build.sh`, update `docs/zh/requirements.md` — the single source of truth for environment requirements; other docs only link to it.
- **Keep Chinese and English documentation in sync:** when modifying any bilingual document, update both the Chinese and English versions in the same change (for documents under `docs/zh/` and `docs/en/`, and for root files paired as `<name>.md` and `<name>_en.md`). Do not update only one language.
- Consumer integration pattern (see `README.md`): `fetch_cann_cmake.cmake` → `include(function/prepare.cmake)` → `init_cann_project()` after `project()`.
