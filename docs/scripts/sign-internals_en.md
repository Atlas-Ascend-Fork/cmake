<!-- -----------------------------------------------------------------------------------------------------------
 Copyright (c) 2026 Huawei Technologies Co., Ltd.
 This program is free software, you can redistribute it and/or modify it under the terms and conditions of
 CANN Open Software License Agreement Version 2.0 (the "License").
 Please refer to the License for details. You may not use this file except in compliance with the License.
 THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND, EITHER EXPRESS OR IMPLIED,
 INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT, MERCHANTABILITY, OR FITNESS FOR A PARTICULAR PURPOSE.
 See LICENSE in the root of the software repository for the full text of the License.
----------------------------------------------------------------------------------------------------------- -->

# Code Signing Implementation Notes

> Script location: `scripts/sign/` (`add_header_sign.py`, `community_sign_build.py`) and `scripts/signtool/` (`esbc_header/`, `image_pack/`, `image_extract/`)

This document is for maintainers. It describes the design principles, module responsibilities, data flows, and key design decisions of the signing system. For the user guide, see [sign-guide.md](sign-guide_en.md).

## 1. Design Goals

CANN images must be security-hardened before release: binding version information, security version numbers, and image digests, and creating CMS digital signatures when required. The signing system must meet the following goals:

- **Configuration-driven**: different images have different signing requirements (whether to sign, signature type, version number, security version number, and so on), declared through an XML configuration file rather than hardcoded.
- **Flow orchestration**: signing involves multiple steps (attaching the ESBC header, generating digests, CMS signing, attaching the file header), which requires an orchestrator to coordinate execution order and error handling.
- **Replaceable signing backend**: the community edition uses signatrust_client for CMS signing, while enterprises may use different signing services, so the signing backend should be replaceable.
- **Secure execution**: subprocess calls must prevent command injection; temporary files must be cleaned up reliably to prevent residuals from being packaged.
- **CMake integration**: the signing step should be part of the CMake build flow, triggered automatically when `build.sh --enable-sign` is used.

## 2. Module Architecture

### 2.1 Role Layering

The signing system has three layers, each with clear responsibilities and one-way dependencies:

```
┌─────────────────────────────────────────────────────────────────┐
│  *CMake integration layer*                                      │
│  add_cann_sign_file() — creates a custom command and copies     │
│  files to the signing directory before triggering signing       │
└──────────────────────────┬──────────────────────────────────────┘
                           │ *calls*
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│  *Orchestration layer* (*scripts/sign/*)                        │
│  add_header_sign.py — parses the configuration, schedules the   │
│  4-step flow, handles errors, and cleans up temporary files     │
│  community_sign_build.py — CMS signing executor (CRL            │
│  preparation, signing, verification)                            │
└──────────────────────────┬──────────────────────────────────────┘
                           │ *calls*
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│  *Tool layer* (*scripts/signtool/*)                             │
│  esbc_header.py — writes the 256-byte ESBC secondary header     │
│  ini_gen.py — computes the SHA256 digest of the image           │
│  image_pack.py — writes the BIOS header struct and packs the    │
│  image regions                                                  │
│  ci_img_handler.py — extracts the original image from an        │
│  image with headers                                             │
└─────────────────────────────────────────────────────────────────┘
```

- The **CMake integration layer** is responsible only for "when to sign" and "which files to sign", not for signing details.
- The **orchestration layer** handles "how to sign" — parsing the configuration, scheduling tools in order, handling errors, and cleaning up.
- The **tool layer** consists of atomic operations; each tool completes one independent image processing task and is invoked by the orchestration layer through a subprocess.

### 2.2 Module Responsibilities

| Module | Responsibility | Input | Output |
|------|------|------|------|
| `add_header_sign.py` | Orchestrator: parses the configuration and schedules the 4-step flow | Image directory + configuration XML + signing flag | Image with headers attached |
| `community_sign_build.py` | CMS signing executor | List of files to sign | `.p7s` signature files |
| `esbc_header.py` | ESBC header tool | Original image + version/nvcnt/tag | Image with the 256B header attached |
| `ini_gen.py` | Digest generation tool | Image list XML | One `.ini` digest file per image |
| `image_pack.py` | Image header attachment tool | Image + signature/digest/CRL | Packaged image (header struct, image regions, and associated data) |
| `ci_img_handler.py` | Image extraction tool | Image with headers attached | Original image (reverse operation) |

### 2.3 Invocation Chain

```
build.sh --enable-sign
    │
    ▼
add_cann_sign_file (CMake)
    │  *Copies INPUT → the signatures_${safe_input_name}/ directory (unique per target)*
    │  *Sets sign_flag per ENABLE_SIGN*
    │  *Dispatches by script extension (.py / .sh)*
    │
    ▼
add_header_sign.py (*orchestrator*)
    │
    ├── *Parses bios_check_cfg.xml → configuration dict*
    │
    └── add_bios_header (*4-step flow; cleans residual sign_tmp before starting*)
            │
            ├── *Step 1: attach the ESBC header* → esbc_header.py
            ├── *Step 2: generate the ini digest* → ini_gen.py
            ├── *Step 3: CMS signing* → community_sign_build.py → signatrust_client
            └── *Step 4: attach the file header* → image_pack.py
```

## 3. Orchestrator Design Principles

### 3.1 Four-Step Flow

The core of `add_header_sign.py` is the `add_bios_header` function, which orchestrates four steps in a fixed order:

| Step | Function | Purpose | Execution Condition |
|------|------|------|----------|
| 1. Attach the ESBC header | `add_bios_esbc_header` | Writes the 256-byte ESBC secondary header to images configured with nvcnt | Always runs (judged per image by nvcnt) |
| 2. Generate the ini digest | `build_inifile` | Generates a SHA256 digest file for CMS-type images | Signing mode only |
| 3. CMS signing | `build_sign` | Creates p7s signatures for the `.ini` digests of all CMS-type images | Signing mode only |
| 4. Attach the file header | `build_image_pack_cmd` + `image_pack.py` | Attaches the final file header to each image | Always runs (the command differs by signing mode) |

**Rationale for the step order**:

- The ESBC header must be attached first because it contains the SHA256 digest of the image, and later steps modify the image content.
- The ini digest is generated before signing because the signing tool signs the ini file (which contains the image hash) rather than the image directly.
- CMS signing completes before header attachment because the p7s signature file must be embedded at the end of the image during attachment.
- Header attachment is the last step; it packs all artifacts (signature, digest, CRL) into the final image.

### 3.2 Two Operating Modes

| Mode | sign_flag | Steps Run | Output |
|------|-----------|----------|------|
| Non-signing mode | `"true"` | Steps 1 + 4 (basic header) | Image with the ESBC header + BIOS byte header |
| Signing mode | `"true"` | Steps 1-4 (complete flow) | Image with the ESBC header + BIOS header + CMS signature + ini digest + CRL |
| Skip mode | `"false"` | None (returns directly) | No operations |

**Early-exit design for `sign_flag == "false"`**: when `ENABLE_SIGN=OFF`, the CMake layer sets `sign_flag` to `"false"` and the orchestrator returns success directly without running any header attachment or signing. This means "unsigned" and "not processed at all" are the same state. For "attach headers without signing", use `sign_flag="true"` and leave `type` empty in the configuration file.

### 3.3 Configuration Parsing Design

In the configuration file `bios_check_cfg.xml`, each `<item>` node describes the signature attributes of an image. Parsing flow:

1. **XML reading**: parsed using `xml.etree.ElementTree`; on failure, `None` is returned instead of an exception being thrown.
2. **Attribute validation**: `input` and `output` are required; `tag` is required when `type` contains `cms`.
3. **Version filling**: when a node does not configure `version`, it is filled with the `--version` parameter passed in from the command line.
4. **File filtering**: checks whether image files exist; missing files are skipped with a warning, without interrupting the flow.
5. **Configuration object construction**: attributes are parsed through the `AddHeaderConfig.from_xml()` factory method, and unconfigured attributes use default values.

**dataclass design of `AddHeaderConfig`**:

The configuration class uses the `@dataclass` decorator together with a `_CONFIG_ATTR_MAP` mapping table (a list of XML attribute name → field name → default value triples), and `from_xml()` iterates this table to parse attributes. This avoids repeating the `if attr in node.attrib` pattern for every attribute; adding a new attribute requires only one line each in the mapping table and the dataclass.

### 3.4 Temporary File Management

The signing flow produces intermediate files (image copies, ini digests, p7s signatures), stored in the `sign_tmp/` temporary directory.

**Design principles**:
- The temporary directory is created under `sign_file_dir` (`sign_tmp/`), reusing the CMake layer's unique-per-target staging directory for parallel isolation (see §7 Parallel Signing Design).
- Intermediate artifacts such as CRL/DER are also placed under `sign_file_dir`; no path is shared in the source tree.
- Before the flow starts, the residual `sign_tmp/` directory from the last run is deleted to prevent residual files from interfering with this signing run; after the flow ends, the `sign_tmp/` directory is kept for troubleshooting.
- Final cleanup of residual directories requires a full build directory cleanup (`rm -rf build/`); `make clean` does not delete the staging directories (see §7.4).

**Directory structure preservation**: files inside the temporary directory keep the same relative directory structure as the original images, avoiding conflicts between files of the same name in different subdirectories. All `os.makedirs` calls use `exist_ok=True`, allowing the same directory to be created multiple times.

### 3.5 One-shot Signing Design

`build_sign` uses a two-stage design:

- **Stage 1 (collect + copy)**: iterates the configuration, copies all files that need CMS signing to the temporary directory, and collects the corresponding ini file paths.
- **Stage 2 (one-shot signing)**: passes all ini file paths as arguments and invokes `community_sign_build.py` once.

**Why not sign file by file**:

| Approach | Subprocess Calls | CRL Preparations | Risk |
|------|---------------|-------------|------|
| Per-file invocation | N | N | In the old implementation, commands accumulated in the loop, causing duplicate signatures |
| One-shot invocation | 1 | 1 | None |

`community_sign_build.py` also signs file by file internally, but the CRL is prepared only once. The one-shot invocation reduces subprocess startup overhead and avoids the command accumulation bug.

### 3.6 ini Digest File Format

`ini_gen.py` generates one `.ini` digest file for each image with `type="cms"`. The content is **a single line of text** in the format `tag,   SHA256 hash value;`:

```
a_firmware,   e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855;
```

| Field | Description | Source |
|------|------|------|
| `tag` | Image tag, corresponding to the `tag` attribute in the configuration file | `<item tag="...">` in `bios_check_cfg.xml` |
| `SHA256 hash value` | SHA256 digest of the image file (a 64-digit hexadecimal string) | Calculated by `ini_gen.py` by reading the image file (`hashlib.sha256`, 4K blocks) |

**Generation logic** (`ini_gen.py:85-102`):
1. Reads `path` (image path) and `tag` of each `<image>` node in `image_info.xml`
2. Computes the hash of the image file with SHA256 (`cal_image_hash`, reading in 4K blocks)
3. Concatenates `tag` and the hash with `,   ` (comma + 3 spaces), appends `;\n` at the end, and writes `${ini_name}.ini`

**Why this format**: it is the agreed format that `image_pack.py` parses when attaching headers. During attachment, `image_pack.py` reads the file through the `-ini` parameter, extracts the tag and hash, and embeds them into the `code_hash` field (64 bytes) of the BIOS header. At startup, the verifier recomputes the image SHA256 and compares it with the hash in the ini to verify image integrity.

> Note: images with `position="before_header"` use `cal_fs_image_hash`, appending `;dm-roothash,<roothash>` after the hash for dm-verity root hash verification of file system images. Regular images use `cal_image_hash`, containing only the pure SHA256 hash.

### 3.7 Artifact Type Query Mechanism

Before signing, the orchestrator obtains the artifact extension and certificate type of the signing script through two query flags, used to construct the `image_pack.py` command:

| Query Flag | Return Value | Example |
|-----------|--------|------|
| `--print-sign-ext` | Signature artifact extension (with the dot) | `.p7s` / `.cms` |
| `--print-certtype` | Certificate type (hexadecimal string) | `0x1` / `0x2` / `0xFFFFFFFF` |

**Design rationale**: the signature format and certificate type are intrinsic properties of the signing executor, not external configuration. Having the script declare them itself (`print` then exit) while the orchestrator passively receives them eliminates the configuration drift risk of "external configuration inconsistent with the script's actual behavior".

**Query flow** (before step 3 of `add_bios_header`):

```
query_sign_ext(sign_tool_path)
  → python3 <sign_script> --print-sign-ext
  → *last non-empty line of stdout* = ".p7s"
  → *falls back to ".p7s" on failure*

query_certtype(sign_tool_path)
  → python3 <sign_script> --print-certtype
  → *last non-empty line of stdout* = "0x1"
  → str(int("0x1", 0)) = "1"  # converted to decimal
  → *falls back to "1" on failure*
```

**Backward compatibility**: when an old script does not recognize the query flags, argparse exits with an error, `safe_run_cmd` returns failure, and the orchestrator falls back to the default values (`.p7s`/`1`) so signing proceeds normally. This works because the queries are independent pre-calls whose failure does not affect the subsequent signing commands.

**Parallel safety**: the queries are stateless operations; the script only `print`s static constants and exits, without reading or writing files or depending on global state, so parallel queries from multiple signing targets have no races.

## 4. CMS Signing Executor Design Principles

### 4.1 Signing Flow

`community_sign_build.py` performs the actual CMS signing. The flow has three steps:

1. **Prepare the CRL**: the CRL (certificate revocation list) is used to verify the validity of the signing certificate.
2. **Sign file by file**: invokes signatrust_client to create a detached p7s signature for each `.ini` digest file (the signing target is the ini digest, not the image itself).
3. **Verify results**: checks that each `.ini.p7s` file exists and is non-empty.

### 4.2 CRL Preparation Strategy

```
*CRL_FILE_PATH set and the file exists?*
    ├── *Yes → use the local file directly (download skipped)*
    └── *No → download remotely to the script directory*
            ├── *Retry up to 3 times (with timeout handling)*
            └── *All attempts failed → return None and abort signing*
```

**Design highlights**:
- **Local first**: the `CRL_FILE_PATH` environment variable lets you specify a local CRL file, avoiding remote downloads for every signing run. This matters for offline and network-restricted environments.
- **Download to a per-target directory**: the CRL is downloaded to `sign_file_dir/` (passed in by the `--crl-dir` parameter); per-target isolation avoids parallel conflicts. The `CRL_FILE_PATH` environment variable can specify a globally shared local CRL, skipping the download.
- **Retry mechanism**: network downloads may fail, so at most 3 retries are made, each with a 60-second timeout. `check=False` keeps curl from throwing an exception on failure; the return code is checked and handled uniformly in the loop.

### 4.3 Signing Command Construction

Invocation parameters of signatrust_client:

| Parameter | Value | Description |
|------|-----|------|
| `--config` | `SIGN_CLIENT_CONFIG` | signatrust_client configuration file |
| `add` | — | Subcommand: add a signature |
| `--file-type` | `p7s` | Output format: PKCS#7 detached signature |
| `--key-type` | `x509` | Certificate type: x509 |
| `--key-name` | `SignCert` | Signing certificate name |
| `--detached` | — | Detached mode (signature separated from the file) |
| `--timestamp-key` | `TimeCert` | Timestamp certificate name |
| `--crl` | CRL path | Certificate revocation list |

Commands are built in list format and executed with `shell=False`, eliminating command injection risks.

### 4.4 Signature Verification

After signing, the `.p7s` file of each signed file is verified:

- **Existence check**: the p7s file must exist.
- **Non-empty check**: the p7s file size must be greater than 0, preventing residual empty files from being misjudged as success.
- **Empty-list guard**: if no file was signed (all skipped), it is treated as failure.

The p7s file is generated by signatrust_client in the same directory as the input file, named `input file name + ".p7s"`.

## 5. Image Header Structure and Final File Format

### 5.1 Comparison of Final File Formats in the Two Modes

The header-attached image file consists of multiple regions; the difference between signing mode and non-signing mode is whether the CMS signature area is included. When `-S` is not passed (default), `image_pack.py` writes the BIOS header struct at file offset 0, and the original input image starts at offset `0x2000`; if step 1 has generated the ESBC header, it is at the beginning of the original input image. The following uses `position="after_header"` (default) as an example:

**Non-signing mode (headers attached, no signing)**:

```
┌─────────────────────────────────────────┐
│ *BIOS header struct (0x600 bytes)*      │  ← *written by image_pack.py*
│   preamble / head_len / code_hash /     │
│   magic_number / nvcnt, and other       │
│   struct fields                         │
├─────────────────────────────────────────┤
│ *File area after the struct (to image   │
│   offset 0x2000)*                       │
│   *certificate and signature positions  │
│   are set by offset fields in the       │
│   struct*                               │
├─────────────────────────────────────────┤
│ *Original input image area (from        │
│   offset 0x2000)*                       │
│   *ESBC header (if any, 256 bytes) +    │
│   original image data*                  │
└─────────────────────────────────────────┘
```

**Signing mode (headers attached + signing)**:

```
┌─────────────────────────────────────────┐
│ *BIOS header struct (0x600 bytes)*      │  ← *written by image_pack.py*
│   preamble / head_len / code_hash /     │
│   magic_number / nvcnt, and other       │
│   struct fields                         │
├─────────────────────────────────────────┤
│ *File area after the struct (to image   │
│   offset 0x2000)*                       │
│   *certificate and signature positions  │
│   are set by offset fields in the       │
│   struct*                               │
├─────────────────────────────────────────┤
│ *Original input image area (from        │
│   offset 0x2000)*                       │
│   *ESBC header (if any, 256 bytes) +    │
│   original image data*                  │
├─────────────────────────────────────────┤
│ *CMS signature area (4K aligned)*       │  ← *signing mode only*
│   12B header tag ("cms" + length) +     │
│   p7s signature data                    │
├─────────────────────────────────────────┤
│ *ini digest area (16K aligned)*         │  ← *signing mode only*
│   12B header tag ("ini" + length) +     │
│   SHA256 digest                         │
├─────────────────────────────────────────┤
│ *CRL area (2K aligned)*                 │  ← *signing mode only*
│   12B header tag ("crl" + length) +     │
│   CRL revocation list                   │
└─────────────────────────────────────────┘
```

**Differences between the two modes**:

| Region | Non-signing Mode | Signing Mode |
|------|-----------|----------|
| ESBC header (256B) | Present (when nvcnt is non-empty) | Present (when nvcnt is non-empty) |
| BIOS header struct (0x600 bytes) | Present (basic parameters: version/nvcnt/tag) | Present (complete parameters: including cms/ini/crl paths) |
| Original image data | Present | Present |
| CMS signature area | Absent | Present (p7s detached signature) |
| ini digest area | Absent | Present (SHA256 hash value) |
| CRL area | Absent | Present (certificate revocation list in DER format) |

Compared with non-signing mode, signing mode adds three appended areas at the end of the file (CMS signature + ini digest + CRL). Each area is preceded by a 12-byte header tag (`"cms"`/`"ini"`/`"crl"` + 4-byte length), making it easy for extraction tools to locate and parse by type.

### 5.2 ESBC Secondary Header Field Layout (256 bytes)

Written by `esbc_header.py`, containing the security metadata of the image:

| In-header Offset | Field | Size | Description |
|----------|------|------|------|
| 0x00 | code_tag | 16B | Image tag (ASCII) |
| 0x10 | nvcnt | 4B | Security version number (for anti-rollback) |
| 0x14 | hash_alg | 4B | Hash algorithm (0 = SHA256) |
| 0x18 | code_hash | 64B | Image SHA256 digest |
| 0x58 | code_offset | 4B | Image data offset (before_header=0, after_header=0x100) |
| 0x5c | code_len | 4B | Image data length |
| 0x60 | reserved1 | 8B | Reserved field, written as 8 zero bytes |
| 0x68 | ver_value | 16B | Version string |
| 0x78 | magic_num | 4B | ESBC magic (`0x3a3aaa33`) |
| 0x7c | sign_enable_field | 4B | Signing enable flag (`0x4`) |
| 0x80 | hashtree_offset | 4B | Hash tree offset (`0x20000` = 128K) |
| 0x84 | hw_logic_version | 4B | Hardware logic version |
| 0x88 | image_version | 4B | Image version (magic `0x564D` + version 0) |
| 0x8c | hwheader_offset | 4B | Hardware header offset (256) |
| 0x90 | reserved2 | 112B | Filled with `0xff` |
| — | Total | 256B | Consistent with the `struct.Struct` format length |

**position semantics**:
- `after_header` (default): the ESBC header precedes the image data (offset 0x100), header first and data after.
- `before_header`: the ESBC header follows the image data, data first and header after.

**Idempotency protection**: before writing, the first 4 bytes of the file are checked against the final image BIOS header preamble (`0x55aa55aa`); images with full headers attached are skipped, preventing the whole pipeline from running again (same detection in `image_pack.py`). Note that the ESBC header's own magic (`0x3a3aaa33`, at in-header offset 0x78, in the data area of the final image) is not involved in the detection.

### 5.3 BIOS Header Struct and File Offsets (`head_len=0x600`)

The BIOS header struct packed by `hi_platform/platform.py` with `struct.Struct(...)` is `0x600` (1536 bytes) long, and the `head_len` field is set to `0x600`. In the default layout shown in this section (`head_type=0`, no `-S` passed, `position=after_header`), the struct occupies file offsets `[0x0000, 0x0600)`; `0x600` is the struct length, not the total length of all regions before the certificates, signatures, and image data. The offsets below are absolute file offsets in that layout and must not be judged out of bounds based on `head_len`:

```
*Field positions inside the struct:*
Offset 0x0000  preamble (0x55AA55AA)                 — *header tag*
Offset 0x0018  head_len (0x600)                      — *BIOS header struct length*
Offset 0x0040  code_hash (32B SHA256)                 — *image hash*
Offset 0x0580  magic_number + file_size              — *file identity and size*
Offset 0x0590  nvcnt_magic(0x5A5AA5A5) + nvcnt       — *security version number*

*Values of the offset fields in the struct (absolute file offsets):*
sub_key_cert_offset = 0x0600; sub_cert_len = 0x618  — *sub key certificate position and length*
sign_offset = 0x0E00; sign_len = 512                 — *RSA signature area [0x0E00, 0x1000)*
img_offset = 0x2000                                  — *start of the original image data*

*File regions:*
[0x1000, 0x2000)                                     — *not part of the 0x600-byte struct; its content is not defined in this section*
File tail     *CMS signature (4K aligned) + ini (16K aligned) + CRL (2K aligned)*
```

`sub_key_cert_offset`, `sign_offset`, and `img_offset` are absolute file offset values saved inside the struct, not the storage positions of these fields within the struct. The regions pointed to by the certificates and signatures all lie outside the `[0x0000, 0x0600)` struct; the default path writes the original input image at `0x2000`, so there is still a file region between the end of the struct and the start of the image, and they must not be merged into a so-called `0x600`-byte "complete header". `before_header` and non-default `head_type` use different offset calculations; this diagram describes only the default layout above.

**Tail-append design**: the CMS signature, ini digest, and CRL are appended at the end of the file per their alignment requirements, each preceded by a 12-byte header tag (`"cms"`/`"ini"`/`"crl"` + length), for easy location by extraction tools.

### 5.4 certtype Certificate Types

The `-certtype` parameter of `image_pack.py` distinguishes the source of the signing certificate:

| Value | Meaning |
|-----|------|
| `0x1` | Community certificate — used by community edition signing |
| `0x2` | Client certificate |
| `0xFFFFFFFF` | Vendor certificate (HW certificate) — default value of `image_pack.py` |

The orchestrator obtains the certificate type by querying the signing script (the `--print-certtype` flag) instead of hardcoding it. `community_sign_build.py` declares `0x1`; custom signing scripts can declare `0x2` or `0xFFFFFFFF`. On query failure, it falls back to `0x1` (compatible with un-updated third-party scripts).

> **Note**: the `-certtype` parameter of `image_pack.py` uses `type=int`. The orchestrator must convert hexadecimal values (such as `0xFFFFFFFF`) into decimal strings (`4294967295`) before passing them in; otherwise `int("0xFFFFFFFF")` raises an error.

## 6. CMake Integration Principles

### 6.1 The add_cann_sign_file Function

The CMake public API `add_cann_sign_file` creates a custom command and target:

1. **Input normalization**: a relative-path `INPUT` is resolved to an absolute path under `${CMAKE_CURRENT_BINARY_DIR}`.
2. **Output path**: automatically generates `${CMAKE_CURRENT_BINARY_DIR}/signatures_${safe_input_name}/<input_name>` (a separate directory per target).
3. **Script selection**: the `CUSTOM_SIGN_SCRIPT` variable overrides the default signing script, which defaults to `community_sign_build.py`.
4. **Signing flag**: the `ENABLE_SIGN` variable is converted into a `"true"`/`"false"` string.
5. **Script dispatch**: dispatches by script extension — `.py` goes through the full orchestration flow, and `.sh` executes directly.
6. **Custom command**: three steps `make_directory → copy → sign_cmd`; `VERBATIM` ensures arguments are passed safely.
7. **Returned path**: the signature file path is returned to the caller through `RESULT_VAR`.

### 6.2 Script Dispatch Mechanism

| Script Type | Invocation | Applicable Scenario |
|----------|----------|----------|
| `.py` | `python3 add_header_sign.py <dir> <flag> --bios_check_cfg=<cfg> --sign_script=<builder> --version=<ver>` | Community edition default flow |
| `.sh` | `bash <script> <output> <config> <flag>` | Enterprise custom flow |

`.py` scripts go through the complete 4-step orchestration flow (`add_header_sign.py` → `community_sign_build.py`). `.sh` scripts execute directly and handle all logic themselves.

### 6.3 Key Variable Flow

```
build.sh --enable-sign
    → CMake: ENABLE_SIGN=ON
        → sign_flag="true"
            → add_header_sign.py: add_sign="true"
                → *build_inifile/build_sign run*
                → *build_image_pack_cmd builds the complete command*
```

The version number is passed to the orchestrator through the CMake `--version` parameter and finally written into the `ver_value` field of the image header. The version number is provided by the `VERSION` parameter (required) of `add_cann_sign_file`.

## 7. Parallel Signing Design

The signing flow supports `make -jN` parallel builds, with multiple signing targets running at the same time. This section describes the isolation principle and path layout.

### 7.1 Isolation Principle

The core of parallel safety is **per-target independent intermediate artifact paths**. The CMake layer creates a separate staging directory for each signing target, and all intermediate artifacts of the Python script layer are inside that directory; no path is shared in the source tree:

```
${CMAKE_CURRENT_BINARY_DIR}/signatures_${safe_input_name}/     ← *created by the CMake layer, unique per target*
    ├── ${input_name}                                          ← *final output (image_pack.py overwrites the image in place after headers are attached)*
    ├── SWSCRL.crl                                             ← *CRL download (when CRL_FILE_PATH is unset)*
    ├── SWSCRL.der                                             ← *DER conversion output*
    └── sign_tmp/                                              ← *temporary directory (residuals cleaned before start, kept after the flow ends)*
        ├── image_info.xml                                     ← *ini_gen.py input (image manifest)*
        ├── ${ini_name}.ini                                    ← *ini_gen.py output (image SHA256 digest; the signing target)*
        ├── ${file}                                            ← *copied image (referenced by the signing tool; not the signing target)*
        └── ${ini_name}.ini.p7s                                ← *signatrust_client output (CMS detached signature over the .ini)*
```

> **Signing target note**: the CMS signature targets `${ini_name}.ini` (the SHA256 digest file of the image), not the image itself. `${file}` is an image copy provided for the signing tool to reference the path; it is not the signing target. During header attachment, `image_pack.py` embeds the p7s signature and the ini digest into the image header at the same time, so the verifier both checks the signature validity and compares the image hash integrity.

### 7.2 Two-Layer Isolation

| Layer | Path Source | Isolation Mechanism |
|---|---------|---------|
| **CMake layer** | `signatures_${safe_input_name}/` | `function/prepare.cmake` generates the directory name from the input file name, unique per target |
| **Python layer** | `sign_file_dir/sign_tmp/`, `sign_file_dir/SWSCRL.crl`, `sign_file_dir/SWSCRL.der` | `add_header_sign.py` and `community_sign_build.py` derive all intermediate artifact paths from `sign_file_dir` (the staging directory passed in by the CMake layer) |

`sign_file_dir` is passed from the CMake layer to `add_header_sign.py` as the first positional parameter and then to `community_sign_build.py` through `--crl-dir`, ensuring both layers use the same isolated directory.

### 7.3 CRL Reuse and Isolation

Resolution order of the CRL file path (consistent in `add_header_sign.py` and `community_sign_build.py`):

1. The `CRL_FILE_PATH` environment variable is set and the file exists → reuse directly (pre-provisioned in the CI environment, no download)
2. Otherwise → download/generate to `sign_file_dir/SWSCRL.crl` (independent per target)

Setting `CRL_FILE_PATH` in the CI environment avoids repeated downloads per target; when unset, the CRL is only a few KB, so the overhead of one download per target is negligible. The DER is converted from the CRL and also placed under `sign_file_dir`; the per-target independent directories eliminate cross-process TOCTOU races.

### 7.4 Cleanup Strategy

- The `sign_tmp/` subdirectory deletes the last residual before each `add_bios_header` starts and is kept after the flow ends for troubleshooting.
- The staging directory `signatures_${safe_input_name}/` and the CRL/DER inside it are not registered as CMake cleanup targets; `make clean` does not delete them. These files persist until the build directory is fully cleaned (`rm -rf build/`).

## 8. Security Design

### 8.1 Command Execution Security

All subprocess calls go through the `safe_run_cmd` function:

- **`shell=False` + list arguments**: all commands are passed as lists, never parsed by a shell, eliminating command injection risks.
- **Safe splitting of the `additional` parameter**: the `additional` attribute in the configuration file is split into a list with `shlex.split()` instead of being concatenated directly into the command string.
- **`FileNotFoundError` capture**: when an executable does not exist, failure is returned instead of an exception being thrown, so the orchestrator can log the error properly and return a failure status.

### 8.2 Temporary File Management

The `sign_tmp/` temporary directory is cleaned of the last residual before each signing run and kept afterwards for troubleshooting. The temporary directory contains:
- Image copies (may contain sensitive data)
- ini digest files
- p7s signature files

The temporary directory is inside the `signatures_${safe_input_name}/` staging directory under the build directory and is not packaged into release packages. The staging directory is not registered as a CMake cleanup target and `make clean` does not delete it; only a full build directory cleanup (`rm -rf build/`) removes it.

## 9. Data Flows

### 9.1 Non-signing Mode

```
*Configuration file + original image*
    │
    ▼
*Parse the configuration → AddHeaderConfig dict*
    │
    ▼
*Attach the ESBC header (only for images with non-empty nvcnt)*
    │
    ▼
*Skip the ini digest and CMS signing*
    │
    ▼
*Attach the basic BIOS header (version/nvcnt/tag)*
    │
    ▼
*Final image (BIOS header struct + preceding file area + original input image area)*
```

### 9.2 Signing Mode

```
*Configuration file + original image*
    │
    ▼
*Parse the configuration → AddHeaderConfig dict*
    │
    ▼
*Attach the ESBC header*
    │
    ▼
*Generate image_info.xml → ini_gen.py → .ini digest file (SHA256)*
    │
    ▼
*Copy images to the temporary directory → community_sign_build.py → signatrust_client*
    │                                                  ↓
    │                              *CMS detached signature over the .ini digest (not the image) → .p7s signature*
    │
    ▼
*CRL → DER format conversion*
    │
    ▼
*Attach the BIOS header struct and associated areas (including the p7s signature + ini digest + CRL)*
    │
    ▼
*Final image (BIOS header struct + preceding file area + original input image area + CMS signature + ini digest + CRL)*
    │
    ▼
*Clean up the temporary directory*
```

## 10. Test System

### 10.1 Test Coverage

| Test File | Coverage |
|----------|----------|
| `test_add_header_sign.py` | Configuration parsing, command construction, subprocess mocking, error handling, CRL conversion, ESBC header, the complete orchestration flow, argparse parameter parsing, environment variable setup, the main entry, and parallel isolation (sign_tmp/der/crl paths under sign_file_dir) |
| `test_community_sign_build.py` | Constant verification, signing command construction, CRL preparation (local first/remote download/retry/timeout), single-file signing, the main signing flow, the main entry, `--crl-dir` parameter parsing and pass-through, and CRL output directory isolation |

### 10.2 Test Strategy

- **Subprocess isolation**: all subprocess calls are replaced with mock objects through `mock.patch`, without depending on external tools such as signatrust_client, openssl, or curl.
- **File system isolation**: temporary directories are created with the pytest `tmp_path` fixture, so tests do not affect each other.
- **Automatic environment variable setup**: an `autouse` fixture automatically sets the `HI_PYTHON` environment variable.
- **Boolean assertions**: all return values are asserted with `is True`/`is False`, consistent with the script's boolean return value convention.

## 11. Extension Guide

### 11.1 Adding a New Signature Type

Only the `cms` type is currently supported. To add a new one (such as `rsa`):

1. Add a type group in the orchestrator's signature collection logic.
2. Implement the signing executor for that type (similar to `community_sign_build.py`).
3. Add the corresponding `image_pack.py` parameter branch in the command construction function.
4. Add the corresponding unit tests.

### 11.2 Replacing the Signing Backend

Specify a custom script through the CMake variable `CUSTOM_SIGN_SCRIPT` or the `--sign_script` parameter of `add_header_sign.py`:

- **`.py` scripts**: must follow the same calling contract as `community_sign_build.py` — signing mode accepts `--crl-dir <dir> <file1> [file2 ...]`; query mode supports the `--print-sign-ext`/`--print-certtype` flags to declare the artifact extension and certificate type. Exit codes: `0` (success) or `1` (failure).
- **`.sh` scripts**: must accept the three positional parameters `<output_sig> <config> <sign_flag>`.

The orchestrator obtains the artifact extension and certificate type through the query flags before signing, so replacing the backend does not require changing the orchestrator code. On query failure, the default values (`.p7s`/`0x1`) are used.

### 11.3 Adding a New Configuration Attribute

1. Add an `(xml_attr, field_name, default)` triple to the configuration mapping table `_CONFIG_ATTR_MAP`.
2. Add the corresponding field to the `AddHeaderConfig` dataclass.
3. If the attribute affects command construction, update the `build_image_pack_cmd` function.
4. Update the configuration parsing and command construction tests in the unit tests.

### 11.4 Modifying the Image Header Format

The image header format is defined in the header construction function in `scripts/signtool/image_pack/hi_platform/platform.py`. Modifying the `struct.Struct` format string and the corresponding fields is all it takes, but the extraction logic of `ci_img_handler.py` must be modified in sync, and the ESBC header structure of `esbc_header.py` must be kept consistent with the related fields in the BIOS header.
