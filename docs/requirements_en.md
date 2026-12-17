<!-- -----------------------------------------------------------------------------------------------------------
 Copyright (c) 2026 Huawei Technologies Co., Ltd.
 This program is free software, you can redistribute it and/or modify it under the terms and conditions of
 CANN Open Software License Agreement Version 2.0 (the "License").
 Please refer to the License for details. You may not use this file except in compliance with the License.
 THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND, EITHER EXPRESS OR IMPLIED,
 INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT, MERCHANTABILITY, OR FITNESS FOR A PARTICULAR PURPOSE.
 See LICENSE in the root of the software repository for the full text of the License.
----------------------------------------------------------------------------------------------------------- -->

# Environment Requirements

## Minimum Versions at a Glance

| Tool | Minimum Version | Purpose |
|------|---------|------|
| CMake | 3.16.3 | Project configuration, building, and packaging |
| make | No version requirement | Build tool of the default generator (Unix Makefiles) |
| GCC | 7.3.0 | Compiling C++17 code |
| Python | 3.9 | Scripts for packaging, version information generation, signing, and more |
| git | No version requirement | Reads the repository URL and commit ID when version information is generated; when unavailable, only a warning is logged and the build is not interrupted |
| ccache | No version requirement | Compilation cache; enabled by default and can be disabled using `ENABLE_CCACHE` |
| pytest | No version requirement | Runs the unit tests of this repository: `python3 -m pytest scripts/` |
| pre-commit | 4.0.0 or later | Checks before committing code to this repository; run `pre-commit install` once after installation to activate the git hook |
| pylint, shellcheck | Optional | The corresponding checks are automatically skipped when they are not installed |

## Shell Script Precautions

Shell scripts in this repository fall into two categories by runtime environment, with different compatibility requirements.

### Scripts That Run During the Build

Scripts such as `build.sh`, `scripts/package/generate_version_header.sh`, and `scripts/package/fix_deb_control.sh` are called only during the build by users or CMake and must be **Bash compatible**:

- Declare the interpreter with `#!/bin/bash`. Bash features such as `[[ ]]`, arrays, and `printf -v` can be used.
- Run `build.sh` as `bash build.sh ...` or `./build.sh ...`. Do not run it as `sh build.sh` or `zsh build.sh`, and do not run it with `source`.
- The login shell used by the caller does not affect the build: whether the terminal runs bash, zsh, or another shell, the scripts are always interpreted and executed by Bash.

### Scripts That Run on User Machines

Scripts such as `scripts/install/*.sh` are not used during the build. They are shipped in installation packages and executed on user machines, so they must be **POSIX sh compatible**:

- Declare the interpreter with `#!/bin/sh` and do not use Bash-specific syntax: `/bin/sh` on a user machine may be a different sh implementation, such as bash, dash, or BusyBox ash.
