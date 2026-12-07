#!/usr/bin/env python3
# -*- coding: UTF-8 -*-
# -----------------------------------------------------------------------------------------------------------
# Copyright (c) 2026 Huawei Technologies Co., Ltd.
# This program is free software, you can redistribute it and/or modify it under the terms and conditions of
# CANN Open Software License Agreement Version 2.0 (the "License").
# Please refer to the License for details. You may not use this file except in compliance with the License.
# THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND, EITHER EXPRESS OR IMPLIED,
# INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT, MERCHANTABILITY OR FITNESS FOR A PARTICULAR PURPOSE.
# See LICENSE in the root of the software repository for the full text of the License.
# -----------------------------------------------------------------------------------------------------------

import os
import subprocess
from pathlib import Path

import pytest


BUILD_SCRIPT = Path(__file__).resolve().parents[3] / "build.sh"


@pytest.fixture
def build_entry(tmp_path):
    script = tmp_path / "build.sh"
    script.write_bytes(BUILD_SCRIPT.read_bytes())
    fake_cmake = tmp_path / "cmake"
    fake_cmake.write_text(
        "#!/bin/bash\nprintf '%s\\n' \"$@\"\nexit 17\n", encoding="utf-8"
    )
    fake_cmake.chmod(0o755)
    env = dict(os.environ)
    env["PATH"] = str(tmp_path) + os.pathsep + env["PATH"]
    return script, env


@pytest.mark.parametrize("extra_arg", ["ENABLE_BUILD_DEVICE", "=OFF"])
def test_reject_malformed_cmake_extra_arg_before_build(build_entry, extra_arg):
    script, env = build_entry
    result = subprocess.run(
        [
            "bash",
            str(script),
            "--pkgs=demo",
            "-p",
            str(script.parent),
            "--cmake-extra-args",
            extra_arg,
        ],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 1
    assert f"expects KEY=VALUE, got '{extra_arg}'" in result.stderr
    assert not (script.parent / "build").exists()


def test_forward_valid_cmake_extra_args(build_entry):
    script, env = build_entry
    result = subprocess.run(
        [
            "bash",
            str(script),
            "--pkgs=demo",
            "-p",
            str(script.parent),
            "--cmake-extra-args",
            "ENABLE_BUILD_DEVICE=OFF,EMPTY=,WITH_EQUALS=a=b",
        ],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 1  # The stand-in for CMake stops before compilation.
    assert "expects KEY=VALUE" not in result.stderr
    assert {"-DENABLE_BUILD_DEVICE=OFF", "-DEMPTY=", "-DWITH_EQUALS=a=b"} <= set(
        result.stdout.splitlines()
    )
