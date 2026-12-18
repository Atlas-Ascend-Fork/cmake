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

"""Tests for generate_package_ini.py."""

import generate_package_ini
import pytest


class TestStripPrerelease:
    """Tests for strip_prerelease function."""

    @staticmethod
    @pytest.mark.parametrize(
        ("version", "expected"),
        [
            ("9.0.0-beta.1", "9.0.0"),
            ("9.0.0-rc2", "9.0.0"),
            ("9.0.0-Alpha", "9.0.0"),
            ("9.0.0-beta", "9.0.0"),
            ("9.0.0-beta-test", "9.0.0"),
            ("9.0.0-rc.1", "9.0.0"),
            ("9.0.0-alpha-1", "9.0.0"),
            ("9.0.0", "9.0.0"),
            ("9.0.0-other", "9.0.0"),
        ],
    )
    def test_strip_prerelease(version, expected):
        """Suffix starting from the first hyphen should be stripped."""
        assert generate_package_ini.strip_prerelease(version) == expected


class TestGenPackageIniContent:
    """Tests for gen_package_ini_content function."""

    @staticmethod
    def test_content_strips_prerelease(monkeypatch):
        """Generated ini version should drop pre-release suffix."""
        monkeypatch.delenv("tagInfo", raising=False)
        content = generate_package_ini.gen_package_ini_content("9.0.0-beta.1")
        assert content.splitlines()[0] == "Version=9.0.0"
