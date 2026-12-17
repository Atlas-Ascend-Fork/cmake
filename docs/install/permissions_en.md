<!-- -----------------------------------------------------------------------------------------------------------
 Copyright (c) 2026 Huawei Technologies Co., Ltd.
 This program is free software, you can redistribute it and/or modify it under the terms and conditions of
 CANN Open Software License Agreement Version 2.0 (the "License").
 Please refer to the License for details. You may not use this file except in compliance with the License.
 THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND, EITHER EXPRESS OR IMPLIED,
 INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT, MERCHANTABILITY, OR FITNESS FOR A PARTICULAR PURPOSE.
 See LICENSE in the root of the software repository for the full text of the License.
----------------------------------------------------------------------------------------------------------- -->

# CANN Installation Permission Specifications

This document defines installation permission specifications for CANN (Compute Architecture for Neural Networks) that do not affect usage while satisfying the principle of least privilege.

| Item | Content |
|------|------|
| Document version | v1.0 |
| Publication date | 2026-07-22 |
| Document status | Finalized |
| Scope | CANN installation on Linux (installed by root or a regular user, shared by multiple users) |

**Contents**:
- Part 1  Specification Principles
- Part 2  Scenarios and Permission Specifications
- Appendix  Rationale for Permission Bit Design

---

## Part 1 Specification Principles

| No. | Principle | Description |
|------|------|------|
| P1 | **Least privilege** | Grants only the permission bits required to complete the functions and eliminates redundant permissions. It distinguishes "files that must be executed by the kernel or an interpreter" (given the `x` bit) from "files that are only read" (not given the `x` bit); dynamic libraries, static libraries, headers, configuration files, and documentation are read rather than executed, so they carry no execute bit. |
| P2 | **Usability first** | Permission settings must not block normal usage. Directories must open the traverse bit (`x`) and read bit (`r`) to users to ensure reachability; at the file layer, the execute bit is granted only as needed per P1 (directory traverse reachability is no lower than the accessibility of the files inside). |
| P3 | **Layered by user scope** | Layers by user scope: (1) available to all users; (2) available only to the installer and the installation group, and unavailable to other users. The `other` and `group` bits control the two scopes respectively, and the bits of an unused scope are cleared to zero. |

---

## Part 2 Scenarios and Permission Specifications

### 2.1 Scenario Definitions

| Scenario | Installer | Available Scope | Control Policy |
|------|--------|----------|----------|
| **Scenario 1** | root | All users in the system can read and execute the installed content | The `other` bits are open to all users |
| **Scenario 2** | Regular user (default) | Only the installer and members of the owning group can read and execute; other users have no access permission | The `group` bits are open to the owning group, and the `other` bits are all cleared to zero |
| **Scenario 3** | Regular user (`--install-for-all`) | All users in the system can read and execute the installed content | The `other` bits are open to all users |

> **Examples**:<br>Installation by the root user is Scenario 1, where the content is available to all users.<br>Installation by regular user A (owning group g1): by default (Scenario 2), only A and members of g1 can use it; with `--install-for-all` (Scenario 3), all users can use it.

**Relationship between scenarios**: Scenario 2 → Scenario 3 (adding `--install-for-all` when a regular user installs): the `other` bits are opened (for example, 750→755 and 640→644), extending the available scope from the installer and the owning group to all users; symbolic links remain 777.

### 2.2 Permission Mapping Table

> **Owner/group**: Scenario 1 uses `root:root`; Scenarios 2/3 use installer:installation group. Scenario 1 and Scenario 3 have the same permission values and differ only in owner/group.

| Resource Type | Scenario 1 | Scenario 2 | Scenario 3 | Description |
|----------|--------|--------|--------|------|
| All directories | 755 | 750 | 755 | — |
| **Executable programs** (ELF binaries) | 755 | 750 | 755 | — |
| **Python/Shell scripts** (`.py`/`.sh`) | 755 | 750 | 755 | Uniformly executable (see A.4) |
| **Install/uninstall scripts** such as `install.sh`/`uninstall.sh`/`cann_uninstall.sh` | 744 | 740 | 744 | Executable only by the installer, preventing unauthorized users from triggering uninstallation/reinstallation |
| **Other files** | 644 | 640 | 644 | `.so`/`.a` and so on, without the x bit (see A.3) |
| **Symbolic links** | 777 | 777 | 777 | Kernel default; Linux does not check the permissions of symbolic links themselves, and actual access control is determined by directories and target files |

### 2.3 User Capability Matrix

| Scenario | User | Traverse Directories | Execute Programs/Scripts | Load .so | Read Headers/Configuration/Documentation | Modify/Delete Files |
|------|--------|----------|--------------|----------|---------------------|--------------|
| Scenario 1/3 | Installer | ✅ | ✅ | ✅ | ✅ | ✅ |
| Scenario 1/3 | Other users | ✅ | ✅ | ✅ | ✅ | ❌ |
| Scenario 2 | Installer | ✅ | ✅ | ✅ | ✅ | ✅ |
| Scenario 2 | Members of the installation group | ✅ | ✅ | ✅ | ✅ | ❌ |
| Scenario 2 | Other users | ❌ | ❌ | ❌ | ❌ | ❌ (directories 750 block traversal) |

> **Note**: Install/uninstall scripts (744 in Scenarios 1/3 and 740 in Scenario 2) are executable only by the installer, not by other users.

---

## Appendix Rationale for Permission Bit Design

### A.1 Why Tamper Protection (Removing Write Bits) Is Not Adopted

Tamper protection means removing the write bits of the installed content (including for the installer) so that everyone has read-only access; modifications require restoring the write bits first with `chmod u+w`. This specification does not adopt this design, for the following reasons:

| User | Actual Effect of Tamper Protection |
|--------|-----------------|
| root installer | root bypasses DAC checks and can write any file directly; the write bit makes no difference, so tamper protection provides no defense |
| Regular user installer | The installer owns the files and can restore the write bits with `chmod u+w` at any time before modifying them, so tamper protection is not a real barrier and only prevents accidental operations |
| Other users | In Scenarios 1/3, other users have no write bits anyway; in Scenario 2, other users have no access permission. Standard permissions already block write operations, which has nothing to do with tamper protection |

> **Conclusion**: Tamper protection is ineffective for the root installer, only prevents accidental operations (not a real barrier) for the regular user installer, and is redundant with standard permissions for other users. Its costs are significant: uninstallation/reinstallation requires an "unlock → operate → relock" process, `.pyc` files must be precompiled, and it is incompatible with package managers. On balance, the protection gains do not justify the cost of introducing it, so it is not adopted.

### A.2 Why Directories Need the `x` Bit

On Linux, the `x` bit of a directory means "traverse/enter" permission, not "execute". For a user to access any subpath, **every level of directory** along the path must have the `x` bit. Therefore:
- Scenarios 1/3: directories are `755`, other has `x`, and all users can traverse to any subdirectory.
- Scenario 2: directories are `750`, other has no `x`, and other users cannot enter even the root directory, completely blocking access.

### A.3 Why Library Files `.so`/`.a` Use 644/640 Instead of 755

| Basis | Description |
|------|------|
| Loading mechanism | The dynamic linker `ld.so`/`dlopen()` and the static linker load by **reading file contents** without calling `execve()`, so the files are not required to have the `x` bit |
| Least privilege (P1) | `.so`/`.a` files are library data that is read, so they are not given the `x` bit per P1 |

> **Conclusion**: Not giving library files the `x` bit complies with least privilege. Scenarios 1/3 use 644 and Scenario 2 uses 640. All loading mechanisms of `.so` (`dlopen()` and `ld.so`) load by reading file contents and do not depend on the `x` bit.

### A.4 Why `.py`/`.sh` Scripts Are Uniformly Executable While `.pyc` Is Not Given the Execute Bit

A `.pyc` file is a bytecode cache file produced when the Python interpreter compiles a `.py` source file. The interpreter **reads it and loads it into memory for execution** at `import` time, rather than executing it directly through the kernel `execve()` call, so it is "data that is read" and must not be given the `x` bit per P1. `.py`/`.sh` scripts, in contrast, can be executed through `execve()` (when they have a shebang), so they are uniformly given execute permission.

| Aspect | `.py`/`.sh` Scripts | `.pyc` Bytecode |
|--------|-----------|---------------|
| Execution mode | Can be executed directly by the kernel through `execve()` (when they have a shebang) | Only loaded by the interpreter through `import`; cannot be `execve()`d |
| Permission category | Uniformly executable (755 in Scenarios 1/3 and 750 in Scenario 2) | Classified as data files per P1 (644 in Scenarios 1/3 and 640 in Scenario 2) |
| Has the x bit | Yes | No |

> **Trade-off**: Making `.py`/`.sh` uniformly executable (including library modules that are imported) gives library modules a redundant `x` bit, slightly deviating from P1. However, for text scripts, the `x` bit itself does not directly create a privilege escalation risk (execution still requires an interpreter); the uniform rule greatly reduces maintenance costs and keeps `bin/` symbolic links usable (symbolic links under `bin/` point to scripts, and without the x bit on a script the link cannot be executed directly). **This is a P1 exception explicitly allowed by the specification and does not set a precedent for deviating from P1 in other scenarios.** `.pyc` files are treated as data files and are not given the x bit.
