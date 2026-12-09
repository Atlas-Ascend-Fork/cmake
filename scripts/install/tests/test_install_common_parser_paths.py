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

"""安装器入口必须能在含空格的安装路径下找到同目录的 .inc 文件。"""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

INSTALL_DIR = Path(__file__).resolve().parents[1]


def test_install_dir_with_space_is_sourced(tmp_path: Path):
    if not shutil.which("sh"):
        pytest.skip("sh is required")

    target = tmp_path / "install root" / "install"
    target.parent.mkdir(parents=True)
    shutil.copytree(INSTALL_DIR, target)

    completed = subprocess.run(
        ["sh", str(target / "install_common_parser.sh")],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        env={**os.environ, "PATH": "/usr/bin:/bin:/usr/sbin:/sbin"},
        check=False,
    )

    combined = completed.stdout + completed.stderr
    # 修复前 curpath 被空格拆成两行，source 直接失败。
    assert "No such file or directory" not in combined
    assert "too few input params" in combined
    assert completed.returncode == 1
