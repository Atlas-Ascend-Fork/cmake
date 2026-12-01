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

"""check_cann_pkg_build_deps 集成回归：探针工程驱动真实 cmake configure。

覆盖跨仓接缝（--project-dir/--self-version 透传、脚本内 git 探测
精确模式与墙钟回退、渠道豁免、告警不阻断与 FATAL 契约），不再仅依赖手工验证。
"""

import os
import shutil
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

_REPO_ROOT = Path(__file__).resolve().parents[3]

_PROBE_TEMPLATE = """cmake_minimum_required(VERSION 3.16)
include({prepare_cmake})
project(dep_probe NONE)
set_cann_package(dep_probe VERSION "{version}")
set_cann_build_dependencies(runtime ">=8.5")
check_cann_pkg_build_deps(dep_probe)
"""


@pytest.fixture(name="cmake_executable")
def fixture_cmake_executable():
    """环境无 cmake 时跳过。"""
    executable = shutil.which("cmake")
    if not executable:
        pytest.skip("CMake is required")
    return executable


def _write_probe(source_dir: Path):
    """写入单仓探针工程：include 在 project() 之前（TOPLEVEL_PROJECT 形态）。"""
    source_dir.mkdir(parents=True)
    (source_dir / "CMakeLists.txt").write_text(
        _PROBE_TEMPLATE.format(
            prepare_cmake=_REPO_ROOT / "function" / "prepare.cmake",
            version="9.2.0",
        ),
        encoding="utf-8",
    )


def _write_toolkit(toolkit_dir: Path, version: str, channel: str, timestamp: str):
    """构造已装 toolkit 的 runtime version.info（不依赖真实安装包，保证确定性）。"""
    info_dir = toolkit_dir / "share" / "info" / "runtime"
    info_dir.mkdir(parents=True)
    (info_dir / "version.info").write_text(
        f"Version={version}\nversion_dir=cann\nrelease_channel={channel}\n"
        f"timestamp={timestamp}\n",
        encoding="utf-8",
    )
    return toolkit_dir


def _configure(cmake_executable, tmp_path: Path, toolkit_dir: Path):
    """configure 探针工程；时效告警走 python logging（stderr），故合并两路输出断言。"""
    return subprocess.run(
        [
            cmake_executable,
            "-S",
            str(tmp_path / "probe"),
            "-B",
            str(tmp_path / "build"),
            f"-DASCEND_INSTALL_PATH={toolkit_dir}",
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=180,
    )


def test_stale_weekly_warns_but_configures(cmake_executable, tmp_path):
    """非 git 源码目录回退墙钟：超龄 weekly 基底告警，configure 仍成功。"""
    _write_probe(tmp_path / "probe")
    toolkit = _write_toolkit(
        tmp_path / "toolkit", "9.2.0", "weekly", "20200101_090000000"
    )

    result = _configure(cmake_executable, tmp_path, toolkit)

    assert result.returncode == 0
    output = result.stdout + result.stderr
    assert "exceeds the 7-day limit" in output
    # 文案契约：时效类告警用独立前缀（非 failed），指引不含构建仓形态断言
    assert "Build dependency is outdated!" in output
    assert "upgrade the CANN toolkit to a newer weekly build" in output
    assert "Check build dependency failed" not in output


def test_cross_line_beta_warns(cmake_executable, tmp_path):
    """预发布检查对所有仓生效：跨线 beta 基底告警（--self-version 透传），configure 仍成功。"""
    _write_probe(tmp_path / "probe")
    toolkit = _write_toolkit(
        tmp_path / "toolkit", "9.1.0-beta.1", "beta", "20260610_090000000"
    )

    result = _configure(cmake_executable, tmp_path, toolkit)

    assert result.returncode == 0
    output = result.stdout + result.stderr
    assert "version line mismatch" in output


def test_same_line_stale_beta_warns(cmake_executable, tmp_path):
    """预发布检查对所有仓生效（GAP-1 关闭）：同线超龄 beta 基底告警。"""
    _write_probe(tmp_path / "probe")
    toolkit = _write_toolkit(
        tmp_path / "toolkit", "9.2.0-beta.1", "beta", "20200101_090000000"
    )

    result = _configure(cmake_executable, tmp_path, toolkit)

    assert result.returncode == 0
    output = result.stdout + result.stderr
    assert "exceeds the 30-day limit" in output


def test_release_base_exempt(cmake_executable, tmp_path):
    """release 渠道豁免：正式基底不产生时效告警。"""
    _write_probe(tmp_path / "probe")
    toolkit = _write_toolkit(
        tmp_path / "toolkit", "9.2.0", "release", "20200101_090000000"
    )

    result = _configure(cmake_executable, tmp_path, toolkit)

    assert result.returncode == 0
    output = result.stdout + result.stderr
    assert "exceeds the" not in output


def test_same_line_fresh_beta_pass(cmake_executable, tmp_path):
    """预发布检查对所有仓生效：同线 beta 落后 30 天内（周期容差）放行。"""
    _write_probe(tmp_path / "probe")
    # 回退模式锚当前时间，时间戳按真实墙钟动态生成（16 天前 ≤ 30 天容差）
    fresh_timestamp = (
        datetime.now(timezone(timedelta(hours=8))) - timedelta(days=16)
    ).strftime("%Y%m%d") + "_090000000"
    toolkit = _write_toolkit(
        tmp_path / "toolkit", "9.2.0-beta.2", "beta", fresh_timestamp
    )

    result = _configure(cmake_executable, tmp_path, toolkit)

    assert result.returncode == 0
    output = result.stdout + result.stderr
    assert "exceeds the" not in output
    assert "version line mismatch" not in output


def test_missing_version_info_fails_configure(cmake_executable, tmp_path):
    """version.info 缺失：脚本退出码 1 → configure FATAL（既有契约）。"""
    _write_probe(tmp_path / "probe")
    toolkit = tmp_path / "toolkit"
    toolkit.mkdir()

    result = _configure(cmake_executable, tmp_path, toolkit)

    assert result.returncode != 0
    output = result.stdout + result.stderr
    assert "Check dep_probe build dependencies failed" in output


def test_git_repo_project_dir_precise_mode(cmake_executable, tmp_path):
    """源码目录为 git 仓时脚本内探测 HEAD 提交日：精确模式放行配套自洽旧基底。"""
    if shutil.which("git") is None:
        pytest.skip("git is required")
    probe = tmp_path / "probe"
    _write_probe(probe)
    env = dict(
        os.environ,
        GIT_COMMITTER_DATE="2026-05-20T12:00:00 +0800",
        GIT_AUTHOR_DATE="2026-05-20T12:00:00 +0800",
    )
    subprocess.run(["git", "init", "-q", str(probe)], check=True, env=env)
    subprocess.run(
        [
            "git",
            "-C",
            str(probe),
            "-c",
            "user.name=probe",
            "-c",
            "user.email=probe@example.com",
            "commit",
            "-qm",
            "probe",
            "--allow-empty",
        ],
        check=True,
        env=env,
    )
    # 基底构建晚于代码日期（配套自洽）：精确模式放行，墙钟回退则会超龄误报
    toolkit = _write_toolkit(
        tmp_path / "toolkit", "9.2.0", "weekly", "20260601_090000000"
    )

    result = _configure(cmake_executable, tmp_path, toolkit)

    assert result.returncode == 0
    output = result.stdout + result.stderr
    assert "exceeds the 7-day limit" not in output
