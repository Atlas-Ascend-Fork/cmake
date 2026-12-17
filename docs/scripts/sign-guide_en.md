<!-- -----------------------------------------------------------------------------------------------------------
 Copyright (c) 2026 Huawei Technologies Co., Ltd.
 This program is free software, you can redistribute it and/or modify it under the terms and conditions of
 CANN Open Software License Agreement Version 2.0 (the "License").
 Please refer to the License for details. You may not use this file except in compliance with the License.
 THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND, EITHER EXPRESS OR IMPLIED,
 INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT, MERCHANTABILITY, OR FITNESS FOR A PARTICULAR PURPOSE.
 See LICENSE in the root of the software repository for the full text of the License.
----------------------------------------------------------------------------------------------------------- -->

# Code Signing User Guide

> Script location: `scripts/sign/` (`add_header_sign.py`, `community_sign_build.py`) and `scripts/signtool/` (`esbc_header/`, `image_pack/`, `image_extract/`)

Creates CMS signatures for CANN image files and attaches ESBC headers. For implementation notes and internal mechanisms, see [sign-internals.md](sign-internals_en.md).

## Features

- **CMS signatures**: invokes signatrust_client to create detached p7s signatures for images
- **Extensible signing backend**: custom signing scripts are supported through the `--print-sign-ext`/`--print-certtype` query flags (producing formats such as `.cms` and certificate types `0x2`/`0xFFFFFFFF`), and the orchestrator automatically queries the artifact form
- **ESBC header binding**: writes a 256-byte ESBC secondary header to images configured with nvcnt
- **Image header attachment**: invokes `image_pack.py` to attach the final file header (version, tag, nvcnt, cms signature, CRL)
- **ini digest generation**: invokes `ini_gen.py` to generate a SHA256 digest file for each image
- **CRL conversion**: converts PEM-format CRLs into DER format for header attachment
- **Configuration-driven**: declares the signature type, version, tag, and other attributes of each image through `bios_check_cfg.xml`

## Prerequisites

- Python (for version requirements, see [Environment Requirements](../requirements_en.md))
- OpenSSL (CRL format conversion)
- curl (CRL download; required only in signing mode)
- signatrust_client (CMS signing; required only in signing mode)

### Environment Variables

| Variable | Description | Default Value |
|------|------|--------|
| `HI_PYTHON` | Python interpreter path | `sys.executable` when unset |
| `SIGN_CLIENT_PATH` | signatrust_client executable path | `/home/jenkins/signatrust_client/signatrust_client` |
| `SIGN_CLIENT_CONFIG` | signatrust_client configuration file path | `/home/jenkins/signatrust_client/client.toml` |
| `CRL_DOWNLOAD_URL` | CRL download URL | Cloud service OBS address |
| `CRL_FILE_PATH` | Local CRL file path; remote download is skipped when set | Empty (downloaded separately per target) |
| `SIGN_LOG_LEVEL` | Log level (used only by `community_sign_build.py`) | `INFO` |

## Usage

### 1. Integration Through CMake (Recommended)

Call `add_cann_sign_file` in the `CMakeLists.txt` of the component repository (`VERSION` is a required parameter):

```cmake
add_cann_sign_file(
    INPUT ${CMAKE_CURRENT_BINARY_DIR}/my_image.bin
    CONFIG ${CMAKE_CURRENT_SOURCE_DIR}/bios_check_cfg.xml
    RESULT_VAR SIGNED_IMAGE
    DEPENDS my_image_target
    VERSION 1.2.3
)
```

Enable signing at build time through `build.sh`:

```bash
# Enable signing
bash build.sh --pkgs=npu-runtime --enable-sign

# Specify a custom signing script
bash build.sh --pkgs=npu-runtime --enable-sign --sign-script /path/to/custom_sign.py
```

For the complete parameter descriptions of `add_cann_sign_file`, see [public-api.md](../framework/public-api_en.md#signing).

**CMake layer behavior**: `add_cann_sign_file` creates an `add_custom_command` that first copies `INPUT` to `${CMAKE_CURRENT_BINARY_DIR}/signatures_${safe_input_name}/` (a separate directory per target) and then runs the signing command. The path of the generated signature file is returned through `RESULT_VAR` and can be used later for installation or packaging.

### 2. Invoking the Script Directly

Run the signing script directly without CMake:

```bash
# No CMS signature, but the ESBC header and basic BIOS header are attached; leave type empty in the configuration
python3 scripts/sign/add_header_sign.py /path/to/images true \
    --bios_check_cfg=bios_check_cfg.xml

# Skip header attachment and signing entirely
python3 scripts/sign/add_header_sign.py /path/to/images false

# Signing + header attachment
python3 scripts/sign/add_header_sign.py /path/to/images true \
    --bios_check_cfg=bios_check_cfg.xml \
    --version=8.0.0 \
    --sign_script=scripts/sign/community_sign_build.py
```

### 3. Using a Custom Signing Script

How a custom signing script takes effect depends on the script type:

- **`.sh` scripts**: specified through `build.sh --sign-script` or the CMake variable `CUSTOM_SIGN_SCRIPT`; the CMake layer invokes the script directly.
- **`.py` scripts**: the CMake layer always invokes `add_header_sign.py` as the orchestrator. To replace the signing executor (default `community_sign_build.py`), specify it through the CMake variable `CUSTOM_SIGN_SCRIPT` or the `--sign_script` parameter of `add_header_sign.py`.

| Script Type | Customization Method | Invocation |
|----------|-----------|----------|
| `.py` | `CUSTOM_SIGN_SCRIPT` variable or the `--sign_script` parameter | `python3 add_header_sign.py <dir> <flag> --bios_check_cfg=<cfg> --sign_script=<*custom_script*> --version=<ver>` |

#### `.py` Custom Signing Script Contract

A custom `.py` script must follow the same calling contract as `community_sign_build.py`, including the signing invocation and artifact type queries:

| Invocation | Description |
|----------|------|
| `python3 <script> --crl-dir <dir> <file1> [file2 ...]` | Signing mode; creates signatures for the file list, producing `<file><ext>` |
| `python3 <script> --print-sign-ext` | Queries the signature artifact extension, printed to stdout (for example, `.cms`), exit code 0 |
| `python3 <script> --print-certtype` | Queries the certificate type, printed to stdout in hexadecimal (for example, `0xFFFFFFFF`), exit code 0 |

Before signing, the orchestrator invokes the two query flags to obtain the artifact extension and certificate type, which are used to construct the `-cms` path and `-certtype` parameters of `image_pack.py`. If a query fails, the orchestrator falls back to the default values (`.p7s`/`1`), without affecting the signing flow.

| Certificate Type | Value | Description |
|----------|-----|------|
| Community certificate | `0x1` | Used by `community_sign_build.py` |
| Client certificate | `0x2` | Optional for custom scripts |
| Vendor certificate | `0xFFFFFFFF` | Optional for custom scripts |

Example: a custom script that produces `.cms` signatures with a vendor certificate:

```bash
# Specified through the CMake variable (passed through by build.sh)
bash build.sh --pkgs=npu-runtime --enable-sign --sign-script /path/to/custom_sign_build.py

# Or invoke the orchestrator directly
python3 scripts/sign/add_header_sign.py /path/to/images true \
    --bios_check_cfg=bios_check_cfg.xml \
    --sign_script=/path/to/custom_sign_build.py \
    --version=8.0.0
```

## Configuration File Format

`bios_check_cfg.xml` declares the signature attributes of each image:

```xml
<bios_check_cfg>
  <item input="firmware/a.bin"
        output="out"
        type="cms"
        tag="a_firmware"
        version="1.0"
        nvcnt="3"
        position="after_header"/>
  <item input="driver/b.bin"
        output="out"
        type=""
        tag="b_driver"
        version="1.0"/>
</bios_check_cfg>
```

### Attribute Description

| Attribute | Description | Default Value | Required Condition |
|------|------|--------|----------|
| `input` | Image file relative path | — | Required |
| `output` | Output identifier | — | Required |
| `version` | Version number | Passed in by the `--version` parameter | — |
| `type` | Signature type; `cms` means a CMS signature is required, and empty means no signature | `""` | — |
| `tag` | Image name tag | `""` | Required when `type` contains `cms` |
| `nvcnt` | Security version number; triggers ESBC header binding when configured | `""` | — |
| `position` | Relative position of the header and image: `before_header`/`after_header` | `""` | — |
| `sign_alg` | Signature algorithm | `PKCSv1.5` | — |
| `additional` | Additional parameters passed to `image_pack.py` | `""` | — |
| `image_pack` | Image packaging version | `1.0` | — |
| `fw_version` | Firmware version number | `""` | — |
| `rootrsa` | RSA root certificate identifier | `default_rsa_rootkey` | — |
| `subrsa` | RSA subcertificate identifier | `default_rsa_subkey` | — |
| `bist_flag` | BIST flag | `""` | — |

## Command Line Parameters

### add_header_sign.py

```
python3 add_header_sign.py <sign_file_dir> [sign_flag] [options]
```

| Parameter | Description | Default Value |
|------|------|--------|
| `sign_file_dir` | Root directory of the files to sign (required) | — |
| `sign_flag` | Whether to run processing: `true` attaches headers/signs per the configuration, `false` skips entirely | `false` |
| `--bios_check_cfg` | Signing configuration XML file path | `bios_check_cfg.xml` |
| `--version` | Version number | — |
| `--sign_script` | Signing plugin script path | `scripts/sign/community_sign_build.py` when unset |

Exit codes: `0` for success, `1` for failure.

### community_sign_build.py

```
python3 community_sign_build.py [options] <file1> [file2 ...]
```

| Parameter | Description |
|------|------|
| `files` | List of files to sign (required in signing mode, not needed in query mode) |
| `--crl-dir` | CRL output directory; downloaded to the script directory when unspecified |
| `--print-sign-ext` | Prints the signature artifact extension (`.p7s`) and exits without signing |
| `--print-certtype` | Prints the certificate type (`0x1`) and exits without signing |

`CRL_FILE_PATH` and `--crl-dir` support paths relative to the invocation directory; before being passed to the signing client, the CRL path is converted to an absolute path to prevent file-not-found after the client working directory changes.

Exit codes: `0` for success, `1` for failure.

## Sample Workflows

### Non-signing Mode (Common for Community Developers)

Attaches only the ESBC header and BIOS byte header, without creating a CMS signature:

```bash
# 1. Prepare the image files
mkdir -p /tmp/images/firmware
cp my_firmware.bin /tmp/images/firmware/

# 2. Write the configuration file
cat > /tmp/bios_check_cfg.xml << 'EOF'
<bios_check_cfg>
  <item input="firmware/my_firmware.bin"
        output="out"
        type=""
        tag="my_firmware"
        version="1.0"
        nvcnt="1"/>
</bios_check_cfg>
EOF

# 3. Attach headers (no signing)
python3 scripts/sign/add_header_sign.py /tmp/images true \
    --bios_check_cfg=/tmp/bios_check_cfg.xml \
    --version=1.0
```

### Signing Mode (CI/CD Environments)

The complete signing flow: ESBC header → ini digest → CMS signature → file header attachment:

```bash
# 1. Make sure signatrust_client is available
export SIGN_CLIENT_PATH=/path/to/signatrust_client
export SIGN_CLIENT_CONFIG=/path/to/client.toml

# 2. Enable signing through build.sh
bash build.sh --pkgs=npu-runtime --enable-sign

# Or invoke directly
python3 scripts/sign/add_header_sign.py /tmp/images true \
    --bios_check_cfg=/tmp/bios_check_cfg.xml \
    --version=8.0.0 \
    --sign_script=scripts/sign/community_sign_build.py
```

### Using a Local CRL File

Avoid downloading the CRL remotely for every signing run:

```bash
# Pre-download the CRL to a local path
export CRL_FILE_PATH=/path/to/SWSCRL.crl

# Run signing as usual
python3 scripts/sign/add_header_sign.py /tmp/images true \
    --bios_check_cfg=/tmp/bios_check_cfg.xml \
    --version=8.0.0
```

## FAQ

**Q: Signing fails with "command not found: signatrust_client"**

A: signatrust_client is not installed or its path is incorrect. Set the `SIGN_CLIENT_PATH` environment variable to the correct path; if you only need header attachment without a CMS signature, leave `type` empty in the configuration and use `sign_flag=true`.

**Q: CRL download failed**

A: Set the `CRL_FILE_PATH` environment variable to an existing local CRL file to avoid remote download. Or check network connectivity and whether `CRL_DOWNLOAD_URL` is reachable.

**Q: "bios esbc tool dir not exists" is reported**

A: The `scripts/signtool/esbc_header/` directory does not exist. Make sure the cmake repository is fully checked out.

**Q: The image already has a header and "No need to add head again" is reported**

A: Both `esbc_header.py` and `image_pack.py` detect the **preamble of the final image BIOS header (`0x55aa55aa`, the first 4 bytes of the file)**: when the pipeline runs again on an image that has completed the full header attachment flow, both steps are skipped, achieving pipeline-level idempotency. Note that this magic is not the ESBC header magic — the ESBC header magic is `0x3a3aaa33`, located at offset 0x78 inside the ESBC header (in the data area of the final image), and is not involved in file header detection. To attach headers again, first extract the original image with `ci_img_handler.py --rcvr`.

**Q: What are the three behaviors of `sign_flag`?**

A: `sign_flag` controls the execution scope of the signing flow; combined with the `type` attribute of the configuration file, there are three behaviors:

| `sign_flag` | Configuration `type` | What Runs | Output |
|-------------|------------|----------|------|
| `"false"` | Any | Skips entirely, no operations run | None |
| `"true"` | `""` (empty) | Attaches the ESBC header + basic BIOS header | Image with headers (unsigned) |
| `"true"` | `"cms"` | Attaches the ESBC header + ini digest + CMS signature + full BIOS header | Image with headers + signature |

When invoked through `build.sh`, `ENABLE_SIGN=OFF` corresponds to `sign_flag=false` (skip entirely), and `ENABLE_SIGN=ON` corresponds to `sign_flag=true` (whether to sign is decided by `type` in the configuration file).

## Parallel Build Support

> **The signing flow supports parallel execution.** Under `make -jN`, multiple signing targets can run at the same time, each with its own intermediate artifact directory.

**Isolation mechanism**: the CMake layer creates a separate `signatures_${safe_input_name}/` directory for each signing target; all intermediate artifacts of the Python script layer (`sign_tmp/`, `SWSCRL.crl`, `SWSCRL.der`) are inside this directory, and no path is shared in the source tree.

**CRL recommendation**: setting the `CRL_FILE_PATH` environment variable to a local CRL avoids repeated downloads per target (a CRL is only a few KB, so the overhead of repeated downloads when unset is negligible).

**Isolation principle**: see [sign-internals.md](sign-internals_en.md) §7 Parallel Signing Design.

## Tests

```bash
# Run all signing tests
python3 -m pytest scripts/sign/tests/ -v

# Run a single test file
python3 -m pytest scripts/sign/tests/test_add_header_sign.py -v
python3 -m pytest scripts/sign/tests/test_community_sign_build.py -v
```
