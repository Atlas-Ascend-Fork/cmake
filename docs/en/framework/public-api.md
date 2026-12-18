<!-- -----------------------------------------------------------------------------------------------------------
 Copyright (c) 2026 Huawei Technologies Co., Ltd.
 This program is free software, you can redistribute it and/or modify it under the terms and conditions of
 CANN Open Software License Agreement Version 2.0 (the "License").
 Please refer to the License for details. You may not use this file except in compliance with the License.
 THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND, EITHER EXPRESS OR IMPLIED,
 INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT, MERCHANTABILITY, OR FITNESS FOR A PARTICULAR PURPOSE.
 See LICENSE in the root of the software repository for the full text of the License.
----------------------------------------------------------------------------------------------------------- -->

# Public API Reference

Functions defined in `function/prepare.cmake` are the framework's public APIs and are called from the CMakeLists.txt of CANN component repositories. Changing a signature or behavior is a cross-repo breaking change.

## Initialization

### `init_cann_project([PRODUCT_SIDE <host|device>] [PREPEND_MODULE_PATH])`

Initializes the project and sets C++17, ccache, installation path variables, module paths, and more. It is idempotency-protected; in a joint build, only the first of multiple calls takes effect.

| Parameter | Description |
|------|------|
| `PRODUCT_SIDE` | `host` or `device`; affects the ABI and source directories |
| `PREPEND_MODULE_PATH` | Adds `modules/` to `CMAKE_MODULE_PATH` |

**Call timing**: after `project()`.

## Package and Version Declaration

### `set_cann_package(name VERSION <version>)`

Declares the package name and version. It must be called before other `set_cann_*` functions.

**The package name must match the name used by `check_cann_pkg_build_deps(pkg_name)`** (for example, the package name declared by the ops-cv repository in version.cmake is `ops_cv`). Otherwise, variables stored by package name, such as `CANN_VERSION_<pkg>_*`, silently mismatch.

```cmake
set_cann_package(runtime VERSION "8.0.0")
```

### `set_cann_build_dependencies(pkg_name depend)`

Declares build dependencies. `depend` is a version constraint string that supports the `>=`/`>`/`<=`/`<` prefixes (omitted means exact matching), and `CUR_MAJOR_MINOR_VER` is replaced with the major.minor version of the current package.

```cmake
set_cann_build_dependencies(runtime "CUR_MAJOR_MINOR_VER")
```

### `set_cann_run_dependencies(pkg_name depend)`

Declares run dependencies. It also affects the deb/rpm dependency information at packaging time.

### `check_cann_pkg_build_deps(pkg_name)`

Checks whether build dependencies are satisfied. It invokes `scripts/version/check_build_dependencies.py` and takes effect only when `TOPLEVEL_PROJECT` is `ON`.

After the version constraints are compared and satisfied, a freshness check is appended for development/pre-release bases in the installed toolkit (WARNING only, not blocking the build; on version mismatch, only the existing version warning is given to avoid duplicate warnings):

- **Channel exemption**: applies to all build repositories when the `release_channel` of the base version.info belongs to the development family (weekly/nightly/daily/dev) or the pre-release family (beta/rc/alpha); release (official), preview, and missing/invalid field values (legacy artifacts) are always exempt (fail-open).
- **Version line determination** (pre-release family): if the version line of the base (X.Y.Z after stripping) differs from that of the current source code, a cross-line warning is given (independent of dates); if they are on the same line and the current source code carries a pre-release suffix (pre-release branch), the check passes as self-consistent.
- **Date freshness**: tolerance = channel release period (7 days for the weekly family and 30 days for beta/rc/alpha). The check script probes the git HEAD commit date from the source directory (`--project-dir`, where this function passes in `PROJECT_SOURCE_DIR`) as the anchor (precise mode; a warning is given only when the base lags behind the code by more than the tolerance); when git is unavailable (tarball/non-git checkout), it falls back to the current time (wall-clock mode).

### `check_cann_build_tool(tool_name [HINT <message>])`

Checks whether the tools required by build dependencies are installed; if a tool is missing, it terminates with `FATAL_ERROR`. In a multi-repo joint build, a global property ensures each tool is checked only once. On reconfiguration, if the cached tool path no longer exists, it searches for the tool again.

| Parameter | Description |
|------|------|
| `tool_name` | Required. Tool name (for example, `cmake` and `protoc`) |
| `HINT` | Optional. Installation hint appended to the end of the error message |

Takes effect when `TOPLEVEL_PROJECT` is `ON` or `ENABLE_UNIFIED_BUILD` is set.

```cmake
check_cann_build_tool(protoc HINT "Run: pip install protobuf")
```

## Device Build

### `add_cann_device_project(component)`

Registers the device-side build project. It starts a separate CMake process through ExternalProject, incorporates the CMakeLists.txt under `${CMAKE_SOURCE_DIR}/cmake/device/`, and cross-compiles using `aarch64-hcc-toolchain.cmake`.

| Behavior Condition | Description |
|---------|------|
| `TOPLEVEL_PROJECT OFF` | Returns directly (in a multi-repo joint build, device builds are managed uniformly by the superbuild) |
| `ENABLE_BUILD_DEVICE` is `FALSE` | Returns directly (device compilation is skipped) |

Call it only when a sub-repository is built standalone. In a multi-repo joint build, device builds are handled directly by `superbuild/CMakeLists.txt` through ExternalProject, without going through this function.

## Packaging Configuration

### `set_cann_cpack_config(component [options...])`

Configures CPack packaging parameters. It takes effect only when `TOPLEVEL_PROJECT` is `ON` or `ENABLE_UNIFIED_BUILD` is set.

| Option | Description |
|------|------|
| `TGZ` | Generates a TGZ package (instead of a makeself/run package) |
| `ENABLE_DEVICE` | Whether to extract `device-<component>.tar.gz` |
| `PACKAGE_TYPE` | Package type: `run`/`rpm`/`deb` |
| `COMPUTE_UNIT` | Chip model |
| `SHARE_INFO_NAME` | Name under the share/info directory (used when it differs from component) |
| `OUTPUT` | Output path |
| `ARCHIVE_FILE_NAME` | Archive file name |

### `set_cann_subprj_package([SUPERBUILD])`

Packages sub-projects. In `SUPERBUILD` mode, all specified packages are packed into a unified TGZ.

### `cann_pack_targets_and_files(OUTPUT <path> OUTPUT_TARGET <name> [TARGETS ...] [FILES ...] [options...])`

Packs target files and regular files into a tar.gz.

| Option | Description |
|------|------|
| `OUTPUT` | Output file path (required) |
| `OUTPUT_TARGET` | Output target name (required) |
| `TARGETS` | List of build targets to pack |
| `FILES` | List of files to pack |
| `MANIFEST` | Manifest file name (relative path) |
| `TAR_ROOT_DIR` | Root directory name inside the tar package |
| `SIZE_LIMIT` | Size limit (in KB); an error is reported when the limit is exceeded in Release mode |
| `GEN_INI` | When this option is passed, a .ini file is generated (`CANN_VERSION_CURRENT_PACKAGE` is additionally required to resolve the version) |

Files in `FILES` become build dependencies of the archive command; the archive is regenerated when the files change.

Archive permissions: `EXECUTABLE` targets are explicitly `chmod 750` after staging (`rwxr-x---`, regardless of umask — executable programs must carry the x bit to run); other members are normalized by `tar --mode=u=rwX,g=rX,o=` — dynamic libraries and directories to `750`, and regular files (including generated `.ini` and manifest `.cfg`) to `640` (`rw-r-----`). Dynamic libraries can be loaded without the x bit, so it is not enforced.

## Third-Party Dependencies

### `add_cann_third_party(name)`

Incorporates the `third_party/<name>.cmake` script. It takes effect only when `TOPLEVEL_PROJECT` is `ON` or `ENABLE_UNIFIED_BUILD` is set.

```cmake
add_cann_third_party(boost)
```

### `find_cann_package(name ...)`

A wrapper of `find_package`. In a standalone build, `find_package` is invoked normally. For the behavior in a multi-repo joint build, see [superbuild/internals.md](../superbuild/internals.md).

## Target Operations

### `clone_cann_target(ORIGIN <target> OUTPUT <target> [IGNORE_PROP ...])`

Clones the properties of a target to a new target. Specified properties can be skipped.

| Parameter | Description |
|------|------|
| `ORIGIN` | Source target (required) |
| `OUTPUT` | New target name (required) |
| `IGNORE_PROP` | List of properties to skip (not cloned); see the following table for the values |

Properties recognized by `IGNORE_PROP`:

| Property Value | Description |
|------|------|
| `SOURCES` | Source files |
| `INCLUDE_DIRECTORIES` | Header file search directories |
| `LINK_LIBRARIES` | Linked libraries |
| `LINK_DIRECTORIES` | Library search directories |
| `COMPILE_DEFINITIONS` | Compile macro definitions |
| `COMPILE_OPTIONS` | Compile options |
| `LINK_OPTIONS` | Link options |

```cmake
clone_cann_target(ORIGIN ccl_kernel OUTPUT aicpu_custom IGNORE_PROP LINK_LIBRARIES)
```

### `generate_cann_stub_library(name [OUTPUT_NAME <name>])`

Generates a stub library (a shared library with empty implementations) for symbol resolution at link time.

### `add_cann_subdirectories_relative(base_dir <dir...>)`

Adds subdirectories relative to their parent directory.

## Version Information

### `gen_cann_version_header(pkg_name [VERSION <ver>] [component])`

Generates the version header file `${CMAKE_BINARY_DIR}/include/version/<pkg>_version.h` and installs it to `<arch>-linux/include/version/`.

Incremental builds track changes to the version header generation script; the header file is regenerated after the script is updated.

Targets that link `cann_version_headers` prefer version headers generated by the current build. Headers that are not generated remain available from the discovered SDK.

### `add_cann_version_info_targets([EXTRA_FIELDS <key=value>...])`

Generates a custom target that produces the `version.<pkg>.info` file for each declared package. The file content is, in order:
`Version`, `version_dir`, `release_channel`, run dependency versions, `repository_url`, `commit_id`, and
`timestamp`; `repository_url` and `commit_id` are written and consumed together and placed before `timestamp`.

The `release_channel` field identifies the release channel, with values `release`/`beta`/`rc`/`alpha`/`preview`/
`weekly`/`nightly`/`daily`/`dev`, derived by priority: the `CANN_RELEASE_CHANNEL` environment variable
(development pipelines set it explicitly for the weekly family, and an invalid value fails the build; it applies
only to versions without a suffix — pre-release versions (beta/rc/alpha suffixes) are always labeled by their
suffix and are not affected by the environment variable. The variable name carries the `CANN_` prefix,
consistent with other framework environment variables, to avoid conflicts with common variables of the same
name from unrelated toolchains) > the `Version` pre-release suffix (`-beta.N`/`-rc.N`/`-alpha.N` derived
automatically) > the default `release`.
The consumer (the build dependency freshness check) uses this field to exempt or tighten development/pre-release bases; see
`check_cann_pkg_build_deps`.
Note that environment variables such as `CANN_RELEASE_CHANNEL`/`tagInfo` are not tracked by incremental builds (`DEPENDS`
contains only version.cmake and the generation script): when switching channels/tags for repackaging, touch `version.cmake`
or clean the build directory.

Repository information uses a producer → JSON → consumer two-stage pipeline: during the build, the producer script generates
`${CMAKE_BINARY_DIR}/repo_info.<pkg>.json`, and the consumer only validates the schema and consumes the data directly.

- A custom producer specified by `CANN_REPO_INFO_GEN_SCRIPT` (customization is supported, for special scenarios);
- When not specified, the framework built-in `scripts/version/gen_repo_info.py` is used: it takes the `origin` URL and HEAD from the component repository's git.

Producer contract: accepts `--package-name <pkg> --repo-dir <dir> --output <file>`;
**writes final values** — URL normalization (`git@`/`ssh://git@` with a port converted to `https://`, http(s)
userinfo credentials stripped, and the trailing `.git` removed) and lowercasing `commit_id` are done by the producer; only the `git@` /
`ssh://git@` forms are guaranteed to be converted to https, and other forms (including `user@host:path`) only have the trailing
`.git` removed and are kept as is; the output is grouped
JSON (the schema supports multiple packages, and the consumer looks up the entry of the current package by package name):

```json
{
    "npu-runtime": {
        "repository_url": "https://gitcode.com/cann/runtime",
        "commit_id": "347883e8b4f97b58321465b0102f671e8f97995a"
    }
}
```

Probing failure (non-git repository, no origin, git unavailable, and so on) is a legitimate empty state — write `{}` with a warning,
and the build continues; when origin is a local path or in `file://` form, it is also treated as the empty state (to prevent build machine paths from entering
release artifacts); "data present but incomplete" (for example, information confirmed to exist but with incomplete content) is a hard error —
exit with a non-zero value so that the build fails. Producers for special scenarios are **implemented by the user themselves** and hooked in through
`CANN_REPO_INFO_GEN_SCRIPT`. This repository does not provide or maintain parsing scripts for specific scenarios,
and the maintenance responsibility of the corresponding parsing logic belongs to the user.

Consumer validation: an entry allows only the `repository_url` / `commit_id` keys, and both must be present;
`commit_id` is 40 hexadecimal digits; an invalid package name key, an unknown key, a duplicate key, an empty value, or a newline inside a value is rejected,
and an invalid schema fails the build; **when the file contains multiple packages, it must be valid as a whole** (any invalid entry fails the build,
and dirty entries fail fast); **when the entry for the current package is missing, a warning is logged (including the package name and file path) and both fields are omitted**.

`CANN_REPO_INFO_GEN_SCRIPT` is passed in through `cmake -D...` or through `build.sh --cmake-extra-args` of this repository; an environment variable of the same name serves as a fallback (priority: `-D`/cache >
`ENV{CANN_REPO_INFO_GEN_SCRIPT}` > the framework built-in producer when unset), which applies when the component repository's standalone build.sh has no pass-through arguments; the env-derived value is not written back to the cache (it is read fresh at each configure).
Relative paths are normalized against `CMAKE_SOURCE_DIR`; use **absolute paths**.

In a multi-repo joint build, component repository directories are resolved through the `CANN_PACKAGE_DIR_<pkg>` mapping; in a single-repo build, the source directory at the call site is used.

The optional parameter `EXTRA_FIELDS` (multiple `key=value` pairs allowed): appends fields after `timestamp` in the given order,
for component-specific fields whose business meaning the framework does not interpret. Reserved keys (`Version`, `version_dir`, `release_channel`,
`timestamp`, `repository_url`, `commit_id`, and the `required_package_` prefix) must not be injected; a misspelled keyword or a missing value
triggers an error at the configure stage. Example:

```cmake
add_cann_version_info_targets(EXTRA_FIELDS "host_only=true")
```

## Signing

### `add_cann_sign_file(INPUT <path> CONFIG <path> RESULT_VAR <var> VERSION <version> [options...])`

Adds a code signing step.

| Parameter | Description |
|------|------|
| `INPUT` | File to be signed (required) |
| `CONFIG` | Signing configuration file (required) |
| `RESULT_VAR` | Variable that receives the path of the signed file (required) |
| `OUTPUT_TARGET` | Custom target name |
| `DEPENDS` | Additional dependencies |
| `VERSION` | Version (required) |

The signing script is controlled through `CUSTOM_SIGN_SCRIPT` or `ENABLE_SIGN`.
