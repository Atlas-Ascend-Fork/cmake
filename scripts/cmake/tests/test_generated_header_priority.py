# Copyright (c) 2026 Huawei Technologies Co., Ltd.
# This program is free software, you can redistribute it and/or modify it under the terms and conditions of
# CANN Open Software License Agreement Version 2.0 (the "License").
# Please refer to the License for details. You may not use this file except in compliance with the License.
# THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND, EITHER EXPRESS OR IMPLIED,
# INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT, MERCHANTABILITY, OR FITNESS FOR A PARTICULAR PURPOSE.
# See LICENSE in the root of the software repository for the full text of the License.

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]


def test_generated_header_priority(tmp_path):
    cmake = shutil.which("cmake") or pytest.skip("cmake is required")
    build = tmp_path / "build"
    (tmp_path / "CMakeLists.txt").write_text(
        r"""cmake_minimum_required(VERSION 3.16)
project(probe CXX)
include("${FRAMEWORK}/function/prepare.cmake")
file(WRITE sdk/include/version/runtime_version.h "#error stale SDK version\n")
file(WRITE consumer.cpp "#include <version/runtime_version.h>\n")
list(PREPEND CMAKE_MODULE_PATH "${FRAMEWORK}/modules")
list(PREPEND CMAKE_PREFIX_PATH "${CMAKE_CURRENT_SOURCE_DIR}/sdk")
find_package(cann_version REQUIRED)
gen_cann_version_header(runtime VERSION 9.2.0)
add_library(consumer STATIC consumer.cpp)
target_link_libraries(consumer PRIVATE cann_version_headers)
""",
        encoding="utf-8",
    )
    subprocess.run(
        [cmake, "-S", str(tmp_path), "-B", str(build), f"-DFRAMEWORK={ROOT}"],
        check=True,
        timeout=30,
    )
    subprocess.run(
        [cmake, "--build", str(build), "--target", "consumer"],
        check=True,
        timeout=60,
    )
