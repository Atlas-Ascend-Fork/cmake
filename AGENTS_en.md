# AGENTS.md

[中文](AGENTS.md)

This guide is for coding assistants working in `cann/cmake`. Start with the documentation for your task, then check the implementation and tests.

## Repository and build

This repository provides the shared CANN build, packaging and installation framework. There is no root `CMakeLists.txt`. [build.sh](build.sh) drives [superbuild/CMakeLists.txt](superbuild/CMakeLists.txt) and looks for component sources under the parent directory, `CANN_TOP_DIR`.

The following example requires the CANN toolkit, the `runtime` repository and its dependencies. Run it from the repository root, adjusting the package name and job count for your environment.

```bash
bash build.sh --pkgs=npu-runtime -j4
```

`--pkgs` is required and accepts comma-separated package names. Intermediate files go to `build/` and packages to `build_out/`. If component repositories or the toolkit are missing, run relevant unit tests or a minimal CMake example and report which joint build scenarios remain unverified. Keep the build entry point intact.

## Where to start

| Task | Read first | Entry points |
|---|---|---|
| Environment, tool versions and shell compatibility | [Requirements](docs/en/requirements.md) | [build.sh](build.sh) |
| Single-repo integration, public interfaces and version metadata | [Integration](docs/en/framework/getting-started.md), [Public API](docs/en/framework/public-api.md) | [prepare.cmake](function/prepare.cmake), [Version scripts](scripts/version/) |
| Joint builds, dependencies and device builds | [Superbuild guide](docs/en/superbuild/getting-started.md), [Internals](docs/en/superbuild/internals.md) | [Superbuild functions](function/function.cmake), [Package mappings](superbuild/config.cmake) |
| Compiler flags, ABI and source path remapping | [Architecture](docs/en/architecture.md) | [Shared flags](intf_pub/intf_pub_linux.cmake), [Toolchains](toolchain/) |
| Packaging, installation and permissions | [Packaging and installation](docs/en/package/package_install.md), [Permissions](docs/en/install/permissions.md) | [Packaging scripts](scripts/package/), [Installation scripts](scripts/install/) |
| Signing and build analysis | [Signing internals](docs/en/scripts/sign-internals.md), [Build analysis](docs/en/scripts/build-analysis.md) | [Signing scripts](scripts/sign/), [Analysis scripts](scripts/build_analysis/) |

## Behavior to preserve

- **Single-repo and joint builds.** A single-repo build includes `prepare.cmake` before `project()` and calls `init_cann_project()` afterwards. The superbuild calls `project()` first. Before changing a public API, check downstream callers and how each function uses `TOPLEVEL_PROJECT` and `ENABLE_UNIFIED_BUILD`. For `find_cann_package()`, check binary component settings and the ASC special case. `ENABLE_UNIFIED_BUILD` alone does not determine lookup.
- **Device builds.** The superbuild coordinates cross-compilation. It saves the user's choice and sets `ENABLE_BUILD_DEVICE` to `FALSE` for subprojects. Check `SUPERBUILD_ENABLE_DEVICE` to see whether the superbuild will build device packages.
- **Component installation.** Keep `EXCLUDE_FROM_ALL` off `add_subdirectory()` for components that need installation. Otherwise CMake skips their install rules. Use `set_cann_all_targets()` to select individual targets.
- **Dependencies and packaging.** Build and runtime dependencies are stored as package and version constraint pairs. Check both CMake and Python consumers when changing the format. Declare runtime dependencies before calling `set_cann_cpack_config()` so sibling directories can retrieve them by component when regenerating CPack configuration. Check source directory and binary component mappings when adding a package.
- **Version metadata.** `gen_repo_info.py` or a custom producer generates repository metadata. `generate_version_info.py` validates and consumes the JSON. When changing fields, check the producer, consumer and version tests together.
- **Compilation and generated files.** Preserve the C++17 and `CANN_CXX11_ABI` settings from `init_cann_project()`. For `__FILE__` remapping, check Make, Ninja, ccache and the fallback for unsupported compiler flags. Keep generated version headers ahead of SDK headers, rebuild archives when input files change and preserve dots in protobuf filename stems.

## Testing and verification

Use a Python environment with pytest installed. Run the relevant tests from the repository root. For public API changes or changes spanning modules, cover affected callers.

```bash
python3 -m pytest -rs scripts/cmake/tests/
python3 -m pytest -rs scripts/package/tests/ scripts/install/tests/
python3 -m pytest -rs scripts/
```

Version, signing and build analysis tests live in `scripts/version/tests/`, `scripts/sign/tests/` and `scripts/build_analysis/tests/`. Review skip reasons with `-rs`. Report missing tools, permissions or platform requirements and distinguish verified scenarios from gaps in coverage.

## Before committing

- Follow the CANN-2.0 license header and Chinese comment style of similar source files. Use Bash for build scripts and keep installation scripts shipped to users compatible with POSIX sh.
- Update the relevant documents above when public behavior changes. Maintain minimum tool versions in the requirements document. Update translations together under `docs/zh/` and `docs/en/` and in root pairs such as `<name>.md` and `<name>_en.md`. Update this guide when the workflow or key constraints change.
- Use `pre-commit install` for initial hook setup. Before committing, run `pre-commit run --files` followed by the changed file paths. Review automatic fixes, stage them again and rerun the checks. See the [hook configuration](.pre-commit-config.yaml). The pylint and shellcheck wrappers skip their checks when the tools are unavailable.
