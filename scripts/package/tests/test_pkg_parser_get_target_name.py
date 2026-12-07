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

"""get_target_name：打包 XML 配置的 value 为空/纯斜杠时报 PackageError，而不是 IndexError。"""

import pytest

from .. import pkg_parser

# pkg_parser 通过顶层 utils.* 导入异常类，测试必须用同一模块身份，否则
# pytest.raises 拿到的是另一份类对象。
from utils.pkg_utils import PackageError  # noqa: E402


@pytest.mark.parametrize("value", ["", "/", "//", None])
def test_empty_target_value_is_rejected(value):
    """修复前 value 为空/纯斜杠时 value_list[-2] 抛 IndexError，None 抛 AttributeError。"""
    with pytest.raises(PackageError):
        pkg_parser.get_target_name({"value": value})


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("/a/b", "b"),
        ("/a/b/", "b"),
        ("x", "x"),
        ("a/b/../c", "c"),
    ],
)
def test_target_name_still_parsed(value, expected):
    assert pkg_parser.get_target_name({"value": value}) == expected


def test_rename_takes_precedence_over_value():
    assert pkg_parser.get_target_name({"rename": "renamed", "value": ""}) == "renamed"
