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


def test_missing_cached_build_tool_is_searched_again(tmp_path):
    cmake = shutil.which("cmake") or pytest.skip("cmake is required")
    build = tmp_path / "build"
    tools = tmp_path / "tools"
    tools.mkdir()
    tool = tools / "cann_probe_tool"
    tool.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    tool.chmod(0o700)
    (tmp_path / "CMakeLists.txt").write_text(
        "cmake_minimum_required(VERSION 3.16)\n"
        f'include("{ROOT.as_posix()}/function/prepare.cmake")\n'
        "project(probe NONE)\n"
        'check_cann_build_tool(cann_probe_tool HINT "restore probe tool")\n',
        encoding="utf-8",
    )
    command = [
        cmake,
        "-S",
        str(tmp_path),
        "-B",
        str(build),
        f"-DCMAKE_PROGRAM_PATH={tools}",
    ]
    subprocess.run(command, check=True, timeout=30)
    moved = tmp_path / "new_tools"
    moved.mkdir()
    tool.rename(moved / tool.name)
    result = subprocess.run(
        command, capture_output=True, text=True, timeout=30, check=False
    )
    assert result.returncode != 0, result.stdout
    assert "restore probe tool" in result.stderr
    subprocess.run(
        [*command[:-1], f"-DCMAKE_PROGRAM_PATH={moved}"], check=True, timeout=30
    )
