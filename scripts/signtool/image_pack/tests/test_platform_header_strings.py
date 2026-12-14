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

"""ESBC 头里的 tag/version 是固定 16 字节字段，超长时不能静默截断。"""

import importlib.util
import sys
from pathlib import Path

import pytest

IMAGE_PACK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(IMAGE_PACK))

# 模块名就叫 platform，与标准库同名：按文件路径加载，避免导入到标准库。
_spec = importlib.util.spec_from_file_location(
    "esbc_platform_under_test", IMAGE_PACK / "hi_platform" / "platform.py"
)
esbc_platform = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(esbc_platform)

HEADER_SIZE = 1536
TAG_OFFSET = 1432  # 16s tag 字段在 1536 字节头中的偏移（按 struct 布局累计）
FIELD_SIZE = 16


def _header(tag="tag", version="1.0.0"):
    root_key = int(0).to_bytes(512, "big")
    return esbc_platform.__construct_header(
        root_key,
        root_key,
        b"\x00" * 32,
        1024,
        None,
        0,
        version,
        1,
        tag,
        1,
    )


def test_tag_is_written_into_fixed_field():
    header = _header(tag="EXACTLY_16_BYTES")

    assert len(header) == HEADER_SIZE
    assert header[TAG_OFFSET : TAG_OFFSET + FIELD_SIZE] == b"EXACTLY_16_BYTES"


def test_long_tag_is_rejected():
    """修复前 struct 的 16s 会静默截断，头部记录的 tag 与入参不一致。"""
    with pytest.raises(ValueError, match="tag"):
        _header(tag="TAG_IS_LONGER_THAN_16B")


def test_long_version_is_rejected():
    with pytest.raises(ValueError, match="version"):
        _header(version="VERSION_IS_TOO_LONG_XX")


def test_non_ascii_tag_is_rejected():
    with pytest.raises(ValueError, match="ASCII"):
        _header(tag="тег")


def test_non_string_version_is_rejected():
    with pytest.raises(ValueError, match="must be a string"):
        _header(version=b"1.0")


def test_none_tag_keeps_zero_field():
    header = _header(tag=None)

    assert header[TAG_OFFSET : TAG_OFFSET + FIELD_SIZE] == b"\x00" * FIELD_SIZE


def test_encode_header_string_size_is_caller_supplied():
    # size 由调用方传入（评审意见 note 208266526）：同一校验逻辑复用到不同宽度。
    assert esbc_platform._encode_header_string("tag", "abcd", 4) == b"abcd"
    with pytest.raises(ValueError, match="at most 4 bytes"):
        esbc_platform._encode_header_string("tag", "abcde", 4)
    with pytest.raises(ValueError, match="at most 16 bytes"):
        esbc_platform._encode_header_string("version", "x" * 17, 16)
