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

"""install_common_parser.sh 在移除 latest 管理器后仍可正常启动，且回调选项不再被识别。"""

import shutil
import subprocess
from pathlib import Path

import pytest

INSTALL_DIR = Path(__file__).resolve().parents[1]


def _copy_install_scripts(dest: Path) -> Path:
    """把 scripts/install 下的 .inc/.sh 复制到目标目录，模拟真实包内的脚本布局。"""
    dest.mkdir(parents=True)
    for item in INSTALL_DIR.iterdir():
        if item.is_file() and item.suffix in (".inc", ".sh"):
            shutil.copyfile(item, dest / item.name)
    return dest


def test_parser_starts_after_latest_manager_removed(tmp_path: Path):
    """解析器启动时必须能 source 同目录的全部 .inc，--help 正常输出。"""
    script_dir = _copy_install_scripts(tmp_path / "scripts")

    completed = subprocess.run(
        ["bash", str(script_dir / "install_common_parser.sh"), "--help"],
        capture_output=True,
        text=True,
    )

    assert completed.returncode == 0, completed.stderr
    assert "No such file or directory" not in completed.stderr
    assert "--install-path" in completed.stdout


@pytest.mark.parametrize(
    "option",
    [
        "--create-latest-softlink",
        "--create-package-latest-softlink",
        "--remove-latest-softlink",
        "--remove-package-latest-softlink",
        "--latest-dir=latest",
    ],
)
def test_latest_manager_options_are_removed(tmp_path: Path, option: str):
    """latest 管理器的回调选项已随管理器一并移除，应按未识别选项处理。"""
    script_dir = _copy_install_scripts(tmp_path / "scripts")

    completed = subprocess.run(
        ["bash", str(script_dir / "install_common_parser.sh"), option],
        capture_output=True,
        text=True,
    )

    assert completed.returncode != 0, option
    assert "Unrecognized input options" in completed.stdout, option
