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

"""generate_version_header.sh 的 pre-release 编号解析。

直接复用脚本里的函数定义（跳过依赖 GNU getopt 的 parse_args），
让用例在 macOS 上也能跑，而 CI 上仍执行真实函数。
"""

import shutil
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "generate_version_header.sh"


def _bash_supports_uppercase_expansion() -> bool:
    completed = subprocess.run(
        ["bash", "-c", 'v=a; echo "${v^^}"'],
        capture_output=True,
        text=True,
        check=False,
    )
    return completed.returncode == 0


def _supports_long_getopt() -> bool:
    completed = subprocess.run(
        ["bash", "-c", "getopt -o '' --long output: -- --output x"],
        capture_output=True,
        text=True,
        check=False,
    )
    return completed.returncode == 0


def _extract_functions() -> str:
    text = SCRIPT.read_text(encoding="utf-8")
    start = text.index("parse_version() {")
    end = text.index("parse_args() {")
    return text[start:end]


def run_gen(tmp_path: Path, package_name: str, version: str):
    if not shutil.which("bash") or not shutil.which("tr") or not shutil.which("sed"):
        import pytest

        pytest.skip("bash/tr/sed are required")
    if not _bash_supports_uppercase_expansion():
        import pytest

        pytest.skip("the script requires bash >= 4 for ${var^^}")

    shim = tmp_path / "gen_shim.sh"
    shim.write_text(
        "#!/bin/bash\nset -e\nTIMESTAMP=0\n"
        + _extract_functions()
        + f'\ngen_version_header "{package_name}" "{version}"\n',
        encoding="utf-8",
    )
    return subprocess.run(
        ["bash", str(shim)], capture_output=True, text=True, check=False
    )


def version_num(output: str) -> str:
    lines = [line for line in output.splitlines() if "_VERSION_NUM" in line]
    assert len(lines) == 1, output
    return lines[0]


def test_pre_release_without_number_is_rejected(tmp_path: Path):
    """1.2.3-rc 现在是可读错误：pkg_parser 对同一版本抛 IllegalVersionDir。"""
    completed = run_gen(tmp_path, "demo", "1.2.3-rc")

    assert completed.returncode != 0
    assert "requires a sequence number" in completed.stderr
    assert "#endif /* DEMO_VERSION_H */" not in completed.stdout


def test_dev_pre_release_type_uses_weight_400(tmp_path: Path):
    completed = run_gen(tmp_path, "demo", "1.2.3-dev1")

    assert completed.returncode == 0, completed.stderr
    assert "- 400 + 1" in version_num(completed.stdout)


def test_pre_release_with_number_is_parsed(tmp_path: Path):
    completed = run_gen(tmp_path, "demo", "1.2.3-rc1")

    assert completed.returncode == 0, completed.stderr
    assert "- 100 + 1" in version_num(completed.stdout)


def test_multi_digit_pre_release_number_is_parsed(tmp_path: Path):
    completed = run_gen(tmp_path, "demo", "1.2.3-beta.10")

    assert completed.returncode == 0, completed.stderr
    assert (
        version_num(completed.stdout)
        == "#define DEMO_VERSION_NUM ((1 * 10000000) + (2 * 100000) + (3 * 1000) - 200 + 10)"
    )


def test_release_version_has_no_pre_release_term(tmp_path: Path):
    completed = run_gen(tmp_path, "demo", "1.2.3")

    assert completed.returncode == 0, completed.stderr
    line = version_num(completed.stdout)
    assert (
        line == "#define DEMO_VERSION_NUM ((1 * 10000000) + (2 * 100000) + (3 * 1000))"
    )
    assert 'PRERELEASE ""' in completed.stdout


def test_package_name_hyphen_is_normalized(tmp_path: Path):
    completed = run_gen(tmp_path, "demo-pkg", "1.2.3-rc1")

    assert completed.returncode == 0, completed.stderr
    assert '#define DEMO_PKG_VERSION_STR "1.2.3-rc1"' in completed.stdout
