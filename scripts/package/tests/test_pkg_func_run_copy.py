#!/usr/bin/env python3
# -*- coding: UTF-8 -*-
# -----------------------------------------------------------------------------------------------------------
# Copyright (c) 2026 Huawei Technologies Co., Ltd.
# This program is free software, you can redistribute it and/or modify it under the terms and conditions of
# CANN Open Software License Agreement Version 2.0 (the "License").
# Please refer to the License for details. You may not use this file except in compliance with the License.
# THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND, EITHER EXPRESS OR IMPLIED,
# INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT, MERCHANTABILITY, OR FITNESS FOR A PARTICULAR PURPOSE.
# See LICENSE in the root of the software repository for the full text of the License.
# -----------------------------------------------------------------------------------------------------------

"""copy_run_packages 复制 run 包：无产物要失败，含空格文件名要能复制。"""

import shutil
import subprocess
from pathlib import Path

import pytest

PKG_FUNC = Path(__file__).resolve().parents[1] / "pkg_func.cmake"


def _run_copy(tmp_path: Path, staging: Path, prefix: Path):
    script = tmp_path / "run_copy.cmake"
    script.write_text(
        f'include("{PKG_FUNC}")\ncopy_run_packages("{staging}" "{prefix}")\n',
        encoding="utf-8",
    )
    return subprocess.run(
        [shutil.which("cmake") or "cmake", "-P", str(script)],
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.fixture(autouse=True)
def _require_cmake():
    if not shutil.which("cmake"):
        pytest.skip("cmake is not available")


def test_copies_nested_run_package(tmp_path: Path):
    staging = tmp_path / "stage"
    (staging / "share" / "info").mkdir(parents=True)
    run_file = staging / "share" / "info" / "cann-9.0.0.run"
    run_file.write_text("payload", encoding="utf-8")
    prefix = tmp_path / "prefix"

    completed = _run_copy(tmp_path, staging, prefix)

    assert completed.returncode == 0, completed.stderr
    assert (prefix / "cann-9.0.0.run").read_text(encoding="utf-8") == "payload"


def test_run_name_with_space_is_copied(tmp_path: Path):
    staging = tmp_path / "stage"
    staging.mkdir()
    run_file = staging / "cann-with space.run"
    run_file.write_text("payload", encoding="utf-8")
    prefix = tmp_path / "prefix with space"

    completed = _run_copy(tmp_path, staging, prefix)

    assert completed.returncode == 0, completed.stderr
    assert (prefix / "cann-with space.run").exists()


def test_no_run_package_fails_loudly(tmp_path: Path):
    staging = tmp_path / "stage"
    staging.mkdir()
    prefix = tmp_path / "prefix"

    completed = _run_copy(tmp_path, staging, prefix)

    assert completed.returncode != 0
    assert "No cann-*.run package found" in completed.stderr
