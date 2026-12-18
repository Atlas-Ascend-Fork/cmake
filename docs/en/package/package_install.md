<!-- -----------------------------------------------------------------------------------------------------------
 Copyright (c) 2026 Huawei Technologies Co., Ltd.
 This program is free software, you can redistribute it and/or modify it under the terms and conditions of
 CANN Open Software License Agreement Version 2.0 (the "License").
 Please refer to the License for details. You may not use this file except in compliance with the License.
 THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND, EITHER EXPRESS OR IMPLIED,
 INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT, MERCHANTABILITY, OR FITNESS FOR A PARTICULAR PURPOSE.
 See LICENSE in the root of the software repository for the full text of the License.
----------------------------------------------------------------------------------------------------------- -->

# Packaging and Installation Guide

> This guide is for community developers and O&M personnel, walking you through **packaging** and **installing/uninstalling** CANN components step by step.

## What This Document Helps You Do

- You want to package your compiled CANN components into distributable installation packages (`.run` / `.rpm` / `.deb`) → see [2. Packaging](#2-packaging)
- You have obtained a CANN `.run` / `.rpm` / `.deb` package and want to install it on a machine → see [3. Installation](#3-installation)
- You want to uninstall an installed CANN component → see [4. Uninstallation](#4-uninstallation)
- You want to understand why the file permissions are what they are after installation → see [5. Installation Permission Specifications](#5-installation-permission-specifications)
- You encounter errors during installation/packaging → see [7. FAQ](#7-faq) and [8. Troubleshooting Checklist](#8-troubleshooting-checklist)

## Document Conventions

| Convention | Meaning |
|------|------|
| `<*package_name*>` | A placeholder you need to replace with an actual value, such as `runtime` and `asc-devkit` |
| `<*install_root_path*>` | The installation directory you specify, such as `/usr/local/Ascend` |
| Lines starting with `#` | Shell comments; you can copy and run the entire code block directly |
| **Note** / **Tip** | Important reminders; read them before operating |

> **Content not repeated here**: environment preparation, repository layout, the complete `build.sh` parameter table, superbuild design principles, dependency resolution, host/device build flows, key variables, and steps for adding a package are described in detail in the repository documentation. Refer directly to:
> - Build usage and parameters: [`docs/en/superbuild/getting-started.md`](../superbuild/getting-started.md)
> - Build mechanisms and flows: [`docs/en/superbuild/internals.md`](../superbuild/internals.md)
> - Environment requirements: [`docs/en/requirements.md`](../requirements.md)
> - Installation permission specifications: [`docs/en/install/permissions.md`](../install/permissions.md)

## Scope

- Operating system: Linux (x86_64 / aarch64)
- Installation method: installed by root or a regular user; single-user or multi-user shared
- Source version: master branch of the `cann/cmake` repository

---

## Table of Contents

- [1. Background and Prerequisites](#1-background-and-prerequisites)
  - [1.1 Relationship Between CANN and the cmake Repository](#11-relationship-between-cann-and-the-cmake-repository)
  - [1.2 Prerequisites](#12-prerequisites)
- [2. Packaging](#2-packaging)
  - [2.1 Packaging Commands](#21-packaging-commands)
  - [2.2 Package Types and Artifact Formats](#22-package-types-and-artifact-formats)
  - [2.3 Packaging Mechanism (How Artifacts Are Generated)](#23-packaging-mechanism-how-artifacts-are-generated)
  - [2.4 Artifact Naming and Output Location](#24-artifact-naming-and-output-location)
  - [2.5 .run Package Internal Structure](#25-run-package-internal-structure)
- [3. Installation](#3-installation)
  - [3.1 Install a .run Package](#31-install-a-run-package)
  - [3.2 Install an rpm Package](#32-install-an-rpm-package)
  - [3.3 Install a deb Package](#33-install-a-deb-package)
  - [3.4 Installation Flow (What Is Executed)](#34-installation-flow-what-is-executed)
  - [3.5 Post-installation Verification](#35-post-installation-verification)
- [4. Uninstallation](#4-uninstallation)
  - [4.1 Uninstall Content Installed by .run](#41-uninstall-content-installed-by-run)
  - [4.2 Uninstall rpm / deb Packages](#42-uninstall-rpm--deb-packages)
  - [4.3 Uninstallation Flow](#43-uninstallation-flow)
- [5. Installation Permission Specifications](#5-installation-permission-specifications)
- [6. End-to-end Example](#6-end-to-end-example)
- [7. FAQ](#7-faq)
- [8. Troubleshooting Checklist](#8-troubleshooting-checklist)
- [9. Glossary](#9-glossary)
- [Appendix A: filelist.csv Field Descriptions](#appendix-a-filelistcsv-field-descriptions)
- [Appendix B: Packageable Package Names](#appendix-b-packageable-package-names)
- [Appendix C: References and Feedback](#appendix-c-references-and-feedback)

---

## 1. Background and Prerequisites

### 1.1 Relationship Between CANN and the cmake Repository

CANN is a computing architecture ecosystem for Ascend AI processors, consisting of multiple independent component repositories (runtime, metadef, ge, hcomm, and more). The `cann/cmake` repository is the **common build framework** among them, providing unified compilation, packaging, and installation capabilities for all components.

```
┌─────────────────────────────────────────────────────────────┐
│                       CANN Ecosystem                        │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐     │
│  │ runtime  │  │ metadef  │  │  hcomm   │  │   ...    │     │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └────┬─────┘     │
│       └─────────────┴──────┬──────┴─────────────┘           │
│                            ▼                                │
│                   ┌─────────────────┐                       │
│                   │      cmake      │                       │
│                   └─────────────────┘                       │
└─────────────────────────────────────────────────────────────┘
```

**Key point**: the `cmake` repository itself **produces no runnable artifacts** and **cannot package independently** — it must be placed under the same parent directory as the CANN component repositories, with `build.sh` driving joint compilation and packaging. Therefore, "packaging" is essentially a one-stop process of "joint compilation + artifact collection + installation package creation".

### 1.2 Prerequisites

Before packaging, complete the build environment preparation: for repository layout and the CANN package, see the "Environment preparation" section of [`docs/en/superbuild/getting-started.md`](../superbuild/getting-started.md); for version requirements of tools such as CMake, GCC, and Python, see
[`docs/en/requirements.md`](../requirements.md).

Three points directly related to packaging/installation:

1. **This repository cannot package independently**: the `cmake` repository must be placed under the same parent directory `CANN_TOP_DIR` as the CANN component repositories (runtime, metadef, ge, hcomm, and more), with `build.sh` driving `superbuild/` for joint compilation and packaging.
2. **Device cross-compilation is optional**: if you need only host-side artifacts, add `--build_host_only` to skip device compilation; in this case, the CANN package does not need to be installed (no hcc cross-compilation toolchain involved).
3. **No source code needed at the installation stage**: once you have the `.run`/`.rpm`/`.deb` artifacts, the target machine only needs to run Linux; neither the cmake repository nor a compilation toolchain is required.

---

## 2. Packaging

### 2.1 Packaging Commands

The packaging entry point is `build.sh` in the repository root directory. It runs three steps in sequence:

```bash
cmake -S superbuild -B build      # 1. Configure: resolves dependencies and generates the Makefile
cmake --build build                # 2. Build: builds the target packages and their dependencies
cpack -B build                     # 3. Package: invokes CPack to generate installation packages
```

Minimal packaging (`--pkgs` is required; the default output is a `.run` self-extracting installation package):

```bash
bash build.sh --pkgs=<*package_name*>
```

Select the artifact format as needed:

```bash
# Specify the package type
bash build.sh --pkgs=npu-runtime --pkg-type=rpm

# Generate both deb and rpm packages
bash build.sh --pkgs=npu-runtime --pkg-type=deb,rpm

# Generate all types (run + deb + rpm)
bash build.sh --pkgs=npu-runtime --pkg-type=all

# Joint packaging of multiple packages, with the thread count and verbose output specified
bash build.sh --pkgs=npu-runtime,asc-devkit -j16 -v
```

> `--pkgs` is a **required** parameter; separate multiple package names with commas. For available package names, see [Appendix B](#appendix-b-packageable-package-names). For the complete parameter table (`-j`, `--build-type`, `--build_host_only`, `--cann_path`, toolchain, and more), see `getting-started.md`.

Parameters directly related to packaging artifacts:

| Parameter | Description | Default Value |
|------|------|--------|
| `--pkgs=<PACKAGES>` | **Required**. Component names to package, comma-separated | — |
| `--pkg-type=<TYPE>` | Artifact type: `run` / `rpm` / `deb` / `deb,rpm` / `all` | `run` |
| `--cann_3rd_lib_path=<PATH>` | Third-party library path (dependencies such as makeself are looked up here) | `./output/third_party` |
| `--enable-sign` / `--sign-script <PATH>` | Enables code signing / specifies the signing script | Disabled |

### 2.2 Package Types and Artifact Formats

The CPack generator is selected by `set_cann_cpack_config()` (`function/prepare.cmake:494-504`) based on `--pkg-type`:

| `--pkg-type` | CPack Generator | Artifact | Applicable Scenario |
|------|----------------|------|---------|
| `run` (default) | External (makeself) | `*.run` self-extracting installation package | General purpose, cross-distribution, with embedded installation scripts, no package manager required |
| `rpm` | RPM | `*.rpm` | RPM family (CentOS / RHEL / openEuler / SUSE) |
| `deb` | DEB | `*.deb` | Debian / Ubuntu family |
| `deb,rpm` | DEB;RPM | `*.deb` + `*.rpm` | Publishing both family packages at the same time |
| `all` | DEB;RPM;External | All three types | One-command generation of all distribution formats |

**Which Should I Choose?**
- Not sure about the target machine distribution, or want embedded complete install/uninstall scripts → choose `run` (default, most general)
- The target machine is RPM family and you want to manage dependencies with `rpm`/`yum` → choose `rpm`
- The target machine is Debian family and you want `apt` to resolve dependencies automatically → choose `deb`
- To publish for both distribution families at the same time → choose `deb,rpm` or `all`

### 2.3 Packaging Mechanism (How Artifacts Are Generated)

**`.run` package** (`scripts/package/makeself.cmake`):
1. Creates the temporary staging directory `_CPack_Packages/makeself_staging`
2. Runs `cmake --install <build> --prefix <staging> --component <component>` to install the component into staging
3. Runs `pre_package.cmake`: generates `filelist.csv` (the file list), version information, `install.sh`/`uninstall.sh`, and more inside staging
4. Invokes `makeself.sh` to pack the staging directory into a self-extracting `.run`, with `share/info/<package>/script/install.sh` embedded as the installation entry (`makeself.cmake:59-67`)
5. Runs `post_package.cmake`: copies `cann-*.run` to `build_out/` (`post_package.cmake:31-32`)

**`rpm`/`deb` packages**:
- Generated by the CPack RPM/DEB generator, with the installation prefix `CPACK_PACKAGING_INSTALL_PREFIX=/usr/local/Ascend/cann-<version>` (`prepare.cmake:493`)
- Maintenance scripts: `scripts/package/gen_postinst_prerm.py` generates `postinst`/`prerm`, which are injected through `CPACK_DEBIAN_PACKAGE_CONTROL_EXTRA` and `CPACK_RPM_POST_INSTALL_SCRIPT_FILE`/`CPACK_RPM_PRE_UNINSTALL_SCRIPT_FILE` (`prepare.cmake:509-517`). dpkg/rpm invokes them automatically at install/uninstall time to create or delete symbolic links, register the package database, and set file permissions; the files themselves are installed by dpkg/rpm, without invoking the `install.sh` of the `.run` package
- Inter-package dependencies are declared by each component's `set_cann_run_dependencies` and converted automatically into `Depends` (deb) / `Requires` (rpm) (`prepare.cmake:474-478`)
- After a deb package is generated, `scripts/package/fix_deb_control.sh` is also run to fix the blank line at the end of the control file (`post_package.cmake:11-29`)

**Device-side artifacts**: after device-side compilation, `set_cann_subprj_package(SUPERBUILD)` packs them into `device-<pkg>.tar.gz`, which is then incorporated into the corresponding component by the host-side `install(FILES ...)` and finally released together with the host-side package (`superbuild/CMakeLists.txt:137-143`). Therefore, you only need to install the host-side package, and the device artifacts are already included.

### 2.4 Artifact Naming and Output Location

- Build directory: `build/` (intermediate artifacts)
- Packaging artifact output directory: `build_out/` (`prepare.cmake:397-398`; in superbuild mode, `CPACK_CMAKE_INSTALL_PREFIX=<*cmake_repo*>/build_out`)

Artifact naming:

| Artifact | Naming Format | Example |
|------|---------|------|
| `.run` / `.rpm` / `.deb` | `cann-<component>_<version>_<system>-<arch>.<ext>` | `cann-runtime_9.1.0_linux-x86_64.run` |
| With chip name | `cann-<chip>-<component>_<version>_<system>-<arch>.<ext>` | `cann-ascend910-runtime_9.1.0_linux-x86_64.run` |
| Device-side intermediate artifact | `device-<pkg>.tar.gz` | `device-runtime.tar.gz` (incorporated into the host package, not released separately) |

> In the naming, `<system>` is the lowercase system name (for example, `linux`), and `<arch>` is `x86_64` or `aarch64`.

### 2.5 .run Package Internal Structure

Key contents of the extracted `.run` (the staging directory):

```
<staging>/
├── <arch>-linux/              # Architecture-specific artifacts (lib64/, bin/, and more)
├── python/site-packages/      # Python artifacts
├── share/info/<package>/      # Package metadata (drives installation)
│   ├── script/
│   │   ├── install.sh         # Installation entry (makeself startup script)
│   │   ├── uninstall.sh       # Uninstallation script
│   │   └── help.info          # Help information (makeself --help-header)
│   ├── filelist.csv           # File list (drives directory creation/file copying/permission setting; see Appendix A)
│   └── ascend_install.info    # Installation information
└── ...
```

`filelist.csv` is the **core driver file** of installation; install/uninstall scripts use it to create directories, copy/move, set permissions, create symbolic links, delete, and more. For its field descriptions, see [Appendix A](#appendix-a-filelistcsv-field-descriptions).

---

## 3. Installation

### 3.1 Install a .run Package

A `.run` package is a makeself self-extracting package; simply execute it to install. The entry point of a `.run` package is the `scripts/install.sh` of each component repository; for components packaged with this framework, the entry script internally invokes `scripts/install/install_common_parser.sh`. The options of each component's entry script are not exactly the same; use `--help` to view them. Common options are as follows:

| Option | Description |
|------|------|
| `--install-path=<path>` | Specifies the installation path |
| `--install-for-all` | Installs for all users (opens other permissions; enabled automatically when root installs) |
| `--quiet` | Silent installation |
| `-h` / `--help` | Prints help |

Support for options such as installation modes (for example, `--full`, `--run`, and `--devel`), `--uninstall`, `--upgrade`, `--setenv`, and `--docker-root=<path>` varies by component; refer to the output of `--help`.

The following options are used only when the internal script `install_common_parser.sh` is invoked directly; the `.run` package entry does not accept them:

| Option | Description |
|------|------|
| `--install_for_all` | Installs for all users |
| `--feature-exclude-all` | Switches the feature mode: installs only the files matching the specified features |
| `--version=<ver>` / `--version-dir=<dir>` / `--version-file=<file>` | Specifies version information (`--version-file` is recommended) |
| `--username=<u>` / `--usergroup=<g>` | Specifies the installation owner/group |
| `--set-cann-uninstall` | Registers the uninstallation command into `cann_uninstall.sh` (commonly used for multi-version installation) |
| `--custom-options=<args>` | Arguments passed to the component's custom installation script |

**Interactive installation** (prompts for the installation path, suitable for first use):

```bash
chmod +x cann-runtime_9.1.0_linux-x86_64.run
./cann-runtime_9.1.0_linux-x86_64.run
```

**Silent installation** (suitable for scripted deployment):

```bash
# Silently install to the specified path
./cann-runtime_9.1.0_linux-x86_64.run --install-path=/usr/local/Ascend

# Install as root and make it available to all users (recommended for production environments)
sudo ./cann-runtime_9.1.0_linux-x86_64.run --install-path=/usr/local/Ascend --install-for-all

# Install as a regular user to your own home directory
./cann-runtime_9.1.0_linux-x86_64.run --install-path=$HOME/Ascend

# View help
./cann-runtime_9.1.0_linux-x86_64.run --help
```

> **Note**: the option name of the `.run` package is `--install-for-all` (hyphen). The underscore form `--install_for_all` is an option of the internal script `install_common_parser.sh` and is not accepted by the entry script of the `.run` package: most components report `Unsupported parameters`, and some components do not report an error but the parameter has no effect.

### 3.2 Install an rpm Package

The installation prefix of an rpm package is determined by `CPACK_PACKAGING_INSTALL_PREFIX` at packaging time (default `/usr/local/Ascend/cann-<version>`).

```bash
# Install
sudo rpm -ivh cann-runtime_9.1.0_linux-x86_64.rpm

# Upgrade installation (overwrites the old version)
sudo rpm -Uvh cann-runtime_9.1.0_linux-x86_64.rpm
```

During installation, rpm automatically runs the built-in `postinst` script, which internally follows the same filelist installation logic as `.run`. Inter-package dependencies are declared by the `Requires` field, and rpm prompts when dependencies are missing.

### 3.3 Install a deb Package

```bash
# Install with dpkg (does not resolve dependencies automatically; missing dependencies must be handled manually)
sudo dpkg -i cann-runtime_9.1.0_linux-x86_64.deb

# Install with apt (resolves dependencies declared in Depends automatically; recommended)
sudo apt install ./cann-runtime_9.1.0_linux-x86_64.deb
```

During installation, deb automatically runs the built-in `postinst` script, which internally follows the same filelist installation logic as `.run`.

### 3.4 Installation Flow (What Is Executed)

Installation is driven by `version_install()` in `install_common_parser.sh` (`install_common_parser.sh:1469-1530`). Core steps:

1. **Create directories** (`do_create_dirs`): parses the `mkdir` actions in `filelist.csv`, creates the installation directory tree, sets directory permissions, and handles symbolic links inside the package
2. **Copy files** (`do_copy_files`): copies files by the `copy`/`copy_entity`/`move` actions, with permission bits preset on the source side according to the permission specifications (preserved by `cp -af`); configuration files marked `configurable=TRUE` are **not overwritten** if they already exist (protecting existing user configurations)
3. **Precheck script** (`add_prereq_check`): generates `bin/prereq_check.<shell>` for environment pre-validation
4. **Component custom installation** (`package_custom_install`): runs `<package>_custom_install.sh` (if it exists)
5. **Normalize permissions** (`set_install_permissions`): normalizes the permissions of directories, Python artifacts, installation scripts, and `opp/built-in` directories per the specifications in [Section 5](#5-installation-permission-specifications) (`install_common_parser.sh:1127-1169`)
6. **Register uninstallation information** (`add_cann_uninstall_package`): writes the sub-package uninstallation commands into `cann_uninstall.sh` in the installation root directory and maintains the version state in `latest/version.cfg`

### 3.5 Post-installation Verification

After installation is complete, run the following checks to confirm success:

```bash
# 1. Check whether the installation directory exists
ls <*install_root_path*>/

# 2. Check the version state in version.cfg (multi-version scenario)
cat <*install_root_path*>/latest/version.cfg

# 3. Check whether the library files are in place (runtime as an example)
ls <*install_root_path*>/<*version_dir*>/<arch>-linux/lib64/ 2>/dev/null

# 4. Check whether the uninstallation script is generated
ls <*install_root_path*>/cann_uninstall.sh
ls <*install_root_path*>/<*version_dir*>/share/info/<package>/script/uninstall.sh

# 5. Verify that permissions meet expectations (see Section 5)
stat -c "%a %U:%G %n" <*install_root_path*>/cann_uninstall.sh   # Should be 740 or 744
```

---

## 4. Uninstallation

### 4.1 Uninstall Content Installed by .run

During installation, each sub-package generates `uninstall.sh` under `share/info/<package>/script/` and registers itself with the master uninstallation script `cann_uninstall.sh` in the installation root directory (permission 740/744, executable only by the installer).

```bash
# Option 1: run the master uninstallation script (uninstalls all registered sub-packages; recommended)
<*install_root_path*>/cann_uninstall.sh

# Option 2: run the uninstallation script of a single sub-package (uninstalls only that sub-package)
<*install_root_path*>/<*version_dir*>/share/info/<package>/script/uninstall.sh

# The uninstallation script also supports options such as --install-path
./uninstall.sh --install-path=/usr/local/Ascend
```

> **Note**: `cann_uninstall.sh` is executable only by the installer or root. If a permission error is reported, run it with the account used at installation time or with root.

### 4.2 Uninstall rpm / deb Packages

```bash
# rpm
sudo rpm -e cann-runtime

# deb (either one)
sudo dpkg -r cann-runtime
sudo apt remove cann-runtime
```

During uninstallation, rpm/deb automatically runs the built-in `prerm` script, which internally follows the same uninstallation logic as `.run`.

### 4.3 Uninstallation Flow

Uninstallation is driven by `version_uninstall()` (`install_common_parser.sh:1533-1588`):

1. **Restore permissions** (`do_create_dirs resetmod`): restores directory write permissions first so the content can be deleted, and cleans up the block information of the package in `db.info`
2. **Clean up the precheck script** (`del_prereq_check`)
3. **Component custom uninstallation** (`package_custom_uninstall`)
4. **Delete files and directories** (`do_remove`): deletes files, symbolic links, and directories in reverse order of `filelist.csv`
5. **Update the version state**: removes the version record of the package from `latest/version.cfg`

> **Protection mechanism**: configuration files marked `configurable=TRUE` that have been modified by the user are **skipped during deletion** (whether a file was modified is determined by sha256 verification, `install_common_parser.sh:1215-1221`). This prevents customized configurations from being deleted by mistake during uninstallation. If configuration files remain after uninstallation, it is expected behavior and you can delete them manually.

---

## 5. Installation Permission Specifications

Installation permissions follow the principle of least privilege (see `docs/en/install/permissions.md` for details) and are set uniformly by `set_install_permissions()` (`install_common_parser.sh:1127-1169`).

**Three installation scenarios**:

| Scenario | Installer | Available Scope | Trigger |
|------|--------|----------|---------|
| Scenario 1 | root | All users in the system | Installed by the root user |
| Scenario 2 | Regular user | Only the installer and group members | Default installation by a regular user |
| Scenario 3 | Regular user | All users in the system | Regular user installation with `--install-for-all` |

**Permission mapping table** (Scenario 1 and Scenario 3 have the same permission values and differ only in owner/group; Scenario 1 is `root:root`, and Scenario 3 is installer:group):

| Resource Type | Scenario 1 / Scenario 3 | Scenario 2 | Description |
|----------|--------|--------|------|
| All directories | 755 | 750 | Directories need the `x` bit to ensure traverse reachability |
| Executable programs (ELF binaries) | 755 | 750 | — |
| Python/Shell scripts (.py/.sh) | 755 | 750 | Uniformly executable |
| Install/uninstall scripts install.sh / uninstall.sh / cann_uninstall.sh | 744 | 740 | Executable only by the installer, preventing unauthorized uninstallation |
| Other files (.so / .a / headers / configuration / documentation) | 644 | 640 | No `x` bit (libraries are loaded by reading) |
| Symbolic links | 777 | 777 | Kernel default |
| `opp/built-in` directories | 555 | 550 | Read-only traversal |

**Key design rationale**:
- **Library files are not given the `x` bit**: `.so`/`.a` are loaded by reading through `ld.so`/`dlopen()` without calling `execve()`, so the `x` bit is not granted per least privilege
- **Directories need the `x` bit**: on Linux, the directory `x` bit is the "traverse/enter" permission, and every level of directory along a path needs the `x` bit
- **`.py`/`.sh` are uniformly executable, and `.pyc` is not given the `x` bit**: `.pyc` is bytecode loaded by the interpreter through import and is a data file
- **Tamper protection (removing write bits) is not adopted**: it is ineffective for root, only prevents accidental operations for regular users, and uninstallation would require "unlock/relock", where the cost outweighs the benefit

---

## 6. End-to-end Example

The following complete example walks through the entire process from packaging to installation to help you get started quickly.

### 6.1 Scenario: Package the runtime Component and Install It on a Production Server

**Step 1: Package on the build machine**

```bash
# Enter the cmake repository directory (assuming the component repositories are already in place in sibling directories)
cd /path/to/CANN_TOP_DIR/cmake

# Package the .run package of runtime (default Release and default run type)
bash build.sh --pkgs=npu-runtime -v

# The artifact is located at
ls build_out/
# Expected: cann-runtime_9.1.0_linux-x86_64.run
```

**Step 2: Copy the artifact to the production server**

```bash
scp build_out/cann-runtime_9.1.0_linux-x86_64.run user@prod-server:/tmp/
```

**Step 3: Install on the production server**

```bash
ssh user@prod-server
cd /tmp
chmod +x cann-runtime_9.1.0_linux-x86_64.run

# Install as root, available to all users
sudo ./cann-runtime_9.1.0_linux-x86_64.run --install-path=/usr/local/Ascend --install-for-all
```

**Step 4: Verify the installation**

```bash
ls /usr/local/Ascend/
cat /usr/local/Ascend/latest/version.cfg
ls /usr/local/Ascend/cann_uninstall.sh
```

**Step 5: Uninstall (if needed)**

```bash
sudo /usr/local/Ascend/cann_uninstall.sh
```

### 6.2 Scenario: Package a deb Package and Install It with apt

```bash
# Build machine: package the deb package
bash build.sh --pkgs=npu-runtime --pkg-type=deb
ls build_out/   # cann-runtime_9.1.0_linux-x86_64.deb

# Target machine: install with apt (resolves dependencies automatically)
sudo apt install ./cann-runtime_9.1.0_linux-x86_64.deb

# Uninstall
sudo apt remove cann-runtime
```

---

## 7. FAQ

### Packaging

**Q1: Running `build.sh` reports `error: --pkgs option is required`**
A: `--pkgs` is a required parameter that specifies the component names to package, such as `--pkgs=npu-runtime` (`build.sh:216-219`).

**Q2: `error: invalid --pkg-type 'xxx'` is reported**
A: The package type must be one of `run`/`rpm`/`deb`/`deb,rpm`/`all` (`build.sh:226-229`). Note that `deb,rpm` uses a comma without spaces.

**Q3: Packaging succeeded but the artifact cannot be found**
A: The artifact is in the `build_out/` directory, not in `build/`. With `--pkg-type=all`, all three types (`.run`/`.rpm`/`.deb`) are generated at the same time.

**Q4: Device cross-compilation failed**
A: Device compilation requires the hcc toolchain provided by the CANN package. If you need only host artifacts, add `--build_host_only` to skip it; if you need device artifacts, confirm that `ASCEND_CANN_PACKAGE_PATH` points to a valid CANN package installation path. For complete troubleshooting, see the "Debugging the superbuild" section in `internals.md`.

### Installation

**Q5: After `.run` installation, other users cannot access the content**
A: By default, a regular user installation is Scenario 2 (directories 750, files 640), accessible only to the installer and the owning group. To make it available to all users, add `--install-for-all` at installation time (enabled automatically when root installs; a regular user adding this parameter switches to Scenario 3).

**Q6: `Unsupported parameters` is reported when using `--install_for_all` (underscore)**
A: The option name of the `.run` package is `--install-for-all` (**hyphen**). The underscore form `--install_for_all` is an option of the internal script `install_common_parser.sh` and is not accepted by the entry script of the `.run` package (most components report `Unsupported parameters`, and some components do not report an error but the parameter has no effect).

**Q7: Configuration files remain after uninstallation**
A: For configuration files marked `configurable=TRUE` that have been modified by the user (sha256 mismatch), deletion is skipped during uninstallation to protect your customized configuration. This is expected behavior; after confirming they are no longer needed, you can delete them manually.

**Q8: `cann_uninstall.sh` reports insufficient permissions**
A: This file is 740/744, executable only by the installer or root. Run it with the account used at installation time or with root.

**Q9: The rpm/deb installation path is not as expected**
A: The installation prefix is determined by `CPACK_PACKAGING_INSTALL_PREFIX=/usr/local/Ascend/cann-<version>` at packaging time (`prepare.cmake:493`). To customize it, modify the component packaging configuration and package again.

**Q10: Multi-version switching does not work properly**
A: Check `<*install_root_path*>/latest/version.cfg` to confirm that the version records are correct. If necessary, clean up invalid version records manually.

---

## 8. Troubleshooting Checklist

When a problem occurs, go through the following checklist item by item; it resolves most common cases:

### Packaging Stage

- [ ] Is `--pkgs` specified? Is the package name in the [Appendix B](#appendix-b-packageable-package-names) list (or does the corresponding component repository exist)?
- [ ] Is the `--pkg-type` value valid (`run`/`rpm`/`deb`/`deb,rpm`/`all`)?
- [ ] Have the CANN component repositories been cloned under `CANN_TOP_DIR`, at the same level as the cmake repository?
- [ ] Do you need device artifacts? If not, have you added `--build_host_only`?
- [ ] Do you need device artifacts and is the CANN package installed? Is `ASCEND_CANN_PACKAGE_PATH` correct?
- [ ] Add `-v` to view detailed output and locate the failing step
- [ ] Check whether `CANN_DEPEND_PACKAGES` in `build/CMakeCache.txt` is as expected

### Installation Stage

- [ ] Has the `.run` package been `chmod +x`?
- [ ] Does the installation path have write permission? (root can install anywhere; a regular user needs write permission on the target path)
- [ ] Is multi-user sharing required? If yes, have you added `--install-for-all` (hyphen)?
- [ ] After installation, check `<*install_root_path*>/latest/version.cfg` to confirm the version records
- [ ] After installation, check whether `<*install_root_path*>/cann_uninstall.sh` is generated
- [ ] Permissions not as expected? Verify with `stat -c "%a %U:%G %n" <*file*>` and compare against [Section 5](#5-installation-permission-specifications)

### Uninstallation Stage

- [ ] Run the uninstallation script with the account used at installation time or with root?
- [ ] Are the remaining configuration files `configurable=TRUE` and modified? (This is expected behavior)
- [ ] Has the package record been removed from `version.cfg` after uninstallation?

---

## 9. Glossary

| Term | Description |
|------|------|
| CANN | Compute Architecture for Neural Networks, the computing architecture ecosystem for Ascend AI processors |
| cmake repository | This repository, the common build/packaging/installation framework of CANN; produces no artifacts itself |
| CANN_TOP_DIR | The common parent directory of all CANN component repositories; automatically resolved by the framework as the parent directory of the cmake repository |
| superbuild | The meta-build project for joint compilation of multiple repositories, with `superbuild/CMakeLists.txt` as the entry point |
| host side | Component code that runs on the host machine (x86_64) |
| device side | Component code that runs on the device (aarch64), generated through cross-compilation |
| staging directory | The temporary installation directory at packaging time; the `.run` package is packed from it |
| `filelist.csv` | The file list that drives directory creation, copying, permission setting, deletion, and other installation/uninstallation actions |
| `version.cfg` | The version state configuration file that records the running/installed versions of each package |
| `cann_uninstall.sh` | The master uninstallation script, located in the installation root directory, aggregating the uninstallation commands of all sub-packages |
| makeself | A tool that packs a directory into a self-extracting `.run` script |
| CPack | The packaging tool of CMake, which generates formats such as `.rpm`/`.deb` |
| Component | A package can contain multiple components, used to distinguish `COMPONENT` at packaging time |

---

## Appendix A: filelist.csv Field Descriptions

`filelist.csv` is generated at the packaging stage (by `FileItem` in `scripts/package/filelist.py`) and parsed by `install_common_parser.sh` at the installation/uninstallation stage. Each row describes an action. Main fields:

| Field | Description |
|------|------|
| `operation` | Action type: `mkdir` (create a directory) / `copy` / `copy_entity` (copy an entity directory) / `move` / `del` (delete) |
| `relative_path_in_pkg` | Source path inside the package |
| `relative_install_path` | Relative installation target path |
| `permission` | Permission bits (for example, 750) |
| `owner_group` | owner:group |
| `softlink` | Symbolic link path to create after installation (NA means none) |
| `pkg_inner_softlink` | Symbolic link path inside the package (NA means none) |
| `configurable` | Whether it is a configuration file (when `TRUE`, not overwritten at installation and not deleted at uninstallation if modified) |
| `hash_value` | File sha256, used at uninstallation to determine whether a configuration file was modified |
| `block` | Block name, used for `db.info` block reuse management |
| `chip` | Set of adapted chips (used with `--chip` filtering) |
| `feature` | Set of features (used with `--feature` filtering) |

---

## Appendix B: Packageable Package Names

The package name-to-source directory mapping is defined in `superbuild/config.cmake` (for the complete list and component details, see "Available package names" in `getting-started.md`):

| Package Name | Source Directory |
|------|---------|
| `npu-runtime` | `runtime` |
| `asc-devkit` | `asc/asc-devkit` |
| `asc-tools` | `asc/asc-tools` |
| `ge-executor` | `ge` |
| `ge-compiler` | `ge` |
| `dflow-executor` | `ge` |
| `hcomm` | `hcomm` (same name by default) |

> For package names not defined in the mapping, the package name itself is used as the directory name by default. For steps to add a package, see the "Extension guide" in `internals.md`.

---

## Appendix C: References and Feedback

**References**

- Joint compilation user guide: `docs/en/superbuild/getting-started.md`
- Superbuild mechanisms: `docs/en/superbuild/internals.md`
- Installation permission specifications: `docs/en/install/permissions.md`
- Overall architecture: `docs/en/architecture.md`
- Repository README: `README.md`

**Feedback and Contributions**

- This guide is based on analysis of the master branch source code of the `cann/cmake` repository, and key conclusions have been verified against the code line by line. If repository code updates make this document inconsistent with reality, feedback is welcome.
- To report documentation errors or suggest improvements, use the repository issues.
- For the contribution guidelines, see `CONTRIBUTING.md`.
