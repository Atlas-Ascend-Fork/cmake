#!/usr/bin/env python3
# -*- coding: UTF-8 -*-
# -----------------------------------------------------------------------------------------------------------
# Copyright (c) 2025 Huawei Technologies Co., Ltd.
# This program is free software, you can redistribute it and/or modify it under the terms and conditions of
# CANN Open Software License Agreement Version 2.0 (the "License").
# Please refer to the License for details. You may not use this file except in compliance with the License.
# THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND, EITHER EXPRESS OR IMPLIED,
# INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT, MERCHANTABILITY, OR FITNESS FOR A PARTICULAR PURPOSE.
# See LICENSE in the root of the software repository for the full text of the License.
# -----------------------------------------------------------------------------------------------------------

"""Tests for check_build_dependencies module."""

import importlib.util
import os
import shutil
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

import pytest


# Dynamically load the module to avoid 'py' namespace conflicts
_MODULE_PATH = (
    Path(__file__).resolve().parents[2] / "version" / "check_build_dependencies.py"
)
spec = importlib.util.spec_from_file_location("check_build_dependencies", _MODULE_PATH)
_check_build_dependencies = importlib.util.module_from_spec(spec)
sys.modules["check_build_dependencies"] = _check_build_dependencies
spec.loader.exec_module(_check_build_dependencies)

Receiver = _check_build_dependencies.Receiver
PkgInfo = _check_build_dependencies.PkgInfo
parse_version_line = _check_build_dependencies.parse_version_line
parse_version_main = _check_build_dependencies.parse_version_main
parse_version_suffix = _check_build_dependencies.parse_version_suffix
parse_build_date = _check_build_dependencies.parse_build_date
parse_code_date = _check_build_dependencies.parse_code_date
probe_code_date = _check_build_dependencies.probe_code_date
read_pkg_version = _check_build_dependencies.read_pkg_version
read_pkg_info = _check_build_dependencies.read_pkg_info
check_build_dep_item = _check_build_dependencies.check_build_dep_item
check_build_dep = _check_build_dependencies.check_build_dep
check_build_deps = _check_build_dependencies.check_build_deps
check_freshness = _check_build_dependencies.check_freshness
main = _check_build_dependencies.main

# 时效测试的固定时间锚（UTC+8，与 timestamp 生成端同时区）与固定代码日期。
_NOW = datetime(2026, 6, 15, 12, 0, 0, tzinfo=timezone(timedelta(hours=8)))
_CODE_DATE = date(2026, 6, 15)


def _timestamp_days_ago(days: int) -> str:
    """构造 N 天前的 18 位时间戳（负数表示未来）。"""
    return (_NOW - timedelta(days=days)).strftime("%Y%m%d") + "_090000000"


def _make_info(version: str, release_channel, days: int) -> PkgInfo:
    """构造 N 天前构建的 PkgInfo。"""
    return PkgInfo(version, release_channel, _timestamp_days_ago(days), version)


class TestReceiver:
    """Test Receiver NamedTuple."""

    @staticmethod
    def test_receiver_creation():
        """Test Receiver can be created with warn_msgs and err_msgs."""
        recv = Receiver(warn_msgs=[], err_msgs=[])
        assert recv.warn_msgs == []
        assert recv.err_msgs == []

    @staticmethod
    def test_receiver_with_messages():
        """Test Receiver with initial messages."""
        recv = Receiver(warn_msgs=["warning1", "warning2"], err_msgs=["error1"])
        assert len(recv.warn_msgs) == 2
        assert len(recv.err_msgs) == 1


class TestParseVersionLine:
    """Test parse_version_line function."""

    @staticmethod
    def test_parse_version_line_basic():
        """Test parsing basic version line."""
        assert parse_version_line("Version=1.0.0") == "1.0.0"

    @staticmethod
    def test_parse_version_line_with_alpha():
        """Test parsing version line with alpha suffix."""
        assert parse_version_line("Version=1.0.0-alpha") == "1.0.0"

    @staticmethod
    def test_parse_version_line_with_beta():
        """Test parsing version line with beta suffix."""
        assert parse_version_line("Version=2.5.0-beta.3") == "2.5.0"

    @staticmethod
    def test_parse_version_line_with_rc():
        """Test parsing version line with rc suffix."""
        assert parse_version_line("Version=3.0.0-rc1") == "3.0.0"

    @staticmethod
    def test_parse_version_line_with_whitespace():
        """Test parsing version line with leading/trailing whitespace."""
        assert parse_version_line("  Version=1.2.3  ") == "1.2.3"

    @staticmethod
    def test_parse_version_line_complex_version():
        """Test parsing complex version line."""
        assert parse_version_line("Version=10.20.30-alpha+build.123") == "10.20.30"


class TestReadPkgVersion:
    """Test read_pkg_version function."""

    @staticmethod
    def test_read_pkg_version_success(tmp_path):
        """Test reading version from existing file."""
        # Create the version file structure
        info_dir = tmp_path / "share" / "info" / "test_pkg"
        info_dir.mkdir(parents=True)
        version_file = info_dir / "version.info"
        version_file.write_text("Version=2.5.0-alpha\nOtherField=value\n")

        recv = Receiver([], [])
        result = read_pkg_version(recv, str(tmp_path), "test_pkg")

        assert result == "2.5.0"
        assert recv.err_msgs == []

    @staticmethod
    def test_read_pkg_version_file_not_exists(tmp_path):
        """Test reading version when file does not exist."""
        recv = Receiver([], [])
        result = read_pkg_version(recv, str(tmp_path), "nonexistent_pkg")

        assert result is None
        assert len(recv.err_msgs) == 1
        assert "does not exist" in recv.err_msgs[0]

    @staticmethod
    def test_read_pkg_version_no_version_field(tmp_path):
        """Test reading version when Version field is missing."""
        info_dir = tmp_path / "share" / "info" / "test_pkg"
        info_dir.mkdir(parents=True)
        version_file = info_dir / "version.info"
        version_file.write_text("OtherField=value\nAnotherField=value2\n")

        recv = Receiver([], [])
        result = read_pkg_version(recv, str(tmp_path), "test_pkg")

        assert result is None
        assert len(recv.err_msgs) == 1
        assert "version field was not found" in recv.err_msgs[0]

    @staticmethod
    def test_read_pkg_version_empty_file(tmp_path):
        """Test reading version from empty file."""
        info_dir = tmp_path / "share" / "info" / "test_pkg"
        info_dir.mkdir(parents=True)
        version_file = info_dir / "version.info"
        version_file.write_text("")

        recv = Receiver([], [])
        result = read_pkg_version(recv, str(tmp_path), "test_pkg")

        assert result is None
        assert len(recv.err_msgs) == 1

    @staticmethod
    def test_read_pkg_version_graph_autofusion_success(tmp_path):
        """Test reading version from existing file."""
        # Create the version file structure
        info_dir = tmp_path / "share" / "info" / "graph_autofusion"
        info_dir.mkdir(parents=True)
        version_file = info_dir / "version.info"
        version_file.write_text("Version=2.5.0-alpha\nOtherField=value\n")

        recv = Receiver([], [])
        result = read_pkg_version(recv, str(tmp_path), "graph-autofusion")

        assert result == "2.5.0"
        assert recv.err_msgs == []


class TestCheckBuildDepItemExtended:
    """Extended tests for check_build_dep_item."""

    @staticmethod
    def test_check_build_dep_item_equal_length_no_padding():
        """Test comparison when versions have equal length (no padding needed)."""
        assert check_build_dep_item("1.0.0", ">=1.0.0") is True
        assert check_build_dep_item("1.0.0", "<=1.0.0") is True
        assert check_build_dep_item("1.0.0", ">1.0.0") is False
        assert check_build_dep_item("1.0.0", "<1.0.0") is False


class TestCheckBuildDepItem:
    """Test check_build_dep_item function with various operators."""

    # Tests for >= operator
    @staticmethod
    def test_check_build_dep_item_ge_equal():
        """Test >= operator with equal versions."""
        assert check_build_dep_item("1.0.0", ">=1.0.0") is True

    @staticmethod
    def test_check_build_dep_item_ge_greater():
        """Test >= operator with greater version."""
        assert check_build_dep_item("2.0.0", ">=1.0.0") is True

    @staticmethod
    def test_check_build_dep_item_ge_less():
        """Test >= operator with less version."""
        assert check_build_dep_item("0.9.0", ">=1.0.0") is False

    @staticmethod
    def test_check_build_dep_item_ge_different_length():
        """Test >= operator with different length versions."""
        assert check_build_dep_item("1.0.0.1", ">=1.0.0") is True
        assert check_build_dep_item("1.0.0", ">=1.0.0.1") is False

    # Tests for > operator
    @staticmethod
    def test_check_build_dep_item_gt_greater():
        """Test > operator with greater version."""
        assert check_build_dep_item("2.0.0", ">1.0.0") is True

    @staticmethod
    def test_check_build_dep_item_gt_equal():
        """Test > operator with equal versions."""
        assert check_build_dep_item("1.0.0", ">1.0.0") is False

    @staticmethod
    def test_check_build_dep_item_gt_less():
        """Test > operator with less version."""
        assert check_build_dep_item("0.9.0", ">1.0.0") is False

    # Tests for <= operator
    @staticmethod
    def test_check_build_dep_item_le_equal():
        """Test <= operator with equal versions."""
        assert check_build_dep_item("1.0.0", "<=1.0.0") is True

    @staticmethod
    def test_check_build_dep_item_le_less():
        """Test <= operator with less version."""
        assert check_build_dep_item("0.9.0", "<=1.0.0") is True

    @staticmethod
    def test_check_build_dep_item_le_greater():
        """Test <= operator with greater version."""
        assert check_build_dep_item("2.0.0", "<=1.0.0") is False

    # Tests for < operator
    @staticmethod
    def test_check_build_dep_item_lt_less():
        """Test < operator with less version."""
        assert check_build_dep_item("0.9.0", "<1.0.0") is True

    @staticmethod
    def test_check_build_dep_item_lt_equal():
        """Test < operator with equal versions."""
        assert check_build_dep_item("1.0.0", "<1.0.0") is False

    @staticmethod
    def test_check_build_dep_item_lt_greater():
        """Test < operator with greater version."""
        assert check_build_dep_item("2.0.0", "<1.0.0") is False

    # Tests for = operator (default - no prefix means equality)
    @staticmethod
    def test_check_build_dep_item_eq_equal():
        """Test equality with no prefix."""
        assert check_build_dep_item("1.0.0", "1.0.0") is True

    @staticmethod
    def test_check_build_dep_item_eq_not_equal():
        """Test inequality with no prefix."""
        assert check_build_dep_item("1.0.0", "1.0.1") is False

    @staticmethod
    def test_check_build_dep_item_eq_different_length():
        """Test equality with different length versions."""
        # check_eq uses zip which stops at shorter length, so these are equal
        assert check_build_dep_item("1.0.0", "1.0.0.0") is True
        assert check_build_dep_item("1.0.0.1", "1.0.0") is True
        # But different values at same position are not equal
        assert check_build_dep_item("1.0.0.1", "1.0.0.2") is False

    # Edge cases
    @staticmethod
    def test_check_build_dep_item_complex_versions():
        """Test with complex version numbers."""
        assert check_build_dep_item("1.10.0", ">=1.2.0") is True
        assert check_build_dep_item("1.2.3.4.5", ">=1.2.3.4") is True
        assert check_build_dep_item("2.0", ">=1.9.9") is True


class TestCheckBuildDep:
    """Test check_build_dep function with version ranges."""

    @staticmethod
    def test_check_build_dep_single_ge():
        """Test single >= dependency."""
        assert check_build_dep("2.0.0", ">=1.0.0") is True
        assert check_build_dep("0.9.0", ">=1.0.0") is False

    @staticmethod
    def test_check_build_dep_range_ge_and_lt():
        """Test version range with >= and <."""
        assert check_build_dep("1.5.0", ">=1.0.0,<2.0.0") is True
        assert check_build_dep("0.9.0", ">=1.0.0,<2.0.0") is False
        assert check_build_dep("2.0.0", ">=1.0.0,<2.0.0") is False

    @staticmethod
    def test_check_build_dep_range_ge_and_le():
        """Test version range with >= and <=."""
        assert check_build_dep("2.0.0", ">=1.0.0,<=2.0.0") is True
        assert check_build_dep("2.0.1", ">=1.0.0,<=2.0.0") is False

    @staticmethod
    def test_check_build_dep_range_gt_and_lt():
        """Test version range with > and <."""
        assert check_build_dep("1.5.0", ">1.0.0,<2.0.0") is True
        assert check_build_dep("1.0.0", ">1.0.0,<2.0.0") is False
        assert check_build_dep("2.0.0", ">1.0.0,<2.0.0") is False

    @staticmethod
    def test_check_build_dep_multiple_ranges():
        """Test multiple OR conditions."""
        # Should match either range
        assert check_build_dep("0.5.0", ">=0.0.0,<1.0.0") is True
        assert check_build_dep("1.5.0", ">=0.0.0,<1.0.0") is False

    @staticmethod
    def test_check_build_dep_multiple_lower_bounds():
        """Test range with multiple >= conditions (covers line 130)."""
        # Multiple lower bounds - all must be satisfied
        assert check_build_dep("2.0.0", ">=1.0.0,>=1.5.0") is True
        assert check_build_dep("1.2.0", ">=1.0.0,>=1.5.0") is False
        assert check_build_dep("1.5.0", ">=1.0.0,>=1.5.0") is True

    @staticmethod
    def test_check_build_dep_simple_version():
        """Test simple version without operator (implies =)."""
        assert check_build_dep("1.0.0", "1.0.0") is True
        assert check_build_dep("1.0.1", "1.0.0") is False

    @staticmethod
    def test_check_build_dep_with_whitespace():
        """Test version range with whitespace."""
        assert check_build_dep("1.5.0", ">=1.0.0, <2.0.0") is True
        assert check_build_dep("1.5.0", " >=1.0.0 , <2.0.0 ") is True

    @staticmethod
    def test_check_build_dep_empty_range():
        """Test with empty/invalid range - should work with valid parts."""
        # Single version comparison
        assert check_build_dep("1.0.0", "1.0.0") is True


class TestCheckBuildDeps:
    """Test check_build_deps function."""

    @staticmethod
    def test_check_build_deps_success(tmp_path):
        """Test check_build_deps with successful dependency check."""
        # Create version file for dep1
        info_dir = tmp_path / "share" / "info" / "dep1"
        info_dir.mkdir(parents=True)
        (info_dir / "version.info").write_text("Version=1.5.0\n")

        recv = Receiver([], [])
        deps = ["dep1", ">=1.0.0,<2.0.0"]
        check_build_deps(recv, str(tmp_path), deps)

        assert recv.warn_msgs == []
        assert recv.err_msgs == []

    @staticmethod
    def test_check_build_deps_version_mismatch(tmp_path):
        """Test check_build_deps with version mismatch."""
        info_dir = tmp_path / "share" / "info" / "dep1"
        info_dir.mkdir(parents=True)
        (info_dir / "version.info").write_text("Version=2.5.0\n")

        recv = Receiver([], [])
        deps = ["dep1", ">=1.0.0,<2.0.0"]
        check_build_deps(recv, str(tmp_path), deps)

        assert len(recv.warn_msgs) == 1
        assert "Check build dependency failed" in recv.warn_msgs[0]
        assert recv.err_msgs == []

    @staticmethod
    def test_check_build_deps_multiple_deps(tmp_path):
        """Test check_build_deps with multiple dependencies."""
        # Create version files
        for pkg, version in [("dep1", "1.5.0"), ("dep2", "3.2.0")]:
            info_dir = tmp_path / "share" / "info" / pkg
            info_dir.mkdir(parents=True)
            (info_dir / "version.info").write_text(f"Version={version}\n")

        recv = Receiver([], [])
        deps = ["dep1", ">=1.0.0,<2.0.0", "dep2", ">=3.0.0"]
        check_build_deps(recv, str(tmp_path), deps)

        assert recv.warn_msgs == []
        assert recv.err_msgs == []

    @staticmethod
    def test_check_build_deps_file_not_exists(tmp_path):
        """Test check_build_deps when version file doesn't exist."""
        recv = Receiver([], [])
        deps = ["nonexistent", ">=1.0.0"]
        check_build_deps(recv, str(tmp_path), deps)

        assert len(recv.err_msgs) == 1
        assert "does not exist" in recv.err_msgs[0]
        assert recv.warn_msgs == []

    @staticmethod
    def test_check_build_deps_version_not_found(tmp_path):
        """Test check_build_deps when version field not found."""
        info_dir = tmp_path / "share" / "info" / "dep1"
        info_dir.mkdir(parents=True)
        (info_dir / "version.info").write_text("OtherField=value\n")

        recv = Receiver([], [])
        deps = ["dep1", ">=1.0.0"]
        check_build_deps(recv, str(tmp_path), deps)

        assert len(recv.err_msgs) == 1
        assert "version field was not found" in recv.err_msgs[0]

    @staticmethod
    def test_check_build_deps_invalid_version_raises_error(tmp_path, monkeypatch):
        """Test check_build_deps with invalid version that raises ValueError."""
        info_dir = tmp_path / "share" / "info" / "dep1"
        info_dir.mkdir(parents=True)
        (info_dir / "version.info").write_text("Version=1.0.0\n")

        # Mock check_build_dep to raise ValueError
        def mock_check_build_dep(version, dep_info):
            raise ValueError("Invalid version")

        monkeypatch.setattr(
            "check_build_dependencies.check_build_dep", mock_check_build_dep
        )

        recv = Receiver([], [])
        deps = ["dep1", "invalid_dep_info"]
        check_build_deps(recv, str(tmp_path), deps)

        assert len(recv.err_msgs) == 1
        assert "Check build dependency error" in recv.err_msgs[0]

    @staticmethod
    def test_check_build_deps_mixed_results(tmp_path):
        """Test check_build_deps with mixed success and failure."""
        info_dir1 = tmp_path / "share" / "info" / "dep1"
        info_dir1.mkdir(parents=True)
        (info_dir1 / "version.info").write_text("Version=1.5.0\n")

        info_dir2 = tmp_path / "share" / "info" / "dep2"
        info_dir2.mkdir(parents=True)
        (info_dir2 / "version.info").write_text("Version=0.5.0\n")

        recv = Receiver([], [])
        deps = ["dep1", ">=1.0.0", "dep2", ">=1.0.0"]
        check_build_deps(recv, str(tmp_path), deps)

        assert len(recv.warn_msgs) == 1
        assert "dep2" in recv.warn_msgs[0]
        assert recv.err_msgs == []


class TestMain:
    """Test main function."""

    @staticmethod
    def test_main_success(tmp_path):
        """Test main function with successful execution."""
        info_dir = tmp_path / "share" / "info" / "dep1"
        info_dir.mkdir(parents=True)
        (info_dir / "version.info").write_text("Version=1.5.0\n")

        with mock.patch(
            "sys.argv",
            ["check_build_dependencies.py", str(tmp_path), "dep1", ">=1.0.0"],
        ):
            result = main()

        assert result is True

    @staticmethod
    def test_main_odd_deps_count(caplog):
        """Test main function with odd number of deps."""
        with mock.patch("sys.argv", ["check_build_dependencies.py", "/tmp", "dep1"]):
            result = main()

        assert result is False
        assert "even number of elements" in caplog.text

    @staticmethod
    def test_main_no_deps(tmp_path):
        """Test main function with no deps."""
        with mock.patch("sys.argv", ["check_build_dependencies.py", str(tmp_path)]):
            result = main()

        assert result is True

    @staticmethod
    def test_main_with_warning(tmp_path, caplog):
        """Test main function that generates warnings."""
        info_dir = tmp_path / "share" / "info" / "dep1"
        info_dir.mkdir(parents=True)
        (info_dir / "version.info").write_text("Version=0.5.0\n")

        with mock.patch(
            "sys.argv",
            ["check_build_dependencies.py", str(tmp_path), "dep1", ">=1.0.0"],
        ):
            result = main()

        assert result is True
        assert "Check build dependency failed" in caplog.text

    @staticmethod
    def test_main_with_error(tmp_path, caplog):
        """Test main function that generates errors."""
        with mock.patch(
            "sys.argv",
            ["check_build_dependencies.py", str(tmp_path), "dep1", ">=1.0.0"],
        ):
            result = main()

        assert result is False
        assert "does not exist" in caplog.text

    @staticmethod
    def test_main_multiple_deps_with_warnings(tmp_path, caplog):
        """Test main with multiple deps where some fail."""
        info_dir1 = tmp_path / "share" / "info" / "dep1"
        info_dir1.mkdir(parents=True)
        (info_dir1 / "version.info").write_text("Version=2.0.0\n")

        info_dir2 = tmp_path / "share" / "info" / "dep2"
        info_dir2.mkdir(parents=True)

        with mock.patch(
            "sys.argv",
            [
                "check_build_dependencies.py",
                str(tmp_path),
                "dep1",
                ">=1.0.0",
                "dep2",
                ">=1.0.0",
            ],
        ):
            result = main()

        assert result is False


class TestReadPkgInfo:
    """Test read_pkg_info function."""

    @staticmethod
    def _write_info(tmp_path, pkg, content):
        """写入构造的 version.info。"""
        info_dir = tmp_path / "share" / "info" / pkg
        info_dir.mkdir(parents=True)
        (info_dir / "version.info").write_text(content, encoding="utf-8")

    @staticmethod
    def test_read_all_fields(tmp_path):
        """Version / release_channel / timestamp are read in one pass."""
        TestReadPkgInfo._write_info(
            tmp_path,
            "test_pkg",
            "Version=9.2.0-beta.1\nversion_dir=cann\nrelease_channel=beta\n"
            "timestamp=20260430_090000123\n",
        )

        recv = Receiver([], [])
        info = read_pkg_info(recv, str(tmp_path), "test_pkg")

        assert info == PkgInfo("9.2.0", "beta", "20260430_090000123", "9.2.0-beta.1")
        assert recv.err_msgs == []

    @staticmethod
    def test_release_channel_uppercase_normalized(tmp_path):
        """release_channel is lowercased on read (hand-maintained files tolerated)."""
        TestReadPkgInfo._write_info(
            tmp_path, "test_pkg", "Version=9.2.0\nrelease_channel=Weekly\n"
        )

        recv = Receiver([], [])
        info = read_pkg_info(recv, str(tmp_path), "test_pkg")

        assert info.release_channel == "weekly"

    @staticmethod
    def test_release_channel_leading_space_normalized(tmp_path):
        """值内前导空格被剥离：'release_channel= weekly' 不再静默豁免（fail-open 缺陷）。"""
        TestReadPkgInfo._write_info(
            tmp_path,
            "test_pkg",
            "Version=9.2.0\nrelease_channel= weekly\ntimestamp=20200101_090000000\n",
        )

        recv = Receiver([], [])
        info = read_pkg_info(recv, str(tmp_path), "test_pkg")

        assert info.release_channel == "weekly"
        check_freshness(recv, "runtime", info, now=_NOW)
        assert len(recv.warn_msgs) == 1
        assert "exceeds the 7-day limit" in recv.warn_msgs[0]

    @staticmethod
    def test_missing_optional_fields(tmp_path):
        """Old toolkits without release_channel/timestamp are read fine."""
        TestReadPkgInfo._write_info(tmp_path, "test_pkg", "Version=1.0.0\n")

        recv = Receiver([], [])
        info = read_pkg_info(recv, str(tmp_path), "test_pkg")

        assert info == PkgInfo("1.0.0", None, None, "1.0.0")
        assert recv.err_msgs == []

    @staticmethod
    def test_empty_channel_value_exempt(tmp_path):
        """release_channel 值为空串时按非白名单处理豁免（fail-open）。"""
        TestReadPkgInfo._write_info(
            tmp_path, "test_pkg", "Version=9.2.0\nrelease_channel=\n"
        )

        recv = Receiver([], [])
        info = read_pkg_info(recv, str(tmp_path), "test_pkg")

        assert info.release_channel == ""
        assert recv.err_msgs == []
        check_freshness(
            recv,
            "runtime",
            info,
            code_date=_CODE_DATE,
        )
        assert recv.warn_msgs == []

    @staticmethod
    def test_file_not_exists(tmp_path):
        recv = Receiver([], [])
        info = read_pkg_info(recv, str(tmp_path), "nonexistent_pkg")

        assert info is None
        assert "does not exist" in recv.err_msgs[0]

    @staticmethod
    def test_no_version_field(tmp_path):
        TestReadPkgInfo._write_info(tmp_path, "test_pkg", "release_channel=weekly\n")

        recv = Receiver([], [])
        info = read_pkg_info(recv, str(tmp_path), "test_pkg")

        assert info is None
        assert "version field was not found" in recv.err_msgs[0]

    @staticmethod
    def test_read_pkg_version_wrapper(tmp_path):
        """The thin wrapper keeps the legacy read_pkg_version signature working."""
        TestReadPkgInfo._write_info(
            tmp_path,
            "test_pkg",
            "Version=9.2.0-beta.1\nversion_dir=cann\nrelease_channel=beta\n",
        )

        recv = Receiver([], [])
        version = read_pkg_version(recv, str(tmp_path), "test_pkg")

        assert version == "9.2.0"
        assert recv.err_msgs == []


class TestDateParsers:
    """Test build-date / code-date / pre-release suffix parsing helpers."""

    @staticmethod
    @pytest.mark.parametrize(
        "timestamp,expected",
        [
            ("20260615_090000123", date(2026, 6, 15)),
            ("20260615_090000", date(2026, 6, 15)),
            ("20260615", date(2026, 6, 15)),
            ("garbage", None),
            ("20261332_090000000", None),
            ("", None),
            (None, None),
        ],
    )
    def test_parse_build_date(timestamp, expected):
        assert parse_build_date(timestamp) == expected

    @staticmethod
    @pytest.mark.parametrize(
        "code_date,expected",
        [
            ("2026-06-15", date(2026, 6, 15)),
            ("  2026-06-15  ", date(2026, 6, 15)),
            ("garbage", None),
            ("", None),
            (None, None),
        ],
    )
    def test_parse_code_date(code_date, expected):
        assert parse_code_date(code_date) == expected

    @staticmethod
    @pytest.mark.parametrize(
        "version,expected",
        [
            ("9.2.0-beta.1", "beta"),
            ("9.2.0-rc.2", "rc"),
            ("9.2.0-alpha.3", "alpha"),
            ("9.2.0", None),
            ("9.2.0-beta1", "beta"),
            ("9.2.0-rc1", "rc"),
            ("9.2.0-betamax", None),
            # 大写后缀同样识别（与产出侧 parse_version_prerelease 同一契约，两侧
            # 均做小写归一）
            ("9.2.0-BETA.1", "beta"),
            ("9.2.0-RC1", "rc"),
            ("9.2.0-Alpha.2", "alpha"),
        ],
    )
    def test_parse_version_suffix(version, expected):
        assert parse_version_suffix(version) == expected


class TestProbeCodeDate:
    """git HEAD 代码日期探测测试。"""

    @staticmethod
    def _make_git_repo(path, commit_date="2026-05-20T12:00:00 +0800"):
        """构造 HEAD 提交日固定的真实 git 仓（committer date 决定 %cI）。"""
        if shutil.which("git") is None:
            pytest.skip("git is required")
        path.mkdir(parents=True)
        env = dict(
            os.environ, GIT_COMMITTER_DATE=commit_date, GIT_AUTHOR_DATE=commit_date
        )
        subprocess.run(["git", "init", "-q", str(path)], check=True, env=env)
        subprocess.run(
            [
                "git",
                "-C",
                str(path),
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
        return path

    @staticmethod
    def test_probe_from_git_repo(tmp_path):
        repo = TestProbeCodeDate._make_git_repo(tmp_path / "repo")

        assert probe_code_date(str(repo)) == date(2026, 5, 20)

    @staticmethod
    def test_probe_non_git_dir(tmp_path):
        (tmp_path / "plain").mkdir()

        assert probe_code_date(str(tmp_path / "plain")) is None

    @staticmethod
    def test_probe_repo_without_commits(tmp_path):
        if shutil.which("git") is None:
            pytest.skip("git is required")
        repo = tmp_path / "norev"
        repo.mkdir()
        subprocess.run(["git", "init", "-q", str(repo)], check=True)

        assert probe_code_date(str(repo)) is None

    @staticmethod
    def test_probe_git_not_on_path(tmp_path, monkeypatch):
        monkeypatch.setattr("check_build_dependencies.shutil.which", lambda name: None)

        assert probe_code_date(str(tmp_path)) is None

    @staticmethod
    def test_probe_enclosing_repo_rejected(tmp_path):
        """嵌套父仓场景：目录不属于自身 git 仓（如 tarball 解压于某仓内）→ 回退 None。"""
        outer = TestProbeCodeDate._make_git_repo(tmp_path / "outer")
        inner = outer / "pkg"
        inner.mkdir()

        assert probe_code_date(str(inner)) is None

    @staticmethod
    def test_probe_empty_dir():
        assert probe_code_date("") is None
        assert probe_code_date(None) is None


class TestCheckFreshnessExemption:
    """Step ①: channel exemption (fail-open)."""

    @staticmethod
    def test_release_channel_exempt():
        recv = Receiver([], [])
        check_freshness(recv, "runtime", _make_info("9.2.0", "release", 90))
        assert recv.warn_msgs == []

    @staticmethod
    def test_preview_channel_exempt():
        recv = Receiver([], [])
        check_freshness(recv, "runtime", _make_info("9.2.0", "preview", 90))
        assert recv.warn_msgs == []

    @staticmethod
    def test_missing_channel_exempt():
        """老 toolkit 无 release_channel 字段：豁免（灰度兼容）。"""
        recv = Receiver([], [])
        check_freshness(recv, "runtime", _make_info("9.2.0", None, 90))
        assert recv.warn_msgs == []

    @staticmethod
    def test_invalid_channel_exempt():
        recv = Receiver([], [])
        check_freshness(recv, "runtime", _make_info("9.2.0", "maybe", 90))
        assert recv.warn_msgs == []

    @staticmethod
    def test_beta_within_tolerance_pass_for_all_repos():
        """预发布检查对所有构建仓生效：同线无后缀 + 落后 30 天（beta 周期容差内）放行。"""
        recv = Receiver([], [])
        check_freshness(
            recv,
            "runtime",
            _make_info("9.2.0", "beta", 30),
            code_date=_CODE_DATE,
            self_version="9.2.0",
        )
        assert recv.warn_msgs == []

    @staticmethod
    def test_beta_stale_warns_for_all_repos():
        """预发布检查对所有构建仓生效（GAP-1 关闭）：同线无后缀 + 落后 46 天告警。"""
        recv = Receiver([], [])
        check_freshness(
            recv,
            "runtime",
            _make_info("9.2.0", "beta", 46),
            code_date=_CODE_DATE,
            self_version="9.2.0",
        )
        assert len(recv.warn_msgs) == 1
        assert "exceeds the 30-day limit" in recv.warn_msgs[0]

    @staticmethod
    def test_rc_alpha_stale_warn_for_all_repos():
        """rc/alpha 与 beta 同逻辑（所有构建仓生效）。"""
        recv = Receiver([], [])
        check_freshness(
            recv,
            "runtime",
            _make_info("9.2.0", "rc", 46),
            code_date=_CODE_DATE,
            self_version="9.2.0",
        )
        check_freshness(
            recv,
            "runtime",
            _make_info("9.2.0", "alpha", 46),
            code_date=_CODE_DATE,
            self_version="9.2.0",
        )
        assert len(recv.warn_msgs) == 2
        assert "exceeds the 30-day limit" in recv.warn_msgs[0]
        assert "exceeds the 30-day limit" in recv.warn_msgs[1]


class TestCheckFreshnessLineCheck:
    """Step ②: pre-release version line check (all repos)."""

    @staticmethod
    def test_same_line_with_suffix_exempt():
        """同线 + self 带预发布后缀：配套自洽，无论多久放行。"""
        recv = Receiver([], [])
        check_freshness(
            recv,
            "runtime",
            _make_info("9.2.0", "beta", 46),
            self_version="9.2.0-beta.1",
        )
        assert recv.warn_msgs == []

    @staticmethod
    def test_same_line_uppercase_suffix_exempt():
        """同线 + self 带大写预发布后缀：契约小写归一后同样豁免，不误走日期检查。"""
        recv = Receiver([], [])
        check_freshness(
            recv,
            "runtime",
            _make_info("9.2.0", "beta", 46),
            self_version="9.2.0-BETA.1",
        )
        assert recv.warn_msgs == []

    @staticmethod
    def test_cross_line_warns():
        """跨线错配与日期无关（新鲜基底同样告警）。"""
        recv = Receiver([], [])
        check_freshness(
            recv,
            "runtime",
            PkgInfo("9.1.0", "beta", _timestamp_days_ago(1), "9.1.0-beta.1"),
            self_version="9.2.0-beta.1",
        )
        assert len(recv.warn_msgs) == 1
        assert "version line mismatch" in recv.warn_msgs[0]
        # 告警文案保留原始版本串（含预发布阶段号）并给两侧标注版本线，便于排障
        assert "9.1.0-beta.1 (version line 9.1.0)" in recv.warn_msgs[0]
        assert "9.2.0-beta.1 (version line 9.2.0)" in recv.warn_msgs[0]
        assert "Please use a 9.2.0 pre-release or formal base" in recv.warn_msgs[0]

    @staticmethod
    def test_rc_alpha_line_check():
        recv = Receiver([], [])
        check_freshness(
            recv,
            "runtime",
            _make_info("9.1.0", "rc", 1),
            self_version="9.2.0-rc.1",
        )
        assert len(recv.warn_msgs) == 1
        assert "version line mismatch" in recv.warn_msgs[0]

    @staticmethod
    def test_same_line_no_suffix_walks_date_check():
        """同线 + self 无后缀：进入日期检查（新基底放行、旧基底告警）。"""
        recv = Receiver([], [])
        check_freshness(
            recv,
            "runtime",
            _make_info("9.2.0", "beta", 16),
            code_date=_CODE_DATE,
            self_version="9.2.0",
        )
        assert recv.warn_msgs == []

        recv = Receiver([], [])
        check_freshness(
            recv,
            "runtime",
            _make_info("9.2.0", "beta", 46),
            code_date=_CODE_DATE,
            self_version="9.2.0",
        )
        assert len(recv.warn_msgs) == 1
        assert "exceeds the 30-day limit" in recv.warn_msgs[0]

    @staticmethod
    def test_self_version_missing_falls_to_date_check():
        """self_version 缺失视作同线无后缀（fail-safe，不静默放行）。"""
        recv = Receiver([], [])
        check_freshness(
            recv,
            "runtime",
            _make_info("9.2.0", "beta", 46),
            code_date=_CODE_DATE,
        )
        assert len(recv.warn_msgs) == 1
        assert "exceeds the 30-day limit" in recv.warn_msgs[0]

    @staticmethod
    def test_self_version_invalid_falls_to_date_check():
        recv = Receiver([], [])
        check_freshness(
            recv,
            "runtime",
            _make_info("9.2.0", "beta", 46),
            code_date=_CODE_DATE,
            self_version="garbage",
        )
        assert len(recv.warn_msgs) == 1
        assert "exceeds the 30-day limit" in recv.warn_msgs[0]

    @staticmethod
    def test_two_part_self_same_line():
        """两段式 self 版本与三段基底前缀同线（'9.2' 与 '9.2.0'），不误报跨线。"""
        recv = Receiver([], [])
        check_freshness(
            recv,
            "runtime",
            _make_info("9.2.0", "beta", 16),
            code_date=_CODE_DATE,
            self_version="9.2",
        )
        assert recv.warn_msgs == []

    @staticmethod
    def test_four_digit_base_same_line():
        """独立升级第 4 位基底（strip 后 '9.2.0.1'）与 self '9.2.0' 前缀同线。"""
        recv = Receiver([], [])
        check_freshness(
            recv,
            "runtime",
            _make_info("9.2.0.1", "beta", 16),
            code_date=_CODE_DATE,
            self_version="9.2.0",
        )
        assert recv.warn_msgs == []


class TestCheckFreshnessPrecise:
    """Step ③: precise mode (code-date anchored, tolerance = channel period)."""

    @staticmethod
    def test_same_day_pass():
        recv = Receiver([], [])
        check_freshness(
            recv, "runtime", _make_info("9.2.0", "weekly", 0), code_date=_CODE_DATE
        )
        assert recv.warn_msgs == []

    @staticmethod
    def test_base_newer_than_code_pass():
        recv = Receiver([], [])
        check_freshness(
            recv, "runtime", _make_info("9.2.0", "weekly", -3), code_date=_CODE_DATE
        )
        assert recv.warn_msgs == []

    @staticmethod
    def test_equal_age_pass():
        """配套自洽（等龄基底）：无论多久放行。"""
        recv = Receiver([], [])
        check_freshness(
            recv,
            "runtime",
            _make_info("9.2.0", "weekly", 12),
            code_date=_CODE_DATE - timedelta(days=12),
        )
        assert recv.warn_msgs == []

    @staticmethod
    def test_weekly_within_tolerance_pass():
        recv = Receiver([], [])
        check_freshness(
            recv, "runtime", _make_info("9.2.0", "weekly", 6), code_date=_CODE_DATE
        )
        assert recv.warn_msgs == []

    @staticmethod
    def test_weekly_boundary_seven_days_pass():
        recv = Receiver([], [])
        check_freshness(
            recv, "runtime", _make_info("9.2.0", "weekly", 7), code_date=_CODE_DATE
        )
        assert recv.warn_msgs == []

    @staticmethod
    def test_weekly_boundary_eight_days_warns():
        recv = Receiver([], [])
        check_freshness(
            recv, "runtime", _make_info("9.2.0", "weekly", 8), code_date=_CODE_DATE
        )
        assert len(recv.warn_msgs) == 1
        assert "exceeds the 7-day limit" in recv.warn_msgs[0]
        assert "2026-06-15" in recv.warn_msgs[0]

    @staticmethod
    def test_weekly_warns_without_self_version():
        """weekly 族超期告警不依赖 self_version（开发族无版本线判定）。"""
        recv = Receiver([], [])
        check_freshness(
            recv,
            "runtime",
            _make_info("9.2.0", "weekly", 8),
            code_date=_CODE_DATE,
        )
        assert len(recv.warn_msgs) == 1

    @staticmethod
    def test_beta_sixteen_days_pass():
        """master + 最新 beta（落后 16 天 ≤ 30）放行。"""
        recv = Receiver([], [])
        check_freshness(
            recv,
            "runtime",
            _make_info("9.2.0", "beta", 16),
            code_date=_CODE_DATE,
            self_version="9.2.0",
        )
        assert recv.warn_msgs == []

    @staticmethod
    def test_beta_boundary_thirty_days_pass():
        recv = Receiver([], [])
        check_freshness(
            recv,
            "runtime",
            _make_info("9.2.0", "beta", 30),
            code_date=_CODE_DATE,
            self_version="9.2.0",
        )
        assert recv.warn_msgs == []

    @staticmethod
    def test_beta_boundary_thirty_one_days_warns():
        recv = Receiver([], [])
        check_freshness(
            recv,
            "runtime",
            _make_info("9.2.0", "beta", 31),
            code_date=_CODE_DATE,
            self_version="9.2.0",
        )
        assert len(recv.warn_msgs) == 1
        assert "exceeds the 30-day limit" in recv.warn_msgs[0]

    @staticmethod
    def test_code_date_string_normalized():
        """code_date 支持字符串形态：合法等价 date 对象，非法视作未提供走回退。"""
        recv = Receiver([], [])
        check_freshness(
            recv,
            "runtime",
            _make_info("9.2.0", "weekly", 8),
            code_date="2026-06-15",
        )
        assert len(recv.warn_msgs) == 1
        assert "exceeds the 7-day limit" in recv.warn_msgs[0]

        recv = Receiver([], [])
        check_freshness(
            recv,
            "runtime",
            _make_info("9.2.0", "weekly", 8),
            code_date="garbage",
            now=_NOW,
        )
        assert len(recv.warn_msgs) == 1
        assert "8 days ago" in recv.warn_msgs[0]


class TestCheckFreshnessFallback:
    """Step ③: fallback mode (wall clock anchored, injected now)."""

    @staticmethod
    def test_weekly_within_tolerance_pass():
        recv = Receiver([], [])
        check_freshness(recv, "runtime", _make_info("9.2.0", "weekly", 3), now=_NOW)
        check_freshness(recv, "runtime", _make_info("9.2.0", "weekly", 6), now=_NOW)
        assert recv.warn_msgs == []

    @staticmethod
    def test_weekly_boundary_seven_days_pass():
        recv = Receiver([], [])
        check_freshness(recv, "runtime", _make_info("9.2.0", "weekly", 7), now=_NOW)
        assert recv.warn_msgs == []

    @staticmethod
    def test_weekly_stale_warns():
        recv = Receiver([], [])
        check_freshness(recv, "runtime", _make_info("9.2.0", "weekly", 12), now=_NOW)
        assert len(recv.warn_msgs) == 1
        assert "exceeds the 7-day limit" in recv.warn_msgs[0]

    @staticmethod
    def test_nightly_shares_seven_day_limit():
        """nightly/daily/dev 与 weekly 同档 7 天容差，且对所有仓生效。"""
        recv = Receiver([], [])
        check_freshness(recv, "runtime", _make_info("9.2.0", "nightly", 6), now=_NOW)
        check_freshness(recv, "runtime", _make_info("9.2.0", "daily", 7), now=_NOW)
        check_freshness(recv, "runtime", _make_info("9.2.0", "dev", 6), now=_NOW)
        assert recv.warn_msgs == []

        recv = Receiver([], [])
        check_freshness(recv, "runtime", _make_info("9.2.0", "nightly", 12), now=_NOW)
        assert len(recv.warn_msgs) == 1
        assert "exceeds the 7-day limit" in recv.warn_msgs[0]

    @staticmethod
    def test_beta_thirty_days_pass():
        recv = Receiver([], [])
        check_freshness(
            recv,
            "runtime",
            _make_info("9.2.0", "beta", 30),
            now=_NOW,
            self_version="9.2.0",
        )
        assert recv.warn_msgs == []

    @staticmethod
    def test_beta_thirty_one_days_warns():
        recv = Receiver([], [])
        check_freshness(
            recv,
            "runtime",
            _make_info("9.2.0", "beta", 31),
            now=_NOW,
            self_version="9.2.0",
        )
        assert len(recv.warn_msgs) == 1
        assert "exceeds the 30-day limit" in recv.warn_msgs[0]

    @staticmethod
    def test_future_timestamp_pass():
        recv = Receiver([], [])
        check_freshness(recv, "runtime", _make_info("9.2.0", "weekly", -1), now=_NOW)
        assert recv.warn_msgs == []

    @staticmethod
    def test_missing_timestamp_warns():
        recv = Receiver([], [])
        check_freshness(
            recv, "runtime", PkgInfo("9.2.0", "weekly", None, "9.2.0"), now=_NOW
        )
        assert len(recv.warn_msgs) == 1
        assert "cannot be determined" in recv.warn_msgs[0]

    @staticmethod
    def test_garbage_timestamp_warns():
        recv = Receiver([], [])
        check_freshness(
            recv, "runtime", PkgInfo("9.2.0", "weekly", "garbage", "9.2.0"), now=_NOW
        )
        assert len(recv.warn_msgs) == 1
        assert "cannot be determined" in recv.warn_msgs[0]


class TestFreshnessMessageContract:
    """时效类告警文案契约：独立前缀（非 failed）+ 不依赖构建仓形态的可执行指引。

    'Check build dependency failed!' 仅保留给版本不匹配（真不满足）；时效类仅告警、
    构建继续，不得复用 failed 前缀，防日志扫描误判构建失败。升级指引以整体升级
    为主、独立升级仅作可选动作（基底可否独立升级不从构建方判定，不作断言）。
    """

    @staticmethod
    def test_precise_mode_prefix_and_hint():
        """精确模式超期：outdated 前缀；指引整体升级/源码联编，独立升级仅可选。"""
        recv = Receiver([], [])
        check_freshness(
            recv, "runtime", _make_info("9.2.0", "weekly", 8), code_date=_CODE_DATE
        )
        assert len(recv.warn_msgs) == 1
        msg = recv.warn_msgs[0]
        assert msg.startswith("Build dependency is outdated!")
        assert "Check build dependency failed" not in msg
        assert "upgrade the CANN toolkit to a newer weekly build" in msg
        assert "if it provides standalone upgrade packages" in msg
        assert "build the components together from source" in msg

    @staticmethod
    def test_pre_release_hint_mentions_formal_release():
        """预发布超期指引：升级含该基底的更新预发布/weekly 构建或配套正式版。"""
        recv = Receiver([], [])
        check_freshness(
            recv,
            "runtime",
            _make_info("9.2.0", "beta", 46),
            code_date=_CODE_DATE,
            self_version="9.2.0",
        )
        msg = recv.warn_msgs[0]
        assert msg.startswith("Build dependency is outdated!")
        assert "Check build dependency failed" not in msg
        assert "newer pre-release or weekly build containing runtime" in msg
        assert "matching formal release" in msg

    @staticmethod
    def test_fallback_mode_prefix_and_anchor_note():
        """回退模式超期：outdated 前缀 + 说明源码日期不可得、按当前时间评估。"""
        recv = Receiver([], [])
        check_freshness(recv, "runtime", _make_info("9.2.0", "weekly", 12), now=_NOW)
        msg = recv.warn_msgs[0]
        assert msg.startswith("Build dependency is outdated!")
        assert "Check build dependency failed" not in msg
        assert "source code date is unavailable" in msg
        assert "assessed against the current time" in msg

    @staticmethod
    def test_line_mismatch_prefix():
        recv = Receiver([], [])
        check_freshness(
            recv,
            "runtime",
            _make_info("9.1.0", "beta", 1),
            self_version="9.2.0-beta.1",
        )
        msg = recv.warn_msgs[0]
        assert msg.startswith("Build dependency version line mismatch!")
        assert "Check build dependency failed" not in msg

    @staticmethod
    def test_unverifiable_timestamp_prefix():
        recv = Receiver([], [])
        check_freshness(
            recv, "runtime", PkgInfo("9.2.0", "weekly", None, "9.2.0"), now=_NOW
        )
        msg = recv.warn_msgs[0]
        assert msg.startswith("Build dependency freshness cannot be verified!")
        assert "Check build dependency failed" not in msg
        assert "valid timestamp" in msg

    @staticmethod
    def test_version_mismatch_keeps_failed_prefix(tmp_path):
        """版本不匹配（真不满足）沿用 failed 前缀，与时效类告警区分。"""
        info_dir = tmp_path / "share" / "info" / "dep1"
        info_dir.mkdir(parents=True)
        (info_dir / "version.info").write_text("Version=2.5.0\n")

        recv = Receiver([], [])
        check_build_deps(recv, str(tmp_path), ["dep1", ">=1.0.0,<2.0.0"])

        assert len(recv.warn_msgs) == 1
        assert recv.warn_msgs[0].startswith("Check build dependency failed!")


class TestFreshnessIntegration:
    """Freshness checks wired into check_build_deps / main."""

    @staticmethod
    def _write_info(tmp_path, pkg, content):
        info_dir = tmp_path / "share" / "info" / pkg
        info_dir.mkdir(parents=True)
        (info_dir / "version.info").write_text(content, encoding="utf-8")

    @staticmethod
    def test_version_mismatch_skips_freshness(tmp_path):
        """版本约束不匹配只给既有告警，不做时效（避免双重告警）。"""
        TestFreshnessIntegration._write_info(
            tmp_path,
            "dep1",
            "Version=0.5.0\nrelease_channel=weekly\ntimestamp=20200101_090000000\n",
        )

        recv = Receiver([], [])
        check_build_deps(
            recv, str(tmp_path), ["dep1", ">=1.0.0"], code_date=date(2026, 6, 15)
        )

        assert len(recv.warn_msgs) == 1
        assert "Required dep1 version is >=1.0.0" in recv.warn_msgs[0]
        assert recv.err_msgs == []

    @staticmethod
    def test_freshness_warns_after_version_match(tmp_path):
        TestFreshnessIntegration._write_info(
            tmp_path,
            "dep1",
            "Version=9.2.0\nrelease_channel=weekly\ntimestamp=20260607_090000000\n",
        )

        recv = Receiver([], [])
        check_build_deps(
            recv, str(tmp_path), ["dep1", ">=9.2"], code_date=date(2026, 6, 15)
        )

        assert len(recv.warn_msgs) == 1
        assert "exceeds the 7-day limit" in recv.warn_msgs[0]

    @staticmethod
    def test_mixed_deps_only_stale_warn(tmp_path):
        """多依赖混合：正式版/新鲜基底放行，仅过时预发布基底告警。"""
        TestFreshnessIntegration._write_info(
            tmp_path,
            "dep_release",
            "Version=9.2.0\nrelease_channel=release\ntimestamp=20200101_090000000\n",
        )
        TestFreshnessIntegration._write_info(
            tmp_path,
            "dep_beta",
            "Version=9.2.0-beta.1\nrelease_channel=beta\ntimestamp=20260430_090000000\n",
        )
        TestFreshnessIntegration._write_info(
            tmp_path,
            "dep_weekly",
            "Version=9.2.0\nrelease_channel=weekly\ntimestamp=20260610_090000000\n",
        )

        recv = Receiver([], [])
        check_build_deps(
            recv,
            str(tmp_path),
            ["dep_release", ">=8.5", "dep_beta", ">=8.5", "dep_weekly", ">=8.5"],
            code_date=date(2026, 6, 15),
            self_version="9.2.0",
        )

        assert len(recv.warn_msgs) == 1
        assert "dep_beta" in recv.warn_msgs[0]
        assert "exceeds the 30-day limit" in recv.warn_msgs[0]

    @staticmethod
    def test_main_freshness_only_warning_exit_zero(tmp_path, caplog):
        """仅时效告警时 main 返回 True（退出码 0，编译继续）。"""
        TestFreshnessIntegration._write_info(
            tmp_path,
            "dep1",
            "Version=9.2.0\nrelease_channel=weekly\ntimestamp=20260607_090000000\n",
        )

        with mock.patch(
            "sys.argv",
            [
                "check_build_dependencies.py",
                str(tmp_path),
                "dep1",
                ">=9.2",
                "--code-date=2026-06-15",
            ],
        ):
            result = main()

        assert result is True
        assert "exceeds the 7-day limit" in caplog.text

    @staticmethod
    def test_main_empty_code_date_uses_fallback(tmp_path, caplog):
        """--code-date 为空走回退模式（用久远时间戳保证确定性），不产生告警噪音。"""
        TestFreshnessIntegration._write_info(
            tmp_path,
            "dep1",
            "Version=9.2.0\nrelease_channel=weekly\ntimestamp=20200101_090000000\n",
        )

        with mock.patch(
            "sys.argv",
            [
                "check_build_dependencies.py",
                str(tmp_path),
                "dep1",
                ">=9.2",
                "--code-date=",
            ],
        ):
            result = main()

        assert result is True
        assert "exceeds the 7-day limit" in caplog.text
        assert "Invalid --code-date" not in caplog.text

    @staticmethod
    def test_main_invalid_code_date_uses_fallback(tmp_path, caplog):
        """非法 --code-date 回退前显式告警，防 CI 传参笔误静默换锚点。"""
        TestFreshnessIntegration._write_info(
            tmp_path,
            "dep1",
            "Version=9.2.0\nrelease_channel=weekly\ntimestamp=20200101_090000000\n",
        )

        with mock.patch(
            "sys.argv",
            [
                "check_build_dependencies.py",
                str(tmp_path),
                "dep1",
                ">=9.2",
                "--code-date=garbage",
            ],
        ):
            result = main()

        assert result is True
        assert "exceeds the 7-day limit" in caplog.text
        assert "Invalid --code-date" in caplog.text

    @staticmethod
    def test_main_line_mismatch_via_cli(tmp_path, caplog):
        TestFreshnessIntegration._write_info(
            tmp_path,
            "dep1",
            "Version=9.2.0-beta.1\nrelease_channel=beta\ntimestamp=20260610_090000000\n",
        )

        with mock.patch(
            "sys.argv",
            [
                "check_build_dependencies.py",
                str(tmp_path),
                "dep1",
                ">=8.5",
                "--self-version=9.1.0-beta.1",
            ],
        ):
            result = main()

        assert result is True
        assert "version line mismatch" in caplog.text

    @staticmethod
    def test_main_project_dir_probe_precise(tmp_path, caplog):
        """--project-dir 探测 git HEAD 启用精确模式；--code-date 显式值优先于探测。"""
        repo = TestProbeCodeDate._make_git_repo(tmp_path / "repo")
        TestFreshnessIntegration._write_info(
            tmp_path,
            "dep1",
            "Version=9.2.0\nrelease_channel=weekly\ntimestamp=20260607_090000000\n",
        )

        with mock.patch(
            "sys.argv",
            [
                "check_build_dependencies.py",
                str(tmp_path),
                "dep1",
                ">=9.2",
                "--project-dir=" + str(repo),
            ],
        ):
            result = main()

        # 精确模式（代码日期 2026-05-20）：基底 2026-06-07 晚于代码日，配套自洽放行
        assert result is True
        assert "exceeds the 7-day limit" not in caplog.text

        with mock.patch(
            "sys.argv",
            [
                "check_build_dependencies.py",
                str(tmp_path),
                "dep1",
                ">=9.2",
                "--project-dir=" + str(repo),
                "--code-date=2026-06-15",
            ],
        ):
            result = main()

        # --code-date 显式值优先：锚 2026-06-15，基底落后 8 天 → 告警
        assert result is True
        assert "exceeds the 7-day limit" in caplog.text
